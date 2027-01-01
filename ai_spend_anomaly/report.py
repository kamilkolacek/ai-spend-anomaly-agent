"""Stage 5: the VP note and next month's forecast.

Python writes every figure. Claude writes the commentary (/vp-note) from the note's figures
only, figures.py checks it, and the note shows it only once an analyst has signed it off
with an "Approved by:" line. Until then the note says the commentary is waiting for review.
"""
import datetime as dt
import statistics

from . import config as C
from .data import days, usd, month_bounds, month_name, next_month, previous_month, to_date
from .detect import UNIT_COST_TYPES, same_weekday_normal
from .figures import unmatched_figures
from .normalize import UNTAGGED

RUNNING = ("still running", "still billing")


def overlaps(inc, month):
    first, last = month_bounds(month)
    return inc["start"] <= last and inc["end"] >= first


def excess_on(inc, spend, variance, d):
    """One escalated incident's excess cost on one day, worked out the same way as its total."""
    team, skill = inc["team"], inc["skill"]
    if not (inc["start"] <= d <= inc["end"]):
        return 0.0
    if inc["type"] in UNIT_COST_TYPES:
        return spend.contracted(d, team, skill) - spend.requests(d, team, skill) * inc["unit_cost_before"]
    if inc["type"] == "unattributed spend":
        return spend.billed(d, UNTAGGED, UNTAGGED)
    if inc["type"] == "rate variance":
        return sum(v for (dd, p, model, _tt), v in variance.items() if dd == d and p == team and model == skill)
    return max(0.0, spend.contracted(d, team, skill) - same_weekday_normal(spend, team, skill, d))


def normal_week(month):
    """The analyst's normal week for the forecast (config.NORMAL_WEEK_START), else the month's last 7 days."""
    _, last = month_bounds(month)
    start = to_date(C.NORMAL_WEEK_START[month]) if month in C.NORMAL_WEEK_START else last - dt.timedelta(days=6)
    return days(start, start + dt.timedelta(days=6))


def vp_figures(month, spend, totals, kpi_rows, budget_rows, incidents, variance):
    """The headline figures, as (label, value) pairs, and a dict of the raw numbers."""
    prev, nxt = previous_month(month), next_month(month)
    M, P, N = month_name(month), month_name(prev), month_name(nxt)
    first, last = month_bounds(month)
    this_spend, prev_spend = totals[month]["spend"], totals[prev]["spend"]
    budget = sum(v for (m, _t), v in spend.inputs.budgets.items() if m == month)
    esc = [i for i in incidents if i["escalate"] and overlaps(i, month)]
    running = [i for i in esc if i["status"] in RUNNING]
    week = normal_week(month)
    clean_day = statistics.mean(spend.day_total[d] - sum(excess_on(i, spend, variance, d) for i in esc) for d in week)
    running_day = sum(i["run_rate_day"] for i in running)
    next_days = len(days(*month_bounds(nxt)))
    kpi = {r["month"]: r for r in kpi_rows}
    raw = {"spend": this_spend, "prev_spend": prev_spend, "budget": budget, "escalated": esc, "running": running,
           "excess": sum(round(i["excess"], 2) for i in esc), "clean_day": clean_day, "running_day": running_day,
           "forecast_as_is": (clean_day + running_day) * next_days, "forecast_fixed": clean_day * next_days,
           "saving": running_day * next_days}
    week_label = f"{week[0].strftime('%b')} {week[0].day}-{week[-1].day}"
    figures = [
        (f"{M} AI spend", f"{this_spend:.2f}"),
        (f"{P} AI spend", f"{prev_spend:.2f}"),
        (f"Change vs {P}", f"{this_spend - prev_spend:.2f}"),
        (f"{M} budget", f"{budget:.0f}"),
        ("Over budget by", f"{this_spend - budget:.2f}"),
        ("Escalated incidents", str(len(esc))),
        (f"Estimated excess, all escalated incidents, {M}", f"{raw['excess']:.2f}"),
        (f"Still running at {last.strftime('%b')} {last.day}", str(len(running))),
        (f"Normal daily spend, {week_label} less incident excess", f"{clean_day:.2f}"),
        ("Running incidents' excess per day (each one's last 7 days)", f"{running_day:.2f}"),
        (f"{N} forecast as is", f"{raw['forecast_as_is']:.2f}"),
        (f"{N} forecast if the running issues are fixed", f"{raw['forecast_fixed']:.2f}"),
        ("Monthly saving from fixing them", f"{raw['saving']:.2f}"),
        (f"Tagging coverage, {M}", kpi[month]["tagging_coverage"]),
        (f"Cache hit rate, {P} -> {M}", f"{kpi[prev]['cache_hit_rate']} -> {kpi[month]['cache_hit_rate']}"),
        (f"AI cost per 1,000 tickets, {P} -> {M}",
         f"{kpi[prev]['ai_cost_per_1k_tickets_usd']} -> {kpi[month]['ai_cost_per_1k_tickets_usd']}"),
    ]
    return figures, raw


def pct(text):
    return f"{float(text):.1%}"


def vp_note_markdown(month, raw, kpi_rows, budget_rows, walk_parts, incidents, commentary=None):
    """The one-page note for a VP."""
    prev, nxt = previous_month(month), next_month(month)
    M, P, N = month_name(month), month_name(prev), month_name(nxt)
    kpi = {r["month"]: r for r in kpi_rows}
    over = [r for r in budget_rows if r["status"] == "over"]
    no_budget = [r for r in budget_rows if r["status"] == "no budget"]
    year = month[:4]
    lines = [
        f"# AI spend, {M} {year}",
        "",
        f"{M} AI spend was **${raw['spend']:,.0f}**, {usd(raw['spend'] - raw['budget'], 0)} over the "
        f"${raw['budget']:,.0f} budget and ${raw['spend'] - raw['prev_spend']:,.0f} above {P} "
        f"(${raw['prev_spend']:,.0f}). {len(raw['escalated'])} incidents cost an estimated "
        f"**${raw['excess']:,.2f}**, and {len(raw['running'])} of them were still running at month end, at "
        f"${raw['running_day']:,.2f} a day.",
        "",
        "## What drove the change",
        "",
        f"| {P} to {M} | Amount |",
        "|---|---:|",
        f"| More requests (volume) | {usd(walk_parts['volume'])} |",
        f"| Higher cost per request (unit cost) | {usd(walk_parts['unit_cost'])} |",
        f"| Untagged spend outside the gateway | {usd(walk_parts['untagged'])} |",
        f"| Billed above contract rate | {usd(walk_parts['rate'])} |",
        f"| **Total change** | **{usd(walk_parts['sum'])}** |",
        "",
        "## Incidents",
        "",
        "| Incident | Type | Team / skill | Estimated excess | Status |",
        "|---|---|---|---:|---|",
    ]
    for i in raw["escalated"]:
        lines.append(f"| {i['id']} | {i['type']} | {i['team']} / {i['skill']} | ${i['excess']:,.2f} | {i['status']} |")
    noted = [i for i in incidents if not i["escalate"] and overlaps(i, month)]
    if noted:
        lines += ["", "Noted, not escalated: " + "; ".join(
            f"{i['id']} {i['type']} on {i['team']} / {i['skill']} ({i['start'].isoformat()} to {i['end'].isoformat()})"
            for i in noted) + "."]
    lines += ["", "Still running at month end: " + "; ".join(
        f"{i['id']} {i['type']} on {i['team']} / {i['skill']}, ${i['run_rate_day']:,.2f} a day"
        for i in raw["running"]) + "." if raw["running"] else "Nothing was still running at month end."]
    lines += [
        "",
        f"## {N} forecast",
        "",
        f"- **As is:** ${raw['forecast_as_is']:,.2f}",
        f"- **If the running issues are fixed:** ${raw['forecast_fixed']:,.2f}",
        f"- **Saving from fixing them:** ${raw['saving']:,.2f}",
        "",
        f"Normal spend of ${raw['clean_day']:,.2f} a day (a normal week less incident excess), plus the running "
        f"incidents' excess, for every day of {N}.",
        "",
        "## KPIs that moved",
        "",
        f"| KPI | {P} | {M} |",
        "|---|---:|---:|",
        f"| AI cost per 1,000 tickets | ${kpi[prev]['ai_cost_per_1k_tickets_usd']} | ${kpi[month]['ai_cost_per_1k_tickets_usd']} |",
        f"| Cost per 1,000 requests | ${kpi[prev]['cost_per_1k_requests_usd']} | ${kpi[month]['cost_per_1k_requests_usd']} |",
        f"| Cache hit rate | {pct(kpi[prev]['cache_hit_rate'])} | {pct(kpi[month]['cache_hit_rate'])} |",
        f"| Tagging coverage | {pct(kpi[prev]['tagging_coverage'])} | {pct(kpi[month]['tagging_coverage'])} |",
        f"| Billed over contract | ${float(kpi[prev]['billed_over_contract_usd']):,.2f} | "
        f"${float(kpi[month]['billed_over_contract_usd']):,.2f} |",
        "",
        "## Budget",
        "",
        "| Team | Budget | Actual | Variance |",
        "|---|---:|---:|---:|",
    ]
    for r in budget_rows:
        b = float(r["budget_usd"])
        lines.append(f"| {r['team']} | {usd(b, 0) if b else 'none'} | {usd(float(r['actual_usd']))} | "
                     f"{usd(float(r['variance_usd']))} |")
    lines += ["", f"{len(over)} teams are over budget"
              + (f", and {', '.join(r['team'] for r in no_budget)} spend has no budget owner." if no_budget else ".")]
    lines += ["", "## Commentary", ""]
    if commentary:
        lines.append(commentary.strip())
    else:
        lines.append("Commentary waiting for analyst review. Run /vp-note in Claude Code, check it with "
                     "`python3 -m ai_spend_anomaly check-vp-note`, and add an \"Approved by:\" line.")
    lines += ["", "Every figure above comes from the agent's run. Drafts go nowhere until a person approves them.", ""]
    return "\n".join(lines)


def check_commentary(commentary_text, note_figures_text):
    """Problems with Claude's VP commentary, or [] if it is clean and signed off."""
    problems = [f"figure not in the VP note: {x}" for x in unmatched_figures(commentary_text, note_figures_text)]
    if not any(line.lower().startswith("approved by:") and line.split(":", 1)[1].strip()
               for line in commentary_text.splitlines()):
        problems.append("no \"Approved by:\" line with a name")
    return problems
