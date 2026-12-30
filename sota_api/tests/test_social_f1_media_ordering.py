from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta
import io
import json
import os
from pathlib import Path
import secrets
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from fastapi import FastAPI
import httpx
from PIL import Image

import app as sota_app
from social_providers.base import MediaAssetRef, PublishPayload, SecretStr, SocialAccount, SocialHTTPResponse
from social_providers.facebook_page import FacebookPageProvider
from social_providers.zalo_oa import ZaloOAProvider
from social_publishing import create_social_publishing_router, validate_social_media_items, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_share_page import _render_mobile_share_html, _resolve_verified_package_media
from social_worker import SocialWorker


def _make_png_bytes(color: tuple[int, int, int], width: int = 1280, height: int = 720) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


@contextlib.contextmanager
def _mariadb_f1_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__f1_{tag_prefix}_{secrets.token_hex(3)}"
    mapping: dict[str, str] = {}
    created: list[str] = []

    with sota_app.connection() as conn, conn.cursor() as cur:
        for res in resources:
            real_tbl = sota_app.table_name(res)
            shadow_tbl = f"{sota_app.db_prefix()}{tag}_{res}"
            mapping[res] = shadow_tbl
            cur.execute(f"DROP TABLE IF EXISTS `{shadow_tbl}`")
            cur.execute(f"CREATE TABLE `{shadow_tbl}` LIKE `{real_tbl}`")
            created.append(shadow_tbl)
        conn.commit()

    def _shadow_table_name(resource: str) -> str:
        clean = resource.removeprefix("table_")
        if clean in mapping:
            return mapping[clean]
        return sota_app.table_name(clean)

    try:
        yield _shadow_table_name, mapping
    finally:
        with sota_app.connection() as conn, conn.cursor() as cur:
            for tbl in reversed(created):
                try:
                    cur.execute(f"DROP TABLE IF EXISTS `{tbl}`")
                except Exception:
                    pass
            conn.commit()


def _build_f1_test_app(*, table_name_fn: Any, upload_root: Path) -> tuple[FastAPI, Any]:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "f1_tester", "role": 3}

    def _safe_upload_path(bucket: str, filename: Any) -> Path | None:
        if not bucket or not filename:
            return None
        candidate = (upload_root / str(bucket) / str(filename)).resolve()
        if not candidate.is_relative_to(upload_root.resolve()):
            return None
        return candidate if candidate.is_file() else None

    router = create_social_publishing_router(
        get_current_user=_fake_admin,
        connection_factory=sota_app.connection,
        table_name_fn=table_name_fn,
        safe_upload_path_fn=_safe_upload_path,
        upload_root_fn=lambda: upload_root,
        validate_media_bytes_fn=sota_app.validate_media_bytes,
    )
    test_app.include_router(router)
    return test_app, _safe_upload_path


async def _asgi_req(app: FastAPI, method: str, url: str, json_body: Any | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body)


class SocialF1MediaOrderingTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "social").mkdir(parents=True, exist_ok=True)
        self.files = {
            "img_a.png": _make_png_bytes((220, 40, 40)),
            "img_b.png": _make_png_bytes((40, 180, 60)),
            "img_c.png": _make_png_bytes((40, 90, 220)),
            "img_d.png": _make_png_bytes((220, 180, 30)),
            "img_a_replaced.png": _make_png_bytes((150, 40, 200)),
        }
        for fname, raw in self.files.items():
            (self.root / "social" / fname).write_bytes(raw)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _safe_path(self, bucket: str, filename: Any) -> Path | None:
        p = (self.root / bucket / str(filename)).resolve()
        if p.exists() and p.is_file():
            return p
        return None

    def _asset(self, filename: str, caption: str | None = None) -> MediaAssetRef:
        raw = self.files[filename]
        return MediaAssetRef(
            bucket="social",
            filename=filename,
            mime_type="image/png",
            media_kind="image",
            size_bytes=len(raw),
            sha256="a" * 64,
            width=1280,
            height=720,
            public_url=f"https://cdn.titkul.test/social/{filename}",
            caption=caption,
        )

    def _seed_account(
        self,
        shadow_map: dict[str, str],
        *,
        platform: str,
        external_id: str,
        scopes: list[str],
        capabilities: dict[str, Any] | None = None,
    ) -> int:
        now = utc_now()
        at_ct, kv = encrypt_social_secret(
            f"token_for_{platform}_{external_id}",
            aad_context=f"social_account:{platform}:{external_id}:access_token",
        )
        rt_ct, _ = encrypt_social_secret(
            f"refresh_for_{platform}_{external_id}",
            aad_context=f"social_account:{platform}:{external_id}:refresh_token",
        )
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO `{shadow_map['social_accounts']}` "
                "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                "`access_token_ciphertext`, `refresh_token_ciphertext`, `access_token_expires_at`, "
                "`refresh_token_expires_at`, `token_key_version`, `capabilities_json`, "
                "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                "VALUES (%s, %s, %s, 'connected', %s, %s, %s, %s, %s, %s, %s, 1, %s, %s, 1)",
                (
                    platform,
                    external_id,
                    f"Test {platform}",
                    json.dumps(scopes),
                    at_ct,
                    rt_ct if platform != "facebook_page" else None,
                    now + timedelta(hours=4),
                    (now + timedelta(days=30)) if platform != "facebook_page" else None,
                    kv,
                    json.dumps(capabilities or {}),
                    now,
                    now,
                ),
            )
            acc_id = int(cur.lastrowid)
            conn.commit()
        return acc_id

    def test_01_f1_acceptance_abcd_reorder_dcab_delete_d_replace_a_and_stale_cover_immunity(self) -> None:
        provider = ZaloOAProvider()

        ordered_dcab_input = [
            {"bucket": "social", "filename": "img_d.png", "caption": "Chú thích D"},
            {"bucket": "social", "filename": "img_c.png", "caption": "Chú thích C"},
            {"bucket": "social", "filename": "img_a.png", "caption": "Chú thích A"},
            {"bucket": "social", "filename": "img_b.png", "caption": "Chú thích B"},
        ]
        validated = validate_social_media_items(ordered_dcab_input, safe_upload_path_fn=self._safe_path)
        self.assertEqual([m["filename"] for m in validated], ["img_d.png", "img_c.png", "img_a.png", "img_b.png"])
        self.assertEqual([m["caption"] for m in validated], ["Chú thích D", "Chú thích C", "Chú thích A", "Chú thích B"])

        dcab_assets = tuple(self._asset(m["filename"], m["caption"]) for m in validated)
        article_dcab = provider._build_article_body(
            PublishPayload(
                body_text="Nội dung kiểm thử F1",
                title="Tiêu đề F1",
                media=dcab_assets,
                platform_options={
                    "title": "Tiêu đề F1",
                    "description": "Tóm tắt hợp lệ F1",
                    "cover_photo_url": "https://cdn.titkul.test/social/img_a.png",
                },
            )
        )
        self.assertEqual(article_dcab["cover"]["photo_url"], "https://cdn.titkul.test/social/img_d.png")
        img_blocks = [b for b in article_dcab["body"] if b["type"] == "image"]
        self.assertEqual(
            img_blocks,
            [
                {"type": "image", "url": "https://cdn.titkul.test/social/img_c.png", "caption": "Chú thích C"},
                {"type": "image", "url": "https://cdn.titkul.test/social/img_a.png", "caption": "Chú thích A"},
                {"type": "image", "url": "https://cdn.titkul.test/social/img_b.png", "caption": "Chú thích B"},
            ],
        )

        # Delete D -> C becomes cover
        cab_assets = dcab_assets[1:]
        article_cab = provider._build_article_body(
            PublishPayload(
                body_text="Nội dung kiểm thử F1",
                title="Tiêu đề F1",
                media=cab_assets,
                platform_options={"title": "Tiêu đề F1", "description": "Tóm tắt hợp lệ F1"},
            )
        )
        self.assertEqual(article_cab["cover"]["photo_url"], "https://cdn.titkul.test/social/img_c.png")

        # Replace A in-place with img_a_replaced.png -> B keeps "Chú thích B", no duplicate images
        replaced_input = [
            {"bucket": "social", "filename": "img_c.png", "caption": "Chú thích C"},
            {"bucket": "social", "filename": "img_a_replaced.png", "caption": "Chú thích A"},
            {"bucket": "social", "filename": "img_b.png", "caption": "Chú thích B"},
        ]
        validated_rep = validate_social_media_items(replaced_input, safe_upload_path_fn=self._safe_path)
        rep_assets = tuple(self._asset(m["filename"], m["caption"]) for m in validated_rep)
        article_rep = provider._build_article_body(
            PublishPayload(
                body_text="Nội dung kiểm thử F1",
                title="Tiêu đề F1",
                media=rep_assets,
                platform_options={"title": "Tiêu đề F1", "description": "Tóm tắt hợp lệ F1"},
            )
        )
        self.assertEqual(article_rep["cover"]["photo_url"], "https://cdn.titkul.test/social/img_c.png")
        self.assertEqual(
            [b for b in article_rep["body"] if b["type"] == "image"],
            [
                {"type": "image", "url": "https://cdn.titkul.test/social/img_a_replaced.png", "caption": "Chú thích A"},
                {"type": "image", "url": "https://cdn.titkul.test/social/img_b.png", "caption": "Chú thích B"},
            ],
        )

    def test_02_facebook_fanpage_sends_attached_media_in_exact_saved_order(self) -> None:
        provider = FacebookPageProvider()
        account = SocialAccount(
            id=4,
            platform="facebook_page",
            external_account_id="1234567890",
            display_name="Titkul Fanpage",
            granted_scopes=("pages_manage_posts", "pages_show_list"),
            access_token=SecretStr("fb_test_token_redacted"),
        )
        ordered_assets = (
            self._asset("img_d.png", "D"),
            self._asset("img_c.png", "C"),
            self._asset("img_a.png", "A"),
            self._asset("img_b.png", "B"),
        )
        uploaded_urls: list[str] = []
        captured_feed_body: dict[str, Any] = {}

        def fake_request(url: str, *, method: str = "GET", form_body: Any = None, json_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
            clean_url = url.split("?", 1)[0]
            if clean_url.endswith("/1234567890/photos"):
                uploaded_urls.append(form_body["url"])
                idx = len(uploaded_urls)
                return SocialHTTPResponse(status_code=200, headers={}, data={"id": f"fbid_{idx}_{Path(form_body['url']).stem}"})
            if clean_url.endswith("/1234567890/feed"):
                captured_feed_body.update(json_body or {})
                return SocialHTTPResponse(status_code=200, headers={}, data={"id": "1234567890_99999"})
            raise AssertionError(f"Unexpected URL {url}")

        with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=fake_request):
            res = provider.publish(
                account,
                PublishPayload(
                    body_text="Album thứ tự D C A B",
                    media=ordered_assets,
                    platform_options={"message": "Album thứ tự D C A B", "published": False},
                ),
                "idem_f1_fb_order",
            )

        self.assertEqual(res.status, "published")
        self.assertEqual(
            uploaded_urls,
            [
                "https://cdn.titkul.test/social/img_d.png",
                "https://cdn.titkul.test/social/img_c.png",
                "https://cdn.titkul.test/social/img_a.png",
                "https://cdn.titkul.test/social/img_b.png",
            ],
        )
        self.assertEqual(
            captured_feed_body["attached_media"],
            [
                {"media_fbid": "fbid_1_img_d"},
                {"media_fbid": "fbid_2_img_c"},
                {"media_fbid": "fbid_3_img_a"},
                {"media_fbid": "fbid_4_img_b"},
            ],
        )

    def test_03_zalo_personal_qr_preserves_order_captions_and_explicit_empty_override(self) -> None:
        post_row = {
            "media_json": json.dumps(
                [
                    {"bucket": "social", "filename": "img_d.png", "caption": "Bìa D"},
                    {"bucket": "social", "filename": "img_c.png", "caption": "Ảnh C"},
                    {"bucket": "social", "filename": "img_a_replaced.png", "caption": "Ảnh A mới"},
                    {"bucket": "social", "filename": "img_b.png", "caption": "Ảnh B giữ nguyên"},
                ]
            )
        }
        verified = _resolve_verified_package_media(
            post_row,
            {},
            allowed_buckets=frozenset({"social"}),
            media_types={".png": ("image/png", "image")},
            safe_upload_path_fn=self._safe_path,
        )
        self.assertEqual(
            [(m["filename"], m["caption"]) for m in verified],
            [
                ("img_d.png", "Bìa D"),
                ("img_c.png", "Ảnh C"),
                ("img_a_replaced.png", "Ảnh A mới"),
                ("img_b.png", "Ảnh B giữ nguyên"),
            ],
        )
        html_out = _render_mobile_share_html(
            csp_nonce="nonce123",
            share_token="tok123",
            title="QR F1",
            caption="Nội dung QR",
            public_media=[
                {
                    **m,
                    "url": f"/api/social/share/tok123/media/{m['index']}",
                    "download_url": f"/api/social/share/tok123/media/{m['index']}?download=1",
                }
                for m in verified
            ],
            expires_at_iso="2027-01-01T00:00:00Z",
            allow_mobile_confirm=True,
            target_state="manual_share_required",
        )
        self.assertLess(html_out.index("Bìa D"), html_out.index("Ảnh C"))
        self.assertLess(html_out.index("Ảnh C"), html_out.index("Ảnh A mới"))
        self.assertLess(html_out.index("Ảnh A mới"), html_out.index("Ảnh B giữ nguyên"))

        cleared = _resolve_verified_package_media(
            post_row,
            {"media": []},
            allowed_buckets=frozenset({"social"}),
            media_types={".png": ("image/png", "image")},
            safe_upload_path_fn=self._safe_path,
        )
        self.assertEqual(cleared, [])

    def test_04_duplicate_deduplication_and_caption_validation_limits(self) -> None:
        items = validate_social_media_items(
            [
                {"bucket": "social", "filename": "img_c.png", "caption": "Bản đầu"},
                {"bucket": "social", "filename": "img_c.png", "caption": "Bản trùng"},
                {"bucket": "social", "filename": "img_b.png", "caption": "Ảnh B"},
            ],
            safe_upload_path_fn=self._safe_path,
        )
        self.assertEqual([(m["filename"], m["caption"]) for m in items], [("img_c.png", "Bản đầu"), ("img_b.png", "Ảnh B")])

        with self.assertRaises(SocialAPIError) as ctx:
            validate_social_media_items(
                [{"bucket": "social", "filename": "img_a.png", "caption": "x" * 301}],
                safe_upload_path_fn=self._safe_path,
            )
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.code, "caption_too_long")

    def test_05_full_api_db_worker_f1_reorder_delete_replace_clone_and_schedule(self) -> None:
        with (
            _mariadb_f1_shadow_tables("api_flow") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_worker.upload_media_to_r2", return_value=None),
            patch(
                "social_worker.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}",
            ),
        ):
            app_inst, safe_fn = _build_f1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_f1_1", scopes=["oa.article.manage"])

            # 1. Create draft with A, B, C, D
            r_create = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bài F1 Gốc",
                        "body_text": "Thân bài F1 gốc",
                        "state": "draft",
                        "media": [
                            {"bucket": "social", "filename": "img_a.png", "caption": "Cap A"},
                            {"bucket": "social", "filename": "img_b.png", "caption": "Cap B"},
                            {"bucket": "social", "filename": "img_c.png", "caption": "Cap C"},
                            {"bucket": "social", "filename": "img_d.png", "caption": "Cap D"},
                        ],
                    },
                )
            )
            self.assertEqual(r_create.status_code, 201)
            post_id = r_create.json()["id"]

            r_target = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {
                            "title": "Bài F1 Gốc",
                            "description": "Tóm tắt F1",
                            "cover_photo_url": "https://cdn.titkul.test/social/img_a.png",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_target.status_code, 201)
            target_id = r_target.json()["id"]

            # 2. Reorder to D, C, A, B -> save & reopen -> stale cover_photo_url cleared!
            r_patch1 = asyncio.run(
                _asgi_req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{post_id}",
                    {
                        "media": [
                            {"bucket": "social", "filename": "img_d.png", "caption": "Cap D"},
                            {"bucket": "social", "filename": "img_c.png", "caption": "Cap C"},
                            {"bucket": "social", "filename": "img_a.png", "caption": "Cap A"},
                            {"bucket": "social", "filename": "img_b.png", "caption": "Cap B"},
                        ]
                    },
                )
            )
            self.assertEqual(r_patch1.status_code, 200)
            reloaded1 = asyncio.run(_asgi_req(app_inst, "GET", f"/api/admin/social/posts/{post_id}")).json()
            self.assertEqual(
                [(m["filename"], m.get("caption")) for m in reloaded1["media"]],
                [
                    ("img_d.png", "Cap D"),
                    ("img_c.png", "Cap C"),
                    ("img_a.png", "Cap A"),
                    ("img_b.png", "Cap B"),
                ],
            )
            self.assertNotIn("cover_photo_url", reloaded1["targets"][0]["platform_payload"])

            # 3. Delete D (C becomes cover) and replace A in-place with img_a_replaced.png (B keeps Cap B)
            r_patch2 = asyncio.run(
                _asgi_req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{post_id}",
                    {
                        "media": [
                            {"bucket": "social", "filename": "img_c.png", "caption": "Cap C"},
                            {"bucket": "social", "filename": "img_a_replaced.png", "caption": "Cap A"},
                            {"bucket": "social", "filename": "img_b.png", "caption": "Cap B"},
                        ]
                    },
                )
            )
            self.assertEqual(r_patch2.status_code, 200)

            # 4. Clone post_id -> clone_id, mutate clone_id, verify original post_id is untouched!
            r_clone = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bản Sao F1",
                        "body_text": "Thân bài bản sao",
                        "state": "draft",
                        "media": [
                            {"bucket": "social", "filename": "img_b.png", "caption": "Cap B đã sửa ở bản sao"},
                        ],
                    },
                )
            )
            self.assertEqual(r_clone.status_code, 201)
            orig_after_clone = asyncio.run(_asgi_req(app_inst, "GET", f"/api/admin/social/posts/{post_id}")).json()
            self.assertEqual(
                [(m["filename"], m.get("caption")) for m in orig_after_clone["media"]],
                [
                    ("img_c.png", "Cap C"),
                    ("img_a_replaced.png", "Cap A"),
                    ("img_b.png", "Cap B"),
                ],
            )

            # 5. Enqueue publish & run real SocialWorker -> verify outbound Zalo OA JSON has C as cover & [A_replaced(Cap A), B(Cap B)]
            r_pub = asyncio.run(
                _asgi_req(app_inst, "POST", f"/api/admin/social/targets/{target_id}/publish", {"confirmed": True})
            )
            self.assertEqual(r_pub.status_code, 202)

            captured_zoa_json: dict[str, Any] = {}

            def fake_zalo_http(url: str, *, method: str = "GET", json_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                if "/article/create" in url:
                    captured_zoa_json.update(json_body or {})
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"token": "tok_verify_1"}})
                if "/article/verify" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"id": "999888777"}})
                raise AssertionError(f"Unexpected Zalo URL {url}")

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f1-test-worker",
            )
            with (
                patch("social_providers.zalo_oa.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=fake_zalo_http),
            ):
                outcomes = worker.run_once(max_jobs=5)
            self.assertEqual(len(outcomes), 1)
            self.assertEqual(outcomes[0]["state"], "succeeded")
            self.assertTrue(captured_zoa_json["cover"]["photo_url"].endswith("/img_c.png"))
            sent_imgs = [b for b in captured_zoa_json["body"] if b["type"] == "image"]
            self.assertEqual(len(sent_imgs), 2)
            self.assertTrue(sent_imgs[0]["url"].endswith("/img_a_replaced.png"))
            self.assertEqual(sent_imgs[0]["caption"], "Cap A")
            self.assertTrue(sent_imgs[1]["url"].endswith("/img_b.png"))
            self.assertEqual(sent_imgs[1]["caption"], "Cap B")

    def test_06_published_facebook_blocks_media_mutation_and_published_zalo_oa_allows_media_edit(self) -> None:
        with (
            _mariadb_f1_shadow_tables("pub_edit") as (shadow_table_fn, shadow_map),
            patch.dict(os.environ, {"ZALO_APP_ID": "ci_test_zalo_app_id", "ZALO_APP_SECRET": "ci_test_zalo_app_secret"}),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_worker.upload_media_to_r2", return_value=None),
            patch(
                "social_worker.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}",
            ),
        ):
            app_inst, safe_fn = _build_f1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="123456789",
                scopes=["pages_manage_posts", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_f1_2", scopes=["oa.article.manage"])

            r_create = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bài Đã Đăng",
                        "body_text": "Nội dung bài đã đăng",
                        "state": "draft",
                        "media": [
                            {"bucket": "social", "filename": "img_a.png", "caption": "Cap A"},
                            {"bucket": "social", "filename": "img_b.png", "caption": "Cap B"},
                        ],
                    },
                )
            )
            post_id = r_create.json()["id"]
            fb_tid = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {"message": "Nội dung FB", "published": False},
                    },
                )
            ).json()["id"]
            zoa_tid = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Bài OA", "description": "Tóm tắt OA", "status": "hide"},
                    },
                )
            ).json()["id"]

            # Mark both targets as already published
            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_posts']}` SET state='published' WHERE id=%s",
                    (post_id,),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='123456789_111', published_at=%s WHERE id=%s",
                    (now, fb_tid),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='987654321', published_at=%s WHERE id=%s",
                    (now, zoa_tid),
                )
                conn.commit()

            # 1. Attempting to reorder/change media on published Facebook post MUST be blocked with 409 facebook_media_edit_unsupported
            r_fb_bad = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{fb_tid}/edit",
                    {
                        "confirmed": True,
                        "platform_payload": {
                            "message": "Đổi thứ tự ảnh FB",
                            "published": False,
                            "media": [
                                {"bucket": "social", "filename": "img_b.png"},
                                {"bucket": "social", "filename": "img_a.png"},
                            ],
                        },
                    },
                )
            )
            self.assertEqual(r_fb_bad.status_code, 409)
            self.assertEqual(r_fb_bad.json()["code"], "facebook_media_edit_unsupported")

            # 2. Editing text-only on published Facebook post (with unchanged media) succeeds (202)
            r_fb_ok = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{fb_tid}/edit",
                    {
                        "confirmed": True,
                        "platform_payload": {
                            "message": "Chỉ sửa chữ FB hợp lệ",
                            "published": False,
                            "media": [
                                {"bucket": "social", "filename": "img_a.png"},
                                {"bucket": "social", "filename": "img_b.png"},
                            ],
                        },
                    },
                )
            )
            self.assertEqual(r_fb_ok.status_code, 202)

            # 3. Editing media order + captions on published Zalo OA post succeeds and sends new cover #1 + caption to /article/update
            r_zoa_edit = asyncio.run(
                _asgi_req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{zoa_tid}/edit",
                    {
                        "confirmed": True,
                        "platform_payload": {
                            "title": "Bài OA Đổi Bìa",
                            "description": "Tóm tắt OA giữ nguyên",
                            "status": "hide",
                            "media": [
                                {"bucket": "social", "filename": "img_d.png", "caption": "Bìa mới D"},
                                {"bucket": "social", "filename": "img_b.png", "caption": "Ảnh thân B"},
                            ],
                        },
                    },
                )
            )
            self.assertEqual(r_zoa_edit.status_code, 202)

            captured_update: dict[str, Any] = {}

            def fake_zalo_update(url: str, *, json_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                if "/article/update" in url:
                    captured_update.update(json_body or {})
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"token": "tok_upd"}})
                if "/article/verify" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"id": "987654321"}})
                raise AssertionError(f"Unexpected URL {url}")

            def fake_fb_edit(url: str, **kwargs: Any) -> SocialHTTPResponse:
                return SocialHTTPResponse(200, {}, {"success": True})

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f1-edit-worker",
            )
            with (
                patch("social_providers.zalo_oa.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=fake_zalo_update),
                patch("social_providers.facebook_page.safe_provider_json_request", side_effect=fake_fb_edit),
            ):
                edit_outcomes = worker.run_once(max_jobs=5)
            self.assertEqual([o["state"] for o in edit_outcomes], ["succeeded", "succeeded"])

            self.assertTrue(captured_update["cover"]["photo_url"].endswith("/img_d.png"))
            upd_imgs = [b for b in captured_update["body"] if b["type"] == "image"]
            self.assertEqual(len(upd_imgs), 1)
            self.assertTrue(upd_imgs[0]["url"].endswith("/img_b.png"))
            self.assertEqual(upd_imgs[0]["caption"], "Ảnh thân B")


if __name__ == "__main__":
    unittest.main()
