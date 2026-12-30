"""Regression tests for Sota news & case-study gallery uploads (`table_gallery`).

Covers:
1. New-article draft gallery upload with BOTH compact 18-char `d_<16hex>` hashes AND
   legacy 30-char `draft_<24hex>` hashes against real MariaDB `table_gallery.hash` (`varchar(20)`).
2. Listing, caption patching (`PATCH /api/galleries/{id}`), deleting (`DELETE /api/galleries/{id}`),
   and committing draft gallery photos (`gallery_hash`) when saving a new `tin-tuc` article.
3. Uploading gallery photos directly onto an existing saved `tin-tuc` article (`parent_id`).
4. `.jfif` and cross-extension raster image uploads (e.g. WebP bytes saved with `.jpg` filename)
   while still rejecting non-image payloads with HTTP 415.

Run: cd sota_api && .venv/bin/python -m unittest tests.test_news_gallery_upload -v
"""
from __future__ import annotations

import io
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import app as sota_app

SHADOWED = ("news", "seo", "gallery")
_real_table_name = sota_app.table_name


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (32, 24)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(18, 103, 204))
    img.save(buf, format=fmt)
    return buf.getvalue()


class SotaNewsGalleryUploadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        tag = f"__gal_{secrets.token_hex(3)}"
        cls.mapping = {res: f"{sota_app.db_prefix()}{tag}_{res}" for res in SHADOWED}
        with sota_app.connection() as conn, conn.cursor() as cur:
            for res, shadow in cls.mapping.items():
                cur.execute(f"CREATE TABLE `{shadow}` LIKE `{_real_table_name(res)}`")
                cur.execute(f"ALTER TABLE `{shadow}` AUTO_INCREMENT = 991000000")
            conn.commit()

        cls.tmp_dir = tempfile.TemporaryDirectory(prefix="sota_gal_test_")
        cls.tmp_upload_root = Path(cls.tmp_dir.name) / "upload"
        cls.tmp_upload_root.mkdir(parents=True, exist_ok=True)

        def shadow_table_name(resource: str) -> str:
            clean = resource.removeprefix("table_")
            return cls.mapping.get(clean) or _real_table_name(resource)

        cls.table_patcher = patch.object(sota_app, "table_name", side_effect=shadow_table_name)
        cls.upload_patcher = patch.object(sota_app, "UPLOAD_ROOT", cls.tmp_upload_root)
        cls.table_patcher.start()
        cls.upload_patcher.start()
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {
            "id": 1,
            "username": "gallery-it",
        }
        cls.client = TestClient(sota_app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.upload_patcher.stop()
        cls.table_patcher.stop()
        sota_app.app.dependency_overrides.pop(sota_app.get_current_user, None)
        cls.tmp_dir.cleanup()
        with sota_app.connection() as conn, conn.cursor() as cur:
            for shadow in cls.mapping.values():
                cur.execute(f"DROP TABLE IF EXISTS `{shadow}`")
            conn.commit()

    def test_01_new_news_draft_gallery_upload_and_commit_with_compact_and_legacy_30char_hash(self) -> None:
        png_bytes = _make_image_bytes("PNG")
        jpg_bytes = _make_image_bytes("JPEG")

        for draft_hash in (
            "d_" + secrets.token_hex(8),          # 18 chars (new frontend format)
            "draft_" + secrets.token_hex(12),     # 30 chars (legacy frontend format > varchar(20))
        ):
            with self.subTest(draft_hash=draft_hash, length=len(draft_hash)):
                up1 = self.client.post(
                    "/api/galleries/upload",
                    data={
                        "com": "news",
                        "type": "tin-tuc",
                        "kind": "man",
                        "val": "tin-tuc",
                        "draft_hash": draft_hash,
                    },
                    files={"file": ("news-photo-1.png", png_bytes, "image/png")},
                )
                self.assertEqual(up1.status_code, 201, up1.text)
                gid1 = int(up1.json()["id"])
                fn1 = up1.json()["filename"]
                self.assertTrue((self.tmp_upload_root / "news" / fn1).is_file())

                up2 = self.client.post(
                    "/api/galleries/upload",
                    data={
                        "com": "news",
                        "type": "tin-tuc",
                        "kind": "man",
                        "val": "tin-tuc",
                        "draft_hash": draft_hash,
                    },
                    files={"file": ("news-photo-2.jpg", jpg_bytes, "image/jpeg")},
                )
                self.assertEqual(up2.status_code, 201, up2.text)
                gid2 = int(up2.json()["id"])

                # Scoped draft listing must return both items in order
                listed = self.client.get(
                    "/api/galleries",
                    params={
                        "com": "news",
                        "type": "tin-tuc",
                        "kind": "man",
                        "val": "tin-tuc",
                        "draft_hash": draft_hash,
                    },
                )
                self.assertEqual(listed.status_code, 200, listed.text)
                self.assertEqual([int(x["id"]) for x in listed.json()["items"]], [gid1, gid2])

                # Patch caption while still in draft
                patched = self.client.patch(
                    f"/api/galleries/{gid1}",
                    params={
                        "com": "news",
                        "type": "tin-tuc",
                        "kind": "man",
                        "val": "tin-tuc",
                        "draft_hash": draft_hash,
                    },
                    json={"data": {"tenvi": "Ảnh hoạt động tập huấn"}},
                )
                self.assertEqual(patched.status_code, 200, patched.text)

                # Delete second draft photo before saving article
                deleted = self.client.delete(
                    f"/api/galleries/{gid2}",
                    params={
                        "com": "news",
                        "type": "tin-tuc",
                        "kind": "man",
                        "val": "tin-tuc",
                        "draft_hash": draft_hash,
                    },
                )
                self.assertEqual(deleted.status_code, 200, deleted.text)

                # Save the new article with `gallery_hash=draft_hash`
                slug = f"gal-it-{secrets.token_hex(4)}"
                saved = self.client.post(
                    "/api/content/news?type=tin-tuc",
                    json={
                        "data": {
                            "tenvi": f"[IT] Bài tin có album {slug}",
                            "tenkhongdauvi": slug,
                            "hienthi": 1,
                            "sites": "main,mamnon",
                        },
                        "gallery_hash": draft_hash,
                    },
                )
                self.assertEqual(saved.status_code, 201, saved.text)
                article_id = int(saved.json()["id"])

                # Re-open saved article and verify committed gallery photo & caption
                detail = self.client.get(f"/api/content/news/{article_id}?type=tin-tuc")
                self.assertEqual(detail.status_code, 200, detail.text)
                gals = detail.json()["galleries"]
                self.assertEqual(len(gals), 1)
                self.assertEqual(int(gals[0]["id"]), gid1)
                self.assertEqual(gals[0]["photo"], fn1)
                self.assertEqual(gals[0]["tenvi"], "Ảnh hoạt động tập huấn")
                self.assertEqual(gals[0]["hash"], "")

    def test_02_existing_news_article_gallery_upload_and_jfif_cross_format(self) -> None:
        slug = f"gal-existing-{secrets.token_hex(4)}"
        created = self.client.post(
            "/api/content/news?type=tin-tuc",
            json={"data": {"tenvi": "[IT] Tin đã lưu", "tenkhongdauvi": slug, "hienthi": 1}},
        )
        self.assertEqual(created.status_code, 201, created.text)
        article_id = int(created.json()["id"])

        # 1) Upload `.jfif` JPEG file
        jfif_up = self.client.post(
            "/api/galleries/upload",
            data={
                "com": "news",
                "type": "tin-tuc",
                "kind": "man",
                "val": "tin-tuc",
                "parent_id": str(article_id),
            },
            files={"file": ("zalo-download.jfif", _make_image_bytes("JPEG"), "image/jpeg")},
        )
        self.assertEqual(jfif_up.status_code, 201, jfif_up.text)
        self.assertTrue(jfif_up.json()["filename"].endswith(".jpg"))

        # 2) Upload WebP bytes saved under `.jpg` extension (common from Zalo/Facebook)
        webp_up = self.client.post(
            "/api/galleries/upload",
            data={
                "com": "news",
                "type": "tin-tuc",
                "kind": "man",
                "val": "tin-tuc",
                "parent_id": str(article_id),
            },
            files={"file": ("social-saved.jpg", _make_image_bytes("WEBP"), "image/webp")},
        )
        self.assertEqual(webp_up.status_code, 201, webp_up.text)
        self.assertTrue(webp_up.json()["filename"].endswith(".webp"))

        # 3) Non-image payload must still be rejected with 415
        bad_up = self.client.post(
            "/api/galleries/upload",
            data={
                "com": "news",
                "type": "tin-tuc",
                "kind": "man",
                "val": "tin-tuc",
                "parent_id": str(article_id),
            },
            files={"file": ("evil.jpg", b"<?php echo 1; ?>", "image/jpeg")},
        )
        self.assertEqual(bad_up.status_code, 415, bad_up.text)

        detail = self.client.get(f"/api/content/news/{article_id}?type=tin-tuc")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(len(detail.json()["galleries"]), 2)


if __name__ == "__main__":
    unittest.main()
