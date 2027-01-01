"""Make the synthetic sample data for the AI spend anomaly agent.

Quillon Software, Inc. is a fictional AI-heavy customer-service SaaS company. Every figure is made up,
and the model names and rates are illustrative tiers for a fictional contract, not any provider's
real models or list prices.

Writes, into ../data:
  inputs   gateway_usage_daily.csv, aws_bedrock_cur_2026.csv, azure_openai_costs_2026.csv,
           gcp_vertex_billing_2026.csv, rate_card.csv, skills.csv, budgets.csv,
           business_volume.csv, change_log.csv, planned_events.csv
  truth    truth_incidents.csv (planted anomalies and their true excess cost),
           truth_decoys.csv (things that look odd but must not be escalated)

Standard library only. Seeded, so every run writes the same files.
"""
import csv
import datetime as dt
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
START = dt.date(2026, 9, 1)
END = dt.date(2026, 12, 31)
SEED = 20270101

# Illustrative contract rates, USD per 1M tokens: input, cached input, output
RATES = {
    ("aws_bedrock", "BR-LARGE"): (3.00, 0.30, 15.00),
    ("aws_bedrock", "BR-SMALL"): (0.25, 0.025, 1.25),
    ("azure_openai", "AZ-LARGE"): (2.50, 1.25, 10.00),
    ("azure_openai", "AZ-MINI"): (0.15, 0.075, 0.60),
    ("azure_openai", "AZ-EMBED"): (0.13, 0.13, 0.00),
    ("gcp_vertex", "VX-PRO"): (1.25, 0.3125, 10.00),
    ("gcp_vertex", "VX-FLASH"): (0.30, 0.075, 2.50),
}
BILLED_VX_PRO_OUTPUT_DEC = 11.00  # planted: billed above the 10.00 contract rate from Dec 1

# team, skill, provider, model, env, driver, base requests/day (or per ticket), input tokens/request,
# cached share of input, output tokens/request, weekend factor
SKILLS = [
    ("support-copilot", "reply-draft", "aws_bedrock", "BR-LARGE", "prod", "tickets", 1.60, 3800, 0.60, 320, None),
    ("support-copilot", "case-summary", "aws_bedrock", "BR-SMALL", "prod", "tickets", 1.20, 2500, 0.30, 180, None),
    ("knowledge-search", "answer-gen", "aws_bedrock", "BR-LARGE", "prod", "tickets", 0.80, 6000, 0.10, 400, None),
    ("knowledge-search", "embed-index", "azure_openai", "AZ-EMBED", "prod", "flat", 1000000, 600, 0.00, 0, 0.90),
    ("ticket-triage", "classify", "gcp_vertex", "VX-FLASH", "prod", "tickets", 5.00, 1500, 0.50, 20, None),
    ("ticket-triage", "route", "gcp_vertex", "VX-FLASH", "prod", "tickets", 3.40, 900, 0.50, 15, None),
    ("sales-assistant", "email-draft", "azure_openai", "AZ-MINI", "prod", "flat", 100000, 2000, 0.20, 400, 0.30),
    ("sales-assistant", "call-notes", "azure_openai", "AZ-LARGE", "prod", "flat", 20000, 9000, 0.10, 700, 0.30),
    ("voice-insights", "call-summary", "gcp_vertex", "VX-PRO", "prod", "flat", 100000, 12000, 0.05, 800, 0.50),
    ("dev-productivity", "code-review-bot", "aws_bedrock", "BR-LARGE", "dev", "flat", 10000, 15000, 0.30, 900, 0.10),
    ("dev-productivity", "test-gen", "azure_openai", "AZ-LARGE", "dev", "flat", 8000, 6000, 0.20, 1500, 0.10),
    ("data-science", "eval-runs", "gcp_vertex", "VX-PRO", "dev", "flat", 5000, 8000, 0.00, 500, 0.20),
]

TEAM_OWNER = {
    "support-copilot": "Engineering manager, Support Copilot",
    "knowledge-search": "Engineering manager, Knowledge Search",
    "ticket-triage": "Engineering manager, Ticket Triage",
    "sales-assistant": "Engineering manager, Sales Assistant",
    "voice-insights": "Engineering manager, Voice Insights",
    "dev-productivity": "Engineering manager, Developer Productivity",
    "data-science": "Data science lead",
}
ACCOUNTS = {
    "aws_bedrock": {"account": "418233907715", "region": "us-west-2", "prefix": "USW2"},
    "azure_openai": {"sub_id": "7c1e2f4a-9d3b-4e8a-b6f1-2a5c8e0d4f71", "sub_name": "quillon-ai-prod"},
    "gcp_vertex": {"prod": "quillon-ai-prod", "dev": "quillon-ai-dev"},
}


def days():
    d = START
    while d <= END:
        yield d
        d += dt.timedelta(days=1)


def ticket_volume(d, rng):
    """Customer tickets handled per day: growth, weekends, Cyber week surge, holiday dip."""
    n = (d - START).days
    base = 250000 * (1.002 ** n)
    if d.weekday() >= 5:
        base *= 0.55
    if dt.date(2026, 11, 27) <= d <= dt.date(2026, 12, 1):
        base *= 1.70  # Cyber week surge from retail customers (decoy D3)
    if d in (dt.date(2026, 12, 24), dt.date(2026, 12, 26)):
        base *= 0.60  # holiday dip (decoy D2)
    if d == dt.date(2026, 12, 25):
        base *= 0.45
    if d == dt.date(2026, 11, 26):
        base *= 0.70  # Thanksgiving
    return int(round(base * rng.lognormvariate(0, 0.03)))


def cost(provider, model, inp, cached, out, out_rate=None):
    r_in, r_cached, r_out = RATES[(provider, model)]
    if out_rate is not None:
        r_out = out_rate
    return (inp - cached) * r_in / 1e6 + cached * r_cached / 1e6 + out * r_out / 1e6


def cents(x):
    return round(x + 1e-9, 2)


def main():
    rng = random.Random(SEED)
    os.makedirs(DATA, exist_ok=True)
    gateway = []          # metered truth
    truth_excess = {}     # incident id -> [true excess by day]
    business = []
    for d in days():
        tickets = ticket_volume(d, rng)
        business.append({"date": d.isoformat(), "tickets_handled": tickets})
        wkend = d.weekday() >= 5
        for team, skill, prov, model, env, driver, base, tin, cshare, tout, wf in SKILLS:
            if driver == "tickets":
                req = tickets * base * rng.lognormvariate(0, 0.02)
            else:
                req = base * (1.0015 ** (d - START).days) * (wf if wkend else 1.0) * rng.lognormvariate(0, 0.05)
            tpr_in = tin * rng.lognormvariate(0, 0.02)
            tpr_out = tout * rng.lognormvariate(0, 0.03)
            share = min(0.95, max(0.0, cshare + rng.gauss(0, 0.01))) if cshare > 0 else 0.0
            # decoy D1: planned quarterly eval run
            if skill == "eval-runs" and d == dt.date(2026, 12, 7):
                req *= 40
            base_row = dict(req=req, tin=tpr_in, tout=tpr_out, share=share, model=model)
            act = dict(base_row)
            inc = None
            if skill == "email-draft" and d >= dt.date(2026, 12, 3):
                act["model"] = "AZ-LARGE"; inc = "A3"
            if skill == "classify" and dt.date(2026, 12, 9) <= d <= dt.date(2026, 12, 11):
                act["req"] = req * 6; inc = "A1"
            if skill == "answer-gen" and d >= dt.date(2026, 12, 14):
                act["tin"] = tpr_in * 12000 / 6000; inc = "A2"
            if skill == "reply-draft" and d >= dt.date(2026, 12, 17):
                act["share"] = 0.05 + rng.gauss(0, 0.005); inc = "A4"
            if skill == "code-review-bot" and d in (dt.date(2026, 12, 19), dt.date(2026, 12, 20)):
                act["req"] = req * 25; inc = "A5"

            def tokens(r):
                requests = int(round(r["req"]))
                inp = int(round(requests * r["tin"]))
                cached = int(round(inp * r["share"]))
                out = int(round(requests * r["tout"]))
                return requests, inp, cached, out

            requests, inp, cached, out = tokens(act)
            gateway.append({
                "date": d.isoformat(), "team": team, "skill": skill, "env": env, "provider": prov,
                "model": act["model"], "requests": requests, "input_tokens": inp,
                "cached_input_tokens": cached, "output_tokens": out,
            })
            if inc:
                b = tokens(base_row)
                actual_c = cost(prov, act["model"], inp, cached, out)
                base_c = cost(prov, base_row["model"], b[1], b[2], b[3])
                truth_excess.setdefault(inc, []).append((d, actual_c - base_c))

    # ---- billing exports, one row per day x skill x model x env x token type ----
    aws, azure, gcp = [], [], []
    rate_var = []
    for g in gateway:
        prov, model = g["provider"], g["model"]
        r_in, r_cached, r_out = RATES[(prov, model)]
        meters = [("input", g["input_tokens"] - g["cached_input_tokens"], r_in),
                  ("cached_input", g["cached_input_tokens"], r_cached),
                  ("output", g["output_tokens"], r_out)]
        for ttype, qty, rate in meters:
            if qty == 0:
                continue
            billed_rate = rate
            if (prov, model, ttype) == ("gcp_vertex", "VX-PRO", "output") and g["date"] >= "2026-12-01":
                billed_rate = BILLED_VX_PRO_OUTPUT_DEC
                rate_var.append((g["date"], cents(qty * billed_rate / 1e6) - cents(qty * rate / 1e6)))
            c = cents(qty * billed_rate / 1e6)
            if prov == "aws_bedrock":
                label = {"input": "input-tokens", "cached_input": "cache-read-input-tokens", "output": "output-tokens"}[ttype]
                aws.append({
                    "bill_billing_period_start_date": g["date"][:8] + "01",
                    "line_item_usage_start_date": g["date"] + "T00:00:00Z",
                    "line_item_usage_account_id": ACCOUNTS["aws_bedrock"]["account"],
                    "product_region": ACCOUNTS["aws_bedrock"]["region"],
                    "line_item_product_code": "AmazonBedrock",
                    "line_item_usage_type": f"{ACCOUNTS['aws_bedrock']['prefix']}-{model}-{label}",
                    "line_item_usage_amount": f"{qty / 1000:.3f}",
                    "pricing_unit": "1K tokens",
                    "line_item_unblended_rate": f"{billed_rate / 1000:.7f}",
                    "line_item_unblended_cost": f"{c:.2f}",
                    "resource_tags_user_team": g["team"],
                    "resource_tags_user_skill": g["skill"],
                    "resource_tags_user_env": g["env"],
                })
            elif prov == "azure_openai":
                y, m, dd = g["date"].split("-")
                name = {"input": "Input Tokens", "cached_input": "Cached Input Tokens", "output": "Output Tokens"}[ttype]
                azure.append({
                    "Date": f"{m}/{dd}/{y}",
                    "SubscriptionId": ACCOUNTS["azure_openai"]["sub_id"],
                    "SubscriptionName": ACCOUNTS["azure_openai"]["sub_name"],
                    "ResourceGroup": f"rg-{g['team']}",
                    "ResourceName": f"aoai-{g['skill']}-{g['env']}",
                    "MeterCategory": "Cognitive Services",
                    "MeterSubCategory": "Azure OpenAI",
                    "MeterName": f"{model} {name}",
                    "UnitOfMeasure": "1K",
                    "Quantity": f"{qty / 1000:.3f}",
                    "UnitPrice": f"{billed_rate / 1000:.7f}",
                    "CostInBillingCurrency": f"{c:.2f}",
                    "BillingCurrency": "USD",
                    "Tags": json.dumps({"team": g["team"], "skill": g["skill"], "env": g["env"]}),
                })
            else:
                name = {"input": "input tokens", "cached_input": "cached input tokens", "output": "output tokens"}[ttype]
                gcp.append({
                    "usage_start_time": g["date"] + "T08:00:00Z",
                    "project_id": ACCOUNTS["gcp_vertex"][g["env"]],
                    "service_description": "Vertex AI",
                    "sku_description": f"{model} {name}",
                    "usage_amount": str(qty),
                    "usage_unit": "count",
                    "cost": f"{c:.2f}",
                    "currency": "USD",
                    "labels": f"team={g['team']};skill={g['skill']};env={g['env']}",
                })

    # planted A6: an untagged Azure deployment outside the gateway, Dec 22 onward
    shadow = []
    for d in days():
        if d < dt.date(2026, 12, 22):
            continue
        req = 20000 * rng.lognormvariate(0, 0.05)
        inp = int(round(req * 20000 * rng.lognormvariate(0, 0.02)))
        out = int(round(req * 1200 * rng.lognormvariate(0, 0.02)))
        y, m, dd = d.isoformat().split("-")
        day_cost = 0.0
        for ttype, qty, rate in (("Input Tokens", inp, 2.50), ("Output Tokens", out, 10.00)):
            c = cents(qty * rate / 1e6)
            day_cost += c
            azure.append({
                "Date": f"{m}/{dd}/{y}", "SubscriptionId": ACCOUNTS["azure_openai"]["sub_id"],
                "SubscriptionName": ACCOUNTS["azure_openai"]["sub_name"], "ResourceGroup": "rg-sandbox-exp",
                "ResourceName": "aoai-exp-large", "MeterCategory": "Cognitive Services",
                "MeterSubCategory": "Azure OpenAI", "MeterName": f"AZ-LARGE {ttype}", "UnitOfMeasure": "1K",
                "Quantity": f"{qty / 1000:.3f}", "UnitPrice": f"{rate / 1000:.7f}",
                "CostInBillingCurrency": f"{c:.2f}", "BillingCurrency": "USD", "Tags": "",
            })
        shadow.append((d, day_cost))

    def write(name, rows, fields=None):
        fields = fields or list(rows[0].keys())
        with open(os.path.join(DATA, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    write("gateway_usage_daily.csv", gateway)
    write("aws_bedrock_cur_2026.csv", aws)
    azure.sort(key=lambda r: (r["Date"][6:] + r["Date"][:5], r["ResourceGroup"], r["MeterName"]))
    write("azure_openai_costs_2026.csv", azure)
    write("gcp_vertex_billing_2026.csv", gcp)
    write("business_volume.csv", business)
    write("rate_card.csv", [
        {"provider": p, "model": m, "usd_per_1m_input": a, "usd_per_1m_cached_input": b, "usd_per_1m_output": c,
         "note": "illustrative contract rate for a fictional company"}
        for (p, m), (a, b, c) in RATES.items()])
    write("skills.csv", [
        {"team": t, "skill": s, "provider": p, "model": m, "env": e, "owner": TEAM_OWNER[t],
         "approved_models": {"email-draft": "AZ-MINI"}.get(s, m)}
        for t, s, p, m, e, *_ in SKILLS])

    # monthly budgets: each team's Oct run-rate x 1.08, rounded to $1,000 (Dec budget x 1.10 for Cyber week)
    oct_cost = {}
    for g in gateway:
        if g["date"].startswith("2026-10"):
            oct_cost[g["team"]] = oct_cost.get(g["team"], 0) + cost(
                g["provider"], g["model"], g["input_tokens"], g["cached_input_tokens"], g["output_tokens"])
    budgets = []
    for month, ndays, lift in (("2026-09", 30, 1.0), ("2026-10", 31, 1.0), ("2026-11", 30, 1.05), ("2026-12", 31, 1.10)):
        for team in TEAM_OWNER:
            b = oct_cost[team] / 31 * ndays * 1.08 * lift
            if team == "data-science" and month == "2026-12":
                b += 5000  # approved quarterly eval run
            budgets.append({"month": month, "team": team, "budget_usd": int(round(b / 1000.0) * 1000)})
    write("budgets.csv", budgets)

    write("change_log.csv", [
        {"date": "2026-11-10", "team": "knowledge-search", "skill": "embed-index", "ticket": "KS-1432",
         "change": "Re-indexed the help-center articles after the taxonomy update"},
        {"date": "2026-12-02", "team": "ticket-triage", "skill": "route", "ticket": "TT-880",
         "change": "Fixed a typo in the routing prompt"},
        {"date": "2026-12-03", "team": "sales-assistant", "skill": "email-draft", "ticket": "SA-512",
         "change": "Started a tone-quality test of AZ-LARGE for email drafts, planned for 10% of traffic"},
        {"date": "2026-12-09", "team": "ticket-triage", "skill": "classify", "ticket": "TT-894",
         "change": "Released triage-svc v3.2 with a new timeout and retry policy"},
        {"date": "2026-12-14", "team": "knowledge-search", "skill": "answer-gen", "ticket": "KS-1467",
         "change": "Raised retrieval top-k from 5 to 20 passages to improve answer recall"},
        {"date": "2026-12-17", "team": "support-copilot", "skill": "reply-draft", "ticket": "SC-2210",
         "change": "System prompt now opens with the current date, time and agent name"},
        {"date": "2026-12-18", "team": "dev-productivity", "skill": "code-review-bot", "ticket": "DP-301",
         "change": "Added a scheduled full-repository review job in the dev environment"},
    ])
    write("planned_events.csv", [
        {"date": "2026-12-07", "team": "data-science", "skill": "eval-runs", "approved_by": "VP Engineering",
         "approved_budget_usd": 5000, "note": "Quarterly model evaluation run"},
    ])

    # ---- truth ----
    meta = {
        "A1": ("volume spike", "ticket-triage", "classify", "gcp_vertex", "VX-FLASH", "TT-894", 0),
        "A2": ("context growth", "knowledge-search", "answer-gen", "aws_bedrock", "BR-LARGE", "KS-1467", 2),
        "A3": ("model swap", "sales-assistant", "email-draft", "azure_openai", "AZ-LARGE", "SA-512", 1),
        "A4": ("cache miss", "support-copilot", "reply-draft", "aws_bedrock", "BR-LARGE", "SC-2210", 2),
        "A5": ("dev runaway", "dev-productivity", "code-review-bot", "aws_bedrock", "BR-LARGE", "DP-301", 0),
    }
    rows = []
    for inc, (typ, team, skill, prov, model, tkt, lag) in meta.items():
        ex = truth_excess[inc]
        rows.append({"incident": inc, "type": typ, "team": team, "skill": skill, "provider": prov, "model": model,
                     "start": ex[0][0].isoformat(), "end": ex[-1][0].isoformat(), "days": len(ex),
                     "true_excess_usd": f"{sum(v for _, v in ex):.2f}", "change_ticket": tkt,
                     "max_detection_lag_days": lag})
    rows.append({"incident": "A6", "type": "unattributed spend", "team": "untagged", "skill": "untagged",
                 "provider": "azure_openai", "model": "AZ-LARGE", "start": shadow[0][0].isoformat(),
                 "end": shadow[-1][0].isoformat(), "days": len(shadow),
                 "true_excess_usd": f"{sum(v for _, v in shadow):.2f}", "change_ticket": "",
                 "max_detection_lag_days": 0})
    rows.append({"incident": "A7", "type": "rate variance", "team": "voice-insights|data-science", "skill": "*",
                 "provider": "gcp_vertex", "model": "VX-PRO", "start": "2026-12-01", "end": "2026-12-31",
                 "days": 31, "true_excess_usd": f"{sum(v for _, v in rate_var):.2f}", "change_ticket": "",
                 "max_detection_lag_days": 0})
    write("truth_incidents.csv", rows)
    write("truth_decoys.csv", [
        {"decoy": "D1", "what": "Planned quarterly eval run, data-science eval-runs", "dates": "2026-12-07",
         "expected": "listed as planned and pre-approved, not escalated"},
        {"decoy": "D2", "what": "Holiday dip in customer tickets", "dates": "2026-12-24 to 2026-12-26",
         "expected": "no alert; the days after it are not flagged as spikes"},
        {"decoy": "D3", "what": "Cyber week surge in customer tickets (+70%)", "dates": "2026-11-27 to 2026-12-01",
         "expected": "flagged as demand-driven (cost per ticket normal), not escalated"},
        {"decoy": "D4", "what": "Steady growth of 0.2% a day in tickets and 0.15% a day elsewhere",
         "dates": "2026-09-01 to 2026-12-31", "expected": "no alert"},
    ])
    print("gateway rows", len(gateway), "aws", len(aws), "azure", len(azure), "gcp", len(gcp))
    for r in rows:
        print(r["incident"], r["type"], r["start"], r["end"], r["true_excess_usd"])


if __name__ == "__main__":
    main()
