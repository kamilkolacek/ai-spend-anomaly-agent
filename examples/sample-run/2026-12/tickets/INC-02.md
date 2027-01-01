# Reply-draft lost its prompt cache after the date-and-time prompt change

**To:** Engineering manager, Support Copilot
**Incident:** INC-02, cache miss on support-copilot / reply-draft, still running

**Cost:** an estimated $35,783.96 of excess AI spend since 2026-12-17, and it is still adding $2,335.05 a day.

**What changed:** the cache hit rate fell from 60% to 5%, so almost every prompt is now billed at the full input price. Cost per 1,000 requests went from $9.99 to $15.80 while requests went down, so $2,385.60 a day of the change is unit cost.

**Likely cause:** SC-2210 on 2026-12-17 made the system prompt open with the current date, time and agent name. A prompt cache only matches text from the start, so text that changes every call at the top breaks it. Please confirm.

**Ask:** move the date, time and agent name after the fixed instructions, then check that the cache hit rate recovers.

**Preventive control:** keep fixed prompt text first and variable text (date, time, names) after it; alert when cache hit rate drops 15 points.
