"""Tests for CKEditor 4 (old PHP Sota) Rich HTML decoding & normalization."""
from __future__ import annotations

import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as sota_app
from rich_html import decode_legacy_entity_html, normalize_cke_html, plain_text_to_cke_html

_real_table_name = sota_app.table_name


class RichHtmlCkeUnitTests(unittest.TestCase):
    def test_01_decode_legacy_php_htmlspecialchars_losslessly(self) -> None:
        # Exact PHP htmlspecialchars() output: &lt;p&gt;...&amp;nbsp;...&amp;lt;...&lt;/p&gt;
        legacy = "&lt;h1&gt;Thẻ thông minh TITKUL&lt;/h1&gt;\r\n\r\n&lt;article&gt;\r\n&lt;p&gt;Thứ Hai&amp;nbsp;(GMT+7) &amp;amp; 1 &amp;lt; 2&lt;/p&gt;\r\n&lt;/article&gt;"
        decoded = decode_legacy_entity_html(legacy)
        self.assertIn("<h1>Thẻ thông minh TITKUL</h1>", decoded)
        self.assertIn("<article>", decoded)
        self.assertIn("Thứ Hai&nbsp;(GMT+7) &amp; 1 &lt; 2", decoded)

    def test_02_raw_html_does_not_double_decode_inner_entities(self) -> None:
        raw = "<p>Ví dụ thẻ &lt;script&gt;alert(1)&lt;/script&gt; trong bài viết</p>"
        self.assertEqual(decode_legacy_entity_html(raw), raw)
        normalized = normalize_cke_html(raw)
        self.assertEqual(normalized, raw)

    def test_03_plain_text_becomes_cke_paragraphs_and_br(self) -> None:
        plain = "Đoạn 1 dán từ Word/Zalo.\nVẫn đoạn 1 dòng 2.\n\nĐoạn 2 sau dòng trống.\n\nĐoạn 3."
        self.assertEqual(
            plain_text_to_cke_html(plain),
            "<p>Đoạn 1 dán từ Word/Zalo.<br>Vẫn đoạn 1 dòng 2.</p>\n\n<p>Đoạn 2 sau dòng trống.</p>\n\n<p>Đoạn 3.</p>",
        )
        self.assertEqual(normalize_cke_html(plain), plain_text_to_cke_html(plain))

    def test_04_contenteditable_bare_text_and_divs_match_ckeditor_typing(self) -> None:
        browser_dom = "Dòng thứ nhất của bài viết.<div>Dòng thứ hai.</div><div><br></div><div>Đoạn mới sau một dòng trống.</div>"
        self.assertEqual(
            normalize_cke_html(browser_dom),
            "<p>Dòng thứ nhất của bài viết.</p>\n\n<p>Dòng thứ hai.</p>\n\n<p>&nbsp;</p>\n\n<p>Đoạn mới sau một dòng trống.</p>",
        )

    def test_05_pasted_article_html_keeps_article_h1_ul_and_converts_plain_div_to_p(self) -> None:
        pasted = "<article><h1>Tiêu đề bài báo</h1><p>Mở bài <b>đậm</b>.</p><div>Khối div</div><ul><li>Ý 1</li><li>Ý 2</li></ul></article>"
        self.assertEqual(
            normalize_cke_html(pasted),
            "<article>\n<h1>Tiêu đề bài báo</h1>\n\n<p>Mở bài <b>đậm</b>.</p>\n\n<p>Khối div</p>\n\n<ul>\n<li>Ý 1</li>\n<li>Ý 2</li>\n</ul>\n</article>",
        )

    def test_06_styled_or_structural_div_is_preserved(self) -> None:
        styled = '<div class="callout-box"><p>Đoạn A</p><p>Đoạn B</p></div>'
        out = normalize_cke_html(styled)
        self.assertIn('<div class="callout-box">', out)
        self.assertIn("<p>Đoạn A</p>", out)

    def test_07_zalo_javascript_link_recovers_data_href_and_strips_onclick(self) -> None:
        zalo = '<p>Website: <a data-href="https://titkul.vn" href="javascript:void(0)" onclick="TrackLink.trackClickLink(this)">https://titkul.vn</a></p>'
        self.assertEqual(
            normalize_cke_html(zalo),
            '<p>Website: <a href="https://titkul.vn">https://titkul.vn</a></p>',
        )

    def test_08_scripts_and_trailing_blank_lines_are_cleaned(self) -> None:
        dirty = "<div><br></div><p>Nội dung sạch</p><script>alert(1)</script><div><br></div>"
        self.assertEqual(normalize_cke_html(dirty), "<p>Nội dung sạch</p>")
        self.assertEqual(normalize_cke_html("<div><br></div><p>&nbsp;</p>"), "")


class RichHtmlApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        tag = f"__rh_{secrets.token_hex(3)}"
        cls.mapping = {res: f"{sota_app.db_prefix()}{tag}_{res}" for res in ("news", "seo", "gallery")}
        with sota_app.connection() as conn, conn.cursor() as cur:
            for res, shadow in cls.mapping.items():
                cur.execute(f"CREATE TABLE `{shadow}` LIKE `{_real_table_name(res)}`")
                cur.execute(f"ALTER TABLE `{shadow}` AUTO_INCREMENT = 991000000")
            conn.commit()

        def shadow_table_name(resource: str) -> str:
            clean = resource.removeprefix("table_")
            return cls.mapping.get(clean) or _real_table_name(resource)

        cls.patcher = patch.object(sota_app, "table_name", side_effect=shadow_table_name)
        cls.patcher.start()
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {"id": 1, "username": "richhtml-test"}
        cls.client = TestClient(sota_app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.patcher.stop()
        sota_app.app.dependency_overrides.pop(sota_app.get_current_user, None)
        with sota_app.connection() as conn, conn.cursor() as cur:
            for shadow in cls.mapping.values():
                cur.execute(f"DROP TABLE IF EXISTS `{shadow}`")
            conn.commit()

    def test_09_saving_plain_text_news_stores_cke_paragraphs_while_summary_stays_plain(self) -> None:
        r = self.client.post(
            "/api/content/news?type=tin-tuc",
            json={
                "data": {
                    "tenvi": "Bài thử chuẩn hóa CKE",
                    "tenkhongdauvi": "bai-thu-chuan-hoa-cke",
                    "motavi": "Tóm tắt văn bản thuần không bọc p",
                    "noidungvi": "Đoạn 1 gõ chữ thường.\n\nĐoạn 2 tự động có thẻ p.",
                    "hienthi": 1,
                }
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        nid = int(r.json()["id"])
        item = self.client.get(f"/api/content/news/{nid}?type=tin-tuc").json()["item"]
        self.assertEqual(item["motavi"], "Tóm tắt văn bản thuần không bọc p")
        self.assertEqual(item["noidungvi"], "<p>Đoạn 1 gõ chữ thường.</p>\n\n<p>Đoạn 2 tự động có thẻ p.</p>")

    def test_10_reading_legacy_entity_encoded_row_returns_decoded_html_for_editor(self) -> None:
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO `{self.mapping['news']}` (type, tenvi, tenkhongdauvi, motavi, noidungvi, hienthi, stt, ngaytao, sites) "
                "VALUES ('tin-tuc', 'Bài cũ PHP', 'bai-cu-php', '', %s, 1, 1, 1700000000, 'main')",
                ("&lt;article&gt;&lt;h1&gt;Tiêu đề cũ&lt;/h1&gt;&lt;p&gt;Đoạn cũ&amp;nbsp;1&lt;/p&gt;&lt;/article&gt;",),
            )
            legacy_id = int(cur.lastrowid)
            conn.commit()
        item = self.client.get(f"/api/content/news/{legacy_id}?type=tin-tuc").json()["item"]
        self.assertEqual(item["noidungvi"], "<article><h1>Tiêu đề cũ</h1><p>Đoạn cũ&nbsp;1</p></article>")


if __name__ == "__main__":
    unittest.main()
