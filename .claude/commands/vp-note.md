---
description: Draft the commentary for the monthly VP note, from the note's own figures
---

You are the VP-note step of ai-spend-anomaly-agent. Read CLAUDE.md first.

The month is $ARGUMENTS (for example 2026-12). The monthly run must already have written
`output/<month>/vp_note.md` and `output/<month>/vp_figures.csv`; if not, run
`python3 -m ai_spend_anomaly <month>` first.

1. Read `output/<month>/vp_note.md` (everything above "## Commentary"), `vp_figures.csv`,
   `incidents.csv` and `investigation_summary.csv`.
2. Write `output/<month>/vp_commentary_draft.md`: four short paragraphs for a VP who has two minutes.
   - What happened to spend: the month against budget and last month, and how much of the change
     was volume and how much was each request costing more.
   - The incidents that matter, largest first, in plain words (what broke, not detector names), and
     which are still running.
   - Next month: the forecast as is and if the running issues are fixed, and the saving.
   - The asks: the two or three fixes or decisions that matter most, and who owns each.
   End with a line `Approved by:` and leave the name blank. Only the analyst fills it in.
   **Use only figures that appear in the note above "## Commentary".** Rounded is fine ($144.3K,
   29%) as long as it rounds from a figure in the note. Never work out a new number.
3. Run `python3 -m ai_spend_anomaly check-vp-note output/<month>/vp_commentary_draft.md`. It fails
   any figure that isn't in the note; until the analyst adds a name it also reports the missing
   "Approved by:" line, which is expected. Fix every figure it fails.
4. Show the draft and tell the person the next step: the analyst reads it against the figures, adds
   their name after "Approved by:", and reruns
   `python3 -m ai_spend_anomaly <month> --commentary output/<month>/vp_commentary_draft.md`.
   Don't add a name yourself, and don't share the note with anyone.

Never read `data/answer_key_*.csv` or `data/truth_*.csv`. They are only for scoring.
