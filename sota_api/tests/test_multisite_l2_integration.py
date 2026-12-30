"""Multi-site publishing — Level 2: INTEGRATION tests (Sota API + real MariaDB schema).

Runs the real FastAPI routes against shadow copies of `table_news`, `table_seo` and
`table_gallery` (CREATE TABLE ... LIKE), so production rows are never read or written.
Run: cd sota_api && .venv/bin/python -m unittest tests.test_multisite_l2_integration -v
"""
from __future__ import annotations

import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as sota_app

SHADOWED = ("news", "seo", "gallery")
_real_table_name = sota_app.table_name


class SotaMultiSiteIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        tag = f"__ms_{secrets.token_hex(3)}"
        cls.mapping = {res: f"{sota_app.db_prefix()}{tag}_{res}" for res in SHADOWED}
        with sota_app.connection() as conn, conn.cursor() as cur:
            for res, shadow in cls.mapping.items():
                cur.execute(f"CREATE TABLE `{shadow}` LIKE `{_real_table_name(res)}`")
                # Ids far above production so cleanup code paths can never touch real rows.
                cur.execute(f"ALTER TABLE `{shadow}` AUTO_INCREMENT = 990000000")
            conn.commit()

        def shadow_table_name(resource: str) -> str:
            clean = resource.removeprefix("table_")
            return cls.mapping.get(clean) or _real_table_name(resource)

        cls.patcher = patch.object(sota_app, "table_name", side_effect=shadow_table_name)
        cls.patcher.start()
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {"id": 1, "username": "multisite-it"}
        cls.client = TestClient(sota_app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.patcher.stop()
        sota_app.app.dependency_overrides.pop(sota_app.get_current_user, None)
        with sota_app.connection() as conn, conn.cursor() as cur:
            for shadow in cls.mapping.values():
                cur.execute(f"DROP TABLE IF EXISTS `{shadow}`")
            conn.commit()

    # ------------------------------------------------------------------ helpers
    def _create(self, type_value: str, slug: str, **extra) -> int:
        data = {"tenvi": f"[IT] {slug}", "tenkhongdauvi": slug, "hienthi": 1, **extra}
        r = self.client.post(f"/api/content/news?type={type_value}", json={"data": data})
        self.assertEqual(r.status_code, 201, r.text)
        return int(r.json()["id"])

    def _stored_sites(self, record_id: int, type_value: str = "tin-tuc") -> str:
        r = self.client.get(f"/api/content/news/{record_id}?type={type_value}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["item"]["sites"]

    def _list_ids(self, type_value: str, site: str | None = None) -> set[int]:
        q = f"/api/content/news?type={type_value}&page_size=100" + (f"&site={site}" if site else "")
        r = self.client.get(q)
        self.assertEqual(r.status_code, 200, r.text)
        return {int(row["id"]) for row in r.json()["items"]}

    # ------------------------------------------------------------------ tests
    def test_it01_shadow_table_has_sites_column_with_main_default(self) -> None:
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(f"SHOW COLUMNS FROM `{self.mapping['news']}` LIKE 'sites'")
            col = cur.fetchone()
        self.assertIsNotNone(col, "migration 005 not applied")
        self.assertEqual(col["Default"], "main")

    def test_it02_create_without_sites_defaults_to_main(self) -> None:
        nid = self._create("tin-tuc", "it-default-main")
        self.assertEqual(self._stored_sites(nid), "main")

    def test_it03_create_with_two_sites_is_normalised(self) -> None:
        nid = self._create("tin-tuc", "it-two-sites", sites="phothong, MAMNON")
        self.assertEqual(self._stored_sites(nid), "mamnon,phothong")

    def test_it04_three_case_study_apis_are_strictly_isolated(self) -> None:
        # Web chính Case Study pins to main and rejects mamnon & phothong
        nid = self._create("case-study", "it-cs-main-only")
        self.assertEqual(self._stored_sites(nid, "case-study"), "main")
        for bad_site in ("mamnon", "phothong", "main,phothong"):
            bad = self.client.post(
                "/api/content/news?type=case-study",
                json={"data": {"tenvi": "x", "tenkhongdauvi": f"it-cs-bad-{bad_site[:4]}", "sites": bad_site}},
            )
            self.assertEqual(bad.status_code, 400, bad.text)

        # Dedicated Mầm non & Phổ thông Case Study APIs
        for endpoint, expected_type, expected_site in (
            ("/api/content/case-study-mamnon", "case-study-mamnon", "mamnon"),
            ("/api/content/case-study-phothong", "case-study-phothong", "phothong"),
        ):
            created = self.client.post(
                endpoint,
                json={"data": {"tenvi": f"[IT] {expected_type}", "tenkhongdauvi": f"it-{expected_type}", "hienthi": 1}},
            )
            self.assertEqual(created.status_code, 201, created.text)
            cs_id = int(created.json()["id"])
            listed = self.client.get(endpoint).json()["items"]
            self.assertIn(cs_id, {int(row["id"]) for row in listed})
            self.assertNotIn(cs_id, self._list_ids("case-study"))
            detail = self.client.get(f"{endpoint}/{cs_id}").json()["item"]
            self.assertEqual(detail["type"], expected_type)
            self.assertEqual(detail["sites"], expected_site)

    def test_it05_invalid_sites_rejected_and_nothing_written(self) -> None:
        before = self._list_ids("tin-tuc")
        for bad in ("", "hacker", "main,../../etc"):
            r = self.client.post("/api/content/news?type=tin-tuc", json={"data": {"tenvi": "x", "tenkhongdauvi": "it-bad", "sites": bad}})
            self.assertEqual(r.status_code, 400, bad)
        self.assertEqual(self._list_ids("tin-tuc"), before)

    def test_it06_update_changes_sites_and_keeps_other_fields(self) -> None:
        nid = self._create("tin-tuc", "it-update", sites="main", motavi="Tóm tắt giữ nguyên")
        r = self.client.patch(f"/api/content/news/{nid}?type=tin-tuc", json={"data": {"tenvi": "[IT] it-update", "sites": "mamnon"}})
        self.assertEqual(r.status_code, 200, r.text)
        item = self.client.get(f"/api/content/news/{nid}?type=tin-tuc").json()["item"]
        self.assertEqual(item["sites"], "mamnon")
        self.assertEqual(item["motavi"], "Tóm tắt giữ nguyên")

    def test_it07_update_without_sites_field_keeps_previous_sites(self) -> None:
        nid = self._create("tin-tuc", "it-keep", sites="phothong")
        r = self.client.patch(f"/api/content/news/{nid}?type=tin-tuc", json={"data": {"tenvi": "[IT] renamed"}})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self._stored_sites(nid), "phothong")

    def test_it08_update_with_empty_sites_rejected_and_unchanged(self) -> None:
        nid = self._create("tin-tuc", "it-empty-update", sites="mamnon")
        r = self.client.patch(f"/api/content/news/{nid}?type=tin-tuc", json={"data": {"tenvi": "x", "sites": ""}})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self._stored_sites(nid), "mamnon")

    def test_it09_admin_list_filters_by_site(self) -> None:
        a = self._create("tin-tuc", "it-filter-a", sites="main")
        b = self._create("tin-tuc", "it-filter-b", sites="mamnon")
        c = self._create("tin-tuc", "it-filter-c", sites="mamnon,phothong")
        self.assertTrue({a}.issubset(self._list_ids("tin-tuc", "main")))
        mamnon = self._list_ids("tin-tuc", "mamnon")
        self.assertTrue({b, c}.issubset(mamnon))
        self.assertNotIn(a, mamnon)
        phothong = self._list_ids("tin-tuc", "phothong")
        self.assertIn(c, phothong)
        self.assertNotIn(b, phothong)
        self.assertTrue({a, b, c}.issubset(self._list_ids("tin-tuc")))  # no filter = all

    def test_it10_list_filter_does_not_mix_types(self) -> None:
        cs = self._create("case-study", "it-type-cs")
        self.assertNotIn(cs, self._list_ids("tin-tuc", "main"))
        self.assertIn(cs, self._list_ids("case-study", "main"))

    def test_it11_invalid_list_filter_rejected(self) -> None:
        r = self.client.get("/api/content/news?type=tin-tuc&site=hacker")
        self.assertEqual(r.status_code, 400)

    def test_it12_filter_tolerates_legacy_spaces_in_column(self) -> None:
        nid = self._create("tin-tuc", "it-legacy-space", sites="main")
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(f"UPDATE `{self.mapping['news']}` SET sites='main, phothong' WHERE id=%s", (nid,))
            conn.commit()
        self.assertIn(nid, self._list_ids("tin-tuc", "phothong"))

    def test_it13_copy_keeps_sites(self) -> None:
        nid = self._create("tin-tuc", "it-copy-src", sites="mamnon,phothong")
        r = self.client.post(f"/api/content/news/{nid}/copy?type=tin-tuc")
        if r.status_code == 404:
            self.skipTest("copy endpoint not enabled for news")
        self.assertIn(r.status_code, (200, 201), r.text)
        new_id = int(r.json().get("id") or r.json().get("new_id"))
        self.assertEqual(self._stored_sites(new_id), "mamnon,phothong")

    def test_it14_delete_removes_from_every_site_list(self) -> None:
        nid = self._create("tin-tuc", "it-delete", sites="main,mamnon,phothong")
        r = self.client.delete(f"/api/content/news/{nid}?type=tin-tuc")
        self.assertEqual(r.status_code, 200, r.text)
        for site in ("main", "mamnon", "phothong"):
            self.assertNotIn(nid, self._list_ids("tin-tuc", site))

    def test_it15_module_config_endpoint_exposes_sites(self) -> None:
        cfg = self.client.get("/api/admin/module-config").json()
        self.assertEqual([s["code"] for s in cfg["public_sites"]], ["main", "mamnon", "phothong"])
        self.assertTrue(cfg["modules"]["news"]["tin-tuc"]["sites"])

    def test_it16_per_site_guides_are_validated_and_pinned_to_their_site(self) -> None:
        cfg = self.client.get("/api/admin/module-config").json()["modules"]["news"]
        for guide_type, site in (("guide-main", "main"), ("guide-mamnon", "mamnon"), ("guide-phothong", "phothong")):
            self.assertTrue(cfg[guide_type]["guide"])
            self.assertEqual(cfg[guide_type]["guide_site"], site)

        ok = self.client.post("/api/content/news?type=guide-mamnon", json={"data": {
            "tenvi": "[IT] HDSD H2School", "diachi": "h2school", "nghenghiep": "Phụ huynh",
            "link": "https://drive.google.com/file/d/abc/view", "sites": "main", "hienthi": 1,
        }})
        self.assertEqual(ok.status_code, 201, ok.text)
        item = self.client.get(f"/api/content/news/{ok.json()['id']}?type=guide-mamnon").json()["item"]
        self.assertEqual((item["diachi"], item["nghenghiep"], item["sites"]), ("h2school", "Phụ huynh", "mamnon"))
        self.assertNotIn(int(ok.json()["id"]), self._list_ids("guide-main"))

        bad_cases = [
            {"tenvi": "x", "diachi": "hdschool", "link": "https://a.vn/x.pdf"},     # product not offered on Mầm non
            {"tenvi": "x", "diachi": "website"},                                     # no file and no link
            {"tenvi": "x", "diachi": "website", "video": "huong-dan.docx"},          # upload must be PDF
            {"tenvi": "x", "diachi": "website", "video": "../etc/passwd.pdf"},       # path traversal
            {"tenvi": "x", "diachi": "website", "link": "javascript:alert(1)"},      # unsafe link
            {"tenvi": "x", "diachi": "website", "link": "https://a.vn", "nghenghiep": "Hacker"},
        ]
        for data in bad_cases:
            r = self.client.post("/api/content/news?type=guide-mamnon", json={"data": data})
            self.assertEqual(r.status_code, 400, data)


if __name__ == "__main__":
    unittest.main()
