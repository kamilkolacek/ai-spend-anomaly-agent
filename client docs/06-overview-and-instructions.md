# Overview and Instructions: AI Spend Anomaly Agent

Jan 1, 2027 · Kamil Kolacek

*For the FinOps analyst who runs it after each month's bills arrive. Every example uses the synthetic sample data for the fictional Quillon Software, Inc.*

## What it is

A Claude Code agent for AI FinOps. It reads the AI billing exports from three clouds and the LLM gateway log, finds AI usage that costs more than it should, explains why in finance terms, hands engineering an investigation packet for each problem and drafts the monthly note for a VP.

| Part | What it does | Who or what does it |
| --- | --- | --- |
| Ingest and tie-out | Reads each provider's bill layout, maps every line into one FOCUS-style table, ties each bill to the gateway at contract rates | Python |
| KPIs and budget | Cost per request and per 1M tokens, tokens per request, cache hit rate, tagging coverage, dev share, cost per 1,000 tickets; budget by team; the walk from last month | Python |
| Detect | Five detectors, incidents sorted into planned, demand-driven or escalated, excess cost estimated, robust z-score beside each spike | Python |
| Investigate | A packet per escalated incident; one engineering ticket draft per packet | Python, then Claude Code, `/investigate` |
| Report | The VP note's figures, incidents, January forecast and KPIs; commentary drafted from those figures | Python, then Claude Code, `/vp-note` |
| Approve and send | Confirms incidents, sends approved tickets, signs off the commentary | A person |

The agent reads exports and writes files. It never sends a ticket, email or Slack message, and never changes a budget, quota, tag, policy or provider setting.

## Who does what each month

| Role | Task |
| --- | --- |
| FinOps analyst | Loads the exports, runs the agent and the two Claude Code steps, confirms or dismisses each escalated incident, sends approved tickets, signs off the VP commentary |
| Head of FinOps | Approves threshold changes, reads the largest incidents, shares the VP note |
| Engineering managers | Confirm or correct the likely cause, fix the issue, put the recommended control in place |
| Cloud platform team | Finds owners of untagged spend |
| Provider management | Keeps the rate card current, decides on credit requests |

## When to run it

After the month's billing exports are final, usually a few days into the next month. The Python run takes about a second. Allow time for the analyst's review of the incidents and the drafts.

## What to prepare

All files go in `data/`; `data/README.md` describes every column.

| Group | Files | Source |
| --- | --- | --- |
| Bills | AWS CUR-style Bedrock lines, Azure Cost Management export, GCP billing export for Vertex | Each cloud's billing export |
| Usage | LLM gateway log by day, team, skill, environment and model: requests and input, cached input and output tokens | The internal gateway |
| Contract | Rate card per 1M input, cached input and output tokens | Provider management |
| Structure | Skills list: team, skill, cloud, model, environment, owner and approved models | Engineering |
| Plan | Monthly AI budget by team | FP&A |
| Business | Customer tickets handled per day | Support operations |
| Context | Engineering change log; approved planned events | Engineering |

Before running, check three things: each export covers the whole month, the rate card matches the current contracts, and any planned eval or load test is on the events list.

## How to run it

```bash
# 1. Get the code (Python 3.10 or later, standard library only)
git clone https://github.com/kamilkolacek/ai-spend-anomaly-agent.git
cd ai-spend-anomaly-agent
python3 -m unittest discover tests -v

# 2. Run the month
python3 -m ai_spend_anomaly 2026-12
```

Then, in Claude Code and the terminal:

| Step | Command |
| --- | --- |
| Draft one ticket per packet | `/investigate 2026-12` |
| Check every figure and cause in the drafts | `python3 -m ai_spend_anomaly check-tickets output/2026-12` |
| Draft the VP commentary | `/vp-note 2026-12` |
| Check every figure in the commentary | `python3 -m ai_spend_anomaly check-vp-note output/2026-12/vp_commentary_draft.md` |
| After adding your name after `Approved by:`, rebuild the note with it | `python3 -m ai_spend_anomaly 2026-12 --commentary output/2026-12/vp_commentary_draft.md` |

To see the whole run with the approved sample commentary, and score it against the planted answers:

```bash
python3 -m ai_spend_anomaly 2026-12 --commentary examples/sample-run/vp_commentary.md
python3 tools/score_run.py output/2026-12
```

## What comes out

Each run writes `output/<month>/`.

| Output | For |
| --- | --- |
| `vp_note.md` | The VP: spend against budget and last month, the walk, incidents, the forecast as is and with fixes, KPIs that moved, approved commentary |
| `tieout.md`, `.csv` | The analyst: the 15 data checks |
| `focus_billing.csv` | All three bills in one table, billed cost beside contracted cost |
| `kpis_daily.csv`, `kpis_monthly.csv` | Unit-cost KPIs by day and by month |
| `budget.csv`, `walk.csv` | Budget by team; last month to this month, split into volume and unit cost |
| `flags.csv` | Every detector flag, with its robust z-score |
| `incidents.csv` | Incidents ranked by dollars, escalated or not, with status, excess, run rate and linked change |
| `packets/INC-xx.md` | One investigation packet per escalated incident |
| `investigation_summary.csv` | Each packet's owner, dollars, change ticket and recommended control |
| `vp_figures.csv` | Every figure the VP note uses |
| `tickets/INC-xx.md` | Claude's ticket drafts, after `/investigate` |

## What it found in the sample

| Finding | Sample result |
| --- | --- |
| December AI spend | $569,435 against a $451,000 budget, $165,347 above November |
| Why it rose | Volume $30,763; unit cost $119,391; untagged $12,477; billed above contract $2,715 |
| Flags to incidents | 209 flags, 10 incidents, 7 escalated |
| Estimated excess | $144,276 across 7 incidents; the largest is INC-01, longer prompts after a retrieval change, $60,555 |
| Still running on Dec 31 | 5 incidents at $7,629 a day |
| January | $666,251 as is, $429,760 if fixed |
| Noted, not escalated | Cyber week on two skills (demand-driven) and the planned Dec 7 eval run |
| Checks | 15 of 15 in the run; 22 of 22 against the answer key |

## Thresholds

| Detector | What it checks | Default threshold | Catches |
| --- | --- | --- | --- |
| Spike | A day's cost against the median of the same weekday over the prior four weeks | 1.5x and $500 over; new model spend over $500 | Volume spikes, dev runaways, new spend |
| Unit cost | Last three days' median tokens per request, cost per request and cache hit rate against the prior 28 days | Up 25%, or cache down 15 points, worth $500 a day | Context growth, cache misses, model swaps |
| Model mix | Each model's share of a skill's requests, and models not on the allowlist | 20 points, or an unapproved model above 5% of a day | Model swaps |
| Governance | Untagged spend outside the gateway; dev spend at weekends | $100 a day; $500 a weekend day per dev skill | Unattributed spend, dev runaways |
| Billing | Each bill line against tokens x contract rate | More than half a cent | Rate variance |

Sorting: flags on the same skill within three days join one incident. A spike with cost per ticket within 15% of normal is demand-driven; a spike on an approved event is planned; both are noted, not escalated. All thresholds live in `ai_spend_anomaly/config.py`. Change them by pull request, with the Head of FinOps' approval.

## How to review

1. **Data checks passed.** `tieout.md` must say 15 of 15. A failure means an export is partial or a format changed: fix it at the source, never by editing the export.
2. **Read the walk before the incidents.** If unit cost explains most of the change, expect unit-cost incidents; if volume does, check whether the business grew.
3. **Confirm or dismiss every escalated incident.** Read the packet's bridge and the linked change. Dismiss with a reason; if it was a planned run, add it to the events list for next time.
4. **Treat the linked change as a lead.** It is the latest change on that skill in the three days before the incident. The owner confirms the cause.
5. **Read each ticket against its packet.** The checker proves each figure is in the packet, not that it is in the right sentence.
6. **Look at the noted items too.** A demand-driven spike is fine only while cost per ticket stays normal.
7. **Sign off the commentary last.** Read it against the note's figures, add your name, and rebuild the note.

## Setting it up for a new client

- Map the client's actual billing exports to the FOCUS-style table, including credits, refunds and tax lines.
- Connect the gateway log, or use the providers' own usage logs where there is no gateway.
- Load the current rate card and the skills list with owners and approved models.
- Backtest on the last few months of bills, with the incidents the client already knows about, and tune thresholds with the Head of FinOps before a live month.
- Run from a private copy and confirm the AI policy allows packets, contract rates and change-log text in the Claude steps.

## Limits

- **One month at a time, on daily data.** No intraday alerting.
- **Flat run-rate forecast.** One normal week, not a seasonal model.
- **Static owners.** Owners come from `skills.csv`.
- **No commitments.** Provisioned throughput and savings plans are left to a later savings-optimizer agent.
- **Sample drafts are a ceiling.** The saved tickets and commentary were written with the scope in view.
- **Not a decision system.** It flags, sizes and drafts; people confirm incidents, send tickets and approve the note.
