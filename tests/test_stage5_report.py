"""Stage 5: the VP note, the forecast, and the 22 checks of the scope."""
import filecmp
import tempfile
import unittest
from pathlib import Path

from ai_spend_anomaly.__main__ import run
from ai_spend_anomaly.report import check_commentary

from tests.helpers import COMMENTARY, MONTH, SAMPLE, answer_key, sample_run, score_run


class TestVpNote(unittest.TestCase):
    def test_every_vp_figure_equals_its_answer_key(self):
        got = [{"figure": k, "value": v} for k, v in sample_run()["figures"]]
        self.assertEqual(got, answer_key("vp_summary"))

    def test_the_note_names_every_still_running_issue(self):
        note = sample_run()["note"]
        running = [i for i in sample_run()["incidents"] if i["escalate"] and i["status"] in ("still running",
                                                                                          "still billing")]
        self.assertEqual(len(running), 5)
        still = note.split("Still running at month end:")[1].split("\n")[0]
        for i in running:
            self.assertIn(i["id"], still)

    def test_the_note_shows_the_headline_figures(self):
        note = sample_run()["note"]
        for text in ("$569,435", "$451,000", "$144,275.51", "$666,251.00", "$429,759.94", "$236,491.06",
                     "$37.43", "$49.97"):
            self.assertIn(text, note)

    def test_approved_commentary_goes_into_the_note(self):
        self.assertEqual(sample_run()["commentary_status"], "approved")
        self.assertIn("Approved by: Sample analyst", sample_run()["note"])

    def test_commentary_with_a_made_up_figure_or_no_sign_off_is_left_out(self):
        note = sample_run()["note"].split("## Commentary")[0]
        self.assertTrue(any("$15,192.70" in p for p in check_commentary(
            "Two smaller issues add $15,192.70.\nApproved by: A. Analyst", note)))
        self.assertTrue(any("Approved by" in p for p in check_commentary("Spend was $569,435.", note)))
        self.assertEqual(check_commentary("Spend was $569,435 (about $569.4K).\nApproved by: A. Analyst", note), [])

    def test_without_commentary_the_note_says_it_is_waiting(self):
        out = Path(tempfile.mkdtemp(prefix="asa_test_"))
        code, result = run(MONTH, out, None, quiet=True)
        self.assertEqual(code, 0)
        self.assertIn("Commentary waiting for analyst review", result["note"])


class TestScope(unittest.TestCase):
    def test_two_stage5_checks_pass(self):
        checks = [c for c in sample_run()["checks"].rows if c["stage"] == 5]
        self.assertEqual([c["pass"] for c in checks], ["yes", "yes"])

    def test_all_22_checks_pass_and_match_the_answer_key(self):
        got = score_run.score(sample_run()["out"])
        want = answer_key("tieouts")
        self.assertEqual(len(got), 22)
        for g, w in zip(got, want):
            self.assertEqual((g["check"], g["expected"], g["got"], g["pass"]),
                             (w["check"], w["expected"], w["got"], w["pass"]))

    def test_the_saved_sample_run_matches_a_fresh_run(self):
        fresh, saved = sample_run()["out"], SAMPLE / MONTH
        for f in sorted(fresh.rglob("*")):
            if f.is_file():
                rel = f.relative_to(fresh)
                self.assertTrue(filecmp.cmp(f, saved / rel, shallow=False),
                                f"{rel} differs: rerun the sample (see CLAUDE.md)")


if __name__ == "__main__":
    unittest.main()
