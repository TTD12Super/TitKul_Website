"""Multi-site publishing — Level 1: UNIT tests (Sota API).

Pure functions / config only, no database, no network.
Run: cd sota_api && .venv/bin/python -m unittest tests.test_multisite_l1_unit -v
"""
from __future__ import annotations

import unittest

from fastapi import HTTPException

import app as sota_app
from module_config import NEWS_CONFIG, PUBLIC_SITE_CODES, PUBLIC_SITES_CONFIG, build_admin_module_config


class NormalizePublicSitesTests(unittest.TestCase):
    """UT-SOTA-01..10: normalize_public_sites()"""

    def test_ut01_single_site_string(self) -> None:
        self.assertEqual(sota_app.normalize_public_sites("main"), "main")

    def test_ut02_comma_string_is_reordered_canonically(self) -> None:
        self.assertEqual(sota_app.normalize_public_sites("phothong,mamnon"), "mamnon,phothong")

    def test_ut03_all_three_sites(self) -> None:
        self.assertEqual(sota_app.normalize_public_sites("phothong,main,mamnon"), "main,mamnon,phothong")

    def test_ut04_list_input(self) -> None:
        self.assertEqual(sota_app.normalize_public_sites(["mamnon", "main"]), "main,mamnon")

    def test_ut05_spaces_uppercase_and_duplicates_are_cleaned(self) -> None:
        self.assertEqual(sota_app.normalize_public_sites(" MamNon , mamnon,  MAIN "), "main,mamnon")

    def test_ut06_empty_string_rejected(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            sota_app.normalize_public_sites("")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_ut07_only_commas_rejected(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            sota_app.normalize_public_sites(" , ,")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_ut08_unknown_site_rejected_and_named(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            sota_app.normalize_public_sites("main,hacker")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("hacker", str(ctx.exception.detail))

    def test_ut09_sql_injection_like_value_rejected(self) -> None:
        with self.assertRaises(HTTPException):
            sota_app.normalize_public_sites("main') OR 1=1 --")

    def test_ut10_non_string_types_rejected(self) -> None:
        for bad in (None, 1, {"main": True}, 3.5):
            with self.subTest(value=bad), self.assertRaises(HTTPException):
                sota_app.normalize_public_sites(bad)

    def test_ut11_result_fits_db_column(self) -> None:
        # `table_news.sites` is VARCHAR(64)
        self.assertLessEqual(len(sota_app.normalize_public_sites(list(PUBLIC_SITE_CODES))), 64)


class PublicSitesConfigTests(unittest.TestCase):
    """UT-SOTA-12..15: module config exposed to the admin UI"""

    def test_ut12_three_sites_in_fixed_order(self) -> None:
        self.assertEqual(PUBLIC_SITE_CODES, ("main", "mamnon", "phothong"))
        self.assertTrue(all(item["label"] for item in PUBLIC_SITES_CONFIG))

    def test_ut13_sites_flag_only_on_news_while_case_studies_are_separated(self) -> None:
        enabled = {key for key, cfg in NEWS_CONFIG.items() if cfg.get("sites")}
        self.assertEqual(enabled, {"tin-tuc"})
        for cs_key, expected_api in (
            ("case-study", "/api/content/news"),
            ("case-study-mamnon", "/api/content/case-study-mamnon"),
            ("case-study-phothong", "/api/content/case-study-phothong"),
        ):
            self.assertIn(cs_key, NEWS_CONFIG)
            self.assertFalse(NEWS_CONFIG[cs_key].get("sites"))
            self.assertEqual(NEWS_CONFIG[cs_key].get("api_base"), expected_api)

    def test_ut14_admin_config_contains_public_sites(self) -> None:
        payload = build_admin_module_config(runtime_flags={})
        self.assertEqual([s["code"] for s in payload["public_sites"]], list(PUBLIC_SITE_CODES))
        self.assertTrue(payload["modules"]["news"]["tin-tuc"]["sites"])
        self.assertFalse(payload["modules"]["news"]["case-study"]["sites"])
        self.assertFalse(payload["modules"]["news"]["case-study-mamnon"]["sites"])
        self.assertFalse(payload["modules"]["news"]["case-study-phothong"]["sites"])

    def test_ut15_admin_config_is_a_copy(self) -> None:
        payload = build_admin_module_config(runtime_flags={})
        payload["public_sites"].append({"code": "evil", "label": "x"})
        self.assertNotIn("evil", PUBLIC_SITE_CODES)
        self.assertEqual(len(build_admin_module_config(runtime_flags={})["public_sites"]), 3)


if __name__ == "__main__":
    unittest.main()
