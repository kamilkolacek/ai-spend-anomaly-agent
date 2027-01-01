# Controls and Risk Memo: AI Spend Anomaly Agent

Jan 1, 2027 · Kamil Kolacek

**To:** [Client Name] CFO, Head of FinOps, Controller, Cloud Platform Lead and Internal Audit
**From:** Kamil Kolacek
**Re:** Control design of the AI spend anomaly agent ahead of a pilot

*This memo assesses control design only, on synthetic sample data for the fictional Quillon Software, Inc. It is not an audit opinion, a model validation or accounting advice.*

The AI spend anomaly agent is a preparer's tool for FinOps. Each month it reads the AI billing exports from three clouds and the LLM gateway log, maps them into one FOCUS-style table, ties each bill to the gateway at contract rates, computes unit-cost KPIs and budget pace, runs five plain detectors, estimates each incident's excess cost, writes an investigation packet per escalated incident and builds the figures for a VP note. It reads files and writes files. It cannot send a ticket, change a budget, quota, tag or provider setting, tune its own thresholds or mark an incident dismissed. Python does every calculation, the ticket and commentary checkers fail any figure that is not in the run, and the VP note shows commentary only after a named person approves it. The main residual risks are thresholds tuned on synthetic data, a confirm-or-dismiss step that leaves no record in the agent, approvals that record a typed name rather than a verified login, real billing exports that carry more columns and edge cases than the sample, and packet and VP figures sent to an AI model in the two steps Claude performs.

## Where the agent sits in the monthly cycle

| Step | Who | What happens | Stops the cycle if |
| --- | --- | --- | --- |
| 1. Ingest and tie-out | Python | Parses each provider's own bill layout, maps 4,046 rows into one table and runs 8 checks: each bill against gateway tokens at contract rates, row counts, totals, tags against the skills list, off-contract rows counted two ways | Any check fails. The analyst looks before trusting the rest |
| 2. KPIs and budget | Python | Cost per request and per 1M tokens, tokens per request, cache hit rate, tagging coverage, dev share, cost per 1,000 tickets; budget by team; the month-over-month walk split into volume and unit cost; 5 checks | A check fails, such as the walk not adding to the change in spend |
| 3. Detect and size | Python | Five detectors on thresholds in `config.py`; flags within three days on one skill join an incident; each is planned, demand-driven or escalated; excess estimated from the pre-incident cost per request; robust z-score shown beside each spike | Nothing stops here; every escalated incident goes to the analyst |
| 4. Confirm or dismiss | FinOps analyst | Reads `incidents.csv` and each packet, confirms or dismisses each escalated incident, with a reason | An incident the analyst has not decided on |
| 5. Tickets | Claude Code, `/investigate`, then `check-tickets` | One ticket draft per packet; the checker fails a figure or change ticket the packet lacks, or a named cause where the packet has none | Any draft fails the check |
| 6. Send | FinOps analyst | Copies approved drafts into each team's own tracker | The agent never sends |
| 7. Credit request | Provider management | Decides whether to send the drafted rate-variance credit request | The agent never sends |
| 8. VP note | Python, then Claude Code, `/vp-note`, then `check-vp-note` | Figures, incidents, forecast and KPIs; commentary drafted from the note's figures only | A figure fails the check, or no name after `Approved by:`; the note then says commentary is waiting |
| 9. Share | FinOps analyst | Shares `vp_note.md` after signing off the commentary | |

## Control matrix

| Objective | Risk | Control in the agent | Control the client adds | Evidence |
| --- | --- | --- | --- | --- |
| Complete and accurate inputs | A bill is partial, or a provider's units or dates are read wrong | Per-provider parsers (1K-token and raw-token units, date formats, JSON tags and key=value labels); each bill tied to gateway tokens at contract rates; row and total checks | FinOps confirms the exports are the month's final ones before the run | `tieout.md` |
| One number across clouds | Three bills in three shapes never add to one figure | One FOCUS-style table with contracted cost beside billed cost; spend by team and skill ties to the daily total every day | Keep the column mapping under code review when a provider changes its export | `focus_billing.csv`, `tieout.md` |
| Correct arithmetic | A KPI, walk or excess formula is wrong | Tested standard-library Python; monthly KPIs, budget, walk, incidents and VP figures identical to answer keys built by a separate script; 68 tests | Run the tests on every code change before it reaches `main` | Test results |
| Thresholds owned by a person | Detectors drift or are tuned to hide a problem | Every threshold in one file, `config.py`, signed off by an analyst; the agent never changes it | Threshold changes by pull request with the Head of FinOps' approval | `config.py`, git history |
| Spikes that are not problems left alone | Planned runs and demand surges are escalated, and alerts get muted | Approved events list; spike-only incidents with cost per ticket within 15% of normal are demand-driven and noted, not escalated | Engineering adds planned runs to the events list before they happen | `planned_events.csv`, `incidents.csv` |
| Unowned spend found | AI spend with no team grows unseen | Untagged spend outside the gateway flagged above $100 a day; shown as a budget line with no owner | A cloud policy that blocks untagged AI resources | `budget.csv`, INC-06 packet |
| Billing matches the contract | A provider bills above the agreed rate | Every bill line checked against tokens x contract rate, to half a cent; a credit request drafted with the amount | Provider management keeps the rate card current and decides on credits | `tieout.md`, INC-09 packet |
| No invented figures or causes | A ticket or the VP note quotes a number or cause the run does not have | `check-tickets` and `check-vp-note`; a ticket must say "unconfirmed" when no change is linked | The analyst reads each draft against its packet | Checker output |
| Commentary approved | Draft commentary reaches a VP unreviewed | The note shows commentary only when it passes the check and carries an `Approved by:` name | Approval tied to a login or a signed pull request | `vp_note.md` |
| No action in any system | The agent changes a budget, quota or provider setting, or sends a ticket | Files only; no cloud, billing API, tracker, email or Slack credentials; tests confirm no network calls | Keep the run folder access-controlled | `HUMAN_IN_THE_LOOP.md`, tests |
| Agent cannot see the answers | Results look better than they are | The package never reads the truth files or answer keys; a test checks it | Score the pilot on the client's own labelled incidents | Tests, `tools/score_run.py` |

## Segregation of duties

| Role | Does | Must not |
| --- | --- | --- |
| FinOps analyst (preparer) | Loads the exports, runs the agent and the two Claude Code steps, confirms or dismisses incidents, sends approved tickets, signs off the VP commentary | Change thresholds in the same cycle they are used; approve a credit request |
| Head of FinOps (reviewer) | Approves threshold changes and the events list process, reads every escalated incident over [$10,000] | Dismiss an incident the analyst escalated without a written reason |
| Engineering managers | Confirm or correct the cause in each ticket, fix the issue, put the recommended control in place | Add a run to the approved events list after it has happened |
| Cloud platform team | Finds owners of untagged spend; owns tagging and gateway policy | Edit the exports |
| Provider management | Keeps the rate card current; decides on credit requests | Change a contract rate to make a billing check pass |
| Code owner | Merges code and threshold changes after tests and review | Run the monthly cycle on unmerged code |

## Data handling

| Step | Where it runs | What leaves the machine |
| --- | --- | --- |
| Ingest, tie-out, KPIs, detection, packets, VP figures, checks | Locally in standard-library Python; no network calls, no API key | Nothing |
| `/investigate` and `/vp-note` (Claude Code) | Claude Code session on the same machine | What Claude reads: packets, the investigation summary, the VP note's figures, the change-log entries the packets quote. Sent to Anthropic's model under the client's Claude account terms |
| Tickets and the VP note | The client's own tracker and email, by the analyst | Approved drafts, by a person |

Billing exports and gateway logs hold account IDs, resource names, model names, token counts and contract rates; real gateway logs can also hold user or tenant identifiers. The agent uses daily aggregates by team, skill and model only. Before real exports go through the Claude steps, the client should confirm its AI policy allows contract rates and change-log text to be sent, run from a private copy of the repository, and keep exports and outputs out of version control. Contract rates are commercially sensitive; treat `rate_card.csv` like the contract itself.

## Audit trail

| Recorded today | File |
| --- | --- |
| Every data check, expected against got, pass or fail | `tieout.md`, `tieout.csv` |
| All three bills in one table, billed cost beside contracted cost | `focus_billing.csv` |
| Daily and monthly KPIs | `kpis_daily.csv`, `kpis_monthly.csv` |
| Budget by team and the month-over-month walk | `budget.csv`, `walk.csv` |
| Every detector flag with its robust z-score | `flags.csv` |
| Every incident: type, escalated or not, dates, status, detectors, excess, run rate, change ticket, z-score | `incidents.csv` |
| One packet per escalated incident, and the owner, dollars, ticket and control for each | `packets/`, `investigation_summary.csv` |
| The VP figures and the note with approved commentary | `vp_figures.csv`, `vp_note.md` |
| Threshold history | `config.py` in git |

Not recorded today: the analyst's confirm or dismiss decision and its reason, and which drafts were sent. See the gaps below.

## Model risk and accuracy

| Measure | Result on the sample |
| --- | --- |
| Data checks in the run | 15 of 15 pass |
| Scope tie-outs scored by `tools/score_run.py` | 22 of 22, check by check as in the answer key |
| Planted incidents found and escalated | 7 of 7, each on the day it started |
| False alarms | 0 |
| Decoys left alone | 4 of 4: a planned eval run, Cyber week, the holiday dip, steady growth |
| Estimated excess against the true excess | Every incident within 2.1%; $144,276 against $143,937 in total (+0.2%) |
| Right change-log entry linked | 7 of 7, with no link for the two incidents that have none |
| Monthly KPIs, budget, walk, incidents and VP figures | Identical to the answer keys |

Two cautions. The sample was built with its issues and decoys planted, and the thresholds were set with that sample in view, so a perfect score shows the detectors work as designed, not that they will be perfect on real bills. Real months will bring false alarms and missed issues that the sample does not have, and the pilot should count both. Second, the excess estimate assumes the pre-incident cost per request would have held. That is sound for a config change, but for a planned model upgrade the "normal" itself changes, and the analyst should dismiss or re-base such incidents.

The robust z-score agrees with every escalated spike, and also scores the Cyber week surge (up to 11.2) and the planned eval run (645.1) as highly unusual. That is why it is shown as a second opinion and never decides on its own.

## Notes on the sample

The ticket drafts in `examples/sample-run/2026-12/tickets/` and the VP commentary in `examples/sample-run/vp_commentary.md` were written in a Claude Code session that had seen the scope, as the repository's README says. They pass both checkers and show what good output looks like, not how often the drafting step gets there unaided. The `Approved by:` line is a synthetic sign-off for the demo. Detection results come from Python alone and do not depend on those drafts.

## AI-specific risks

| Risk | How it could happen | Mitigation in the design | Residual risk |
| --- | --- | --- | --- |
| Instructions hidden in data | A change-log description or tag value tells Claude to skip a ticket or change a figure | Claude only drafts; Python computes every figure and the checkers fail anything not in the packet; a person sends | Low, if the analyst reads each draft |
| Invented figure | A ticket rounds or misquotes a number | `check-tickets` and `check-vp-note` fail any figure not in the packet or note | A real number in the wrong sentence; the analyst catches it |
| Overstated cause | A ticket presents the linked change as proven | Packets call the change a lead; tickets must say "unconfirmed" when no change is linked | Engineers may still read a lead as a verdict |
| Alert fatigue | Too many escalations, and the report gets ignored | Demand-driven and planned sorting; $500 materiality floor; three-day merge | Unknown on real data until the pilot counts it |
| Overfitting to the sample | Thresholds look perfect because they were set on the same data | Disclosed above | Medium until the pilot scores real months |

## Gaps and remediation

| Gap | Status | Control now | Next step | Needed by |
| --- | --- | --- | --- | --- |
| Confirm or dismiss decisions are not recorded by the agent | Open | Analyst keeps reasons in their own records | Add a decisions file with incident, decision, reason and name, read on the next run | Pilot |
| Commentary approver is a typed name | Open | `Approved by:` line required; note withholds commentary without it | Tie approval to a login or a signed pull request | Pilot |
| Thresholds tuned on synthetic data | Open | One signed-off file; tests show what moves | Backtest on the client's last [3] months of bills with known incidents and tune with the Head of FinOps | Pilot |
| Real exports have more columns and cases | Open | Parsers cover the sample layouts | Map the client's actual CUR, Azure Cost Management and GCP billing exports; add credits, refunds and tax lines | Pilot |
| Owners come from a static skills list | Open | `skills.csv` | Pull owners from the client's service catalogue | Production |
| Daily data only, one month at a time | By design for version 1 | Month-end run | Add a daily run for the running-excess view once trusted | Production |
| Flat run-rate forecast | By design for version 1 | One normal week picked by the analyst | Add seasonality or tie to the ticket volume forecast | Production |
| Commitments and provisioned throughput not covered | Out of scope | None | A separate savings-optimizer agent | Later |
