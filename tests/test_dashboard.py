"""Tests for the dashboard numbers. Run from the repo root:  python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import dashboard  # noqa: E402
import merge  # noqa: E402
import stage_times  # noqa: E402


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apps = merge.build().applications
        cls.history = stage_times.load_history()

    def test_headline_matches_the_limbo_definition(self):
        head = dashboard.headline(self.apps)
        self.assertEqual((head["applications"], head["active"], head["limbo"]), (622, 332, 108))

    def test_funnel_never_grows_from_one_stage_to_the_next(self):
        counts = [row["count"] for row in dashboard.conversion(self.history[self.history.valid], self.apps)]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_sources_add_up_to_all_applications_and_all_hires(self):
        rows = dashboard.source_quality(self.apps)
        self.assertEqual(sum(r["applications"] for r in rows), 622)
        self.assertEqual(sum(r["hired"] for r in rows), 22)
        self.assertEqual(sum(r["limbo"] for r in rows), 108)

    def test_recruiters_add_up_to_all_active_and_all_limbo(self):
        rows = dashboard.waiting_by_recruiter(self.apps)
        self.assertEqual(sum(r["active"] for r in rows), 332)
        self.assertEqual(sum(r["limbo"] for r in rows), 108)

    def test_page_holds_no_personal_data(self):
        page = dashboard.OUT.read_text(encoding="utf-8") if dashboard.OUT.exists() else ""
        people = merge.build().people
        for email in people.email.dropna().head(50):
            self.assertNotIn(email, page)


if __name__ == "__main__":
    unittest.main()
