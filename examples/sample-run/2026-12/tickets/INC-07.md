# Classify ran 6.3x its normal requests after the v3.2 retry policy

**To:** Engineering manager, Ticket Triage
**Incident:** INC-07, volume spike on ticket-triage / classify, stopped

**Cost:** an estimated $7,606.07 of excess AI spend from 2026-12-09 to 2026-12-11. It has stopped.

**What changed:** requests jumped to 9,129,571 a day against a normal 1,425,290, while cost per request stayed flat at $0.33 per 1,000. This is volume: $2,561.04 a day. Customer tickets didn't rise, so the extra calls look like retries.

**Likely cause:** TT-894 on 2026-12-09 released triage-svc v3.2 with a new timeout and retry policy. Please confirm.

**Ask:** check the retry settings in v3.2 so that a slow response can't trigger a retry storm again.

**Preventive control:** retries capped with backoff, and a daily request budget per skill at the gateway.
