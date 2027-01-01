# Email-draft A/B test is running on all traffic, not 10%

**To:** Engineering manager, Sales Assistant
**Incident:** INC-03, model swap on sales-assistant / email-draft, still running

**Cost:** an estimated $22,603.94 of excess AI spend since 2026-12-03, and it is still adding $806.01 a day.

**What changed:** AZ-LARGE, which is not on this skill's approved model list, started taking email-draft traffic on 2026-12-03, and AZ-MINI's share fell. Cost per 1,000 requests went from $0.51 to $8.50 with almost no change in requests, so $779.45 a day of the change is unit cost.

**Likely cause:** SA-512 on 2026-12-03 started a tone-quality test of AZ-LARGE planned for 10% of traffic. The cost suggests the split is well above that. Please confirm the traffic split.

**Ask:** set the split back to what the test plan says, or end the test, and add AZ-LARGE to the allowlist only if the test result justifies it.

**Preventive control:** a model allowlist per skill enforced at the gateway, and a check that A/B traffic splits match the ticket.
