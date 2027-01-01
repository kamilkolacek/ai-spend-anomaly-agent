"""Stage 4: investigation packets and the checks on Claude's ticket drafts."""
import contextlib
import io
import re
import unittest

from ai_spend_anomaly.__main__ import check_tickets
from ai_spend_anomaly.investigate import CONTROLS, check_ticket

from tests.helpers import DATA_DIR, SAMPLE, read, sample_run

TICKETS = SAMPLE / "2026-12" / "tickets"


class TestPackets(unittest.TestCase):
    def test_one_packet_per_escalated_incident(self):
        r = sample_run()
        escalated = sorted(i["id"] for i in r["incidents"] if i["escalate"])
        self.assertEqual(sorted(r["packets"]), escalated)
        self.assertEqual(len(escalated), 7)

    def test_each_incident_links_the_right_change_log_entry(self):
        """Scored against the planted answers: none for A6 (untagged) and A7 (rate variance)."""
        truth = {t["change_ticket"] for t in read(DATA_DIR / "truth_incidents.csv")} - {""}
        linked = {s["change_ticket"] for s in sample_run()["summary"]} - {""}
        self.assertEqual(linked, truth)
        by_type = {s["type"]: s["change_ticket"] for s in sample_run()["summary"]}
        self.assertEqual((by_type["unattributed spend"], by_type["rate variance"]), ("", ""))

    def test_the_two_decoy_change_log_entries_are_never_linked(self):
        tickets = {s["change_ticket"] for s in sample_run()["summary"]}
        self.assertFalse(tickets & {"KS-1432", "TT-880"})

    def test_every_packet_has_dollars_an_owner_and_a_control(self):
        for s in sample_run()["summary"]:
            text = sample_run()["packets"][s["incident"]]
            self.assertRegex(text, r"\*\*Estimated excess cost:\*\* \$[\d,]+\.\d\d")
            self.assertIn(f"**Goes to:** {s['owner']}", text)
            self.assertIn(CONTROLS[s["type"]], text)
            self.assertTrue(s["owner"])

    def test_unattributed_and_rate_variance_go_to_the_right_teams(self):
        owners = {s["type"]: s["owner"] for s in sample_run()["summary"]}
        self.assertTrue(owners["unattributed spend"].startswith("Cloud platform team"))
        self.assertTrue(owners["rate variance"].startswith("Provider management"))

    def test_rate_variance_packet_drafts_a_credit_request(self):
        inc = next(s for s in sample_run()["summary"] if s["type"] == "rate variance")
        self.assertIn("Drafted credit request", sample_run()["packets"][inc["incident"]])
        self.assertIn("$2,715.34", sample_run()["packets"][inc["incident"]])

    def test_packets_say_the_agent_only_recommends(self):
        for text in sample_run()["packets"].values():
            self.assertIn("never changes a budget, quota, policy or provider setting", text)


class TestTicketCheck(unittest.TestCase):
    def packet(self, inc_id):
        return sample_run()["packets"][inc_id]

    def test_the_sample_tickets_all_pass(self):
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(check_tickets(sample_run()["out"], TICKETS), 0)
        self.assertIn("7 of 7 ticket drafts pass", printed.getvalue())

    def test_a_figure_not_in_the_packet_fails(self):
        problems = check_ticket("Cost: $99,999.00 of excess. KS-1467 is the likely cause.", self.packet("INC-01"))
        self.assertTrue(any("99,999.00" in p for p in problems))

    def test_a_rounded_figure_from_the_packet_passes(self):
        self.assertEqual(check_ticket("About $60.6K of excess so far. KS-1467 looks like the cause.",
                                      self.packet("INC-01")), [])

    def test_a_cause_the_packet_lacks_fails(self):
        problems = check_ticket("Caused by KS-1432, the re-index.", self.packet("INC-01"))
        self.assertTrue(any("KS-1432" in p for p in problems))

    def test_no_linked_change_means_the_draft_must_say_unconfirmed(self):
        packet = self.packet("INC-06")
        self.assertTrue(check_ticket("Someone started a new Azure deployment. $12,477.36 so far.", packet))
        self.assertEqual(check_ticket("Cause unconfirmed. $12,477.36 so far.", packet), [])

    def test_sample_tickets_name_only_their_own_change(self):
        for s in sample_run()["summary"]:
            text = (TICKETS / f"{s['incident']}.md").read_text(encoding="utf-8")
            named = set(re.findall(r"\b[A-Z]{2}-\d{3,}\b", text))
            self.assertEqual(named, {s["change_ticket"]} - {""})


if __name__ == "__main__":
    unittest.main()
