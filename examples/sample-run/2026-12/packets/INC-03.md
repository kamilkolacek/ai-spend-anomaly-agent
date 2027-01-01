# INC-03: model swap, sales-assistant / email-draft

- **Goes to:** Engineering manager, Sales Assistant
- **Dates:** 2026-12-03 to 2026-12-31, still running
- **Estimated excess cost:** $22,603.94
- **Excess still running:** $806.01 a day
- **Detectors:** mix, spike, unit

## What changed

- 2026-12-03, spike detector: new spend on AZ-LARGE
- 2026-12-03, mix detector: AZ-LARGE share 0% -> 33% (not an approved model)
- 2026-12-03, mix detector: AZ-MINI share 100% -> 67%
- 2026-12-04, unit detector: cost per 1,000 requests $0.51 -> $8.39

## The bridge

Daily averages at contract rates, the 28 days before against the incident's own days:

| | Before | During |
|---|---:|---:|
| Requests a day | 90,517 | 97,557 |
| Cost a day | $46.18 | $829.22 |
| Cost per 1,000 requests | $0.51 | $8.50 |

Of the change in daily cost, $3.59 a day is volume (the change in requests) and $779.45 a day is unit cost (the change in what each request costs).
The excess uses the pre-incident cost per request of $0.51 per 1,000 requests.

## Likely cause

Change-log entry SA-512 on 2026-12-03, sales-assistant / email-draft: "Started a tone-quality test of AZ-LARGE for email drafts, planned for 10% of traffic". It is the latest change on this skill in the 3 days before the incident started. The owner confirms whether it is the cause.

## Recommended preventive control

A model allowlist per skill enforced at the gateway, and a check that A/B traffic splits match the ticket

The agent recommends only. It never changes a budget, quota, policy or provider setting.
