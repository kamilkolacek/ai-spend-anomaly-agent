# INC-01: context growth, knowledge-search / answer-gen

- **Goes to:** Engineering manager, Knowledge Search
- **Dates:** 2026-12-14 to 2026-12-31, still running
- **Estimated excess cost:** $60,554.75
- **Excess still running:** $3,143.03 a day
- **Detectors:** spike, unit

## What changed

- 2026-12-14, spike detector: 1.9x same-weekday normal
- 2026-12-15, unit detector: input tokens per request 6,005 -> 11,614
- 2026-12-15, unit detector: cost per 1,000 requests $22.32 -> $37.81

## The bridge

Daily averages at contract rates, the 28 days before against the incident's own days:

| | Before | During |
|---|---:|---:|
| Requests a day | 230,181 | 207,129 |
| Cost a day | $5,165.10 | $8,011.98 |
| Cost per 1,000 requests | $22.44 | $38.68 |

Of the change in daily cost, -$517.27 a day is volume (the change in requests) and $3,364.15 a day is unit cost (the change in what each request costs).
The excess uses the pre-incident cost per request of $22.44 per 1,000 requests.

## Likely cause

Change-log entry KS-1467 on 2026-12-14, knowledge-search / answer-gen: "Raised retrieval top-k from 5 to 20 passages to improve answer recall". It is the latest change on this skill in the 3 days before the incident started. The owner confirms whether it is the cause.

## Recommended preventive control

A per-skill cap on input tokens at the gateway, and a cost check on retrieval config changes

The agent recommends only. It never changes a budget, quota, policy or provider setting.
