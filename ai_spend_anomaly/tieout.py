"""Data checks the agent runs on itself: 8 after stage 1, 5 after stage 2 and 2 after stage 5.

Each check works a figure out two ways and compares them. A failed check stops nothing on its
own, but the run prints it and tieout.md shows FAIL, so a person looks before trusting the rest.
Scoring the detectors against the planted answers is tools/score_run.py's job, not the agent's.
"""
from collections import defaultdict

from .data import month_bounds, month_key, month_name, previous_month
from .normalize import UNTAGGED, metered_cost, normalize

CHECK_COLUMNS = ["stage", "check", "expected", "got", "pass", "note"]


def money(x):
    return f"{x:,.2f}"


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, stage, name, expected, got, ok=None, note=""):
        ok = (expected == got) if ok is None else ok
        self.rows.append({"stage": stage, "check": name, "expected": expected, "got": got,
                          "pass": "yes" if ok else "NO", "note": note})

    def count(self, stage=None):
        rows = [r for r in self.rows if stage is None or r["stage"] == stage]
        return sum(r["pass"] == "yes" for r in rows), len(rows)


def stage1_checks(checks, inputs, focus, through):
    metered, gw_tokens = metered_cost(inputs, through)
    billed = defaultdict(float)
    for r in focus:
        billed[r["provider"]] += r["billed"]
    untagged_az = sum(r["billed"] for r in focus if r["provider"] == "azure_openai" and r["team"] == UNTAGGED)
    rate_var_gcp = sum(r["billed"] - r["contracted"] for r in focus if r["provider"] == "gcp_vertex")
    checks.add(1, "Stage 1: Bedrock CUR total = gateway tokens at contract rates",
               money(metered.get("aws_bedrock", 0.0)), money(billed["aws_bedrock"]))
    checks.add(1, "Stage 1: Azure export total = gateway at contract + untagged spend outside the gateway",
               money(metered.get("azure_openai", 0.0) + untagged_az), money(billed["azure_openai"]),
               note=f"untagged {money(untagged_az)}")
    checks.add(1, "Stage 1: Vertex export total = gateway at contract + billed-rate variance",
               money(metered.get("gcp_vertex", 0.0) + rate_var_gcp), money(billed["gcp_vertex"]),
               note=f"rate variance {money(rate_var_gcp)}")
    # rows and total: the whole files, read a second way (the raw cost columns)
    everything = normalize(inputs)
    raw = inputs.billing_raw
    checks.add(1, "Stage 1: normalized table rows = export rows", sum(len(v) for v in raw.values()), len(everything))
    raw_total = (sum(float(r["line_item_unblended_cost"]) for r in raw["aws_bedrock"])
                 + sum(float(r["CostInBillingCurrency"]) for r in raw["azure_openai"])
                 + sum(float(r["cost"]) for r in raw["gcp_vertex"]))
    checks.add(1, "Stage 1: normalized total = sum of the three exports", money(raw_total),
               money(sum(r["billed"] for r in everything)))
    differ = sum(1 for r in focus if r["team"] != UNTAGGED and gw_tokens.get(
        (r["date"].isoformat(), r["team"], r["skill"], r["env"], r["model"], r["token_type"])) != r["tokens"])
    checks.add(1, "Stage 1: tagged billing tokens = gateway tokens, every day, skill, model and token type", 0, differ,
               note="rows that differ")
    unknown = {(r["team"], r["skill"]) for r in focus if r["team"] != UNTAGGED} - set(inputs.skills)
    checks.add(1, "Stage 1: every tagged team and skill is in skills.csv", 0, len(unknown),
               note=", ".join(f"{t}/{s}" for t, s in sorted(unknown)))
    # off-contract rows, counted two ways: against the rounded contracted cost, and against the unrounded one
    off_a = [r for r in focus if abs(r["billed"] - r["contracted"]) > 0.005]
    off_b = [r for r in focus if abs(r["billed"] - r["tokens"] * r["contract_rate"] / 1e6) > 0.005]
    kinds = sorted({f"{r['model']} {r['token_type']}" for r in off_a})
    checks.add(1, "Stage 1: rows billed off the contract rate, counted two ways", len(off_a), len(off_b),
               note=", ".join(kinds))


def stage2_checks(checks, inputs, focus, spend, totals, budget_rows, walk_parts, month):
    first, last = month_bounds(month)
    M = month_name(month)
    team_day = defaultdict(float)
    for (d, _t, _s), v in spend.by_skill.items():
        team_day[d] += v
    bad = sum(1 for d in spend.dates if abs(team_day[d] - spend.day_total[d]) > 0.005)
    checks.add(2, "Stage 2: spend by team and skill adds to the daily total, every day", 0, bad,
               note="days that differ")
    checks.add(2, f"Stage 2: {M} AI spend", f"{totals[month]['spend']:,.0f}",
               f"{sum(v for (d, _t, _s), v in spend.by_skill.items() if first <= d <= last):,.0f}")
    # teams over budget, worked out straight from the FOCUS rows
    actual = defaultdict(float)
    for r in focus:
        if month_key(r["date"]) == month:
            actual[r["team"]] += r["billed"]
    over = sorted(t for t, v in actual.items() if inputs.budgets.get((month, t)) and v > inputs.budgets[(month, t)])
    no_budget = sorted(t for t in actual if not inputs.budgets.get((month, t)))
    checks.add(2, f"Stage 2: teams over {M} budget", ", ".join(over),
               ", ".join(r["team"] for r in budget_rows if r["status"] == "over"))
    checks.add(2, f"Stage 2: spend with no team (untagged) in {M} has no budget", ",".join(no_budget),
               ",".join(r["team"] for r in budget_rows if r["status"] == "no budget"))
    prev = previous_month(month)
    change = totals[month]["spend"] - totals[prev]["spend"]
    checks.add(2, f"Stage 2: {month_name(prev)[:3]}-to-{M[:3]} walk (volume + unit cost + untagged + rate) = change in spend",
               money(change), money(walk_parts["sum"]), ok=abs(change - walk_parts["sum"]) < 0.01)


def stage5_checks(checks, month, kpi_rows, incident_rows_out, figures, escalated_ids):
    M = month_name(month)
    value = dict(figures)
    kpi = {r["month"]: r for r in kpi_rows}
    checks.add(5, f"Stage 5: VP note {M} spend = KPI table {M} spend", kpi[month]["ai_spend_usd"],
               value[f"{M} AI spend"])
    in_file = sum(float(r["estimated_excess_usd"]) for r in incident_rows_out if r["incident"] in escalated_ids)
    checks.add(5, "Stage 5: VP note incident total = sum of the escalated incidents in the incident file",
               f"{in_file:.2f}", value[f"Estimated excess, all escalated incidents, {M}"])


def tieout_markdown(checks, month):
    passed, total = checks.count()
    lines = [f"# Data checks, {month_name(month)} {month[:4]}", "", f"**{passed} of {total} pass.**", "",
             "| Stage | Check | Expected | Got | Result | Note |", "|---|---|---:|---:|---|---|"]
    for r in checks.rows:
        lines.append(f"| {r['stage']} | {r['check']} | {r['expected']} | {r['got']} | "
                     f"{'PASS' if r['pass'] == 'yes' else 'FAIL'} | {r['note']} |")
    lines += ["", "Scoring against the planted answers: `python3 tools/score_run.py output/<month>`.", ""]
    return "\n".join(lines)
