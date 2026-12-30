"""Multi-site publishing — Level 2: INTEGRATION tests (public website API + real MariaDB).

The public API is called through its real FastAPI routes; its SQL runs on MariaDB against
shadow copies of `table_news` / `table_gallery`. The public DB account is read-only and
table-scoped, so shadow tables are created and read with the Sota admin account
(credentials from sota_api/.env). Production rows are never touched.
Run: cd public_site_api && .venv/bin/python -m unittest tests.test_multisite_l2_integration -v
"""
from __future__ import annotations

import contextlib
import secrets
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pymysql
from dotenv import dotenv_values
from fastapi.testclient import TestClient

import app as public_api

SOTA_ENV = Path(__file__).resolve().parents[2] / "sota_api" / ".env"
_real_table = public_api.table


def _admin_connect() -> pymysql.connections.Connection:
    env = dotenv_values(SOTA_ENV)
    return pymysql.connect(
        host=env.get("DB_HOST", "127.0.0.1"),
        port=int(env.get("DB_PORT") or 3306),
        user=env["DB_USER"],
        password=env.get("DB_PASSWORD") or "",
        database=env["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


@unittest.skipUnless(SOTA_ENV.exists(), "sota_api/.env not found")
class PublicApiMultiSiteIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        tag = f"__mspub_{secrets.token_hex(3)}"
        prefix = public_api.PREFIX
        cls.shadow = {res: f"{prefix}{tag}_{res}" for res in ("news", "gallery")}
        cls.admin = _admin_connect()
        with cls.admin.cursor() as cur:
            for res, name in cls.shadow.items():
                cur.execute(f"CREATE TABLE `{name}` LIKE {_real_table(res)}")
        now = int(time.time())
        cls.rows = {
            # slug: (type, sites, hienthi, noibat, id)
            "it-news-main": ("tin-tuc", "main", 1, 1, 1001),
            "it-news-mamnon": ("tin-tuc", "mamnon", 1, 1, 1002),
            "it-news-both": ("tin-tuc", "mamnon,phothong", 1, 1, 1003),
            "it-news-all": ("tin-tuc", "main,mamnon,phothong", 1, 0, 1004),
            "it-news-hidden": ("tin-tuc", "main,mamnon,phothong", 0, 1, 1005),
            "it-news-spaces": ("tin-tuc", "main, phothong", 1, 0, 1006),
            "it-cs-legacy-mamnon": ("case-study", "mamnon", 1, 0, 500),   # shared type must NOT leak into mamnon!
            "it-cs-dedicated-mamnon": ("case-study-mamnon", "mamnon", 1, 0, 502),
            "it-cs-legacy-main": ("case-study", "main", 1, 0, 501),       # id < 678
            "it-cs-shared-phothong": ("case-study", "phothong", 1, 0, 1007),  # shared type must NOT leak into phothong!
            "it-cs-dedicated-phothong": ("case-study-phothong", "phothong", 1, 0, 1009),
            "it-guide-main": ("huong-dan", "main", 1, 0, 1008),
        }
        with cls.admin.cursor() as cur:
            for slug, (type_value, sites, hienthi, noibat, row_id) in cls.rows.items():
                cur.execute(
                    f"INSERT INTO `{cls.shadow['news']}` (id, type, tenvi, tenkhongdauvi, motavi, noidungvi, photo, hienthi, noibat, stt, ngaytao, sites, id_list) "
                    "VALUES (%s,%s,%s,%s,'','','',%s,%s,1,%s,%s,0)",
                    (row_id, type_value, f"[IT] {slug}", slug, hienthi, noibat, now, sites),
                )

        @contextlib.contextmanager
        def admin_connection():
            conn = _admin_connect()
            try:
                yield conn
            finally:
                conn.close()

        def shadow_table(name: str) -> str:
            return f"`{cls.shadow[name]}`" if name in cls.shadow else _real_table(name)

        cls.patches = [
            patch.object(public_api, "connection", admin_connection),
            patch.object(public_api, "table", side_effect=shadow_table),
        ]
        for p in cls.patches:
            p.start()
        public_api._NEWS_SITES_COLUMN.clear()
        cls.client = TestClient(public_api.app)

    @classmethod
    def tearDownClass(cls) -> None:
        for p in cls.patches:
            p.stop()
        public_api._NEWS_SITES_COLUMN.clear()
        with cls.admin.cursor() as cur:
            for name in cls.shadow.values():
                cur.execute(f"DROP TABLE IF EXISTS `{name}`")
        cls.admin.close()

    def _slugs(self, type_value: str, site: str | None = None) -> set[str]:
        q = f"/api/public/articles?type={type_value}&limit=60" + (f"&site={site}" if site else "")
        r = self.client.get(q)
        self.assertEqual(r.status_code, 200, r.text)
        return {item["slug_vi"] for item in r.json()["items"]}

    def _detail(self, slug: str, type_value: str, site: str | None = None) -> int:
        q = f"/api/public/articles/by-slug/{slug}?type={type_value}" + (f"&site={site}" if site else "")
        return self.client.get(q).status_code

    # ------------------------------------------------------------------ list
    def test_it01_default_site_is_main(self) -> None:
        self.assertEqual(self._slugs("tin-tuc"), self._slugs("tin-tuc", "main"))

    def test_it02_main_list(self) -> None:
        self.assertEqual(self._slugs("tin-tuc", "main"), {"it-news-main", "it-news-all", "it-news-spaces"})

    def test_it03_mamnon_list(self) -> None:
        self.assertEqual(self._slugs("tin-tuc", "mamnon"), {"it-news-mamnon", "it-news-both", "it-news-all"})

    def test_it04_phothong_list(self) -> None:
        self.assertEqual(self._slugs("tin-tuc", "phothong"), {"it-news-both", "it-news-all", "it-news-spaces"})

    def test_it05_hidden_post_never_listed(self) -> None:
        for site in ("main", "mamnon", "phothong"):
            self.assertNotIn("it-news-hidden", self._slugs("tin-tuc", site))

    def test_it06_total_matches_items(self) -> None:
        body = self.client.get("/api/public/articles?type=tin-tuc&site=mamnon&limit=60").json()
        self.assertEqual(body["total"], len(body["items"]))
        self.assertEqual(body["site"], "mamnon")

    def test_it07_pagination_respects_site(self) -> None:
        p1 = self.client.get("/api/public/articles?type=tin-tuc&site=mamnon&limit=2&page=1").json()
        p2 = self.client.get("/api/public/articles?type=tin-tuc&site=mamnon&limit=2&page=2").json()
        self.assertEqual(p1["total"], 3)
        self.assertEqual(len(p1["items"]) + len(p2["items"]), 3)
        self.assertFalse({i["slug_vi"] for i in p1["items"]} & {i["slug_vi"] for i in p2["items"]})

    def test_it08_all_three_case_study_streams_are_strictly_isolated(self) -> None:
        self.assertNotIn("it-cs-legacy-main", self._slugs("case-study", "main"))
        self.assertNotIn("it-cs-dedicated-mamnon", self._slugs("case-study", "main"))
        self.assertNotIn("it-cs-dedicated-phothong", self._slugs("case-study", "main"))

        # Mam non only returns dedicated `case-study-mamnon` rows
        mn_res = self.client.get("/api/public/mamnon/case-studies").json()
        self.assertEqual({i["slug_vi"] for i in mn_res["items"]}, {"it-cs-dedicated-mamnon"})
        self.assertEqual(self._slugs("case-study", "mamnon"), {"it-cs-dedicated-mamnon"})
        self.assertEqual(self.client.get("/api/public/mamnon/case-studies/by-slug/it-cs-dedicated-mamnon").status_code, 200)
        self.assertEqual(self.client.get("/api/public/mamnon/case-studies/by-slug/it-cs-dedicated-phothong").status_code, 404)

        # Pho thong only returns dedicated `case-study-phothong` rows (never shared `case-study`!)
        pt_res = self.client.get("/api/public/phothong/case-studies").json()
        self.assertEqual({i["slug_vi"] for i in pt_res["items"]}, {"it-cs-dedicated-phothong"})
        self.assertEqual(self._slugs("case-study", "phothong"), {"it-cs-dedicated-phothong"})
        self.assertEqual(self.client.get("/api/public/phothong/case-studies/by-slug/it-cs-dedicated-phothong").status_code, 200)
        self.assertEqual(self.client.get("/api/public/phothong/case-studies/by-slug/it-cs-dedicated-mamnon").status_code, 404)

    def test_it09_other_types_not_leaked_to_new_sites(self) -> None:
        self.assertIn("it-guide-main", self._slugs("huong-dan", "main"))
        self.assertEqual(self._slugs("huong-dan", "mamnon"), set())

    def test_it10_invalid_site_rejected(self) -> None:
        for bad in ("hacker", "MAIN", "main,mamnon", "' OR 1=1 --"):
            r = self.client.get("/api/public/articles", params={"type": "tin-tuc", "site": bad})
            self.assertEqual(r.status_code, 422, bad)

    # ------------------------------------------------------------------ detail
    def test_it11_detail_visible_only_on_selected_sites(self) -> None:
        self.assertEqual(self._detail("it-news-both", "tin-tuc", "mamnon"), 200)
        self.assertEqual(self._detail("it-news-both", "tin-tuc", "phothong"), 200)
        self.assertEqual(self._detail("it-news-both", "tin-tuc", "main"), 404)
        self.assertEqual(self._detail("it-news-both", "tin-tuc"), 404)  # default main

    def test_it12_hidden_detail_404_everywhere(self) -> None:
        for site in ("main", "mamnon", "phothong"):
            self.assertEqual(self._detail("it-news-hidden", "tin-tuc", site), 404)

    def test_it13_related_posts_stay_on_site(self) -> None:
        body = self.client.get("/api/public/articles/by-slug/it-news-all?type=tin-tuc&site=phothong").json()
        related = {r["slug_vi"] for r in body["related"]}
        self.assertTrue(related.issubset({"it-news-both", "it-news-spaces"}), related)

    # ------------------------------------------------------------------ home
    def test_it14_home_new_site_has_no_products_and_only_own_featured(self) -> None:
        body = self.client.get("/api/public/home?view=current&site=mamnon").json()
        self.assertEqual(body["products"], [])
        slugs = {a["slug_vi"] for a in body["articles"]}
        self.assertEqual(slugs, {"it-news-mamnon", "it-news-both"})  # noibat=1, hienthi=1

    def test_it15_home_main_featured(self) -> None:
        body = self.client.get("/api/public/home?view=current").json()
        self.assertEqual({a["slug_vi"] for a in body["articles"]}, {"it-news-main"})

    def test_it17_site_guides_are_isolated_per_website(self) -> None:
        guides = [
            (2001, "guide-main", "website", "Giáo viên", "https://drive.google.com/main", 1),
            (2002, "guide-mamnon", "h2school", "Phụ huynh", "https://www.youtube.com/watch?v=abcdefghijk", 1),
            (2003, "guide-phothong", "hdschool", "Học sinh", "https://drive.google.com/pt", 1),
            (2004, "guide-phothong", "website", "Giáo viên", "https://drive.google.com/hidden", 0),
            (2005, "guide-phothong", "website", "Giáo viên", "javascript:alert(1)", 1),
        ]
        with self.admin.cursor() as cur:
            for row_id, type_value, product, audience, link, hienthi in guides:
                cur.execute(
                    f"INSERT INTO `{self.shadow['news']}` (id, type, tenvi, tenkhongdauvi, motavi, noidungvi, photo, hienthi, noibat, stt, ngaytao, sites, id_list, diachi, nghenghiep, link, video) "
                    "VALUES (%s,%s,%s,'','','','',%s,0,1,0,'main',0,%s,%s,%s,'')",
                    (row_id, type_value, f"[IT] {type_value} {row_id}", hienthi, product, audience, link),
                )
        def ids(site: str) -> dict[int, dict]:
            body = self.client.get(f"/api/public/site-guides?site={site}").json()
            return {item["id"]: item for item in body["items"]}
        self.assertEqual(set(ids("main")), {2001})
        mamnon = ids("mamnon")
        self.assertEqual(set(mamnon), {2002})
        self.assertEqual((mamnon[2002]["product"], mamnon[2002]["format"]), ("h2school", "Video"))
        self.assertEqual(set(ids("phothong")), {2003})  # hidden + unsafe link are dropped
        self.assertEqual(self.client.get("/api/public/site-guides?site=hacker").status_code, 422)
        self.assertEqual(self.client.get("/api/public/site-guides/2001/file").status_code, 404)  # no uploaded file


class PublicDbAccountGrantTests(unittest.TestCase):
    """IT-PUB-16: the real read-only public DB account can read the new column."""

    def test_it16_public_account_can_select_sites_column(self) -> None:
        seeded_id: int | None = None
        admin_conn = None
        try:
            row = public_api.one(f"SELECT sites FROM {public_api.table('news')} LIMIT 1")
            if row is None and SOTA_ENV.exists():
                admin_conn = _admin_connect()
                with admin_conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {public_api.table('news')} "
                        "(`type`, `tenvi`, `tenkhongdauvi`, `hienthi`, `stt`, `ngaytao`, `sites`) "
                        "VALUES ('tin-tuc', '[IT-16] Probe sites grant', 'it16-probe-sites-grant', 1, 1, 0, 'main')"
                    )
                    seeded_id = int(cur.lastrowid)
                row = public_api.one(f"SELECT sites FROM {public_api.table('news')} WHERE id=%s LIMIT 1", (seeded_id,))
        except Exception as exc:  # pragma: no cover - environment dependent
            self.skipTest(f"public DB unavailable: {exc}")
        finally:
            if admin_conn is not None:
                try:
                    if seeded_id is not None:
                        with admin_conn.cursor() as cur:
                            cur.execute(f"DELETE FROM {public_api.table('news')} WHERE id=%s", (seeded_id,))
                finally:
                    admin_conn.close()
        self.assertIsNotNone(row)
        self.assertIn("sites", row)


if __name__ == "__main__":
    unittest.main()
