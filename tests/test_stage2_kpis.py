"""Stage 2: KPIs, budget pace and the month-over-month walk."""
import unittest

from ai_spend_anomaly.kpis import daily_kpis

from tests.helpers import answer_key, mini_spend, read, sample_run


class TestSampleStage2(unittest.TestCase):
    def test_five_stage2_checks_pass_and_match_the_answer_key(self):
        checks = [c for c in sample_run()["checks"].rows if c["stage"] == 2]
        key = [k for k in answer_key("tieouts") if k["check"].startswith("Stage 2")]
        self.assertEqual(len(checks), 5)
        for c, k in zip(checks, key):
            self.assertEqual((c["check"], str(c["expected"]), str(c["got"]), c["pass"]),
                             (k["check"], k["expected"], k["got"], k["pass"]))

    def test_monthly_kpis_match_the_answer_key_exactly(self):
        got = [{k: str(v) for k, v in r.items()} for r in sample_run()["kpi_rows"]]
        self.assertEqual(got, answer_key("monthly_kpis"))

    def test_budget_vs_actual_matches_the_answer_key(self):
        self.assertEqual(sample_run()["budget_rows"], answer_key("budget_dec26"))

    def test_walk_matches_the_answer_key_line_by_line(self):
        got = [list(r.values()) for r in sample_run()["walk_rows"]]
        want = [list(r.values()) for r in answer_key("bridge_dec26")]
        self.assertEqual(got, want)

    def test_walk_parts_add_up_to_the_change_in_spend(self):
        p = sample_run()["walk_parts"]
        self.assertAlmostEqual(p["volume"] + p["unit_cost"] + p["untagged"] + p["rate"], 165347.18, places=2)
        self.assertAlmostEqual(p["untagged"], 12477.36, places=2)
        self.assertAlmostEqual(p["rate"], 2715.34, places=2)

    def test_daily_kpi_file_has_one_row_per_billing_line(self):
        rows = read(sample_run()["out"] / "kpis_daily.csv")
        self.assertEqual(len(rows), len(sample_run()["spend"].by_line))


class TestKpiFormulas(unittest.TestCase):
    def test_cost_per_request_tokens_per_request_and_cache_hit_rate(self):
        spend, _ = mini_spend(n_days=1, requests=1000, in_tpr=200, cache=0.25, out_tpr=50)
        row = daily_kpis(spend)[0]
        # 200,000 input tokens: 150,000 at $1/M + 50,000 cached at $0.10/M, plus 50,000 output at $5/M = $0.405
        self.assertEqual(row["billed_cost_usd"], "0.41")
        self.assertEqual(row["input_tokens_per_request"], "200.0")
        self.assertEqual(row["output_tokens_per_request"], "50.0")
        self.assertEqual(row["cache_hit_rate"], "0.2500")

    def test_a_day_with_zero_requests_leaves_the_ratios_blank(self):
        spend, _ = mini_spend(n_days=1, requests=0)
        spend.by_line[next(iter(spend.by_line))] = 5.0      # cost with no requests, like untagged spend
        row = daily_kpis(spend)[0]
        self.assertEqual((row["requests"], row["cost_per_1k_requests_usd"], row["cache_hit_rate"]), (0, "", ""))
        self.assertIsNone(spend.metric(spend.dates[0], "team-a", "skill-a", "cpr"))


if __name__ == "__main__":
    unittest.main()
