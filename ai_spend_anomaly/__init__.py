"""ai-spend-anomaly-agent: find AI spend that costs more than it should, explain it, and hand it off.

Stages:
  1. normalize.py   read three cloud bills and the gateway log into one FOCUS-style table
  2. kpis.py        KPIs, budget pace and the month-over-month walk
  3. detect.py      five detectors, incidents, types and excess cost (zscore.py is the second opinion)
  4. investigate.py a packet per escalated incident, for engineering
  5. report.py      the VP note and the forecast
"""
