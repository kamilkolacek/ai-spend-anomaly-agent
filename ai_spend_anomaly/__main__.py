"""Command line.

The monthly run:
    python3 -m ai_spend_anomaly 2026-12
    python3 -m ai_spend_anomaly 2026-12 --commentary examples/sample-run/vp_commentary.md

After /investigate in Claude Code has drafted the engineering tickets:
    python3 -m ai_spend_anomaly check-tickets output/2026-12

After /vp-note has drafted the VP commentary:
    python3 -m ai_spend_anomaly check-vp-note output/2026-12/vp_commentary_draft.md

Files written to output/<month>/: focus_billing.csv, tieout.md (and .csv), kpis_daily.csv,
kpis_monthly.csv, budget.csv, walk.csv, flags.csv, incidents.csv, packets/, investigation_summary.csv,
vp_figures.csv and vp_note.md. The agent writes nowhere else and sends nothing anywhere.
"""
import argparse
import csv
import sys
from pathlib import Path

from .data import DATA_DIR, Inputs, month_bounds, month_name, next_month, previous_month
from .detect import FLAG_COLUMNS, INCIDENT_COLUMNS, detect, flag_rows, incident_rows
from .investigate import SUMMARY_COLUMNS, build_packets, check_ticket
from .kpis import Spend, budget_vs_actual, daily_kpis, monthly_kpis, monthly_totals, spend_walk
from .normalize import FOCUS_COLUMNS, focus_table, normalize
from .report import check_commentary, overlaps, vp_figures, vp_note_markdown
from .safe_csv import safe_row
from .tieout import CHECK_COLUMNS, Checks, stage1_checks, stage2_checks, stage5_checks, tieout_markdown

OUTPUT_DIR = Path("output")
COMMENTARY_HEADING = "## Commentary"


def write_csv(path, rows, columns=None):
    columns = columns or (list(rows[0]) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(safe_row(r) for r in rows)


def shown(path):
    try:
        return str(Path(path).resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def note_without_commentary(note_text):
    """The VP note's figures: everything above the commentary section."""
    return note_text.split(COMMENTARY_HEADING)[0]


def run(month, out_root=OUTPUT_DIR, commentary_path=None, data_dir=DATA_DIR, quiet=False):
    """The whole monthly run. Returns (exit code, dict of results for the tests)."""
    say = (lambda *a: None) if quiet else print
    inputs = Inputs(data_dir)
    first, last = month_bounds(month)
    out = Path(out_root) / month
    (out / "packets").mkdir(parents=True, exist_ok=True)
    checks = Checks()

    # ---- stage 1: ingest and normalize
    focus = normalize(inputs, through=last)
    if not any(first <= r["date"] <= last for r in focus):
        print(f"No billing data for {month}.")
        return 1, {}
    write_csv(out / "focus_billing.csv", focus_table(focus), FOCUS_COLUMNS)
    stage1_checks(checks, inputs, focus, last)
    p, t = checks.count(1)
    say(f"Stage 1, ingest: {len(focus):,} billing rows from 3 clouds in one FOCUS-style table; {p} of {t} checks pass")

    # ---- stage 2: KPIs, budget and walk
    spend = Spend(focus, inputs, through=last)
    if previous_month(month) not in {d.strftime("%Y-%m") for d in spend.dates}:
        print(f"{month} needs the month before it in the data.")
        return 1, {}
    totals = monthly_totals(focus, spend)
    kpi_rows = monthly_kpis(totals)
    budget_rows = budget_vs_actual(spend, month)
    walk_rows, walk_parts = spend_walk(spend, totals, month)
    write_csv(out / "kpis_daily.csv", daily_kpis(spend))
    write_csv(out / "kpis_monthly.csv", kpi_rows)
    write_csv(out / "budget.csv", budget_rows)
    write_csv(out / "walk.csv", walk_rows)
    stage2_checks(checks, inputs, focus, spend, totals, budget_rows, walk_parts, month)
    p, t = checks.count(2)
    budget_total = sum(v for (m, _t), v in inputs.budgets.items() if m == month)
    say(f"Stage 2, KPIs: {month_name(month)} AI spend ${totals[month]['spend']:,.0f} against a "
        f"${budget_total:,.0f} budget; {p} of {t} checks pass")

    # ---- stage 3: detect
    flags, incidents, variance = detect(spend, focus)
    inc_rows = incident_rows(incidents)
    write_csv(out / "flags.csv", flag_rows(flags), FLAG_COLUMNS)
    write_csv(out / "incidents.csv", inc_rows, INCIDENT_COLUMNS)
    esc = [i for i in incidents if i["escalate"] and overlaps(i, month)]
    say(f"Stage 3, detect: {len(flags)} flags, {len(incidents)} incidents, {len(esc)} escalated, "
        f"estimated excess ${sum(round(i['excess'], 2) for i in esc):,.2f}")

    # ---- stage 4: investigate
    packets, summary = build_packets(incidents, spend, variance)
    for old in (out / "packets").glob("INC-*.md"):
        old.unlink()
    for inc_id, text in packets.items():
        (out / "packets" / f"{inc_id}.md").write_text(text, encoding="utf-8")
    write_csv(out / "investigation_summary.csv", summary, SUMMARY_COLUMNS)
    linked = sum(1 for s in summary if s["change_ticket"])
    say(f"Stage 4, investigate: {len(packets)} packets written, {linked} linked to a change-log entry")

    # ---- stage 5: report
    figures, raw = vp_figures(month, spend, totals, kpi_rows, budget_rows, incidents, variance)
    write_csv(out / "vp_figures.csv", [{"figure": k, "value": v} for k, v in figures], ["figure", "value"])
    stage5_checks(checks, month, kpi_rows, inc_rows, figures, {i["id"] for i in esc})
    note = vp_note_markdown(month, raw, kpi_rows, budget_rows, walk_parts, incidents)
    commentary, commentary_status = None, "waiting for review"
    if commentary_path:
        text = Path(commentary_path).read_text(encoding="utf-8")
        problems = check_commentary(text, note_without_commentary(note))
        if problems:
            commentary_status = "left out: " + "; ".join(problems)
        else:
            commentary, commentary_status = text, "approved"
    note = vp_note_markdown(month, raw, kpi_rows, budget_rows, walk_parts, incidents, commentary)
    (out / "vp_note.md").write_text(note, encoding="utf-8")
    p, t = checks.count(5)
    say(f"Stage 5, report: {month_name(next_month(month))} forecast ${raw['forecast_as_is']:,.0f} as is, "
        f"${raw['forecast_fixed']:,.0f} if the running issues are fixed; commentary {commentary_status}; "
        f"{p} of {t} checks pass")

    write_csv(out / "tieout.csv", checks.rows, CHECK_COLUMNS)
    (out / "tieout.md").write_text(tieout_markdown(checks, month), encoding="utf-8")
    passed, total = checks.count()
    say("")
    say(f"{passed} of {total} data checks pass. Wrote everything to {shown(out)}")
    say("Drafts only: nothing was sent, and no budget, quota or provider setting was changed.")
    return (0 if passed == total else 2), {
        "out": out, "inputs": inputs, "focus": focus, "spend": spend, "totals": totals, "kpi_rows": kpi_rows,
        "budget_rows": budget_rows, "walk_rows": walk_rows, "walk_parts": walk_parts, "flags": flags,
        "incidents": incidents, "incident_rows": inc_rows, "packets": packets, "summary": summary,
        "figures": figures, "raw": raw, "checks": checks, "note": note, "commentary_status": commentary_status,
        "variance": variance}


def check_tickets(run_dir, tickets_dir=None):
    """Check every ticket draft in <run>/tickets against its packet. Returns the exit code."""
    run_dir = Path(run_dir)
    tickets_dir = Path(tickets_dir) if tickets_dir else run_dir / "tickets"
    packets = sorted((run_dir / "packets").glob("INC-*.md"))
    failed = 0
    for packet in packets:
        ticket = tickets_dir / packet.name
        if not ticket.exists():
            print(f"{packet.stem}: no ticket draft yet")
            failed += 1
            continue
        problems = check_ticket(ticket.read_text(encoding="utf-8"), packet.read_text(encoding="utf-8"))
        print(f"{packet.stem}: " + ("ok" if not problems else "; ".join(problems)))
        failed += bool(problems)
    print(f"{len(packets) - failed} of {len(packets)} ticket drafts pass")
    return 0 if failed == 0 else 1


def check_vp_note(commentary_path, run_dir=None):
    commentary_path = Path(commentary_path)
    run_dir = Path(run_dir) if run_dir else commentary_path.parent
    note = (run_dir / "vp_note.md").read_text(encoding="utf-8")
    problems = check_commentary(commentary_path.read_text(encoding="utf-8"), note_without_commentary(note))
    for p in problems:
        print(p)
    print("Commentary passes." if not problems else f"{len(problems)} problem(s).")
    return 0 if not problems else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "check-tickets":
        ap = argparse.ArgumentParser(prog="python3 -m ai_spend_anomaly check-tickets")
        ap.add_argument("run_dir")
        ap.add_argument("--tickets", help="folder of ticket drafts (default: <run_dir>/tickets)")
        a = ap.parse_args(argv[1:])
        return check_tickets(a.run_dir, a.tickets)
    if argv and argv[0] == "check-vp-note":
        ap = argparse.ArgumentParser(prog="python3 -m ai_spend_anomaly check-vp-note")
        ap.add_argument("commentary")
        ap.add_argument("--run", help="the run folder with vp_note.md (default: the commentary's folder)")
        a = ap.parse_args(argv[1:])
        return check_vp_note(a.commentary, a.run)
    ap = argparse.ArgumentParser(prog="python3 -m ai_spend_anomaly",
                                 description="Find AI spend that costs more than it should, for one month.")
    ap.add_argument("month", help="the month to report on, e.g. 2026-12")
    ap.add_argument("--out", default=str(OUTPUT_DIR), help="output folder (default: output)")
    ap.add_argument("--commentary", help="Claude's VP commentary, checked and signed off")
    a = ap.parse_args(argv)
    code, _ = run(a.month, Path(a.out), a.commentary)
    return code


if __name__ == "__main__":
    sys.exit(main())
