"""Stage 1: read three cloud bills into one FOCUS-style table."""
import unittest

from ai_spend_anomaly.normalize import parse_azure, parse_bedrock, parse_vertex

from tests.helpers import answer_key, sample_run


class TestParsers(unittest.TestCase):
    def test_bedrock_usage_type_and_1k_units(self):
        row = {"line_item_usage_start_date": "2026-12-01T00:00:00Z",
               "line_item_usage_type": "USW2-BR-LARGE-cache-read-input-tokens", "line_item_usage_amount": "12.5",
               "line_item_unblended_cost": "0.00", "resource_tags_user_team": "t", "resource_tags_user_skill": "s",
               "resource_tags_user_env": "prod"}
        r = parse_bedrock([row])[0]
        self.assertEqual((r["model"], r["token_type"], r["tokens"]), ("BR-LARGE", "cached_input", 12500))
        self.assertEqual(r["date"].isoformat(), "2026-12-01")

    def test_azure_us_dates_json_tags_and_1k_units(self):
        row = {"Date": "12/05/2026", "MeterName": "AZ-MINI Output Tokens", "Quantity": "2.001",
               "CostInBillingCurrency": "1.20", "Tags": '{"team": "t", "skill": "s", "env": "dev"}'}
        r = parse_azure([row])[0]
        self.assertEqual((r["date"].isoformat(), r["model"], r["token_type"], r["tokens"], r["env"]),
                         ("2026-12-05", "AZ-MINI", "output", 2001, "dev"))

    def test_vertex_raw_tokens_and_labels(self):
        row = {"usage_start_time": "2026-12-02T08:00:00Z", "sku_description": "VX-PRO cached input tokens",
               "usage_amount": "123456", "cost": "0.04", "labels": "team=t;skill=s;env=prod"}
        r = parse_vertex([row])[0]
        self.assertEqual((r["model"], r["token_type"], r["tokens"], r["team"]), ("VX-PRO", "cached_input", 123456, "t"))

    def test_rows_with_no_tags_are_kept_as_untagged(self):
        az = {"Date": "12/22/2026", "MeterName": "AZ-LARGE Input Tokens", "Quantity": "1", "CostInBillingCurrency": "9",
              "Tags": ""}
        gcp = {"usage_start_time": "2026-12-02T08:00:00Z", "sku_description": "VX-PRO input tokens",
               "usage_amount": "1", "cost": "0", "labels": ""}
        for r in parse_azure([az]) + parse_vertex([gcp]):
            self.assertEqual((r["team"], r["skill"], r["env"]), ("untagged", "untagged", "untagged"))


class TestSampleStage1(unittest.TestCase):
    def test_eight_stage1_checks_pass_and_match_the_answer_key(self):
        checks = [c for c in sample_run()["checks"].rows if c["stage"] == 1]
        key = [k for k in answer_key("tieouts") if k["check"].startswith("Stage 1")]
        self.assertEqual(len(checks), 8)
        self.assertTrue(all(c["pass"] == "yes" for c in checks))
        for c, k in zip(checks, key):
            self.assertEqual(str(c["got"]), k["got"], c["check"])

    def test_normalized_table_has_every_export_row(self):
        self.assertEqual(len(sample_run()["focus"]), 4046)

    def test_untagged_spend_is_kept_in_the_table(self):
        untagged = [r for r in sample_run()["focus"] if r["team"] == "untagged"]
        self.assertEqual({r["provider"] for r in untagged}, {"azure_openai"})
        self.assertAlmostEqual(sum(r["billed"] for r in untagged), 12477.36, places=2)

    def test_contracted_cost_is_tokens_at_the_rate_card(self):
        r = next(r for r in sample_run()["focus"] if r["model"] == "BR-LARGE" and r["token_type"] == "output")
        self.assertEqual(r["contract_rate"], 15.0)
        self.assertAlmostEqual(r["contracted"], round(r["tokens"] * 15.0 / 1e6, 2), places=2)

    def test_focus_file_has_the_focus_columns(self):
        header = (sample_run()["out"] / "focus_billing.csv").read_text().splitlines()[0]
        self.assertEqual(header, "charge_date,provider,model,token_type,tokens,billed_cost,contract_rate_per_1m,"
                                 "contracted_cost,team,skill,env")


if __name__ == "__main__":
    unittest.main()
