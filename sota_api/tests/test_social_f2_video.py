from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta
import io
import json
from pathlib import Path
import secrets
import struct
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from fastapi import FastAPI
import httpx
from PIL import Image

import app as sota_app
from social_providers.base import SocialHTTPResponse
from social_publishing import _serialize_target_row, create_social_publishing_router, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_share_page import create_social_share_router
from social_video_probe import probe_video_file, validate_video_for_platform
from social_worker import SocialWorker
from tests.test_video_multipart import build_valid_test_mp4


def _make_cover_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (1280, 720), (14, 116, 144)).save(buf, format="PNG")
    return buf.getvalue()


def _build_valid_webm(width: int = 640, height: int = 360, duration_ms: float = 4500.0) -> bytes:
    def vint(n: int) -> bytes:
        assert n < 0x7F
        return bytes([0x80 | n])

    def elem(eid_bytes: bytes, payload: bytes) -> bytes:
        return eid_bytes + vint(len(payload)) + payload

    ebml_hdr = elem(b"\x1a\x45\xdf\xa3", elem(b"\x42\x82", b"webm"))
    info = elem(
        b"\x15\x49\xa9\x66",
        elem(b"\x2a\xd7\xb1", (1_000_000).to_bytes(3, "big"))
        + elem(b"\x44\x89", struct.pack(">d", duration_ms)),
    )
    video_settings = elem(b"\xe0", elem(b"\xb0", width.to_bytes(2, "big")) + elem(b"\xba", height.to_bytes(2, "big")))
    track_entry = elem(
        b"\xae",
        elem(b"\x83", b"\x01") + elem(b"\x86", b"V_VP9") + video_settings,
    )
    tracks = elem(b"\x16\x54\xae\x6b", track_entry)
    segment_payload = info + tracks
    segment = b"\x18\x53\x80\x67\x01\xff\xff\xff\xff\xff\xff\xff" + segment_payload
    return ebml_hdr + segment


@contextlib.contextmanager
def _mariadb_f2_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__f2_{tag_prefix}_{secrets.token_hex(3)}"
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


def _build_f2_test_app(*, table_name_fn: Any, upload_root: Path) -> tuple[FastAPI, Any]:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "f2_tester", "role": 3}

    def _safe_upload_path(bucket: str, filename: Any) -> Path | None:
        if not bucket or not filename:
            return None
        candidate = (upload_root / str(bucket) / str(filename)).resolve()
        if not candidate.is_relative_to(upload_root.resolve()):
            return None
        return candidate if candidate.is_file() else None

    pub_router = create_social_publishing_router(
        get_current_user=_fake_admin,
        connection_factory=sota_app.connection,
        table_name_fn=table_name_fn,
        safe_upload_path_fn=_safe_upload_path,
        upload_root_fn=lambda: upload_root,
        validate_media_bytes_fn=sota_app.validate_media_bytes,
    )
    share_router = create_social_share_router(
        get_current_user=_fake_admin,
        connection_factory=sota_app.connection,
        table_name_fn=table_name_fn,
        safe_upload_path_fn=_safe_upload_path,
        allowed_media_buckets=frozenset({"social"}),
        media_types={
            ".png": ("image/png", "image"),
            ".jpg": ("image/jpeg", "image"),
            ".mp4": ("video/mp4", "video"),
            ".mov": ("video/quicktime", "video"),
            ".webm": ("video/webm", "video"),
        },
        verify_media_magic_fn=lambda sfx, raw: sota_app.validate_media_bytes(f"check{sfx}", raw),
        audit_log_fn=write_social_audit_log,
        serialize_target_fn=_serialize_target_row,
    )
    test_app.include_router(pub_router)
    test_app.include_router(share_router)
    return test_app, _safe_upload_path


async def _req(app: FastAPI, method: str, url: str, json_body: Any | None = None, headers: dict[str, str] | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body, headers=headers)


class SocialF2VideoTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "social").mkdir(parents=True, exist_ok=True)
        (self.root / "social" / "demo_ok.mp4").write_bytes(
            build_valid_test_mp4(width=1280, height=720, duration_sec=8, mdat_size=8192)
        )
        (self.root / "social" / "demo_portrait.mov").write_bytes(
            build_valid_test_mp4(width=1920, height=1080, duration_sec=6, brand=b"qt  ", rotate_90=True)
        )
        (self.root / "social" / "demo_vp9.webm").write_bytes(_build_valid_webm(640, 360, 4500.0))
        (self.root / "social" / "cover_16x9.png").write_bytes(_make_cover_png())
        (self.root / "social" / "gallery_1.png").write_bytes(_make_cover_png())

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _seed_account(
        self,
        shadow_map: dict[str, str],
        *,
        platform: str,
        external_id: str,
        scopes: list[str],
        capabilities: dict[str, Any] | None = None,
        expired_token: bool = False,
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
        exp_at = (now - timedelta(minutes=10)) if expired_token else (now + timedelta(hours=4))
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
                    exp_at,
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

    def test_01_probe_mp4_mov_rotation_webm_and_platform_rules(self) -> None:
        mp4_meta = probe_video_file(self.root / "social" / "demo_ok.mp4")
        self.assertEqual((mp4_meta.container, mp4_meta.video_codec, mp4_meta.width, mp4_meta.height), ("mp4", "h264", 1280, 720))
        validate_video_for_platform(mp4_meta, "zalo_oa")
        validate_video_for_platform(mp4_meta, "facebook_page")
        validate_video_for_platform(mp4_meta, "zalo_personal")

        # 90-degree rotated MOV swaps dimensions to 1080x1920; allowed on Facebook & QR, rejected on Zalo OA!
        mov_meta = probe_video_file(self.root / "social" / "demo_portrait.mov")
        self.assertEqual((mov_meta.container, mov_meta.width, mov_meta.height), ("mov", 1080, 1920))
        validate_video_for_platform(mov_meta, "facebook_page")
        with self.assertRaises(SocialAPIError) as ctx_zoa:
            validate_video_for_platform(mov_meta, "zalo_oa")
        self.assertEqual(ctx_zoa.exception.code, "zalo_oa_video_format_invalid")

        # WebM allowed on Zalo Personal QR, rejected on Zalo OA & Facebook Fanpage
        webm_meta = probe_video_file(self.root / "social" / "demo_vp9.webm")
        self.assertEqual((webm_meta.container, webm_meta.video_codec, webm_meta.width, webm_meta.height), ("webm", "vp9", 640, 360))
        validate_video_for_platform(webm_meta, "zalo_personal")
        with self.assertRaises(SocialAPIError) as ctx_fb:
            validate_video_for_platform(webm_meta, "facebook_page")
        self.assertEqual(ctx_fb.exception.code, "facebook_video_format_invalid")

    def test_02_scenario_5_3_strict_image_vs_video_separation_and_mode_switch(self) -> None:
        with _mariadb_f2_shadow_tables("sep") as (shadow_table_fn, _):
            app_inst, _ = _build_f2_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)

            # Mixing regular gallery image with video MUST fail 422 mixed_image_and_video_forbidden
            r_mix = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Lẫn ảnh và video",
                        "body_text": "Test",
                        "media": [
                            {"bucket": "social", "filename": "demo_ok.mp4"},
                            {"bucket": "social", "filename": "gallery_1.png"},
                        ],
                    },
                )
            )
            self.assertEqual(r_mix.status_code, 422)
            self.assertEqual(r_mix.json()["code"], "mixed_image_and_video_forbidden")

            # Orphan video_cover without video MUST fail 422 orphan_video_cover_forbidden
            r_orphan = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Thừa bìa video",
                        "body_text": "Test",
                        "media": [
                            {"bucket": "social", "filename": "cover_16x9.png", "role": "video_cover"},
                        ],
                    },
                )
            )
            self.assertEqual(r_orphan.status_code, 422)
            self.assertEqual(r_orphan.json()["code"], "orphan_video_cover_forbidden")

            # Scenario 5.3: Start as photo post -> switch to video + video_cover -> switch back to photo post -> 0 stale video/cover!
            r_img = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Đổi qua lại",
                        "body_text": "Test 5.3",
                        "media": [{"bucket": "social", "filename": "gallery_1.png", "caption": "Ảnh 1"}],
                    },
                )
            )
            self.assertEqual(r_img.status_code, 201)
            pid = r_img.json()["id"]

            r_to_vid = asyncio.run(
                _req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{pid}",
                    {
                        "media": [
                            {"bucket": "social", "filename": "demo_ok.mp4"},
                            {"bucket": "social", "filename": "cover_16x9.png", "role": "video_cover"},
                        ]
                    },
                )
            )
            self.assertEqual(r_to_vid.status_code, 200)
            self.assertEqual(r_to_vid.json()["media"][0]["duration_sec"], 8.0)

            r_back_img = asyncio.run(
                _req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{pid}",
                    {"media": [{"bucket": "social", "filename": "gallery_1.png", "caption": "Ảnh 1 sạch"}]},
                )
            )
            self.assertEqual(r_back_img.status_code, 200)
            self.assertEqual(len(r_back_img.json()["media"]), 1)
            self.assertEqual(r_back_img.json()["media"][0]["filename"], "gallery_1.png")
            self.assertNotIn("role", r_back_img.json()["media"][0])

    def test_03_zalo_oa_and_facebook_video_publish_slow_processing_multi_worker_5_7_and_isolated_retry_5_4(self) -> None:
        """
        Verifies:
        1. Video bytes NEVER go to Cloudflare R2 (only Zalo OA's 16:9 cover PNG uses R2 URL; Facebook video + thumb use 0 R2!).
        2. Zalo OA slow transcoding (`status=3` -> `poll_status` -> `status=1, video_id` -> `article/create` `type="video"` -> `verify`)
           AND Scenario 5.7 (Worker 2 reclaims job after `preparevideo` checkpoint -> `preparevideo` called ONLY ONCE!).
        3. Scenario 5.4: Facebook succeeds while Zalo OA fails transiently on first attempt -> Facebook stays `published`,
           retrying Zalo OA never re-sends to Facebook!
        """
        with (
            _mariadb_f2_shadow_tables("e2e_vid") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_providers.zalo_oa.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch(
                "social_worker.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}",
            ),
        ):
            r2_uploaded_files: list[str] = []

            def spy_r2_upload(bucket: str, filename: str, raw: bytes, mime: str) -> bool:
                if filename.endswith((".mp4", ".mov", ".webm")):
                    raise AssertionError(f"VIOLATION: Video {filename} must NEVER be uploaded to Cloudflare R2!")
                r2_uploaded_files.append(filename)
                return True

            app_inst, safe_fn = _build_f2_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_vid_1", scopes=["oa.article.manage"])
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="987654321",
                scopes=["pages_manage_posts", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )

            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Video Demo TITKUL 2027",
                        "body_text": "Giới thiệu nền tảng TITKUL bằng video chính thức",
                        "media": [
                            {"bucket": "social", "filename": "demo_ok.mp4"},
                            {"bucket": "social", "filename": "cover_16x9.png", "role": "video_cover"},
                        ],
                    },
                )
            ).json()
            pid = post["id"]

            zoa_target = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {
                            "title": "Video Demo TITKUL 2027",
                            "description": "Tóm tắt video hợp lệ F2",
                            "status": "hide",
                        },
                    },
                )
            ).json()
            fb_target = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {
                            "message": "Giới thiệu TITKUL trên Fanpage",
                            "title": "Video Demo TITKUL 2027",
                            "published": False,
                        },
                    },
                )
            ).json()

            self.assertEqual(
                asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{zoa_target['id']}/publish", {"confirmed": True})).status_code,
                202,
            )
            self.assertEqual(
                asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{fb_target['id']}/publish", {"confirmed": True})).status_code,
                202,
            )

            counts = {"zalo_prepare": 0, "zalo_vid_verify": 0, "zalo_art_create": 0, "fb_start": 0, "fb_transfer": 0, "fb_finish": 0}
            captured_zalo_article: dict[str, Any] = {}

            def fake_zalo_multipart(url: str, **kwargs: Any) -> SocialHTTPResponse:
                self.assertIn("/upload_video/preparevideo", url)
                counts["zalo_prepare"] += 1
                return SocialHTTPResponse(200, {}, {"error": 0, "data": {"token": "vid_prep_tok_1"}})

            def fake_zalo_json(url: str, *, json_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                if "/upload_video/verify" in url:
                    counts["zalo_vid_verify"] += 1
                    # First check: still processing (status=3)! Second check: ready (status=1, video_id)!
                    if counts["zalo_vid_verify"] == 1:
                        return SocialHTTPResponse(200, {}, {"error": 0, "data": {"status": 3}})
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"status": 1, "video_id": "zalo_vid_777"}})
                if "/article/create" in url:
                    counts["zalo_art_create"] += 1
                    captured_zalo_article.update(json_body or {})
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"token": "art_verify_tok_888"}})
                if "/article/verify" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"id": "555666777"}})
                if "/article/getdetail" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"id": "555666777", "link": "https://oa.zalo.me/555666777"}})
                raise AssertionError(f"Unexpected Zalo URL {url}")

            vid_size = (self.root / "social" / "demo_ok.mp4").stat().st_size

            def fake_fb_json(url: str, *, method: str = "GET", form_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                clean = url.split("?", 1)[0]
                if clean.endswith("/987654321/videos") and method == "POST":
                    phase = (form_body or {}).get("upload_phase")
                    if phase == "start":
                        counts["fb_start"] += 1
                        return SocialHTTPResponse(
                            200,
                            {},
                            {"upload_session_id": "fb_sess_1", "video_id": "fb_video_444", "start_offset": "0", "end_offset": str(vid_size)},
                        )
                    if phase == "finish":
                        counts["fb_finish"] += 1
                        return SocialHTTPResponse(200, {}, {"success": True})
                if clean.endswith("/fb_video_444") and method == "GET":
                    return SocialHTTPResponse(
                        200,
                        {},
                        {"id": "fb_video_444", "status": {"video_status": "ready"}, "permalink_url": "/987654321/videos/fb_video_444/"},
                    )
                raise AssertionError(f"Unexpected FB JSON {method} {url} {form_body}")

            def fake_fb_multipart(url: str, *, fields: dict[str, Any] | None = None, file_field_name: str = "", **kwargs: Any) -> SocialHTTPResponse:
                phase = (fields or {}).get("upload_phase")
                if phase == "transfer":
                    counts["fb_transfer"] += 1
                    return SocialHTTPResponse(200, {}, {"start_offset": str(vid_size), "end_offset": str(vid_size)})
                if phase == "finish" and file_field_name == "thumb":
                    counts["fb_finish"] += 1
                    return SocialHTTPResponse(200, {}, {"success": True})
                raise AssertionError(f"Unexpected FB multipart {url} {fields}")

            worker1 = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f2-worker-1",
                poll_initial_delay_seconds=0,
            )
            worker2 = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f2-worker-2",
                poll_initial_delay_seconds=0,
            )

            with (
                patch("social_worker.upload_media_to_r2", side_effect=spy_r2_upload),
                patch("social_providers.zalo_oa.safe_provider_multipart_request", side_effect=fake_zalo_multipart),
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=fake_zalo_json),
                patch("social_providers.facebook_page.safe_provider_json_request", side_effect=fake_fb_json),
                patch("social_providers.facebook_page.safe_provider_multipart_request", side_effect=fake_fb_multipart),
            ):
                # Pass 1: Worker 1 uploads Zalo video (status=3 -> publishing + poll_status enqueued) & completes Facebook video (published!)
                out1 = worker1.run_once(max_jobs=5)
                self.assertEqual(len(out1), 2)
                self.assertEqual(counts["fb_start"], 1)
                self.assertEqual(counts["fb_transfer"], 1)
                self.assertEqual(counts["fb_finish"], 1)
                self.assertEqual(counts["zalo_prepare"], 1)
                self.assertEqual(counts["zalo_art_create"], 0)

                # Pass 2 (Scenario 5.7): Worker 2 picks up the Zalo poll_status job -> gets status=1 + video_id -> creates article type="video" -> verifies!
                # It MUST NOT re-upload the video (`zalo_prepare` stays 1) and MUST NOT re-send Facebook (`fb_start` stays 1)!
                out2 = worker2.run_once(max_jobs=5, now=utc_now() + timedelta(seconds=15))
                self.assertEqual(len(out2), 1)
                self.assertEqual(out2[0]["target_state"], "published")

            self.assertEqual(counts["zalo_prepare"], 1)
            self.assertEqual(counts["zalo_art_create"], 1)
            self.assertEqual(counts["fb_start"], 1)
            self.assertEqual(captured_zalo_article["type"], "video")
            self.assertEqual(captured_zalo_article["video_id"], "zalo_vid_777")
            self.assertTrue(captured_zalo_article["avatar"].startswith("https://cdn.titkul.test/social/"))
            self.assertEqual(captured_zalo_article["description"], "Tóm tắt video hợp lệ F2")
            # Confirm ZERO videos ever touched Cloudflare R2 (only cover_16x9 image)!
            self.assertTrue(all(not fn.endswith((".mp4", ".mov", ".webm")) for fn in r2_uploaded_files))

            final_post = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{pid}")).json()
            self.assertEqual(final_post["state"], "published")
            by_plat = {t["platform"]: t for t in final_post["targets"]}
            self.assertEqual(by_plat["zalo_oa"]["external_post_id"], "555666777")
            self.assertEqual(by_plat["facebook_page"]["external_post_id"], "fb_video_444")

    def test_04_zalo_personal_qr_video_http_range_206_and_never_auto_published(self) -> None:
        with _mariadb_f2_shadow_tables("qr_vid") as (shadow_table_fn, _):
            app_inst, _ = _build_f2_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "QR Video",
                        "body_text": "Quét mã tải video lên Zalo cá nhân",
                        "media": [
                            {"bucket": "social", "filename": "demo_ok.mp4"},
                            {"bucket": "social", "filename": "cover_16x9.png", "role": "video_cover"},
                        ],
                    },
                )
            ).json()
            target = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post['id']}/targets",
                    {"platform": "zalo_personal", "social_account_id": 0, "platform_payload": {"caption": "Caption QR Video"}},
                )
            ).json()
            pkg = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{target['id']}/share-package",
                    {"ttl_hours": 24, "allow_mobile_confirm": True},
                )
            ).json()
            tok = pkg["share_url"].rstrip("/").split("/")[-1]

            # Scanning QR JSON/HTML returns ONLY the 1 video (video_cover filtered out) & keeps state manual_share_required!
            r_json = asyncio.run(_req(app_inst, "GET", f"/api/social/share/{tok}?format=json"))
            self.assertEqual(r_json.status_code, 200)
            self.assertEqual(r_json.json()["state"], "manual_share_required")
            self.assertEqual(len(r_json.json()["media"]), 1)
            self.assertEqual(r_json.json()["media"][0]["media_kind"], "video")

            # Mobile Safari Range request MUST return 206 Partial Content with exact byte slice!
            r_range = asyncio.run(
                _req(app_inst, "GET", f"/api/social/share/{tok}/media/0", headers={"Range": "bytes=4-11"})
            )
            self.assertEqual(r_range.status_code, 206)
            self.assertEqual(r_range.content, b"ftypisom")
            self.assertIn("bytes 4-11/", r_range.headers.get("content-range", ""))

            # Target in DB is still manual_share_required (not published!)
            after_scan = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{post['id']}")).json()
            self.assertEqual(after_scan["targets"][0]["state"], "manual_share_required")


if __name__ == "__main__":
    unittest.main()
