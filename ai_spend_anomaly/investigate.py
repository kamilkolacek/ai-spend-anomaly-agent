"""Stage 4: an investigation packet per escalated incident, for the engineer who owns the fix.

Each packet holds what changed, the cost bridge (volume vs unit cost), the likely cause from
the change log, the recommended preventive control and the dollars. Claude reads the packet
and drafts the engineering ticket (/investigate). check_ticket() fails a draft that quotes a
figure or a change ticket the packet doesn't have.
"""
import re
import statistics

from .data import days, usd
from .detect import UNIT_COST_TYPES, day, pre_incident_unit_cost
from .figures import unmatched_figures
from .normalize import UNTAGGED

# Who gets the packet, when it isn't the skill's own engineering manager
SPECIAL_OWNERS = {
    "unattributed spend": "Cloud platform team, to find the owner",
    "rate variance": "Provider management, for a credit",
}

# The preventive control the agent recommends for each incident type
CONTROLS = {
    "context growth": "A per-skill cap on input tokens at the gateway, and a cost check on retrieval config changes",
    "cache miss": "Keep fixed prompt text first and variable text (date, time, names) after it; alert when cache "
                  "hit rate drops 15 points",
    "model swap": "A model allowlist per skill enforced at the gateway, and a check that A/B traffic splits match "
                  "the ticket",
    "unattributed spend": "A cloud policy that blocks untagged AI resources, and all model calls through the gateway",
    "volume spike": "Retries capped with backoff, and a daily request budget per skill at the gateway",
    "rate variance": "A monthly billed-versus-contract check before invoices are approved",
    "dev runaway": "A dev budget with alerts, and an owner and stop time on every scheduled job",
}

SUMMARY_COLUMNS = ["incident", "type", "team", "skill", "owner", "estimated_excess_usd", "run_rate_excess_per_day_usd",
                   "status", "change_ticket", "control", "packet"]


def owner_of(inc, inputs):
    if inc["type"] in SPECIAL_OWNERS:
        return SPECIAL_OWNERS[inc["type"]]
    return inputs.skills[(inc["team"], inc["skill"])]["owner"]


def bridge(inc, spend):
    """Daily averages before and during the incident, split into a volume and a unit-cost effect.

    before = the 28 days that end 3 days before the start; during = the incident's own days.
      volume effect    = (requests a day during - before) x cost per request before
      unit-cost effect = (cost per request during - before) x requests a day during
    """
    team, skill = inc["team"], inc["skill"]
    before_days = [day(inc["start"], i) for i in range(3, 31)]
    during_days = days(inc["start"], inc["end"])
    req_b = statistics.mean(spend.requests(x, team, skill) for x in before_days)
    req_d = statistics.mean(spend.requests(x, team, skill) for x in during_days)
    cost_b = statistics.mean(spend.contracted(x, team, skill) for x in before_days)
    cost_d = statistics.mean(spend.contracted(x, team, skill) for x in during_days)
    cpr_b, cpr_d = cost_b / req_b, cost_d / req_d
    return {"requests_before": req_b, "requests_during": req_d, "cost_before": cost_b, "cost_during": cost_d,
            "cpr_before": cpr_b, "cpr_during": cpr_d, "volume_effect": (req_d - req_b) * cpr_b,
            "unit_cost_effect": (cpr_d - cpr_b) * req_d, "days": len(during_days)}


def what_changed(inc):
    """One line per distinct flag type, the first time it fired."""
    seen, lines = set(), []
    for f in sorted(inc["flags"], key=lambda f: f["date"]):
        key = (f["detector"], f.get("metric"), f.get("model"))
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"- {f['date'].isoformat()}, {f['detector']} detector: {f['detail']}")
    return lines[:8]


def packet_markdown(inc, spend, variance):
    """The packet, as Markdown."""
    owner = owner_of(inc, spend.inputs)
    control = CONTROLS[inc["type"]]
    still = inc["status"] in ("still running", "still billing")
    lines = [
        f"# {inc['id']}: {inc['type']}, {inc['team']} / {inc['skill']}",
        "",
        f"- **Goes to:** {owner}",
        f"- **Dates:** {inc['start'].isoformat()} to {inc['end'].isoformat()}, {inc['status']}",
        f"- **Estimated excess cost:** ${inc['excess']:,.2f}",
        f"- **Excess still running:** ${inc['run_rate_day']:,.2f} a day" if still else
        "- **Excess still running:** none, it has stopped",
        f"- **Detectors:** {', '.join(sorted({f['detector'] for f in inc['flags']}))}",
        "",
        "## What changed",
        "",
        *what_changed(inc),
        "",
        "## The bridge",
        "",
    ]
    if inc["team"] == UNTAGGED:
        lines.append(f"All ${inc['excess']:,.2f} is spend with no team tag and no gateway record, so it has no "
                     "requests to split into volume and unit cost. Every dollar of it counts as excess until an "
                     "owner is found.")
    elif inc["type"] == "rate variance":
        rows = {k: v for k, v in variance.items() if k[1] == inc["team"] and k[2] == inc["skill"]}
        token_types = sorted({k[3] for k in rows})
        lines.append(f"{len(rows)} days of {inc['skill']} {', '.join(token_types)} lines were billed above the "
                     f"contract rate, ${inc['excess']:,.2f} in all. Tokens match the gateway log, so this is "
                     "price, not usage.")
        lines += ["", "## Drafted credit request", "",
                  f"Ask the provider for a credit of ${inc['excess']:,.2f} for {inc['skill']} lines billed above the "
                  f"contract rate from {inc['start'].isoformat()} to {inc['end'].isoformat()}. Provider management "
                  "decides whether to send it."]
    else:
        b = bridge(inc, spend)
        lines += [
            "Daily averages at contract rates, the 28 days before against the incident's own days:",
            "",
            "| | Before | During |",
            "|---|---:|---:|",
            f"| Requests a day | {b['requests_before']:,.0f} | {b['requests_during']:,.0f} |",
            f"| Cost a day | ${b['cost_before']:,.2f} | ${b['cost_during']:,.2f} |",
            f"| Cost per 1,000 requests | ${b['cpr_before'] * 1000:,.2f} | ${b['cpr_during'] * 1000:,.2f} |",
            "",
            f"Of the change in daily cost, {usd(b['volume_effect'])} a day is volume (the change in requests) and "
            f"{usd(b['unit_cost_effect'])} a day is unit cost (the change in what each request costs).",
        ]
        if inc["type"] in UNIT_COST_TYPES:
            lines.append(f"The excess uses the pre-incident cost per request of ${inc['unit_cost_before'] * 1000:,.2f} "
                         "per 1,000 requests.")
    lines += ["", "## Likely cause", ""]
    ch = inc["change"]
    if ch:
        lines.append(f"Change-log entry {ch['ticket']} on {ch['date']}, {ch['team']} / {ch['skill']}: "
                     f"\"{ch['change']}\". It is the latest change on this skill in the 3 days before the "
                     "incident started. The owner confirms whether it is the cause.")
    else:
        lines.append("No change-log entry on this skill in the 3 days before it started. The cause is "
                     "unconfirmed; the owner is asked to find it.")
    lines += ["", "## Recommended preventive control", "", control, "",
              "The agent recommends only. It never changes a budget, quota, policy or provider setting.", ""]
    return "\n".join(lines)


def build_packets(incidents, spend, variance):
    """{incident id: packet markdown} and the summary rows, escalated incidents only."""
    packets, summary = {}, []
    for inc in incidents:
        if not inc["escalate"]:
            continue
        packets[inc["id"]] = packet_markdown(inc, spend, variance)
        summary.append({"incident": inc["id"], "type": inc["type"], "team": inc["team"], "skill": inc["skill"],
                        "owner": owner_of(inc, spend.inputs), "estimated_excess_usd": f"{inc['excess']:.2f}",
                        "run_rate_excess_per_day_usd": f"{inc['run_rate_day']:.2f}", "status": inc["status"],
                        "change_ticket": inc["change"]["ticket"] if inc["change"] else "",
                        "control": CONTROLS[inc["type"]], "packet": f"packets/{inc['id']}.md"})
    return packets, summary


# ---------------------------------------------------------------- checking Claude's ticket drafts
TICKET_ID = re.compile(r"\b[A-Z]{2}-\d{3,}\b")


def check_ticket(ticket_text, packet_text):
    """Problems with one ticket draft, or [] if it is clean.

    - every figure must come from the packet
    - any change ticket it names must be the one the packet links
    - if the packet links no change, the draft must say the cause is unconfirmed
    """
    problems = [f"figure not in the packet: {x}" for x in unmatched_figures(ticket_text, packet_text)]
    linked = set(TICKET_ID.findall(packet_text))
    for t in sorted(set(TICKET_ID.findall(ticket_text)) - linked):
        problems.append(f"names a change the packet doesn't link: {t}")
    if not linked and "unconfirmed" not in ticket_text.lower():
        problems.append("the packet links no change, but the draft doesn't say the cause is unconfirmed")
    return problems
