"""Stage 3: the five detectors, incidents, types and excess cost."""
import datetime as dt
import unittest

from ai_spend_anomaly.detect import (billing_variance, detect, governance_flags, group_flags, spike_flags,
                                     unit_and_mix_flags)
from ai_spend_anomaly.zscore import robust_z
from tests.helpers import DATA_DIR, answer_key, mini_spend, read, sample_run, score_run

truth_checks = score_run.truth_checks

PLANT = 50          # the day a problem starts in the made-up series (a Saturday is day 54)


def kinds(spend, focus):
    _flags, incidents, _var = detect(spend, focus)
    return [(i["type"], i["escalate"]) for i in incidents]


class TestSpike(unittest.TestCase):
    def test_three_times_normal_volume_is_flagged(self):
        def tweak(i, row):
            if i == PLANT:
                row["requests"] *= 3
        spend, _ = mini_spend(requests=1_000_000, tweak=tweak)
        flags = spike_flags(spend)
        self.assertEqual([f["date"] for f in flags], [spend.dates[PLANT]])
        self.assertIn("3.0x same-weekday normal", flags[0]["detail"])

    def test_a_weekly_pattern_raises_nothing(self):
        def tweak(i, row):
            if i % 7 in (5, 6):
                row["requests"] //= 2          # quiet weekends
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak)
        self.assertEqual(detect(spend, focus)[1], [])

    def test_a_small_spike_under_500_dollars_is_ignored(self):
        def tweak(i, row):
            if i == PLANT:
                row["requests"] *= 3
        spend, _ = mini_spend(requests=100_000, tweak=tweak)     # about $105 a day
        self.assertEqual(spike_flags(spend), [])


class TestUnitCost(unittest.TestCase):
    def test_doubled_context_is_context_growth(self):
        def tweak(i, row):
            if i >= PLANT:
                row["in_tpr"] *= 2
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak)
        flags = [f for f in unit_and_mix_flags(spend) if f["detector"] == "unit"]
        # a 3-day median needs two high days, so the flag comes a day later...
        self.assertEqual(flags[0]["date"], spend.dates[PLANT + 1])
        # ...and the incident is back-dated to the day the change started
        _f, incidents, _v = detect(spend, focus)
        self.assertEqual([(i["type"], i["start"]) for i in incidents], [("context growth", spend.dates[PLANT])])

    def test_cache_hit_rate_collapse_is_a_cache_miss(self):
        def tweak(i, row):
            if i >= PLANT:
                row["cache"] = 0.05
        spend, focus = mini_spend(requests=1_000_000, in_tpr=2000, cache=0.6, tweak=tweak)
        details = [f["detail"] for f in unit_and_mix_flags(spend)]
        self.assertIn("cache hit rate 60% -> 5%", details)
        self.assertIn(("cache miss", True), kinds(spend, focus))


class TestModelMix(unittest.TestCase):
    def test_an_unapproved_model_is_a_model_swap(self):
        def tweak(i, row):
            if i >= PLANT:
                row["model"] = "M-2"
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak)
        mix = [f for f in unit_and_mix_flags(spend) if f["detector"] == "mix"]
        self.assertTrue(any("(not an approved model)" in f["detail"] for f in mix))
        self.assertEqual(mix[0]["date"], spend.dates[PLANT])
        self.assertIn(("model swap", True), kinds(spend, focus))


class TestGovernance(unittest.TestCase):
    def test_a_dev_weekend_runaway_is_flagged(self):
        def tweak(i, row):
            if i in (54, 55):                  # Saturday and Sunday
                row["requests"] *= 10
        spend, focus = mini_spend(requests=200_000, env="dev", tweak=tweak)
        gov = governance_flags(spend)
        self.assertEqual([f["date"].weekday() for f in gov], [5, 6])
        self.assertEqual(kinds(spend, focus), [("dev runaway", True)])

    def test_untagged_spend_over_100_a_day_is_flagged(self):
        spend, _ = mini_spend(n_days=40, requests=1000)
        d = spend.dates[35]
        spend.by_skill[(d, "untagged", "untagged")] = 150.0
        flags = governance_flags(spend)
        self.assertEqual([(f["team"], f["date"]) for f in flags], [("untagged", d)])


class TestBilling(unittest.TestCase):
    def test_a_line_billed_above_contract_is_found(self):
        spend, focus = mini_spend(n_days=40, requests=1_000_000)
        focus[-1]["billed"] += 12.34
        var = billing_variance(focus)
        self.assertEqual(len(var), 1)
        self.assertAlmostEqual(list(var.values())[0], 12.34, places=2)
        self.assertIn(("rate variance", True), kinds(spend, focus))


class TestSortingIncidents(unittest.TestCase):
    def test_spike_with_matching_ticket_growth_is_demand_driven(self):
        def tweak(i, row):
            if PLANT <= i < PLANT + 3:
                row["requests"] = int(row["requests"] * 1.7)
        tickets = {i: int(250_000 * 1.7) for i in range(PLANT, PLANT + 3)}
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak, tickets=tickets)
        self.assertEqual(kinds(spend, focus), [("demand-driven", False)])
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak)          # same spike, flat tickets
        self.assertEqual(kinds(spend, focus), [("volume spike", True)])

    def test_a_planned_event_is_noted_not_escalated(self):
        def tweak(i, row):
            if i == PLANT:
                row["requests"] *= 5
        spend, focus = mini_spend(requests=1_000_000, tweak=tweak)
        spend.inputs.planned = [{"date": spend.dates[PLANT].isoformat(), "team": "team-a", "skill": "skill-a"}]
        self.assertEqual(kinds(spend, focus), [("planned, pre-approved", False)])

    def test_flags_within_three_days_join_one_incident(self):
        d = dt.date(2026, 12, 1)
        flag = lambda n: {"date": d + dt.timedelta(days=n), "team": "t", "skill": "s", "detector": "spike"}
        self.assertEqual(len(group_flags([flag(0), flag(3)])), 1)
        self.assertEqual(len(group_flags([flag(0), flag(4)])), 2)


class TestRobustZ(unittest.TestCase):
    def test_robust_z_on_a_hand_made_series(self):
        history = [100, 102, 98, 101, 99, 100, 103, 97]
        self.assertAlmostEqual(robust_z(100, history), 0.0, places=6)
        self.assertGreater(robust_z(150, history), 3.5)
        self.assertLess(robust_z(50, history), -3.5)

    def test_one_earlier_spike_does_not_hide_the_next(self):
        history = [100, 102, 98, 101, 99, 100, 103, 97, 900]
        self.assertGreater(robust_z(150, history), 3.5)

    def test_flat_history_gives_no_score(self):
        self.assertIsNone(robust_z(500, [0] * 28))


class TestSampleStage3(unittest.TestCase):
    COLS = ["incident", "type", "escalate", "team", "skill", "first_flag", "start", "end", "status", "detectors",
            "estimated_excess_usd", "run_rate_excess_per_day_usd", "change_ticket", "first_detail"]

    def score(self):
        incidents = read(sample_run()["out"] / "incidents.csv")
        return truth_checks(incidents, read(DATA_DIR / "truth_incidents.csv"), read(DATA_DIR / "truth_decoys.csv"))

    def test_incidents_match_the_answer_key_column_by_column(self):
        got, want = sample_run()["incident_rows"], answer_key("incidents")
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertEqual({c: g[c] for c in self.COLS}, {c: w[c] for c in self.COLS}, g["incident"])

    def test_all_seven_planted_issues_are_found_and_escalated(self):
        self.assertEqual(self.score()[0], (7, "A1,A2,A3,A4,A5,A6,A7"))

    def test_each_is_found_within_its_lag_limit(self):
        self.assertEqual(self.score()[1][0], 7)

    def test_each_has_the_right_type(self):
        self.assertEqual(self.score()[2][0], 7)

    def test_no_false_positives(self):
        self.assertEqual(self.score()[3][0], 0)

    def test_estimated_excess_is_within_15_percent_of_the_truth(self):
        self.assertEqual(self.score()[4][0], 7)

    def test_all_four_decoys_are_handled(self):
        self.assertEqual(self.score()[5][0], 4)

    def test_december_excess_is_144275_51(self):
        esc = [i for i in sample_run()["incidents"] if i["escalate"]]
        self.assertAlmostEqual(sum(round(i["excess"], 2) for i in esc), 144275.51, places=2)

    def test_zscore_agrees_on_every_spike_incident_but_never_decides(self):
        rows = {r["incident"]: r for r in sample_run()["incident_rows"]}
        self.assertEqual(rows["INC-07"]["zscore_agrees"], "yes")       # retry loop
        self.assertEqual(rows["INC-10"]["zscore_agrees"], "yes")       # dev runaway
        self.assertEqual(rows["INC-03"]["max_robust_z"], "new spend")
        # the statistics also call Cyber week unusual; only the rules see it was demand
        for inc in ("INC-04", "INC-05"):
            self.assertEqual((rows[inc]["zscore_agrees"], rows[inc]["escalate"]), ("yes", "no"))


if __name__ == "__main__":
    unittest.main()
