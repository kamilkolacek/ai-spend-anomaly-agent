"""Every threshold the agent uses, in one place.

A FinOps analyst reviews and signs off this file. The agent never changes it or tunes
itself. Change a number here and rerun; the tests show what moved.
"""

# ---- 1. Spike: a day's cost against the same weekday over the prior four weeks
SPIKE_RATIO = 1.5            # the day costs at least 1.5x the median of the same weekday, prior 4 weeks
MATERIAL_USD = 500.0         # ...and at least $500 more. Also the floor for "new spend" on a model

# ---- 2. Unit cost shift: the last 3 days against the 28 days before them
UNIT_UP = 0.25               # tokens per request or cost per request up 25% or more
CACHE_DROP_PTS = 0.15        # cache hit rate down 15 points or more (60% -> 45%)
# a unit-cost flag also needs (cost per request now - normal) x requests to be worth MATERIAL_USD a day

# ---- 3. Model mix
MIX_PTS = 0.20               # a model's share of a skill's requests moves 20 points or more
UNAPPROVED_SHARE = 0.05      # a model not on the skill's allowlist above 5% of a day's requests

# ---- 4. Governance
DEV_WEEKEND_USD = 500.0      # dev spend on a Saturday or Sunday above $500 for one skill
UNTAGGED_USD = 100.0         # spend with no team tag (outside the gateway) above $100 a day

# ---- 5. Billing accuracy
RATE_TOLERANCE_USD = 0.005   # a billing line more than half a cent off tokens x contract rate

# ---- Second opinion: robust z-score (shown beside the rules, never decides on its own)
ZSCORE_WINDOW_DAYS = 28      # the day's cost against the prior 28 days
ZSCORE_ALERT = 3.5           # |z| at or above 3.5 counts as "the statistics agree"

# ---- Sorting incidents
DEMAND_BAND = 0.15           # spike only, and cost per ticket within 15% of normal = demand-driven
MERGE_GAP_DAYS = 3           # flags on the same skill within 3 days join one incident
BACKDATE_DAYS = 2            # a unit-cost incident starts on the first of the 2 days before its flag
BACKDATE_RATIO = 1.10        # ...whose cost per request is 10%+ above the pre-incident normal
CHANGE_LOOKBACK_DAYS = 3     # a change-log entry on the same skill up to 3 days before the start

# ---- History the detectors need before they start
HISTORY_DAYS = 30            # detection starts 30 days after the first day of data

# The teams whose AI spend follows customer tickets (for AI cost per 1,000 tickets)
TICKET_DRIVEN_TEAMS = ("support-copilot", "knowledge-search", "ticket-triage")

# A normal week for the VP note's forecast, picked by the analyst. December's last week has
# the Dec 24-26 holiday dip, so the sample uses Dec 17-23. Other months default to their
# last 7 days.
NORMAL_WEEK_START = {"2026-12": "2026-12-17"}
