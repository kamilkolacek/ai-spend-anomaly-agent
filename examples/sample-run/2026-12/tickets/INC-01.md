# Answer-gen costs more per request since the top-k change

**To:** Engineering manager, Knowledge Search
**Incident:** INC-01, context growth on knowledge-search / answer-gen, still running

**Cost:** an estimated $60,554.75 of excess AI spend since 2026-12-14, and it is still adding $3,143.03 a day.

**What changed:** input tokens per request roughly doubled, from 6,005 to 11,614, and cost per 1,000 requests rose from $22.44 to $38.68. Request volume didn't drive it: requests were slightly down, so $3,364.15 a day of the change is unit cost.

**Likely cause:** KS-1467 on 2026-12-14 raised retrieval top-k from 5 to 20 passages. It is the only change on this skill in the window. Please confirm.

**Ask:** check whether 20 passages improves answer quality enough to justify the cost. If not, roll back to 5, or try a middle value and measure.

**Preventive control:** a per-skill cap on input tokens at the gateway, and a cost check on retrieval config changes.
