from __future__ import annotations

import asyncio
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from typing import Any
import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
import httpx
from PIL import Image

import app as sota_app
from social_providers.base import (
    MediaAssetRef,
    PublishPayload,
    SecretStr,
    SocialAccount,
    SocialHTTPResponse,
    safe_provider_chunk_put_request,
)
from social_providers.tiktok import (
    TikTokProvider,
    clear_tiktok_client_token_cache,
    compute_tiktok_video_chunks,
)
from social_publishing import (
    SAFE_FILENAME_RE,
    SOCIAL_ALLOWED_MEDIA_BUCKETS,
    create_social_publishing_router,
    write_social_audit_log,
)
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_video_probe import probe_video_file, validate_video_for_platform
from social_worker import SocialWorker
from tiktok_media_reshape import (
    get_ffmpeg_binary,
    reshape_image_for_tiktok,
    reshape_video_for_tiktok,
)


@contextlib.contextmanager
def _mariadb_m1_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__ttm1_{tag_prefix}_{secrets.token_hex(3)}"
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
        return sota_app.table_name(resource)

    try:
        yield _shadow_table_name, mapping
    finally:
        with sota_app.connection() as conn, conn.cursor() as cur:
            for tbl in created:
                cur.execute(f"DROP TABLE IF EXISTS `{tbl}`")
            conn.commit()


def _build_m1_test_app(*, table_name_fn: Any, upload_root: Path) -> tuple[FastAPI, Any]:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "admin_tt_m1", "role": 3}

    def _safe_upload_path(bucket: str, filename: Any) -> Path | None:
        if not isinstance(filename, str) or "/" in filename or "\\" in filename or ".." in filename:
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


async def _req(
    app: FastAPI,
    method: str,
    url: str,
    json_body: Any | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body, headers=headers)


def _generate_real_mp4(dest: Path, *, width: int, height: int, duration_sec: float = 1.0) -> None:
    ffmpeg_exe = get_ffmpeg_binary()
    cmd = [
        ffmpeg_exe,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=navy:s={width}x{height}:r=15",
        "-t",
        str(duration_sec),
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to generate test mp4: {proc.stderr.decode('utf-8', errors='replace')}")


class TikTokMilestoneM1BackendTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        clear_tiktok_client_token_cache()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "upload"
        (self.root / "social").mkdir(parents=True, exist_ok=True)
        (self.root / "product").mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        clear_tiktok_client_token_cache()
        self._tmp.cleanup()

    def _seed_tiktok_account(
        self,
        shadow_map: dict[str, str],
        *,
        external_id: str = "tt_m1_creator_01",
        scopes: list[str] | None = None,
        capabilities: dict[str, Any] | None = None,
    ) -> int:
        eff_scopes = scopes or ["user.info.basic", "video.publish", "video.upload"]
        now = utc_now()
        fake_plain = f"tt_test_tok_{secrets.token_hex(8)}"
        ct, kv = encrypt_social_secret(
            fake_plain,
            aad_context=f"social_account:tiktok:{external_id}:access_token",
        )
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO `{shadow_map['social_accounts']}` "
                "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, `connected_by_admin_id`, "
                "`created_at`, `updated_at`, `is_active`) "
                "VALUES ('tiktok', %s, 'TikTok M1 Test', 'connected', %s, %s, %s, %s, 1, %s, %s, 1)",
                (
                    external_id,
                    json.dumps(eff_scopes),
                    ct,
                    kv,
                    json.dumps(capabilities or {}),
                    now,
                    now,
                ),
            )
            acc_id = int(cur.lastrowid)
            conn.commit()
        return acc_id

    def test_01_file_upload_chunk_math_headers_ssrf_and_zero_r2(self) -> None:
        mib = 1024 * 1024

        # 1. < 5 MiB -> 1 whole chunk
        sz_small = 3 * mib + 123
        c_sz, c_cnt, c_ranges = compute_tiktok_video_chunks(sz_small)
        self.assertEqual(c_sz, sz_small)
        self.assertEqual(c_cnt, 1)
        self.assertEqual(c_ranges, [(0, sz_small)])

        # 2. == 5 MiB -> 1 chunk of 5 MiB
        sz_5m = 5 * mib
        c_sz, c_cnt, c_ranges = compute_tiktok_video_chunks(sz_5m)
        self.assertEqual(c_sz, 5 * mib)
        self.assertEqual(c_cnt, 1)
        self.assertEqual(c_ranges, [(0, 5 * mib)])

        # 3. 13 MiB & 15 MiB -> floor(size / 10) == 1 single chunk -> chunk_size == video_size == Content-Length!
        sz_13m = 13 * mib
        c_sz, c_cnt, c_ranges = compute_tiktok_video_chunks(sz_13m)
        self.assertEqual(c_sz, sz_13m)
        self.assertEqual(c_cnt, 1)
        self.assertEqual(c_ranges, [(0, 13 * mib)])

        sz_15m = 15 * mib
        c_sz15, c_cnt15, c_ranges15 = compute_tiktok_video_chunks(sz_15m)
        self.assertEqual(c_sz15, 15 * mib)
        self.assertEqual(c_cnt15, 1)
        self.assertEqual(c_ranges15, [(0, 15 * mib)])

        # 4. 25 MiB -> floor(25 / 10) == 2 chunks: 10 MiB + 15 MiB!
        sz_25m = 25 * mib
        c_sz, c_cnt, c_ranges = compute_tiktok_video_chunks(sz_25m)
        self.assertEqual(c_sz, 10 * mib)
        self.assertEqual(c_cnt, 2)
        self.assertEqual(c_ranges, [(0, 10 * mib), (10 * mib, 15 * mib)])

        # Verify low-level safe_provider_chunk_put_request streams exact bytes, Content-Range,
        # strips Authorization, and enforces SSRF host/IP pinning!
        big_vid = self.root / "social" / "big25m.mp4"
        pattern_25m = (b"0123456789ABCDEF" * (64 * 1024)) * 25  # 25 MiB deterministic data
        big_vid.write_bytes(pattern_25m)

        captured_puts: list[dict[str, Any]] = []

        class _FakeHTTPResp:
            status = 206

            def getheaders(self):
                return [("Content-Length", "0")]

            def read(self, _n: int = -1) -> bytes:
                return b""

        class _FakePinnedConn:
            def __init__(self, host: str, **kwargs: Any) -> None:
                self.host = host
                self.method = ""
                self.path = ""
                self.headers: dict[str, str] = {}
                self.body = bytearray()

            def connect(self) -> None:
                pass

            def putrequest(self, method: str, path: str) -> None:
                self.method = method
                self.path = path

            def putheader(self, k: str, v: str) -> None:
                self.headers[k] = v

            def endheaders(self) -> None:
                pass

            def send(self, data: bytes) -> None:
                self.body.extend(data)

            def getresponse(self) -> _FakeHTTPResp:
                captured_puts.append(
                    {
                        "host": self.host,
                        "method": self.method,
                        "path": self.path,
                        "headers": dict(self.headers),
                        "body_len": len(self.body),
                        "sha256": hashlib.sha256(self.body).hexdigest(),
                    }
                )
                return _FakeHTTPResp()

            def close(self) -> None:
                pass

        fake_dns = [(2, 1, 6, "", ("1.1.1.1", 443))]
        with (
            patch("social_providers.base.socket.getaddrinfo", return_value=fake_dns),
            patch("social_providers.base._PinnedHTTPSConnection", side_effect=_FakePinnedConn),
        ):
            for idx, (s_start, s_len) in enumerate(c_ranges):
                resp = safe_provider_chunk_put_request(
                    "https://open-upload.tiktokapis.com/upload?upload_id=up_25m",
                    file_path=str(big_vid),
                    slice_start=s_start,
                    slice_length=s_len,
                    total_size=sz_25m,
                    content_type="video/mp4",
                    headers={"Authorization": "Bearer MUST_BE_STRIPPED"},
                    allowed_host_suffixes=(".tiktokapis.com", ".tiktokv.com"),
                    platform="tiktok",
                )
                self.assertEqual(resp.status_code, 206)
                self.assertEqual(captured_puts[idx]["method"], "PUT")
                self.assertNotIn("Authorization", captured_puts[idx]["headers"])
                self.assertNotIn("authorization", {k.lower() for k in captured_puts[idx]["headers"]})

        self.assertEqual(len(captured_puts), 2)
        self.assertEqual(
            captured_puts[0]["headers"]["Content-Range"],
            f"bytes 0-{10 * mib - 1}/{sz_25m}",
        )
        self.assertEqual(captured_puts[0]["headers"]["Content-Length"], str(10 * mib))
        self.assertEqual(
            captured_puts[0]["sha256"],
            hashlib.sha256(pattern_25m[: 10 * mib]).hexdigest(),
        )
        self.assertEqual(
            captured_puts[1]["headers"]["Content-Range"],
            f"bytes {10 * mib}-{sz_25m - 1}/{sz_25m}",
        )
        self.assertEqual(captured_puts[1]["headers"]["Content-Length"], str(15 * mib))
        self.assertEqual(
            captured_puts[1]["sha256"],
            hashlib.sha256(pattern_25m[10 * mib :]).hexdigest(),
        )

        # SSRF checks: evil domain, fake suffix, plain HTTP, and private loopback DNS IP must ALL be blocked!
        for bad_url, expected_code in (
            ("https://evil.example.com/upload", "disallowed_provider_host"),
            ("https://tiktokapis.com.attacker.net/upload", "disallowed_provider_host"),
            ("http://open-upload.tiktokapis.com/upload", "unsafe_provider_url"),
            ("https://127.0.0.1/upload", "unsafe_provider_url"),
        ):
            with self.assertRaises(SocialAPIError) as ctx:
                safe_provider_chunk_put_request(
                    bad_url,
                    file_path=str(big_vid),
                    slice_start=0,
                    slice_length=1024,
                    total_size=sz_25m,
                    content_type="video/mp4",
                    allowed_host_suffixes=(".tiktokapis.com", ".tiktokv.com"),
                    platform="tiktok",
                )
            self.assertEqual(ctx.exception.code, expected_code)

        # DNS rebinding to private IP 127.0.0.1 must also be blocked with ssrf_blocked!
        loopback_dns = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with patch("social_providers.base.socket.getaddrinfo", return_value=loopback_dns):
            with self.assertRaises(SocialAPIError) as ctx_ip:
                safe_provider_chunk_put_request(
                    "https://open-upload.tiktokapis.com/upload",
                    file_path=str(big_vid),
                    slice_start=0,
                    slice_length=1024,
                    total_size=sz_25m,
                    content_type="video/mp4",
                    allowed_host_suffixes=(".tiktokapis.com", ".tiktokv.com"),
                    platform="tiktok",
                )
            self.assertEqual(ctx_ip.exception.code, "ssrf_blocked")

        # Capabilities without verified_prefixes: video & draft upload enabled, photo disabled
        provider = TikTokProvider()
        with (
            patch.object(TikTokProvider, "_credentials", return_value=("ck", "cs")),
            patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=()),
        ):
            caps = provider.capabilities(None)
            self.assertTrue(caps.can_publish_video)
            self.assertTrue(caps.can_upload_draft)
            self.assertFalse(caps.can_publish_image)

        # End-to-end Worker publish of TikTok Video: ZERO R2 calls, ZERO verified_prefixes needed!
        valid_vid = self.root / "social" / "ready_720p.mp4"
        _generate_real_mp4(valid_vid, width=720, height=1280, duration_sec=1.0)
        valid_vid_size = valid_vid.stat().st_size

        init_calls: list[tuple[str, dict[str, Any]]] = []
        put_calls: list[dict[str, Any]] = []

        def _fake_json_req(url: str, **kwargs: Any) -> SocialHTTPResponse:
            if url.endswith("/v2/post/creator_info/query/"):
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "data": {
                            "privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"],
                            "comment_disabled": False,
                            "duet_disabled": False,
                            "stitch_disabled": False,
                        },
                        "error": {"code": "ok"},
                    },
                )
            if url.endswith("/v2/post/publish/video/init/"):
                init_calls.append((url, kwargs.get("json_body") or {}))
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "data": {
                            "publish_id": "v_pub_direct_001",
                            "upload_url": "https://open-upload.tiktokv.com/video/put/001",
                        },
                        "error": {"code": "ok"},
                    },
                )
            raise AssertionError(f"Unexpected JSON request URL: {url}")

        def _fake_chunk_put(url: str, **kwargs: Any) -> SocialHTTPResponse:
            put_calls.append({"url": url, **kwargs})
            return SocialHTTPResponse(201, {}, {})

        with (
            _mariadb_m1_shadow_tables("vid_nor2") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value=None),
            patch("social_publishing.get_verified_tiktok_prefixes", return_value=()),
            patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=()),
            patch("social_providers.tiktok.env_bool", side_effect=lambda k, d=False: True if k == "TIKTOK_APP_AUDIT_APPROVED" else d),
            patch("social_publishing.env_bool", side_effect=lambda k, d=False: True if k == "TIKTOK_APP_AUDIT_APPROVED" else d),
            patch("social_providers.tiktok.TikTokProvider._credentials", return_value=("ck", "cs")),
            patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_json_req),
            patch("social_providers.tiktok.safe_provider_chunk_put_request", side_effect=_fake_chunk_put),
            patch("social_worker.upload_media_to_r2") as mock_r2_upload,
        ):
            app_inst, safe_path_fn = _build_m1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            tt_acc_id = self._seed_tiktok_account(shadow_map)

            post_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "TikTok Direct File Upload",
                        "body_text": "Video tải thẳng không cần R2 #titkul",
                        "media": [{"bucket": "social", "filename": "ready_720p.mp4"}],
                    },
                )
            )
            self.assertEqual(post_res.status_code, 201, post_res.text)
            pid = post_res.json()["id"]

            t_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "tiktok",
                        "social_account_id": tt_acc_id,
                        "platform_payload": {
                            "post_mode": "DIRECT_POST",
                            "privacy_level": "PUBLIC_TO_EVERYONE",
                            "caption": "Video tải thẳng không cần R2 #titkul",
                            "music_sound_id": "cml_clip_998877",
                            "is_aigc": True,
                            "video_cover_timestamp_ms": 500,
                        },
                    },
                )
            )
            self.assertEqual(t_res.status_code, 201, t_res.text)
            tid = t_res.json()["id"]

            pub_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{tid}/publish",
                    {"confirmed": True},
                )
            )
            self.assertEqual(pub_res.status_code, 202, pub_res.text)

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_path_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=SOCIAL_ALLOWED_MEDIA_BUCKETS,
                enable_lease_heartbeat=False,
            )
            outcomes = worker.run_once(max_jobs=5)
            self.assertEqual(len(outcomes), 1)
            self.assertEqual(outcomes[0]["state"], "succeeded")

            mock_r2_upload.assert_not_called()
            self.assertEqual(len(init_calls), 1)
            sent_body = init_calls[0][1]
            self.assertEqual(
                sent_body["source_info"],
                {
                    "source": "FILE_UPLOAD",
                    "video_size": valid_vid_size,
                    "chunk_size": valid_vid_size,
                    "total_chunk_count": 1,
                },
            )
            self.assertEqual(sent_body["post_info"]["music_sound_id"], "cml_clip_998877")
            self.assertTrue(sent_body["post_info"]["is_aigc"])
            self.assertEqual(sent_body["post_info"]["video_cover_timestamp_ms"], 500)
            self.assertEqual(len(put_calls), 1)
            self.assertEqual(put_calls[0]["slice_start"], 0)
            self.assertEqual(put_calls[0]["slice_length"], valid_vid_size)
            self.assertEqual(put_calls[0]["total_size"], valid_vid_size)

    def test_02_tiktok_image_reshape_modes_and_endpoint_preserve_originals(self) -> None:
        # 1. PNG -> JPG
        png_path = self.root / "product" / "alpha_banner.png"
        Image.new("RGBA", (640, 480), (40, 120, 220, 180)).save(png_path, format="PNG")
        png_orig_sha = hashlib.sha256(png_path.read_bytes()).hexdigest()

        res_png = reshape_image_for_tiktok(
            png_path,
            upload_root=self.root,
            bucket="product",
            filename="alpha_banner.png",
            mode="keep",
        )
        self.assertTrue(res_png.reshaped)
        self.assertEqual(res_png.bucket, "social")
        self.assertTrue(res_png.filename.startswith("ttimg_keep_"))
        self.assertTrue(res_png.filename.endswith(".jpg"))
        self.assertIsNotNone(SAFE_FILENAME_RE.fullmatch(res_png.filename))
        self.assertEqual((res_png.width, res_png.height), (640, 480))
        self.assertEqual(hashlib.sha256(png_path.read_bytes()).hexdigest(), png_orig_sha)

        # 2. Small image 200x200 -> padded blurred >= 360px
        tiny_path = self.root / "product" / "tiny200.jpg"
        Image.new("RGB", (200, 200), (200, 80, 50)).save(tiny_path, format="JPEG", quality=92)
        tiny_orig_sha = hashlib.sha256(tiny_path.read_bytes()).hexdigest()

        res_tiny = reshape_image_for_tiktok(
            tiny_path,
            upload_root=self.root,
            bucket="product",
            filename="tiny200.jpg",
            mode="keep",
        )
        self.assertTrue(res_tiny.reshaped)
        self.assertGreaterEqual(res_tiny.width, 360)
        self.assertGreaterEqual(res_tiny.height, 360)
        self.assertEqual((res_tiny.width, res_tiny.height), (360, 360))
        self.assertEqual(hashlib.sha256(tiny_path.read_bytes()).hexdigest(), tiny_orig_sha)

        # 3. Large image 4000x3000 -> downscaled into <= 1080x1920
        huge_path = self.root / "product" / "huge4k.jpg"
        Image.new("RGB", (4000, 3000), (30, 160, 90)).save(huge_path, format="JPEG", quality=85)
        huge_orig_sha = hashlib.sha256(huge_path.read_bytes()).hexdigest()

        res_huge = reshape_image_for_tiktok(
            huge_path,
            upload_root=self.root,
            bucket="product",
            filename="huge4k.jpg",
            mode="keep",
        )
        self.assertTrue(res_huge.reshaped)
        self.assertLessEqual(res_huge.width, 1080)
        self.assertLessEqual(res_huge.height, 1920)
        self.assertGreaterEqual(res_huge.width, 360)
        self.assertGreaterEqual(res_huge.height, 360)
        self.assertEqual((res_huge.width, res_huge.height), (1080, 810))
        self.assertEqual(hashlib.sha256(huge_path.read_bytes()).hexdigest(), huge_orig_sha)

        # 4. 9:16_pad_blur -> 1080x1920 & 3:4_pad_blur -> 1080x1440 (plus API endpoint check)
        res_916 = reshape_image_for_tiktok(
            huge_path,
            upload_root=self.root,
            bucket="product",
            filename="huge4k.jpg",
            mode="9:16_pad_blur",
        )
        self.assertTrue(res_916.reshaped)
        self.assertEqual((res_916.width, res_916.height), (1080, 1920))
        self.assertIsNotNone(SAFE_FILENAME_RE.fullmatch(res_916.filename))

        with _mariadb_m1_shadow_tables("img_ep") as (shadow_table_fn, _):
            app_inst, _ = _build_m1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            ep_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/tiktok/reshape-media",
                    {
                        "bucket": "product",
                        "filename": "huge4k.jpg",
                        "media_kind": "image",
                        "mode": "3:4_pad_blur",
                    },
                )
            )
            self.assertEqual(ep_res.status_code, 200, ep_res.text)
            body = ep_res.json()
            self.assertEqual(body["bucket"], "social")
            self.assertEqual((body["width"], body["height"]), (1080, 1440))
            self.assertEqual(body["media_kind"], "image")
            self.assertEqual(body["mime_type"], "image/jpeg")
            self.assertTrue(body["reshaped"])
            self.assertIsNone(body["duration_sec"])
            self.assertIsNotNone(SAFE_FILENAME_RE.fullmatch(body["filename"]))
            self.assertEqual(hashlib.sha256(huge_path.read_bytes()).hexdigest(), huge_orig_sha)

    def test_03_real_ffmpeg_video_reshape_autofix_and_9x16_vertical(self) -> None:
        small_vid = self.root / "product" / "tiny_320x240.mp4"
        landscape_vid = self.root / "product" / "screen_640x360.mp4"
        _generate_real_mp4(small_vid, width=320, height=240, duration_sec=1.0)
        _generate_real_mp4(landscape_vid, width=640, height=360, duration_sec=1.0)

        small_orig_sha = hashlib.sha256(small_vid.read_bytes()).hexdigest()
        land_orig_sha = hashlib.sha256(landscape_vid.read_bytes()).hexdigest()

        # Verify probe_video_file + validate_video_for_platform accepts <360px for TikTok pre-reshape
        meta_small = probe_video_file(small_vid)
        self.assertEqual((meta_small.width, meta_small.height), (320, 240))
        validate_video_for_platform(meta_small, "tiktok")

        # 1. Auto-fix < 360px in "keep" mode
        fixed_small = reshape_video_for_tiktok(
            small_vid,
            upload_root=self.root,
            bucket="product",
            filename="tiny_320x240.mp4",
            mode="keep",
        )
        self.assertTrue(fixed_small.reshaped)
        self.assertEqual(fixed_small.bucket, "social")
        self.assertIsNotNone(SAFE_FILENAME_RE.fullmatch(fixed_small.filename))
        probed_fixed = probe_video_file(fixed_small.path)
        self.assertGreaterEqual(probed_fixed.width, 360)
        self.assertGreaterEqual(probed_fixed.height, 360)
        self.assertEqual(probed_fixed.container, "mp4")
        self.assertEqual(probed_fixed.video_codec, "h264")
        self.assertEqual(hashlib.sha256(small_vid.read_bytes()).hexdigest(), small_orig_sha)

        # 2. Landscape 640x360 -> 9:16_pad_black 720x1280 via POST /api/admin/social/tiktok/reshape-media
        with _mariadb_m1_shadow_tables("vid_ep") as (shadow_table_fn, _):
            app_inst, _ = _build_m1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            ep_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/tiktok/reshape-media",
                    {
                        "bucket": "product",
                        "filename": "screen_640x360.mp4",
                        "media_kind": "video",
                        "mode": "9:16_pad_black",
                    },
                )
            )
            self.assertEqual(ep_res.status_code, 200, ep_res.text)
            vbody = ep_res.json()
            self.assertEqual(vbody["bucket"], "social")
            self.assertTrue(vbody["reshaped"])
            self.assertEqual((vbody["width"], vbody["height"]), (720, 1280))
            self.assertEqual(vbody["mime_type"], "video/mp4")
            self.assertIsNotNone(SAFE_FILENAME_RE.fullmatch(vbody["filename"]))

            out_vpath = self.root / "social" / vbody["filename"]
            probed_916 = probe_video_file(out_vpath)
            self.assertEqual((probed_916.width, probed_916.height), (720, 1280))
            self.assertEqual(probed_916.container, "mp4")
            self.assertEqual(probed_916.video_codec, "h264")
            self.assertEqual(hashlib.sha256(landscape_vid.read_bytes()).hexdigest(), land_orig_sha)

        # 3. Also verify 9:16_pad_blur produces valid 720x1280 H.264 MP4 without touching original
        blur_vid = reshape_video_for_tiktok(
            landscape_vid,
            upload_root=self.root,
            bucket="product",
            filename="screen_640x360.mp4",
            mode="9:16_pad_blur",
        )
        self.assertTrue(blur_vid.reshaped)
        probed_blur = probe_video_file(blur_vid.path)
        self.assertEqual((probed_blur.width, probed_blur.height), (720, 1280))
        self.assertEqual(probed_blur.container, "mp4")
        self.assertEqual(probed_blur.video_codec, "h264")
        self.assertEqual(hashlib.sha256(landscape_vid.read_bytes()).hexdigest(), land_orig_sha)

    def test_04_photo_carousel_4000_char_description_music_aigc_and_branded_privacy_guard(self) -> None:
        provider = TikTokProvider()
        acc = SocialAccount(
            id=7,
            platform="tiktok",
            external_account_id="tt_photo_01",
            display_name="TikTok Photo Test",
            granted_scopes=("user.info.basic", "video.publish", "video.upload"),
            access_token=SecretStr("tok_photo_secret_dummy"),
        )

        # 1. Branded content cannot use SELF_ONLY
        with patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)):
            with self.assertRaises(SocialAPIError) as ctx_brand:
                provider.validate_target_payload(
                    {
                        "post_mode": "DIRECT_POST",
                        "media_type": "PHOTO",
                        "privacy_level": "SELF_ONLY",
                        "brand_content_toggle": True,
                        "media_urls": ["https://cdn.titkul.test/upload/social/p1.jpg"],
                    },
                    post_title="Tiêu đề",
                    post_body="Nội dung",
                    media=[],
                    account=acc,
                )
            self.assertEqual(ctx_brand.exception.code, "tiktok_branded_content_cannot_be_private")

        # 2. 35 photos allowed with 4000-char description, 90-char title, auto_add_music, photo_cover_index, is_aigc, brand_content_toggle
        urls_35 = [f"https://cdn.titkul.test/upload/social/p_{i:02d}.jpg" for i in range(35)]
        title_90 = "T" * 90
        desc_4000 = "D" * 4000
        captured_init: list[dict[str, Any]] = []

        def _fake_tt_photo_http(url: str, **kwargs: Any) -> SocialHTTPResponse:
            if url.endswith("/v2/post/creator_info/query/"):
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]},
                        "error": {"code": "ok"},
                    },
                )
            if url.endswith("/v2/post/publish/content/init/"):
                captured_init.append(kwargs.get("json_body") or {})
                return SocialHTTPResponse(
                    200,
                    {},
                    {"data": {"publish_id": "p_pub_35_001"}, "error": {"code": "ok"}},
                )
            raise AssertionError(f"Unexpected URL: {url}")

        with (
            patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)),
            patch("social_providers.tiktok.env_bool", side_effect=lambda k, d=False: True if k == "TIKTOK_APP_AUDIT_APPROVED" else d),
            patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_tt_photo_http),
        ):
            cleaned = provider.validate_target_payload(
                {
                    "post_mode": "DIRECT_POST",
                    "media_type": "PHOTO",
                    "privacy_level": "PUBLIC_TO_EVERYONE",
                    "title": title_90,
                    "description": desc_4000,
                    "auto_add_music": False,
                    "music_sound_id": "cml_photo_track_77",
                    "photo_cover_index": 12,
                    "is_aigc": True,
                    "brand_content_toggle": True,
                    "brand_organic_toggle": False,
                    "reshape_image_mode": "9:16_pad_blur",
                    "media_urls": urls_35,
                },
                post_title="Fallback",
                post_body="Fallback",
                media=[],
                account=acc,
            )
            res = provider.publish(
                acc,
                PublishPayload(
                    body_text="Fallback",
                    title="Fallback",
                    media=(),
                    platform_options=cleaned,
                ),
                "idem_photo_35",
            )
            self.assertEqual(res.status, "publishing")
            self.assertEqual(res.provider_publish_id, "p_pub_35_001")

        self.assertEqual(len(captured_init), 1)
        sent = captured_init[0]
        self.assertEqual(sent["media_type"], "PHOTO")
        self.assertEqual(sent["post_mode"], "DIRECT_POST")
        self.assertEqual(sent["source_info"]["source"], "PULL_FROM_URL")
        self.assertEqual(len(sent["source_info"]["photo_images"]), 35)
        self.assertEqual(sent["source_info"]["photo_cover_index"], 12)
        self.assertEqual(len(sent["post_info"]["title"]), 90)
        self.assertEqual(len(sent["post_info"]["description"]), 4000)
        self.assertEqual(sent["post_info"]["description"], desc_4000)
        self.assertFalse(sent["post_info"]["auto_add_music"])
        self.assertEqual(sent["post_info"]["music_sound_id"], "cml_photo_track_77")
        self.assertTrue(sent["post_info"]["is_aigc"])
        self.assertTrue(sent["post_info"]["brand_content_toggle"])

    def test_05_commercial_music_endpoint_success_caching_and_scope_unauthorized_graceful_200(self) -> None:
        oauth_calls = 0
        cml_calls = 0

        def _fake_cml_ok(url: str, **kwargs: Any) -> SocialHTTPResponse:
            nonlocal oauth_calls, cml_calls
            if url.endswith("/v2/oauth/token/"):
                oauth_calls += 1
                self.assertEqual((kwargs.get("form_body") or {}).get("grant_type"), "client_credentials")
                return SocialHTTPResponse(
                    200,
                    {},
                    {"access_token": "client_cred_tok_abc", "expires_in": 7200},
                )
            if "/v2/discovery/cml/trending_list/" in url:
                cml_calls += 1
                self.assertIn("country_code=VN", url)
                self.assertIn("date_range=7DAY", url)
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "data": {
                            "trending_list": [
                                {
                                    "commercial_music_name": "Sunny Saigon",
                                    "artist": "V-Beat Studio",
                                    "duration": 45,
                                    "thumbnail_url": "https://p16-sg.tiktokcdn.com/cover1.jpg",
                                    "trending_song_clip": {
                                        "song_clip_id": "739911223344",
                                        "duration": 30,
                                        "preview_url": "https://sf16-sg.tiktokcdn.com/preview1.mp3",
                                    },
                                }
                            ]
                        },
                        "error": {"code": "ok"},
                    },
                )
            raise AssertionError(f"Unexpected URL: {url}")

        with (
            _mariadb_m1_shadow_tables("cml") as (shadow_table_fn, _),
            patch("social_providers.tiktok.TikTokProvider._credentials", return_value=("ck_live", "cs_live")),
        ):
            app_inst, _ = _build_m1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)

            with patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_cml_ok):
                r1 = asyncio.run(
                    _req(app_inst, "GET", "/api/admin/social/tiktok/commercial-music?region_code=VN&time_window=7")
                )
                r2 = asyncio.run(
                    _req(app_inst, "GET", "/api/admin/social/tiktok/commercial-music?region_code=VN&time_window=7")
                )

            self.assertEqual(r1.status_code, 200, r1.text)
            self.assertEqual(r2.status_code, 200, r2.text)
            # Client token was cached in RAM -> only 1 OAuth call across 2 CML calls!
            self.assertEqual(oauth_calls, 1)
            self.assertEqual(cml_calls, 2)

            payload_ok = r1.json()
            self.assertTrue(payload_ok["available"])
            self.assertEqual(len(payload_ok["items"]), 1)
            self.assertEqual(
                payload_ok["items"][0],
                {
                    "song_clip_id": "739911223344",
                    "title": "Sunny Saigon",
                    "artist": "V-Beat Studio",
                    "duration_sec": 30,
                    "preview_url": "https://sf16-sg.tiktokcdn.com/preview1.mp3",
                    "cover_url": "https://p16-sg.tiktokcdn.com/cover1.jpg",
                },
            )

            # Now simulate TikTok returning HTTP 403 scope_not_authorized -> MUST return HTTP 200 available=False!
            def _fake_cml_forbidden(url: str, **kwargs: Any) -> SocialHTTPResponse:
                if "/v2/discovery/cml/trending_list/" in url:
                    return SocialHTTPResponse(
                        403,
                        {},
                        {
                            "error": {
                                "code": "scope_not_authorized",
                                "message": "The app does not have discovery.cml.read permission.",
                            }
                        },
                    )
                raise AssertionError(f"Unexpected URL: {url}")

            with patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_cml_forbidden):
                r_unauth = asyncio.run(
                    _req(app_inst, "GET", "/api/admin/social/tiktok/commercial-music?region_code=VN&time_window=7")
                )

            self.assertEqual(r_unauth.status_code, 200, r_unauth.text)
            body_unauth = r_unauth.json()
            self.assertFalse(body_unauth["available"])
            self.assertEqual(body_unauth["reason_code"], "cml_scope_not_authorized")
            self.assertIn("discovery.cml.read", body_unauth["message"])
            self.assertEqual(body_unauth["items"], [])

    def test_06_e2e_15_photo_post_tiktok_publish_and_10_item_isolation_on_other_channels(self) -> None:
        # Generate 15 real valid JPEG images on disk (400x400, within 360..1080x1920)
        media_15: list[dict[str, str]] = []
        for idx in range(15):
            fname = f"slide_{idx:02d}.jpg"
            fpath = self.root / "social" / fname
            Image.new("RGB", (400, 400), (20 + idx * 10, 90, 180)).save(fpath, format="JPEG", quality=90)
            media_15.append({"bucket": "social", "filename": fname})

        def _seed_other_account(shadow_map: dict[str, str], platform: str, ext_id: str, scopes: list[str]) -> int:
            now = utc_now()
            ct, kv = encrypt_social_secret(
                f"tok_{platform}_{secrets.token_hex(6)}",
                aad_context=f"social_account:{platform}:{ext_id}:access_token",
            )
            caps_json = json.dumps({"page_tasks": ["CREATE_CONTENT"]} if platform == "facebook_page" else {})
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_accounts']}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, `connected_by_admin_id`, "
                    "`created_at`, `updated_at`, `is_active`) "
                    "VALUES (%s, %s, %s, 'connected', %s, %s, %s, %s, 1, %s, %s, 1)",
                    (platform, ext_id, f"{platform} test", json.dumps(scopes), ct, kv, caps_json, now, now),
                )
                aid = int(cur.lastrowid)
                conn.commit()
            return aid

        captured_tt_photo_init: list[dict[str, Any]] = []

        def _fake_tt_15_http(url: str, **kwargs: Any) -> SocialHTTPResponse:
            if url.endswith("/v2/post/creator_info/query/"):
                return SocialHTTPResponse(
                    200,
                    {},
                    {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]}, "error": {"code": "ok"}},
                )
            if url.endswith("/v2/post/publish/content/init/"):
                captured_tt_photo_init.append(kwargs.get("json_body") or {})
                return SocialHTTPResponse(
                    200,
                    {},
                    {"data": {"publish_id": "pub_15_slides_ok"}, "error": {"code": "ok"}},
                )
            raise AssertionError(f"Unexpected HTTP URL: {url}")

        with (
            _mariadb_m1_shadow_tables("iso15") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_publishing.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)),
            patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)),
            patch(
                "social_publishing.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/upload/{b}/{f}",
            ),
            patch(
                "social_worker.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/upload/{b}/{f}",
            ),
            patch(
                "social_providers.tiktok.build_public_media_url",
                side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/upload/{b}/{f}",
            ),
            patch("social_worker.upload_media_to_r2", return_value=True) as mock_r2,
            patch("social_providers.tiktok.env_bool", side_effect=lambda k, d=False: True if k == "TIKTOK_APP_AUDIT_APPROVED" else d),
            patch("social_publishing.env_bool", side_effect=lambda k, d=False: True if k == "TIKTOK_APP_AUDIT_APPROVED" else d),
            patch("social_providers.tiktok.TikTokProvider._credentials", return_value=("ck", "cs")),
            patch("social_providers.zalo_oa.ZaloOAProvider._credentials", return_value=("za", "zs")),
            patch("social_providers.facebook_page.FacebookPageProvider._credentials", return_value=("fa", "fs")),
            patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_tt_15_http),
        ):
            app_inst, safe_path_fn = _build_m1_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            tt_acc = self._seed_tiktok_account(shadow_map, external_id="tt_15p")
            zoa_acc = _seed_other_account(shadow_map, "zalo_oa", "oa_15p", ["oa.article.manage"])
            fb_acc = _seed_other_account(
                shadow_map,
                "facebook_page",
                "123456789012",
                ["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
            )

            # 1. POST /api/admin/social/posts with 15 real images -> 201 Created!
            create_15 = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bộ ảnh trượt TikTok 15 tấm",
                        "body_text": "Khám phá 15 góc nhìn sản phẩm mới!",
                        "media": media_15,
                    },
                )
            )
            self.assertEqual(create_15.status_code, 201, create_15.text)
            pid_15 = create_15.json()["id"]
            self.assertEqual(len(create_15.json()["media"]), 15)

            # 2. Attach TikTok target inheriting all 15 photos -> 201 Created!
            tt_target_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "tiktok",
                        "social_account_id": tt_acc,
                        "platform_payload": {
                            "post_mode": "DIRECT_POST",
                            "privacy_level": "PUBLIC_TO_EVERYONE",
                            "title": "15 tấm chuẩn TikTok",
                            "description": "Mô tả chi tiết bộ 15 ảnh trượt",
                            "photo_cover_index": 14,
                        },
                    },
                )
            )
            self.assertEqual(tt_target_res.status_code, 201, tt_target_res.text)
            tt_tid = tt_target_res.json()["id"]

            # 3. Attempting to attach zalo_oa, facebook_page, or zalo_personal WITHOUT <= 10 override -> ALL 422!
            zoa_reject = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "OA", "description": "Tóm tắt OA"},
                    },
                )
            )
            self.assertEqual(zoa_reject.status_code, 422, zoa_reject.text)

            fb_reject = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {"message": "FB kế thừa 15 ảnh phải bị chặn"},
                    },
                )
            )
            self.assertEqual(fb_reject.status_code, 422, fb_reject.text)

            zp_reject = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "zalo_personal",
                        "social_account_id": 0,
                        "platform_payload": {"caption": "Zalo cá nhân kế thừa 15 ảnh phải bị chặn"},
                    },
                )
            )
            self.assertEqual(zp_reject.status_code, 422, zp_reject.text)

            # 4. Attaching facebook_page WITH explicit 4-image platform_payload.media -> 201 Created!
            fb_override_ok = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {
                            "message": "FB chọn riêng 4 ảnh tiêu biểu",
                            "media": media_15[:4],
                        },
                    },
                )
            )
            self.assertEqual(fb_override_ok.status_code, 201, fb_override_ok.text)
            self.assertEqual(len(fb_override_ok.json()["platform_payload"]["media"]), 4)

            # 4b. BUG-M1-04 regression: attach zalo_personal with 4-image override, then PATCH /posts/{id} -> 200 OK!
            zp_override_ok = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_15}/targets",
                    {
                        "platform": "zalo_personal",
                        "social_account_id": 0,
                        "platform_payload": {
                            "caption": "Zalo QR chọn riêng 4 ảnh",
                            "media": media_15[:4],
                        },
                    },
                )
            )
            self.assertEqual(zp_override_ok.status_code, 201, zp_override_ok.text)
            patch_with_zp_override = asyncio.run(
                _req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{pid_15}",
                    {"body_text": "Khám phá 15 góc nhìn sản phẩm mới (đã cập nhật)!"},
                )
            )
            self.assertEqual(patch_with_zp_override.status_code, 200, patch_with_zp_override.text)

            # 5. Publish TikTok target and run SocialWorker -> all 15 photos uploaded to R2 and sent to TikTok!
            pub_tt = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{tt_tid}/publish", {"confirmed": True})
            )
            self.assertEqual(pub_tt.status_code, 202, pub_tt.text)

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_path_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=SOCIAL_ALLOWED_MEDIA_BUCKETS,
                enable_lease_heartbeat=False,
            )
            outcomes = worker.run_once(max_jobs=5)
            self.assertEqual(len(outcomes), 1)
            self.assertEqual(outcomes[0]["state"], "succeeded")
            self.assertEqual(mock_r2.call_count, 15)
            self.assertEqual(len(captured_tt_photo_init), 1)
            self.assertEqual(len(captured_tt_photo_init[0]["source_info"]["photo_images"]), 15)
            self.assertEqual(captured_tt_photo_init[0]["source_info"]["photo_cover_index"], 14)

            # 6. Create a 4-image post, attach zalo_oa (inheriting post.media), then PATCH /posts/{id} to 15 images -> 422!
            post_4 = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bài 4 ảnh gắn OA",
                        "body_text": "Nội dung bài 4 ảnh",
                        "media": media_15[:4],
                    },
                )
            )
            self.assertEqual(post_4.status_code, 201, post_4.text)
            pid_4 = post_4.json()["id"]

            zoa_ok = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid_4}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Bài 4 ảnh", "description": "Tóm tắt"},
                    },
                )
            )
            self.assertEqual(zoa_ok.status_code, 201, zoa_ok.text)

            patch_to_15 = asyncio.run(
                _req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/posts/{pid_4}",
                    {"media": media_15},
                )
            )
            self.assertEqual(patch_to_15.status_code, 422, patch_to_15.text)
            self.assertEqual(patch_to_15.json()["code"], "invalid_media")


if __name__ == "__main__":
    unittest.main()
