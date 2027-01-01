# Human in the loop

ai-spend-anomaly-agent reads, calculates and drafts. A person decides at six points, and the agent
writes only to its own output folder. This page says who decides what, how a FinOps analyst works
each month's run, and what the agent never does on its own.

## Who decides what

| Decision | Who | How |
|---|---|---|
| Normalize the bills, compute the KPIs, run the detectors, estimate the excess, write the packets and the VP figures | Python | `ai_spend_anomaly/`, the same answer to the cent every time |
| Set the thresholds | **A FinOps analyst** | Reviews and signs off `ai_spend_anomaly/config.py`. The agent never tunes its own thresholds |
| Confirm or dismiss each escalated incident | **The FinOps analyst** | Reads `incidents.csv` and each packet. A dismissal needs a reason; a planned event that was dismissed can be added to `data/planned_events.csv` |
| Draft the engineering tickets | Claude Code | `/investigate`, writing `output/<month>/tickets/INC-xx.md` |
| Send a ticket | **The FinOps analyst** | Copies an approved draft into the team's own tracker. The agent sends nothing to Jira, Slack or email |
| Put a preventive control in place | **The owning engineering team** | The packet recommends it; the agent never changes a budget, quota, policy or provider setting |
| Ask a provider for a credit | **Provider management** | The rate-variance packet holds a drafted request with the amount; they decide whether to send it |
| Sign off the VP commentary | **The FinOps analyst** | Reads the draft against the note's figures, adds a name after `Approved by:` and reruns with `--commentary` |

## The gates, in order

1. **Data checks.** The run prints 15 checks that work each figure out two ways: each bill against
   the gateway log at contract rates, row counts and totals, tags against `skills.csv`, spend by
   skill against the daily total, the walk against the change in spend, and the VP note against the
   KPI table and the incident file. A FAIL in `tieout.md` means a person looks before trusting the rest.
2. **Thresholds.** Every detector reads `config.py` only. Changing a threshold is a reviewed change
   to that file, and the tests show what moved.
3. **Incident triage.** Only escalated incidents get packets. Planned events (on the approved list)
   and demand-driven spikes (cost per ticket normal) are noted in the VP note and left alone.
4. **Tickets.** `check-tickets` fails a draft that quotes a figure the packet doesn't have, names a
   change ticket the packet doesn't link, or names a cause when the packet has none.
5. **Commentary.** `check-vp-note` fails any figure that isn't in the note. The note shows the
   commentary only when it passes and carries an `Approved by:` name; until then it says the
   commentary is waiting for review.

## How an analyst works a month

1. Run `python3 -m ai_spend_anomaly <month>` and read `tieout.md`. Every check should pass.
2. Read `incidents.csv` and the packets in `packets/`. Confirm or dismiss each escalated incident,
   and keep your reasons with your own records.
3. Run `/investigate <month>` in Claude Code, then `python3 -m ai_spend_anomaly check-tickets output/<month>`.
   Read each draft. Send the ones you approve through your team's normal channel, yourself.
4. Run `/vp-note <month>`, then `python3 -m ai_spend_anomaly check-vp-note output/<month>/vp_commentary_draft.md`.
   Read it against the figures, add your name after `Approved by:`, and rerun with
   `--commentary output/<month>/vp_commentary_draft.md`.
5. Share `vp_note.md` only after that.

## What the agent never does

- Send, post or file anything: no tickets, emails, Slack messages or provider requests.
- Change a budget, quota, rate limit, policy, tag or any provider setting.
- Tune its own thresholds, or mark an incident planned or dismissed.
- Put a figure in a ticket or the VP note that Python didn't calculate.
- Read the truth files or answer keys, which exist only to score it.

## The sample review

The ticket drafts in `examples/sample-run/2026-12/tickets/` and the commentary in
`examples/sample-run/vp_commentary.md` were drafted by Claude and pass both checkers. The
`Approved by:` line there is a synthetic sign-off for the demo, not a real person's approval.
