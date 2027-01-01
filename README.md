# ai-spend-anomaly-agent

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

**An open-source Claude Code agent for AI FinOps. It reads three clouds' AI billing exports and an LLM gateway log, finds AI usage that costs more than it should, explains why in finance terms, hands engineering an investigation packet for each problem, and drafts the monthly note for a VP.**

The first of a series of AI FinOps agents, each in its own repo. All data is synthetic, for the fictional **Quillon Software, Inc.**, an AI customer-service SaaS company that runs 12 AI skills on Bedrock, Azure OpenAI and Vertex AI style billing.

> Python does the math and the detection. Claude writes the tickets and the commentary from Python's figures only. A person approves everything before it goes anywhere. The agent never changes a budget, quota or provider setting.

## Watch it run

[**AI Spend Anomaly Agent Step-by-Step Video**](media/AI%20Spend%20Anomaly%20Agent%20Step-by-Step%20Video.mp4) (2 min 30 s, narrated): one December run from the three cloud bills to the VP note, step by step. The screens are mock-ups of the repo's synthetic sample data, every figure comes from a real run of the sample, and the voice is [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (Apache 2.0) with original synthesized music.

---

## The problem

AI spend doesn't grow like cloud spend. One config change can double the cost of every request overnight, and nobody sees it until the invoice. Four things go wrong.

- **Unit cost moves, not volume.** A longer prompt, a broken prompt cache or a pricier model makes each request cost more while traffic looks normal, so volume alerts miss it.
- **Three bills, three shapes.** AWS, Azure and GCP each bill tokens in their own units, date formats and tag styles, so nobody sees one number.
- **Spend nobody owns.** An untagged deployment outside the gateway has no team and no budget.
- **Alerts cry wolf.** A planned eval run or a Black Friday surge looks like a spike, and a detector that flags those gets muted.

## Results on the sample data

Quillon's December 2026, scored against the planted answers in [`data/`](data/) by [`tools/score_run.py`](tools/score_run.py):

| Check | Result |
|---|---|
| Scope tie-outs: bills, KPIs, detection, hand-off, VP note | **22 of 22** pass, check by check as in the answer key |
| Planted issues found and escalated | **7 of 7**, each on the day it started |
| False alarms | **0** |
| Decoys left alone: a planned eval run, Cyber week, the holiday dip, steady growth | **4 of 4** |
| Estimated excess against the true excess | every issue within **2.1%** |
| Right change-log entry linked (and none where there is none) | **7 of 7**, skipping the two decoy entries |
| Monthly KPIs, budget, walk, incidents and VP figures | **identical** to the answer keys |

What the run says:

- **December AI spend was $569,435**, $118,435 over the $451,000 budget and $165,347 above November. Only $30,763 of the rise is more requests; $119,391 is each request costing more, $12,477 is untagged spend and $2,715 is billing above contract.
- **Seven incidents cost an estimated $144,275.51.** The biggest: answer-gen's prompts doubled after a retrieval change ($60,555), reply-draft's prompt cache fell from 60% to 5% after a prompt change ($35,784), and a model test meant for 10% of email drafts took all of them ($22,604).
- **Five were still running at month end**, at $7,628.74 a day. January comes to $666,251 as is, or $429,760 if they are fixed: a saving of $236,491.
- **AI cost per 1,000 customer tickets** went from $37.43 to $49.97 while ticket volume only grew.

The saved ticket drafts and commentary in [`examples/sample-run/`](examples/sample-run/) were written in a Claude Code session that had seen the scope, so treat their wording as a ceiling. The detection results above come from Python alone.

---

## 2-minute quick start

**You need:** Python 3.10+ and [Claude Code](https://docs.claude.com/en/docs/claude-code/overview). No packages to install (standard library only).

```bash
# 1. Get the code
git clone https://github.com/kamilkolacek/ai-spend-anomaly-agent.git
cd ai-spend-anomaly-agent

# 2. Run December on the sample data, with the approved sample commentary (about a second)
python3 -m ai_spend_anomaly 2026-12 --commentary examples/sample-run/vp_commentary.md

# 3. Score the run against the planted answers
python3 tools/score_run.py output/2026-12
```

You'll see:

```
Stage 1, ingest: 4,046 billing rows from 3 clouds in one FOCUS-style table; 8 of 8 checks pass
Stage 2, KPIs: December AI spend $569,435 against a $451,000 budget; 5 of 5 checks pass
Stage 3, detect: 209 flags, 10 incidents, 7 escalated, estimated excess $144,275.51
Stage 4, investigate: 7 packets written, 5 linked to a change-log entry
Stage 5, report: January forecast $666,251 as is, $429,760 if the running issues are fixed; commentary approved; 2 of 2 checks pass

15 of 15 data checks pass. Wrote everything to output/2026-12
Drafts only: nothing was sent, and no budget, quota or provider setting was changed.
```

and then the 22 checks, ending with `22 of 22 checks pass`.

To have Claude draft the tickets and the commentary yourself:

```bash
claude
> /investigate 2026-12        # one ticket draft per packet, in output/2026-12/tickets/
> /vp-note 2026-12            # output/2026-12/vp_commentary_draft.md

python3 -m ai_spend_anomaly check-tickets output/2026-12
python3 -m ai_spend_anomaly check-vp-note output/2026-12/vp_commentary_draft.md
# read the commentary, add your name after "Approved by:", then
python3 -m ai_spend_anomaly 2026-12 --commentary output/2026-12/vp_commentary_draft.md

# Run the tests
python3 -m unittest discover tests -v
```

---

## What the outputs look like

Each run writes one folder, `output/<month>/`. A full set from the sample run is in [`examples/sample-run/2026-12/`](examples/sample-run/2026-12/).

| File | What it holds |
|---|---|
| `focus_billing.csv` | All three bills in one FOCUS-style table: date, provider, model, token type, tokens, billed cost, contract rate, contracted cost and tags |
| `tieout.md` / `.csv` | The agent's 15 data checks with PASS or FAIL |
| `kpis_daily.csv` | Cost, requests, tokens, cost per 1,000 requests, tokens per request and cache hit rate by day, provider, model, team and skill |
| `kpis_monthly.csv` | Company KPIs by month: spend, cost per 1,000 requests and per 1M tokens, cache hit rate, tagging coverage, dev share, AI cost per 1,000 tickets, billed over contract |
| `budget.csv` | Spend against budget by team; untagged spend has no budget |
| `walk.csv` | Last month to this month per skill, split into volume and unit cost, plus untagged and rate lines |
| `flags.csv` | Every detector flag, with the robust z-score beside each spike |
| `incidents.csv` | Incidents ranked by dollars: type, escalated or not, dates, status, detectors, estimated excess, excess still running a day, linked change ticket, z-score |
| `packets/INC-xx.md` | One investigation packet per escalated incident |
| `investigation_summary.csv` | Each packet's owner, dollars, change ticket and recommended control |
| `vp_figures.csv`, `vp_note.md` | The VP note's figures, and the one-page note with approved commentary only |

The incidents on the sample:

| Incident | Type | Skill | Estimated excess | Goes to | Cause on file |
|---|---|---|---:|---|---|
| INC-01 | context growth | knowledge-search / answer-gen | $60,554.75, still running | Knowledge Search | KS-1467: retrieval top-k 5 to 20 |
| INC-02 | cache miss | support-copilot / reply-draft | $35,783.96, still running | Support Copilot | SC-2210: date and time at the top of the prompt |
| INC-03 | model swap | sales-assistant / email-draft | $22,603.94, still running | Sales Assistant | SA-512: a 10% model test on all traffic |
| INC-06 | unattributed spend | untagged Azure, outside the gateway | $12,477.36, still running | Cloud platform team | none; owner unknown |
| INC-07 | volume spike | ticket-triage / classify | $7,606.07, stopped | Ticket Triage | TT-894: new retry policy |
| INC-09 | rate variance | Vertex VX-PRO output | $2,715.34, still billing | Provider management | none; a billing error, credit request drafted |
| INC-10 | dev runaway | dev-productivity / code-review-bot | $2,534.09, stopped | Developer Productivity | DP-301: weekend review job in dev |

Noted, not escalated: Cyber week on two skills (spend up, cost per ticket normal) and the approved Dec 7 eval run.

---

## How it works

1. **Ingest and normalize.** Parse each provider's own bill layout (AWS CUR, Azure Cost Management, GCP billing export): units, dates and tag formats. Map every line to one FOCUS-style table with contracted cost beside billed cost, and tie each bill to the gateway log.
2. **KPIs and budget pace.** Unit cost separate from volume: cost per request and per 1M tokens, tokens per request, cache hit rate, tagging coverage, dev share and AI cost per 1,000 tickets. Budget by team, and the month-over-month walk.
3. **Detect.** Five plain, explainable detectors, each tuned to one way AI spend goes wrong. Flags on the same skill within three days join one incident. Each incident is then planned (on the approved events list), demand-driven (spike only, cost per ticket normal) or escalated with a type, and its excess is estimated with finance logic.
4. **Investigate.** A packet per escalated incident: what changed, the volume and unit-cost bridge, the change-log entry on that skill in the three days before it started, and a preventive control. `/investigate` has Claude draft the ticket; a checker fails any figure or cause the packet doesn't have.
5. **Report.** The VP note: spend against budget and last month, the walk, the incidents, next month's forecast as is and with fixes, and the KPIs that moved. `/vp-note` drafts the commentary from the note's figures only; the note shows it only once an analyst signs it off.

| Detector | What it checks | Default threshold | Catches |
|---|---|---|---|
| 1. Spike | A day's cost against the median of the same weekday over the prior four weeks | 1.5x normal and $500 over; any new model spend over $500 | Volume spikes, dev runaways, new spend |
| 2. Unit cost | The last three days' median tokens per request, cost per request and cache hit rate against the prior 28 days | Up 25%, or cache down 15 points, and worth $500 a day | Context growth, cache misses, model swaps |
| 3. Model mix | Each model's share of a skill's requests, and any model not on its allowlist | 20 points, or an unapproved model above 5% of a day | Model swaps |
| 4. Governance | Untagged spend outside the gateway; dev spend at the weekend | $100 a day; $500 a weekend day per dev skill | Unattributed spend, dev runaways |
| 5. Billing | Each bill line against tokens x the contract rate | More than half a cent | Rate variance |

Every threshold is in [`ai_spend_anomaly/config.py`](ai_spend_anomaly/config.py). Plain rules, not a machine-learning model, because an engineer has to trust why something was flagged.

**A statistical second opinion.** Beside the spike rule, the agent computes a robust z-score (median and MAD over the prior 28 days) for every flagged day and shows it in `flags.csv` and `incidents.csv`. It agrees on every escalated spike. It also scores Cyber week and the planned eval run as highly unusual, which is why it never decides on its own: only the rules know a surge was demand and an eval run was approved.

| Step | Python | Claude Code | Person |
|---|---|---|---|
| Normalize and tie out | All of it | | Fixes a failed check |
| KPIs, budget, walk | All of it | | |
| Detection and excess cost | All of it, on thresholds a person signed off | | Confirms or dismisses each escalated incident |
| Packets | All of it | | |
| Engineering tickets | Checks every figure and cause | Drafts one per packet | Decides whether each one is sent |
| Credit request | Drafts the amount | | Provider management decides |
| VP note | Every figure | Drafts the commentary | Signs it off |

See [HUMAN_IN_THE_LOOP.md](HUMAN_IN_THE_LOOP.md) for every gate and what the agent never does on its own.

---

## Tests

68 tests with Python's built-in `unittest`, run with `python3 -m unittest discover tests -v`, one file per stage:

1. **Ingest:** each provider's parser (1K-token and raw-token units, MM/DD/YYYY dates, JSON tags, key=value labels), untagged rows kept, and the 8 stage 1 checks.
2. **KPIs:** monthly KPIs, budget and the walk identical to the answer keys, each KPI formula on hand-made numbers, and a skill with zero requests on a day.
3. **Detect:** each detector on a hand-made series (a volume spike, quiet weekends that must raise nothing, doubled context, a cache collapse, an unapproved model, a dev weekend, untagged spend, a mis-billed line), demand-driven and planned sorting, the three-day merge, the robust z-score, and on the sample: all 10 incidents column by column, 7 of 7 planted found on time with the right type, no false positives, 4 decoys handled and every excess within 15%.
4. **Investigate:** one packet per escalated incident with dollars, owner and control; the right change-log link for all 7 and never the two decoy entries; the ticket checker fails a made-up figure, a cause the packet lacks, and a draft that doesn't say "unconfirmed" when no change is linked.
5. **Report:** every VP figure equals its answer key, the note names all five running issues, commentary with a made-up figure or no sign-off is left out, all 22 scope checks match the answer key check by check, and the saved sample run matches a fresh one.

Plus checks that the package never reads an answer key or truth file, never imports `tools/`, makes no network calls, and escapes every CSV cell that could run as a formula.

---

## The demo data

Every figure is synthetic. Quillon handles about 250,000 customer tickets a day, growing 0.2% a day, with seven teams running 12 AI skills, all routed through an internal LLM gateway. Model names are tiers (BR-LARGE, AZ-MINI, VX-FLASH and so on), not real products, and the rate card holds illustrative contract rates, not any provider's prices. The data runs Sep 1 to Dec 31, 2026: $1.69M of AI spend in 4,046 bill lines.

Seven issues are planted in December, each a real way AI spend goes wrong, plus four decoys that must not be escalated. The agent never reads the truth files; only the tests and `tools/score_run.py` do. See [`data/README.md`](data/README.md) for every file. `tools/make_sample_data.py` builds the data and `tools/reference_calc.py` writes the answer keys, independently of the agent.

---

## Client docs

The [`client docs/`](client%20docs/) folder holds six pieces for taking the agent to a client: an executive memo to the CFO, a controls and risk memo, a 9-slide board presentation, a 2-page AI spend dashboard, an 11-slide pitch deck with a 4-week pilot, and an overview with instructions for the FinOps analyst. Every figure comes from a fresh run on the sample data, checked against the answer keys.

---

## Limits of version 1

- One month at a time, on daily data; no intraday alerting.
- Commitments and provisioned throughput are left to a later savings-optimizer agent.
- Owners come from `skills.csv`; the agent doesn't look anyone up.
- The forecast is a flat run rate from one normal week, not a seasonal model.
- No dashboard yet; a Markdown VP note only.

---

## License

[MIT](LICENSE). Synthetic data only: don't commit real billing data, see [SECURITY.md](SECURITY.md).
