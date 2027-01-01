"""Stage 3: five detectors, grouped into incidents, sorted, typed and costed.

The detectors, each tuned to one way AI spend goes wrong (thresholds in config.py):
  1. spike       a day's cost against the same weekday over the prior four weeks, per model
  2. unit        tokens per request, cost per request or cache hit rate, last 3 days vs the 28 before
  3. mix         a model's share of a skill's requests moves, or a model not on the allowlist appears
  4. governance  untagged spend outside the gateway; dev spend on a weekend
  5. billing     a billing line's price against the contract rate card

Flags on the same skill within MERGE_GAP_DAYS join one incident. Each incident is then sorted:
planned (on the approved events list), demand-driven (spike only, cost per ticket normal), or
escalated with a type, and its excess cost is estimated with finance logic.
"""
import datetime as dt
import statistics

from . import config as C
from .data import days
from .normalize import UNTAGGED
from .zscore import robust_z

UNIT_COST_TYPES = ("model swap", "cache miss", "context growth")
def metric_change(name, before, after):
    """'input tokens per request 5,778 -> 11,540' or 'cost per 1,000 requests $9.95 -> $15.53'."""
    if name == "cpr":
        return f"cost per 1,000 requests ${before * 1000:,.2f} -> ${after * 1000:,.2f}"
    label = {"in_tpr": "input tokens per request", "out_tpr": "output tokens per request"}[name]
    return f"{label} {before:,.0f} -> {after:,.0f}"


def day(d, n):
    """The date n days before d."""
    return d - dt.timedelta(days=n)


def detection_start(spend):
    return spend.dates[0] + dt.timedelta(days=C.HISTORY_DAYS)


# ---------------------------------------------------------------- 1. spike
def spike_flags(spend):
    """A model's daily cost on a skill is well above the same weekday's normal, or brand new."""
    flags = []
    start = detection_start(spend)
    lines = sorted({k[1:] for k in spend.by_line})       # (team, skill, env, provider, model)
    for line in lines:
        team, skill, model = line[0], line[1], line[4]
        if team == UNTAGGED:
            continue                                      # untagged spend is the governance detector's job
        cost = {d: spend.by_line.get((d,) + line, 0.0) for d in spend.dates}
        for d in spend.dates:
            if d < start:
                continue
            v = cost[d]
            same_weekday = [cost.get(day(d, 7 * i), 0.0) for i in range(1, 5)]
            last_28 = [cost.get(day(d, i), 0.0) for i in range(1, 29)]
            z = robust_z(v, last_28)
            if max(last_28) == 0 and v >= C.MATERIAL_USD:
                flags.append({"date": d, "team": team, "skill": skill, "detector": "spike", "model": model,
                              "detail": f"new spend on {model}", "baseline": 0.0, "cost": v, "z": z})
                continue
            normal = statistics.median(same_weekday)
            if normal > 0 and v >= C.SPIKE_RATIO * normal and v - normal >= C.MATERIAL_USD:
                flags.append({"date": d, "team": team, "skill": skill, "detector": "spike", "model": model,
                              "detail": f"{v / normal:.1f}x same-weekday normal", "baseline": normal,
                              "cost": v, "z": z})
    return flags


# ---------------------------------------------------------------- 2. unit cost and 3. model mix
def unit_and_mix_flags(spend):
    """Per skill and day: has the cost of one request shifted, or has the model mix moved?"""
    flags = []
    start = detection_start(spend)
    for team, skill in spend.skills:
        approved = set(spend.inputs.skills[(team, skill)]["approved_models"].split("|"))
        for d in spend.dates:
            if d < start:
                continue
            last3 = [day(d, i) for i in range(0, 3)]            # today and the two days before
            prior = [day(d, i) for i in range(3, 31)]           # the 28 days before those
            flags += _unit_flags(spend, team, skill, d, last3, prior)
            flags += _mix_flags(spend, team, skill, d, last3, prior, approved)
    return flags


def _unit_flags(spend, team, skill, d, last3, prior):
    out = []
    requests_now = statistics.mean(spend.requests(x, team, skill) for x in last3)
    for name in ("in_tpr", "out_tpr", "cpr", "cache"):
        now_vals = [spend.metric(x, team, skill, name) for x in last3]
        before_vals = [spend.metric(x, team, skill, name) for x in prior]
        if None in now_vals or None in before_vals:
            continue
        now, normal = statistics.median(now_vals), statistics.median(before_vals)
        # is it worth money? (cost per request now - normal) x requests a day
        cpr_now = statistics.median(spend.metric(x, team, skill, "cpr") for x in last3)
        cpr_normal = statistics.median(spend.metric(x, team, skill, "cpr") for x in prior)
        if (cpr_now - cpr_normal) * requests_now < C.MATERIAL_USD:
            continue
        if name == "cache":
            if normal - now >= C.CACHE_DROP_PTS:
                out.append({"date": d, "team": team, "skill": skill, "detector": "unit", "metric": "cache",
                            "detail": f"cache hit rate {normal:.0%} -> {now:.0%}", "before": normal, "after": now})
        elif normal > 0 and now / normal - 1 >= C.UNIT_UP:
            out.append({"date": d, "team": team, "skill": skill, "detector": "unit", "metric": name,
                        "detail": metric_change(name, normal, now), "before": normal, "after": now})
    return out


def _mix_flags(spend, team, skill, d, last3, prior, approved):
    out = []

    def share_of(model, dates):
        total = sum(sum(spend.model_requests.get((x, team, skill), {}).values()) for x in dates)
        mine = sum(spend.model_requests.get((x, team, skill), {}).get(model, 0) for x in dates)
        return mine / total if total else 0

    models = set()
    for x in last3 + prior:
        models |= set(spend.model_requests.get((x, team, skill), {}))
    today = spend.model_requests.get((d, team, skill), {})
    for model in sorted(models):
        now, before = share_of(model, last3), share_of(model, prior)
        unapproved_today = model not in approved and today.get(model, 0) > C.UNAPPROVED_SHARE * sum(today.values())
        if unapproved_today or abs(now - before) >= C.MIX_PTS:
            note = " (not an approved model)" if model not in approved else ""
            out.append({"date": d, "team": team, "skill": skill, "detector": "mix", "model": model,
                        "detail": f"{model} share {before:.0%} -> {now:.0%}{note}", "before": before, "after": now})
    return out


# ---------------------------------------------------------------- 4. governance
def governance_flags(spend):
    """Spend nobody owns, and dev skills running up cost at the weekend."""
    flags = []
    start = detection_start(spend)
    for (d, team, skill), v in spend.by_skill.items():
        if d < start:
            continue
        if team == UNTAGGED:
            if v > C.UNTAGGED_USD:
                flags.append({"date": d, "team": team, "skill": skill, "detector": "governance",
                              "detail": f"untagged spend outside the gateway ${v:,.0f}"})
        elif spend.inputs.skills[(team, skill)]["env"] == "dev" and d.weekday() >= 5 and v > C.DEV_WEEKEND_USD:
            flags.append({"date": d, "team": team, "skill": skill, "detector": "governance",
                          "detail": f"dev weekend spend ${v:,.0f}"})
    return flags


# ---------------------------------------------------------------- 5. billing accuracy
def billing_variance(focus):
    """{(date, provider, model, token type): billed - contracted} for lines off the contract rate."""
    var = {}
    for r in focus:
        gap = r["billed"] - r["contracted"]
        if abs(gap) > C.RATE_TOLERANCE_USD:
            k = (r["date"], r["provider"], r["model"], r["token_type"])
            var[k] = var.get(k, 0.0) + gap
    return var


def billing_flags(variance):
    return [{"date": d, "team": provider, "skill": f"{model} {token_type}", "detector": "billing",
             "detail": f"billed ${v:,.2f} over contract rate"}
            for (d, provider, model, token_type), v in variance.items()]


# ---------------------------------------------------------------- incidents
def group_flags(flags):
    """Flags on the same team and skill, no more than MERGE_GAP_DAYS apart, become one incident."""
    incidents = []
    for f in sorted(flags, key=lambda f: (f["team"], f["skill"], f["date"])):
        last = incidents[-1] if incidents else None
        if last and (last["team"], last["skill"]) == (f["team"], f["skill"]) \
                and (f["date"] - last["end"]).days <= C.MERGE_GAP_DAYS:
            last["end"] = max(last["end"], f["date"])
            last["flags"].append(f)
        else:
            incidents.append({"team": f["team"], "skill": f["skill"], "start": f["date"], "end": f["date"],
                              "flags": [f]})
    return incidents


def classify(inc, spend):
    """Sets inc['type'] and inc['escalate']. The order of the checks is the order of precedence."""
    detectors = {f["detector"] for f in inc["flags"]}
    metrics = {f.get("metric") for f in inc["flags"]}
    team, skill = inc["team"], inc["skill"]
    planned = [p for p in spend.inputs.planned if (p["team"], p["skill"]) == (team, skill)
               and inc["start"] <= dt.date.fromisoformat(p["date"]) <= inc["end"]]
    if "billing" in detectors:
        kind = "rate variance"
    elif team == UNTAGGED:
        kind = "unattributed spend"
    elif planned:
        kind = "planned, pre-approved"
    elif "mix" in detectors:
        kind = "model swap"
    elif "cache" in metrics:
        kind = "cache miss"
    elif "in_tpr" in metrics or "out_tpr" in metrics:
        kind = "context growth"
    elif "governance" in detectors:
        kind = "dev runaway"
    elif is_demand_driven(inc, spend):
        kind = "demand-driven"
    else:
        kind = "volume spike"
    inc["type"] = kind
    inc["escalate"] = kind not in ("planned, pre-approved", "demand-driven")
    inc["planned_event"] = planned[0] if planned else None


def is_demand_driven(inc, spend):
    """Spikes only: did cost per customer ticket stay within DEMAND_BAND of its 28-day normal?"""
    team, skill = inc["team"], inc["skill"]
    tickets = spend.inputs.tickets

    def cost_per_ticket(x):
        return spend.contracted(x, team, skill) / tickets[x]

    for f in inc["flags"]:
        d = f["date"]
        normal = statistics.median(cost_per_ticket(day(d, i)) for i in range(1, 29))
        if abs(cost_per_ticket(d) / normal - 1) > C.DEMAND_BAND:
            return False
    return True


def pre_incident_unit_cost(spend, team, skill, start):
    """Cost per request at contract rates over the 28 days that end 3 days before the start."""
    pre = [day(start, i) for i in range(3, 31)]
    return sum(spend.contracted(x, team, skill) for x in pre) / sum(spend.requests(x, team, skill) for x in pre)


def same_weekday_normal(spend, team, skill, d):
    return statistics.median(spend.contracted(day(d, 7 * i), team, skill) for i in range(1, 5))


def estimate_excess(inc, spend, variance, last_day):
    """Excess cost, the daily excess still running, and the status.

    - unit-cost issues: actual cost - requests x the pre-incident cost per request
      (the price and mix half of a price-volume-mix bridge), from the change point to the last day
    - volume issues: actual cost - the same-weekday normal, on the flagged days
    - untagged spend and cost billed above contract count in full
    """
    team, skill = inc["team"], inc["skill"]
    flagged_days = days(inc["start"], inc["end"])
    if inc["type"] in UNIT_COST_TYPES:
        unit_cost = pre_incident_unit_cost(spend, team, skill, inc["start"])
        inc["unit_cost_before"] = unit_cost
        # back-date to the change point: the first of the days before the flag already running high
        start = inc["start"]
        for back in range(C.BACKDATE_DAYS, -1, -1):
            x = day(inc["start"], back)
            if spend.contracted(x, team, skill) / spend.requests(x, team, skill) >= unit_cost * C.BACKDATE_RATIO:
                start = x
                break
        inc["start"], inc["end"] = start, last_day
        daily = [spend.contracted(x, team, skill) - spend.requests(x, team, skill) * unit_cost
                 for x in days(start, last_day)]
        inc["excess"] = sum(daily)
        inc["run_rate_day"] = statistics.mean(daily[-7:])
        inc["status"] = "still running"
    elif inc["type"] == "unattributed spend":
        daily = [spend.billed(x, UNTAGGED, UNTAGGED) for x in flagged_days]
        inc["excess"] = sum(daily)
        inc["run_rate_day"] = statistics.mean(daily[-7:])
        inc["status"] = "still running" if inc["end"] == last_day else "stopped"
    elif inc["type"] == "rate variance":
        inc["excess"] = sum(v for (d, p, model, tt), v in variance.items()
                            if p == team and f"{model} {tt}" == skill and inc["start"] <= d <= inc["end"])
        inc["run_rate_day"] = inc["excess"] / len(flagged_days)
        inc["status"] = "still billing" if inc["end"] == last_day else "stopped"
    else:
        total = 0.0
        spike_days = set()
        for f in inc["flags"]:
            if f["detector"] == "spike":
                total += f["cost"] - f["baseline"]
                spike_days.add(f["date"])
        # a weekend dev flag with no spike that day: cost above the same-weekday normal
        for f in inc["flags"]:
            if f["detector"] == "governance" and f["date"] not in spike_days:
                total += spend.contracted(f["date"], team, skill) - same_weekday_normal(spend, team, skill, f["date"])
        inc["excess"] = total
        inc["run_rate_day"] = 0.0
        inc["status"] = "stopped"


def merge_rate_variance(incidents):
    """One rate-variance incident per provider and model, not one per token type."""
    out = []
    for inc in incidents:
        if inc["type"] == "rate variance":
            model = inc["skill"].split(" ")[0]
            same = next((m for m in out if m["type"] == "rate variance" and m["team"] == inc["team"]
                         and m["skill"] == model), None)
            if same:
                same["excess"] += inc["excess"]
                same["run_rate_day"] += inc["run_rate_day"]
                same["flags"] += inc["flags"]
                same["start"], same["end"] = min(same["start"], inc["start"]), max(same["end"], inc["end"])
                continue
            inc["skill"] = model
        out.append(inc)
    return out


def link_change(inc, changes):
    """The latest change-log entry on the same skill from CHANGE_LOOKBACK_DAYS before the start to the start."""
    hits = [ch for ch in changes if (ch["team"], ch["skill"]) == (inc["team"], inc["skill"])
            and day(inc["start"], C.CHANGE_LOOKBACK_DAYS) <= dt.date.fromisoformat(ch["date"]) <= inc["start"]]
    return hits[-1] if hits else None


def detect(spend, focus):
    """Run every detector and return (all flags, incidents ranked by excess cost)."""
    variance = billing_variance(focus)
    flags = spike_flags(spend) + unit_and_mix_flags(spend) + governance_flags(spend) + billing_flags(variance)
    incidents = group_flags(flags)
    last_day = spend.dates[-1]
    for inc in incidents:
        classify(inc, spend)
        estimate_excess(inc, spend, variance, last_day)
    incidents = sorted(merge_rate_variance(incidents), key=lambda i: -i["excess"])
    for n, inc in enumerate(incidents, 1):
        inc["id"] = f"INC-{n:02d}"
        inc["first_flag"] = min(f["date"] for f in inc["flags"])
        inc["change"] = link_change(inc, spend.inputs.changes)
        zs = [f["z"] for f in inc["flags"] if f.get("z") is not None]
        inc["max_z"] = max(zs) if zs else None
        inc["new_spend"] = any(f["detail"].startswith("new spend") for f in inc["flags"])
    return flags, incidents, variance


# ---------------------------------------------------------------- output rows
FLAG_COLUMNS = ["date", "team", "skill", "detector", "detail", "robust_z"]
INCIDENT_COLUMNS = ["incident", "type", "escalate", "team", "skill", "first_flag", "start", "end", "status",
                    "detectors", "estimated_excess_usd", "run_rate_excess_per_day_usd", "change_ticket",
                    "first_detail", "max_robust_z", "zscore_agrees"]


def zscore_text(inc):
    """The incident's highest robust z-score. New spend has no history to score against."""
    if inc["new_spend"]:
        return "new spend"
    return "" if inc["max_z"] is None else f"{inc['max_z']:.1f}"


def zscore_agrees(inc):
    """yes / no: does the second opinion agree this is unusual? Blank when no spike was scored."""
    if inc["new_spend"]:
        return "yes"
    if inc["max_z"] is None:
        return ""
    return "yes" if inc["max_z"] >= C.ZSCORE_ALERT else "no"


def flag_rows(flags):
    return [{"date": f["date"].isoformat(), "team": f["team"], "skill": f["skill"], "detector": f["detector"],
             "detail": f["detail"], "robust_z": "" if f.get("z") is None else f"{f['z']:.1f}"}
            for f in sorted(flags, key=lambda f: (f["date"], f["team"], f["skill"], f["detector"]))]


def incident_rows(incidents):
    rows = []
    for inc in incidents:
        z = inc["max_z"]
        rows.append({
            "incident": inc["id"], "type": inc["type"], "escalate": "yes" if inc["escalate"] else "no",
            "team": inc["team"], "skill": inc["skill"], "first_flag": inc["first_flag"].isoformat(),
            "start": inc["start"].isoformat(), "end": inc["end"].isoformat(), "status": inc["status"],
            "detectors": "+".join(sorted({f["detector"] for f in inc["flags"]})),
            "estimated_excess_usd": f"{inc['excess']:.2f}",
            "run_rate_excess_per_day_usd": f"{inc['run_rate_day']:.2f}",
            "change_ticket": inc["change"]["ticket"] if inc["change"] else "",
            "first_detail": inc["flags"][0]["detail"],
            "max_robust_z": zscore_text(inc),
            "zscore_agrees": zscore_agrees(inc),
        })
    return rows
