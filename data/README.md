# Sample data: Quillon Software, Inc. (fictional)

Every figure here is synthetic. Quillon is a made-up AI customer-service SaaS company that handles about 250,000
customer tickets a day. Seven teams run 12 AI skills on three clouds (Bedrock, Azure OpenAI, Vertex AI style
billing), all through an internal LLM gateway. Model names are tiers (BR-LARGE, AZ-MINI, VX-FLASH and so on), not
real products, and rate_card.csv holds illustrative contract rates, not any provider's list prices.
Data runs Sep 1 to Dec 31, 2026; the agent reports on December.

Rebuild with `python3 tools/make_sample_data.py`, then `python3 tools/reference_calc.py` for the answer keys
(both seeded, standard library only).

## Inputs (what the agent reads)
| File | What it is |
|---|---|
| gateway_usage_daily.csv | LLM gateway log: requests, input, cached input and output tokens by day, team, skill, env and model (1,464 rows) |
| aws_bedrock_cur_2026.csv | AWS CUR-style Bedrock lines, usage in 1K tokens, tags as resource_tags_user_* columns |
| azure_openai_costs_2026.csv | Azure Cost Management-style export, MM/DD/YYYY dates, 1K-token meters, tags as a JSON string |
| gcp_vertex_billing_2026.csv | GCP billing-export-style Vertex lines, usage in tokens, labels as key=value pairs |
| rate_card.csv | Contract rates per 1M input, cached input and output tokens |
| skills.csv | Team, skill, cloud, model, env, owner and approved models |
| budgets.csv | Monthly AI budget by team, Sep to Dec |
| business_volume.csv | Customer tickets handled per day |
| change_log.csv | Seven engineering changes; five explain incidents, two explain nothing |
| planned_events.csv | One approved event: the Dec 7 quarterly eval run |

## Truth files (never read by the agent, only by tests)
truth_incidents.csv holds the seven planted anomalies with their true excess cost; truth_decoys.csv holds the four
things that look odd but must not be escalated.

## Answer keys (what the tests compare against)
answer_key_tieouts.csv (22 checks, all pass), answer_key_monthly_kpis.csv, answer_key_budget_dec26.csv,
answer_key_bridge_dec26.csv, answer_key_incidents.csv and answer_key_vp_summary.csv.

`python3 tools/score_run.py output/2026-12` scores a run of the agent against these files and the truth files.
