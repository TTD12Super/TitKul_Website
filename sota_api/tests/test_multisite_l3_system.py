"""Multi-site publishing — Level 3: SYSTEM (end-to-end) tests on the running stack.

Flow under test:  Sota API (in-process, real DB)  →  MariaDB  →  public_site_api :8102
                  →  Next.js websites  main :3001 / mamnon :3002 / phothong :3003

Opt-in because it writes (and then deletes) a few uniquely-named rows in the real
`table_news`:
    cd sota_api && RUN_SYSTEM_TESTS=1 .venv/bin/python -m unittest tests.test_multisite_l3_system -v
"""
from __future__ import annotations

import os
import secrets
import unittest
import urllib.error
import urllib.request

from fastapi.testclient import TestClient

import app as sota_app

PUBLIC_API = os.getenv("E2E_PUBLIC_API", "http://127.0.0.1:8102")
SOTA_HTTP = os.getenv("E2E_SOTA_HTTP", "http://127.0.0.1:8101")
SITES = {
    "main": os.getenv("E2E_SITE_MAIN", "http://127.0.0.1:3001"),
    "mamnon": os.getenv("E2E_SITE_MAMNON", "http://127.0.0.1:3002"),
    "phothong": os.getenv("E2E_SITE_PHOTHONG", "http://127.0.0.1:3003"),
}
RUN = os.getenv("RUN_SYSTEM_TESTS") == "1"


def http(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "titkul-e2e"})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=20) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace") if exc.fp else ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # keep 3xx visible to the test
        return None


@unittest.skipUnless(RUN, "set RUN_SYSTEM_TESTS=1 to run end-to-end tests on the live stack")
class MultiSiteSystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.prefix = f"zz-e2e-ms-{secrets.token_hex(3)}"
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {"id": 1, "username": "multisite-e2e"}
        cls.sota = TestClient(sota_app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        sota_app.app.dependency_overrides.pop(sota_app.get_current_user, None)
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(f"DELETE FROM `{sota_app.table_name('news')}` WHERE tenkhongdauvi LIKE %s", (f"{cls.prefix}%",))
            conn.commit()

    # ------------------------------------------------------------------ helpers
    def create(self, type_value: str, name: str, sites: str, **extra) -> tuple[int, str, str]:
        slug = f"{self.prefix}-{name}"
        title = f"E2E {self.prefix} {name}"
        r = self.sota.post(f"/api/content/news?type={type_value}", json={"data": {"tenvi": title, "tenkhongdauvi": slug, "sites": sites, "hienthi": 1, "noibat": 1, **extra}})
        self.assertEqual(r.status_code, 201, r.text)
        return int(r.json()["id"]), slug, title

    def update(self, type_value: str, record_id: int, **data) -> None:
        r = self.sota.patch(f"/api/content/news/{record_id}?type={type_value}", json={"data": {"tenvi": data.pop("tenvi", "E2E"), **data}})
        self.assertEqual(r.status_code, 200, r.text)

    def api_slugs(self, type_value: str, site: str) -> set[str]:
        import json
        status, body = http(f"{PUBLIC_API}/api/public/articles?type={type_value}&site={site}&limit=60")
        self.assertEqual(status, 200, body[:200])
        return {item["slug_vi"] for item in json.loads(body)["items"]}

    def assert_visible(self, site: str, slug: str, title: str, list_path: str) -> None:
        base = SITES[site]
        status, html = http(f"{base}/{slug}")
        self.assertEqual(status, 200, f"{site} detail /{slug}")
        self.assertIn(title, html)
        status, html = http(f"{base}{list_path}")
        self.assertEqual(status, 200)
        self.assertIn(title, html, f"{site} {list_path} should list {slug}")

    def assert_hidden(self, site: str, slug: str, title: str, list_path: str) -> None:
        base = SITES[site]
        status, _ = http(f"{base}/{slug}")
        self.assertEqual(status, 404, f"{site} detail /{slug} must be 404")
        _, html = http(f"{base}{list_path}")
        self.assertNotIn(title, html, f"{site} {list_path} must not list {slug}")

    # ------------------------------------------------------------------ tests
    def test_st01_all_services_up(self) -> None:
        self.assertEqual(http(f"{PUBLIC_API}/api/health")[0], 200)
        self.assertEqual(http(f"{SOTA_HTTP}/api/health")[0], 200)
        for site, base in SITES.items():
            with self.subTest(site=site):
                self.assertEqual(http(f"{base}/")[0], 200)

    def test_st02_news_for_two_new_sites_flows_end_to_end(self) -> None:
        _, slug, title = self.create("tin-tuc", "news-mn-pt", "mamnon,phothong")
        self.assertIn(slug, self.api_slugs("tin-tuc", "mamnon"))
        self.assertIn(slug, self.api_slugs("tin-tuc", "phothong"))
        self.assertNotIn(slug, self.api_slugs("tin-tuc", "main"))
        self.assert_visible("mamnon", slug, title, "/tin-tuc")
        self.assert_visible("phothong", slug, title, "/tin-tuc")
        self.assert_hidden("main", slug, title, "/tin-tuc")
        # new sites' home pages show latest news
        for site in ("mamnon", "phothong"):
            self.assertIn(title, http(f"{SITES[site]}/")[1])

    def test_st03_changing_sites_moves_the_post(self) -> None:
        nid, slug, title = self.create("tin-tuc", "news-move", "mamnon")
        self.assert_visible("mamnon", slug, title, "/tin-tuc")
        self.update("tin-tuc", nid, tenvi=title, sites="main,phothong")
        self.assert_hidden("mamnon", slug, title, "/tin-tuc")
        self.assert_visible("phothong", slug, title, "/tin-tuc")
        self.assert_visible("main", slug, title, "/tin-tuc")

    def test_st04_hiding_post_removes_it_everywhere(self) -> None:
        nid, slug, title = self.create("tin-tuc", "news-hide", "main,mamnon,phothong")
        self.update("tin-tuc", nid, tenvi=title, hienthi=0)
        for site in SITES:
            with self.subTest(site=site):
                self.assert_hidden(site, slug, title, "/tin-tuc")

    def test_st05_case_study_on_all_three_sites(self) -> None:
        _, slug, title = self.create("case-study", "cs-all", "main,mamnon,phothong")
        for site in SITES:
            with self.subTest(site=site):
                self.assertIn(slug, self.api_slugs("case-study", site))
                status, html = http(f"{SITES[site]}/{slug}")
                self.assertEqual(status, 200)
                self.assertIn(title, html)
        for site in ("mamnon", "phothong"):
            self.assertIn(title, http(f"{SITES[site]}/case-study")[1])

    def test_st06_delete_removes_post_from_all_sites(self) -> None:
        nid, slug, title = self.create("tin-tuc", "news-delete", "main,mamnon,phothong")
        r = self.sota.delete(f"/api/content/news/{nid}?type=tin-tuc")
        self.assertEqual(r.status_code, 200, r.text)
        for site in SITES:
            with self.subTest(site=site):
                self.assert_hidden(site, slug, title, "/tin-tuc")

    def test_st07_sitemaps_follow_site_selection(self) -> None:
        _, slug, _ = self.create("tin-tuc", "news-sitemap", "phothong")
        self.assertIn(slug, http(f"{SITES['phothong']}/sitemap.xml")[1])
        self.assertNotIn(slug, http(f"{SITES['mamnon']}/sitemap.xml")[1])

    def test_st08_new_sites_skeleton_pages(self) -> None:
        for site in ("mamnon", "phothong"):
            base = SITES[site]
            with self.subTest(site=site):
                for path in ("/gioi-thieu", "/san-pham", "/lien-he", "/video", "/dich-vu"):
                    status, html = http(f"{base}{path}")
                    self.assertEqual(status, 200, path)
                    self.assertIn("Nội dung đang được cập nhật", html, path)
                status, _ = http(f"{base}/trang-chu")
                self.assertIn(status, (307, 308))
                self.assertEqual(http(f"{base}/khong-ton-tai-{self.prefix}")[0], 404)

    def test_st09_new_sites_do_not_expose_main_products(self) -> None:
        import json
        _, body = http(f"{PUBLIC_API}/api/public/products?limit=1")
        items = json.loads(body).get("items") or []
        if not items:
            self.skipTest("no product on main site")
        slug = items[0]["slug_vi"]
        self.assertEqual(http(f"{SITES['main']}/{slug}")[0], 200)
        for site in ("mamnon", "phothong"):
            self.assertEqual(http(f"{SITES[site]}/{slug}")[0], 404, site)

    def test_st10_main_site_regression(self) -> None:
        for path in ("/", "/trang-chu", "/san-pham", "/tin-tuc", "/case-study", "/huong-dan-su-dung", "/video", "/lien-he", "/sitemap.xml"):
            with self.subTest(path=path):
                self.assertEqual(http(f"{SITES['main']}{path}")[0], 200)
        self.assertEqual(http(f"{SOTA_HTTP}/sota/")[0], 200)


if __name__ == "__main__":
    unittest.main()
