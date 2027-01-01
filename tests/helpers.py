"""Shared test helpers. Only the tests and tools/score_run.py read the answer keys and truth files."""
import csv
import datetime as dt
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from ai_spend_anomaly.__main__ import run
from ai_spend_anomaly.data import DATA_DIR, cents
from ai_spend_anomaly.kpis import Spend

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "sample-run"
COMMENTARY = SAMPLE / "vp_commentary.md"
MONTH = "2026-12"
sys.path.insert(0, str(ROOT / "tools"))
import score_run  # noqa: E402  tools/score_run.py, which scores a run against the planted answers


def answer_key(name):
    return read(DATA_DIR / f"answer_key_{name}.csv")


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def sample_run():
    """One full run on the sample data with the approved sample commentary, into a temporary folder."""
    out = Path(tempfile.mkdtemp(prefix="asa_test_"))
    code, result = run(MONTH, out, COMMENTARY, quiet=True)
    assert code == 0, "the sample run failed its data checks"
    return result


# ---------------------------------------------------------------- a tiny made-up world for detector tests
class MiniInputs:
    """Just enough of data.Inputs for one skill, 'team-a / skill-a', on a made-up model 'M-1'."""

    def __init__(self, env="prod", approved="M-1"):
        self.rates = {("p", "M-1"): {"input": 1.0, "cached_input": 0.1, "output": 5.0},
                      ("p", "M-2"): {"input": 10.0, "cached_input": 1.0, "output": 50.0}}
        self.skills = {("team-a", "skill-a"): {"team": "team-a", "skill": "skill-a", "env": env, "model": "M-1",
                                               "approved_models": approved, "owner": "Owner A"}}
        self.budgets, self.changes, self.planned, self.tickets = {}, [], [], {}
        self.gateway = []


def mini_spend(n_days=70, requests=100_000, in_tpr=1000, cache=0.5, out_tpr=100, env="prod", tweak=None,
               tickets=None):
    """A flat series, one row a day, with tweak(day_index, row) to plant a problem on some days.

    Returns (spend, focus)."""
    inputs = MiniInputs(env)
    start = dt.date(2026, 1, 5)          # a Monday
    focus = []
    for i in range(n_days):
        d = start + dt.timedelta(days=i)
        row = {"model": "M-1", "requests": requests, "in_tpr": in_tpr, "cache": cache, "out_tpr": out_tpr,
               "team": "team-a"}
        if tweak:
            tweak(i, row)
        req = row["requests"]
        inp, cached, out = req * row["in_tpr"], int(req * row["in_tpr"] * row["cache"]), req * row["out_tpr"]
        inputs.gateway.append({"date": d.isoformat(), "team": "team-a", "skill": "skill-a", "env": env,
                               "provider": "p", "model": row["model"], "requests": str(req),
                               "input_tokens": str(inp), "cached_input_tokens": str(cached),
                               "output_tokens": str(out)})
        rate = inputs.rates[("p", row["model"])]
        for tt, q in (("input", inp - cached), ("cached_input", cached), ("output", out)):
            c = cents(q * rate[tt] / 1e6)
            focus.append({"date": d, "provider": "p", "model": row["model"], "token_type": tt, "tokens": q,
                          "billed": c, "contract_rate": rate[tt], "contracted": c, "team": "team-a",
                          "skill": "skill-a", "env": env})
        inputs.tickets[d] = (tickets or {}).get(i, 250_000)
    return Spend(focus, inputs), focus
