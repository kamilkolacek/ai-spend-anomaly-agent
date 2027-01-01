# INC-07: volume spike, ticket-triage / classify

- **Goes to:** Engineering manager, Ticket Triage
- **Dates:** 2026-12-09 to 2026-12-11, stopped
- **Estimated excess cost:** $7,606.07
- **Excess still running:** none, it has stopped
- **Detectors:** spike

## What changed

- 2026-12-09, spike detector: 6.3x same-weekday normal

## The bridge

Daily averages at contract rates, the 28 days before against the incident's own days:

| | Before | During |
|---|---:|---:|
| Requests a day | 1,425,290 | 9,129,571 |
| Cost a day | $473.79 | $3,022.28 |
| Cost per 1,000 requests | $0.33 | $0.33 |

Of the change in daily cost, $2,561.04 a day is volume (the change in requests) and -$12.56 a day is unit cost (the change in what each request costs).

## Likely cause

Change-log entry TT-894 on 2026-12-09, ticket-triage / classify: "Released triage-svc v3.2 with a new timeout and retry policy". It is the latest change on this skill in the 3 days before the incident started. The owner confirms whether it is the cause.

## Recommended preventive control

Retries capped with backoff, and a daily request budget per skill at the gateway

The agent recommends only. It never changes a budget, quota, policy or provider setting.
