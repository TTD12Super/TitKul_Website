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
from social_publishing import create_social_publishing_router, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_worker import SocialWorker
from tests.test_video_multipart import build_valid_test_mp4


def _make_png(rgb: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (640, 360), rgb).save(buf, format="PNG")
    return buf.getvalue()


def _make_valid_mp4(duration_sec: int = 5, width: int = 1280, height: int = 720) -> bytes:
    _ = duration_sec
    return build_valid_test_mp4(width=width, height=height)


@contextlib.contextmanager
def _mariadb_edge_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__edge_{tag_prefix}_{secrets.token_hex(3)}"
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


def _build_edge_test_app(*, table_name_fn: Any, upload_root: Path) -> tuple[FastAPI, Any]:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "admin_edge", "role": 3}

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


async def _req(app: FastAPI, method: str, url: str, json_body: Any | None = None, headers: dict[str, str] | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body, headers=headers)


class SocialRareEdgeCasesTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "social").mkdir(parents=True, exist_ok=True)
        (self.root / "social" / "img1.png").write_bytes(_make_png((20, 120, 220)))
        (self.root / "social" / "img2.png").write_bytes(_make_png((220, 80, 40)))
        (self.root / "social" / "cover16x9.png").write_bytes(_make_png((40, 180, 90)))
        (self.root / "social" / "clip1.mp4").write_bytes(_make_valid_mp4(6, 1280, 720))
        (self.root / "social" / "clip2.mp4").write_bytes(_make_valid_mp4(8, 1280, 720))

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
    ) -> int:
        now = utc_now()
        at_ct, kv = encrypt_social_secret(
            f"tok_{platform}_{external_id}",
            aad_context=f"social_account:{platform}:{external_id}:access_token",
        )
        rt_ct, _ = encrypt_social_secret(
            f"ref_{platform}_{external_id}",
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
                    f"Edge {platform}",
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

    def test_01_delete_published_target_no_attribute_error_and_optimistic_version_guard(self) -> None:
        with (
            _mariadb_edge_shadow_tables("del_ver") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_providers.zalo_oa.ZaloOAProvider._credentials", return_value=("app_id", "app_secret")),
        ):
            app_inst, _ = _build_edge_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_del_1", scopes=["oa.article.manage"])

            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {"title": "Bài xóa thử", "body_text": "Nội dung bài xóa thử", "media": [{"bucket": "social", "filename": "img1.png"}]},
                )
            ).json()
            t_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post['id']}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Bài xóa thử", "description": "Tóm tắt", "body_text": "Nội dung"},
                    },
                )
            ).json()
            tid = t_res["id"]

            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='art_del_99', target_version=3 WHERE id=%s",
                    (tid,),
                )
                conn.commit()

            # 1. Stale expected_target_version=1 must return 409 target_version_conflict
            stale_del = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{tid}/delete", {"confirmed": True, "expected_target_version": 1})
            )
            self.assertEqual(stale_del.status_code, 409)
            self.assertEqual(stale_del.json()["code"], "target_version_conflict")

            # 2. Normal delete without expected_target_version (exact payload sent by UI) must return 202 queued, NOT 500!
            ok_del = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{tid}/delete", {"confirmed": True})
            )
            self.assertEqual(ok_del.status_code, 202, ok_del.text)
            self.assertEqual(ok_del.json()["state"], "queued")

    def test_02_edit_published_video_posts_on_facebook_and_zalo_oa_with_video_cover(self) -> None:
        with (
            _mariadb_edge_shadow_tables("vid_edit") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_worker.upload_media_to_r2"),
            patch("social_worker.build_public_media_url", side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}"),
            patch("social_providers.zalo_oa.build_public_media_url", side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}"),
            patch("social_providers.zalo_oa.ZaloOAProvider._credentials", return_value=("app_id", "app_secret")),
            patch("social_providers.facebook_page.FacebookPageProvider._credentials", return_value=("fb_id", "fb_sec")),
        ):
            app_inst, safe_fn = _build_edge_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_ve_1", scopes=["oa.article.manage"])
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="9988776655",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )

            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Video gốc",
                        "body_text": "Mô tả video gốc",
                        "media": [
                            {"bucket": "social", "filename": "clip1.mp4"},
                            {"bucket": "social", "filename": "cover16x9.png", "role": "video_cover"},
                        ],
                    },
                )
            ).json()
            pid = post["id"]

            fb_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {"platform": "facebook_page", "social_account_id": fb_acc, "platform_payload": {"message": "Mô tả video gốc"}},
                )
            ).json()
            zoa_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Video gốc", "description": "Tóm tắt video gốc", "body_text": "Mô tả video gốc"},
                    },
                )
            ).json()

            with sota_app.connection() as conn, conn.cursor() as cur:
                # Facebook Video node has numeric video_id without underscore!
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='777888999111' WHERE id=%s",
                    (fb_t["id"],),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='zoa_vid_art_1' WHERE id=%s",
                    (zoa_t["id"],),
                )
                conn.commit()

            # A. Edit Facebook published video post text -> must NOT fail with 422 mixed_image_and_video_forbidden!
            fb_edit_q = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{fb_t['id']}/edit",
                    {"confirmed": True, "platform_payload": {"message": "Mô tả video FB mới cập nhật", "title": "Tiêu đề video FB mới"}},
                )
            )
            self.assertEqual(fb_edit_q.status_code, 202, fb_edit_q.text)

            # B. Attempting to swap the video file on published Zalo OA video post must return 409 zalo_published_video_swap_unsupported
            zoa_swap_vid = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{zoa_t['id']}/edit",
                    {
                        "confirmed": True,
                        "platform_payload": {
                            "title": "Đổi video",
                            "description": "Tóm tắt",
                            "body_text": "Mô tả",
                            "media": [
                                {"bucket": "social", "filename": "clip2.mp4"},
                                {"bucket": "social", "filename": "cover16x9.png", "role": "video_cover"},
                            ],
                        },
                    },
                )
            )
            self.assertEqual(zoa_swap_vid.status_code, 409)
            self.assertEqual(zoa_swap_vid.json()["code"], "zalo_published_video_swap_unsupported")

            # C. Editing title, summary, status='hide', and 16:9 cover on published Zalo OA video post must succeed!
            zoa_edit_q = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{zoa_t['id']}/edit",
                    {
                        "confirmed": True,
                        "platform_payload": {
                            "title": "Video OA đã sửa",
                            "description": "Tóm tắt video OA mới",
                            "body_text": "Mô tả video OA mới",
                            "status": "hide",
                            "media": [
                                {"bucket": "social", "filename": "clip1.mp4"},
                                {"bucket": "social", "filename": "img2.png", "role": "video_cover"},
                            ],
                        },
                    },
                )
            )
            self.assertEqual(zoa_edit_q.status_code, 202, zoa_edit_q.text)

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="w-edge-vid",
            )

            fb_captured_forms: list[dict[str, Any]] = []
            zoa_captured_json: list[dict[str, Any]] = []

            def _mock_fb_http(url: str, *, method: str = "GET", form_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                fb_captured_forms.append(dict(form_body or {}))
                return SocialHTTPResponse(status_code=200, data={"success": True}, headers={})

            def _mock_zoa_http(url: str, *, method: str = "GET", json_body: Any = None, **kwargs: Any) -> SocialHTTPResponse:
                if "article/getdetail" in url:
                    return SocialHTTPResponse(
                        status_code=200,
                        data={"error": 0, "data": {"id": "zoa_vid_art_1", "type": "video", "video_id": "remote_zvid_888"}},
                        headers={},
                    )
                if "article/update" in url:
                    zoa_captured_json.append(dict(json_body or {}))
                    return SocialHTTPResponse(status_code=200, data={"error": 0, "message": "Success"}, headers={})
                raise AssertionError(f"Unexpected Zalo URL: {url}")

            with (
                patch("social_providers.facebook_page.safe_provider_json_request", side_effect=_mock_fb_http),
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=_mock_zoa_http),
            ):
                worker.run_once(max_jobs=5)

            # Facebook Video node received `description` + `title` (NOT `message`!)
            self.assertEqual(len(fb_captured_forms), 1)
            self.assertIn("description", fb_captured_forms[0])
            self.assertNotIn("message", fb_captured_forms[0])
            self.assertEqual(fb_captured_forms[0]["description"], "Mô tả video FB mới cập nhật")
            self.assertEqual(fb_captured_forms[0]["title"], "Tiêu đề video FB mới")

            # Zalo OA Video article received `type="video"`, `video_id="remote_zvid_888"`, `status="hide"`, and updated `avatar`
            self.assertEqual(len(zoa_captured_json), 1)
            self.assertEqual(zoa_captured_json[0]["type"], "video")
            self.assertEqual(zoa_captured_json[0]["video_id"], "remote_zvid_888")
            self.assertEqual(zoa_captured_json[0]["status"], "hide")
            self.assertIn("avatar", zoa_captured_json[0])

    def test_03_locked_parent_sibling_facebook_media_override_and_selective_reschedule(self) -> None:
        with (
            _mariadb_edge_shadow_tables("sel_sched") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_providers.zalo_oa.ZaloOAProvider._credentials", return_value=("app_id", "app_secret")),
            patch("social_providers.facebook_page.FacebookPageProvider._credentials", return_value=("fb_id", "fb_sec")),
            patch("social_providers.tiktok.TikTokProvider._credentials", return_value=("tt_k", "tt_s")),
        ):
            app_inst, _ = _build_edge_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_ss_1", scopes=["oa.article.manage"])
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="1231231234",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            tt_acc = self._seed_account(
                shadow_map,
                platform="tiktok",
                external_id="tt_open_1",
                scopes=["user.info.basic", "video.upload"],
            )

            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {"title": "Bài đa kênh", "body_text": "Nội dung đa kênh", "media": [{"bucket": "social", "filename": "img1.png"}]},
                )
            ).json()
            pid = post["id"]

            zoa_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {"platform": "zalo_oa", "social_account_id": zoa_acc, "platform_payload": {"title": "Bài đa kênh", "description": "Tóm tắt"}},
                )
            ).json()
            fb_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {"platform": "facebook_page", "social_account_id": fb_acc, "platform_payload": {"message": "Nội dung FB"}},
                )
            ).json()
            # Unbound/unverified TikTok draft on the same post (would fail if accidentally scheduled!)
            tt_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {"platform": "tiktok", "social_account_id": 0, "platform_payload": {"post_mode": "MEDIA_UPLOAD", "caption": "TT"}},
                )
            ).json()

            # Simulate Zalo OA already published -> post is partial & locked!
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(f"UPDATE `{shadow_map['social_posts']}` SET state='partial' WHERE id=%s", (pid,))
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='oa_done_1' WHERE id=%s",
                    (zoa_t["id"],),
                )
                cur.execute(f"UPDATE `{shadow_map['social_post_targets']}` SET state='failed' WHERE id=%s", (fb_t["id"],))
                conn.commit()

            # 1. Sibling Facebook target overrides its media to clip1.mp4 via PATCH /targets/{id} while parent is locked!
            patch_fb = asyncio.run(
                _req(
                    app_inst,
                    "PATCH",
                    f"/api/admin/social/targets/{fb_t['id']}",
                    {
                        "platform_payload": {
                            "message": "FB đổi sang video riêng",
                            "media": [{"bucket": "social", "filename": "clip1.mp4"}],
                        }
                    },
                )
            )
            self.assertEqual(patch_fb.status_code, 200, patch_fb.text)
            self.assertEqual(patch_fb.json()["platform_payload"]["media"][0]["filename"], "clip1.mp4")

            # 2. Selective schedule ONLY Facebook (`target_ids=[fb_t["id"]]`) -> must NOT touch TikTok and must keep parent `partially_published`!
            future_iso = (utc_now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            sched_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/schedule",
                    {"scheduled_at": future_iso, "confirmed": True, "target_ids": [fb_t["id"]]},
                )
            )
            self.assertEqual(sched_res.status_code, 202, sched_res.text)
            self.assertEqual(len(sched_res.json()["jobs"]), 1)
            self.assertEqual(sched_res.json()["jobs"][0]["target_id"], fb_t["id"])

            fresh_post = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{pid}")).json()
            self.assertEqual(fresh_post["state"], "partial")
            tt_after = next(t for t in fresh_post["targets"] if t["id"] == tt_t["id"])
            self.assertEqual(tt_after["state"], "draft")

    def test_04_multi_channel_video_with_video_cover_accepted_by_tiktok_and_retry_uncertain_guard(self) -> None:
        with (
            _mariadb_edge_shadow_tables("tt_unc") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
            patch("social_publishing.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)),
            patch("social_providers.tiktok.get_verified_tiktok_prefixes", return_value=("https://cdn.titkul.test/",)),
            patch("social_providers.tiktok.build_public_media_url", side_effect=lambda b, f, **kw: f"https://cdn.titkul.test/{b}/{f}"),
            patch("social_providers.tiktok.TikTokProvider._credentials", return_value=("tt_k", "tt_s")),
            patch("social_providers.zalo_oa.ZaloOAProvider._credentials", return_value=("app_id", "app_secret")),
        ):
            app_inst, _ = _build_edge_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            tt_acc = self._seed_account(
                shadow_map,
                platform="tiktok",
                external_id="tt_vc_1",
                scopes=["user.info.basic", "video.upload"],
            )
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_unc_1", scopes=["oa.article.manage"])

            # 1. Multi-channel post with clip1.mp4 + cover16x9.png (role=video_cover) must be accepted by TikTok target!
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Video 4 kênh",
                        "body_text": "Nội dung video 4 kênh 🔥🚀",
                        "media": [
                            {"bucket": "social", "filename": "clip1.mp4"},
                            {"bucket": "social", "filename": "cover16x9.png", "role": "video_cover"},
                        ],
                    },
                )
            ).json()
            pid = post["id"]

            tt_res = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "tiktok",
                        "social_account_id": tt_acc,
                        "platform_payload": {"post_mode": "MEDIA_UPLOAD", "caption": "Video TikTok kèm video_cover"},
                    },
                )
            )
            self.assertEqual(tt_res.status_code, 201, tt_res.text)

            zoa_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Video 4 kênh", "description": "Tóm tắt", "body_text": "Nội dung"},
                    },
                )
            ).json()
            zoa_tid = zoa_t["id"]

            # 2. Simulate uncertain outcome (`publish_outcome_uncertain` + `zalo_vid_ready:vid_555`) -> blind retry blocked with 409!
            now_dt = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='failed', "
                    "provider_publish_id='zalo_vid_ready:vid_555', last_error_code='publish_outcome_uncertain', "
                    "last_attempt_at=%s WHERE id=%s",
                    (now_dt, zoa_tid),
                )
                conn.commit()

            blind_retry = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{zoa_tid}/retry", {"confirmed": True})
            )
            self.assertEqual(blind_retry.status_code, 409)
            self.assertEqual(blind_retry.json()["code"], "publish_outcome_uncertain_sync_first")

            # 3. Simulate transient 503 after video upload (`last_error_code='zalo_http_503'`, `provider_publish_id='zalo_vid_ready:vid_555'`)
            #    Retry MUST preserve `provider_publish_id='zalo_vid_ready:vid_555'` so worker does NOT re-upload the video!
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET last_error_code='zalo_http_503' WHERE id=%s",
                    (zoa_tid,),
                )
                conn.commit()

            smart_retry = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{zoa_tid}/retry", {"confirmed": True})
            )
            self.assertEqual(smart_retry.status_code, 202, smart_retry.text)
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"SELECT provider_publish_id, state FROM `{shadow_map['social_post_targets']}` WHERE id=%s",
                    (zoa_tid,),
                )
                tr_after = cur.fetchone()
            self.assertEqual(tr_after["state"], "queued")
            self.assertEqual(tr_after["provider_publish_id"], "zalo_vid_ready:vid_555")

    def test_05_unicode_4byte_emoji_and_xss_payload_escaping_on_qr_share_page(self) -> None:
        with _mariadb_edge_shadow_tables("xss_qr") as (shadow_table_fn, _):
            app_inst, _ = _build_edge_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            xss_body = 'Khuyến mãi 🔥🚀👨‍👩‍👧‍👦 <script>alert("XSS")</script> & "Titkul" \'2027\''
            xss_cap = '<img src=x onerror=alert(1)> Ảnh số 1 🎯'
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": '<svg onload=alert(9)> Tiêu đề 🚀',
                        "body_text": xss_body,
                        "media": [{"bucket": "social", "filename": "img1.png", "caption": xss_cap}],
                    },
                )
            ).json()
            t_zp = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post['id']}/targets",
                    {"platform": "zalo_personal", "platform_payload": {"caption": xss_body}},
                )
            ).json()
            pkg = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{t_zp['id']}/share-package",
                    {"ttl_hours": 24, "allow_mobile_confirm": True},
                )
            ).json()

            share_path = "/api/social/share/" + pkg["share_url"].split("/api/social/share/", 1)[1]
            html_res = asyncio.run(
                _req(app_inst, "GET", share_path, headers={"Accept": "text/html"})
            )
            self.assertEqual(html_res.status_code, 200)
            html_body = html_res.text
            self.assertNotIn('<script>alert("XSS")</script>', html_body)
            self.assertNotIn("<img src=x onerror=alert(1)>", html_body)
            self.assertNotIn("<svg onload=alert(9)>", html_body)
            self.assertIn("🔥🚀👨‍👩‍👧‍👦", html_body)


if __name__ == "__main__":
    unittest.main()
