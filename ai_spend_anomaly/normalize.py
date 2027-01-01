"""Stage 1: read the three cloud bills and map them to one FOCUS-style table.

Each provider writes its bill its own way:
  - AWS Bedrock (CUR): usage in 1K tokens, the model and token type inside the usage type
    (USW2-BR-LARGE-output-tokens), tags in resource_tags_user_* columns
  - Azure OpenAI (Cost Management): MM/DD/YYYY dates, 1K-token meters ("AZ-LARGE Input Tokens"),
    tags as a JSON string
  - GCP Vertex AI (billing export): usage in single tokens, labels as team=...;skill=...;env=...

Every row comes out with the same columns, shaped like the FinOps Foundation's FOCUS spec:
charge date, provider, model, token type, tokens, billed cost, contract rate, contracted cost
and the team, skill and env tags. A row with no tags is kept as team "untagged".
"""
import json

from .data import cents, to_date

FOCUS_COLUMNS = ["charge_date", "provider", "model", "token_type", "tokens", "billed_cost", "contract_rate_per_1m",
                 "contracted_cost", "team", "skill", "env"]

UNTAGGED = "untagged"


def focus_row(date, provider, model, token_type, tokens, billed, team, skill, env):
    return {"date": date, "provider": provider, "model": model, "token_type": token_type, "tokens": tokens,
            "billed": billed, "team": team or UNTAGGED, "skill": skill or UNTAGGED, "env": env or UNTAGGED}


def parse_bedrock(rows):
    """AWS CUR lines -> FOCUS rows."""
    names = {"input-tokens": "input", "cache-read-input-tokens": "cached_input", "output-tokens": "output"}
    out = []
    for r in rows:
        # USW2-BR-LARGE-cache-read-input-tokens -> region USW2, model BR-LARGE, type cache-read-input-tokens
        parts = r["line_item_usage_type"].split("-")
        model = parts[1] + "-" + parts[2]
        token_type = names["-".join(parts[3:])]
        tokens = round(float(r["line_item_usage_amount"]) * 1000)          # billed in 1K tokens
        out.append(focus_row(to_date(r["line_item_usage_start_date"][:10]), "aws_bedrock", model, token_type, tokens,
                             float(r["line_item_unblended_cost"]), r["resource_tags_user_team"],
                             r["resource_tags_user_skill"], r["resource_tags_user_env"]))
    return out


def parse_azure(rows):
    """Azure Cost Management lines -> FOCUS rows."""
    names = {"Input Tokens": "input", "Cached Input Tokens": "cached_input", "Output Tokens": "output"}
    out = []
    for r in rows:
        month, day, year = r["Date"].split("/")                            # MM/DD/YYYY
        model, meter = r["MeterName"].split(" ", 1)                        # "AZ-LARGE Input Tokens"
        tags = json.loads(r["Tags"]) if r["Tags"] else {}
        tokens = round(float(r["Quantity"]) * 1000)                        # billed in 1K tokens
        out.append(focus_row(to_date(f"{year}-{month}-{day}"), "azure_openai", model, names[meter], tokens,
                             float(r["CostInBillingCurrency"]), tags.get("team"), tags.get("skill"), tags.get("env")))
    return out


def parse_vertex(rows):
    """GCP billing export lines -> FOCUS rows."""
    names = {"input tokens": "input", "cached input tokens": "cached_input", "output tokens": "output"}
    out = []
    for r in rows:
        model, sku = r["sku_description"].split(" ", 1)                    # "VX-PRO output tokens"
        labels = dict(kv.split("=", 1) for kv in r["labels"].split(";")) if r["labels"] else {}
        out.append(focus_row(to_date(r["usage_start_time"][:10]), "gcp_vertex", model, names[sku],
                             int(r["usage_amount"]), float(r["cost"]),                 # already single tokens
                             labels.get("team"), labels.get("skill"), labels.get("env")))
    return out


PARSERS = {"aws_bedrock": parse_bedrock, "azure_openai": parse_azure, "gcp_vertex": parse_vertex}


def normalize(inputs, through=None):
    """All three bills as one list of FOCUS rows, each with its contract rate and contracted cost.

    through: drop rows after this date (the last day of the report month)."""
    rows = []
    for provider, parse in PARSERS.items():
        rows += parse(inputs.billing_raw[provider])
    if through:
        rows = [r for r in rows if r["date"] <= through]
    for r in rows:
        r["contract_rate"] = inputs.rates[(r["provider"], r["model"])][r["token_type"]]
        r["contracted"] = cents(r["tokens"] * r["contract_rate"] / 1e6)
    return rows


def metered_cost(inputs, through=None):
    """What the gateway log says each provider should bill: its tokens at contract rates.

    Returns ({provider: cost}, {(date, team, skill, env, model, token type): tokens})."""
    cost, tokens = {}, {}
    for g in inputs.gateway:
        if through and to_date(g["date"]) > through:
            continue
        rate = inputs.rates[(g["provider"], g["model"])]
        cached = int(g["cached_input_tokens"])
        # the gateway's input count includes the cached tokens; the bill splits them out
        for token_type, q in (("input", int(g["input_tokens"]) - cached), ("cached_input", cached),
                              ("output", int(g["output_tokens"]))):
            if q:
                cost[g["provider"]] = cost.get(g["provider"], 0.0) + cents(q * rate[token_type] / 1e6)
                tokens[(g["date"], g["team"], g["skill"], g["env"], g["model"], token_type)] = q
    return cost, tokens


def focus_table(rows):
    """Rows for focus_billing.csv."""
    return [{"charge_date": r["date"].isoformat(), "provider": r["provider"], "model": r["model"],
             "token_type": r["token_type"], "tokens": r["tokens"], "billed_cost": f"{r['billed']:.2f}",
             "contract_rate_per_1m": r["contract_rate"], "contracted_cost": f"{r['contracted']:.2f}",
             "team": r["team"], "skill": r["skill"], "env": r["env"]} for r in rows]
