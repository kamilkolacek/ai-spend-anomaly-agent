# INC-02: cache miss, support-copilot / reply-draft

- **Goes to:** Engineering manager, Support Copilot
- **Dates:** 2026-12-17 to 2026-12-31, still running
- **Estimated excess cost:** $35,783.96
- **Excess still running:** $2,335.05 a day
- **Detectors:** spike, unit

## What changed

- 2026-12-17, spike detector: 1.8x same-weekday normal
- 2026-12-18, unit detector: cost per 1,000 requests $9.95 -> $15.53
- 2026-12-18, unit detector: cache hit rate 60% -> 5%

## The bridge

Daily averages at contract rates, the 28 days before against the incident's own days:

| | Before | During |
|---|---:|---:|
| Requests a day | 464,908 | 411,019 |
| Cost a day | $4,645.91 | $6,492.99 |
| Cost per 1,000 requests | $9.99 | $15.80 |

Of the change in daily cost, -$538.52 a day is volume (the change in requests) and $2,385.60 a day is unit cost (the change in what each request costs).
The excess uses the pre-incident cost per request of $9.99 per 1,000 requests.

## Likely cause

Change-log entry SC-2210 on 2026-12-17, support-copilot / reply-draft: "System prompt now opens with the current date, time and agent name". It is the latest change on this skill in the 3 days before the incident started. The owner confirms whether it is the cause.

## Recommended preventive control

Keep fixed prompt text first and variable text (date, time, names) after it; alert when cache hit rate drops 15 points

The agent recommends only. It never changes a budget, quota, policy or provider setting.
