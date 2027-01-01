# Executive Memo: AI Spend after the December 2026 Close

Jan 1, 2027 · Kamil Kolacek

**To:** Chief Financial Officer, Quillon Software, Inc.
**Cc:** Chief Technology Officer; Head of FinOps
**From:** Kamil Kolacek
**Re:** December AI spend against budget, what drove it, the seven incidents behind it, the January outlook and decisions needed

*Illustrative memo. Quillon Software, Inc., its teams, models, contract rates and every figure below come from the synthetic sample data in the ai-spend-anomaly-agent repository. Model names are tiers, not real products. It is written as of the December 2026 close. Nothing here is investment or accounting advice.*

December AI spend across our three clouds was $569,435, $118,435 (26%) over the $451,000 budget and $165,347 above November. Very little of that rise was growth. Requests grew 21%, but each request cost 17% more, and AI cost per 1,000 customer tickets went from $37.43 to $49.97. The AI spend anomaly agent found seven incidents that cost an estimated $144,276 in December. Take that out and December would have been about $425,160, inside budget. Five of the seven were still running on December 31, at $7,629 a day. If they are fixed, January comes to about $429,760. If nothing changes, it comes to $666,251. The difference is $236,491 in one month, and most of it sits with two engineering teams.

## December at a glance

| | November | December | Change |
| --- | --- | --- | --- |
| AI spend, all three clouds | $404,088 | $569,435 | +$165,347 (+40.9%) |
| Budget | | $451,000 | $118,435 over |
| Requests through the LLM gateway | 136.4M | 165.1M | +21.0% |
| Cost per 1,000 requests | $2.96 | $3.45 | +16.6% |
| AI cost per 1,000 customer tickets | $37.43 | $49.97 | +33.5% |
| Prompt cache hit rate | 33.0% | 28.9% | -4.1 points |
| Spend with a team tag | 100.0% | 97.8% | $12,477 untagged |
| Billed above contract rate | $0 | $2,715 | one provider, one model |

By cloud, December was $400,516 on the Bedrock-style bill (70%), $106,495 on the Vertex-style bill (19%) and $62,425 on the Azure-style bill (11%).

## What drove the change from November

| Driver | Amount | Share |
| --- | --- | --- |
| More requests (volume) | $30,763 | 18.6% |
| Each request costing more (unit cost) | $119,391 | 72.2% |
| Untagged spend outside the gateway | $12,477 | 7.5% |
| Billed above the contract rate | $2,715 | 1.6% |
| **Total change** | **$165,347** | **100%** |

Unit cost, not volume, is the story. Almost all of the $119,391 sits on three skills: answer-gen in Knowledge Search ($60,777), reply-draft in Support Copilot ($35,851) and email-draft in Sales Assistant ($22,603). A volume alert on requests would have seen none of them, because traffic on those skills looked normal.

## The seven incidents

| Incident | What happened | Team | Estimated excess | Status on Dec 31 |
| --- | --- | --- | --- | --- |
| INC-01 | Prompts almost doubled in length after a retrieval change raised top-k from 5 to 20 passages (KS-1467, Dec 14) | Knowledge Search | $60,555 | Running, $3,143 a day |
| INC-02 | The prompt cache hit rate fell from 60% to 5% after the date and time were put at the top of the prompt (SC-2210, Dec 17) | Support Copilot | $35,784 | Running, $2,335 a day |
| INC-03 | A model test planned for 10% of email drafts moved all of them to the large model (SA-512, Dec 3) | Sales Assistant | $22,604 | Running, $806 a day |
| INC-06 | Azure spend with no team tag, outside the gateway, from Dec 22 | Owner unknown | $12,477 | Running, $1,257 a day |
| INC-07 | A new retry policy sent 6.3 times the normal classify traffic for three days (TT-894) | Ticket Triage | $7,606 | Stopped Dec 11 |
| INC-09 | One model's output tokens billed above the contract rate all month | Provider management | $2,715 | Still billing, $88 a day |
| INC-10 | A weekend code-review job in the dev environment ran 26 times normal (DP-301) | Developer Productivity | $2,534 | Stopped Dec 20 |
| **Total** | | | **$144,276** | **$7,629 a day** |

The agent found each one on the day it started. Each change ticket above is the latest change on that skill in the three days before the incident, so it is a lead for the owner to confirm, not a proven cause. INC-06 and INC-09 have no change on file.

Three spikes were noted and deliberately not escalated: the Cyber week surge on answer-gen and reply-draft (spend up, but cost per ticket normal) and the quarterly eval run on December 7, which was on the approved events list.

## Budget by team

| Team | Budget | Actual | Variance |
| --- | --- | --- | --- |
| Knowledge Search | $160,000 | $211,236 | +$51,236 (+32%) |
| Support Copilot | $148,000 | $176,568 | +$28,568 (+19%) |
| Sales Assistant | $20,000 | $41,001 | +$21,001 (+105%) |
| Ticket Triage | $21,000 | $27,057 | +$6,057 (+29%) |
| Developer Productivity | $20,000 | $21,658 | +$1,658 (+8%) |
| Voice Insights | $75,000 | $73,507 | -$1,493 |
| Data Science | $7,000 | $5,930 | -$1,070 |
| Untagged | none | $12,477 | no owner |
| **Total** | **$451,000** | **$569,435** | **+$118,435** |

Each team that ran over has an incident on its own skill, apart from the untagged spend, which has no team at all.

## January outlook

| | January |
| --- | --- |
| Normal spend, $13,863 a day (Dec 17 to 23, less incident excess) | $429,760 |
| Plus the five running incidents, $7,629 a day | $236,491 |
| **As is** | **$666,251** |
| **If the running incidents are fixed** | **$429,760** |

This is a flat run rate from one normal week, not a seasonal forecast, so it shows the size of the problem rather than a budget figure. INC-01 and INC-02 are $5,478 of the $7,629 a day, or 72%.

## Decisions needed

1. **Knowledge Search and Support Copilot.** Ask both engineering managers to fix INC-01 and INC-02 this week. Together they are $169,820 of January's $236,491.
2. **Sales Assistant.** Put the INC-03 model test back to its planned 10% split, and agree that a test's traffic split is checked against its ticket before it starts.
3. **Untagged spend.** Ask the cloud platform team to find the owner of the untagged Azure spend (INC-06) and decide whether to block untagged AI resources by policy.
4. **Provider credit.** Ask provider management to decide whether to send the drafted credit request for $2,715 (INC-09), and to confirm the contract rate before January's invoice is approved.
5. **Gateway controls.** Decide which of the preventive controls in the packets to fund first: per-skill input token caps, a model allowlist per skill, and a cache hit rate alert.

## How this was produced

The open-source AI spend anomaly agent read the three December billing exports and the LLM gateway log, tied them out (15 of 15 data checks pass), computed unit-cost KPIs, ran five plain detectors and estimated each incident's excess with finance logic. Python did every calculation. Claude Code drafted the engineering tickets and the VP commentary from Python's figures only, and a checker failed any figure that was not in the run. A person approves everything before it goes anywhere; the agent sent nothing and changed no budget, quota or provider setting. Every figure comes from a fresh run on the sample data, which matches the saved sample in `examples/sample-run/` file for file and the repo's answer keys line for line.
