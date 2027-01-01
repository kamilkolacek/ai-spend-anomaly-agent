# Untagged Azure OpenAI spend outside the gateway needs an owner

**To:** Cloud platform team, to find the owner
**Incident:** INC-06, unattributed spend, still running

**Cost:** $12,477.36 since 2026-12-22, all of it counted as excess until an owner is found, and it is still adding $1,257.06 a day.

**What changed:** spend started on 2026-12-22 with no team tag and no record in the LLM gateway, so nobody's budget covers it.

**Likely cause:** unconfirmed. No change-log entry matches it.

**Ask:** find the deployment and its owner, tag it, and route its calls through the gateway, or shut it down if nobody claims it.

**Preventive control:** a cloud policy that blocks untagged AI resources, and all model calls through the gateway.
