# Client docs

Six pieces for taking the AI spend anomaly agent to a client, a CFO, a FinOps lead or a board. Each comes as a PDF to send; the memos and the guide also have a Markdown copy that reads on GitHub, and the two decks come as editable PowerPoint in Arial.

| # | Document | For | Files |
| --- | --- | --- | --- |
| 1 | Executive memo | A CFO, copied to the CTO and Head of FinOps: December AI spend against budget, what drove it, the seven incidents, budget by team, the January outlook and the decisions needed | [Markdown](01-executive-memo.md) · [PDF](01-executive-memo.pdf) |
| 2 | Controls and risk memo | The CFO, Head of FinOps, Controller, cloud platform lead and internal audit: where the agent sits in the month, control matrix, segregation of duties, data handling, audit trail, detection accuracy, AI risks, gaps to close before a pilot | [Markdown](02-controls-and-risk-memo.md) · [PDF](02-controls-and-risk-memo.pdf) |
| 3 | Board presentation, 9 slides | A board: summary, spend against budget, the November to December walk, the incidents, budget by team, January, checks and accuracy, decisions | [PowerPoint](03-board-presentation.pptx) · [PDF](03-board-presentation.pdf) |
| 4 | AI spend dashboard, 2 pages | A one-glance view: headline figures, daily spend with incident starts, the walk, incidents, budget by team, monthly KPIs, checks and spend by cloud | [PDF](04-ai-spend-dashboard.pdf) |
| 5 | Client pitch deck, 11 slides | A first meeting with a prospective client: the problem, what the agent does, sample results, accuracy, controls, gaps fixed first, a 4-week pilot and pass marks | [PowerPoint](05-client-pitch-deck.pptx) · [PDF](05-client-pitch-deck.pdf) |
| 6 | Overview and instructions | The FinOps analyst who runs it each month: inputs, commands, outputs, thresholds, how to review and limits | [Markdown](06-overview-and-instructions.md) · [PDF](06-overview-and-instructions.pdf) |

Documents 1, 3 and 4 are written as if for the fictional Quillon Software, Inc., after the December 2026 close. Every figure comes from a fresh run of the agent's own code on its own synthetic data, with the approved sample commentary:

```bash
python3 -m ai_spend_anomaly 2026-12 --commentary examples/sample-run/vp_commentary.md
python3 tools/score_run.py output/2026-12
```

That run matches the saved sample in [`examples/sample-run/2026-12/`](../examples/sample-run/2026-12/) file for file. Before any figure went into a document, the monthly KPIs, the budget by team, the walk, all ten incidents and every VP figure were checked against the answer keys in [`data/`](../data/), and all matched. Accuracy figures (7 of 7 found, 0 false alarms, 4 of 4 decoys, excess within 2.1%) come from `tools/score_run.py`, which scores the run against the truth files the agent never reads. Spend by cloud and by day comes from the same run's `focus_billing.csv`.

## Notes on the figures

- **No differences found.** Every figure in the main README, `vp_note.md` and the sample outputs that these documents use matches the fresh run.
- **Derived figures.** A few figures are simple arithmetic on the run's outputs, not printed by the agent: December less the estimated excess ($425,160), shares of the walk, spend by cloud, the September to November budget gaps, and each running incident's January excess (its daily excess x 31, which can differ from the agent's January total by a dollar through rounding).
- **Sample drafts.** The saved ticket drafts and VP commentary were written in a Claude Code session that had seen the scope, as the main README says, and the commentary's sign-off is synthetic. These documents present them as what good output looks like, not as a measured hit rate. Detection results come from Python alone.
- **Planted sample.** The sample's seven issues and four decoys were planted, and the thresholds were set with that sample in view. The controls memo and both decks say so beside the accuracy figures.

## Checks run

- Tests: 68 of 68 pass with `python3 -m unittest discover tests`.
- Data checks 15 of 15 in the run; `tools/score_run.py` 22 of 22.
- The saved ticket drafts pass `check-tickets` and the saved commentary passes `check-vp-note`.
- The Claude Code steps (`/investigate`, `/vp-note`) were not rerun; the documents use the saved, approved sample.
- The decks were checked as rendered by LibreOffice, not in PowerPoint.

Names, dates and targets in [brackets] in the controls memo, the board deck's decision dates and the pitch deck are placeholders to fill in per client.

Nothing here is investment or accounting advice. The company, its teams, models, contract rates and figures are made up; model names are tiers, not real products, and no firm has reviewed or endorsed these documents.
