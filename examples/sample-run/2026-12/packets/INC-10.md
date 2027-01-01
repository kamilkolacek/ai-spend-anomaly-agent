# INC-10: dev runaway, dev-productivity / code-review-bot

- **Goes to:** Engineering manager, Developer Productivity
- **Dates:** 2026-12-19 to 2026-12-20, stopped
- **Estimated excess cost:** $2,534.09
- **Excess still running:** none, it has stopped
- **Detectors:** governance, spike

## What changed

- 2026-12-19, spike detector: 26.4x same-weekday normal
- 2026-12-19, governance detector: dev weekend spend $1,322

## The bridge

Daily averages at contract rates, the 28 days before against the incident's own days:

| | Before | During |
|---|---:|---:|
| Requests a day | 8,460 | 28,810 |
| Cost a day | $391.84 | $1,318.95 |
| Cost per 1,000 requests | $46.32 | $45.78 |

Of the change in daily cost, $942.55 a day is volume (the change in requests) and -$15.44 a day is unit cost (the change in what each request costs).

## Likely cause

Change-log entry DP-301 on 2026-12-18, dev-productivity / code-review-bot: "Added a scheduled full-repository review job in the dev environment". It is the latest change on this skill in the 3 days before the incident started. The owner confirms whether it is the cause.

## Recommended preventive control

A dev budget with alerts, and an owner and stop time on every scheduled job

The agent recommends only. It never changes a budget, quota, policy or provider setting.
