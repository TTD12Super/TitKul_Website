"""Multi-site publishing — Level 1: UNIT tests (public website API).

SQL fragment builders only, no database.
Run: cd public_site_api && .venv/bin/python -m unittest tests.test_multisite_l1_unit -v
"""
from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi import HTTPException

import app as public_api


class NewsSiteClauseTests(unittest.TestCase):
    """UT-PUB-01..07: news_site_clause()"""

    def test_ut01_each_known_site_is_parameterised(self) -> None:
        with patch.object(public_api, "news_has_sites_column", return_value=True):
            for site in ("main", "mamnon", "phothong"):
                sql, params = public_api.news_site_clause(site)
                self.assertIn("FIND_IN_SET(%s", sql)
                self.assertEqual(params, (site,))
                self.assertNotIn(site, sql)  # value never interpolated into SQL

    def test_ut02_unknown_site_404(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            public_api.news_site_clause("hacker")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_ut03_non_string_defaults_to_main(self) -> None:
        with patch.object(public_api, "news_has_sites_column", return_value=True):
            self.assertEqual(public_api.news_site_clause(object())[1], ("main",))

    def test_ut04_before_migration_main_shows_everything(self) -> None:
        with patch.object(public_api, "news_has_sites_column", return_value=False):
            self.assertEqual(public_api.news_site_clause("main"), ("", ()))

    def test_ut05_before_migration_new_sites_show_nothing(self) -> None:
        with patch.object(public_api, "news_has_sites_column", return_value=False):
            for site in ("mamnon", "phothong"):
                self.assertEqual(public_api.news_site_clause(site), (" AND 1=0", ()))

    def test_ut06_query_pattern_matches_codes(self) -> None:
        import re
        for site in public_api.PUBLIC_SITE_CODES:
            self.assertRegex(site, public_api.SITE_QUERY_PATTERN)
        for bad in ("", "MAIN", "main,mamnon", "mamnon ", "x"):
            self.assertIsNone(re.fullmatch(public_api.SITE_QUERY_PATTERN.strip("^$"), bad))

    def test_ut07_column_check_failure_is_safe(self) -> None:
        public_api._NEWS_SITES_COLUMN.clear()
        try:
            with patch.object(public_api, "one", side_effect=RuntimeError("db down")):
                self.assertFalse(public_api.news_has_sites_column())
            self.assertNotIn("value", public_api._NEWS_SITES_COLUMN)  # failure is not cached
        finally:
            public_api._NEWS_SITES_COLUMN.clear()


class CaseStudyFloorTests(unittest.TestCase):
    """UT-PUB-08..10: case_study_floor()"""

    def test_ut08_main_case_study_hides_legacy_rows(self) -> None:
        self.assertEqual(public_api.case_study_floor("case-study", "main"), " AND id >= 678")

    def test_ut09_new_sites_have_no_legacy_floor(self) -> None:
        self.assertEqual(public_api.case_study_floor("case-study", "mamnon"), "")
        self.assertEqual(public_api.case_study_floor("case-study", "phothong"), "")

    def test_ut10_news_never_has_floor(self) -> None:
        for site in ("main", "mamnon", "phothong"):
            self.assertEqual(public_api.case_study_floor("tin-tuc", site), "")


if __name__ == "__main__":
    unittest.main()
