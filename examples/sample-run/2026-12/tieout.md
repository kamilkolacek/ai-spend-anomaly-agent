# Data checks, December 2026

**15 of 15 pass.**

| Stage | Check | Expected | Got | Result | Note |
|---|---|---:|---:|---|---|
| 1 | Stage 1: Bedrock CUR total = gateway tokens at contract rates | 1,207,312.90 | 1,207,312.90 | PASS |  |
| 1 | Stage 1: Azure export total = gateway at contract + untagged spend outside the gateway | 134,281.35 | 134,281.35 | PASS | untagged 12,477.36 |
| 1 | Stage 1: Vertex export total = gateway at contract + billed-rate variance | 352,533.15 | 352,533.15 | PASS | rate variance 2,715.34 |
| 1 | Stage 1: normalized table rows = export rows | 4046 | 4046 | PASS |  |
| 1 | Stage 1: normalized total = sum of the three exports | 1,694,127.40 | 1,694,127.40 | PASS |  |
| 1 | Stage 1: tagged billing tokens = gateway tokens, every day, skill, model and token type | 0 | 0 | PASS | rows that differ |
| 1 | Stage 1: every tagged team and skill is in skills.csv | 0 | 0 | PASS |  |
| 1 | Stage 1: rows billed off the contract rate, counted two ways | 62 | 62 | PASS | VX-PRO output |
| 2 | Stage 2: spend by team and skill adds to the daily total, every day | 0 | 0 | PASS | days that differ |
| 2 | Stage 2: December AI spend | 569,435 | 569,435 | PASS |  |
| 2 | Stage 2: teams over December budget | dev-productivity, knowledge-search, sales-assistant, support-copilot, ticket-triage | dev-productivity, knowledge-search, sales-assistant, support-copilot, ticket-triage | PASS |  |
| 2 | Stage 2: spend with no team (untagged) in December has no budget | untagged | untagged | PASS |  |
| 2 | Stage 2: Nov-to-Dec walk (volume + unit cost + untagged + rate) = change in spend | 165,347.18 | 165,347.18 | PASS |  |
| 5 | Stage 5: VP note December spend = KPI table December spend | 569435.44 | 569435.44 | PASS |  |
| 5 | Stage 5: VP note incident total = sum of the escalated incidents in the incident file | 144275.51 | 144275.51 | PASS |  |

Scoring against the planted answers: `python3 tools/score_run.py output/<month>`.
