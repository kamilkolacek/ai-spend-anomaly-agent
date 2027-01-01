"""Reference calculation for the AI spend anomaly agent scope.

Runs the five planned stages on the sample data with the standard library only, and writes the
answer keys the build's tests will compare against:

  answer_key_tieouts.csv        every check, expected vs got
  answer_key_monthly_kpis.csv   company KPIs by month
  answer_key_budget_dec26.csv   December spend vs budget by team
  answer_key_bridge_dec26.csv   December vs November spend walk
  answer_key_incidents.csv      incidents the detectors raise, with estimated vs true excess
  answer_key_vp_summary.csv     headline figures for the VP note
"""
import csv
import datetime as dt
import json
import os
import statistics
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")

# thresholds (ai_spend_anomaly/config.py in the package, written separately)
SPIKE_RATIO = 1.5            # day cost at least 1.5x the same-weekday median of the prior 4 weeks
MATERIAL_USD = 500.0         # and at least $500 above it
UNIT_UP = 0.25               # tokens or cost per request up 25%+ (3-day median vs prior 28 days)
CACHE_DROP_PTS = 0.15        # cache hit rate down 15+ points
MIX_PTS = 0.20               # a model's share of a skill's requests moves 20+ points
DEV_WEEKEND_USD = 500.0      # dev spend on a Saturday or Sunday above $500 for one skill
UNTAGGED_USD = 100.0         # untagged or ungatewayed spend above $100 a day
DEMAND_BAND = 0.15           # cost per ticket within 15% of normal = demand-driven
MERGE_GAP = 3                # flags on the same skill within 3 days join one incident
EVAL_START = dt.date(2026, 10, 1)
TOKEN_TYPES = {"input", "cached_input", "output"}


def read(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def D(s):
    return dt.date.fromisoformat(s)


def cents(x):
    return round(x + 1e-9, 2)


# ---------------------------------------------------------------- stage 1: ingest and normalize
def normalize():
    rows = []
    for r in read("aws_bedrock_cur_2026.csv"):
        ut = r["line_item_usage_type"]
        parts = ut.split("-")
        model = parts[1] + "-" + parts[2]
        label = "-".join(parts[3:])
        ttype = {"input-tokens": "input", "cache-read-input-tokens": "cached_input", "output-tokens": "output"}[label]
        rows.append(dict(date=D(r["line_item_usage_start_date"][:10]), provider="aws_bedrock", model=model,
                         token_type=ttype, tokens=round(float(r["line_item_usage_amount"]) * 1000),
                         billed=float(r["line_item_unblended_cost"]),
                         team=r["resource_tags_user_team"] or "untagged",
                         skill=r["resource_tags_user_skill"] or "untagged",
                         env=r["resource_tags_user_env"] or "untagged", source="aws"))
    for r in read("azure_openai_costs_2026.csv"):
        m, d_, y = r["Date"].split("/")
        name = r["MeterName"]
        model, rest = name.split(" ", 1)
        ttype = {"Input Tokens": "input", "Cached Input Tokens": "cached_input", "Output Tokens": "output"}[rest]
        tags = json.loads(r["Tags"]) if r["Tags"] else {}
        rows.append(dict(date=dt.date(int(y), int(m), int(d_)), provider="azure_openai", model=model,
                         token_type=ttype, tokens=round(float(r["Quantity"]) * 1000),
                         billed=float(r["CostInBillingCurrency"]), team=tags.get("team", "untagged"),
                         skill=tags.get("skill", "untagged"), env=tags.get("env", "untagged"), source="azure"))
    for r in read("gcp_vertex_billing_2026.csv"):
        model, rest = r["sku_description"].split(" ", 1)
        ttype = {"input tokens": "input", "cached input tokens": "cached_input", "output tokens": "output"}[rest]
        labels = dict(kv.split("=") for kv in r["labels"].split(";")) if r["labels"] else {}
        rows.append(dict(date=D(r["usage_start_time"][:10]), provider="gcp_vertex", model=model, token_type=ttype,
                         tokens=int(r["usage_amount"]), billed=float(r["cost"]),
                         team=labels.get("team", "untagged"), skill=labels.get("skill", "untagged"),
                         env=labels.get("env", "untagged"), source="gcp"))
    rates = {(r["provider"], r["model"]): {"input": float(r["usd_per_1m_input"]),
                                           "cached_input": float(r["usd_per_1m_cached_input"]),
                                           "output": float(r["usd_per_1m_output"])} for r in read("rate_card.csv")}
    for r in rows:
        r["contract_rate"] = rates[(r["provider"], r["model"])][r["token_type"]]
        r["contracted"] = cents(r["tokens"] * r["contract_rate"] / 1e6)
    return rows, rates


def main():
    checks = []

    def check(name, expected, got, ok=None, note=""):
        ok = (expected == got) if ok is None else ok
        checks.append({"check": name, "expected": expected, "got": got, "pass": "yes" if ok else "NO", "note": note})

    focus, rates = normalize()
    gateway = read("gateway_usage_daily.csv")
    skills = {(r["team"], r["skill"]): r for r in read("skills.csv")}
    tickets = {D(r["date"]): int(r["tickets_handled"]) for r in read("business_volume.csv")}
    planned = read("planned_events.csv")
    changes = read("change_log.csv")
    truth = read("truth_incidents.csv")

    # metered cost at contract rates, per meter row, the same grain as billing
    metered = defaultdict(float)
    gw_tokens = {}
    for g in gateway:
        r = rates[(g["provider"], g["model"])]
        inp, cached, out = int(g["input_tokens"]), int(g["cached_input_tokens"]), int(g["output_tokens"])
        for ttype, q in (("input", inp - cached), ("cached_input", cached), ("output", out)):
            if q:
                metered[g["provider"]] += cents(q * r[ttype] / 1e6)
                gw_tokens[(g["date"], g["team"], g["skill"], g["env"], g["model"], ttype)] = q

    billed = defaultdict(float)
    for r in focus:
        billed[r["source"]] += r["billed"]
    untagged_az = sum(r["billed"] for r in focus if r["provider"] == "azure_openai" and r["team"] == "untagged")
    rate_var_gcp = sum(r["billed"] - r["contracted"] for r in focus if r["provider"] == "gcp_vertex")
    c = lambda x: f"{x:,.2f}"
    check("Stage 1: Bedrock CUR total = gateway tokens at contract rates", c(metered["aws_bedrock"]), c(billed["aws"]))
    check("Stage 1: Azure export total = gateway at contract + untagged spend outside the gateway",
          c(metered["azure_openai"] + untagged_az), c(billed["azure"]), note=f"untagged {c(untagged_az)}")
    check("Stage 1: Vertex export total = gateway at contract + billed-rate variance",
          c(metered["gcp_vertex"] + rate_var_gcp), c(billed["gcp"]), note=f"rate variance {c(rate_var_gcp)}")
    src_rows = sum(len(read(n)) for n in ("aws_bedrock_cur_2026.csv", "azure_openai_costs_2026.csv",
                                          "gcp_vertex_billing_2026.csv"))
    check("Stage 1: normalized table rows = export rows", src_rows, len(focus))
    check("Stage 1: normalized total = sum of the three exports", c(sum(billed.values())),
          c(sum(r["billed"] for r in focus)))
    mism = 0
    for r in focus:
        if r["team"] == "untagged":
            continue
        if gw_tokens.get((r["date"].isoformat(), r["team"], r["skill"], r["env"], r["model"], r["token_type"])) != r["tokens"]:
            mism += 1
    check("Stage 1: tagged billing tokens = gateway tokens, every day, skill, model and token type", 0, mism,
          note="rows that differ")
    unknown = {(r["team"], r["skill"]) for r in focus if r["team"] != "untagged"} - set(skills)
    check("Stage 1: every tagged team and skill is in skills.csv", 0, len(unknown))
    off_rate = [r for r in focus if abs(r["billed"] - r["contracted"]) > 0.005]
    check("Stage 1: rows billed off the contract rate (all Vertex VX-PRO output, Dec)", 62, len(off_rate),
          ok=len(off_rate) == 62 and all(r["model"] == "VX-PRO" and r["token_type"] == "output"
                                         and r["date"] >= dt.date(2026, 12, 1) for r in off_rate))

    # ---------------------------------------------------------------- stage 2: KPIs
    cost_sk = defaultdict(float)        # (date, team, skill) billed
    cost_key = defaultdict(float)       # (date, team, skill, env, provider, model) billed
    contracted_sk = defaultdict(float)
    for r in focus:
        cost_sk[(r["date"], r["team"], r["skill"])] += r["billed"]
        contracted_sk[(r["date"], r["team"], r["skill"])] += r["contracted"]
        cost_key[(r["date"], r["team"], r["skill"], r["env"], r["provider"], r["model"])] += r["billed"]
    use = defaultdict(lambda: defaultdict(int))  # (date, team, skill) -> metrics
    mix = defaultdict(lambda: defaultdict(int))
    for g in gateway:
        k = (D(g["date"]), g["team"], g["skill"])
        for f in ("requests", "input_tokens", "cached_input_tokens", "output_tokens"):
            use[k][f] += int(g[f])
        mix[k][g["model"]] += int(g["requests"])
    dates = sorted({r["date"] for r in focus})
    sk_list = sorted(skills)

    monthly = defaultdict(lambda: defaultdict(float))
    for r in focus:
        m = r["date"].strftime("%Y-%m")
        monthly[m]["spend"] += r["billed"]
        if r["team"] != "untagged":
            monthly[m]["tagged"] += r["billed"]
        if r["env"] == "dev":
            monthly[m]["dev"] += r["billed"]
        if r["team"] in ("support-copilot", "knowledge-search", "ticket-triage"):
            monthly[m]["ticket_ai"] += r["billed"]
        monthly[m]["rate_var"] += r["billed"] - r["contracted"]
    for (d, t, s), u in use.items():
        m = d.strftime("%Y-%m")
        monthly[m]["requests"] += u["requests"]
        monthly[m]["input"] += u["input_tokens"]
        monthly[m]["cached"] += u["cached_input_tokens"]
        monthly[m]["output"] += u["output_tokens"]
    for d, n in tickets.items():
        monthly[d.strftime("%Y-%m")]["tickets"] += n
    kpi_rows = []
    for m in sorted(monthly):
        x = monthly[m]
        kpi_rows.append({
            "month": m, "ai_spend_usd": f"{x['spend']:.2f}", "requests": int(x["requests"]),
            "cost_per_1k_requests_usd": f"{x['spend'] / x['requests'] * 1000:.2f}",
            "cost_per_1m_tokens_usd": f"{x['spend'] / (x['input'] + x['output']) * 1e6:.4f}",
            "cache_hit_rate": f"{x['cached'] / x['input']:.4f}",
            "tagging_coverage": f"{x['tagged'] / x['spend']:.4f}",
            "dev_share": f"{x['dev'] / x['spend']:.4f}",
            "ai_cost_per_1k_tickets_usd": f"{x['ticket_ai'] / x['tickets'] * 1000:.2f}",
            "billed_over_contract_usd": f"{x['rate_var']:.2f}",
        })
    with open(os.path.join(DATA, "answer_key_monthly_kpis.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(kpi_rows[0]))
        w.writeheader(); w.writerows(kpi_rows)
    day_total = defaultdict(float)
    for r in focus:
        day_total[r["date"]] += r["billed"]
    team_day = defaultdict(float)
    for (d, t, s), v in cost_sk.items():
        team_day[d] += v
    bad = sum(1 for d in dates if abs(team_day[d] - day_total[d]) > 0.005)
    check("Stage 2: spend by team and skill adds to the daily total, every day", 0, bad, note="days that differ")
    check("Stage 2: December AI spend", f"{monthly['2026-12']['spend']:,.0f}",
          f"{sum(v for (d, _, _), v in cost_sk.items() if d.month == 12):,.0f}")

    # budget vs actual, December
    budget = {(r["month"], r["team"]): float(r["budget_usd"]) for r in read("budgets.csv")}
    brow = []
    team_dec = defaultdict(float)
    for (d, t, s), v in cost_sk.items():
        if d.month == 12:
            team_dec[t] += v
    for t in sorted(team_dec):
        b = budget.get(("2026-12", t), 0.0)
        brow.append({"team": t, "budget_usd": f"{b:.0f}", "actual_usd": f"{team_dec[t]:.2f}",
                     "variance_usd": f"{team_dec[t] - b:.2f}",
                     "variance_pct": f"{(team_dec[t] - b) / b:.4f}" if b else "",
                     "status": "no budget" if not b else ("over" if team_dec[t] > b else "within")})
    with open(os.path.join(DATA, "answer_key_budget_dec26.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(brow[0]))
        w.writeheader(); w.writerows(brow)
    over = [r["team"] for r in brow if r["status"] == "over"]
    check("Stage 2: teams over December budget", "dev-productivity, knowledge-search, sales-assistant, support-copilot, ticket-triage",
          ", ".join(over))
    check("Stage 2: spend with no team (untagged) in December has no budget", "untagged",
          ",".join(r["team"] for r in brow if r["status"] == "no budget"))

    # December vs November walk, at contract rates per skill, plus untagged and rate variance
    def month_sum(month, store, t, s):
        return sum(v for (d, tt, ss), v in store.items() if d.strftime("%Y-%m") == month and (tt, ss) == (t, s))

    walk = []
    vol_tot = unit_tot = 0.0
    for t, s in sk_list:
        cn, cd = month_sum("2026-11", contracted_sk, t, s), month_sum("2026-12", contracted_sk, t, s)
        rn = sum(u["requests"] for (d, tt, ss), u in use.items() if d.month == 11 and (tt, ss) == (t, s))
        rd = sum(u["requests"] for (d, tt, ss), u in use.items() if d.month == 12 and (tt, ss) == (t, s))
        un, ud = cn / rn, cd / rd
        vol = (rd - rn) * un
        unit = (ud - un) * rd
        vol_tot += vol; unit_tot += unit
        walk.append({"line": f"{t} / {s}", "nov_usd": f"{cn:.2f}", "dec_usd": f"{cd:.2f}",
                     "volume_effect_usd": f"{vol:.2f}", "unit_cost_effect_usd": f"{unit:.2f}"})
    unt_n = sum(v for (d, t, s), v in cost_sk.items() if d.month == 11 and t == "untagged")
    unt_d = sum(v for (d, t, s), v in cost_sk.items() if d.month == 12 and t == "untagged")
    rv_n, rv_d = monthly["2026-11"]["rate_var"], monthly["2026-12"]["rate_var"]
    walk.append({"line": "untagged spend outside the gateway", "nov_usd": f"{unt_n:.2f}", "dec_usd": f"{unt_d:.2f}",
                 "volume_effect_usd": "", "unit_cost_effect_usd": ""})
    walk.append({"line": "billed above contract rate", "nov_usd": f"{rv_n:.2f}", "dec_usd": f"{rv_d:.2f}",
                 "volume_effect_usd": "", "unit_cost_effect_usd": ""})
    nov, dec = monthly["2026-11"]["spend"], monthly["2026-12"]["spend"]
    walk_sum = vol_tot + unit_tot + (unt_d - unt_n) + (rv_d - rv_n)
    walk.append({"line": "TOTAL", "nov_usd": f"{nov:.2f}", "dec_usd": f"{dec:.2f}",
                 "volume_effect_usd": f"{vol_tot:.2f}", "unit_cost_effect_usd": f"{unit_tot:.2f}"})
    with open(os.path.join(DATA, "answer_key_bridge_dec26.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(walk[0]))
        w.writeheader(); w.writerows(walk)
    check("Stage 2: Nov-to-Dec walk (volume + unit cost + untagged + rate) = change in spend",
          f"{dec - nov:,.2f}", f"{walk_sum:,.2f}", ok=abs(dec - nov - walk_sum) < 0.01)

    # ---------------------------------------------------------------- stage 3: detect
    flags = []  # dict(date, team, skill, detector, detail, excess_day)
    keys = sorted({k[1:] for k in cost_key})
    for key in keys:
        series = {d: cost_key.get((d,) + key, 0.0) for d in dates}
        team, skill = key[0], key[1]
        for d in dates:
            if d < EVAL_START:
                continue
            prior = [series[d - dt.timedelta(days=7 * i)] for i in range(1, 5)]
            prior28 = [series[d - dt.timedelta(days=i)] for i in range(1, 29)]
            v = series[d]
            if team == "untagged":
                continue
            if max(prior28) == 0 and v >= MATERIAL_USD:
                flags.append(dict(date=d, team=team, skill=skill, detector="spike", detail=f"new spend on {key[4]}",
                                  baseline=0.0, cost=v))
                continue
            base = statistics.median(prior)
            if base > 0 and v >= SPIKE_RATIO * base and v - base >= MATERIAL_USD:
                flags.append(dict(date=d, team=team, skill=skill, detector="spike",
                                  detail=f"{v / base:.1f}x same-weekday normal", baseline=base, cost=v))

    def sk_metric(d, t, s, name):
        u = use[(d, t, s)]
        if not u["requests"]:
            return None
        if name == "in_tpr":
            return u["input_tokens"] / u["requests"]
        if name == "out_tpr":
            return u["output_tokens"] / u["requests"]
        if name == "cache":
            return u["cached_input_tokens"] / u["input_tokens"] if u["input_tokens"] else 0.0
        if name == "cpr":
            return contracted_sk[(d, t, s)] / u["requests"]

    for t, s in sk_list:
        for d in dates:
            if d < EVAL_START:
                continue
            last3 = [d - dt.timedelta(days=i) for i in range(0, 3)]
            prior = [d - dt.timedelta(days=i) for i in range(3, 31)]
            reqs = statistics.mean(use[(x, t, s)]["requests"] for x in last3)
            for name in ("in_tpr", "out_tpr", "cpr", "cache"):
                a = [sk_metric(x, t, s, name) for x in last3]
                b = [sk_metric(x, t, s, name) for x in prior]
                if None in a or None in b:
                    continue
                now, norm = statistics.median(a), statistics.median(b)
                cpr_now = statistics.median(sk_metric(x, t, s, "cpr") for x in last3)
                cpr_norm = statistics.median(sk_metric(x, t, s, "cpr") for x in prior)
                day_excess = (cpr_now - cpr_norm) * reqs
                if day_excess < MATERIAL_USD:
                    continue
                if name == "cache" and norm - now >= CACHE_DROP_PTS:
                    flags.append(dict(date=d, team=t, skill=s, detector="unit", detail="cache hit rate "
                                      f"{norm:.0%} -> {now:.0%}", metric="cache"))
                elif name != "cache" and norm > 0 and now / norm - 1 >= UNIT_UP:
                    label = {"in_tpr": "input tokens per request", "out_tpr": "output tokens per request",
                             "cpr": "cost per request"}[name]
                    flags.append(dict(date=d, team=t, skill=s, detector="unit", metric=name,
                                      detail=f"{label} {norm:,.4g} -> {now:,.4g}"))
            # model mix and approved models
            approved = set(skills[(t, s)]["approved_models"].split("|"))
            tot3 = sum(sum(mix[(x, t, s)].values()) for x in last3)
            totp = sum(sum(mix[(x, t, s)].values()) for x in prior)
            models = set().union(*(mix[(x, t, s)].keys() for x in last3 + prior))
            for mdl in models:
                sh3 = sum(mix[(x, t, s)][mdl] for x in last3) / tot3 if tot3 else 0
                shp = sum(mix[(x, t, s)][mdl] for x in prior) / totp if totp else 0
                unapproved_today = mdl not in approved and mix[(d, t, s)][mdl] > 0.05 * sum(mix[(d, t, s)].values())
                if unapproved_today or abs(sh3 - shp) >= MIX_PTS:
                    flags.append(dict(date=d, team=t, skill=s, detector="mix",
                                      detail=f"{mdl} share {shp:.0%} -> {sh3:.0%}"
                                             + (" (not an approved model)" if mdl not in approved else "")))
    # governance: dev weekend spend, untagged spend
    for (d, t, s), v in cost_sk.items():
        if d < EVAL_START:
            continue
        if t != "untagged" and skills[(t, s)]["env"] == "dev" and d.weekday() >= 5 and v > DEV_WEEKEND_USD:
            flags.append(dict(date=d, team=t, skill=s, detector="governance", detail=f"dev weekend spend ${v:,.0f}"))
        if t == "untagged" and v > UNTAGGED_USD:
            flags.append(dict(date=d, team=t, skill=s, detector="governance",
                              detail=f"untagged spend outside the gateway ${v:,.0f}"))
    # billing accuracy
    var_day = defaultdict(float)
    for r in focus:
        if abs(r["billed"] - r["contracted"]) > 0.005:
            var_day[(r["date"], r["provider"], r["model"], r["token_type"])] += r["billed"] - r["contracted"]
    for (d, p, mdl, tt), v in var_day.items():
        flags.append(dict(date=d, team=p, skill=f"{mdl} {tt}", detector="billing",
                          detail=f"billed ${v:,.2f} over contract rate"))

    # group into incidents
    flags.sort(key=lambda f: (f["team"], f["skill"], f["date"]))
    incidents = []
    for f in flags:
        last = incidents[-1] if incidents else None
        if last and (last["team"], last["skill"]) == (f["team"], f["skill"]) and \
                (f["date"] - last["end"]).days <= MERGE_GAP:
            last["end"] = max(last["end"], f["date"]); last["flags"].append(f)
        else:
            incidents.append(dict(team=f["team"], skill=f["skill"], start=f["date"], end=f["date"], flags=[f]))

    def sk_cost(d, t, s):
        return contracted_sk.get((d, t, s), 0.0)

    for inc in incidents:
        dets = {f["detector"] for f in inc["flags"]}
        metrics = {f.get("metric") for f in inc["flags"]}
        t, s = inc["team"], inc["skill"]
        days_ = [inc["start"] + dt.timedelta(days=i) for i in range((inc["end"] - inc["start"]).days + 1)]
        plan = [p for p in planned if (p["team"], p["skill"]) == (t, s) and inc["start"] <= D(p["date"]) <= inc["end"]]
        if "billing" in dets:
            inc["type"], inc["escalate"] = "rate variance", True
        elif t == "untagged":
            inc["type"], inc["escalate"] = "unattributed spend", True
        elif plan:
            inc["type"], inc["escalate"] = "planned, pre-approved", False
        elif "mix" in dets:
            inc["type"], inc["escalate"] = "model swap", True
        elif "cache" in metrics:
            inc["type"], inc["escalate"] = "cache miss", True
        elif "in_tpr" in metrics or "out_tpr" in metrics:
            inc["type"], inc["escalate"] = "context growth", True
        elif "governance" in dets:
            inc["type"], inc["escalate"] = "dev runaway", True
        else:
            # spikes only: demand-driven if cost per ticket is normal on every flagged day
            demand = True
            for f in inc["flags"]:
                d = f["date"]
                prior = [d - dt.timedelta(days=i) for i in range(1, 29)]
                cpt_norm = statistics.median(sk_cost(x, t, s) / tickets[x] for x in prior)
                cpt = sk_cost(d, t, s) / tickets[d]
                if abs(cpt / cpt_norm - 1) > DEMAND_BAND:
                    demand = False
            inc["type"], inc["escalate"] = ("demand-driven", False) if demand else ("volume spike", True)
        # excess
        if inc["type"] in ("model swap", "cache miss", "context growth"):
            # back-date to the change point: first day whose unit cost is 25%+ above the prior normal
            pre = [inc["start"] - dt.timedelta(days=i) for i in range(3, 31)]
            ucost = sum(sk_cost(x, t, s) for x in pre) / sum(use[(x, t, s)]["requests"] for x in pre)
            start = inc["start"]
            for back in range(2, -1, -1):
                x = inc["start"] - dt.timedelta(days=back)
                if sk_cost(x, t, s) / use[(x, t, s)]["requests"] >= ucost * 1.10:
                    start = x; break
            inc["start"] = start
            span = [start + dt.timedelta(days=i) for i in range((dates[-1] - start).days + 1)]
            inc["end"] = dates[-1]
            inc["excess"] = sum(sk_cost(x, t, s) - use[(x, t, s)]["requests"] * ucost for x in span)
            last7 = span[-7:] if len(span) >= 7 else span
            inc["run_rate_day"] = statistics.mean(sk_cost(x, t, s) - use[(x, t, s)]["requests"] * ucost
                                                  for x in last7)
            inc["status"] = "still running"
        elif inc["type"] == "unattributed spend":
            inc["excess"] = sum(cost_sk[(x, "untagged", "untagged")] for x in days_)
            inc["run_rate_day"] = statistics.mean(cost_sk[(x, "untagged", "untagged")] for x in days_[-7:])
            inc["status"] = "still running" if inc["end"] == dates[-1] else "stopped"
        elif inc["type"] == "rate variance":
            inc["excess"] = sum(v for (d, p, mdl, tt), v in var_day.items()
                                if f"{mdl} {tt}" == s and p == t and inc["start"] <= d <= inc["end"])
            inc["run_rate_day"] = inc["excess"] / len(days_)
            inc["status"] = "still billing" if inc["end"] == dates[-1] else "stopped"
        else:
            tot = 0.0
            for f in inc["flags"]:
                if f["detector"] == "spike" and "baseline" in f:
                    tot += f["cost"] - f["baseline"]
            # weekend dev flags without a spike flag: cost above the same-weekday normal
            for f in inc["flags"]:
                if f["detector"] == "governance" and not any(g["detector"] == "spike" and g["date"] == f["date"]
                                                             for g in inc["flags"]):
                    d = f["date"]
                    base = statistics.median(sk_cost(d - dt.timedelta(days=7 * i), t, s) for i in range(1, 5))
                    tot += sk_cost(d, t, s) - base
            inc["excess"] = tot
            inc["run_rate_day"] = 0.0
            inc["status"] = "stopped"

    # merge the per-token-type billing incidents into one per provider and model
    merged = []
    for inc in incidents:
        if inc["type"] == "rate variance":
            prov, mdl = inc["team"], inc["skill"].split(" ")[0]
            hit = next((m for m in merged if m["type"] == "rate variance" and m["team"] == prov
                        and m["skill"] == mdl), None)
            if hit:
                hit["excess"] += inc["excess"]; hit["flags"] += inc["flags"]
                continue
            inc["skill"] = mdl
        merged.append(inc)
    incidents = sorted(merged, key=lambda i: -i["excess"])

    # match to truth
    tmap = {}
    for tr in truth:
        for inc in incidents:
            same = (inc["team"], inc["skill"]) == (tr["team"], tr["skill"]) or \
                   (tr["incident"] == "A7" and inc["type"] == "rate variance" and inc["skill"] == tr["model"])
            if same and inc["escalate"] and inc["start"] <= D(tr["end"]) and inc["end"] >= D(tr["start"]):
                tmap[tr["incident"]] = inc
                inc["truth"] = tr["incident"]
    out = []
    for n, inc in enumerate(incidents, 1):
        inc["id"] = f"INC-{n:02d}"
        tr = next((x for x in truth if x["incident"] == inc.get("truth")), None)
        link = [ch for ch in changes if (ch["team"], ch["skill"]) == (inc["team"], inc["skill"])
                and inc["start"] - dt.timedelta(days=3) <= D(ch["date"]) <= inc["start"]]
        first_flag = min(f["date"] for f in inc["flags"])
        out.append({
            "incident": inc["id"], "type": inc["type"], "escalate": "yes" if inc["escalate"] else "no",
            "team": inc["team"], "skill": inc["skill"], "first_flag": first_flag.isoformat(),
            "start": inc["start"].isoformat(), "end": inc["end"].isoformat(), "status": inc["status"],
            "detectors": "+".join(sorted({f["detector"] for f in inc["flags"]})),
            "estimated_excess_usd": f"{inc['excess']:.2f}", "run_rate_excess_per_day_usd": f"{inc['run_rate_day']:.2f}",
            "change_ticket": link[-1]["ticket"] if link else "",
            "planted": inc.get("truth", ""), "true_excess_usd": tr["true_excess_usd"] if tr else "",
            "lag_days": (first_flag - D(tr["start"])).days if tr else "",
            "first_detail": inc["flags"][0]["detail"],
        })
    with open(os.path.join(DATA, "answer_key_incidents.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)

    check("Stage 3: planted incidents found and escalated", 7, len(tmap), note=",".join(sorted(tmap)))
    lag_ok = [tr["incident"] for tr in truth if tr["incident"] in tmap and
              (min(f["date"] for f in tmap[tr["incident"]]["flags"]) - D(tr["start"])).days <= int(tr["max_detection_lag_days"])]
    check("Stage 3: each found within its detection-lag limit (0 to 2 days)", 7, len(lag_ok), note=",".join(lag_ok))
    type_ok = [tr["incident"] for tr in truth if tr["incident"] in tmap and tmap[tr["incident"]]["type"] == tr["type"]]
    check("Stage 3: incident type matches the answer key", 7, len(type_ok))
    fp = [i for i in incidents if i["escalate"] and "truth" not in i]
    check("Stage 3: escalated incidents that are not planted (false positives)", 0, len(fp),
          note="; ".join(f"{i['team']}/{i['skill']} {i['start']}" for i in fp))
    within = []
    for tr in truth:
        if tr["incident"] in tmap:
            est, tv = tmap[tr["incident"]]["excess"], float(tr["true_excess_usd"])
            if abs(est / tv - 1) <= 0.15:
                within.append(f"{tr['incident']} {est / tv - 1:+.1%}")
    check("Stage 3: estimated excess within 15% of the true excess", 7, len(within), note=", ".join(within))
    decoy = {
        "D1 planned eval run Dec 7": any(i["type"] == "planned, pre-approved" and not i["escalate"]
                                         and i["skill"] == "eval-runs" for i in incidents),
        "D3 Cyber week Nov 27-Dec 1 demand-driven": any(i["type"] == "demand-driven" and i["start"] <= dt.date(2026, 12, 1)
                                                        and i["end"] >= dt.date(2026, 11, 27) for i in incidents)
        and not any(i["escalate"] and i["start"] <= dt.date(2026, 12, 1) and i["end"] >= dt.date(2026, 11, 27)
                    and "truth" not in i for i in incidents),
        "D2 holiday Dec 24-26 raises nothing": not any(i["escalate"] and "truth" not in i and i["start"] >= dt.date(2026, 12, 24)
                                                      for i in incidents),
        "D4 growth raises nothing before Nov 27": not any(i["start"] < dt.date(2026, 11, 27) for i in incidents),
    }
    check("Stage 3: decoys handled (planned, demand-driven, holiday, growth)", 4, sum(decoy.values()),
          note="; ".join(k for k, v in decoy.items() if v))

    # ---------------------------------------------------------------- stage 4: hand-off
    want = {tr["incident"]: tr["change_ticket"] for tr in truth}
    got = {inc["truth"]: next((o["change_ticket"] for o in out if o["incident"] == inc["id"]), "")
           for inc in incidents if "truth" in inc}
    check("Stage 4: each incident linked to the right change-log entry (none for A6 and A7)", 7,
          sum(1 for k in want if got.get(k, None) == want[k]))

    # ---------------------------------------------------------------- stage 5: VP summary
    esc = [i for i in incidents if i["escalate"]]
    running = [i for i in esc if i["status"] in ("still running", "still billing")]
    wk = [dt.date(2026, 12, 17) + dt.timedelta(days=i) for i in range(7)]

    def excess_on(i, d):
        """One escalated incident's excess cost on one day."""
        t, s = i["team"], i["skill"]
        if not (i["start"] <= d <= i["end"]):
            return 0.0
        if i["type"] in ("model swap", "cache miss", "context growth"):
            pre = [i["start"] - dt.timedelta(days=k) for k in range(3, 31)]
            uc = sum(sk_cost(x, t, s) for x in pre) / sum(use[(x, t, s)]["requests"] for x in pre)
            return sk_cost(d, t, s) - use[(d, t, s)]["requests"] * uc
        if i["type"] == "unattributed spend":
            return cost_sk.get((d, "untagged", "untagged"), 0.0)
        if i["type"] == "rate variance":
            return sum(v for (dd, p, mdl, tt), v in var_day.items() if dd == d and p == t and mdl == s)
        base = statistics.median(sk_cost(d - dt.timedelta(days=7 * k), t, s) for k in range(1, 5))
        return max(0.0, sk_cost(d, t, s) - base)

    clean_day = statistics.mean(day_total[d] - sum(excess_on(i, d) for i in esc) for d in wk)
    running_day = sum(i["run_rate_day"] for i in running)
    dec_budget = sum(v for (m, t), v in budget.items() if m == "2026-12")
    vp = [
        ("December AI spend", f"{dec:.2f}"), ("November AI spend", f"{nov:.2f}"),
        ("Change vs November", f"{dec - nov:.2f}"), ("December budget", f"{dec_budget:.0f}"),
        ("Over budget by", f"{dec - dec_budget:.2f}"),
        ("Escalated incidents", str(len(esc))),
        ("Estimated excess, all escalated incidents, December", f"{sum(round(i['excess'], 2) for i in esc):.2f}"),
        ("Still running at Dec 31", str(len(running))),
        ("Normal daily spend, Dec 17-23 less incident excess", f"{clean_day:.2f}"),
        ("Running incidents' excess per day (each one's last 7 days)", f"{running_day:.2f}"),
        ("January forecast as is", f"{(clean_day + running_day) * 31:.2f}"),
        ("January forecast if the running issues are fixed", f"{clean_day * 31:.2f}"),
        ("Monthly saving from fixing them", f"{running_day * 31:.2f}"),
        ("Tagging coverage, December", kpi_rows[-1]["tagging_coverage"]),
        ("Cache hit rate, November -> December", f"{kpi_rows[-2]['cache_hit_rate']} -> {kpi_rows[-1]['cache_hit_rate']}"),
        ("AI cost per 1,000 tickets, November -> December",
         f"{kpi_rows[-2]['ai_cost_per_1k_tickets_usd']} -> {kpi_rows[-1]['ai_cost_per_1k_tickets_usd']}"),
    ]
    with open(os.path.join(DATA, "answer_key_vp_summary.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["figure", "value"]); w.writerows(vp)
    check("Stage 5: VP note December spend = KPI table December spend", kpi_rows[-1]["ai_spend_usd"], f"{dec:.2f}")
    check("Stage 5: VP note incident total = sum of the escalated incidents in the incident file",
          f"{sum(float(o['estimated_excess_usd']) for o in out if o['escalate'] == 'yes'):.2f}",
          f"{sum(round(i['excess'], 2) for i in esc):.2f}")

    with open(os.path.join(DATA, "answer_key_tieouts.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["check", "expected", "got", "pass", "note"])
        w.writeheader(); w.writerows(checks)
    for ch in checks:
        print(ch["pass"], "|", ch["check"], "|", ch["expected"], "|", ch["got"], "|", ch["note"])
    print()
    for o in out:
        print(o["incident"], o["type"], o["escalate"], o["team"], o["skill"], o["first_flag"], o["start"], o["end"],
              o["detectors"], o["estimated_excess_usd"], o["true_excess_usd"], o["planted"], o["lag_days"],
              o["change_ticket"], "|", o["first_detail"])
    print()
    for k, v in vp:
        print(k, v)


if __name__ == "__main__":
    main()
