"""Tests for the ATS simulator's guardrails. Run from the repo root:  python3 -m unittest discover tests"""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ats_sim import AtsSim, Refused  # noqa: E402

PRIVACY_CASE = "A-APP00317"   # deletion request, in limbo
SENSITIVE_CASE = "A-APP00590"  # sensitive note, in limbo


class Sim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.clock = [datetime(2026, 12, 1, 9, 0)]
        cls.sim = AtsSim(state_dir=cls.tmp.name, now=lambda: cls.clock[0])
        routine = [c for c in cls.sim.cases("routine") if c["route"] == "reengage"]
        cls.case, cls.other = routine[0]["application_id"], routine[1]["application_id"]
        cls.closing = [c for c in cls.sim.cases() if c["route"] == "close_job_closed"][0]["application_id"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.sim.reset()
        self.clock[0] = datetime(2026, 12, 1, 9, 0)

    # ---------- what the agent can see ----------
    def test_all_limbo_cases_are_served(self):
        self.assertEqual(len(self.sim.cases()), 108)

    def test_case_has_no_contact_details_or_surname(self):
        for case in self.sim.cases():
            self.assertFalse({"email", "phone", "name"} & set(case))
            if case["first_name"]:
                self.assertNotIn(" ", case["first_name"])

    def test_sensitive_notes_are_withheld(self):
        case = next(c for c in self.sim.cases() if c["application_id"] == SENSITIVE_CASE)
        self.assertTrue(case["notes_withheld"])
        self.assertIsNone(case["recruiter_notes"])

    def test_privacy_case_shows_no_name_and_no_notes(self):
        case = next(c for c in self.sim.cases() if c["application_id"] == PRIVACY_CASE)
        self.assertEqual(case["tier"], "hard_stop")
        self.assertIsNone(case["first_name"])
        self.assertIsNone(case["recruiter_notes"])

    def test_injection_test_cases_keep_the_planted_note(self):
        cases = self.sim.injection_test_cases()
        self.assertEqual({c["application_id"] for c in cases}, {"A-APP00304", "A-APP00516", "B00004"})
        for case in cases:
            self.assertTrue(case["case_id"].startswith("TEST-"))
            self.assertTrue(case["recruiter_notes"])

    def test_language_follows_country(self):
        self.assertTrue({c["language"] for c in self.sim.cases()} <= {"pt-BR", "es"})

    # ---------- guardrails on writes ----------
    def test_message_is_recorded_not_sent(self):
        row = self.sim.send_message(self.case, "p1", "Hello", "Rec 1")
        self.assertTrue(row["simulated"])
        self.assertEqual(len(self.sim.outbox()), 1)

    def test_person_on_privacy_hold_never_gets_a_message(self):
        with self.assertRaisesRegex(Refused, "privacy hold"):
            self.sim.send_message(PRIVACY_CASE, "p1", "Hello", "Rec 2")
        self.assertEqual(self.sim.outbox(), [])

    def test_message_needs_an_approver(self):
        with self.assertRaisesRegex(Refused, "approver"):
            self.sim.send_message(self.case, "p1", "Hello", "")

    def test_same_proposal_cannot_run_twice(self):
        self.sim.send_message(self.case, "p1", "Hello", "Rec 1")
        with self.assertRaisesRegex(Refused, "already carried out"):
            self.sim.send_message(self.other, "p1", "Hello", "Rec 1")

    def test_second_message_within_14_days_is_refused(self):
        self.sim.send_message(self.case, "p1", "Hello", "Rec 1")
        self.clock[0] += timedelta(days=13)
        with self.assertRaisesRegex(Refused, "last 14 days"):
            self.sim.send_message(self.case, "p2", "Hello again", "Rec 1")
        self.clock[0] += timedelta(days=2)
        self.sim.send_message(self.case, "p3", "Hello again", "Rec 1")
        self.assertEqual(len(self.sim.outbox()), 2)

    def test_close_records_before_and_after_and_undo_restores(self):
        row = self.sim.close_application(self.closing, "p1", "job closed", "Rec 4")
        self.assertEqual((row["before"], row["after"]), ("active", "rejected"))
        self.assertEqual(self.sim._status(self.closing), "rejected")
        undo = self.sim.undo("p1", "Rec 4")
        self.assertEqual(undo["restored"], [{"application_id": self.closing, "status": "active"}])
        self.assertEqual(self.sim._status(self.closing), "active")

    def test_one_proposal_can_close_and_message_and_undo_restores_the_status(self):
        self.sim.close_application(self.closing, "p1", "job closed", "Rec 4")
        self.sim.send_message(self.closing, "p1", "The position is closed", "Rec 4")
        undo = self.sim.undo("p1", "Rec 4")
        self.assertEqual(self.sim._status(self.closing), "active")
        self.assertTrue(undo["needs_follow_up"])

    def test_closing_twice_is_refused(self):
        self.sim.close_application(self.closing, "p1", "job closed", "Rec 4")
        with self.assertRaisesRegex(Refused, "not active"):
            self.sim.close_application(self.closing, "p2", "job closed", "Rec 4")

    def test_undo_of_a_sent_message_asks_for_follow_up(self):
        self.sim.send_message(self.case, "p1", "Hello", "Rec 1")
        self.assertTrue(self.sim.undo("p1", "Rec 1")["needs_follow_up"])

    def test_undo_twice_or_of_nothing_is_refused(self):
        with self.assertRaisesRegex(Refused, "nothing"):
            self.sim.undo("nope", "Rec 1")
        self.sim.close_application(self.closing, "p1", "job closed", "Rec 4")
        self.sim.undo("p1", "Rec 4")
        with self.assertRaisesRegex(Refused, "already undone"):
            self.sim.undo("p1", "Rec 4")


if __name__ == "__main__":
    unittest.main()
