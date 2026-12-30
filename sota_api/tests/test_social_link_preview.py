"""Tests for Open Graph Link Preview & Facebook auto-link extraction."""
from __future__ import annotations

import unittest
from unittest.mock import patch

import app as sota_app
from fastapi.testclient import TestClient
from social_link_preview import (
    _OpenGraphHeadParser,
    extract_first_public_https_url,
    extract_first_public_web_url,
    extract_first_url_from_text,
    fetch_social_link_preview,
    fetch_social_link_preview_image,
)
from social_providers.base import PublishPayload, SecretStr, SocialAccount, SocialHTTPResponse
from social_providers.facebook_page import FacebookPageProvider


class SocialLinkPreviewTests(unittest.TestCase):
    def test_01_extract_first_url_from_message_text(self) -> None:
        msg = "Đọc ngay bài báo mới của TITKUL tại https://titkul.vn/the-thong-minh-titkul, rất hay!"
        self.assertEqual(extract_first_url_from_text(msg), "https://titkul.vn/the-thong-minh-titkul")
        self.assertEqual(extract_first_public_https_url(msg), "https://titkul.vn/the-thong-minh-titkul")
        # Localhost URL is extracted for UI preview, but NOT forwarded as public HTTPS to Meta Graph API
        local_msg = "Thử nghiệm local http://127.0.0.1:3001/bai-viet-a."
        self.assertEqual(extract_first_url_from_text(local_msg), "http://127.0.0.1:3001/bai-viet-a")
        self.assertIsNone(extract_first_public_https_url(local_msg))

    def test_02_open_graph_head_parser_extracts_title_desc_image(self) -> None:
        sample_html = """
        <!doctype html>
        <html><head>
          <title>Fallback Title</title>
          <meta property="og:site_name" content="VnExpress" />
          <meta property="og:title" content="Chuyển đổi số trường học thông minh 2027" />
          <meta property="og:description" content="Ứng dụng AI và thẻ thông minh trong quản lý giáo dục." />
          <meta property="og:image" content="https://cdn.example.com/articles/cover-1200x630.jpg" />
        </head><body></body></html>
        """
        p = _OpenGraphHeadParser()
        p.feed(sample_html)
        p.close()
        self.assertEqual(p.meta.get("og:title"), "Chuyển đổi số trường học thông minh 2027")
        self.assertEqual(p.meta.get("og:description"), "Ứng dụng AI và thẻ thông minh trong quản lý giáo dục.")
        self.assertEqual(p.meta.get("og:image"), "https://cdn.example.com/articles/cover-1200x630.jpg")

    def test_03_ssrf_blocks_private_and_metadata_ips(self) -> None:
        for unsafe_url in (
            "https://169.254.169.254/latest/meta-data/",
            "https://10.0.0.1/internal",
            "https://192.168.1.1/admin",
            "file:///etc/passwd",
        ):
            res = fetch_social_link_preview(unsafe_url)
            self.assertFalse(res["available"], unsafe_url)

    def test_04_local_titkul_article_slug_resolves_thumbnail_and_title(self) -> None:
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {"id": 1, "username": "admin"}
        seeded_id: int | None = None
        try:
            client = TestClient(sota_app.app)
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"SELECT tenkhongdauvi, tenvi, photo FROM `{sota_app.table_name('news')}` "
                    "WHERE type='tin-tuc' AND hienthi>0 AND photo<>'' ORDER BY id DESC LIMIT 1"
                )
                sample = cur.fetchone()
                if sample is None:
                    cur.execute(
                        f"INSERT INTO `{sota_app.table_name('news')}` "
                        "(`type`, `tenvi`, `tenkhongdauvi`, `motavi`, `noidungvi`, `photo`, `hienthi`, `stt`, `ngaytao`, `sites`) "
                        "VALUES ('tin-tuc', 'Bài tin tức kiểm thử link preview', 'bai-tin-tuc-kiem-thu-link-preview', "
                        "'Tóm tắt bài kiểm thử', '<p>Nội dung</p>', 'ci-link-preview-thumb.jpg', 1, 1, 1735500000, 'main')"
                    )
                    seeded_id = int(cur.lastrowid)
                    conn.commit()
                    sample = {
                        "tenkhongdauvi": "bai-tin-tuc-kiem-thu-link-preview",
                        "tenvi": "Bài tin tức kiểm thử link preview",
                        "photo": "ci-link-preview-thumb.jpg",
                    }
            self.assertIsNotNone(sample)
            r = client.get(
                "/api/admin/social/link-preview",
                params={"url": f"https://titkul.vn/{sample['tenkhongdauvi']}"},
            )
            self.assertEqual(r.status_code, 200, r.text)
            body = r.json()
            self.assertTrue(body["available"])
            self.assertEqual(body["title"], sample["tenvi"])
            self.assertEqual(body["local_bucket"], "news")
            self.assertEqual(body["local_filename"], sample["photo"])
        finally:
            if seeded_id is not None:
                with sota_app.connection() as conn, conn.cursor() as cur:
                    cur.execute(f"DELETE FROM `{sota_app.table_name('news')}` WHERE id=%s", (seeded_id,))
                    conn.commit()
            sota_app.app.dependency_overrides.pop(sota_app.get_current_user, None)

    def test_05_facebook_publish_auto_attaches_link_from_message_when_no_media(self) -> None:
        prov = FacebookPageProvider()
        acc = SocialAccount(
            id=2,
            platform="facebook_page",
            external_account_id="123456789",
            display_name="TITKUL Fanpage",
            status="connected",
            access_token=SecretStr("page_token_abc"),
            granted_scopes=("pages_manage_posts",),
        )
        captured_forms: list[dict] = []

        def fake_req(url, **kwargs):
            if kwargs.get("form_body") is not None:
                captured_forms.append(dict(kwargs["form_body"]))
            return SocialHTTPResponse(status_code=200, headers={}, data={"id": "123456789_999"})

        payload = PublishPayload(
            title=None,
            body_text="Xem bài báo mới tại https://vnexpress.net/giao-duc-so-2027.html ngay hôm nay!",
            media=(),
            platform_options={
                "message": "Xem bài báo mới tại https://vnexpress.net/giao-duc-so-2027.html ngay hôm nay!",
                "published": True,
            },
        )
        with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=fake_req):
            res = prov.publish(acc, payload, "idem_key_1")
        self.assertEqual(res.status, "published")
        self.assertEqual(len(captured_forms), 1)
        self.assertEqual(captured_forms[0].get("link"), "https://vnexpress.net/giao-duc-so-2027.html")


    def test_06_http_only_portal_link_and_image_proxy_validation(self) -> None:
        http_msg = "Tin đổi mới sáng tạo http://istar.doimoisangtao.vn/ma-so-n1075-bo-giai-phap!"
        self.assertEqual(
            extract_first_public_web_url(http_msg),
            "http://istar.doimoisangtao.vn/ma-so-n1075-bo-giai-phap",
        )
        # Image proxy blocks non-public / localhost URLs
        from social_security import SocialAPIError

        with self.assertRaises(SocialAPIError):
            fetch_social_link_preview_image("http://127.0.0.1:8101/sota/titkul-logo.png")
        with self.assertRaises(SocialAPIError):
            fetch_social_link_preview_image("http://169.254.169.254/latest/meta-data/")


if __name__ == "__main__":
    unittest.main()
