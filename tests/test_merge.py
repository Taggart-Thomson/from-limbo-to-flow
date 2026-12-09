"""Tests for the merge rules. Run from the repo root:  python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import merge  # noqa: E402
from merge import Identity, same_person  # noqa: E402


class Keys(unittest.TestCase):
    def test_phone_key_ignores_format_and_country_code(self):
        self.assertEqual(merge.phone_key("+55 11 90000-1234"), "11900001234")
        self.assertEqual(merge.phone_key("11900001234"), "11900001234")
        self.assertEqual(merge.phone_key("5511900001234"), "11900001234")
        self.assertEqual(merge.phone_key("(11) 90000-1234"), "11900001234")

    def test_email_key_ignores_case_spaces_and_dots(self):
        self.assertEqual(merge.email_key(" MARIA.EXEMPLO@GMAIL.TEST "), merge.email_key("mariaexemplo@gmail.test"))

    def test_email_key_keeps_the_domain_apart(self):
        self.assertNotEqual(merge.email_key("pessoa.teste@mail.test"), merge.email_key("pessoa.teste@hotmail.test"))

    def test_name_key_ignores_accents_and_case(self):
        self.assertEqual(merge.name_key("FULANA EXEMPLO ARAÚJO"), "fulana exemplo araujo")
        self.assertEqual(merge.first_two("Beltrano Teste García"), merge.first_two("Beltrano Teste"))


class SamePerson(unittest.TestCase):
    def test_messy_copy_of_the_same_person_merges(self):
        a = Identity("+55 11 90000-1234", "maria.exemplo@gmail.test", "Maria Exemplo Teste")
        b = Identity("11900001234", "MARIA.EXEMPLO@GMAIL.TEST", "MARIA EXEMPLO TESTE")
        self.assertEqual(same_person(a, b)[0], "merge")

    def test_shortened_name_and_dotless_email_still_merge(self):
        a = Identity("+57 31 90000-2345", "joana.modelo34@gmail.test", "Joana Modelo Sánchez")
        b = Identity("31900002345", "joanamodelo34@gmail.test", "Joana Modelo")
        self.assertEqual(same_person(a, b)[0], "merge")

    def test_shared_email_with_different_phone_is_not_merged(self):
        a = Identity("+52 24 90000-3456", "pedro.amostra@mail.test", "Pedro Amostra Pérez")
        b = Identity("+57 21 90000-4567", "pedro.amostra@mail.test", "Pedro Amostra Rojas")
        self.assertEqual(same_person(a, b), ("review", "same email, different phone"))

    def test_homonym_is_not_merged(self):
        a = Identity("+55 87 90000-5678", "caio.ficticio@gmail.test", "Caio Ficticio Oliveira")
        b = Identity("+55 53 90000-6789", "caio.ficticio83@gmail.test", "Caio Ficticio Oliveira")
        self.assertEqual(same_person(a, b), ("review", "same full name, different phone and email"))

    def test_same_phone_alone_is_not_enough(self):
        a = Identity("+55 11 90000-0000", "ana.lima@mail.test", "Ana Lima Costa")
        b = Identity("11900000000", "bruno.reis@mail.test", "Bruno Reis Melo")
        self.assertEqual(same_person(a, b), ("review", "same phone, different email and name"))

    def test_unrelated_people_are_different(self):
        a = Identity("+55 11 90000-0000", "ana.lima@mail.test", "Ana Lima Costa")
        b = Identity("+55 21 98888-7777", "bruno.reis@mail.test", "Bruno Reis Melo")
        self.assertEqual(same_person(a, b)[0], "different")


class Survivor(unittest.TestCase):
    @staticmethod
    def group(*rows):
        return pd.DataFrame([{"ats": a, "record_id": a + "1", "status": s, "stage": st, "last_contact": pd.Timestamp(d)}
                             for a, s, st, d in rows])

    def test_hired_beats_a_more_recent_record(self):
        g = self.group(("A", "hired", "5 Offer", "2026-06-01"), ("B", "active", "2 Recruiter screen", "2026-11-20"))
        self.assertEqual(merge.pick_survivor(g).ats, "A")

    def test_most_recent_contact_wins_when_statuses_differ(self):
        g = self.group(("A", "archived", "2 Recruiter screen", "2026-05-23"), ("B", "active", "5 Offer", "2026-11-20"))
        self.assertEqual(merge.pick_survivor(g).ats, "B")

    def test_two_active_records_keep_the_further_stage(self):
        g = self.group(("A", "active", "1 Review", "2026-11-14"), ("B", "active", "5 Offer", "2026-11-11"))
        self.assertEqual(merge.pick_survivor(g).ats, "B")

    def test_full_tie_goes_to_ats_a(self):
        g = self.group(("B", "rejected", "3 Manager interview", "2026-07-01"), ("A", "rejected", "3 Manager interview", "2026-07-01"))
        self.assertEqual(merge.pick_survivor(g).ats, "A")


class OnTheData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = merge.build()

    def test_reproduces_the_brief(self):
        self.assertEqual(len(self.m.records), 630)
        self.assertEqual(len(self.m.people), 520)
        self.assertEqual(int((self.m.people.in_ats == "A+B").sum()), 110)

    def test_three_duplicated_jobs_become_one_each(self):
        self.assertEqual(len(self.m.jobs), 12)
        merged = set(self.m.jobs[self.m.jobs.source_job_ids.str.contains("|", regex=False)].source_job_ids)
        self.assertEqual(merged, {"A-1001|B-203", "A-1003|B-204", "A-1005|B-206"})

    def test_headcount_is_not_double_counted(self):
        jobs = self.m.jobs.set_index("job_id")
        self.assertEqual(jobs.loc["A-1001", "headcount"], 3)

    def test_one_application_per_person_per_job(self):
        self.assertEqual(len(self.m.applications), 622)
        self.assertFalse(self.m.applications.duplicated(["person_id", "job_id"]).any())

    def test_no_source_record_is_lost(self):
        self.assertEqual(set(self.m.crosswalk.record_id), set(self.m.records.record_id))
        self.assertTrue(self.m.crosswalk.application_id.isin(self.m.applications.application_id).all())
        self.assertEqual(int(self.m.crosswalk.superseded.sum()), 8)

    def test_people_sharing_an_email_stay_separate(self):
        a = self.m.crosswalk.set_index("record_id").person_id
        ids = self.m.records.set_index("record_id")
        ids = ids.assign(email_key=ids.email.map(merge.email_key), phone_key=ids.phone.map(merge.phone_key))
        shared = [g for _, g in ids[ids.email != ""].groupby("email_key") if len(g) == 2 and g.phone_key.nunique() == 2]
        self.assertGreater(len(shared), 0)
        for pair in shared:
            self.assertEqual(a[pair.index].nunique(), 2)

    def test_privacy_hold_covers_six_people(self):
        self.assertEqual(int(self.m.people.do_not_contact.sum()), 6)
        self.assertEqual(int(self.m.people.deletion_requested.sum()), 4)


if __name__ == "__main__":
    unittest.main()
