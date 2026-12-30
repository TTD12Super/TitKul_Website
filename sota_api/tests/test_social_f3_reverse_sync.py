from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta
import io
import json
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


def _make_png(rgb: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (640, 360), rgb).save(buf, format="PNG")
    return buf.getvalue()


@contextlib.contextmanager
def _mariadb_f3_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__f3_{tag_prefix}_{secrets.token_hex(3)}"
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


def _build_f3_test_app(*, table_name_fn: Any, upload_root: Path) -> tuple[FastAPI, Any]:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "f3_tester", "role": 3}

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


async def _req(app: FastAPI, method: str, url: str, json_body: Any | None = None) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body)


class SocialF3ReverseSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "social").mkdir(parents=True, exist_ok=True)
        self.photo_a_bytes = _make_png((30, 120, 210))
        self.photo_b_remote_bytes = _make_png((210, 90, 30))
        (self.root / "social" / "photo_a.png").write_bytes(self.photo_a_bytes)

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

    def test_01_f3_acceptance_oa_mutates_to_b_while_fb_stays_a_double_sync_idempotent_and_remote_delete_5_6(self) -> None:
        with (
            _mariadb_f3_shadow_tables("acc_f3") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://cdn.titkul.test"),
        ):
            app_inst, safe_fn = _build_f3_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            zoa_acc = self._seed_account(shadow_map, platform="zalo_oa", external_id="oa_f3_1", scopes=["oa.article.manage"])
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="1122334455",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )

            # 1. Create shared Post A on both Zalo OA and Facebook Fanpage
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Tiêu đề A dùng chung",
                        "body_text": "Nội dung A gốc dùng chung OA và Facebook",
                        "media": [{"bucket": "social", "filename": "photo_a.png", "caption": "Chú thích A"}],
                    },
                )
            ).json()
            pid = post["id"]

            zoa_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {
                            "title": "Tiêu đề A dùng chung",
                            "description": "Tóm tắt A ban đầu",
                            "body_text": "Nội dung A gốc dùng chung OA và Facebook",
                            "status": "show",
                        },
                    },
                )
            ).json()
            fb_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {
                            "message": "Nội dung A gốc dùng chung OA và Facebook",
                            "published": True,
                        },
                    },
                )
            ).json()

            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(f"UPDATE `{shadow_map['social_posts']}` SET state='published' WHERE id=%s", (pid,))
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='zoa_art_101', published_at=%s WHERE id=%s",
                    (now, zoa_t["id"]),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='1122334455_202', published_at=%s WHERE id=%s",
                    (now, fb_t["id"]),
                )
                conn.commit()

            # 2. Remotely edit OA to B: new title, new body B, replaced cover+body image, cleared summary `""`, hidden `status="hide"`!
            def mock_zalo_detail_b(url: str, **kwargs: Any) -> SocialHTTPResponse:
                self.assertEqual(kwargs.get("method", "GET").upper(), "GET")
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "error": 0,
                        "data": {
                            "id": "zoa_art_101",
                            "type": "normal",
                            "title": "Tiêu đề B trên Zalo OA",
                            "description": "",
                            "status": "hide",
                            "comment": "hide",
                            "link": "https://oa.zalo.me/zoa_art_101",
                            "cover": {"cover_type": "photo", "photo_url": "https://remote.zdn.test/new_photo_b.png"},
                            "body": [
                                {"type": "text", "content": "Nội dung B đã sửa trực tiếp trên Zalo OA"},
                                {"type": "image", "url": "https://remote.zdn.test/new_photo_b.png", "caption": "Chú thích ảnh B mới"},
                            ],
                        },
                    },
                )

            with (
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=mock_zalo_detail_b),
                patch("social_publishing.safe_download_public_image_bytes", return_value=(self.photo_b_remote_bytes, ".png")),
            ):
                r_sync1 = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{zoa_t['id']}/sync-status", {"expected_target_version": 1}))
                self.assertEqual(r_sync1.status_code, 200)
                s1 = r_sync1.json()
                self.assertEqual(s1["sync_summary"]["outcome"], "updated")
                self.assertEqual(s1["target"]["target_version"], 2)
                zoa_opts = s1["target"]["platform_payload"]
                self.assertEqual(zoa_opts["title"], "Tiêu đề B trên Zalo OA")
                self.assertEqual(zoa_opts["body_text"], "Nội dung B đã sửa trực tiếp trên Zalo OA")
                # Cleared summary MUST remain "" and NEVER auto-fill from body B!
                self.assertEqual(zoa_opts["description"], "")
                self.assertEqual(zoa_opts["status"], "hide")
                self.assertEqual(len(zoa_opts["media"]), 2)
                self.assertTrue(zoa_opts["media"][0]["filename"].startswith("sync_"))
                self.assertEqual(zoa_opts["media"][1]["caption"], "Chú thích ảnh B mới")

                # Double sync with identical remote data -> outcome="unchanged", version stays 2, 0 duplicate files!
                files_before_second = sorted(p.name for p in (self.root / "social").iterdir())
                r_sync2 = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{zoa_t['id']}/sync-status"))
                self.assertEqual(r_sync2.status_code, 200)
                self.assertEqual(r_sync2.json()["sync_summary"]["outcome"], "unchanged")
                self.assertEqual(r_sync2.json()["target"]["target_version"], 2)
                self.assertEqual(sorted(p.name for p in (self.root / "social").iterdir()), files_before_second)

            # Verify Facebook Fanpage is STILL A and shared file photo_a.png still exists physically!
            self.assertTrue((self.root / "social" / "photo_a.png").is_file())
            full_after_b = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{pid}")).json()
            self.assertEqual(full_after_b["body_text"], "Nội dung A gốc dùng chung OA và Facebook")
            fb_after_b = next(t for t in full_after_b["targets"] if t["platform"] == "facebook_page")
            self.assertEqual(fb_after_b["platform_payload"]["message"], "Nội dung A gốc dùng chung OA và Facebook")
            self.assertEqual(fb_after_b["state"], "published")

            # 3. Scenario 5.5: Stale local edit carrying old expected_target_version=1 MUST be rejected 409!
            r_stale_edit = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/targets/{zoa_t['id']}/edit",
                    {
                        "confirmed": True,
                        "expected_target_version": 1,
                        "platform_payload": {"title": "Ghi đè cũ", "description": "Tóm tắt", "status": "hide"},
                    },
                )
            )
            self.assertEqual(r_stale_edit.status_code, 409)
            self.assertEqual(r_stale_edit.json()["code"], "target_version_conflict")

            # 4. Scenario 5.6: Queue a pending edit job on OA, then delete OA remotely & sync!
            # Pending OA job MUST be cancelled, worker MUST NOT recreate OA, and Facebook MUST stay active!
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'edit', 'queued', %s, 0, 4, 'f3:stale:edit:1', %s, %s)",
                    (zoa_t["id"], zoa_acc, now, now, now),
                )
                stale_job_id = int(cur.lastrowid)
                conn.commit()

            def mock_zalo_deleted(url: str, **kwargs: Any) -> SocialHTTPResponse:
                if "/article/getdetail" in url:
                    return SocialHTTPResponse(200, {}, {"error": -20101, "message": "Article does not exist"})
                if "/oa/getoa" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"oa_id": "oa_f3_1"}})
                raise AssertionError(f"Unexpected Zalo call during delete sync: {url}")

            with patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=mock_zalo_deleted):
                r_del_sync = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{zoa_t['id']}/sync-status"))
            self.assertEqual(r_del_sync.status_code, 200)
            self.assertEqual(r_del_sync.json()["sync_summary"]["outcome"], "remote_deleted")
            self.assertEqual(r_del_sync.json()["target"]["state"], "deleted")

            # Active publications list excludes soft-deleted OA target while keeping Facebook active!
            active_pubs = asyncio.run(_req(app_inst, "GET", "/api/admin/social/publications")).json()
            active_tids = [it["id"] for it in active_pubs["items"]]
            self.assertIn(fb_t["id"], active_tids)
            self.assertNotIn(zoa_t["id"], active_tids)
            # Deleted history tab still preserves OA record!
            del_pubs = asyncio.run(_req(app_inst, "GET", "/api/admin/social/publications?state_group=deleted")).json()
            self.assertIn(zoa_t["id"], [it["id"] for it in del_pubs["items"]])

            # Pending job was cancelled, AND even if forced into worker.process_claimed_job, worker refuses to touch remote API!
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{shadow_map['social_jobs']}` WHERE id=%s", (stale_job_id,))
                jrow = cur.fetchone()
            self.assertEqual(jrow["state"], "cancelled")

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f3-guard-worker",
            )
            with patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=AssertionError("Stale job MUST NOT call Zalo API!")):
                guard_res = worker.process_claimed_job(jrow)
            self.assertEqual(guard_res["state"], "cancelled")

    def test_02_non_destructive_errors_403_429_5xx_timeout_ambiguous_404_and_expired_media_url(self) -> None:
        with _mariadb_f3_shadow_tables("err_f3") as (shadow_table_fn, shadow_map):
            app_inst, _ = _build_f3_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="99887766",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bài FB Bảo Toàn",
                        "body_text": "Nội dung FB không được mất khi lỗi mạng",
                        "media": [{"bucket": "social", "filename": "photo_a.png", "caption": "Ảnh A"}],
                    },
                )
            ).json()
            fb_t = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post['id']}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {"message": "Nội dung FB không được mất khi lỗi mạng", "published": True},
                    },
                )
            ).json()
            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(f"UPDATE `{shadow_map['social_posts']}` SET state='published' WHERE id=%s", (post["id"],))
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='99887766_555', published_at=%s WHERE id=%s",
                    (now, fb_t["id"]),
                )
                conn.commit()

            # Simulate 403, 429, 503, timeout, and ambiguous error-100 where Page check ALSO fails (revoked permission, NOT deleted!)
            error_scenarios = [
                lambda url, **kw: SocialHTTPResponse(403, {}, {"error": {"code": 200, "message": "Permissions error"}}),
                lambda url, **kw: SocialHTTPResponse(429, {"retry-after": "30"}, {"error": {"code": 4, "message": "Rate limit"}}),
                lambda url, **kw: SocialHTTPResponse(503, {}, {"error": {"code": 2, "message": "Service temporarily unavailable"}}),
                lambda url, **kw: (_ for _ in ()).throw(SocialAPIError(502, "provider_timeout", "Timeout", retryable=True, platform="facebook_page")),
                # Ambiguous 100/33 where GET /{page_id} fails 403 -> MUST NOT soft-delete!
                lambda url, **kw: (
                    SocialHTTPResponse(400, {}, {"error": {"code": 100, "error_subcode": 33, "message": "Unsupported get request"}})
                    if "99887766_555" in url
                    else SocialHTTPResponse(403, {}, {"error": {"code": 10, "message": "Page access lost"}})
                ),
            ]
            for idx, side_fn in enumerate(error_scenarios):
                with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=side_fn):
                    r_err = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{fb_t['id']}/sync-status"))
                self.assertGreaterEqual(r_err.status_code, 400, f"Scenario {idx} unexpectedly succeeded")
                check_post = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{post['id']}")).json()
                t_now = check_post["targets"][0]
                self.assertEqual(t_now["state"], "published", f"Scenario {idx} wrongly mutated state!")
                self.assertEqual(t_now["platform_payload"]["message"], "Nội dung FB không được mất khi lỗi mạng")

            # Partial / expired CDN image URL + >1000-char message on Facebook: full message synced (no 1000-char truncation!), expired photo preserved!
            long_msg = "Đoạn văn dài đầy đủ trên Facebook " * 45  # > 1500 chars
            def mock_fb_expired_cdn(url: str, **kw: Any) -> SocialHTTPResponse:
                return SocialHTTPResponse(
                    200,
                    {},
                    {
                        "id": "99887766_555",
                        "message": long_msg.strip(),
                        "is_published": False,
                        "permalink_url": "https://www.facebook.com/99887766/posts/555",
                        "attachments": {
                            "data": [
                                {
                                    "media_type": "photo",
                                    "media": {"image": {"src": "https://scontent.xx.fbcdn.test/expired_403.jpg"}},
                                }
                            ]
                        },
                    },
                )

            with (
                patch("social_providers.facebook_page.safe_provider_json_request", side_effect=mock_fb_expired_cdn),
                patch("social_publishing.safe_download_public_image_bytes", return_value=None),
            ):
                r_exp = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{fb_t['id']}/sync-status"))
            self.assertEqual(r_exp.status_code, 200)
            exp_data = r_exp.json()
            self.assertEqual(exp_data["target"]["platform_payload"]["message"], long_msg.strip())
            self.assertGreater(len(exp_data["target"]["platform_payload"]["message"]), 1200)
            self.assertFalse(exp_data["target"]["platform_payload"]["published"])
            self.assertTrue(any("hết hạn" in u for u in exp_data["sync_summary"]["unverified_fields"]))

    def test_03_scenario_5_10_migration_003_rollback_and_reapply_preserves_old_records(self) -> None:
        with _mariadb_f3_shadow_tables("mig003") as (shadow_table_fn, shadow_map):
            app_inst, _ = _build_f3_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            post = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {
                        "title": "Bài cũ trước migration",
                        "body_text": "Kiểm tra tương thích ngược 5.10",
                        "media": [{"bucket": "social", "filename": "photo_a.png", "caption": "Cap cũ"}],
                    },
                )
            ).json()
            asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{post['id']}/targets",
                    {"platform": "zalo_personal", "social_account_id": 0, "platform_payload": {"caption": "QR cũ"}},
                )
            )

            # Simulate rollback of migration 003 on shadow table -> GET /posts/{id} MUST still work without crashing!
            tbl = shadow_map["social_post_targets"]
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"ALTER TABLE `{tbl}` "
                    "DROP COLUMN IF EXISTS `last_sync_summary_json`, "
                    "DROP COLUMN IF EXISTS `remote_deleted_at`, "
                    "DROP COLUMN IF EXISTS `last_synced_at`, "
                    "DROP COLUMN IF EXISTS `target_version`"
                )
                conn.commit()

            r_rolled_back = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{post['id']}"))
            self.assertEqual(r_rolled_back.status_code, 200)
            self.assertEqual(r_rolled_back.json()["media"][0]["caption"], "Cap cũ")
            self.assertEqual(r_rolled_back.json()["targets"][0]["target_version"], 1)

            # Re-apply migration 003 -> old record opens intact with default target_version=1!
            mig_sql = Path(__file__).resolve().parents[1].joinpath("migrations/003_social_reverse_sync_f3.sql").read_text(encoding="utf-8")
            stmt = "\n".join(ln for ln in mig_sql.splitlines() if not ln.strip().startswith("--")).strip()
            stmt = stmt.replace("`table_social_post_targets`", f"`{tbl}`")
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(stmt)
                conn.commit()

            r_reapplied = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{post['id']}"))
            self.assertEqual(r_reapplied.status_code, 200)
            self.assertEqual(r_reapplied.json()["targets"][0]["target_version"], 1)

    def test_zalo_get_post_detail_strips_p_and_br_html_from_text_blocks(self) -> None:
        from social_providers.zalo_oa import ZaloOAProvider, zalo_html_to_plain_text
        from social_providers.base import SecretStr, SocialAccount, SocialHTTPResponse

        self.assertEqual(
            zalo_html_to_plain_text(
                "<p>Những ngày cuối năm, đội ngũ TITKUL vẫn miệt mài đồng hành và phục vụ Quý Thầy Cô trong buổi tập huấn tại Trường THCS Lê Quý Đôn ngày 28/12/2026💙.</p>"
            ),
            "Những ngày cuối năm, đội ngũ TITKUL vẫn miệt mài đồng hành và phục vụ Quý Thầy Cô trong buổi tập huấn tại Trường THCS Lê Quý Đôn ngày 28/12/2026💙.",
        )
        self.assertEqual(
            zalo_html_to_plain_text("<p>Đoạn 1 dòng 1<br/>Đoạn 1 dòng 2</p><p>Đoạn 2 &amp; tiếp</p>"),
            "Đoạn 1 dòng 1\nĐoạn 1 dòng 2\n\nĐoạn 2 & tiếp",
        )
        # Plain text with literal '<' must not be mangled
        self.assertEqual(zalo_html_to_plain_text("Sĩ số < 35 học sinh/lớp"), "Sĩ số < 35 học sinh/lớp")

        prov = ZaloOAProvider()
        fake_acc = SocialAccount(
            id=1,
            platform="zalo_oa",
            external_account_id="oa_1",
            display_name="TITKUL OA",
            status="connected",
            access_token=SecretStr("tok_123"),
        )
        fake_resp = SocialHTTPResponse(
            status_code=200,
            headers={},
            data={
                "error": 0,
                "data": {
                    "id": "art_99",
                    "type": "normal",
                    "title": "Tập huấn Lê Quý Đôn",
                    "description": "Tóm tắt",
                    "status": "show",
                    "comment": "show",
                    "body": [
                        {
                            "type": "text",
                            "content": "<p>Những ngày cuối năm, đội ngũ TITKUL vẫn miệt mài đồng hành💙.</p>",
                        },
                        {"type": "text", "content": "<p>Đoạn 2 cảm ơn Quý Thầy Cô.</p>"},
                    ],
                },
            },
        )
        with patch("social_providers.zalo_oa.safe_provider_json_request", return_value=fake_resp):
            detail = prov.get_post_detail(fake_acc, "art_99")
        self.assertEqual(
            detail["body_text"],
            "Những ngày cuối năm, đội ngũ TITKUL vẫn miệt mài đồng hành💙.\n\nĐoạn 2 cảm ơn Quý Thầy Cô.",
        )

    def test_05_facebook_err10_deleted_post_sync_delete_retry_filter_and_purge(self) -> None:
        with _mariadb_f3_shadow_tables("fb_del10") as (shadow_table_fn, shadow_map):
            app_inst, safe_fn = _build_f3_test_app(table_name_fn=shadow_table_fn, upload_root=self.root)
            fb_acc = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="102319325030447",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            zoa_acc = self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="oa_keep_alive",
                scopes=["oa.article.manage"],
            )

            # Post 1: Single-channel Facebook post already deleted directly on Facebook
            p1 = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {"title": "Bài FB đã xóa ngoài trang", "body_text": "Bài test lỗi xóa FB #10"},
                )
            ).json()
            t1 = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{p1['id']}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {"message": "Bài test lỗi xóa FB #10", "published": True},
                    },
                )
            ).json()

            # Post 2: Multi-channel post (FB deleted remotely, Zalo OA still live)
            p2 = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    "/api/admin/social/posts",
                    {"title": "Bài đa kênh FB + Zalo", "body_text": "Nội dung đa kênh"},
                )
            ).json()
            t2_fb = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{p2['id']}/targets",
                    {
                        "platform": "facebook_page",
                        "social_account_id": fb_acc,
                        "platform_payload": {"message": "Nội dung đa kênh", "published": True},
                    },
                )
            ).json()
            t2_zoa = asyncio.run(
                _req(
                    app_inst,
                    "POST",
                    f"/api/admin/social/posts/{p2['id']}/targets",
                    {
                        "platform": "zalo_oa",
                        "social_account_id": zoa_acc,
                        "platform_payload": {"title": "Bài đa kênh", "description": "", "status": "show"},
                    },
                )
            ).json()

            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                for pid in (p1["id"], p2["id"]):
                    cur.execute(f"UPDATE `{shadow_map['social_posts']}` SET state='published' WHERE id=%s", (pid,))
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='102319325030447_111', published_at=%s WHERE id=%s",
                    (now, t1["id"]),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='102319325030447_222', published_at=%s WHERE id=%s",
                    (now, t2_fb["id"]),
                )
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='published', external_post_id='zoa_live_222', published_at=%s WHERE id=%s",
                    (now, t2_zoa["id"]),
                )
                # Simulate an exhausted failed delete job on t1 (previous bug!)
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `last_error_code`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'delete', 'failed', %s, 1, 4, %s, 'manual_required', %s, %s)",
                    (
                        t1["id"],
                        fb_acc,
                        now,
                        f"delete:target:{t1['id']}:ext:102319325030447_111",
                        now,
                        now,
                    ),
                )
                conn.commit()

            # 1) Retrying POST /targets/{t1}/delete after failed job MUST NOT hit 409 idempotency_key_exhausted,
            # and worker executing FacebookPageProvider.delete() on (#10) Object does not exist MUST succeed!
            r_del_retry = asyncio.run(
                _req(app_inst, "POST", f"/api/admin/social/targets/{t1['id']}/delete", {"confirmed": True})
            )
            self.assertEqual(r_del_retry.status_code, 202, r_del_retry.text)
            retry_job_id = r_del_retry.json()["job_id"]

            meta_err10_msg = (
                "(#10) Object does not exist, cannot be loaded due to missing permission or reviewable feature, "
                "or does not support this operation. This endpoint requires the 'pages_read_engagement' permission."
            )

            def mock_fb_deleted_with_live_page(url: str, **kw: Any) -> SocialHTTPResponse:
                if "/102319325030447/published_posts" in url:
                    return SocialHTTPResponse(200, {}, {"data": [{"id": "102319325030447_999"}]})
                if "/102319325030447?" in url:
                    return SocialHTTPResponse(200, {}, {"id": "102319325030447", "name": "Công ty cổ phần Titkul"})
                return SocialHTTPResponse(400, {}, {"error": {"code": 10, "message": meta_err10_msg}})

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=safe_fn,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="fb-del10-worker",
            )
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_jobs']}` SET state='running', locked_by='fb-del10-worker', lease_until=%s WHERE id=%s",
                    (now + timedelta(seconds=60), retry_job_id),
                )
                conn.commit()
                cur.execute(f"SELECT * FROM `{shadow_map['social_jobs']}` WHERE id=%s", (retry_job_id,))
                claimed_del_job = cur.fetchone()

            with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=mock_fb_deleted_with_live_page):
                w_res = worker.process_claimed_job(claimed_del_job)
            self.assertEqual(w_res["state"], "succeeded")

            # Deleting parent post p1 with force_local=true succeeds cleanly without 409 api_delete_available!
            r_del_p1 = asyncio.run(_req(app_inst, "DELETE", f"/api/admin/social/posts/{p1['id']}?force_local=true"))
            self.assertEqual(r_del_p1.status_code, 200, r_del_p1.text)

            # 2) Guard: If published_posts ALSO fails with #10 (genuine missing pages_read_engagement!),
            # sync-status on t2_fb MUST raise 409 permission_missing and NEVER soft-delete!
            def mock_fb_genuine_missing_read_perm(url: str, **kw: Any) -> SocialHTTPResponse:
                if "/102319325030447?" in url:
                    return SocialHTTPResponse(200, {}, {"id": "102319325030447", "name": "Công ty cổ phần Titkul"})
                return SocialHTTPResponse(400, {}, {"error": {"code": 10, "message": meta_err10_msg}})

            with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=mock_fb_genuine_missing_read_perm):
                r_perm_err = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{t2_fb['id']}/sync-status"))
            self.assertEqual(r_perm_err.status_code, 409)
            self.assertEqual(r_perm_err.json()["code"], "permission_missing")

            # 3) Now with live published_posts proving pages_read_engagement is valid, sync-status on t2_fb
            # detects outcome == "remote_deleted" and populates state_group=remote_deleted filter!
            with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=mock_fb_deleted_with_live_page):
                r_sync_del = asyncio.run(_req(app_inst, "POST", f"/api/admin/social/targets/{t2_fb['id']}/sync-status"))
            self.assertEqual(r_sync_del.status_code, 200, r_sync_del.text)
            self.assertEqual(r_sync_del.json()["sync_summary"]["outcome"], "remote_deleted")

            rem_filter = asyncio.run(_req(app_inst, "GET", "/api/admin/social/publications?state_group=remote_deleted")).json()
            self.assertEqual(rem_filter["summary"]["remote_deleted"], 1)
            self.assertEqual([it["id"] for it in rem_filter["items"]], [t2_fb["id"]])

            # 4) Confirming the post-sync Delete Dialog calls DELETE /api/admin/social/targets/{t2_fb}?force_local=true:
            # removes t2_fb from Sota while keeping sibling live Zalo OA target t2_zoa 100% intact!
            r_purge_fb = asyncio.run(
                _req(app_inst, "DELETE", f"/api/admin/social/targets/{t2_fb['id']}?force_local=true")
            )
            self.assertEqual(r_purge_fb.status_code, 200, r_purge_fb.text)
            self.assertFalse(r_purge_fb.json()["post_deleted"])

            rem_after = asyncio.run(_req(app_inst, "GET", "/api/admin/social/publications?state_group=remote_deleted")).json()
            self.assertEqual(rem_after["summary"]["remote_deleted"], 0)
            p2_after = asyncio.run(_req(app_inst, "GET", f"/api/admin/social/posts/{p2['id']}")).json()
            self.assertEqual([t["id"] for t in p2_after["targets"]], [t2_zoa["id"]])
            self.assertEqual(p2_after["targets"][0]["state"], "published")


if __name__ == "__main__":
    unittest.main()
