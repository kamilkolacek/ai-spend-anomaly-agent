# Changelog

All notable changes to ai-spend-anomaly-agent are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
aims to use [Semantic Versioning](https://semver.org/spec/v2.0.0.html). No version has been
tagged yet; 0.1.0 below is the proposed first release.

## [Unreleased]

### Added

- **Client docs:** `client docs/` with an executive memo, a controls and risk memo, a board
  presentation, an AI spend dashboard, a client pitch deck and an overview with instructions,
  every figure from a fresh run of the sample.
- **Narrated video:** `media/AI Spend Anomaly Agent Step-by-Step Video.mp4`, a 2 min 30 s
  walk-through of a December run on mock-up screens of the sample, linked from the README.

## [0.1.0] - 2027-01-01

### Added

- **Sample data:** Quillon Software, Inc. (fictional), Sep to Dec 2026: three cloud bills in their
  own layouts, an LLM gateway log, a rate card, skills, budgets, ticket volume, a change log and
  planned events, with seven planted issues, four decoys, the answer keys, and the scripts that
  build them in `tools/`.
- **Stage 1, ingest and normalize:** `data.py` and `normalize.py`, one FOCUS-style table with
  contracted cost beside billed cost, and 8 data checks.
- **Stage 2, KPIs and budget pace:** `kpis.py`, daily and monthly KPIs, budget vs actual and the
  month-over-month walk, and 5 data checks.
- **Stage 3, detect:** `detect.py` with five detectors, incident sorting and excess cost, and
  `zscore.py`, a robust z-score shown beside the spike rule as a second opinion.
- **Stage 4, investigate:** `investigate.py` packets with the bridge, the change-log link and a
  preventive control, the `/investigate` command and the `check-tickets` subcommand.
- **Stage 5, report:** `report.py` with the VP note and next month's forecast, the `/vp-note`
  command and the `check-vp-note` subcommand, and 2 data checks.
- `tools/score_run.py`, which scores a run against the planted answers (22 checks), and a reviewed
  sample run in `examples/sample-run/`.
- README, CLAUDE.md, HUMAN_IN_THE_LOOP.md, SECURITY.md and 68 tests.
