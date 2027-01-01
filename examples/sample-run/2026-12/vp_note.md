# AI spend, December 2026

December AI spend was **$569,435**, $118,435 over the $451,000 budget and $165,347 above November ($404,088). 7 incidents cost an estimated **$144,275.51**, and 5 of them were still running at month end, at $7,628.74 a day.

## What drove the change

| November to December | Amount |
|---|---:|
| More requests (volume) | $30,763.15 |
| Higher cost per request (unit cost) | $119,391.33 |
| Untagged spend outside the gateway | $12,477.36 |
| Billed above contract rate | $2,715.34 |
| **Total change** | **$165,347.18** |

## Incidents

| Incident | Type | Team / skill | Estimated excess | Status |
|---|---|---|---:|---|
| INC-01 | context growth | knowledge-search / answer-gen | $60,554.75 | still running |
| INC-02 | cache miss | support-copilot / reply-draft | $35,783.96 | still running |
| INC-03 | model swap | sales-assistant / email-draft | $22,603.94 | still running |
| INC-06 | unattributed spend | untagged / untagged | $12,477.36 | still running |
| INC-07 | volume spike | ticket-triage / classify | $7,606.07 | stopped |
| INC-09 | rate variance | gcp_vertex / VX-PRO | $2,715.34 | still billing |
| INC-10 | dev runaway | dev-productivity / code-review-bot | $2,534.09 | stopped |

Noted, not escalated: INC-04 demand-driven on knowledge-search / answer-gen (2026-11-27 to 2026-12-01); INC-05 demand-driven on support-copilot / reply-draft (2026-11-27 to 2026-12-01); INC-08 planned, pre-approved on data-science / eval-runs (2026-12-07 to 2026-12-07).

Still running at month end: INC-01 context growth on knowledge-search / answer-gen, $3,143.03 a day; INC-02 cache miss on support-copilot / reply-draft, $2,335.05 a day; INC-03 model swap on sales-assistant / email-draft, $806.01 a day; INC-06 unattributed spend on untagged / untagged, $1,257.06 a day; INC-09 rate variance on gcp_vertex / VX-PRO, $87.59 a day.

## January forecast

- **As is:** $666,251.00
- **If the running issues are fixed:** $429,759.94
- **Saving from fixing them:** $236,491.06

Normal spend of $13,863.22 a day (a normal week less incident excess), plus the running incidents' excess, for every day of January.

## KPIs that moved

| KPI | November | December |
|---|---:|---:|
| AI cost per 1,000 tickets | $37.43 | $49.97 |
| Cost per 1,000 requests | $2.96 | $3.45 |
| Cache hit rate | 33.0% | 28.9% |
| Tagging coverage | 100.0% | 97.8% |
| Billed over contract | $0.00 | $2,715.34 |

## Budget

| Team | Budget | Actual | Variance |
|---|---:|---:|---:|
| data-science | $7,000 | $5,930.35 | -$1,069.65 |
| dev-productivity | $20,000 | $21,657.87 | $1,657.87 |
| knowledge-search | $160,000 | $211,236.31 | $51,236.31 |
| sales-assistant | $20,000 | $41,000.94 | $21,000.94 |
| support-copilot | $148,000 | $176,568.29 | $28,568.29 |
| ticket-triage | $21,000 | $27,057.26 | $6,057.26 |
| untagged | none | $12,477.36 | $12,477.36 |
| voice-insights | $75,000 | $73,507.06 | -$1,492.94 |

5 teams are over budget, and untagged spend has no budget owner.

## Commentary

December AI spend was $569,435, $118,435 over the $451,000 budget and $165,347 above November. Very little of the rise was growth: more requests explain $30,763.15, while each request costing more explains $119,391.33. AI cost per 1,000 tickets went from $37.43 to $49.97.

Seven incidents cost an estimated $144,275.51. The largest are answer-gen sending much longer prompts after a retrieval change (INC-01, $60,554.75), reply-draft losing its prompt cache after a prompt change (INC-02, $35,783.96) and an email-draft model test running on far more traffic than planned (INC-03, $22,603.94). Untagged Azure spend outside the gateway (INC-06) and a provider billing VX-PRO above contract (INC-09) add $12,477.36 and $2,715.34. Five incidents were still running at month end, at $7,628.74 a day.

January comes to $666,251.00 as is, or $429,759.94 if the running issues are fixed, a saving of $236,491.06.

The asks: Knowledge Search and Support Copilot to fix INC-01 and INC-02 this week, since they are most of the running cost; Sales Assistant to put the INC-03 test back to its planned split; and the cloud platform team to find the owner of the untagged spend. Provider management decides whether to send the drafted credit request.

Approved by: Sample analyst (synthetic review for the demo)

Every figure above comes from the agent's run. Drafts go nowhere until a person approves them.
