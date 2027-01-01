# Code-review-bot ran a scheduled full-repo review all weekend in dev

**To:** Engineering manager, Developer Productivity
**Incident:** INC-10, dev runaway on dev-productivity / code-review-bot, stopped

**Cost:** an estimated $2,534.09 of excess AI spend on 2026-12-19 and 2026-12-20. It has stopped.

**What changed:** weekend dev spend reached 26.4x the same-weekday normal, with requests up from 8,460 to 28,810 a day at about the same cost per request. That is volume: $942.55 a day.

**Likely cause:** DP-301 on 2026-12-18 added a scheduled full-repository review job in the dev environment. Please confirm.

**Ask:** give the job an owner, a schedule that fits its purpose and a stop time, or turn it off.

**Preventive control:** a dev budget with alerts, and an owner and stop time on every scheduled job.
