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
from social_providers import (
    MediaAssetRef,
    PublishPayload,
    SocialHTTPResponse,
    ZaloOAProvider,
    derive_zalo_oa_description,
)
from social_publishing import create_social_publishing_router, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_worker import SocialWorker


def _make_jpeg_bytes(width: int = 1280, height: int = 720) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (18, 103, 204)).save(buf, format="JPEG", quality=88)
    return buf.getvalue()


@contextlib.contextmanager
def _mariadb_f4_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__f4_{tag_prefix}_{secrets.token_hex(3)}"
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


def _build_f4_test_app(
    *,
    table_name_fn: Any,
    upload_root: Path,
) -> FastAPI:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "f4_tester", "role": 3}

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
    return test_app


async def _asgi_request(
    app: FastAPI,
    method: str,
    url: str,
    *,
    json_body: Any | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url, json=json_body, headers=headers)


class SocialF4SummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()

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

    def test_00_derive_zalo_oa_description_never_falls_back_to_body_or_title(self) -> None:
        self.assertEqual(
            derive_zalo_oa_description(None, "Nội dung chính rất dài không được lấy làm tóm tắt", resolved_title="Tiêu đề"),
            "",
        )
        self.assertEqual(
            derive_zalo_oa_description("   ", "Nội dung chính", resolved_title="Tiêu đề"),
            "",
        )
        self.assertEqual(
            derive_zalo_oa_description("  Tóm tắt nhập tay chuẩn  ", "Nội dung chính", resolved_title="Tiêu đề"),
            "Tóm tắt nhập tay chuẩn",
        )

    def test_01_empty_summary_persists_across_draft_reload_edit_clone_and_blocks_zalo_oa_dispatch(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("empty_flow") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://media.example.test"),
            patch("social_providers.zalo_oa.get_social_media_public_base_url", return_value="https://media.example.test"),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            (upload_root / "social" / "cover16x9.jpg").write_bytes(_make_jpeg_bytes())

            zalo_acc_id = self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="oa_f4_101",
                scopes=["oa.article.manage"],
            )
            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=upload_root)

            # 1. Create draft post + Zalo OA target with empty description ("")
            r_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": "Thông báo F4 để trống tóm tắt",
                        "body_text": "Nội dung chính rất chi tiết của bài viết Zalo OA. Không được tự trích làm Sapô!",
                        "media": [{"bucket": "social", "filename": "cover16x9.jpg"}],
                        "state": "draft",
                    },
                )
            )
            self.assertEqual(r_post.status_code, 201, r_post.text)
            post_id = r_post.json()["id"]

            r_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    json_body={
                        "platform": "zalo_oa",
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Thông báo F4 để trống tóm tắt",
                            "description": "",
                            "body_text": "Nội dung chính rất chi tiết của bài viết Zalo OA.",
                            "status": "hide",
                            "comment": "show",
                        },
                    },
                )
            )
            self.assertEqual(r_target.status_code, 201, r_target.text)
            target_id = r_target.json()["id"]
            self.assertEqual(r_target.json()["platform_payload"].get("description"), "")

            # Verify raw DB JSON stores `"description":""` and NEVER `body_text`
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"SELECT platform_payload_json FROM `{shadow_map['social_post_targets']}` WHERE id=%s",
                    (target_id,),
                )
                db_payload = json.loads(cur.fetchone()["platform_payload_json"])
            self.assertEqual(db_payload.get("description"), "")

            # 2. Reload via GET /posts/{id} and GET /publications
            r_get = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{post_id}"))
            self.assertEqual(r_get.status_code, 200)
            self.assertEqual(r_get.json()["targets"][0]["platform_payload"].get("description"), "")

            r_pubs = asyncio.run(_asgi_request(app, "GET", "/api/admin/social/publications"))
            self.assertEqual(r_pubs.status_code, 200)
            pub_item = next(it for it in r_pubs.json()["items"] if it["id"] == target_id)
            self.assertEqual(pub_item["platform_payload"].get("description"), "")

            # 3. Edit main body_text while keeping description empty -> still ""
            r_patch_post = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/posts/{post_id}",
                    json_body={"body_text": "Nội dung chính đã chỉnh sửa lần 2 nhưng tóm tắt vẫn để trống."},
                )
            )
            self.assertEqual(r_patch_post.status_code, 200)

            r_patch_target = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{target_id}",
                    json_body={
                        "platform_payload": {
                            "title": "Thông báo F4 để trống tóm tắt",
                            "body_text": "Nội dung chính đã chỉnh sửa lần 2 nhưng tóm tắt vẫn để trống.",
                            "status": "hide",
                        }
                    },
                )
            )
            self.assertEqual(r_patch_target.status_code, 200)
            self.assertEqual(r_patch_target.json()["platform_payload"].get("description"), "")

            # 4. Clone / Duplicate as a new draft with empty summary -> stays ""
            r_clone_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": "Thông báo F4 bản nhân bản",
                        "body_text": "Nội dung chính đã chỉnh sửa lần 2 nhưng tóm tắt vẫn để trống.",
                        "media": [{"bucket": "social", "filename": "cover16x9.jpg"}],
                        "state": "draft",
                    },
                )
            )
            self.assertEqual(r_clone_post.status_code, 201)
            clone_post_id = r_clone_post.json()["id"]
            r_clone_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{clone_post_id}/targets",
                    json_body={
                        "platform": "zalo_oa",
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Thông báo F4 bản nhân bản",
                            "description": "",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_clone_target.status_code, 201)
            self.assertEqual(r_clone_target.json()["platform_payload"].get("description"), "")

            # 5. Attempting to Publish -> 422 zalo_oa_description_required
            r_pub = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/targets/{target_id}/publish",
                    json_body={"confirmed": True},
                )
            )
            self.assertEqual(r_pub.status_code, 422, r_pub.text)
            self.assertEqual(r_pub.json().get("code"), "zalo_oa_description_required")

            # 6. Attempting to Schedule -> 422 zalo_oa_description_required
            future_iso = (utc_now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            r_sched = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/schedule",
                    json_body={"scheduled_at": future_iso, "confirmed": True},
                )
            )
            self.assertEqual(r_sched.status_code, 422, r_sched.text)
            self.assertEqual(r_sched.json().get("code"), "zalo_oa_description_required")

            # 7. Attempting to Retry a failed Zalo OA target with empty summary -> 422 zalo_oa_description_required
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` SET state='failed' WHERE id=%s",
                    (target_id,),
                )
                conn.commit()
            r_retry = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/targets/{target_id}/retry",
                    json_body={"confirmed": True},
                )
            )
            self.assertEqual(r_retry.status_code, 422, r_retry.text)
            self.assertEqual(r_retry.json().get("code"), "zalo_oa_description_required")

            # 8. Attempting Remote Edit on a published Zalo OA target with cleared summary -> 422 zalo_oa_description_required
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` "
                    "SET state='published', external_post_id='zalo_art_999' WHERE id=%s",
                    (target_id,),
                )
                conn.commit()
            with patch.dict(
                os.environ,
                {"ZALO_APP_ID": "test_app_id", "ZALO_APP_SECRET": "test_app_secret_12345"},
            ):
                r_edit = asyncio.run(
                    _asgi_request(
                        app,
                        "POST",
                        f"/api/admin/social/targets/{target_id}/edit",
                        json_body={
                            "confirmed": True,
                            "platform_payload": {
                                "title": "Thông báo F4 đã đăng",
                                "description": "",
                                "body_text": "Nội dung mới nhưng xóa trống tóm tắt",
                                "status": "hide",
                            },
                        },
                    )
                )
            self.assertEqual(r_edit.status_code, 422, r_edit.text)
            self.assertEqual(r_edit.json().get("code"), "zalo_oa_description_required")

    def test_02_manual_summary_matches_db_and_provider_payload_then_clears_cleanly(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("manual_flow") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://media.example.test"),
            patch("social_providers.base.get_r2_storage_config", return_value=None),
            patch("social_providers.base.social_cfg", side_effect=lambda k, d="": "https://media.example.test" if k == "SOCIAL_MEDIA_PUBLIC_BASE_URL" else d),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            (upload_root / "social" / "cover16x9.jpg").write_bytes(_make_jpeg_bytes())

            zalo_acc_id = self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="oa_f4_102",
                scopes=["oa.article.manage"],
            )
            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=upload_root)

            manual_summary = "Tóm tắt do biên tập viên tự nhập tay 100%."
            initial_body = "Nội dung gốc ban đầu của bài viết Zalo OA."
            updated_body = "Nội dung chính đã được viết lại hoàn toàn khác, không chứa câu tóm tắt trên."

            r_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": "Tiêu đề kiểm tra F4",
                        "body_text": initial_body,
                        "media": [{"bucket": "social", "filename": "cover16x9.jpg"}],
                        "state": "draft",
                    },
                )
            )
            post_id = r_post.json()["id"]

            r_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    json_body={
                        "platform": "zalo_oa",
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Tiêu đề kiểm tra F4",
                            "description": manual_summary,
                            "body_text": initial_body,
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_target.status_code, 201)
            target_id = r_target.json()["id"]

            # Update body_text without changing description -> description stays exact manual_summary
            asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/posts/{post_id}",
                    json_body={"body_text": updated_body},
                )
            )
            r_upd_target = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{target_id}",
                    json_body={
                        "platform_payload": {
                            "title": "Tiêu đề kiểm tra F4",
                            "description": manual_summary,
                            "body_text": updated_body,
                            "status": "hide",
                        }
                    },
                )
            )
            self.assertEqual(r_upd_target.status_code, 200)
            saved_opts = r_upd_target.json()["platform_payload"]
            self.assertEqual(saved_opts["description"], manual_summary)

            # Build final Zalo OA provider payload and verify 1-to-1 equality (UI == DB == API body)
            provider = ZaloOAProvider()
            built_article = provider._build_article_body(
                PublishPayload(
                    body_text=updated_body,
                    title="Tiêu đề kiểm tra F4",
                    media=(
                        MediaAssetRef(
                            bucket="social",
                            filename="cover16x9.jpg",
                            mime_type="image/jpeg",
                            media_kind="image",
                            size_bytes=1024,
                            sha256="a" * 64,
                            width=1280,
                            height=720,
                            public_url="https://media.example.test/upload/social/cover16x9.jpg",
                        ),
                    ),
                    platform_options=saved_opts,
                )
            )
            self.assertEqual(built_article["description"], manual_summary)
            self.assertNotEqual(built_article["description"], updated_body)

            # Now user explicitly clears summary ("") and saves draft -> DB must store ""
            r_cleared = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{target_id}",
                    json_body={
                        "platform_payload": {
                            "title": "Tiêu đề kiểm tra F4",
                            "description": "",
                            "body_text": updated_body,
                            "status": "hide",
                        }
                    },
                )
            )
            self.assertEqual(r_cleared.status_code, 200)
            self.assertEqual(r_cleared.json()["platform_payload"]["description"], "")

            r_reloaded = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{post_id}"))
            self.assertEqual(r_reloaded.json()["targets"][0]["platform_payload"]["description"], "")

    def test_03_worker_never_auto_fills_empty_summary_and_sends_exact_summary_when_present(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("worker_flow") as (shadow_table_fn, shadow_map),
            patch("social_media_storage.get_r2_storage_config", return_value=None),
            patch("social_providers.base.get_r2_storage_config", return_value=None),
            patch(
                "social_providers.base.social_cfg",
                side_effect=lambda k, d="": "https://media.example.test" if k == "SOCIAL_MEDIA_PUBLIC_BASE_URL" else d,
            ),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            img_path = upload_root / "social" / "cover16x9.jpg"
            img_path.write_bytes(_make_jpeg_bytes())

            zalo_acc_id = self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="oa_f4_worker",
                scopes=["oa.article.manage"],
            )
            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_posts']}` "
                    "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                    "`state`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, %s, 1, 1, 'scheduled', %s, %s)",
                    (
                        "Bài kiểm tra Worker F4",
                        "Đoạn thân bài không bao giờ được phép biến thành description ngầm.",
                        json.dumps([{"bucket": "social", "filename": "cover16x9.jpg", "media_kind": "image", "mime_type": "image/jpeg"}]),
                        now,
                        now,
                    ),
                )
                post_id = int(cur.lastrowid)

                cur.execute(
                    f"INSERT INTO `{shadow_map['social_post_targets']}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, "
                    "`attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, 'zalo_oa', %s, %s, 'queued', 0, %s, %s)",
                    (
                        post_id,
                        zalo_acc_id,
                        json.dumps({"title": "Bài kiểm tra Worker F4", "description": "", "status": "hide"}),
                        now,
                        now,
                    ),
                )
                empty_target_id = int(cur.lastrowid)

                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'publish', 'queued', %s, 0, 4, %s, %s, %s)",
                    (empty_target_id, zalo_acc_id, now - timedelta(seconds=5), "f4:worker:empty:1", now, now),
                )
                conn.commit()

            def _safe_upload(b: str, f: Any) -> Path | None:
                p = (upload_root / b / str(f)).resolve()
                return p if p.is_file() else None

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=_safe_upload,
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f4-test-worker",
            )

            captured_http_calls: list[dict[str, Any]] = []

            def _mock_zalo_http(url: str, **kwargs: Any) -> SocialHTTPResponse:
                captured_http_calls.append({"url": url, "json_body": kwargs.get("json_body")})
                return SocialHTTPResponse(
                    status_code=200,
                    headers={},
                    data={"error": 0, "data": {"token": "verify_tok_123"}},
                )

            with patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=_mock_zalo_http):
                outcomes = worker.run_once(max_jobs=5)

            self.assertEqual(len(outcomes), 1)
            self.assertEqual(outcomes[0]["state"], "failed")
            self.assertEqual(outcomes[0]["error_code"], "zalo_oa_description_required")
            self.assertEqual(len(captured_http_calls), 0, "Must NOT send article/create when summary is empty!")

            # Now set explicit summary and re-queue -> verify exact summary is sent
            explicit_desc = "Tóm tắt chính xác gửi sang Zalo OA."
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{shadow_map['social_post_targets']}` "
                    "SET platform_payload_json=%s, state='queued', last_error_code=NULL WHERE id=%s",
                    (
                        json.dumps({"title": "Bài kiểm tra Worker F4", "description": explicit_desc, "status": "hide"}),
                        empty_target_id,
                    ),
                )
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'publish', 'queued', %s, 0, 4, %s, %s, %s)",
                    (empty_target_id, zalo_acc_id, now - timedelta(seconds=2), "f4:worker:valid:2", now, now),
                )
                conn.commit()

            with patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=_mock_zalo_http):
                outcomes_ok = worker.run_once(max_jobs=5)

            self.assertEqual(len(outcomes_ok), 1)
            self.assertEqual(outcomes_ok[0]["state"], "succeeded")
            self.assertEqual(len(captured_http_calls), 1)
            self.assertEqual(captured_http_calls[0]["json_body"]["description"], explicit_desc)
            self.assertEqual(captured_http_calls[0]["json_body"]["status"], "hide")

    def test_04_facebook_page_and_zalo_personal_qr_succeed_with_empty_summary(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("fb_qr_flow") as (shadow_table_fn, shadow_map),
            patch("social_media_storage.get_r2_storage_config", return_value=None),
            patch("social_providers.base.get_r2_storage_config", return_value=None),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://media.example.test"),
            patch(
                "social_providers.base.social_cfg",
                side_effect=lambda k, d="": "https://media.example.test" if k == "SOCIAL_MEDIA_PUBLIC_BASE_URL" else d,
            ),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            (upload_root / "social" / "photo1.jpg").write_bytes(_make_jpeg_bytes(800, 800))

            fb_acc_id = self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="102319325030447",
                scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list", "task:CREATE_CONTENT"],
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=upload_root)

            body_text = "Nội dung đăng Fanpage & Zalo QR không cần tóm tắt Sapô."
            r_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": None,
                        "body_text": body_text,
                        "media": [{"bucket": "social", "filename": "photo1.jpg"}],
                        "state": "draft",
                    },
                )
            )
            self.assertEqual(r_post.status_code, 201)
            post_id = r_post.json()["id"]

            # Zalo Personal QR target + share package
            r_qr_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    json_body={
                        "platform": "zalo_personal",
                        "social_account_id": 0,
                        "platform_payload": {"caption": body_text},
                    },
                )
            )
            self.assertEqual(r_qr_target.status_code, 201)
            qr_target_id = r_qr_target.json()["id"]
            self.assertNotIn("description", r_qr_target.json()["platform_payload"])

            r_pkg = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/targets/{qr_target_id}/share-package",
                    json_body={"ttl_hours": 24, "allow_mobile_confirm": True},
                )
            )
            self.assertEqual(r_pkg.status_code, 201)
            share_path = r_pkg.json()["share_url"].split("http://testserver")[-1]
            r_share_json = asyncio.run(_asgi_request(app, "GET", f"{share_path}?format=json"))
            self.assertEqual(r_share_json.status_code, 200)
            self.assertEqual(r_share_json.json()["caption"], body_text)
            self.assertNotIn("description", r_share_json.json())

            # Facebook Page target + publish + worker execution
            r_fb_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{post_id}/targets",
                    json_body={
                        "platform": "facebook_page",
                        "social_account_id": fb_acc_id,
                        "platform_payload": {"message": body_text, "published": False},
                    },
                )
            )
            self.assertEqual(r_fb_target.status_code, 201)
            fb_target_id = r_fb_target.json()["id"]
            self.assertNotIn("description", r_fb_target.json()["platform_payload"])

            r_fb_pub = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/targets/{fb_target_id}/publish",
                    json_body={"confirmed": True},
                )
            )
            self.assertEqual(r_fb_pub.status_code, 202, r_fb_pub.text)

            fb_http_calls: list[dict[str, Any]] = []

            def _mock_fb_http(url: str, **kwargs: Any) -> SocialHTTPResponse:
                fb_http_calls.append({"url": url, "form_body": kwargs.get("form_body"), "json_body": kwargs.get("json_body")})
                if kwargs.get("method", "GET").upper() == "POST":
                    return SocialHTTPResponse(status_code=200, headers={}, data={"id": "photo_1", "post_id": "102319325030447_555"})
                return SocialHTTPResponse(
                    status_code=200,
                    headers={},
                    data={"id": "102319325030447_555", "permalink_url": "https://www.facebook.com/102319325030447/posts/555"},
                )

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=lambda b, f: (upload_root / b / str(f)).resolve(),
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="f4-fb-worker",
            )
            with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=_mock_fb_http):
                fb_outcomes = worker.run_once(max_jobs=5)

            self.assertEqual(fb_outcomes[0]["state"], "succeeded")
            post_call = fb_http_calls[0]
            self.assertEqual(post_call["form_body"]["caption"], body_text)
            self.assertEqual(post_call["form_body"]["published"], "false")
            self.assertNotIn("description", post_call["form_body"])

    def test_05_ai_generate_copy_never_populates_summary_description(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("ai_flow") as (shadow_table_fn, _shadow_map),
        ):
            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=Path(tmp_dir))
            r_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": "Chủ đề AI",
                        "body_text": "Nội dung nháp ban đầu",
                        "media": [],
                        "state": "draft",
                    },
                )
            )
            post_id = r_post.json()["id"]

            fake_llm_output = json.dumps(
                {
                    "platforms": {
                        "zalo_oa": {
                            "title": "Tiêu đề do AI gợi ý",
                            "description": "Tóm tắt AI trả thừa phải bị loại bỏ",
                            "caption": "Nội dung chi tiết bài viết OA do AI soạn.",
                            "hashtags": ["#Titkul"],
                        }
                    }
                },
                ensure_ascii=False,
            )
            with (
                patch("social_ai.get_ai_settings", return_value={"provider": "openai", "model": "gpt-4o-mini", "api_key": "sk-unit-test"}),
                patch("social_ai.generate_text", return_value=fake_llm_output),
            ):
                r_ai = asyncio.run(
                    _asgi_request(
                        app,
                        "POST",
                        f"/api/admin/social/posts/{post_id}/generate-copy",
                        json_body={"topic": "Thông báo lịch nghỉ lễ", "platforms": ["zalo_oa"]},
                    )
                )
            self.assertEqual(r_ai.status_code, 200, r_ai.text)
            sug = r_ai.json()["suggestions"]["zalo_oa"]
            self.assertIsNone(sug["description"])

    def test_06_legacy_saved_summary_is_preserved_intact(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("legacy_preserve") as (shadow_table_fn, shadow_map),
        ):
            now = utc_now()
            legacy_summary = "Tóm tắt cũ đã lưu từ phiên bản trước không được bị mất."
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_posts']}` "
                    "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                    "`state`, `created_at`, `updated_at`) "
                    "VALUES ('Bài cũ', 'Thân bài cũ', '[]', 1, 1, 'published', %s, %s)",
                    (now, now),
                )
                pid = int(cur.lastrowid)
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_post_targets']}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, "
                    "`external_post_id`, `attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, 'zalo_oa', 3, %s, 'published', 'legacy_ext_1', 1, %s, %s)",
                    (
                        pid,
                        json.dumps({"title": "Bài cũ", "description": legacy_summary, "status": "hide"}),
                        now,
                        now,
                    ),
                )
                conn.commit()

            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=Path(tmp_dir))
            r_get = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{pid}"))
            self.assertEqual(r_get.status_code, 200)
            self.assertEqual(r_get.json()["targets"][0]["platform_payload"]["description"], legacy_summary)

    def test_07_bug_f4_01_patching_queued_target_or_post_enforces_publish_readiness_until_job_cancelled(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_f4_shadow_tables("queued_guard") as (shadow_table_fn, shadow_map),
            patch("social_publishing.get_social_media_public_base_url", return_value="https://media.example.test"),
            patch("social_providers.zalo_oa.get_social_media_public_base_url", return_value="https://media.example.test"),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            (upload_root / "social" / "cover16x9.jpg").write_bytes(_make_jpeg_bytes())

            zalo_acc_id = self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="oa_f4_queued_701",
                scopes=["oa.article.manage"],
            )
            app = _build_f4_test_app(table_name_fn=shadow_table_fn, upload_root=upload_root)

            valid_summary = "Tóm tắt hợp lệ đã lên lịch hẹn giờ trên Zalo OA."
            r_post = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    "/api/admin/social/posts",
                    json_body={
                        "title": "Bài hẹn giờ kiểm tra BUG-F4-01",
                        "body_text": "Nội dung bài hẹn giờ trên Zalo OA.",
                        "media": [{"bucket": "social", "filename": "cover16x9.jpg"}],
                        "state": "draft",
                    },
                )
            )
            self.assertEqual(r_post.status_code, 201, r_post.text)
            pid = r_post.json()["id"]

            r_target = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{pid}/targets",
                    json_body={
                        "platform": "zalo_oa",
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Bài hẹn giờ kiểm tra BUG-F4-01",
                            "description": valid_summary,
                            "body_text": "Nội dung bài hẹn giờ trên Zalo OA.",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_target.status_code, 201, r_target.text)
            tid = r_target.json()["id"]

            sched_iso = (utc_now() + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
            r_sched = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/posts/{pid}/schedule",
                    json_body={"scheduled_at": sched_iso, "confirmed": True},
                )
            )
            self.assertEqual(r_sched.status_code, 202, r_sched.text)
            scheduled_job_id = int(r_sched.json()["jobs"][0]["job_id"])

            # GET /posts/{pid} must expose active_job on queued targets so FE composers can cancel queued jobs cleanly
            r_get_sched = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{pid}"))
            self.assertEqual(r_get_sched.status_code, 200)
            active_job = r_get_sched.json()["targets"][0].get("active_job")
            self.assertIsNotNone(active_job)
            self.assertEqual(active_job["job_id"], scheduled_job_id)
            self.assertEqual(active_job["state"], "queued")

            # 1. Direct PATCH /targets/{tid} clearing description while target is still queued -> MUST fail 422
            r_bad_target_patch = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{tid}",
                    json_body={
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Bài hẹn giờ kiểm tra BUG-F4-01",
                            "description": "",
                            "body_text": "Nội dung sửa nhưng xóa trống tóm tắt khi vẫn đang hẹn giờ.",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_bad_target_patch.status_code, 422, r_bad_target_patch.text)
            self.assertEqual(r_bad_target_patch.json().get("code"), "zalo_oa_description_required")

            # Verify valid summary & scheduled state remain untouched in DB
            r_after_blocked_target = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{pid}"))
            self.assertEqual(r_after_blocked_target.json()["state"], "scheduled")
            self.assertEqual(r_after_blocked_target.json()["targets"][0]["state"], "queued")
            self.assertEqual(
                r_after_blocked_target.json()["targets"][0]["platform_payload"]["description"],
                valid_summary,
            )

            # 2. Direct PATCH /posts/{pid} removing required cover photo while target is still queued -> MUST fail 422
            r_bad_post_patch = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/posts/{pid}",
                    json_body={"media": []},
                )
            )
            self.assertEqual(r_bad_post_patch.status_code, 422, r_bad_post_patch.text)
            self.assertEqual(r_bad_post_patch.json().get("code"), "zalo_cover_required")

            # 3. Direct PATCH /posts/{pid} forcing state='draft' while queued job exists -> MUST fail 409
            r_bad_state_patch = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/posts/{pid}",
                    json_body={"state": "draft"},
                )
            )
            self.assertEqual(r_bad_state_patch.status_code, 409, r_bad_state_patch.text)
            self.assertEqual(r_bad_state_patch.json().get("code"), "post_has_queued_targets")

            # 4. Updating a queued target with a NEW valid summary keeps it queued and succeeds
            updated_valid_summary = "Tóm tắt hợp lệ mới đã cập nhật cho lịch hẹn giờ."
            r_valid_queued_patch = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{tid}",
                    json_body={
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Bài hẹn giờ kiểm tra BUG-F4-01",
                            "description": updated_valid_summary,
                            "body_text": "Nội dung bài hẹn giờ trên Zalo OA.",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_valid_queued_patch.status_code, 200, r_valid_queued_patch.text)
            self.assertEqual(r_valid_queued_patch.json()["state"], "queued")
            self.assertEqual(
                r_valid_queued_patch.json()["platform_payload"]["description"],
                updated_valid_summary,
            )

            # 5. Now simulate "Lưu nháp" flow: cancel queued job first -> target unlocks to draft -> empty summary saves cleanly!
            r_cancel = asyncio.run(
                _asgi_request(
                    app,
                    "POST",
                    f"/api/admin/social/jobs/{scheduled_job_id}/cancel",
                )
            )
            self.assertEqual(r_cancel.status_code, 200, r_cancel.text)

            r_draft_empty_desc = asyncio.run(
                _asgi_request(
                    app,
                    "PATCH",
                    f"/api/admin/social/targets/{tid}",
                    json_body={
                        "social_account_id": zalo_acc_id,
                        "platform_payload": {
                            "title": "Bài hẹn giờ chuyển về nháp",
                            "description": "",
                            "body_text": "Đã hủy hẹn giờ để lưu nháp với tóm tắt để trống.",
                            "status": "hide",
                        },
                    },
                )
            )
            self.assertEqual(r_draft_empty_desc.status_code, 200, r_draft_empty_desc.text)
            self.assertEqual(r_draft_empty_desc.json()["state"], "draft")
            self.assertEqual(r_draft_empty_desc.json()["platform_payload"]["description"], "")
            self.assertIsNone(r_draft_empty_desc.json().get("active_job"))

            r_final_post = asyncio.run(_asgi_request(app, "GET", f"/api/admin/social/posts/{pid}"))
            self.assertEqual(r_final_post.json()["state"], "draft")
            self.assertIsNone(r_final_post.json()["scheduled_at"])
            self.assertEqual(r_final_post.json()["targets"][0]["platform_payload"]["description"], "")


if __name__ == "__main__":
    unittest.main()
