"""Stage 2: AI cost and usage KPIs, budget pace and the month-over-month walk.

Billed cost comes from the FOCUS table (stage 1). Requests and tokens come from the LLM
gateway log, which sees every call. Spend with no team tag has no gateway record, so it has
cost but no requests.
"""
from collections import defaultdict

from .config import TICKET_DRIVEN_TEAMS
from .data import month_bounds, month_key, previous_month, to_date
from .normalize import UNTAGGED

USAGE_FIELDS = ("requests", "input_tokens", "cached_input_tokens", "output_tokens")


def ratio(a, b):
    """a / b, or None when b is zero (a skill with no requests that day)."""
    return a / b if b else None


class Spend:
    """Spend and usage added up the ways the later stages need them."""

    def __init__(self, focus, inputs, through=None):
        self.inputs = inputs
        self.by_skill = defaultdict(float)        # (date, team, skill) -> billed cost
        self.contracted_by_skill = defaultdict(float)   # (date, team, skill) -> tokens at contract rates
        self.by_line = defaultdict(float)         # (date, team, skill, env, provider, model) -> billed cost
        self.day_total = defaultdict(float)       # date -> billed cost
        for r in focus:
            k = (r["date"], r["team"], r["skill"])
            self.by_skill[k] += r["billed"]
            self.contracted_by_skill[k] += r["contracted"]
            self.by_line[(r["date"], r["team"], r["skill"], r["env"], r["provider"], r["model"])] += r["billed"]
            self.day_total[r["date"]] += r["billed"]
        self.usage = defaultdict(lambda: dict.fromkeys(USAGE_FIELDS, 0))   # (date, team, skill) -> counts
        self.usage_by_line = {}                    # (date, team, skill, env, provider, model) -> counts
        self.model_requests = defaultdict(dict)    # (date, team, skill) -> {model: requests}
        for g in inputs.gateway:
            d = to_date(g["date"])
            if through and d > through:
                continue
            k = (d, g["team"], g["skill"])
            for f in USAGE_FIELDS:
                self.usage[k][f] += int(g[f])
            self.usage_by_line[(d, g["team"], g["skill"], g["env"], g["provider"], g["model"])] = \
                {f: int(g[f]) for f in USAGE_FIELDS}
            self.model_requests[k][g["model"]] = self.model_requests[k].get(g["model"], 0) + int(g["requests"])
        self.dates = sorted(self.day_total)
        self.skills = sorted(inputs.skills)

    # small helpers the detectors use
    def requests(self, d, team, skill):
        u = self.usage.get((d, team, skill))
        return u["requests"] if u else 0

    def contracted(self, d, team, skill):
        return self.contracted_by_skill.get((d, team, skill), 0.0)

    def billed(self, d, team, skill):
        return self.by_skill.get((d, team, skill), 0.0)

    def metric(self, d, team, skill, name):
        """One unit metric for a skill on a day, or None if it had no requests.
        in_tpr / out_tpr = input or output tokens per request, cache = cache hit rate,
        cpr = cost per request at contract rates."""
        u = self.usage.get((d, team, skill))
        if not u or not u["requests"]:
            return None
        if name == "in_tpr":
            return u["input_tokens"] / u["requests"]
        if name == "out_tpr":
            return u["output_tokens"] / u["requests"]
        if name == "cache":
            return u["cached_input_tokens"] / u["input_tokens"] if u["input_tokens"] else 0.0
        if name == "cpr":
            return self.contracted(d, team, skill) / u["requests"]
        raise ValueError(name)


# ---------------------------------------------------------------- KPI tables
def daily_kpis(spend):
    """One row per day, provider, model, team, skill and env."""
    rows = []
    for key in sorted(spend.by_line, key=lambda k: (k[0], k[4], k[5], k[1], k[2], k[3])):
        d, team, skill, env, provider, model = key
        cost = spend.by_line[key]
        u = spend.usage_by_line.get(key, dict.fromkeys(USAGE_FIELDS, 0))
        cpr, in_tpr = ratio(cost * 1000, u["requests"]), ratio(u["input_tokens"], u["requests"])
        out_tpr, cache = ratio(u["output_tokens"], u["requests"]), ratio(u["cached_input_tokens"], u["input_tokens"])
        rows.append({"date": d.isoformat(), "provider": provider, "model": model, "team": team, "skill": skill,
                     "env": env, "billed_cost_usd": f"{cost:.2f}", "requests": u["requests"],
                     "input_tokens": u["input_tokens"], "cached_input_tokens": u["cached_input_tokens"],
                     "output_tokens": u["output_tokens"],
                     "cost_per_1k_requests_usd": "" if cpr is None else f"{cpr:.4f}",
                     "input_tokens_per_request": "" if in_tpr is None else f"{in_tpr:.1f}",
                     "output_tokens_per_request": "" if out_tpr is None else f"{out_tpr:.1f}",
                     "cache_hit_rate": "" if cache is None else f"{cache:.4f}"})
    return rows


def monthly_totals(focus, spend):
    """Raw monthly sums behind the company KPIs."""
    m = defaultdict(lambda: defaultdict(float))
    for r in focus:
        x = m[month_key(r["date"])]
        x["spend"] += r["billed"]
        if r["team"] != UNTAGGED:
            x["tagged"] += r["billed"]
        if r["env"] == "dev":
            x["dev"] += r["billed"]
        if r["team"] in TICKET_DRIVEN_TEAMS:
            x["ticket_ai"] += r["billed"]
        x["rate_var"] += r["billed"] - r["contracted"]
    for (d, _t, _s), u in spend.usage.items():
        x = m[month_key(d)]
        x["requests"] += u["requests"]
        x["input"] += u["input_tokens"]
        x["cached"] += u["cached_input_tokens"]
        x["output"] += u["output_tokens"]
    for d, n in spend.inputs.tickets.items():
        if month_key(d) in m:
            m[month_key(d)]["tickets"] += n
    return m


def monthly_kpis(totals):
    """The company KPIs, one row per month."""
    rows = []
    for month in sorted(totals):
        x = totals[month]
        rows.append({
            "month": month,
            "ai_spend_usd": f"{x['spend']:.2f}",
            "requests": int(x["requests"]),
            "cost_per_1k_requests_usd": f"{x['spend'] / x['requests'] * 1000:.2f}",
            "cost_per_1m_tokens_usd": f"{x['spend'] / (x['input'] + x['output']) * 1e6:.4f}",
            "cache_hit_rate": f"{x['cached'] / x['input']:.4f}",            # share of input tokens from the cache
            "tagging_coverage": f"{x['tagged'] / x['spend']:.4f}",          # share of spend with a team tag
            "dev_share": f"{x['dev'] / x['spend']:.4f}",                    # dev and test spend share
            "ai_cost_per_1k_tickets_usd": f"{x['ticket_ai'] / x['tickets'] * 1000:.2f}",
            "billed_over_contract_usd": f"{x['rate_var']:.2f}",
        })
    return rows


def budget_vs_actual(spend, month):
    """Spend against budget by team for one month. Untagged spend has no budget."""
    actual = defaultdict(float)
    for (d, team, _s), v in spend.by_skill.items():
        if month_key(d) == month:
            actual[team] += v
    rows = []
    for team in sorted(actual):
        b = spend.inputs.budgets.get((month, team), 0.0)
        rows.append({"team": team, "budget_usd": f"{b:.0f}", "actual_usd": f"{actual[team]:.2f}",
                     "variance_usd": f"{actual[team] - b:.2f}",
                     "variance_pct": f"{(actual[team] - b) / b:.4f}" if b else "",
                     "status": "no budget" if not b else ("over" if actual[team] > b else "within")})
    return rows


def spend_walk(spend, totals, month):
    """Last month to this month, split per skill into a volume effect and a unit-cost effect.

    Both are at contract rates, so the two leftover lines are spend with no team tag and
    spend billed above the contract rate:
      volume effect    = (requests now - requests before) x cost per request before
      unit-cost effect = (cost per request now - before) x requests now
    """
    prev = previous_month(month)
    contracted = defaultdict(float)
    reqs = defaultdict(int)
    for (d, t, s), v in spend.contracted_by_skill.items():
        contracted[(month_key(d), t, s)] += v
    for (d, t, s), u in spend.usage.items():
        reqs[(month_key(d), t, s)] += u["requests"]
    rows, vol_total, unit_total = [], 0.0, 0.0
    for t, s in spend.skills:
        cn, cd = contracted[(prev, t, s)], contracted[(month, t, s)]
        rn, rd = reqs[(prev, t, s)], reqs[(month, t, s)]
        un, ud = cn / rn, cd / rd
        vol, unit = (rd - rn) * un, (ud - un) * rd
        vol_total += vol
        unit_total += unit
        rows.append({"line": f"{t} / {s}", "prev_usd": f"{cn:.2f}", "this_usd": f"{cd:.2f}",
                     "volume_effect_usd": f"{vol:.2f}", "unit_cost_effect_usd": f"{unit:.2f}"})
    untagged = {m: sum(v for (d, t, _s), v in spend.by_skill.items() if month_key(d) == m and t == UNTAGGED)
                for m in (prev, month)}
    rows.append({"line": "untagged spend outside the gateway", "prev_usd": f"{untagged[prev]:.2f}",
                 "this_usd": f"{untagged[month]:.2f}", "volume_effect_usd": "", "unit_cost_effect_usd": ""})
    rv_prev, rv_now = totals[prev]["rate_var"], totals[month]["rate_var"]
    rows.append({"line": "billed above contract rate", "prev_usd": f"{rv_prev:.2f}", "this_usd": f"{rv_now:.2f}",
                 "volume_effect_usd": "", "unit_cost_effect_usd": ""})
    rows.append({"line": "TOTAL", "prev_usd": f"{totals[prev]['spend']:.2f}", "this_usd": f"{totals[month]['spend']:.2f}",
                 "volume_effect_usd": f"{vol_total:.2f}", "unit_cost_effect_usd": f"{unit_total:.2f}"})
    walk_sum = vol_total + unit_total + (untagged[month] - untagged[prev]) + (rv_now - rv_prev)
    parts = {"volume": vol_total, "unit_cost": unit_total, "untagged": untagged[month] - untagged[prev],
             "rate": rv_now - rv_prev, "sum": walk_sum}
    return rows, parts


def month_dates(spend, month):
    first, last = month_bounds(month)
    return [d for d in spend.dates if first <= d <= last]
