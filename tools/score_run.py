"""Score a run of the agent against the planted answers: the 22 checks of the scope.

    python3 tools/score_run.py output/2026-12

The agent never reads the truth files or the answer keys. This script does, after the run:
  - 15 checks come from the agent's own data checks (output/<month>/tieout.csv), each compared
    with the expected value in data/answer_key_tieouts.csv
  - 7 checks compare the run's incidents with data/truth_incidents.csv and truth_decoys.csv:
    planted issues found, how fast, the right type, no false alarms, the excess within 15%,
    the decoys left alone, and the right change-log entry linked
Standard library only.
"""
import csv
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def D(text):
    return dt.date.fromisoformat(text)


def decoy_dates(text):
    """'2026-12-24 to 2026-12-26' -> (start, end)."""
    parts = text.split(" to ")
    return D(parts[0]), D(parts[-1])


def truth_checks(incidents, truth, decoys):
    """The seven checks that need the planted answers. Returns [(got, note)] in answer-key order."""
    for i in incidents:
        i["_start"], i["_end"] = D(i["start"]), D(i["end"])
    escalated = [i for i in incidents if i["escalate"] == "yes"]
    found = {}
    for tr in truth:
        for i in escalated:
            same_skill = (i["team"], i["skill"]) == (tr["team"], tr["skill"])
            rate_case = tr["type"] == "rate variance" and i["type"] == "rate variance" and i["skill"] == tr["model"]
            if (same_skill or rate_case) and i["_start"] <= D(tr["end"]) and i["_end"] >= D(tr["start"]):
                found[tr["incident"]] = i
    out = [(len(found), ",".join(sorted(found)))]
    lag_ok = [tr["incident"] for tr in truth if tr["incident"] in found
              and (D(found[tr["incident"]]["first_flag"]) - D(tr["start"])).days <= int(tr["max_detection_lag_days"])]
    out.append((len(lag_ok), ",".join(lag_ok)))
    out.append((sum(1 for tr in truth if tr["incident"] in found and found[tr["incident"]]["type"] == tr["type"]), ""))
    matched = {id(i) for i in found.values()}
    false_pos = [i for i in escalated if id(i) not in matched]
    out.append((len(false_pos), "; ".join(f"{i['team']}/{i['skill']} {i['start']}" for i in false_pos)))
    within = []
    for tr in truth:
        if tr["incident"] in found:
            est, true = float(found[tr["incident"]]["estimated_excess_usd"]), float(tr["true_excess_usd"])
            if abs(est / true - 1) <= 0.15:
                within.append(f"{tr['incident']} {est / true - 1:+.1%}")
    out.append((len(within), ", ".join(within)))
    dec = {r["decoy"]: r for r in decoys}
    d1 = D(dec["D1"]["dates"])
    d3_start, d3_end = decoy_dates(dec["D3"]["dates"])
    d2_start, _ = decoy_dates(dec["D2"]["dates"])
    not_planted = [i for i in escalated if id(i) not in matched]
    handled = {
        f"D1 planned eval run {d1:%b} {d1.day}": any(
            i["type"] == "planned, pre-approved" and i["escalate"] == "no" and i["_start"] <= d1 <= i["_end"]
            for i in incidents),
        f"D3 Cyber week {d3_start:%b} {d3_start.day}-{d3_end:%b} {d3_end.day} demand-driven": any(
            i["type"] == "demand-driven" and i["_start"] <= d3_end and i["_end"] >= d3_start for i in incidents)
        and not any(i["_start"] <= d3_end and i["_end"] >= d3_start for i in not_planted),
        f"D2 holiday {d2_start:%b} {d2_start.day}-{decoy_dates(dec['D2']['dates'])[1].day} raises nothing":
            not any(i["_start"] >= d2_start for i in not_planted),
        f"D4 growth raises nothing before {d3_start:%b} {d3_start.day}": not any(i["_start"] < d3_start for i in incidents),
    }
    out.append((sum(handled.values()), "; ".join(k for k, v in handled.items() if v)))
    linked = sum(1 for tr in truth if tr["incident"] in found
                 and found[tr["incident"]]["change_ticket"] == tr["change_ticket"])
    out.append((linked, ""))
    return out


def off_contract_check(run_dir, truth):
    """Rows billed off the contract rate in the run's FOCUS table, and whether they are all the planted kind."""
    rate = next(tr for tr in truth if tr["type"] == "rate variance")
    rows = [r for r in read(run_dir / "focus_billing.csv")
            if abs(float(r["billed_cost"]) - float(r["contracted_cost"])) > 0.005]
    all_planted = all(r["model"] == rate["model"] and r["token_type"] == "output"
                      and D(rate["start"]) <= D(r["charge_date"]) <= D(rate["end"]) for r in rows)
    return len(rows), all_planted


def score(run_dir):
    """[{check, expected, got, pass, note}] for all 22 checks, in the answer key's order."""
    run_dir = Path(run_dir)
    key = read(DATA / "answer_key_tieouts.csv")
    own = read(run_dir / "tieout.csv")
    incidents = read(run_dir / "incidents.csv")
    truth = read(DATA / "truth_incidents.csv")
    decoys = read(DATA / "truth_decoys.csv")
    own_checks = iter(own)
    truth_results = iter(truth_checks(incidents, truth, decoys))
    rows = []
    for k in key:
        if k["check"].startswith("Stage 1: rows billed off the contract rate"):
            next(own_checks)                                  # the agent's two-way count
            count, all_planted = off_contract_check(run_dir, truth)
            got, ok, note = str(count), str(count) == k["expected"] and all_planted, ""
        elif k["check"].startswith(("Stage 3", "Stage 4")):
            value, note = next(truth_results)
            got = str(value)
            ok = got == k["expected"]
        else:
            mine = next(own_checks)
            got, note = mine["got"], mine["note"]
            ok = got == k["expected"] and mine["pass"] == "yes"
        rows.append({"check": k["check"], "expected": k["expected"], "got": got, "pass": "yes" if ok else "NO",
                     "note": note})
    return rows


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 1
    rows = score(argv[0])
    for r in rows:
        print(f"{'PASS' if r['pass'] == 'yes' else 'FAIL'}  {r['check']}: expected {r['expected']}, got {r['got']}"
              + (f" ({r['note']})" if r["note"] else ""))
    passed = sum(r["pass"] == "yes" for r in rows)
    print(f"\n{passed} of {len(rows)} checks pass")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
