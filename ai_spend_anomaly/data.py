"""Read the input files in data/.

The agent reads only these inputs. It never reads data/answer_key_*.csv or data/truth_*.csv;
those are for the tests and tools/score_run.py.
"""
import calendar
import csv
import datetime as dt
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

BILLING_FILES = {
    "aws_bedrock": "aws_bedrock_cur_2026.csv",
    "azure_openai": "azure_openai_costs_2026.csv",
    "gcp_vertex": "gcp_vertex_billing_2026.csv",
}
TOKEN_TYPES = ("input", "cached_input", "output")


def read_csv(name, data_dir=DATA_DIR):
    with open(Path(data_dir) / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_date(text):
    return dt.date.fromisoformat(text)


def cents(x):
    """Round to the cent (the tiny nudge keeps 0.125 going up, like a spreadsheet)."""
    return round(x + 1e-9, 2)


def usd(x, decimals=2):
    """$1,234.56, or -$538.52 for a negative amount."""
    text = f"${abs(x):,.{decimals}f}"
    return "-" + text if x < 0 else text


def month_key(d):
    return d.strftime("%Y-%m")


def month_bounds(month):
    """(first day, last day) of '2026-12'."""
    y, m = int(month[:4]), int(month[5:])
    return dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])


def previous_month(month):
    first, _ = month_bounds(month)
    return month_key(first - dt.timedelta(days=1))


def next_month(month):
    _, last = month_bounds(month)
    return month_key(last + dt.timedelta(days=1))


def month_name(month):
    first, _ = month_bounds(month)
    return first.strftime("%B")


def days(start, end):
    """Every date from start to end, both included."""
    return [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]


class Inputs:
    """Everything the agent reads, loaded once."""

    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = Path(data_dir)
        self.gateway = read_csv("gateway_usage_daily.csv", data_dir)
        self.rates = {}
        for r in read_csv("rate_card.csv", data_dir):
            self.rates[(r["provider"], r["model"])] = {
                "input": float(r["usd_per_1m_input"]),
                "cached_input": float(r["usd_per_1m_cached_input"]),
                "output": float(r["usd_per_1m_output"]),
            }
        self.skills = {(r["team"], r["skill"]): r for r in read_csv("skills.csv", data_dir)}
        self.budgets = {(r["month"], r["team"]): float(r["budget_usd"]) for r in read_csv("budgets.csv", data_dir)}
        self.tickets = {to_date(r["date"]): int(r["tickets_handled"]) for r in read_csv("business_volume.csv", data_dir)}
        self.changes = read_csv("change_log.csv", data_dir)
        self.planned = read_csv("planned_events.csv", data_dir)
        self.billing_raw = {p: read_csv(f, data_dir) for p, f in BILLING_FILES.items()}
