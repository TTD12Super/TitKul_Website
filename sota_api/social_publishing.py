from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pymysql
from fastapi import APIRouter, Body, Depends, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool

from ai_provider import public_ai_settings
from social_activity_monitor import create_social_activity_monitor_router
from social_providers.tiktok import clear_tiktok_client_token_cache
from social_video_probe import probe_video_file, validate_video_for_platform
from tiktok_media_reshape import (
    TIKTOK_IMAGE_RESHAPE_MODES,
    TIKTOK_VIDEO_RESHAPE_MODES,
    reshape_image_for_tiktok,
    reshape_video_for_tiktok,
)
from social_config_store import (
    get_public_social_provider_config,
    save_social_provider_config,
    social_cfg,
)
from social_providers import (
    ALL_SOCIAL_PLATFORMS,
    OAUTH_PLATFORMS,
    SecretStr,
    SocialAccount,
    build_public_media_url,
    derive_zalo_oa_description,
    derive_zalo_oa_title,
    env_bool,
    get_oauth_redirect_allowlist,
    get_real_social_provider,
    get_social_media_public_base_url,
    get_social_provider,
    get_verified_tiktok_prefixes,
    is_public_https_url,
    safe_download_public_image_bytes,
    verify_tiktok_webhook_signature,
)
from social_security import (
    SocialAPIError,
    active_encryption_key_version,
    decrypt_social_secret,
    encrypt_social_secret,
    ensure_social_encryption_key,
    format_utc_iso8601,
    generate_one_time_token,
    generate_pkce_pair,
    has_encryption_key_configured,
    hash_one_time_token,
    parse_iso8601_to_utc,
    redact_sensitive_text,
    sanitize_audit_details,
    utc_now,
    verify_media_delivery_token,
)
from thumb_service import lstat_regular_file, read_regular_file_nofollow
from social_ai import (
    SOCIAL_AI_ACQUIRE_TIMEOUT_SECONDS,
    SOCIAL_AI_EXECUTOR,
    SOCIAL_AI_SEMAPHORE,
    create_social_ai_router,
    get_social_image_ai_status,
)
from social_share_page import create_social_share_router
from social_worker import (
    WORKER_QUEUE_ALL,
    WORKER_QUEUE_GENERAL,
    WORKER_QUEUE_TIKTOK,
    WORKER_QUEUE_TIKTOK_PRIORITY,
    build_job_queue_sql_filter,
    lock_social_post_hierarchy_root,
    read_worker_heartbeat,
    reconcile_social_post_state,
    resolve_worker_heartbeat_path,
    run_db_tx_with_deadlock_retry,
)


# Explicitly excludes "user", "excel", and "file" buckets for security isolation.
SOCIAL_ALLOWED_MEDIA_BUCKETS = frozenset({
    "social",
    "product",
    "news",
    "photo",
    "gallery",
    "static",
    "seopage",
})

SOCIAL_MEDIA_TYPES: dict[str, tuple[str, str]] = {
    ".jpg": ("image/jpeg", "image"),
    ".jpeg": ("image/jpeg", "image"),
    ".png": ("image/png", "image"),
    ".gif": ("image/gif", "image"),
    ".webp": ("image/webp", "image"),
    ".mp4": ("video/mp4", "video"),
    ".webm": ("video/webm", "video"),
    ".mov": ("video/quicktime", "video"),
}

POST_STATES = frozenset({
    "draft",
    "ready",
    "scheduled",
    "publishing",
    "published",
    "partial",
    "failed",
    "cancelled",
})

TARGET_STATES = frozenset({
    "draft",
    "queued",
    "publishing",
    "published",
    "queued_in_inbox",
    "failed",
    "delete_queued",
    "deleted",
    "manual_share_required",
    "manually_shared",
    "unsupported",
})

FORBIDDEN_CREDENTIAL_KEYS = frozenset({
    "password",
    "passwd",
    "pwd",
    "zalo_password",
    "facebook_password",
    "tiktok_password",
    "phone",
    "phone_number",
    "phonenumber",
    "sdt",
    "so_dien_thoai",
    "access_token",
    "refresh_token",
    "page_access_token",
    "user_access_token",
    "client_secret",
    "app_secret",
    "secret_key",
    "cookie",
    "cookies",
    "session_cookie",
    "login_session",
})

FORBIDDEN_ARBITRARY_ID_KEYS = frozenset({
    "page_id",
    "oa_id",
    "open_id",
    "external_account_id",
    "social_account_id",
    "account_id",
})

SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}\.[A-Za-z0-9]{2,5}$")
DATA_URI_RE = re.compile(r"(?i)\bdata:(?:image|video|audio|application)/[a-z0-9.+-]+;base64,")
OAUTH_STATE_TTL_MINUTES = 10
MAX_MEDIA_ITEMS_PER_POST = 10
MAX_TIKTOK_PHOTO_ITEMS = 35
MAX_IMAGE_PIXELS = 20_000_000


def _assert_no_forbidden_credentials(obj: Any, depth: int = 0) -> None:
    if depth > 8:
        raise SocialAPIError(422, "payload_too_deep", "Cấu trúc dữ liệu lồng nhau vượt giới hạn cho phép.")
    if isinstance(obj, dict):
        for raw_key, val in obj.items():
            key_norm = str(raw_key).strip().lower()
            if key_norm in FORBIDDEN_CREDENTIAL_KEYS:
                raise SocialAPIError(
                    status_code=422,
                    code="forbidden_credential_field",
                    message="Hệ thống không nhận số điện thoại, mật khẩu hoặc token/cookie tài khoản mạng xã hội.",
                    retryable=False,
                )
            _assert_no_forbidden_credentials(val, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            _assert_no_forbidden_credentials(item, depth + 1)
    elif isinstance(obj, str):
        if DATA_URI_RE.search(obj):
            raise SocialAPIError(
                status_code=422,
                code="data_uri_forbidden",
                message="Không lưu trực tiếp data URI/base64 trong bài viết; hãy tải tệp lên kho media trước.",
                retryable=False,
            )


def _assert_no_arbitrary_target_ids(payload: dict[str, Any], *, platform: str) -> None:
    for raw_key in payload:
        if str(raw_key).strip().lower() in FORBIDDEN_ARBITRARY_ID_KEYS:
            raise SocialAPIError(
                status_code=422,
                code="arbitrary_external_id_forbidden",
                message="Không được gửi tùy ý Page ID / OA ID trong payload; kênh đích gắn cố định với tài khoản đã kết nối.",
                retryable=False,
                platform=platform,
            )


def _verify_media_magic(suffix: str, content: bytes) -> None:
    if not content:
        raise SocialAPIError(422, "empty_media_file", "Tệp media rỗng hoặc bị hỏng.")
    ok = False
    if suffix in {".jpg", ".jpeg"}:
        ok = content.startswith(b"\xff\xd8\xff")
    elif suffix == ".png":
        ok = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif suffix == ".gif":
        ok = content.startswith((b"GIF87a", b"GIF89a"))
    elif suffix == ".webp":
        ok = len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    elif suffix == ".mp4":
        ok = len(content) > 12 and content[4:8] == b"ftyp"
    elif suffix == ".webm":
        ok = content.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in content[:4096]
    elif suffix == ".mov":
        ok = len(content) >= 16 and content[4:8] == b"ftyp" and b"qt  " in content[8:64]
    if not ok:
        raise SocialAPIError(
            status_code=422,
            code="invalid_media_signature",
            message="Nội dung thực tế của tệp media không khớp với định dạng ảnh/video cho phép.",
            retryable=False,
        )


def validate_social_media_items(
    items: list[dict[str, Any]],
    *,
    safe_upload_path_fn: Callable[[str, Any], Path | None],
    max_items: int = MAX_MEDIA_ITEMS_PER_POST,
) -> list[dict[str, Any]]:
    eff_max = max(1, int(max_items))
    if len(items) > eff_max:
        raise SocialAPIError(
            status_code=422,
            code="too_many_media_items",
            message=f"Mỗi bài đăng tối đa {eff_max} tệp media.",
            retryable=False,
        )

    validated: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for raw_item in items:
        if not isinstance(raw_item, dict):
            raise SocialAPIError(422, "invalid_media_item", "Mục media không đúng định dạng đối tượng.")
        _assert_no_forbidden_credentials(raw_item)
        allowed_item_keys = {"bucket", "filename", "alt_text", "caption", "role"}
        extra_keys = set(raw_item.keys()) - allowed_item_keys
        if extra_keys:
            raise SocialAPIError(
                status_code=422,
                code="invalid_media_item",
                message="Mục media chỉ chấp nhận bucket, filename, caption, alt_text và role từ kho media hiện hành.",
                retryable=False,
            )

        bucket = str(raw_item.get("bucket") or "").strip()
        filename = str(raw_item.get("filename") or "").strip()
        role_raw = raw_item.get("role")
        if role_raw is not None:
            if not isinstance(role_raw, str) or role_raw not in {"attachment", "video_cover"}:
                raise SocialAPIError(422, "invalid_media_role", "Trường role của media không hợp lệ.", retryable=False)
            item_role = "video_cover" if role_raw == "video_cover" else None
        else:
            item_role = None
        alt_text_raw = raw_item.get("alt_text")
        if alt_text_raw is not None and (not isinstance(alt_text_raw, str) or "\x00" in alt_text_raw):
            raise SocialAPIError(422, "invalid_media_item", "Trường alt_text của media không hợp lệ.", retryable=False)
        alt_text = alt_text_raw.strip()[:300] if isinstance(alt_text_raw, str) and alt_text_raw.strip() else None

        caption_raw = raw_item.get("caption")
        if caption_raw is not None:
            if not isinstance(caption_raw, str) or "\x00" in caption_raw:
                raise SocialAPIError(422, "invalid_media_item", "Chú thích ảnh (caption) phải là chuỗi văn bản.", retryable=False)
            collapsed_cap = " ".join(caption_raw.split())
            if len(collapsed_cap) > 300:
                raise SocialAPIError(422, "caption_too_long", "Chú thích riêng từng ảnh tối đa 300 ký tự.", retryable=False)
            caption = collapsed_cap if collapsed_cap else None
        else:
            caption = None

        if bucket not in SOCIAL_ALLOWED_MEDIA_BUCKETS:
            raise SocialAPIError(
                status_code=422,
                code="disallowed_media_bucket",
                message=f"Kho media '{redact_sensitive_text(bucket, 30)}' không được phép dùng cho bài đăng mạng xã hội.",
                retryable=False,
            )

        if not filename or filename.startswith("data:") or not SAFE_FILENAME_RE.fullmatch(filename):
            raise SocialAPIError(
                status_code=422,
                code="invalid_media_filename",
                message="Tên tệp media không hợp lệ.",
                retryable=False,
            )

        suffix = Path(filename).suffix.lower()
        type_entry = SOCIAL_MEDIA_TYPES.get(suffix)
        if type_entry is None:
            raise SocialAPIError(
                status_code=422,
                code="unsupported_media_extension",
                message="Định dạng tệp media không được hỗ trợ cho đăng bài mạng xã hội.",
                retryable=False,
            )
        mime_type, media_kind = type_entry

        resolved_path = safe_upload_path_fn(bucket, filename)
        if resolved_path is None:
            raise SocialAPIError(
                status_code=422,
                code="media_file_not_found",
                message=f"Không tìm thấy tệp media hợp lệ trong kho upload/{bucket}/{filename}.",
                retryable=False,
            )

        try:
            lstat_regular_file(resolved_path, not_found_detail="Không tìm thấy tệp media")
            if media_kind == "video":
                # Video can be gigabytes. Signature validation only needs the header.
                with resolved_path.open("rb") as media_file:
                    content = media_file.read(4096)
            else:
                content = read_regular_file_nofollow(resolved_path, not_found_detail="Không tìm thấy tệp media")
        except Exception as exc:
            raise SocialAPIError(
                status_code=422,
                code="media_file_unreadable",
                message="Tệp media không tồn tại hoặc là symbolic link bị từ chối.",
                retryable=False,
            ) from exc

        _verify_media_magic(suffix, content)

        width: int | None = None
        height: int | None = None
        duration_sec: float | None = None
        video_codec: str | None = None
        file_size_bytes = 0
        file_sha256 = ""

        if media_kind == "video":
            if item_role == "video_cover":
                raise SocialAPIError(422, "invalid_video_cover", "Ảnh bìa đại diện cho video phải là tệp hình ảnh.", retryable=False)
            vmeta = probe_video_file(resolved_path)
            width = vmeta.width
            height = vmeta.height
            duration_sec = round(vmeta.duration_sec, 2)
            video_codec = vmeta.video_codec
            file_size_bytes = vmeta.size_bytes
            sha = hashlib.sha256()
            with resolved_path.open("rb") as vf:
                while True:
                    vchunk = vf.read(1024 * 1024)
                    if not vchunk:
                        break
                    sha.update(vchunk)
            file_sha256 = sha.hexdigest()
        else:
            try:
                Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(io.BytesIO(content)) as img:
                        img.verify()
                    with Image.open(io.BytesIO(content)) as img2:
                        width, height = int(img2.width), int(img2.height)
            except Exception as exc:
                raise SocialAPIError(
                    status_code=422,
                    code="corrupt_image_media",
                    message="Tệp ảnh bị lỗi hoặc vượt giới hạn điểm ảnh an toàn.",
                    retryable=False,
                ) from exc
            if not width or not height or width < 1 or height < 1:
                raise SocialAPIError(422, "invalid_image_dimensions", "Kích thước ảnh media không hợp lệ.")
            file_size_bytes = len(content)
            file_sha256 = hashlib.sha256(content).hexdigest()

        pair = (bucket, filename)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        entry_dict: dict[str, Any] = {
            "media_id": f"{bucket}/{filename}",
            "bucket": bucket,
            "filename": filename,
            "path": f"upload/{bucket}/{filename}",
            "media_kind": media_kind,
            "mime_type": mime_type,
            "size_bytes": file_size_bytes,
            "sha256": file_sha256,
            "width": width,
            "height": height,
            "alt_text": alt_text,
            "caption": caption,
        }
        if item_role:
            entry_dict["role"] = item_role
        if duration_sec is not None:
            entry_dict["duration_sec"] = duration_sec
        if video_codec is not None:
            entry_dict["video_codec"] = video_codec
        validated.append(entry_dict)

    videos = [m for m in validated if m["media_kind"] == "video"]
    video_covers = [m for m in validated if m.get("role") == "video_cover"]
    gallery_images = [m for m in validated if m["media_kind"] == "image" and m.get("role") != "video_cover"]
    if len(videos) > 1:
        raise SocialAPIError(422, "multiple_videos_forbidden", "Mỗi bài đăng chỉ hỗ trợ đính kèm tối đa 1 tệp video.", retryable=False)
    if len(video_covers) > 1:
        raise SocialAPIError(422, "multiple_video_covers_forbidden", "Mỗi video chỉ gắn tối đa 1 ảnh bìa đại diện.", retryable=False)
    if videos and gallery_images:
        raise SocialAPIError(
            422,
            "mixed_image_and_video_forbidden",
            "Không kết hợp chung bộ ảnh bài viết với video trong cùng một bài đăng (mục Video tách biệt với mục Hình ảnh; bạn chỉ có thể gắn 1 ảnh bìa đại diện trong mục Video).",
            retryable=False,
        )
    if video_covers and not videos:
        raise SocialAPIError(
            422,
            "orphan_video_cover_forbidden",
            "Không thể gửi ảnh bìa video khi bài viết không có tệp video đính kèm.",
            retryable=False,
        )
    return validated


def write_social_audit_log(
    conn: pymysql.Connection,
    *,
    table_name_fn: Callable[[str], str],
    actor_admin_id: int | None,
    actor_label: str | None,
    action: str,
    object_type: str,
    object_id: int = 0,
    platform: str | None = None,
    result_code: str = "ok",
    details: dict[str, Any] | None = None,
) -> None:
    audit_table = table_name_fn("social_audit_logs")
    safe_label = redact_sensitive_text(actor_label, 180) if actor_label else None
    safe_action = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(action or "unknown"))[:64]
    safe_obj_type = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(object_type or "unknown"))[:40]
    safe_platform = str(platform).strip()[:32] if platform else None
    safe_result = re.sub(r"[^A-Za-z0-9_.:-]", "_", str(result_code or "ok"))[:64]
    details_json = sanitize_audit_details(details)
    now = utc_now()
    with conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO `{audit_table}` "
            "(`actor_admin_id`, `actor_label`, `action`, `object_type`, `object_id`, `platform`, `result_code`, `details_json`, `created_at`) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                int(actor_admin_id) if actor_admin_id is not None else None,
                safe_label,
                safe_action,
                safe_obj_type,
                max(0, int(object_id or 0)),
                safe_platform,
                safe_result,
                details_json,
                now,
            ),
        )


def _account_aad(platform: str, external_account_id: str, token_kind: str) -> str:
    return f"social_account:{platform}:{external_account_id}:{token_kind}"


def _oauth_state_aad(platform: str, state_hash: str) -> str:
    return f"oauth_state:{platform}:{state_hash}"


def _parse_json_list(raw: Any) -> list[Any]:
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            val = json.loads(raw)
            return val if isinstance(val, list) else []
        except json.JSONDecodeError:
            return []
    return []


def _parse_json_dict(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            val = json.loads(raw)
            return val if isinstance(val, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _serialize_account_row(row: dict[str, Any]) -> dict[str, Any]:
    platform = str(row["platform"])
    scopes = [str(s) for s in _parse_json_list(row.get("granted_scopes")) if str(s).strip()]
    stored_caps = _parse_json_dict(row.get("capabilities_json"))

    acc_obj = SocialAccount(
        id=int(row["id"]),
        platform=platform,
        external_account_id=str(row["external_account_id"]),
        display_name=str(row.get("display_name") or ""),
        status=str(row.get("status") or "connected"),
        granted_scopes=tuple(scopes),
        capabilities=stored_caps,
    )
    try:
        provider = get_real_social_provider(platform)
        live_caps = provider.capabilities(acc_obj).to_dict()
    except SocialAPIError:
        live_caps = stored_caps

    merged_caps = {**stored_caps, **live_caps}
    return {
        "id": int(row["id"]),
        "platform": platform,
        "external_account_id": str(row["external_account_id"]),
        "display_name": str(row.get("display_name") or ""),
        "status": str(row.get("status") or "connected"),
        "is_active": bool(int(row.get("is_active") or 0)),
        "granted_scopes": scopes,
        "has_access_token": bool(row.get("has_access_token") or row.get("access_token_ciphertext")),
        "has_refresh_token": bool(row.get("has_refresh_token") or row.get("refresh_token_ciphertext")),
        "access_token_expires_at": format_utc_iso8601(row.get("access_token_expires_at")),
        "refresh_token_expires_at": format_utc_iso8601(row.get("refresh_token_expires_at")),
        "token_key_version": int(row.get("token_key_version") or 1),
        "capabilities": merged_caps,
        "connected_by_admin_id": int(row.get("connected_by_admin_id") or 0),
        "created_at": format_utc_iso8601(row.get("created_at")),
        "updated_at": format_utc_iso8601(row.get("updated_at")),
        "last_checked_at": format_utc_iso8601(row.get("last_checked_at")),
        "last_error_code": row.get("last_error_code"),
    }


def _serialize_target_row(row: dict[str, Any]) -> dict[str, Any]:
    social_acc_id = int(row.get("social_account_id") or 0)
    raw_sync_summary = row.get("last_sync_summary_json")
    sync_summary = _parse_json_dict(raw_sync_summary) if raw_sync_summary else None
    return {
        "id": int(row["id"]),
        "post_id": int(row["post_id"]),
        "platform": str(row["platform"]),
        "social_account_id": social_acc_id if social_acc_id > 0 else 0,
        "account_display_name": row.get("account_display_name"),
        "account_external_id": row.get("account_external_id"),
        "account_status": row.get("account_status"),
        "platform_payload": _parse_json_dict(row.get("platform_payload_json")),
        "state": str(row.get("state") or "draft"),
        "external_post_id": row.get("external_post_id"),
        "external_url": row.get("external_url"),
        "provider_publish_id": row.get("provider_publish_id"),
        "published_at": format_utc_iso8601(row.get("published_at")),
        "manually_shared_at": format_utc_iso8601(row.get("manually_shared_at")),
        "manually_shared_by": row.get("manually_shared_by"),
        "last_attempt_at": format_utc_iso8601(row.get("last_attempt_at")),
        "attempt_count": int(row.get("attempt_count") or 0),
        "last_error_code": row.get("last_error_code"),
        "last_error_message": row.get("last_error_message"),
        "target_version": int(row.get("target_version") or 1),
        "last_synced_at": format_utc_iso8601(row.get("last_synced_at")),
        "remote_deleted_at": format_utc_iso8601(row.get("remote_deleted_at")),
        "last_sync_summary": sync_summary,
        "created_at": format_utc_iso8601(row.get("created_at")),
        "updated_at": format_utc_iso8601(row.get("updated_at")),
    }


def _serialize_post_row(row: dict[str, Any], targets: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "title": row.get("title"),
        "body_text": str(row.get("body_text") or ""),
        "media": _parse_json_list(row.get("media_json")),
        "state": str(row.get("state") or "draft"),
        "scheduled_at": format_utc_iso8601(row.get("scheduled_at")),
        "scheduled_timezone": row.get("scheduled_timezone"),
        "created_by_admin_id": int(row.get("created_by_admin_id") or 0),
        "updated_by_admin_id": int(row.get("updated_by_admin_id") or 0),
        "created_at": format_utc_iso8601(row.get("created_at")),
        "updated_at": format_utc_iso8601(row.get("updated_at")),
        "targets": targets,
    }


def _encode_post_cursor(created_at: datetime | str, post_id: int) -> str:
    iso = format_utc_iso8601(created_at) or ""
    raw = json.dumps({"c": iso, "i": int(post_id)}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode_post_cursor(cursor: str) -> tuple[datetime, int]:
    clean = cursor.strip()
    padding = "=" * (-len(clean) % 4)
    try:
        decoded = base64.urlsafe_b64decode((clean + padding).encode("ascii"))
        obj = json.loads(decoded.decode("utf-8"))
        if not isinstance(obj, dict) or "c" not in obj or "i" not in obj:
            raise ValueError("invalid cursor structure")
        dt, _ = parse_iso8601_to_utc(str(obj["c"]), field_name="cursor")
        pid = int(obj["i"])
        if pid < 1:
            raise ValueError("invalid cursor id")
        return dt, pid
    except SocialAPIError as exc:
        raise SocialAPIError(422, "invalid_cursor", "Tham số phân trang cursor không hợp lệ.") from exc
    except Exception as exc:
        raise SocialAPIError(422, "invalid_cursor", "Tham số phân trang cursor không hợp lệ.") from exc


def _resolve_oauth_callback_uri(request: Request, platform: str) -> str:
    base = (social_cfg("API_PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL", "").strip()).rstrip("/")
    is_prod = os.getenv("APP_ENV", "").strip().lower() == "production"
    if is_prod and not is_public_https_url(base):
        raise SocialAPIError(
            status_code=503,
            code="callback_base_url_unconfigured",
            message="Production yêu cầu cấu hình API_PUBLIC_BASE_URL hoặc PUBLIC_BASE_URL HTTPS cho OAuth callback.",
            platform=platform,
        )
    if not base:
        base = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
    return f"{base}/api/social/oauth/{platform}/callback"


def _append_safe_query(base_url: str, extra_params: dict[str, str]) -> str:
    parsed = urllib.parse.urlsplit(base_url)
    existing = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    filtered = [(k, v) for (k, v) in existing if not k.startswith("social_oauth") and k not in {"platform", "error_code", "accounts"}]
    for k, v in extra_params.items():
        filtered.append((k, v))
    new_query = urllib.parse.urlencode(filtered)
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, ""))


def _oauth_callback_response(
    request: Request,
    *,
    redirect_after: str | None,
    platform: str,
    ok: bool,
    code: str,
    message: str,
    connected_account_ids: list[int] | None = None,
    http_status: int = 200,
) -> RedirectResponse | JSONResponse | HTMLResponse:
    allowlist = get_oauth_redirect_allowlist()
    target_redirect: str | None = None
    if redirect_after and redirect_after in allowlist:
        target_redirect = redirect_after
    elif allowlist:
        target_redirect = allowlist[0]

    no_store_headers = {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
    }

    if target_redirect:
        safe_params = {
            "social_oauth": "connected" if ok else "error",
            "platform": platform,
        }
        if ok:
            safe_params["accounts"] = str(len(connected_account_ids or []))
        else:
            safe_params["error_code"] = re.sub(r"[^a-z0-9_]", "_", code.lower())[:64]
        return RedirectResponse(
            url=_append_safe_query(target_redirect, safe_params),
            status_code=302,
            headers=no_store_headers,
        )

    accept = (request.headers.get("accept") or "").lower()
    safe_msg = redact_sensitive_text(message, 240)
    if "text/html" in accept and "application/json" not in accept:
        title_txt = "Kết nối thành công" if ok else "Kết nối không thành công"
        escaped_title = html.escape(title_txt)
        escaped_platform = html.escape(platform)
        escaped_code = html.escape(code)
        escaped_msg = html.escape(safe_msg)
        html_body = (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            f"<title>{escaped_title}</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:520px;margin:48px auto;padding:24px;"
            "border:1px solid #ddd;border-radius:10px;line-height:1.5}code{background:#f5f5f5;padding:2px 6px;border-radius:4px}</style>"
            f"</head><body><h2>{escaped_title}</h2>"
            f"<p>Nền tảng: <code>{escaped_platform}</code></p>"
            f"<p>Mã trạng thái: <code>{escaped_code}</code></p>"
            f"<p>{escaped_msg}</p></body></html>"
        )
        return HTMLResponse(
            content=html_body,
            status_code=http_status,
            headers={
                **no_store_headers,
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
            },
        )

    return JSONResponse(
        status_code=http_status,
        content={
            "status": "connected" if ok else "error",
            "platform": platform,
            "code": code,
            "message": safe_msg,
            "detail": safe_msg,
            "retryable": False,
            "connected_account_ids": connected_account_ids or [],
        },
        headers=no_store_headers,
    )


class OAuthStartPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_after: str | None = Field(default=None, max_length=500)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class SocialPostCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=300)
    body_text: str = Field(..., min_length=1, max_length=20000)
    media: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_TIKTOK_PHOTO_ITEMS)
    state: str = Field(default="draft", max_length=32)
    scheduled_at: str | None = Field(default=None, max_length=64)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class SocialPostPatchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=300)
    body_text: str | None = Field(default=None, min_length=1, max_length=20000)
    media: list[dict[str, Any]] | None = Field(default=None, max_length=MAX_TIKTOK_PHOTO_ITEMS)
    state: str | None = Field(default=None, max_length=32)
    scheduled_at: str | None = Field(default=None, max_length=64)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class SocialTargetCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: str = Field(..., min_length=2, max_length=32)
    social_account_id: int | None = Field(default=None, ge=0)
    platform_payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class SocialTargetPatchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform_payload: dict[str, Any] = Field(...)
    social_account_id: int | None = Field(default=None, ge=0)
    expected_target_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{8,191}$")


class TargetPublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=191)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class PostScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: str = Field(..., min_length=10, max_length=64)
    confirmed: bool = False
    target_ids: list[int] | None = Field(default=None, max_length=20)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = True
    idempotency_key: str | None = Field(default=None, max_length=191)
    force_republish: bool = False
    expected_target_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=191)
    expected_target_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetEditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform_payload: dict[str, Any] | None = None
    confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=191)
    expected_target_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_target_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TikTokReshapeMediaPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bucket: str = Field(..., min_length=1, max_length=32)
    filename: str = Field(..., min_length=3, max_length=210)
    media_kind: str = Field(..., min_length=3, max_length=16)
    mode: str = Field(default="keep", min_length=2, max_length=32)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class SocialProviderConfigSavePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    social_media_public_base_url: str | None = Field(default=None, max_length=500)
    api_public_base_url: str | None = Field(default=None, max_length=500)
    oauth_redirect_allowlist: str | None = Field(default=None, max_length=1500)

    zalo_app_id: str | None = Field(default=None, max_length=128)
    zalo_app_secret: str | None = Field(default=None, max_length=2048)
    clear_zalo_app_secret: bool = False

    meta_app_id: str | None = Field(default=None, max_length=128)
    meta_app_secret: str | None = Field(default=None, max_length=2048)
    clear_meta_app_secret: bool = False
    meta_delete_api_approved: bool | None = None

    tiktok_env_mode: str | None = Field(default=None, max_length=32)
    tiktok_client_key: str | None = Field(default=None, max_length=128)
    tiktok_client_secret: str | None = Field(default=None, max_length=2048)
    clear_tiktok_client_secret: bool = False
    tiktok_prod_client_key: str | None = Field(default=None, max_length=128)
    tiktok_prod_client_secret: str | None = Field(default=None, max_length=2048)
    clear_tiktok_prod_client_secret: bool = False
    tiktok_sandbox_client_key: str | None = Field(default=None, max_length=128)
    tiktok_sandbox_client_secret: str | None = Field(default=None, max_length=2048)
    clear_tiktok_sandbox_client_secret: bool = False
    tiktok_webhook_secret: str | None = Field(default=None, max_length=2048)
    clear_tiktok_webhook_secret: bool = False
    tiktok_oauth_scopes: str | None = Field(default=None, max_length=300)
    tiktok_audit_approved: bool | None = None
    tiktok_verified_media_prefixes: str | None = Field(default=None, max_length=1500)

    r2_endpoint_url: str | None = Field(default=None, max_length=500)
    r2_bucket_name: str | None = Field(default=None, max_length=63)
    r2_access_key_id: str | None = Field(default=None, max_length=512)
    clear_r2_access_key_id: bool = False
    r2_secret_access_key: str | None = Field(default=None, max_length=512)
    clear_r2_secret_access_key: bool = False

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class ManualAccountTokenPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: str = Field(..., min_length=1, max_length=32)
    access_token: str = Field(..., min_length=8, max_length=8192)
    refresh_token: str | None = Field(default=None, max_length=8192)
    external_account_id: str | None = Field(default=None, max_length=191)
    display_name: str | None = Field(default=None, max_length=255)
    granted_scopes: list[str] = Field(default_factory=list, max_length=50)
    verify_online: bool = True

    @model_validator(mode="before")
    @classmethod
    def _reject_password_or_phone(cls, data: Any) -> Any:
        if isinstance(data, dict):
            forbidden = {"password", "passwd", "pwd", "phone", "phone_number", "zalo_password"}
            for key in data:
                if str(key).strip().lower() in forbidden:
                    raise SocialAPIError(
                        status_code=422,
                        code="forbidden_credential_field",
                        message="Hệ thống tuyệt đối không nhận mật khẩu hoặc số điện thoại tài khoản mạng xã hội.",
                    )
        return data


def _normalize_idempotency_key(raw_key: str | None, *, default_key: str) -> str:
    if raw_key is None or not raw_key.strip():
        return default_key[:191]
    clean = raw_key.strip()
    if not IDEMPOTENCY_KEY_RE.fullmatch(clean):
        raise SocialAPIError(
            status_code=422,
            code="invalid_idempotency_key",
            message="Khóa idempotency_key phải dài 8..191 ký tự và chỉ chứa chữ, số hoặc dấu _ . : -",
        )
    return clean


def _serialize_job_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "target_id": int(row["target_id"]) if row.get("target_id") is not None else None,
        "account_id": int(row["account_id"]) if row.get("account_id") is not None else None,
        "job_type": str(row["job_type"]),
        "state": str(row["state"]),
        "available_at": format_utc_iso8601(row.get("available_at")),
        "attempt_count": int(row.get("attempt_count") or 0),
        "max_attempts": int(row.get("max_attempts") or 4),
        "lease_until": format_utc_iso8601(row.get("lease_until")),
        "locked_by": redact_sensitive_text(row.get("locked_by"), 128) if row.get("locked_by") else None,
        "idempotency_key": str(row["idempotency_key"]),
        "result": _parse_json_dict(row.get("result_json")) if row.get("result_json") else None,
        "last_error_code": redact_sensitive_text(row.get("last_error_code"), 80) if row.get("last_error_code") else None,
        "last_error_message": redact_sensitive_text(row.get("last_error_message"), 300) if row.get("last_error_message") else None,
        "created_at": format_utc_iso8601(row.get("created_at")),
        "updated_at": format_utc_iso8601(row.get("updated_at")),
    }


def _validate_zalo_personal_payload(
    payload: dict[str, Any],
    *,
    safe_upload_path_fn: Callable[[str, Any], Path | None] | None = None,
    inherited_media: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    _assert_no_forbidden_credentials(payload)
    _assert_no_arbitrary_target_ids(payload, platform="zalo_personal")
    allowed = {"caption", "note", "share_url", "hashtags", "media", "selected_media"}
    unknown = set(payload.keys()) - allowed
    if unknown:
        raise SocialAPIError(
            status_code=422,
            code="invalid_platform_payload",
            message=f"Gói chia sẻ Zalo cá nhân chứa trường không hợp lệ: {', '.join(sorted(unknown)[:5])}.",
            platform="zalo_personal",
        )
    cleaned: dict[str, Any] = {}
    if "caption" in payload and payload["caption"] is not None:
        if not isinstance(payload["caption"], str) or len(payload["caption"]) > 5000:
            raise SocialAPIError(422, "invalid_caption", "Caption Zalo cá nhân tối đa 5000 ký tự.", platform="zalo_personal")
        cleaned["caption"] = payload["caption"].strip()
    if "note" in payload and payload["note"] is not None:
        if not isinstance(payload["note"], str) or len(payload["note"]) > 500:
            raise SocialAPIError(422, "invalid_note", "Ghi chú Zalo cá nhân tối đa 500 ký tự.", platform="zalo_personal")
        cleaned["note"] = payload["note"].strip()
    if "share_url" in payload and payload["share_url"] is not None and str(payload["share_url"]).strip():
        u = str(payload["share_url"]).strip()
        if not is_public_https_url(u):
            raise SocialAPIError(
                422,
                "invalid_share_url",
                "Liên kết chia sẻ Zalo cá nhân phải là URL HTTPS công khai.",
                platform="zalo_personal",
            )
        cleaned["share_url"] = u
    if "hashtags" in payload and payload["hashtags"] is not None:
        raw_tags = payload["hashtags"]
        if not isinstance(raw_tags, list) or len(raw_tags) > 30 or any(
            not isinstance(t, str) or len(t.strip()) > 80 for t in raw_tags
        ):
            raise SocialAPIError(
                422,
                "invalid_hashtags",
                "Danh sách hashtags Zalo cá nhân không hợp lệ (tối đa 30 thẻ).",
                platform="zalo_personal",
            )
        cleaned["hashtags"] = [t.strip() for t in raw_tags if t.strip()]
    raw_media_field = payload.get("media") if "media" in payload else payload.get("selected_media")
    if raw_media_field is not None:
        if not isinstance(raw_media_field, list) or safe_upload_path_fn is None:
            raise SocialAPIError(
                422,
                "invalid_media",
                "Danh sách media riêng cho Zalo cá nhân không hợp lệ.",
                platform="zalo_personal",
            )
        allowed_raw_keys = {"bucket", "filename", "alt_text", "caption", "role"}
        persisted_meta_keys = {
            "media_id",
            "path",
            "media_kind",
            "mime_type",
            "size_bytes",
            "sha256",
            "width",
            "height",
            "duration_sec",
            "video_codec",
        }
        normalized_inputs = [
            {k: v for k, v in item.items() if k in allowed_raw_keys or k not in persisted_meta_keys}
            if isinstance(item, dict)
            else item
            for item in raw_media_field
        ]
        validated_zp = validate_social_media_items(
            normalized_inputs,
            safe_upload_path_fn=safe_upload_path_fn,
            max_items=MAX_MEDIA_ITEMS_PER_POST,
        )
        cleaned["media"] = [
            {
                "bucket": vm["bucket"],
                "filename": vm["filename"],
                "media_kind": vm["media_kind"],
                **({"caption": vm["caption"]} if vm.get("caption") else {}),
                **({"alt_text": vm["alt_text"]} if vm.get("alt_text") else {}),
                **({"role": vm["role"]} if vm.get("role") == "video_cover" else {}),
            }
            for vm in validated_zp
        ]
    elif inherited_media is not None and len(inherited_media) > MAX_MEDIA_ITEMS_PER_POST:
        raise SocialAPIError(
            status_code=422,
            code="invalid_media",
            message=f"Kênh Zalo cá nhân chỉ hỗ trợ tối đa {MAX_MEDIA_ITEMS_PER_POST} tệp đính kèm mỗi bài.",
            platform="zalo_personal",
        )
    return cleaned


def create_social_publishing_router(
    *,
    get_current_user: Callable[..., Any],
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    safe_upload_path_fn: Callable[[str, Any], Path | None],
    upload_root_fn: Callable[[], Path] | None = None,
    validate_media_bytes_fn: Callable[[str, bytes], str] | None = None,
    atomic_write_file_fn: Callable[[Path, bytes], None] | None = None,
    enforce_ai_rate_limit_fn: Callable[[int], None] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["social-publishing"])

    def _fetch_active_jobs_by_target_ids(
        conn: pymysql.Connection,
        target_ids: list[int],
    ) -> dict[int, dict[str, Any]]:
        if not target_ids:
            return {}
        t_jobs = table_name_fn("social_jobs")
        t_ph = ",".join(["%s"] * len(target_ids))
        active_by_target: dict[int, dict[str, Any]] = {}
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT id, target_id, job_type, state, available_at "
                f"FROM `{t_jobs}` "
                f"WHERE target_id IN ({t_ph}) AND state IN ('queued', 'running') "
                f"ORDER BY id DESC",
                target_ids,
            )
            for jrow in cur.fetchall():
                tid = int(jrow["target_id"])
                if tid not in active_by_target:
                    active_by_target[tid] = {
                        "job_id": int(jrow["id"]),
                        "job_type": str(jrow["job_type"]),
                        "state": str(jrow["state"]),
                        "available_at": format_utc_iso8601(jrow["available_at"])
                        if isinstance(jrow.get("available_at"), datetime)
                        else None,
                    }
        return active_by_target

    def _fetch_targets_by_post_ids(conn: pymysql.Connection, post_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        if not post_ids:
            return {}
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")
        placeholders = ",".join(["%s"] * len(post_ids))
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT t.*, a.display_name AS account_display_name, "
                f"a.external_account_id AS account_external_id, a.status AS account_status "
                f"FROM `{t_targets}` t "
                f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                f"WHERE t.post_id IN ({placeholders}) ORDER BY t.id ASC",
                post_ids,
            )
            rows = cur.fetchall()
        active_jobs_by_target = _fetch_active_jobs_by_target_ids(
            conn,
            [int(r["id"]) for r in rows],
        )
        grouped: dict[int, list[dict[str, Any]]] = {pid: [] for pid in post_ids}
        for r in rows:
            pid = int(r["post_id"])
            serialized = _serialize_target_row(r)
            serialized["active_job"] = active_jobs_by_target.get(int(r["id"]))
            grouped.setdefault(pid, []).append(serialized)
        return grouped

    def _load_active_post(conn: pymysql.Connection, post_id: int) -> dict[str, Any]:
        t_posts = table_name_fn("social_posts")
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM `{t_posts}` WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                (post_id,),
            )
            row = cur.fetchone()
        if not row:
            raise SocialAPIError(
                status_code=404,
                code="post_not_found",
                message="Không tìm thấy bài viết mạng xã hội hoặc bài viết đã bị xóa.",
            )
        return row

    def _empty_queue_stats() -> dict[str, int]:
        return {
            "queued_total": 0,
            "queued_overdue": 0,
            "running_active": 0,
            "running_lease_expired": 0,
            "failed_24h": 0,
            "dead_letter_total": 0,
        }

    def _evaluate_worker_heartbeat(
        hb: dict[str, Any] | None,
        *,
        now_epoch: float,
        default_queue: str,
    ) -> dict[str, Any]:
        worker_status = "offline"
        worker_id_out: str | None = None
        worker_pid_out: int | None = None
        age_seconds: float | None = None
        last_hb_at: str | None = None
        started_at_out: str | None = None
        hb_interval: float | None = None
        hb_lease: int | None = None
        jobs_proc_total: int | None = None
        jobs_fail_total: int | None = None
        hb_queue = default_queue

        if isinstance(hb, dict):
            raw_q = str(hb.get("queue") or "").strip().lower()
            if raw_q in {WORKER_QUEUE_ALL, WORKER_QUEUE_GENERAL, WORKER_QUEUE_TIKTOK, WORKER_QUEUE_TIKTOK_PRIORITY}:
                hb_queue = raw_q
            raw_wid = hb.get("worker_id")
            if isinstance(raw_wid, str) and raw_wid.strip():
                worker_id_out = redact_sensitive_text(raw_wid.strip(), 128)
            raw_pid = hb.get("pid")
            if isinstance(raw_pid, (int, float)) and int(raw_pid) > 0:
                worker_pid_out = int(raw_pid)
            if isinstance(hb.get("last_heartbeat_at"), str):
                last_hb_at = format_utc_iso8601(hb["last_heartbeat_at"])
            if isinstance(hb.get("started_at"), str):
                started_at_out = format_utc_iso8601(hb["started_at"])
            try:
                if hb.get("interval_seconds") is not None:
                    hb_interval = max(0.1, float(hb["interval_seconds"]))
            except (TypeError, ValueError):
                hb_interval = None
            try:
                if hb.get("lease_seconds") is not None:
                    hb_lease = max(1, int(hb["lease_seconds"]))
            except (TypeError, ValueError):
                hb_lease = None
            try:
                if hb.get("jobs_processed_total") is not None:
                    jobs_proc_total = max(0, int(hb["jobs_processed_total"]))
                if hb.get("jobs_failed_total") is not None:
                    jobs_fail_total = max(0, int(hb["jobs_failed_total"]))
            except (TypeError, ValueError):
                pass

            hb_epoch: float | None = None
            raw_epoch = hb.get("last_heartbeat_epoch")
            if isinstance(raw_epoch, (int, float)):
                hb_epoch = float(raw_epoch)
            elif last_hb_at:
                try:
                    parsed_hb_dt, _ = parse_iso8601_to_utc(last_hb_at, field_name="last_heartbeat_at")
                    hb_epoch = parsed_hb_dt.replace(tzinfo=timezone.utc).timestamp()
                except Exception:
                    hb_epoch = None
            if hb_epoch is not None:
                age_seconds = round(max(0.0, now_epoch - hb_epoch), 1)

            raw_hb_status = str(hb.get("status") or "").strip().lower()
            if raw_hb_status == "running":
                eff_interval = hb_interval if hb_interval is not None else 5.0
                fresh_threshold = max(35.0, eff_interval * 4.0)
                if age_seconds is not None and age_seconds <= fresh_threshold:
                    worker_status = "online"
                else:
                    worker_status = "stale"
            else:
                worker_status = "offline"

        return {
            "status": worker_status,
            "queue": hb_queue,
            "worker_id": worker_id_out,
            "pid": worker_pid_out,
            "age_seconds": age_seconds,
            "last_heartbeat_at": last_hb_at,
            "started_at": started_at_out,
            "interval_seconds": hb_interval,
            "lease_seconds": hb_lease,
            "jobs_processed_total": jobs_proc_total,
            "jobs_failed_total": jobs_fail_total,
        }

    def _detect_dual_worker_mode() -> tuple[bool, Path, Path]:
        mode_raw = os.getenv("SOCIAL_WORKER_MODE", "").strip().lower()
        gen_env = os.getenv("SOCIAL_WORKER_GENERAL_HEARTBEAT_PATH", "").strip()
        tk_env = os.getenv("SOCIAL_WORKER_TIKTOK_HEARTBEAT_PATH", "").strip()
        single_env = os.getenv("SOCIAL_WORKER_HEARTBEAT_PATH", "").strip()

        gen_path = Path(gen_env) if gen_env else resolve_worker_heartbeat_path(queue=WORKER_QUEUE_GENERAL)
        tk_path = Path(tk_env) if tk_env else resolve_worker_heartbeat_path(queue=WORKER_QUEUE_TIKTOK)

        if mode_raw in {"single", "all", "legacy"}:
            return False, gen_path, tk_path
        if mode_raw in {"split", "dual", "two", "multi"} or bool(gen_env) or bool(tk_env):
            return True, gen_path, tk_path
        if single_env:
            return False, gen_path, tk_path
        if gen_path.is_file() or tk_path.is_file():
            return True, gen_path, tk_path
        return False, gen_path, tk_path

    @router.get("/api/admin/social/health")
    def get_social_health(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        now = utc_now()
        now_epoch = time.time()
        t_jobs = table_name_fn("social_jobs")
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")

        dual_mode, general_hb_path, tiktok_hb_path = _detect_dual_worker_mode()

        db_connected = False
        latency_ms = 0.0
        queue_stats = _empty_queue_stats()
        per_queue_stats: dict[str, dict[str, int]] = {
            WORKER_QUEUE_GENERAL: _empty_queue_stats(),
            WORKER_QUEUE_TIKTOK: _empty_queue_stats(),
        }

        t0 = time.perf_counter()
        try:
            overdue_cutoff = now - timedelta(seconds=90)
            failed_24h_cutoff = now - timedelta(hours=24)
            with connection_factory() as conn, conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                cur.fetchone()
                t_ping = time.perf_counter()
                latency_ms = round(max(0.0, (t_ping - t0) * 1000.0), 2)
                db_connected = True
                cur.execute(
                    f"SELECT "
                    f"COALESCE(SUM(CASE WHEN `state` = 'queued' THEN 1 ELSE 0 END), 0) AS queued_total, "
                    f"COALESCE(SUM(CASE WHEN `state` = 'queued' AND `available_at` <= %s THEN 1 ELSE 0 END), 0) AS queued_overdue, "
                    f"COALESCE(SUM(CASE WHEN `state` = 'running' AND (`lease_until` IS NULL OR `lease_until` >= %s) THEN 1 ELSE 0 END), 0) AS running_active, "
                    f"COALESCE(SUM(CASE WHEN `state` = 'running' AND `lease_until` < %s THEN 1 ELSE 0 END), 0) AS running_lease_expired, "
                    f"COALESCE(SUM(CASE WHEN `state` IN ('failed', 'dead_letter') AND `updated_at` >= %s THEN 1 ELSE 0 END), 0) AS failed_24h, "
                    f"COALESCE(SUM(CASE WHEN `state` = 'dead_letter' THEN 1 ELSE 0 END), 0) AS dead_letter_total "
                    f"FROM `{t_jobs}`",
                    (overdue_cutoff, now, now, failed_24h_cutoff),
                )
                q_row = cur.fetchone() or {}
                for k in queue_stats:
                    queue_stats[k] = max(0, int(q_row.get(k) or 0))

                if dual_mode:
                    tiktok_pred = build_job_queue_sql_filter(
                        WORKER_QUEUE_TIKTOK,
                        target_alias="t",
                        account_alias="a",
                    )
                    cur.execute(
                        f"SELECT "
                        f"CASE WHEN {tiktok_pred} THEN 'tiktok' ELSE 'general' END AS queue_bucket, "
                        f"COALESCE(SUM(CASE WHEN j.`state` = 'queued' THEN 1 ELSE 0 END), 0) AS queued_total, "
                        f"COALESCE(SUM(CASE WHEN j.`state` = 'queued' AND j.`available_at` <= %s THEN 1 ELSE 0 END), 0) AS queued_overdue, "
                        f"COALESCE(SUM(CASE WHEN j.`state` = 'running' AND (j.`lease_until` IS NULL OR j.`lease_until` >= %s) THEN 1 ELSE 0 END), 0) AS running_active, "
                        f"COALESCE(SUM(CASE WHEN j.`state` = 'running' AND j.`lease_until` < %s THEN 1 ELSE 0 END), 0) AS running_lease_expired, "
                        f"COALESCE(SUM(CASE WHEN j.`state` IN ('failed', 'dead_letter') AND j.`updated_at` >= %s THEN 1 ELSE 0 END), 0) AS failed_24h, "
                        f"COALESCE(SUM(CASE WHEN j.`state` = 'dead_letter' THEN 1 ELSE 0 END), 0) AS dead_letter_total "
                        f"FROM `{t_jobs}` j "
                        f"LEFT JOIN `{t_targets}` t ON t.id = j.target_id "
                        f"LEFT JOIN `{t_accounts}` a ON a.id = COALESCE(t.social_account_id, j.account_id) "
                        f"GROUP BY queue_bucket",
                        (overdue_cutoff, now, now, failed_24h_cutoff),
                    )
                    for b_row in cur.fetchall() or []:
                        b_name = str(b_row.get("queue_bucket") or "").strip().lower()
                        if b_name in per_queue_stats:
                            for k in per_queue_stats[b_name]:
                                per_queue_stats[b_name][k] = max(0, int(b_row.get(k) or 0))
        except Exception:
            latency_ms = round(max(0.0, (time.perf_counter() - t0) * 1000.0), 2)
            db_connected = False

        alerts: list[dict[str, Any]] = []
        if not db_connected:
            alerts.append(
                {
                    "severity": "critical",
                    "code": "db_unreachable",
                    "message": "Không thể kết nối cơ sở dữ liệu hàng đợi xuất bản mạng xã hội.",
                }
            )

        affected_queues: list[str] = []
        workers_out: dict[str, dict[str, Any]] = {}

        if dual_mode:
            gen_hb_raw = read_worker_heartbeat(general_hb_path)
            if gen_hb_raw is None:
                # Backward-compatible fallback if general worker wrote to legacy path with queue='general'
                legacy_hb = read_worker_heartbeat(resolve_worker_heartbeat_path(queue=WORKER_QUEUE_ALL))
                if isinstance(legacy_hb, dict) and str(legacy_hb.get("queue") or "").strip().lower() == WORKER_QUEUE_GENERAL:
                    gen_hb_raw = legacy_hb
            tk_hb_raw = read_worker_heartbeat(tiktok_hb_path)

            gen_info = _evaluate_worker_heartbeat(gen_hb_raw, now_epoch=now_epoch, default_queue=WORKER_QUEUE_GENERAL)
            tk_info = _evaluate_worker_heartbeat(tk_hb_raw, now_epoch=now_epoch, default_queue=WORKER_QUEUE_TIKTOK)
            gen_info["service"] = "social_worker"
            tk_info["service"] = "social_worker_tiktok"
            workers_out = {
                WORKER_QUEUE_GENERAL: gen_info,
                WORKER_QUEUE_TIKTOK: tk_info,
            }

            worker_Specs = (
                (
                    WORKER_QUEUE_GENERAL,
                    "social_worker",
                    "Facebook/Zalo & tác vụ chung (general)",
                    gen_info,
                    per_queue_stats[WORKER_QUEUE_GENERAL],
                    # When Worker 2 runs in `tiktok_priority` mode and is online, it assists `general`
                    # jobs whenever TikTok is idle, so `general` is only completely blocked if Worker 2
                    # is also offline/stale or running strict `tiktok`-only mode.
                    tk_info["status"] == "online" and tk_info.get("queue") == WORKER_QUEUE_TIKTOK_PRIORITY,
                ),
                (
                    WORKER_QUEUE_TIKTOK,
                    "social_worker_tiktok",
                    "TikTok (tiktok)",
                    tk_info,
                    per_queue_stats[WORKER_QUEUE_TIKTOK],
                    False,
                ),
            )

            for q_key, svc_name, q_label, w_info, q_bucket, has_assist_backup in worker_Specs:
                w_st = w_info["status"]
                q_backlog = q_bucket["queued_total"] + q_bucket["running_lease_expired"]
                if w_st != "online":
                    affected_queues.append(q_key)
                if w_st == "offline":
                    if q_backlog > 0:
                        assist_note = (
                            " (social_worker_tiktok vẫn đang chạy phụ khi rảnh TikTok)"
                            if has_assist_backup
                            else ""
                        )
                        alerts.append(
                            {
                                "severity": "critical",
                                "code": f"worker_{q_key}_offline_with_queued_jobs",
                                "worker": svc_name,
                                "queue": q_key,
                                "message": (
                                    f"Tiến trình {svc_name} đang dừng (offline), hàng đợi {q_label} bị ảnh hưởng "
                                    f"với {q_backlog} tác vụ đang chờ xử lý{assist_note}."
                                ),
                            }
                        )
                    else:
                        alerts.append(
                            {
                                "severity": "warning",
                                "code": f"worker_{q_key}_offline",
                                "worker": svc_name,
                                "queue": q_key,
                                "message": (
                                    f"Tiến trình {svc_name} chưa hoạt động; hàng đợi {q_label} tạm thời chưa thể xử lý tác vụ mới."
                                ),
                            }
                        )
                elif w_st == "stale":
                    w_age = w_info["age_seconds"]
                    stale_age_txt = f"{int(round(w_age))} giây" if w_age is not None else "quá ngưỡng cho phép"
                    alerts.append(
                        {
                            "severity": "critical" if q_backlog > 0 else "warning",
                            "code": f"worker_{q_key}_heartbeat_stale",
                            "worker": svc_name,
                            "queue": q_key,
                            "message": (
                                f"Tiến trình {svc_name} mất heartbeat trong {stale_age_txt} qua "
                                f"(hàng đợi {q_label} bị ảnh hưởng)."
                            ),
                        }
                    )

            # Aggregate summary `worker` block for backward-compatible UI consumers
            statuses = {gen_info["status"], tk_info["status"]}
            if statuses == {"online"}:
                agg_worker_status = "online"
            elif statuses == {"offline"}:
                agg_worker_status = "offline"
            else:
                agg_worker_status = "stale"

            ages = [w["age_seconds"] for w in (gen_info, tk_info) if w["age_seconds"] is not None]
            hbs = [w["last_heartbeat_at"] for w in (gen_info, tk_info) if w["last_heartbeat_at"]]
            procs = [w["jobs_processed_total"] for w in (gen_info, tk_info) if w["jobs_processed_total"] is not None]
            fails = [w["jobs_failed_total"] for w in (gen_info, tk_info) if w["jobs_failed_total"] is not None]
            w_ids = [w["worker_id"] for w in (gen_info, tk_info) if w["worker_id"]]

            primary_worker_block = {
                "status": agg_worker_status,
                "mode": "dual",
                "worker_id": ", ".join(w_ids)[:128] if w_ids else None,
                "pid": gen_info["pid"] or tk_info["pid"],
                "age_seconds": max(ages) if ages else None,
                "last_heartbeat_at": max(hbs) if hbs else None,
                "started_at": gen_info["started_at"] or tk_info["started_at"],
                "interval_seconds": gen_info["interval_seconds"] or tk_info["interval_seconds"],
                "lease_seconds": gen_info["lease_seconds"] or tk_info["lease_seconds"],
                "jobs_processed_total": sum(procs) if procs else None,
                "jobs_failed_total": sum(fails) if fails else None,
            }
            any_worker_unhealthy = bool(affected_queues)
        else:
            hb = read_worker_heartbeat(resolve_worker_heartbeat_path(queue=WORKER_QUEUE_ALL))
            single_info = _evaluate_worker_heartbeat(hb, now_epoch=now_epoch, default_queue=WORKER_QUEUE_ALL)
            worker_status = single_info["status"]
            age_seconds = single_info["age_seconds"]
            pending_backlog = queue_stats["queued_total"] + queue_stats["running_lease_expired"]
            if worker_status != "online":
                affected_queues.append(WORKER_QUEUE_ALL)
            if worker_status == "offline":
                if pending_backlog > 0:
                    alerts.append(
                        {
                            "severity": "critical",
                            "code": "worker_offline_with_queued_jobs",
                            "message": (
                                f"Tiến trình nền social_worker đang dừng (offline) trong khi có "
                                f"{pending_backlog} tác vụ đang chờ xử lý trong hàng đợi."
                            ),
                        }
                    )
                else:
                    alerts.append(
                        {
                            "severity": "warning",
                            "code": "worker_offline",
                            "message": (
                                "Tiến trình nền social_worker chưa hoạt động; các bài đăng tự động và hẹn giờ sẽ "
                                "chưa thể xuất bản cho đến khi worker chạy."
                            ),
                        }
                    )
            elif worker_status == "stale":
                stale_age_txt = f"{int(round(age_seconds))} giây" if age_seconds is not None else "quá ngưỡng cho phép"
                alerts.append(
                    {
                        "severity": "critical" if pending_backlog > 0 else "warning",
                        "code": "worker_heartbeat_stale",
                        "message": (
                            f"Tiến trình nền social_worker không cập nhật nhịp tim trong {stale_age_txt} qua "
                            "(có thể bị treo hoặc quá tải)."
                        ),
                    }
                )
            primary_worker_block = {
                "status": single_info["status"],
                "worker_id": single_info["worker_id"],
                "pid": single_info["pid"],
                "age_seconds": single_info["age_seconds"],
                "last_heartbeat_at": single_info["last_heartbeat_at"],
                "started_at": single_info["started_at"],
                "interval_seconds": single_info["interval_seconds"],
                "lease_seconds": single_info["lease_seconds"],
                "jobs_processed_total": single_info["jobs_processed_total"],
                "jobs_failed_total": single_info["jobs_failed_total"],
            }
            workers_out = {
                WORKER_QUEUE_ALL: {
                    **single_info,
                    "service": "social_worker",
                }
            }
            any_worker_unhealthy = worker_status != "online"

        if queue_stats["queued_overdue"] > 0:
            if dual_mode:
                overdue_parts: list[str] = []
                if per_queue_stats[WORKER_QUEUE_GENERAL]["queued_overdue"] > 0:
                    overdue_parts.append(f"general: {per_queue_stats[WORKER_QUEUE_GENERAL]['queued_overdue']}")
                if per_queue_stats[WORKER_QUEUE_TIKTOK]["queued_overdue"] > 0:
                    overdue_parts.append(f"tiktok: {per_queue_stats[WORKER_QUEUE_TIKTOK]['queued_overdue']}")
                detail_suffix = f" ({', '.join(overdue_parts)})" if overdue_parts else ""
            else:
                detail_suffix = ""
            alerts.append(
                {
                    "severity": "critical" if (any_worker_unhealthy or queue_stats["queued_overdue"] >= 3) else "warning",
                    "code": "queue_overdue_jobs",
                    "message": (
                        f"Có {queue_stats['queued_overdue']} tác vụ xuất bản đã quá hạn chờ trên 90 giây chưa được xử lý{detail_suffix}."
                    ),
                }
            )

        if queue_stats["running_lease_expired"] > 0:
            alerts.append(
                {
                    "severity": "warning",
                    "code": "running_lease_expired",
                    "message": (
                        f"Có {queue_stats['running_lease_expired']} tác vụ đang chạy bị quá hạn phiên khóa (lease) "
                        "và đang chờ thu hồi xử lý lại."
                    ),
                }
            )

        if queue_stats["dead_letter_total"] > 0:
            alerts.append(
                {
                    "severity": "warning",
                    "code": "dead_letter_jobs",
                    "message": (
                        f"Có {queue_stats['dead_letter_total']} tác vụ thất bại vượt quá giới hạn tự thử lại (dead-letter); "
                        "hãy kiểm tra nguyên nhân và bấm Thử lại thủ công."
                    ),
                }
            )

        if db_connected and latency_ms > 500.0:
            alerts.append(
                {
                    "severity": "warning",
                    "code": "db_high_latency",
                    "message": f"Độ trễ truy vấn cơ sở dữ liệu đang cao ({latency_ms:.0f} ms > 500 ms).",
                }
            )

        if any(a["severity"] == "critical" for a in alerts):
            overall_status = "critical"
        elif alerts:
            overall_status = "degraded"
        else:
            overall_status = "healthy"

        resp_payload: dict[str, Any] = {
            "status": overall_status,
            "mode": "dual" if dual_mode else "single",
            "checked_at": format_utc_iso8601(now),
            "db": {
                "connected": db_connected,
                "latency_ms": latency_ms,
            },
            "worker": primary_worker_block,
            "workers": workers_out,
            "affected_queues": affected_queues,
            "queue": queue_stats,
            "alerts": alerts,
        }
        if dual_mode:
            resp_payload["queues"] = per_queue_stats
        return resp_payload

    @router.get("/api/admin/social/capabilities")
    def get_social_capabilities(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        media_base = get_social_media_public_base_url()
        raw_media_env = (social_cfg("SOCIAL_MEDIA_PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL", "").strip())
        redirect_allowlist = get_oauth_redirect_allowlist()
        callback_base = (social_cfg("API_PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL", "").strip()).rstrip("/")

        ai_pub = public_ai_settings()
        text_ai_configured = bool(ai_pub.get("has_api_key") and ai_pub.get("model"))
        ai_provider_name = str(ai_pub.get("provider") or "openai")
        image_ai_status = get_social_image_ai_status()

        platforms_info: dict[str, Any] = {
            "zalo_personal": {
                "platform": "zalo_personal",
                "configured": True,
                "oauth_supported": False,
                "manual_share_only": True,
                "password_login_supported": False,
                "can_publish_text": False,
                "can_publish_image": False,
                "can_publish_video": False,
                "can_upload_draft": False,
                "can_poll_status": False,
                "can_list_posts": False,
                "can_edit_post": False,
                "can_delete_post": False,
                "delete_mode": "unsupported",
                "required_scopes": [],
                "granted_scopes": [],
                "warnings": [],
                "notes": [
                    "Zalo cá nhân chỉ hỗ trợ tạo gói nội dung chia sẻ thủ công (manual_share_required) và xác nhận thủ công; tuyệt đối không dùng mật khẩu hay OAuth giả."
                ],
            }
        }
        for plat in ("zalo_oa", "facebook_page", "tiktok"):
            provider = get_social_provider(plat)
            platforms_info[plat] = provider.capabilities(None).to_dict()

        return {
            "encryption": {
                "configured": has_encryption_key_configured(),
                "active_key_version": active_encryption_key_version(),
            },
            "oauth": {
                "callback_base_https_public": is_public_https_url(callback_base),
                "redirect_allowlist_configured": bool(redirect_allowlist),
                "redirect_allowlist_count": len(redirect_allowlist),
            },
            "media": {
                "public_base_configured": bool(media_base),
                "https_public": bool(media_base and is_public_https_url(media_base)),
                "raw_configured": bool(raw_media_env),
                "allowed_buckets": sorted(SOCIAL_ALLOWED_MEDIA_BUCKETS),
            },
            "ai": {
                "text": {
                    "configured": text_ai_configured,
                    "provider": ai_provider_name,
                    "model": str(ai_pub.get("model") or ""),
                },
                "image": image_ai_status,
                "image_generation": image_ai_status,
            },
            "platforms": platforms_info,
        }

    @router.get("/api/admin/social/accounts")
    def list_social_accounts(
        platform: str | None = Query(default=None, max_length=32),
        include_disconnected: bool = Query(default=False),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []
        if platform is not None and platform.strip():
            clean_plat = platform.strip().lower()
            if clean_plat not in OAUTH_PLATFORMS:
                raise SocialAPIError(422, "invalid_platform", "Nền tảng lọc tài khoản không hợp lệ.", platform=clean_plat)
            clauses.append("`platform`=%s")
            params.append(clean_plat)
        if not include_disconnected:
            clauses.append("`is_active`=1")

        where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        t_accounts = table_name_fn("social_accounts")
        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, platform, external_account_id, display_name, status, granted_scopes, "
                f"(access_token_ciphertext IS NOT NULL AND access_token_ciphertext != '') AS has_access_token, "
                f"(refresh_token_ciphertext IS NOT NULL AND refresh_token_ciphertext != '') AS has_refresh_token, "
                f"access_token_expires_at, refresh_token_expires_at, token_key_version, capabilities_json, "
                f"connected_by_admin_id, created_at, updated_at, last_checked_at, last_error_code, is_active "
                f"FROM `{t_accounts}`{where_sql} ORDER BY id DESC",
                params,
            )
            rows = cur.fetchall()
        return {"items": [_serialize_account_row(r) for r in rows]}

    @router.get("/api/admin/social/provider-config")
    def get_social_provider_config_route(
        request: Request,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        req_base = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
        return get_public_social_provider_config(request_base_url=req_base)

    @router.put("/api/admin/social/provider-config")
    def update_social_provider_config_route(
        payload: SocialProviderConfigSavePayload,
        request: Request,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        req_base = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
        raw_dict = payload.model_dump(exclude_unset=True)
        updated_cfg = save_social_provider_config(
            raw_dict,
            is_public_https_url_fn=is_public_https_url,
            request_base_url=req_base,
        )
        clear_tiktok_client_token_cache()
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        with connection_factory() as conn:
            write_social_audit_log(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="provider_config_updated",
                object_type="social_provider_config",
                object_id=0,
                platform=None,
                result_code="saved",
                details={"updated_keys": sorted(k for k in raw_dict.keys() if "secret" not in k)},
            )
            conn.commit()
        return updated_cfg

    @router.post("/api/admin/social/accounts/manual-token", status_code=201)
    def connect_account_with_manual_token(
        payload: ManualAccountTokenPayload,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        clean_plat = payload.platform.strip().lower()
        if clean_plat == "zalo_personal":
            raise SocialAPIError(
                status_code=409,
                code="manual_share_only",
                message="Zalo cá nhân chỉ sử dụng gói chia sẻ QR di động, tuyệt đối không nhận token hay thông tin đăng nhập.",
                platform="zalo_personal",
            )
        if clean_plat not in OAUTH_PLATFORMS:
            raise SocialAPIError(
                status_code=422,
                code="unsupported_platform",
                message="Nền tảng không hợp lệ (chỉ hỗ trợ zalo_oa, facebook_page, tiktok).",
                platform=clean_plat,
            )
        if not has_encryption_key_configured():
            if os.getenv("APP_ENV", "").strip().lower() != "production":
                ensure_social_encryption_key()
        if not has_encryption_key_configured():
            raise SocialAPIError(
                status_code=503,
                code="encryption_key_missing",
                message="Chưa cấu hình SOCIAL_TOKEN_ENCRYPTION_KEY tối thiểu 32 byte để mã hóa token.",
                platform=clean_plat,
            )

        clean_access = payload.access_token.strip()
        if any(ord(ch) < 33 or ord(ch) == 127 for ch in clean_access):
            raise SocialAPIError(
                status_code=422,
                code="invalid_access_token",
                message="Access Token chứa khoảng trắng hoặc ký tự điều khiển không hợp lệ.",
                platform=clean_plat,
            )
        clean_refresh: str | None = None
        if payload.refresh_token and payload.refresh_token.strip():
            clean_refresh = payload.refresh_token.strip()
            if any(ord(ch) < 33 or ord(ch) == 127 for ch in clean_refresh):
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_refresh_token",
                    message="Refresh Token chứa ký tự không hợp lệ.",
                    platform=clean_plat,
                )

        provider = get_social_provider(clean_plat)
        ext_id = (payload.external_account_id or "").strip()[:191]
        disp_name = (payload.display_name or "").strip()[:255]
        scopes_list = [str(s).strip() for s in payload.granted_scopes if str(s).strip()]
        extra_meta: dict[str, Any] = {}

        effective_access_plain = clean_access
        if payload.verify_online:
            if clean_plat == "facebook_page" and hasattr(provider, "get_account"):
                try:
                    acct_info = provider.get_account(
                        SecretStr(clean_access),
                        preferred_external_id=ext_id or None,
                    )
                except TypeError:
                    acct_info = provider.get_account(SecretStr(clean_access))
            else:
                acct_info = provider.get_account(SecretStr(clean_access))
            ext_id = acct_info.external_account_id.strip()[:191] or ext_id
            disp_name = disp_name or acct_info.display_name.strip()[:255]
            if acct_info.account_access_token is not None:
                effective_access_plain = acct_info.account_access_token.get_secret_value()
            if not scopes_list and acct_info.granted_scopes:
                scopes_list = list(acct_info.granted_scopes)
            if acct_info.metadata:
                extra_meta = dict(acct_info.metadata)
        else:
            if not ext_id or not disp_name:
                raise SocialAPIError(
                    status_code=422,
                    code="account_identity_required",
                    message="Khi tắt kiểm tra trực tuyến, vui lòng nhập đầy đủ ID kênh (OA ID / Page ID / Open ID) và Tên hiển thị.",
                    platform=clean_plat,
                )

        if not scopes_list:
            if clean_plat == "facebook_page":
                scopes_list = ["pages_show_list", "pages_read_engagement", "pages_manage_posts"]
            elif clean_plat == "tiktok":
                scopes_list = ["user.info.basic", "video.publish", "video.upload"]

        access_ct, key_ver = encrypt_social_secret(
            effective_access_plain,
            aad_context=_account_aad(clean_plat, ext_id, "access_token"),
        )
        refresh_ct: str | None = None
        if clean_refresh:
            refresh_ct, _ = encrypt_social_secret(
                clean_refresh,
                aad_context=_account_aad(clean_plat, ext_id, "refresh_token"),
            )

        temp_acc = SocialAccount(
            id=0,
            platform=clean_plat,
            external_account_id=ext_id,
            display_name=disp_name,
            status="connected",
            granted_scopes=tuple(scopes_list),
            capabilities=extra_meta,
        )
        caps_dict = {**extra_meta, **provider.capabilities(temp_acc).to_dict()}
        caps_json = json.dumps(caps_dict, ensure_ascii=False, separators=(",", ":"))
        scopes_json = json.dumps(scopes_list, ensure_ascii=False, separators=(",", ":"))

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_accounts = table_name_fn("social_accounts")
        ts_now = utc_now()

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id FROM `{t_accounts}` WHERE platform=%s AND external_account_id=%s LIMIT 1",
                (clean_plat, ext_id),
            )
            existing = cur.fetchone()
            if existing:
                account_id = int(existing["id"])
                cur.execute(
                    f"UPDATE `{t_accounts}` SET "
                    "`display_name`=%s, `status`='connected', `granted_scopes`=%s, "
                    "`access_token_ciphertext`=%s, `refresh_token_ciphertext`=COALESCE(%s, `refresh_token_ciphertext`), "
                    "`access_token_expires_at`=NULL, "
                    "`token_key_version`=%s, `capabilities_json`=%s, `connected_by_admin_id`=%s, "
                    "`updated_at`=%s, `last_checked_at`=%s, `last_error_code`=NULL, `is_active`=1 "
                    "WHERE id=%s",
                    (
                        disp_name,
                        scopes_json,
                        access_ct,
                        refresh_ct,
                        key_ver,
                        caps_json,
                        admin_id,
                        ts_now,
                        ts_now,
                        account_id,
                    ),
                )
            else:
                cur.execute(
                    f"INSERT INTO `{t_accounts}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `refresh_token_ciphertext`, `access_token_expires_at`, "
                    "`refresh_token_expires_at`, `token_key_version`, `capabilities_json`, "
                    "`connected_by_admin_id`, `created_at`, `updated_at`, `last_checked_at`, `last_error_code`, `is_active`) "
                    "VALUES (%s, %s, %s, 'connected', %s, %s, %s, NULL, NULL, %s, %s, %s, %s, %s, %s, NULL, 1)",
                    (
                        clean_plat,
                        ext_id,
                        disp_name,
                        scopes_json,
                        access_ct,
                        refresh_ct,
                        key_ver,
                        caps_json,
                        admin_id,
                        ts_now,
                        ts_now,
                        ts_now,
                    ),
                )
                account_id = int(cur.lastrowid)

            write_social_audit_log(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="account_token_configured",
                object_type="social_account",
                object_id=account_id,
                platform=clean_plat,
                result_code="connected",
                details={
                    "external_account_id": ext_id,
                    "verified_online": bool(payload.verify_online),
                    "has_refresh_token": bool(refresh_ct),
                },
            )
            cur.execute(
                f"SELECT id, platform, external_account_id, display_name, status, granted_scopes, "
                f"1 AS has_access_token, (refresh_token_ciphertext IS NOT NULL AND refresh_token_ciphertext != '') AS has_refresh_token, "
                f"access_token_expires_at, refresh_token_expires_at, token_key_version, capabilities_json, "
                f"connected_by_admin_id, created_at, updated_at, last_checked_at, last_error_code, is_active "
                f"FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                (account_id,),
            )
            saved_row = cur.fetchone()
            conn.commit()

        return _serialize_account_row(saved_row)

    @router.post("/api/admin/social/oauth/{platform}/start")
    def start_social_oauth(
        platform: str,
        request: Request,
        payload: OAuthStartPayload | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        clean_plat = platform.strip().lower()
        if clean_plat == "zalo_personal":
            raise SocialAPIError(
                status_code=409,
                code="manual_share_only",
                message="Zalo cá nhân chỉ hỗ trợ gói chia sẻ thủ công, không hỗ trợ kết nối OAuth.",
                retryable=False,
                platform="zalo_personal",
            )
        if clean_plat not in OAUTH_PLATFORMS:
            raise SocialAPIError(
                status_code=404,
                code="unsupported_platform",
                message="Nền tảng OAuth không được hỗ trợ.",
                platform=clean_plat,
            )

        if not has_encryption_key_configured():
            if os.getenv("APP_ENV", "").strip().lower() != "production":
                ensure_social_encryption_key()
        if not has_encryption_key_configured():
            raise SocialAPIError(
                status_code=503,
                code="encryption_key_missing",
                message="Chưa cấu hình SOCIAL_TOKEN_ENCRYPTION_KEY tối thiểu 32 byte.",
                platform=clean_plat,
            )

        redirect_after = payload.redirect_after.strip() if (payload and payload.redirect_after) else None
        if redirect_after:
            allowlist = get_oauth_redirect_allowlist()
            if redirect_after not in allowlist:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_redirect_after",
                    message="URL chuyển hướng redirect_after không nằm trong SOCIAL_OAUTH_REDIRECT_ALLOWLIST.",
                    platform=clean_plat,
                )

        provider = get_social_provider(clean_plat)
        callback_uri = _resolve_oauth_callback_uri(request, clean_plat)

        raw_state, state_hash = generate_one_time_token(32)
        code_challenge: str | None = None
        verifier_ciphertext: str | None = None
        if provider.uses_pkce:
            code_verifier, code_challenge = generate_pkce_pair()
            verifier_ciphertext, _ = encrypt_social_secret(
                code_verifier,
                aad_context=_oauth_state_aad(clean_plat, state_hash),
            )

        auth_url = provider.authorization_url(raw_state, callback_uri, code_challenge=code_challenge)
        now = utc_now()
        expires_at = now + timedelta(minutes=OAUTH_STATE_TTL_MINUTES)

        t_states = table_name_fn("social_oauth_states")
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        with connection_factory() as conn, conn.cursor() as cur:
            # Purge expired OAuth states on start.
            cur.execute(f"DELETE FROM `{t_states}` WHERE expires_at < %s", (now,))
            cur.execute(
                f"INSERT INTO `{t_states}` "
                "(`state_hash`, `platform`, `admin_id`, `code_verifier_ciphertext`, `redirect_after`, `expires_at`, `consumed_at`, `created_at`) "
                "VALUES (%s, %s, %s, %s, %s, %s, NULL, %s)",
                (state_hash, clean_plat, admin_id, verifier_ciphertext, redirect_after, expires_at, now),
            )
            write_social_audit_log(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="oauth_start",
                object_type="oauth_state",
                object_id=int(cur.lastrowid or 0),
                platform=clean_plat,
                result_code="started",
                details={"expires_at": format_utc_iso8601(expires_at), "pkce": bool(provider.uses_pkce)},
            )
            conn.commit()

        return {
            "platform": clean_plat,
            "authorization_url": auth_url,
            "callback_url": callback_uri,
            "expires_at": format_utc_iso8601(expires_at),
        }

    @router.get("/api/social/oauth/{platform}/callback")
    def handle_social_oauth_callback(
        platform: str,
        request: Request,
        state: str | None = Query(default=None, max_length=256),
        code: str | None = Query(default=None, max_length=2048),
        error: str | None = Query(default=None, max_length=128),
        error_description: str | None = Query(default=None, max_length=500),
    ) -> Any:
        clean_plat = platform.strip().lower()
        if clean_plat not in OAUTH_PLATFORMS:
            return _oauth_callback_response(
                request,
                redirect_after=None,
                platform=clean_plat or "unknown",
                ok=False,
                code="unsupported_platform",
                message="Nền tảng OAuth không được hỗ trợ.",
                http_status=404,
            )

        if not state or len(state.strip()) < 16:
            return _oauth_callback_response(
                request,
                redirect_after=None,
                platform=clean_plat,
                ok=False,
                code="oauth_state_invalid",
                message="Tham số state OAuth bị thiếu hoặc không hợp lệ.",
                http_status=400,
            )

        state_hash = hash_one_time_token(state.strip())
        now = utc_now()
        t_states = table_name_fn("social_oauth_states")

        # Atomically validate and consume the one-time state in its own committed transaction
        # so replays are impossible even if subsequent token exchange fails.
        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, platform, admin_id, code_verifier_ciphertext, redirect_after, expires_at, consumed_at "
                f"FROM `{t_states}` WHERE state_hash=%s LIMIT 1",
                (state_hash,),
            )
            state_row = cur.fetchone()
            if not state_row:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=None,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=0,
                    platform=clean_plat,
                    result_code="oauth_state_not_found",
                )
                conn.commit()
                return _oauth_callback_response(
                    request,
                    redirect_after=None,
                    platform=clean_plat,
                    ok=False,
                    code="oauth_state_invalid",
                    message="Phiên OAuth không hợp lệ hoặc không tồn tại.",
                    http_status=400,
                )

            redirect_after = str(state_row["redirect_after"]) if state_row.get("redirect_after") else None
            state_id = int(state_row["id"])
            admin_id = int(state_row["admin_id"])
            expires_val = state_row["expires_at"]
            if isinstance(expires_val, str):
                expires_dt = datetime.fromisoformat(expires_val.replace("Z", ""))
            else:
                expires_dt = expires_val

            if str(state_row["platform"]) != clean_plat:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=state_id,
                    platform=clean_plat,
                    result_code="oauth_state_platform_mismatch",
                )
                conn.commit()
                return _oauth_callback_response(
                    request,
                    redirect_after=redirect_after,
                    platform=clean_plat,
                    ok=False,
                    code="oauth_state_invalid",
                    message="Phiên OAuth không khớp với nền tảng callback.",
                    http_status=400,
                )

            if state_row.get("consumed_at") is not None:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=state_id,
                    platform=clean_plat,
                    result_code="oauth_state_replayed",
                )
                conn.commit()
                return _oauth_callback_response(
                    request,
                    redirect_after=redirect_after,
                    platform=clean_plat,
                    ok=False,
                    code="oauth_state_already_used",
                    message="Phiên OAuth này đã được sử dụng.",
                    http_status=409,
                )

            if expires_dt < now:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=state_id,
                    platform=clean_plat,
                    result_code="oauth_state_expired",
                )
                conn.commit()
                return _oauth_callback_response(
                    request,
                    redirect_after=redirect_after,
                    platform=clean_plat,
                    ok=False,
                    code="oauth_state_expired",
                    message="Phiên OAuth đã hết hạn; vui lòng khởi tạo kết nối mới.",
                    http_status=400,
                )

            cur.execute(
                f"UPDATE `{t_states}` SET consumed_at=%s "
                "WHERE id=%s AND consumed_at IS NULL AND platform=%s AND expires_at >= %s",
                (now, state_id, clean_plat, now),
            )
            if int(cur.rowcount or 0) != 1:
                conn.commit()
                return _oauth_callback_response(
                    request,
                    redirect_after=redirect_after,
                    platform=clean_plat,
                    ok=False,
                    code="oauth_state_already_used",
                    message="Phiên OAuth này đã được sử dụng đồng thời.",
                    http_status=409,
                )
            conn.commit()

        if error or not code or not code.strip():
            safe_err_tag = re.sub(r"[^a-zA-Z0-9_.-]", "_", str(error or "missing_code"))[:60]
            with connection_factory() as conn:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=state_id,
                    platform=clean_plat,
                    result_code="oauth_provider_denied",
                    details={
                        "provider_error": safe_err_tag,
                        "hint": redact_sensitive_text(error_description, 120) if error_description else None,
                    },
                )
                conn.commit()
            return _oauth_callback_response(
                request,
                redirect_after=redirect_after,
                platform=clean_plat,
                ok=False,
                code="oauth_access_denied",
                message="Người dùng đã từ chối cấp quyền hoặc thiếu mã ủy quyền từ nền tảng.",
                http_status=400,
            )

        try:
            provider = get_social_provider(clean_plat)
            callback_uri = _resolve_oauth_callback_uri(request, clean_plat)
            code_verifier: str | None = None
            if state_row.get("code_verifier_ciphertext"):
                code_verifier = decrypt_social_secret(
                    str(state_row["code_verifier_ciphertext"]),
                    aad_context=_oauth_state_aad(clean_plat, state_hash),
                )

            token_result = provider.exchange_code(code.strip(), callback_uri, code_verifier=code_verifier)
            discovered_accounts = provider.get_accounts(token_result)
            if not discovered_accounts:
                raise SocialAPIError(
                    status_code=409,
                    code="no_eligible_account",
                    message="Không tìm thấy tài khoản/Page đủ quyền sau khi xác thực OAuth.",
                    platform=clean_plat,
                )
        except SocialAPIError as exc:
            with connection_factory() as conn:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="oauth_callback",
                    object_type="oauth_state",
                    object_id=state_id,
                    platform=clean_plat,
                    result_code=exc.code,
                    details={"message": exc.message},
                )
                conn.commit()
            return _oauth_callback_response(
                request,
                redirect_after=redirect_after,
                platform=clean_plat,
                ok=False,
                code=exc.code,
                message=exc.message,
                http_status=exc.status_code,
            )

        t_accounts = table_name_fn("social_accounts")
        connected_ids: list[int] = []
        ts_now = utc_now()
        with connection_factory() as conn, conn.cursor() as cur:
            for acct in discovered_accounts:
                ext_id = acct.external_account_id.strip()[:191]
                effective_access = acct.account_access_token or token_result.access_token
                access_ct, key_ver = encrypt_social_secret(
                    effective_access.get_secret_value(),
                    aad_context=_account_aad(clean_plat, ext_id, "access_token"),
                )
                refresh_ct: str | None = None
                if acct.account_access_token is None and token_result.refresh_token is not None:
                    refresh_ct, _ = encrypt_social_secret(
                        token_result.refresh_token.get_secret_value(),
                        aad_context=_account_aad(clean_plat, ext_id, "refresh_token"),
                    )

                scopes_list = list(acct.granted_scopes or token_result.granted_scopes)
                scopes_json = json.dumps(scopes_list, ensure_ascii=False, separators=(",", ":"))
                caps_dict = acct.capabilities.to_dict() if acct.capabilities else provider.capabilities(None).to_dict()
                if acct.metadata:
                    caps_dict = {**caps_dict, **acct.metadata}
                caps_json = json.dumps(caps_dict, ensure_ascii=False, separators=(",", ":"))

                cur.execute(
                    f"SELECT id FROM `{t_accounts}` WHERE platform=%s AND external_account_id=%s LIMIT 1",
                    (clean_plat, ext_id),
                )
                existing = cur.fetchone()
                if existing:
                    account_id = int(existing["id"])
                    cur.execute(
                        f"UPDATE `{t_accounts}` SET "
                        "`display_name`=%s, `status`='connected', `granted_scopes`=%s, "
                        "`access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                        "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, "
                        "`token_key_version`=%s, `capabilities_json`=%s, `connected_by_admin_id`=%s, "
                        "`updated_at`=%s, `last_checked_at`=%s, `last_error_code`=NULL, `is_active`=1 "
                        "WHERE id=%s",
                        (
                            acct.display_name[:255],
                            scopes_json,
                            access_ct,
                            refresh_ct,
                            token_result.access_token_expires_at if acct.account_access_token is None else None,
                            token_result.refresh_token_expires_at if refresh_ct else None,
                            key_ver,
                            caps_json,
                            admin_id,
                            ts_now,
                            ts_now,
                            account_id,
                        ),
                    )
                else:
                    cur.execute(
                        f"INSERT INTO `{t_accounts}` "
                        "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                        "`access_token_ciphertext`, `refresh_token_ciphertext`, `access_token_expires_at`, "
                        "`refresh_token_expires_at`, `token_key_version`, `capabilities_json`, "
                        "`connected_by_admin_id`, `created_at`, `updated_at`, `last_checked_at`, `last_error_code`, `is_active`) "
                        "VALUES (%s, %s, %s, 'connected', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, 1)",
                        (
                            clean_plat,
                            ext_id,
                            acct.display_name[:255],
                            scopes_json,
                            access_ct,
                            refresh_ct,
                            token_result.access_token_expires_at if acct.account_access_token is None else None,
                            token_result.refresh_token_expires_at if refresh_ct else None,
                            key_ver,
                            caps_json,
                            admin_id,
                            ts_now,
                            ts_now,
                            ts_now,
                        ),
                    )
                    account_id = int(cur.lastrowid)

                connected_ids.append(account_id)
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=None,
                    action="account_connected",
                    object_type="social_account",
                    object_id=account_id,
                    platform=clean_plat,
                    result_code="connected",
                    details={"external_account_id": ext_id, "scopes": scopes_list},
                )
            conn.commit()

        return _oauth_callback_response(
            request,
            redirect_after=redirect_after,
            platform=clean_plat,
            ok=True,
            code="connected",
            message="Đã kết nối tài khoản mạng xã hội thành công.",
            connected_account_ids=connected_ids,
            http_status=200,
        )

    @router.delete("/api/admin/social/accounts/{account_id}")
    def disconnect_social_account(
        account_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")
        t_targets = table_name_fn("social_post_targets")
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
            row = cur.fetchone()
            if not row:
                raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội.")

        platform = str(row["platform"])
        ext_id = str(row["external_account_id"])
        remote_revoke_status = "skipped"

        if row.get("access_token_ciphertext"):
            try:
                plain_access = decrypt_social_secret(
                    str(row["access_token_ciphertext"]),
                    aad_context=_account_aad(platform, ext_id, "access_token"),
                )
                acc_obj = SocialAccount(
                    id=int(row["id"]),
                    platform=platform,
                    external_account_id=ext_id,
                    display_name=str(row.get("display_name") or ""),
                    status=str(row.get("status") or "connected"),
                    granted_scopes=tuple(str(s) for s in _parse_json_list(row.get("granted_scopes"))),
                    access_token=SecretStr(plain_access),
                )
                provider = get_social_provider(platform)
                rev_res = provider.revoke_token(acc_obj)
                remote_revoke_status = rev_res.status
            except Exception:
                remote_revoke_status = "failed_local_wiped"

        now = utc_now()
        t_posts = table_name_fn("social_posts")
        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, post_id, state FROM `{t_targets}` "
                "WHERE `social_account_id`=%s AND `state` IN ('queued', 'delete_queued')",
                (account_id,),
            )
            affected_targets = cur.fetchall()

            cur.execute(
                f"UPDATE `{t_accounts}` SET "
                "`access_token_ciphertext`=NULL, `refresh_token_ciphertext`=NULL, "
                "`access_token_expires_at`=NULL, `refresh_token_expires_at`=NULL, "
                "`status`='disconnected', `is_active`=0, `updated_at`=%s, `last_checked_at`=%s "
                "WHERE id=%s",
                (now, now, account_id),
            )
            cur.execute(
                f"UPDATE `{t_jobs}` SET `state`='cancelled', `updated_at`=%s "
                f"WHERE `state`='queued' AND (`account_id`=%s OR `target_id` IN "
                f"(SELECT id FROM `{t_targets}` WHERE `social_account_id`=%s))",
                (now, account_id, account_id),
            )

            affected_post_ids: set[int] = set()
            for t_row in affected_targets:
                tid = int(t_row["id"])
                pid = int(t_row["post_id"])
                t_state = str(t_row["state"])
                affected_post_ids.add(pid)
                cur.execute(
                    f"SELECT 1 FROM `{t_jobs}` WHERE target_id=%s AND state IN ('queued', 'running') LIMIT 1",
                    (tid,),
                )
                if cur.fetchone() is None:
                    if t_state == "queued":
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='draft', `last_error_code`='account_disconnected', "
                            "`last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                            ("Tài khoản đã được ngắt kết nối trước khi đăng.", now, tid),
                        )
                    elif t_state == "delete_queued":
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='published', `last_error_code`='account_disconnected', "
                            "`last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                            ("Tài khoản đã được ngắt kết nối trước khi xóa bài.", now, tid),
                        )

            for pid in sorted(affected_post_ids):
                cur.execute(
                    f"SELECT 1 FROM `{t_jobs}` j "
                    f"INNER JOIN `{t_targets}` tt ON tt.id = j.target_id "
                    "WHERE tt.post_id=%s AND j.state IN ('queued', 'running') LIMIT 1",
                    (pid,),
                )
                if cur.fetchone() is None:
                    cur.execute(
                        f"UPDATE `{t_posts}` SET `scheduled_at`=NULL, `scheduled_timezone`=NULL "
                        "WHERE id=%s AND `state`='scheduled'",
                        (pid,),
                    )
                reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=pid, now=now)
            write_social_audit_log(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="account_disconnected",
                object_type="social_account",
                object_id=account_id,
                platform=platform,
                result_code="disconnected",
                details={"remote_revoke_status": remote_revoke_status},
            )
            cur.execute(
                f"SELECT id, platform, external_account_id, display_name, status, granted_scopes, "
                f"0 AS has_access_token, 0 AS has_refresh_token, "
                f"access_token_expires_at, refresh_token_expires_at, token_key_version, capabilities_json, "
                f"connected_by_admin_id, created_at, updated_at, last_checked_at, last_error_code, is_active "
                f"FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                (account_id,),
            )
            updated_row = cur.fetchone()
            conn.commit()

        result = _serialize_account_row(updated_row)
        result["remote_revoke_status"] = remote_revoke_status
        return result

    @router.post("/api/admin/social/accounts/{account_id}/refresh-capabilities")
    def refresh_social_account_capabilities(
        account_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_accounts = table_name_fn("social_accounts")
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                initial_row = cur.fetchone()
            conn.commit()
            if not initial_row:
                raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội.")
            if (
                not int(initial_row.get("is_active") or 0)
                or initial_row.get("status") == "disconnected"
                or not initial_row.get("access_token_ciphertext")
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="account_disconnected",
                    message="Tài khoản đã ngắt kết nối hoặc không còn token; hãy kết nối lại OAuth.",
                    platform=str(initial_row["platform"]),
                )

            platform = str(initial_row["platform"])

            def _decode_row(r_data: dict[str, Any]) -> tuple[SocialAccount, str, str | None, datetime | None, datetime | None]:
                ext_acc_id = str(r_data["external_account_id"])
                k_ver = int(r_data.get("token_key_version") or 1)
                p_access = decrypt_social_secret(
                    str(r_data["access_token_ciphertext"]),
                    aad_context=_account_aad(platform, ext_acc_id, "access_token"),
                    key_version=k_ver,
                )
                p_refresh: str | None = None
                if r_data.get("refresh_token_ciphertext"):
                    p_refresh = decrypt_social_secret(
                        str(r_data["refresh_token_ciphertext"]),
                        aad_context=_account_aad(platform, ext_acc_id, "refresh_token"),
                        key_version=k_ver,
                    )
                sc = tuple(str(s) for s in _parse_json_list(r_data.get("granted_scopes")) if str(s).strip())
                cp = _parse_json_dict(r_data.get("capabilities_json"))
                a_exp = r_data.get("access_token_expires_at")
                r_exp = r_data.get("refresh_token_expires_at")
                if isinstance(a_exp, str):
                    try:
                        a_exp = datetime.fromisoformat(a_exp.replace("Z", "")).replace(tzinfo=None)
                    except ValueError:
                        a_exp = None
                if isinstance(r_exp, str):
                    try:
                        r_exp = datetime.fromisoformat(r_exp.replace("Z", "")).replace(tzinfo=None)
                    except ValueError:
                        r_exp = None
                a_dt = a_exp if isinstance(a_exp, datetime) else None
                r_dt = r_exp if isinstance(r_exp, datetime) else None
                return (
                    SocialAccount(
                        id=account_id,
                        platform=platform,
                        external_account_id=ext_acc_id,
                        display_name=str(r_data.get("display_name") or ""),
                        status=str(r_data.get("status") or "connected"),
                        granted_scopes=sc,
                        capabilities=cp,
                        access_token=SecretStr(p_access),
                        refresh_token=SecretStr(p_refresh) if p_refresh else None,
                        access_token_expires_at=a_dt,
                        refresh_token_expires_at=r_dt,
                    ),
                    p_access,
                    p_refresh,
                    a_dt,
                    r_dt,
                )

            def _lock_account_row_for_update(baseline_ct: Any) -> tuple[dict[str, Any] | None, bool]:
                """
                Acquire row lock with `innodb_lock_wait_timeout = 18`. Returns `(locked_row, already_rotated_on_timeout)`.
                Never falls back to unlocked refresh on MySQL lock wait timeout (1205) or deadlock (1213).
                """
                with conn.cursor() as lock_cur:
                    try:
                        lock_cur.execute("SET SESSION innodb_lock_wait_timeout = 18")
                    except Exception:
                        pass
                    try:
                        lock_cur.execute(
                            f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1 FOR UPDATE",
                            (account_id,),
                        )
                        return lock_cur.fetchone(), False
                    except pymysql.err.OperationalError as lock_exc:
                        errno = int(lock_exc.args[0]) if lock_exc.args and isinstance(lock_exc.args[0], int) else 0
                        if errno in (1205, 1213):
                            try:
                                conn.rollback()
                            except Exception:
                                pass
                            fresh_row: dict[str, Any] | None = None
                            try:
                                with conn.cursor() as r_cur:
                                    r_cur.execute(
                                        f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                                        (account_id,),
                                    )
                                    fresh_row = r_cur.fetchone()
                                conn.commit()
                            except Exception:
                                fresh_row = None
                            if fresh_row and fresh_row.get("access_token_ciphertext") != baseline_ct:
                                fresh_acc, _, _, fresh_a_exp, _ = _decode_row(fresh_row)
                                if fresh_a_exp is None or fresh_a_exp > (utc_now() + timedelta(seconds=60)):
                                    return fresh_row, True
                            raise SocialAPIError(
                                status_code=503,
                                code="token_refresh_in_progress",
                                message="Tài khoản đang được làm mới phiên kết nối bởi tiến trình khác; hệ thống sẽ tự thử lại.",
                                retryable=True,
                                platform=platform,
                            ) from lock_exc
                        raise
                    except Exception as syntax_exc:
                        if isinstance(syntax_exc, SocialAPIError):
                            raise
                        lock_cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                        return lock_cur.fetchone(), False

            acc_obj, plain_access, plain_refresh, access_exp, refresh_exp = _decode_row(initial_row)
            ext_id = acc_obj.external_account_id
            scopes = acc_obj.granted_scopes
            stored_caps = dict(acc_obj.capabilities)
            provider = get_social_provider(platform)
            now = utc_now()
            new_status = "connected"
            last_error_code: str | None = None
            new_access_plain = plain_access
            new_refresh_plain = plain_refresh

            def _locked_refresh() -> None:
                nonlocal acc_obj, new_access_plain, new_refresh_plain, access_exp, refresh_exp, scopes, stored_caps
                try:
                    locked_row, rotated_while_waiting = _lock_account_row_for_update(
                        initial_row.get("access_token_ciphertext")
                    )
                    if locked_row:
                        l_acc, l_access, l_refresh, l_a_exp, l_r_exp = _decode_row(locked_row)
                        if rotated_while_waiting or (
                            locked_row.get("access_token_ciphertext") != initial_row.get("access_token_ciphertext")
                            and (l_a_exp is None or l_a_exp > (now + timedelta(seconds=60)))
                            and platform != "facebook_page"
                        ):
                            conn.commit()
                            acc_obj = l_acc
                            new_access_plain = l_access
                            new_refresh_plain = l_refresh
                            access_exp = l_a_exp
                            refresh_exp = l_r_exp
                            scopes = l_acc.granted_scopes
                            stored_caps = dict(l_acc.capabilities)
                            return
                        acc_obj = l_acc
                        new_access_plain = l_access
                        new_refresh_plain = l_refresh
                        access_exp = l_a_exp
                        refresh_exp = l_r_exp
                        scopes = l_acc.granted_scopes
                        stored_caps = dict(l_acc.capabilities)

                    refreshed = provider.refresh_token(acc_obj)
                    if platform == "facebook_page":
                        tasks = refreshed.metadata.get("tasks")
                        if isinstance(tasks, list):
                            stored_caps["page_tasks"] = tasks
                            acc_obj.capabilities = stored_caps
                    else:
                        new_access_plain = refreshed.access_token.get_secret_value()
                        if refreshed.refresh_token is not None:
                            new_refresh_plain = refreshed.refresh_token.get_secret_value()
                        if refreshed.access_token_expires_at is not None:
                            access_exp = refreshed.access_token_expires_at
                        elif access_exp is not None and access_exp <= (now + timedelta(seconds=60)):
                            access_exp = None
                        refresh_exp = refreshed.refresh_token_expires_at or refresh_exp
                        if refreshed.granted_scopes:
                            scopes = refreshed.granted_scopes
                        acc_obj.access_token = SecretStr(new_access_plain)
                        acc_obj.refresh_token = SecretStr(new_refresh_plain) if new_refresh_plain else None
                        acc_obj.granted_scopes = scopes

                    # Persist rotated token immediately before releasing row lock so waiting workers see it!
                    rot_access_ct, rot_ver = encrypt_social_secret(
                        new_access_plain,
                        aad_context=_account_aad(platform, ext_id, "access_token"),
                    )
                    rot_refresh_ct: str | None = None
                    if new_refresh_plain:
                        rot_refresh_ct, _ = encrypt_social_secret(
                            new_refresh_plain,
                            aad_context=_account_aad(platform, ext_id, "refresh_token"),
                        )
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_accounts}` SET `access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                            "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, `granted_scopes`=%s, "
                            "`token_key_version`=%s, `updated_at`=%s, `last_checked_at`=%s WHERE id=%s",
                            (
                                rot_access_ct,
                                rot_refresh_ct,
                                access_exp,
                                refresh_exp,
                                json.dumps(list(scopes), ensure_ascii=False, separators=(",", ":")),
                                rot_ver,
                                now,
                                now,
                                account_id,
                            ),
                        )
                    conn.commit()
                except BaseException:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    raise

            # Refresh if expired and refresh_token exists, or probe account info without publishing.
            did_rotate = False
            try:
                if isinstance(access_exp, datetime) and access_exp <= now and acc_obj.refresh_token is not None:
                    _locked_refresh()
                    did_rotate = True
                elif platform == "facebook_page":
                    _locked_refresh()
                    did_rotate = True
                else:
                    try:
                        provider.get_account(SecretStr(new_access_plain))
                    except SocialAPIError as probe_exc:
                        if (
                            probe_exc.code in {"zalo_token_expired", "tiktok_access_token_invalid"}
                            and acc_obj.refresh_token is not None
                        ):
                            _locked_refresh()
                            did_rotate = True
                            provider.get_account(SecretStr(new_access_plain))
                        else:
                            raise
            except SocialAPIError as exc:
                if exc.status_code in {401, 403, 409} and exc.code != "token_refresh_in_progress":
                    new_status = "reauthorization_required"
                    last_error_code = exc.code[:80]
                else:
                    raise

            caps_dict = {**stored_caps, **provider.capabilities(acc_obj).to_dict()}
            caps_json = json.dumps(caps_dict, ensure_ascii=False, separators=(",", ":"))

            def _persist_caps_tx() -> dict[str, Any]:
                nonlocal new_access_plain, new_refresh_plain, access_exp, refresh_exp, scopes
                locked_final, _ = _lock_account_row_for_update(initial_row.get("access_token_ciphertext"))
                if (
                    not did_rotate
                    and locked_final
                    and locked_final.get("access_token_ciphertext") != initial_row.get("access_token_ciphertext")
                ):
                    # Another worker rotated the token while we ran read-only get_account; preserve its fresher token!
                    _, new_access_plain, new_refresh_plain, access_exp, refresh_exp = _decode_row(locked_final)
                    l_scopes = tuple(str(s) for s in _parse_json_list(locked_final.get("granted_scopes")) if str(s).strip())
                    if l_scopes:
                        scopes = l_scopes

                final_access_ct, active_ver = encrypt_social_secret(
                    new_access_plain,
                    aad_context=_account_aad(platform, ext_id, "access_token"),
                )
                final_refresh_ct: str | None = None
                if new_refresh_plain:
                    final_refresh_ct, _ = encrypt_social_secret(
                        new_refresh_plain,
                        aad_context=_account_aad(platform, ext_id, "refresh_token"),
                    )
                scopes_json = json.dumps(list(scopes), ensure_ascii=False, separators=(",", ":"))

                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_accounts}` SET "
                        "`status`=%s, `granted_scopes`=%s, `access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                        "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, `token_key_version`=%s, "
                        "`capabilities_json`=%s, `updated_at`=%s, `last_checked_at`=%s, `last_error_code`=%s "
                        "WHERE id=%s",
                        (
                            new_status,
                            scopes_json,
                            final_access_ct,
                            final_refresh_ct,
                            access_exp,
                            refresh_exp,
                            active_ver,
                            caps_json,
                            now,
                            now,
                            last_error_code,
                            account_id,
                        ),
                    )
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="account_capabilities_refreshed",
                        object_type="social_account",
                        object_id=account_id,
                        platform=platform,
                        result_code=new_status,
                        details={"token_key_version": active_ver},
                    )
                    cur.execute(
                        f"SELECT id, platform, external_account_id, display_name, status, granted_scopes, "
                        f"1 AS has_access_token, {1 if final_refresh_ct else 0} AS has_refresh_token, "
                        f"access_token_expires_at, refresh_token_expires_at, token_key_version, capabilities_json, "
                        f"connected_by_admin_id, created_at, updated_at, last_checked_at, last_error_code, is_active "
                        f"FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                        (account_id,),
                    )
                    saved = cur.fetchone()
                conn.commit()
                return saved

            updated_row = run_db_tx_with_deadlock_retry(_persist_caps_tx, max_attempts=3, conn=conn)

        return _serialize_account_row(updated_row)

    @router.post("/api/admin/social/posts", status_code=201)
    def create_social_post(
        payload: SocialPostCreatePayload,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        body_clean = payload.body_text.strip()
        if not body_clean or "\x00" in body_clean:
            raise SocialAPIError(422, "invalid_body_text", "Nội dung bài viết không được để trống hoặc chứa ký tự NUL.")

        title_clean: str | None = None
        if payload.title is not None:
            if "\x00" in payload.title:
                raise SocialAPIError(422, "invalid_title", "Tiêu đề bài viết chứa ký tự không hợp lệ.")
            title_clean = payload.title.strip() or None

        initial_state = payload.state.strip().lower()
        if initial_state not in {"draft", "ready"}:
            raise SocialAPIError(
                status_code=422,
                code="invalid_initial_state",
                message="Bài viết mới chỉ được tạo ở trạng thái draft hoặc ready.",
            )

        scheduled_dt: datetime | None = None
        scheduled_tz: str | None = None
        if payload.scheduled_at is not None and payload.scheduled_at.strip():
            scheduled_dt, scheduled_tz = parse_iso8601_to_utc(payload.scheduled_at, field_name="scheduled_at")

        validated_media = validate_social_media_items(
            payload.media,
            safe_upload_path_fn=safe_upload_path_fn,
            max_items=MAX_TIKTOK_PHOTO_ITEMS,
        )
        media_json = json.dumps(validated_media, ensure_ascii=False, separators=(",", ":"))

        now = utc_now()
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_posts = table_name_fn("social_posts")

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO `{t_posts}` "
                "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                "`state`, `scheduled_at`, `scheduled_timezone`, `created_at`, `updated_at`, `deleted_at`) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)",
                (
                    title_clean,
                    body_clean,
                    media_json,
                    admin_id,
                    admin_id,
                    initial_state,
                    scheduled_dt,
                    scheduled_tz,
                    now,
                    now,
                ),
            )
            post_id = int(cur.lastrowid)
            write_social_audit_log(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="post_created",
                object_type="social_post",
                object_id=post_id,
                platform=None,
                result_code=initial_state,
                details={"media_count": len(validated_media)},
            )
            cur.execute(f"SELECT * FROM `{t_posts}` WHERE id=%s LIMIT 1", (post_id,))
            created_row = cur.fetchone()
            conn.commit()

        return _serialize_post_row(created_row, [])

    @router.get("/api/admin/social/posts")
    def list_social_posts(
        state: str | None = Query(default=None, max_length=32),
        platform: str | None = Query(default=None, max_length=32),
        from_ts: str | None = Query(default=None, alias="from", max_length=64),
        to_ts: str | None = Query(default=None, alias="to", max_length=64),
        limit: int = Query(default=20, ge=1, le=100),
        cursor: str | None = Query(default=None, max_length=256),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_posts = table_name_fn("social_posts")
        t_targets = table_name_fn("social_post_targets")

        clauses: list[str] = ["p.`deleted_at` IS NULL"]
        params: list[Any] = []

        if state is not None and state.strip():
            clean_state = state.strip().lower()
            if clean_state not in POST_STATES:
                raise SocialAPIError(422, "invalid_state_filter", "Tham số lọc state không hợp lệ.")
            clauses.append("p.`state`=%s")
            params.append(clean_state)

        if platform is not None and platform.strip():
            clean_plat = platform.strip().lower()
            if clean_plat not in ALL_SOCIAL_PLATFORMS:
                raise SocialAPIError(422, "invalid_platform_filter", "Tham số lọc platform không hợp lệ.")
            clauses.append(f"EXISTS (SELECT 1 FROM `{t_targets}` ft WHERE ft.post_id = p.id AND ft.platform=%s)")
            params.append(clean_plat)

        if from_ts is not None and from_ts.strip():
            from_dt, _ = parse_iso8601_to_utc(from_ts, field_name="from")
            clauses.append("p.`created_at` >= %s")
            params.append(from_dt)

        if to_ts is not None and to_ts.strip():
            to_dt, _ = parse_iso8601_to_utc(to_ts, field_name="to")
            clauses.append("p.`created_at` <= %s")
            params.append(to_dt)

        if cursor is not None and cursor.strip():
            cursor_dt, cursor_id = _decode_post_cursor(cursor)
            clauses.append("(p.`created_at` < %s OR (p.`created_at` = %s AND p.`id` < %s))")
            params.extend([cursor_dt, cursor_dt, cursor_id])

        where_sql = " AND ".join(clauses)
        fetch_limit = int(limit) + 1

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT p.* FROM `{t_posts}` p WHERE {where_sql} "
                    "ORDER BY p.`created_at` DESC, p.`id` DESC LIMIT %s",
                    [*params, fetch_limit],
                )
                rows = cur.fetchall()

            has_more = len(rows) > limit
            page_rows = rows[:limit]
            post_ids = [int(r["id"]) for r in page_rows]
            targets_map = _fetch_targets_by_post_ids(conn, post_ids)

        next_cursor: str | None = None
        if has_more and page_rows:
            last = page_rows[-1]
            next_cursor = _encode_post_cursor(last["created_at"], int(last["id"]))

        items = [_serialize_post_row(r, targets_map.get(int(r["id"]), [])) for r in page_rows]
        return {
            "items": items,
            "has_more": has_more,
            "next_cursor": next_cursor,
        }

    @router.get("/api/admin/social/posts/{post_id}")
    def get_social_post(
        post_id: int,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        with connection_factory() as conn:
            row = _load_active_post(conn, post_id)
            targets_map = _fetch_targets_by_post_ids(conn, [post_id])
        return _serialize_post_row(row, targets_map.get(post_id, []))

    @router.patch("/api/admin/social/posts/{post_id}")
    def update_social_post(
        post_id: int,
        payload: SocialPostPatchPayload,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        fields_set = payload.model_fields_set
        if not fields_set:
            raise SocialAPIError(422, "empty_patch", "Không có trường nào để cập nhật.")

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_posts = table_name_fn("social_posts")

        with connection_factory() as conn:
            post_row = _load_active_post(conn, post_id)
            existing_targets = _fetch_targets_by_post_ids(conn, [post_id]).get(post_id, [])

            locked_remote_target_states = {"publishing", "published", "queued_in_inbox", "delete_queued"}
            has_remote_locked = any(
                t["platform"] != "zalo_personal" and t["state"] in locked_remote_target_states
                for t in existing_targets
            )
            if str(post_row.get("state")) == "publishing" or has_remote_locked:
                raise SocialAPIError(
                    status_code=409,
                    code="post_already_published",
                    message="Không thể ghi đè bài gốc đã đăng hoặc đang xử lý trên nền tảng API; hãy dùng thao tác chỉnh sửa riêng theo từng kênh.",
                )

            updates: dict[str, Any] = {}
            new_title = post_row.get("title")
            if "title" in fields_set:
                if payload.title is not None and "\x00" in payload.title:
                    raise SocialAPIError(422, "invalid_title", "Tiêu đề chứa ký tự không hợp lệ.")
                new_title = payload.title.strip() if (payload.title and payload.title.strip()) else None
                updates["title"] = new_title

            new_body = str(post_row.get("body_text") or "")
            if "body_text" in fields_set:
                if payload.body_text is None or not payload.body_text.strip() or "\x00" in payload.body_text:
                    raise SocialAPIError(422, "invalid_body_text", "Nội dung bài viết không được để trống.")
                new_body = payload.body_text.strip()
                updates["body_text"] = new_body

            new_media = _parse_json_list(post_row.get("media_json"))
            if "media" in fields_set:
                new_media = validate_social_media_items(
                    payload.media or [],
                    safe_upload_path_fn=safe_upload_path_fn,
                    max_items=MAX_TIKTOK_PHOTO_ITEMS,
                )
                if len(new_media) > MAX_MEDIA_ITEMS_PER_POST:
                    for t in existing_targets:
                        if t["state"] == "deleted":
                            continue
                        t_plat = t["platform"]
                        if t_plat in {"zalo_oa", "facebook_page", "zalo_personal"}:
                            t_opts = t["platform_payload"] if isinstance(t.get("platform_payload"), dict) else {}
                            t_override = t_opts.get("media") if "media" in t_opts else t_opts.get("selected_media")
                            if not (isinstance(t_override, list) and len(t_override) <= MAX_MEDIA_ITEMS_PER_POST):
                                raise SocialAPIError(
                                    status_code=422,
                                    code="invalid_media",
                                    message=(
                                        f"Không thể cập nhật bài viết lên {len(new_media)} tệp media vì kênh "
                                        f"'{t_plat}' chỉ hỗ trợ tối đa {MAX_MEDIA_ITEMS_PER_POST} tệp đính kèm mỗi bài "
                                        f"(hãy chọn danh sách media riêng <= {MAX_MEDIA_ITEMS_PER_POST} tệp cho kênh này trước)."
                                    ),
                                    platform=t_plat,
                                )
                updates["media_json"] = json.dumps(new_media, ensure_ascii=False, separators=(",", ":"))

            if "state" in fields_set and payload.state is not None:
                clean_state = payload.state.strip().lower()
                if clean_state not in {"draft", "ready", "cancelled"}:
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_state_transition",
                        message="Chỉ có thể cập nhật trực tiếp trạng thái bài nháp sang draft, ready hoặc cancelled.",
                    )
                if any(t["state"] == "queued" for t in existing_targets):
                    raise SocialAPIError(
                        status_code=409,
                        code="post_has_queued_targets",
                        message="Bài viết đang có tác vụ hẹn giờ hoặc chờ đăng. Vui lòng hủy lịch hẹn trước khi đổi trạng thái bài viết.",
                    )
                updates["state"] = clean_state

            if "scheduled_at" in fields_set:
                if payload.scheduled_at is None or not payload.scheduled_at.strip():
                    updates["scheduled_at"] = None
                    updates["scheduled_timezone"] = None
                else:
                    sched_dt, sched_tz = parse_iso8601_to_utc(payload.scheduled_at, field_name="scheduled_at")
                    updates["scheduled_at"] = sched_dt
                    updates["scheduled_timezone"] = sched_tz

            # Reordering or changing the post's media updates the intended OA cover and
            # clears stale per-target media/cover overrides on non-published targets so
            # post.media remains the single source of truth for drafts & scheduled posts
            # (preserving explicit <= 10-item overrides on 10-item platforms when post.media > 10).
            pending_target_payload_updates: list[tuple[str, int]] = []
            if "media" in fields_set and new_media != _parse_json_list(post_row.get("media_json")):
                for t in existing_targets:
                    if t["state"] in {"published", "publishing", "queued_in_inbox", "delete_queued", "deleted"}:
                        continue
                    options = dict(t["platform_payload"])
                    preserve_small_override = (
                        len(new_media) > MAX_MEDIA_ITEMS_PER_POST
                        and t["platform"] in {"zalo_oa", "facebook_page", "zalo_personal"}
                        and isinstance(options.get("media"), list)
                        and len(options["media"]) <= MAX_MEDIA_ITEMS_PER_POST
                    )
                    changed_opts = False
                    if t["platform"] == "zalo_oa" and not preserve_small_override:
                        if options.pop("cover_photo_url", None) is not None:
                            changed_opts = True
                        if options.pop("image_captions", None) is not None:
                            changed_opts = True
                    if not preserve_small_override and options.pop("media", None) is not None:
                        changed_opts = True
                    if not changed_opts:
                        continue
                    pending_target_payload_updates.append(
                        (json.dumps(options, ensure_ascii=False, separators=(",", ":")), t["id"])
                    )
                    t["platform_payload"] = options

            # Ensure updated media/title remain compatible with all active targets before mutating DB.
            for t in existing_targets:
                if t["state"] == "deleted":
                    continue
                plat = t["platform"]
                eff_t_media = (
                    t["platform_payload"]["media"]
                    if isinstance(t["platform_payload"].get("media"), list)
                    else new_media
                )
                if plat in OAUTH_PLATFORMS:
                    provider = get_social_provider(plat)
                    provider.validate_target_payload(
                        t["platform_payload"],
                        post_title=new_title,
                        post_body=new_body,
                        media=eff_t_media,
                        account=None,
                    )
                elif plat == "zalo_personal":
                    _validate_zalo_personal_payload(
                        t["platform_payload"],
                        safe_upload_path_fn=safe_upload_path_fn,
                        inherited_media=new_media,
                    )

            if pending_target_payload_updates:
                target_table = table_name_fn("social_post_targets")
                with conn.cursor() as cur:
                    for opt_json, tid_val in pending_target_payload_updates:
                        cur.execute(
                            f"UPDATE `{target_table}` SET platform_payload_json=%s WHERE id=%s",
                            (opt_json, tid_val),
                        )

            # Any target remaining in `queued` state MUST stay publish-ready after this post patch!
            if any(t["state"] == "queued" and t["platform"] in OAUTH_PLATFORMS for t in existing_targets):
                t_targets = table_name_fn("social_post_targets")
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT * FROM `{t_targets}` WHERE post_id=%s ORDER BY id ASC",
                        (post_id,),
                    )
                    raw_target_rows = cur.fetchall()
                candidate_post_row = {**post_row, **updates}
                for raw_t in raw_target_rows:
                    if str(raw_t.get("state")) == "queued" and str(raw_t.get("platform")) in OAUTH_PLATFORMS:
                        _validate_target_ready_for_publish(
                            conn,
                            target_row=raw_t,
                            post_row=candidate_post_row,
                        )

            now = utc_now()
            updates["updated_by_admin_id"] = admin_id
            updates["updated_at"] = now

            set_clause = ", ".join(f"`{col}`=%s" for col in updates)
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_posts}` SET {set_clause} WHERE id=%s AND deleted_at IS NULL",
                    [*updates.values(), post_id],
                )
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="post_updated",
                    object_type="social_post",
                    object_id=post_id,
                    result_code="updated",
                    details={"updated_fields": sorted(fields_set)},
                )
            updated_row = _load_active_post(conn, post_id)
            refreshed_targets = _fetch_targets_by_post_ids(conn, [post_id]).get(post_id, [])
            conn.commit()

        return _serialize_post_row(updated_row, refreshed_targets)

    @router.delete("/api/admin/social/posts/{post_id}")
    def delete_social_post(
        post_id: int,
        force_local: bool = Query(False),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_posts = table_name_fn("social_posts")
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")
        t_packages = table_name_fn("social_share_packages")

        with connection_factory() as conn:
            post_row = _load_active_post(conn, post_id)
            targets = _fetch_targets_by_post_ids(conn, [post_id]).get(post_id, [])

            if str(post_row.get("state")) == "publishing" or any(
                t["state"] in {"publishing", "delete_queued"} for t in targets
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="post_has_inflight_targets",
                    message="Bài viết có kênh đích đang xử lý trên nền tảng; hãy chờ hoàn tất trước khi xóa.",
                )

            remote_published = [
                t for t in targets if t["state"] == "published" and t["platform"] != "zalo_personal"
            ]
            if remote_published and not force_local:
                raise SocialAPIError(
                    status_code=409,
                    code="post_has_published_targets",
                    message="Bài viết có kênh đích đã đăng qua API; hãy xóa theo từng kênh đích (hoặc truyền force_local=true nếu bài đã được gỡ ngoài nền tảng).",
                )

            now = utc_now()
            target_ids = [int(t["id"]) for t in targets]

            def _delete_post_tx() -> int:
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                local_cancelled = 0
                with conn.cursor() as cur:
                    if remote_published and force_local:
                        rp_ids = [int(t["id"]) for t in remote_published]
                        rp_ph = ",".join(["%s"] * len(rp_ids))
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='deleted', `updated_at`=%s WHERE `id` IN ({rp_ph})",
                            [now, *rp_ids],
                        )
                    if target_ids:
                        placeholders = ",".join(["%s"] * len(target_ids))
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `updated_at`=%s "
                            f"WHERE `target_id` IN ({placeholders}) AND `state`='queued'",
                            [now, *target_ids],
                        )
                        local_cancelled = int(cur.rowcount or 0)

                    cur.execute(
                        f"UPDATE `{t_packages}` SET `revoked_at`=%s WHERE `post_id`=%s AND `revoked_at` IS NULL",
                        (now, post_id),
                    )
                    cur.execute(
                        f"UPDATE `{t_posts}` SET `deleted_at`=%s, `state`='cancelled', "
                        "`updated_by_admin_id`=%s, `updated_at`=%s WHERE id=%s AND deleted_at IS NULL",
                        (now, admin_id, now, post_id),
                    )
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="post_deleted",
                        object_type="social_post",
                        object_id=post_id,
                        result_code="soft_deleted",
                        details={"cancelled_jobs": local_cancelled},
                    )
                conn.commit()
                return local_cancelled

            cancelled_jobs = run_db_tx_with_deadlock_retry(_delete_post_tx, max_attempts=3, conn=conn)

        return {"deleted": True, "post_id": post_id, "cancelled_jobs": cancelled_jobs}

    @router.post("/api/admin/social/posts/{post_id}/targets", status_code=201)
    def create_social_post_target(
        post_id: int,
        payload: SocialTargetCreatePayload,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        clean_plat = payload.platform.strip().lower()
        if clean_plat not in ALL_SOCIAL_PLATFORMS:
            raise SocialAPIError(
                status_code=422,
                code="unsupported_platform",
                message="Nền tảng kênh đích không hợp lệ.",
                platform=clean_plat,
            )

        _assert_no_arbitrary_target_ids(payload.platform_payload, platform=clean_plat)

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_accounts = table_name_fn("social_accounts")
        t_targets = table_name_fn("social_post_targets")

        with connection_factory() as conn:
            post_row = _load_active_post(conn, post_id)
            if str(post_row.get("state")) == "cancelled":
                raise SocialAPIError(
                    status_code=409,
                    code="post_cancelled",
                    message="Không thể thêm kênh đích cho bài viết đã hủy.",
                    platform=clean_plat,
                )

            post_media = _parse_json_list(post_row.get("media_json"))
            post_title = post_row.get("title")
            post_body = str(post_row.get("body_text") or "")

            if clean_plat == "zalo_personal":
                if payload.social_account_id not in (None, 0):
                    raise SocialAPIError(
                        status_code=422,
                        code="zalo_personal_account_forbidden",
                        message="Zalo cá nhân chỉ hỗ trợ gói chia sẻ thủ công với social_account_id=0.",
                        platform="zalo_personal",
                    )
                social_account_id = 0
                initial_state = "manual_share_required"
                cleaned_payload = _validate_zalo_personal_payload(
                    payload.platform_payload,
                    safe_upload_path_fn=safe_upload_path_fn,
                    inherited_media=post_media,
                )
            else:
                if payload.social_account_id is None:
                    raise SocialAPIError(
                        status_code=422,
                        code="social_account_required",
                        message="Kênh OAuth cần truyền social_account_id (hoặc social_account_id=0 để lưu bản nháp chưa gắn tài khoản).",
                        platform=clean_plat,
                    )
                social_account_id = int(payload.social_account_id)
                acc_obj: SocialAccount | None = None
                if social_account_id > 0:
                    with conn.cursor() as cur:
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (social_account_id,))
                        acc_row = cur.fetchone()
                    if not acc_row:
                        raise SocialAPIError(
                            status_code=404,
                            code="account_not_found",
                            message="Không tìm thấy tài khoản mạng xã hội đã chọn.",
                            platform=clean_plat,
                        )
                    if str(acc_row["platform"]) != clean_plat:
                        raise SocialAPIError(
                            status_code=422,
                            code="account_platform_mismatch",
                            message="Tài khoản mạng xã hội không thuộc nền tảng đã chọn.",
                            platform=clean_plat,
                        )
                    if (
                        not int(acc_row.get("is_active") or 0)
                        or str(acc_row.get("status")) != "connected"
                        or not acc_row.get("access_token_ciphertext")
                    ):
                        raise SocialAPIError(
                            status_code=409,
                            code="account_not_connected",
                            message="Tài khoản mạng xã hội đang ngắt kết nối hoặc cần ủy quyền lại.",
                            platform=clean_plat,
                        )

                    acc_obj = SocialAccount(
                        id=social_account_id,
                        platform=clean_plat,
                        external_account_id=str(acc_row["external_account_id"]),
                        display_name=str(acc_row.get("display_name") or ""),
                        status=str(acc_row.get("status") or "connected"),
                        granted_scopes=tuple(
                            str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()
                        ),
                        capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
                    )
                provider = get_social_provider(clean_plat)
                effective_target_media = post_media
                candidate_create_payload = dict(payload.platform_payload)
                if "media" in candidate_create_payload and candidate_create_payload["media"] is not None:
                    if not isinstance(candidate_create_payload["media"], list):
                        raise SocialAPIError(422, "invalid_media", "Danh sách media riêng của kênh không hợp lệ.", platform=clean_plat)
                    effective_target_media = validate_social_media_items(
                        [
                            {
                                "bucket": m["bucket"],
                                "filename": m["filename"],
                                **({"caption": m["caption"]} if isinstance(m.get("caption"), str) else {}),
                                **({"alt_text": m["alt_text"]} if isinstance(m.get("alt_text"), str) else {}),
                                **({"role": m["role"]} if m.get("role") == "video_cover" else {}),
                            }
                            for m in candidate_create_payload["media"]
                            if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                        ],
                        safe_upload_path_fn=safe_upload_path_fn,
                        max_items=35 if clean_plat == "tiktok" else MAX_MEDIA_ITEMS_PER_POST,
                    )
                    candidate_create_payload["media"] = [
                        {
                            "bucket": vm["bucket"],
                            "filename": vm["filename"],
                            "media_kind": vm["media_kind"],
                            **({"caption": vm["caption"]} if vm.get("caption") else {}),
                            **({"alt_text": vm["alt_text"]} if vm.get("alt_text") else {}),
                            **({"role": vm["role"]} if vm.get("role") == "video_cover" else {}),
                        }
                        for vm in effective_target_media
                    ]
                cleaned_payload = provider.validate_target_payload(
                    candidate_create_payload,
                    post_title=post_title,
                    post_body=post_body,
                    media=effective_target_media,
                    account=acc_obj,
                )
                initial_state = "draft"

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id FROM `{t_targets}` WHERE post_id=%s AND platform=%s AND social_account_id=%s LIMIT 1",
                    (post_id, clean_plat, social_account_id),
                )
                if cur.fetchone():
                    raise SocialAPIError(
                        status_code=409,
                        code="duplicate_target",
                        message="Bài viết này đã có kênh đích trùng với tài khoản đã chọn.",
                        platform=clean_plat,
                    )

                now = utc_now()
                payload_json = json.dumps(cleaned_payload, ensure_ascii=False, separators=(",", ":"))
                cur.execute(
                    f"INSERT INTO `{t_targets}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, "
                    "`attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, %s, %s, %s, 0, %s, %s)",
                    (post_id, clean_plat, social_account_id, payload_json, initial_state, now, now),
                )
                target_id = int(cur.lastrowid)
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="target_created",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=clean_plat,
                    result_code=initial_state,
                    details={"post_id": post_id, "social_account_id": social_account_id},
                )
                cur.execute(
                    f"SELECT t.*, a.display_name AS account_display_name, "
                    f"a.external_account_id AS account_external_id, a.status AS account_status "
                    f"FROM `{t_targets}` t "
                    f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                    f"WHERE t.id=%s LIMIT 1",
                    (target_id,),
                )
                created_target = cur.fetchone()
            conn.commit()

        serialized_created = _serialize_target_row(created_target)
        serialized_created["active_job"] = None
        return serialized_created

    @router.patch("/api/admin/social/targets/{target_id}")
    def update_social_post_target(
        target_id: int,
        payload: SocialTargetPatchPayload,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần cập nhật.")

            post_id = int(target_row["post_id"])
            post_row = _load_active_post(conn, post_id)
            plat = str(target_row["platform"])
            current_state = str(target_row["state"])

            if payload.expected_target_version is not None:
                curr_ver = int(target_row.get("target_version") or 1)
                if curr_ver != int(payload.expected_target_version):
                    raise SocialAPIError(
                        status_code=409,
                        code="target_version_conflict",
                        message="Dữ liệu kênh này vừa được cập nhật hoặc đồng bộ từ phiên khác. Vui lòng tải lại bản mới nhất trước khi lưu để không mất nội dung.",
                        platform=plat,
                    )

            _assert_no_arbitrary_target_ids(payload.platform_payload, platform=plat)

            next_social_account_id = int(target_row.get("social_account_id") or 0)
            reset_manual_share_meta = False

            if plat == "zalo_personal":
                if current_state not in {"manual_share_required", "manually_shared", "draft", "failed"}:
                    raise SocialAPIError(
                        status_code=409,
                        code="target_not_editable",
                        message="Không thể chỉnh sửa kênh Zalo cá nhân đã bị xóa.",
                        platform="zalo_personal",
                    )
                cleaned_payload = _validate_zalo_personal_payload(
                    payload.platform_payload,
                    safe_upload_path_fn=safe_upload_path_fn,
                    inherited_media=_parse_json_list(post_row.get("media_json")),
                )
                next_state = "manual_share_required"
                next_social_account_id = 0
                if current_state == "manually_shared":
                    reset_manual_share_meta = True
            else:
                if current_state not in {"draft", "ready", "failed", "queued"}:
                    raise SocialAPIError(
                        status_code=409,
                        code="target_not_editable",
                        message="Không thể ghi đè trực tiếp cấu hình kênh đang xuất bản hoặc đã đăng.",
                        platform=plat,
                    )
                if payload.social_account_id is not None:
                    next_social_account_id = int(payload.social_account_id)

                acc_obj: SocialAccount | None = None
                if next_social_account_id > 0:
                    with conn.cursor() as cur:
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (next_social_account_id,))
                        acc_row = cur.fetchone()
                    if not acc_row:
                        raise SocialAPIError(
                            status_code=404,
                            code="account_not_found",
                            message="Không tìm thấy tài khoản mạng xã hội đã chọn.",
                            platform=plat,
                        )
                    if str(acc_row["platform"]) != plat:
                        raise SocialAPIError(
                            status_code=422,
                            code="account_platform_mismatch",
                            message="Tài khoản mạng xã hội không thuộc nền tảng đã chọn.",
                            platform=plat,
                        )
                    acc_obj = SocialAccount(
                        id=next_social_account_id,
                        platform=plat,
                        external_account_id=str(acc_row["external_account_id"]),
                        display_name=str(acc_row.get("display_name") or ""),
                        status=str(acc_row.get("status") or "connected"),
                        granted_scopes=tuple(
                            str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()
                        ),
                        capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
                    )
                provider = get_social_provider(plat)
                effective_patch_media = _parse_json_list(post_row.get("media_json"))
                candidate_patch_payload = dict(payload.platform_payload)
                if "media" in candidate_patch_payload and candidate_patch_payload["media"] is not None:
                    if not isinstance(candidate_patch_payload["media"], list):
                        raise SocialAPIError(422, "invalid_media", "Danh sách media riêng của kênh không hợp lệ.", platform=plat)
                    effective_patch_media = validate_social_media_items(
                        [
                            {
                                "bucket": m["bucket"],
                                "filename": m["filename"],
                                **({"caption": m["caption"]} if isinstance(m.get("caption"), str) else {}),
                                **({"alt_text": m["alt_text"]} if isinstance(m.get("alt_text"), str) else {}),
                                **({"role": m["role"]} if m.get("role") == "video_cover" else {}),
                            }
                            for m in candidate_patch_payload["media"]
                            if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                        ],
                        safe_upload_path_fn=safe_upload_path_fn,
                        max_items=35 if plat == "tiktok" else MAX_MEDIA_ITEMS_PER_POST,
                    )
                    candidate_patch_payload["media"] = [
                        {
                            "bucket": vm["bucket"],
                            "filename": vm["filename"],
                            "media_kind": vm["media_kind"],
                            **({"caption": vm["caption"]} if vm.get("caption") else {}),
                            **({"alt_text": vm["alt_text"]} if vm.get("alt_text") else {}),
                            **({"role": vm["role"]} if vm.get("role") == "video_cover" else {}),
                        }
                        for vm in effective_patch_media
                    ]
                cleaned_payload = provider.validate_target_payload(
                    candidate_patch_payload,
                    post_title=post_row.get("title"),
                    post_body=str(post_row.get("body_text") or ""),
                    media=effective_patch_media,
                    account=acc_obj,
                )
                next_state = "queued" if current_state == "queued" else "draft"

            now = utc_now()
            payload_json = json.dumps(cleaned_payload, ensure_ascii=False, separators=(",", ":"))
            if plat != "zalo_personal" and next_state == "queued":
                candidate_target_row = {
                    **target_row,
                    "social_account_id": next_social_account_id,
                    "platform_payload_json": payload_json,
                    "state": "queued",
                }
                _validate_target_ready_for_publish(
                    conn,
                    target_row=candidate_target_row,
                    post_row=post_row,
                )

            with conn.cursor() as cur:
                if next_social_account_id != int(target_row.get("social_account_id") or 0):
                    cur.execute(
                        f"SELECT id FROM `{t_targets}` WHERE post_id=%s AND platform=%s AND social_account_id=%s AND id != %s LIMIT 1",
                        (post_id, plat, next_social_account_id, target_id),
                    )
                    if cur.fetchone():
                        raise SocialAPIError(
                            status_code=409,
                            code="duplicate_target",
                            message="Bài viết đã có kênh đích gắn với tài khoản này.",
                            platform=plat,
                        )
                ver_clause = ", `target_version`=`target_version` + 1" if "target_version" in target_row else ""
                if reset_manual_share_meta:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `platform_payload_json`=%s, `state`=%s, "
                        f"`manually_shared_at`=NULL, `manually_shared_by`=NULL, `updated_at`=%s{ver_clause} WHERE id=%s",
                        (payload_json, next_state, now, target_id),
                    )
                else:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `social_account_id`=%s, `platform_payload_json`=%s, "
                        f"`state`=%s, `updated_at`=%s{ver_clause} WHERE id=%s",
                        (next_social_account_id, payload_json, next_state, now, target_id),
                    )
                reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="target_updated",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=plat,
                    result_code=next_state,
                    details={"post_id": post_id},
                )
                cur.execute(
                    f"SELECT t.*, a.display_name AS account_display_name, "
                    f"a.external_account_id AS account_external_id, a.status AS account_status "
                    f"FROM `{t_targets}` t "
                    f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                    f"WHERE t.id=%s LIMIT 1",
                    (target_id,),
                )
                updated_target = cur.fetchone()
            active_jobs_map = _fetch_active_jobs_by_target_ids(conn, [target_id])
            conn.commit()

        serialized_updated = _serialize_target_row(updated_target)
        serialized_updated["active_job"] = active_jobs_map.get(target_id)
        return serialized_updated

    # =========================================================================
    # STAGE 3: PUBLISH, SCHEDULE, JOBS, RETRY, DELETE & PUBLICATIONS HISTORY
    # =========================================================================

    def _validate_target_ready_for_publish(
        conn: pymysql.Connection,
        *,
        target_row: dict[str, Any],
        post_row: dict[str, Any],
    ) -> SocialAccount:
        plat = str(target_row["platform"])
        if plat == "zalo_personal":
            raise SocialAPIError(
                status_code=409,
                code="manual_share_only",
                message="Kênh Zalo cá nhân chỉ hỗ trợ chia sẻ thủ công qua gói QR/Mobile, không hỗ trợ xuất bản tự động qua API.",
                platform="zalo_personal",
            )
        if plat not in OAUTH_PLATFORMS:
            raise SocialAPIError(422, "unsupported_platform", "Nền tảng kênh đích không hợp lệ.", platform=plat)

        if str(post_row.get("state")) == "cancelled" or post_row.get("deleted_at") is not None:
            raise SocialAPIError(409, "post_cancelled", "Bài viết gốc đã bị hủy hoặc xóa.", platform=plat)

        social_account_id = int(target_row.get("social_account_id") or 0)
        if social_account_id <= 0:
            raise SocialAPIError(
                status_code=409,
                code="social_account_required",
                message="Vui lòng kết nối tài khoản cho kênh này trước khi xuất bản hoặc hẹn giờ.",
                platform=plat,
            )
        t_accounts = table_name_fn("social_accounts")
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (social_account_id,))
            acc_row = cur.fetchone()
        if not acc_row:
            raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội đã chọn.", platform=plat)
        if str(acc_row["platform"]) != plat:
            raise SocialAPIError(422, "account_platform_mismatch", "Tài khoản không khớp nền tảng kênh đích.", platform=plat)
        if (
            not int(acc_row.get("is_active") or 0)
            or str(acc_row.get("status")) != "connected"
            or not acc_row.get("access_token_ciphertext")
        ):
            raise SocialAPIError(
                status_code=409,
                code="account_not_connected",
                message="Tài khoản mạng xã hội đã ngắt kết nối hoặc cần ủy quyền lại OAuth.",
                platform=plat,
            )

        scopes = tuple(str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip())
        caps_dict = _parse_json_dict(acc_row.get("capabilities_json"))
        acc_obj = SocialAccount(
            id=social_account_id,
            platform=plat,
            external_account_id=str(acc_row["external_account_id"]),
            display_name=str(acc_row.get("display_name") or ""),
            status=str(acc_row.get("status") or "connected"),
            granted_scopes=scopes,
            capabilities=caps_dict,
        )

        target_opts = _parse_json_dict(target_row.get("platform_payload_json"))
        post_media_raw = _parse_json_list(post_row.get("media_json"))
        effective_media_source = (
            target_opts["media"]
            if "media" in target_opts and isinstance(target_opts.get("media"), list)
            else post_media_raw
        )
        # Re-verify every media file on disk before accepting a publish/schedule/edit job!
        verified_media = validate_social_media_items(
            [
                {
                    "bucket": m["bucket"],
                    "filename": m["filename"],
                    **({"caption": m["caption"]} if isinstance(m.get("caption"), str) else {}),
                    **({"alt_text": m["alt_text"]} if isinstance(m.get("alt_text"), str) else {}),
                    **({"role": m["role"]} if m.get("role") == "video_cover" else {}),
                }
                for m in effective_media_source
                if isinstance(m, dict) and m.get("bucket") and m.get("filename")
            ],
            safe_upload_path_fn=safe_upload_path_fn,
            max_items=35 if plat == "tiktok" else MAX_MEDIA_ITEMS_PER_POST,
        )

        # F2 & M1.1 rule: Videos stream directly from local disk to Zalo OA / Facebook / TikTok APIs without R2!
        tiktok_needs_public_photo_url = (
            plat == "tiktok"
            and not target_opts.get("media_urls")
            and any(m.get("media_kind") == "image" and m.get("role") != "video_cover" for m in verified_media)
        )
        requires_public_media_url = bool(verified_media) and (
            tiktok_needs_public_photo_url
            or (plat == "zalo_oa" and any(m.get("media_kind") == "image" for m in verified_media))
            or (plat == "facebook_page" and any(m.get("media_kind") == "image" and m.get("role") != "video_cover" for m in verified_media))
        )
        if requires_public_media_url and not get_social_media_public_base_url():
            raise SocialAPIError(
                status_code=409,
                code="media_public_domain_unconfigured",
                message="Chưa cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL / R2 HTTPS công khai để nền tảng tải tệp ảnh.",
                platform=plat,
            )

        for vm in verified_media:
            if vm.get("media_kind") == "video":
                v_path = safe_upload_path_fn(vm["bucket"], vm["filename"])
                if v_path is not None:
                    validate_video_for_platform(probe_video_file(v_path), plat)

        provider = get_social_provider(plat)
        provider.validate_target_payload(
            target_opts,
            post_title=post_row.get("title"),
            post_body=str(post_row.get("body_text") or ""),
            media=verified_media,
            account=acc_obj,
        )

        post_title = str(post_row.get("title") or "").strip()
        post_body = str(post_row.get("body_text") or "").strip()

        if plat == "zalo_oa":
            has_video = any(m.get("media_kind") == "video" for m in verified_media)
            eff_body = str(target_opts.get("body_text") or post_body).strip()
            if not eff_body:
                raise SocialAPIError(422, "zalo_body_required", "Nội dung bài viết Zalo OA không được để trống.", platform="zalo_oa")
            eff_title = derive_zalo_oa_title(
                target_opts.get("title") if isinstance(target_opts.get("title"), str) else None,
                post_title or None,
                eff_body,
            )
            raw_opt_desc = target_opts.get("description")
            eff_desc = raw_opt_desc.strip() if isinstance(raw_opt_desc, str) else ""
            has_cover = bool(str(target_opts.get("cover_photo_url") or "").strip()) or any(
                m.get("media_kind") == "image" for m in verified_media
            )
            if not eff_title or len(eff_title) > 150:
                raise SocialAPIError(
                    422,
                    "zalo_title_required",
                    "Bài viết Zalo OA bắt buộc có tiêu đề từ 1 đến 150 ký tự.",
                    platform="zalo_oa",
                )
            if not eff_desc:
                raise SocialAPIError(
                    422,
                    "zalo_oa_description_required",
                    "Bài viết Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi đăng, hẹn giờ hoặc cập nhật. Vui lòng bổ sung Tóm tắt hoặc nhấn 'Tự trích từ nội dung' (bạn vẫn có thể Lưu nháp khi để trống).",
                    platform="zalo_oa",
                )
            if len(eff_desc) > 300:
                raise SocialAPIError(
                    422,
                    "description_too_long",
                    "Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.",
                    platform="zalo_oa",
                )
            if not has_cover:
                raise SocialAPIError(
                    422,
                    "zalo_video_cover_required" if has_video else "zalo_cover_required",
                    (
                        "Bài video Zalo OA bắt buộc chọn 1 Ảnh bìa đại diện (16:9) trong mục Video trước khi đăng hoặc hẹn giờ."
                        if has_video
                        else "Bài viết Zalo OA bắt buộc đính kèm ảnh bìa hoặc cover_photo_url HTTPS."
                    ),
                    platform="zalo_oa",
                )

        elif plat == "facebook_page":
            if "pages_manage_posts" not in scopes:
                raise SocialAPIError(
                    409,
                    "permission_missing",
                    "Tài khoản Facebook Page thiếu quyền pages_manage_posts.",
                    platform="facebook_page",
                )
            page_tasks = caps_dict.get("page_tasks")
            if isinstance(page_tasks, list) and "CREATE_CONTENT" not in page_tasks:
                raise SocialAPIError(
                    409,
                    "permission_missing",
                    "Facebook Page chưa cấp quyền tác vụ CREATE_CONTENT.",
                    platform="facebook_page",
                )
            eff_msg = str(target_opts.get("message") or post_body).strip()
            has_img_or_vid = any(m.get("media_kind") in {"image", "video"} for m in verified_media)
            if not eff_msg and not target_opts.get("link") and not has_img_or_vid:
                raise SocialAPIError(
                    422,
                    "facebook_content_required",
                    "Bài đăng Facebook Page cần nội dung văn bản, liên kết hoặc hình ảnh.",
                    platform="facebook_page",
                )

        elif plat == "tiktok":
            post_mode = str(target_opts.get("post_mode") or "DIRECT_POST").upper()
            privacy = str(target_opts.get("privacy_level") or "").upper()
            if post_mode == "DIRECT_POST":
                if "video.publish" not in scopes:
                    raise SocialAPIError(409, "permission_missing", "Thiếu quyền video.publish trên TikTok.", platform="tiktok")
                if not privacy:
                    raise SocialAPIError(
                        422,
                        "privacy_required",
                        "Đăng trực tiếp lên TikTok bắt buộc chọn privacy_level rõ ràng.",
                        platform="tiktok",
                    )
                if privacy != "SELF_ONLY" and not env_bool("TIKTOK_APP_AUDIT_APPROVED", False):
                    raise SocialAPIError(
                        409,
                        "tiktok_unaudited_public_blocked",
                        "Ứng dụng TikTok chưa qua audit (TIKTOK_APP_AUDIT_APPROVED=false); đăng trực tiếp chỉ cho phép chế độ riêng tư SELF_ONLY hoặc chuyển sang gửi bản nháp MEDIA_UPLOAD.",
                        platform="tiktok",
                    )
                stored_priv_opts = caps_dict.get("privacy_level_options")
                if isinstance(stored_priv_opts, list) and stored_priv_opts and privacy not in stored_priv_opts:
                    raise SocialAPIError(
                        409,
                        "tiktok_privacy_disallowed_for_creator",
                        "Chế độ hiển thị đã chọn không nằm trong privacy_level_options của tài khoản TikTok này.",
                        platform="tiktok",
                    )
            else:
                if "video.upload" not in scopes:
                    raise SocialAPIError(409, "permission_missing", "Thiếu quyền video.upload trên TikTok.", platform="tiktok")

            has_media = bool(verified_media) or bool(target_opts.get("media_urls"))
            if not has_media:
                raise SocialAPIError(
                    422,
                    "tiktok_media_required",
                    "TikTok bắt buộc đính kèm video hoặc hình ảnh hợp lệ để xuất bản.",
                    platform="tiktok",
                )
            is_video_post = any(m.get("media_kind") == "video" for m in verified_media)
            photo_media_items = [
                m
                for m in verified_media
                if m.get("media_kind") == "image" and m.get("role") != "video_cover"
            ]
            if not is_video_post and (photo_media_items or target_opts.get("media_urls")):
                verified_prefixes = get_verified_tiktok_prefixes()
                if not verified_prefixes:
                    raise SocialAPIError(
                        409,
                        "tiktok_unverified_media_domain",
                        "Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES HTTPS đã xác minh cho ảnh TikTok PHOTO.",
                        platform="tiktok",
                    )
                req_img_reshape = str(target_opts.get("reshape_image_mode") or "keep").strip()
                for m in photo_media_items:
                    ext = Path(str(m["filename"])).suffix.lower()
                    will_write_social_jpg = ext == ".png" or req_img_reshape != "keep"
                    chk_bucket = "social" if will_write_social_jpg else str(m["bucket"])
                    chk_name = "ttimg_converted.jpg" if will_write_social_jpg else str(m["filename"])
                    sample_url = build_public_media_url(chk_bucket, chk_name, platform="tiktok")
                    if not any(sample_url.startswith(pref) for pref in verified_prefixes):
                        raise SocialAPIError(
                            409,
                            "tiktok_unverified_media_domain",
                            "SOCIAL_MEDIA_PUBLIC_BASE_URL không thuộc domain/prefix đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                            platform="tiktok",
                        )

        return acc_obj

    def _find_or_enqueue_job(
        conn: pymysql.Connection,
        *,
        target_id: int,
        account_id: int,
        job_type: str,
        idempotency_key: str,
        available_at: datetime,
        now: datetime,
        payload_dict: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], bool]:
        """
        Idempotently insert a job row or return the existing active/succeeded job
        with the exact same `idempotency_key`. Returns `(job_row, is_replay)`.
        """
        t_jobs = table_name_fn("social_jobs")
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (idempotency_key,))
            existing = cur.fetchone()
            if existing:
                if int(existing.get("target_id") or 0) != target_id or str(existing.get("job_type")) != job_type:
                    raise SocialAPIError(
                        status_code=409,
                        code="idempotency_key_conflict",
                        message="Khóa idempotency_key đã được dùng cho một tác vụ hoặc kênh đích khác.",
                    )
                if str(existing["state"]) in {"queued", "running", "succeeded"}:
                    return existing, True
                raise SocialAPIError(
                    status_code=409,
                    code="idempotency_key_exhausted",
                    message=f"Khóa idempotency_key này thuộc tác vụ đã kết thúc ({existing['state']}); hãy tạo khóa mới.",
                )

            cur.execute(
                f"SELECT id, state FROM `{t_jobs}` "
                "WHERE target_id=%s AND job_type=%s AND state IN ('queued', 'running') LIMIT 1",
                (target_id, job_type),
            )
            active_other = cur.fetchone()
            if active_other:
                raise SocialAPIError(
                    status_code=409,
                    code="job_already_active",
                    message="Kênh đích này đang có tác vụ cùng loại đang xếp hàng hoặc đang xử lý.",
                )

            payload_json = (
                json.dumps(payload_dict, ensure_ascii=False, separators=(",", ":"))
                if payload_dict
                else None
            )
            cur.execute(
                f"INSERT INTO `{t_jobs}` "
                "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                "`max_attempts`, `lease_until`, `locked_by`, `idempotency_key`, `payload_json`, `created_at`, `updated_at`) "
                "VALUES (%s, %s, %s, 'queued', %s, 0, 4, NULL, NULL, %s, %s, %s, %s)",
                (target_id, account_id, job_type, available_at, idempotency_key, payload_json, now, now),
            )
            new_job_id = int(cur.lastrowid)
            cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (new_job_id,))
            created = cur.fetchone()
        return created, False

    @router.post("/api/admin/social/targets/{target_id}/publish", status_code=202)
    def publish_social_target(
        target_id: int,
        payload: TargetPublishRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if payload.confirmed is not True:
            raise SocialAPIError(
                status_code=422,
                code="confirmation_required",
                message="Phải xác nhận rõ ràng (confirmed=true) trước khi xếp hàng đăng bài.",
            )

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_jobs = table_name_fn("social_jobs")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần đăng.")

            plat = str(target_row["platform"])
            if plat == "zalo_personal":
                raise SocialAPIError(
                    status_code=409,
                    code="manual_share_only",
                    message="Zalo cá nhân chỉ hỗ trợ tạo gói chia sẻ QR/Mobile thủ công, không hỗ trợ đăng tự động.",
                    platform="zalo_personal",
                )

            post_id = int(target_row["post_id"])
            post_row = _load_active_post(conn, post_id)

            default_idem = f"publish:target:{target_id}:a:{int(target_row.get('attempt_count') or 0)}"
            idem_key = _normalize_idempotency_key(payload.idempotency_key, default_key=default_idem)

            # Check idempotent replay before rejecting 'queued'/'publishing'/'published' state!
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (idem_key,))
                existing_job = cur.fetchone()
            if existing_job:
                if int(existing_job.get("target_id") or 0) != target_id or str(existing_job.get("job_type")) != "publish":
                    raise SocialAPIError(409, "idempotency_key_conflict", "Khóa idempotency_key đã thuộc tác vụ khác.")
                if str(existing_job["state"]) in {"queued", "running", "succeeded"}:
                    return {
                        "job_id": int(existing_job["id"]),
                        "target_id": target_id,
                        "post_id": post_id,
                        "state": str(existing_job["state"]),
                        "idempotency_key": idem_key,
                        "idempotent_replay": True,
                    }

            curr_state = str(target_row.get("state") or "draft")
            if curr_state not in {"draft", "ready"}:
                raise SocialAPIError(
                    status_code=409,
                    code="invalid_target_state",
                    message=f"Kênh đích đang ở trạng thái '{curr_state}'; không thể gọi publish mới (dùng /retry nếu failed).",
                    platform=plat,
                )

            acc_obj = _validate_target_ready_for_publish(conn, target_row=target_row, post_row=post_row)
            conn.commit()
            now = utc_now()

            def _publish_enqueue_tx() -> tuple[dict[str, Any], bool]:
                # Consistent parent -> child lock ordering: social_posts -> social_post_targets -> social_jobs
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                with conn.cursor() as lock_cur:
                    try:
                        lock_cur.execute(
                            f"SELECT id FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                            (target_id,),
                        )
                        lock_cur.fetchone()
                    except pymysql.err.OperationalError:
                        raise
                    except Exception:
                        pass
                j_row, replay = _find_or_enqueue_job(
                    conn,
                    target_id=target_id,
                    account_id=acc_obj.id,
                    job_type="publish",
                    idempotency_key=idem_key,
                    available_at=now,
                    now=now,
                )
                if not replay:
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='queued', `last_error_code`=NULL, "
                            "`last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                            (now, target_id),
                        )
                    reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="target_publish_queued",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=plat,
                        result_code="queued",
                        details={"job_id": int(j_row["id"]), "post_id": post_id},
                    )
                conn.commit()
                return j_row, replay

            job_row, is_replay = run_db_tx_with_deadlock_retry(_publish_enqueue_tx, max_attempts=3, conn=conn)

        return {
            "job_id": int(job_row["id"]),
            "target_id": target_id,
            "post_id": post_id,
            "state": str(job_row["state"]),
            "idempotency_key": idem_key,
            "idempotent_replay": is_replay,
        }

    @router.post("/api/admin/social/posts/{post_id}/schedule", status_code=202)
    def schedule_social_post(
        post_id: int,
        payload: PostScheduleRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if payload.confirmed is not True:
            raise SocialAPIError(
                status_code=422,
                code="confirmation_required",
                message="Phải xác nhận rõ ràng (confirmed=true) trước khi hẹn giờ đăng bài.",
            )

        scheduled_utc, tz_label = parse_iso8601_to_utc(payload.scheduled_at, field_name="scheduled_at")
        now = utc_now()
        if scheduled_utc <= now:
            raise SocialAPIError(
                status_code=422,
                code="schedule_time_in_past",
                message="Thời điểm hẹn giờ đăng bài phải lớn hơn thời điểm hiện tại.",
            )

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_posts = table_name_fn("social_posts")
        t_targets = table_name_fn("social_post_targets")
        t_jobs = table_name_fn("social_jobs")

        with connection_factory() as conn:
            post_row = _load_active_post(conn, post_id)
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM `{t_targets}` WHERE post_id=%s AND state != 'deleted' ORDER BY id ASC",
                    (post_id,),
                )
                target_rows = cur.fetchall()

            requested_ids_set: set[int] | None = None
            if payload.target_ids is not None:
                clean_req_ids = [int(x) for x in payload.target_ids if int(x) > 0]
                if not clean_req_ids:
                    raise SocialAPIError(
                        status_code=422,
                        code="empty_schedule_target_ids",
                        message="Danh sách kênh hẹn giờ (target_ids) không được rỗng.",
                    )
                existing_ids_on_post = {int(tr["id"]) for tr in target_rows}
                unknown_tids = [x for x in clean_req_ids if x not in existing_ids_on_post]
                if unknown_tids:
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_schedule_target_ids",
                        message="Có mã kênh đích trong target_ids không thuộc bài viết này.",
                    )
                requested_ids_set = set(clean_req_ids)

            schedulable: list[tuple[dict[str, Any], SocialAccount]] = []
            target_reports: list[dict[str, Any]] = []
            has_already_published_sibling = False

            for tr in target_rows:
                tid = int(tr["id"])
                plat = str(tr["platform"])
                t_state = str(tr["state"])

                if t_state in {"published", "manually_shared", "queued_in_inbox"}:
                    has_already_published_sibling = True

                if requested_ids_set is not None and tid not in requested_ids_set:
                    target_reports.append(
                        {"target_id": tid, "platform": plat, "state": t_state, "scheduled": False, "reason": "not_selected"}
                    )
                    continue

                if plat == "zalo_personal":
                    target_reports.append(
                        {"target_id": tid, "platform": plat, "state": t_state, "scheduled": False, "reason": "manual_share_only"}
                    )
                    continue
                if t_state in {"published", "publishing", "queued_in_inbox", "delete_queued"}:
                    target_reports.append(
                        {"target_id": tid, "platform": plat, "state": t_state, "scheduled": False, "reason": f"already_{t_state}"}
                    )
                    continue
                if t_state in {"draft", "ready", "failed", "queued"}:
                    acc_obj = _validate_target_ready_for_publish(conn, target_row=tr, post_row=post_row)
                    schedulable.append((tr, acc_obj))

            if not schedulable:
                raise SocialAPIError(
                    status_code=409,
                    code="no_schedulable_targets",
                    message="Bài viết chưa có kênh OAuth khả dụng (Zalo OA, Facebook Page hoặc TikTok) để hẹn giờ đăng tự động.",
                )

            conn.commit()
            epoch_tag = int((scheduled_utc - datetime(1970, 1, 1)).total_seconds())
            base_target_reports = list(target_reports)

            def _schedule_post_tx() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
                # Consistent parent -> child lock ordering: social_posts -> social_post_targets -> social_jobs
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                local_jobs: list[dict[str, Any]] = []
                local_reports: list[dict[str, Any]] = list(base_target_reports)

                with conn.cursor() as cur:
                    for tr, acc_obj in schedulable:
                        tid = int(tr["id"])
                        plat = str(tr["platform"])
                        # Lock/update target row BEFORE touching social_jobs
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='queued', `provider_publish_id`=NULL, "
                            "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                            (now, tid),
                        )
                        # Cancel any prior queued publish job on this target if rescheduling.
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `updated_at`=%s "
                            "WHERE target_id=%s AND job_type='publish' AND state='queued'",
                            (now, tid),
                        )
                        idem_key = f"schedule:target:{tid}:at:{epoch_tag}:a:{int(tr.get('attempt_count') or 0)}"[:191]
                        cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (idem_key,))
                        existing = cur.fetchone()
                        if existing and str(existing["state"]) == "cancelled":
                            idem_key = f"{idem_key}:{secrets.token_hex(3)}"[:191]

                        job_row, _ = _find_or_enqueue_job(
                            conn,
                            target_id=tid,
                            account_id=acc_obj.id,
                            job_type="publish",
                            idempotency_key=idem_key,
                            available_at=scheduled_utc,
                            now=now,
                        )
                        local_jobs.append(
                            {
                                "job_id": int(job_row["id"]),
                                "target_id": tid,
                                "platform": plat,
                                "available_at": format_utc_iso8601(scheduled_utc),
                                "idempotency_key": idem_key,
                            }
                        )
                        local_reports.append(
                            {
                                "target_id": tid,
                                "platform": plat,
                                "state": "queued",
                                "scheduled": True,
                                "job_id": int(job_row["id"]),
                            }
                        )

                    if has_already_published_sibling:
                        cur.execute(
                            f"UPDATE `{t_posts}` SET `scheduled_at`=%s, `scheduled_timezone`=%s, "
                            "`updated_by_admin_id`=%s, `updated_at`=%s WHERE id=%s AND deleted_at IS NULL",
                            (scheduled_utc, tz_label, admin_id, now, post_id),
                        )
                        reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                    else:
                        cur.execute(
                            f"UPDATE `{t_posts}` SET `state`='scheduled', `scheduled_at`=%s, `scheduled_timezone`=%s, "
                            "`updated_by_admin_id`=%s, `updated_at`=%s WHERE id=%s AND deleted_at IS NULL",
                            (scheduled_utc, tz_label, admin_id, now, post_id),
                        )
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="post_scheduled",
                        object_type="social_post",
                        object_id=post_id,
                        result_code="scheduled",
                        details={
                            "scheduled_at": format_utc_iso8601(scheduled_utc),
                            "scheduled_timezone": tz_label,
                            "job_count": len(local_jobs),
                        },
                    )
                conn.commit()
                return local_jobs, local_reports

            enqueued_jobs, target_reports = run_db_tx_with_deadlock_retry(
                _schedule_post_tx,
                max_attempts=3,
                conn=conn,
            )

        return {
            "post_id": post_id,
            "state": "scheduled",
            "scheduled_at": format_utc_iso8601(scheduled_utc),
            "scheduled_timezone": tz_label,
            "jobs": enqueued_jobs,
            "targets": target_reports,
        }

    @router.post("/api/admin/social/jobs/{job_id}/cancel")
    def cancel_social_job(
        job_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_jobs = table_name_fn("social_jobs")
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")
        now = utc_now()

        with connection_factory() as conn:
            def _cancel_job_tx() -> dict[str, Any]:
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
                    initial_job = cur.fetchone()
                    if not initial_job:
                        raise SocialAPIError(404, "job_not_found", "Không tìm thấy tác vụ hàng đợi.")

                    target_id = int(initial_job["target_id"]) if initial_job.get("target_id") is not None else None
                    pre_target: dict[str, Any] | None = None
                    if target_id is not None:
                        cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                        pre_target = cur.fetchone()
                conn.commit()

                # Acquire hierarchy locks in consistent parent -> child order:
                # social_posts -> social_post_targets -> social_jobs
                if pre_target is not None:
                    lock_social_post_hierarchy_root(
                        conn,
                        table_name_fn=table_name_fn,
                        post_id=int(pre_target["post_id"]),
                    )
                    with conn.cursor() as lock_cur:
                        try:
                            lock_cur.execute(
                                f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                                (target_id,),
                            )
                            pre_target = lock_cur.fetchone() or pre_target
                        except pymysql.err.OperationalError:
                            raise
                        except Exception:
                            pass

                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s "
                        "WHERE id=%s AND `state`='queued'",
                        (now, job_id),
                    )
                    updated_count = int(cur.rowcount or 0)
                    cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
                    j_row = cur.fetchone()
                    if not j_row:
                        conn.rollback()
                        raise SocialAPIError(404, "job_not_found", "Không tìm thấy tác vụ hàng đợi.")
                    if updated_count != 1:
                        conn.rollback()
                        raise SocialAPIError(
                            status_code=409,
                            code="job_not_cancellable",
                            message=f"Không thể hủy tác vụ đang ở trạng thái '{j_row['state']}'.",
                        )

                    job_type = str(j_row["job_type"])
                    plat: str | None = None
                    if target_id is not None and pre_target is not None:
                        plat = str(pre_target["platform"])
                        post_id = int(pre_target["post_id"])
                        cur.execute(
                            f"SELECT 1 FROM `{t_jobs}` WHERE target_id=%s AND state IN ('queued', 'running') LIMIT 1",
                            (target_id,),
                        )
                        still_active = cur.fetchone() is not None
                        if not still_active:
                            if job_type in {"publish", "poll_status"} and str(pre_target["state"]) == "queued":
                                cur.execute(
                                    f"UPDATE `{t_targets}` SET `state`='draft', `updated_at`=%s WHERE id=%s",
                                    (now, target_id),
                                )
                            elif job_type == "delete" and str(pre_target["state"]) == "delete_queued":
                                cur.execute(
                                    f"UPDATE `{t_targets}` SET `state`='published', `updated_at`=%s WHERE id=%s",
                                    (now, target_id),
                                )

                        # Clear post scheduled_at if no queued publish jobs remain on the post.
                        cur.execute(
                            f"SELECT 1 FROM `{t_jobs}` j "
                            f"INNER JOIN `{t_targets}` tt ON tt.id = j.target_id "
                            "WHERE tt.post_id=%s AND j.state IN ('queued', 'running') LIMIT 1",
                            (post_id,),
                        )
                        if cur.fetchone() is None:
                            cur.execute(
                                f"UPDATE `{t_posts}` SET `scheduled_at`=NULL, `scheduled_timezone`=NULL "
                                "WHERE id=%s AND `state`='scheduled'",
                                (post_id,),
                            )
                        reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)

                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="job_cancelled",
                        object_type="social_job",
                        object_id=job_id,
                        platform=plat,
                        result_code="cancelled",
                        details={"job_type": job_type, "target_id": target_id},
                    )
                conn.commit()
                return j_row

            job_row = run_db_tx_with_deadlock_retry(_cancel_job_tx, max_attempts=3, conn=conn)

        return _serialize_job_row(job_row)

    @router.get("/api/admin/social/jobs/{job_id}")
    def get_social_job(
        job_id: int,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_jobs = table_name_fn("social_jobs")
        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
            row = cur.fetchone()
        if not row:
            raise SocialAPIError(404, "job_not_found", "Không tìm thấy tác vụ hàng đợi.")
        return _serialize_job_row(row)

    @router.get("/api/admin/social/publications")
    def list_social_publications(
        account_id: int | None = Query(default=None, ge=1),
        platform: str | None = Query(default=None, max_length=32),
        state: str | None = Query(default=None, max_length=40),
        state_group: str | None = Query(default=None, max_length=32),
        q: str | None = Query(default=None, max_length=120),
        from_ts: str | None = Query(default=None, alias="from", max_length=64),
        to_ts: str | None = Query(default=None, alias="to", max_length=64),
        limit: int = Query(default=20, ge=1, le=100),
        cursor: str | None = Query(default=None, max_length=256),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")

        clauses: list[str] = ["p.`deleted_at` IS NULL"]
        params: list[Any] = []

        if account_id is not None:
            clauses.append("t.`social_account_id`=%s")
            params.append(int(account_id))

        if platform is not None and platform.strip():
            clean_plat = platform.strip().lower()
            if clean_plat not in ALL_SOCIAL_PLATFORMS:
                raise SocialAPIError(422, "invalid_platform_filter", "Tham số lọc platform không hợp lệ.")
            clauses.append("t.`platform`=%s")
            params.append(clean_plat)

        if state is not None and state.strip():
            clean_state = state.strip().lower()
            if clean_state not in TARGET_STATES:
                raise SocialAPIError(422, "invalid_state_filter", "Tham số lọc state không hợp lệ.")
            clauses.append("t.`state`=%s")
            params.append(clean_state)

        state_group_map: dict[str, tuple[str, ...]] = {
            "published": ("published", "manually_shared", "queued_in_inbox"),
            "pending": ("queued", "publishing", "manual_share_required"),
            "draft": ("draft",),
            "failed": ("failed",),
            "deleted": ("delete_queued", "deleted"),
            "remote_deleted": ("deleted",),
        }
        if state_group is not None and state_group.strip():
            clean_group = state_group.strip().lower()
            if clean_group not in state_group_map:
                raise SocialAPIError(422, "invalid_state_group", "Tham số lọc state_group không hợp lệ.")
            if clean_group == "remote_deleted":
                clauses.append("t.`state`='deleted' AND t.`last_error_code`='remote_post_deleted'")
            else:
                group_states = state_group_map[clean_group]
                ph = ",".join(["%s"] * len(group_states))
                clauses.append(f"t.`state` IN ({ph})")
                params.extend(group_states)
        elif not (state and state.strip()):
            # F3 requirement: Exclude soft-deleted targets from the default active list while preserving
            # full history under the "deleted" / "remote_deleted" filters!
            clauses.append("t.`state` != 'deleted'")

        if q is not None and q.strip():
            q_clean = q.strip()
            like_pat = f"%{q_clean}%"
            clauses.append(
                "(COALESCE(p.`title`, '') LIKE %s OR p.`body_text` LIKE %s "
                "OR COALESCE(t.`platform_payload_json`, '') LIKE %s "
                "OR COALESCE(a.`display_name`, '') LIKE %s OR COALESCE(t.`external_post_id`, '') LIKE %s)"
            )
            params.extend([like_pat, like_pat, like_pat, like_pat, like_pat])

        if from_ts is not None and from_ts.strip():
            from_dt, _ = parse_iso8601_to_utc(from_ts, field_name="from")
            clauses.append("COALESCE(t.`published_at`, t.`manually_shared_at`, t.`updated_at`) >= %s")
            params.append(from_dt)

        if to_ts is not None and to_ts.strip():
            to_dt, _ = parse_iso8601_to_utc(to_ts, field_name="to")
            clauses.append("COALESCE(t.`published_at`, t.`manually_shared_at`, t.`updated_at`) <= %s")
            params.append(to_dt)

        if cursor is not None and cursor.strip():
            cursor_dt, cursor_id = _decode_post_cursor(cursor)
            clauses.append("(t.`updated_at` < %s OR (t.`updated_at` = %s AND t.`id` < %s))")
            params.extend([cursor_dt, cursor_dt, cursor_id])

        where_sql = " AND ".join(clauses)
        fetch_limit = int(limit) + 1

        active_jobs_by_target: dict[int, dict[str, Any]] = {}
        summary_counts: dict[str, Any] = {
            "total": 0,
            "published": 0,
            "pending": 0,
            "draft": 0,
            "failed": 0,
            "deleted": 0,
            "remote_deleted": 0,
            "by_platform": {p: 0 for p in ALL_SOCIAL_PLATFORMS},
        }

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT t.*, p.title AS post_title, p.body_text AS post_body_text, p.state AS post_state, "
                f"p.media_json AS post_media_json, p.scheduled_at AS post_scheduled_at, "
                f"p.scheduled_timezone AS post_scheduled_timezone, p.created_at AS post_created_at, "
                f"a.display_name AS account_display_name, a.external_account_id AS account_external_id, "
                f"a.status AS account_status, a.is_active AS account_is_active, "
                f"a.granted_scopes AS account_granted_scopes, a.capabilities_json AS account_capabilities_json "
                f"FROM `{t_targets}` t "
                f"INNER JOIN `{t_posts}` p ON p.id = t.post_id "
                f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                f"WHERE {where_sql} "
                "ORDER BY t.`updated_at` DESC, t.`id` DESC LIMIT %s",
                [*params, fetch_limit],
            )
            rows = cur.fetchall()

            page_rows = rows[:limit]
            target_ids = [int(r["id"]) for r in page_rows]
            if target_ids:
                t_ph = ",".join(["%s"] * len(target_ids))
                cur.execute(
                    f"SELECT id, target_id, job_type, state, available_at "
                    f"FROM `{t_jobs}` "
                    f"WHERE target_id IN ({t_ph}) AND state IN ('queued', 'running') "
                    f"ORDER BY id DESC",
                    target_ids,
                )
                for jrow in cur.fetchall():
                    tid = int(jrow["target_id"])
                    if tid not in active_jobs_by_target:
                        active_jobs_by_target[tid] = {
                            "job_id": int(jrow["id"]),
                            "job_type": str(jrow["job_type"]),
                            "state": str(jrow["state"]),
                            "available_at": format_utc_iso8601(jrow["available_at"])
                            if isinstance(jrow.get("available_at"), datetime)
                            else None,
                        }

            cur.execute(
                f"SELECT t.platform, t.state, "
                f"CASE WHEN t.state='deleted' AND t.last_error_code='remote_post_deleted' THEN 1 ELSE 0 END AS is_remote_deleted, "
                f"COUNT(*) AS cnt "
                f"FROM `{t_targets}` t "
                f"INNER JOIN `{t_posts}` p ON p.id = t.post_id "
                f"WHERE p.`deleted_at` IS NULL "
                f"GROUP BY t.platform, t.state, is_remote_deleted"
            )
            for srow in cur.fetchall():
                plat_k = str(srow.get("platform") or "")
                st_k = str(srow.get("state") or "")
                is_rem_del = int(srow.get("is_remote_deleted") or 0) == 1
                cnt = int(srow.get("cnt") or 0)
                if st_k != "deleted":
                    summary_counts["total"] += cnt
                    if plat_k in summary_counts["by_platform"]:
                        summary_counts["by_platform"][plat_k] += cnt
                if st_k in {"published", "manually_shared", "queued_in_inbox"}:
                    summary_counts["published"] += cnt
                elif st_k in {"queued", "publishing", "manual_share_required"}:
                    summary_counts["pending"] += cnt
                elif st_k == "draft":
                    summary_counts["draft"] += cnt
                elif st_k == "failed":
                    summary_counts["failed"] += cnt
                elif st_k in {"delete_queued", "deleted"}:
                    summary_counts["deleted"] += cnt
                    if is_rem_del:
                        summary_counts["remote_deleted"] += cnt

        has_more = len(rows) > limit
        next_cursor = (
            _encode_post_cursor(page_rows[-1]["updated_at"], int(page_rows[-1]["id"]))
            if has_more and page_rows
            else None
        )

        items: list[dict[str, Any]] = []
        for r in page_rows:
            entry = _serialize_target_row(r)
            body_txt = str(r.get("post_body_text") or "").strip()
            entry["post_title"] = r.get("post_title")
            entry["post_body_text"] = body_txt
            entry["post_body_preview"] = (body_txt[:157].rstrip() + "...") if len(body_txt) > 160 else body_txt
            entry["post_state"] = str(r.get("post_state") or "draft")
            entry["post_media"] = _parse_json_list(r.get("post_media_json"))
            entry["post_scheduled_at"] = (
                format_utc_iso8601(r["post_scheduled_at"])
                if isinstance(r.get("post_scheduled_at"), datetime)
                else None
            )
            entry["post_scheduled_timezone"] = r.get("post_scheduled_timezone")
            entry["post_created_at"] = (
                format_utc_iso8601(r["post_created_at"])
                if isinstance(r.get("post_created_at"), datetime)
                else None
            )
            entry["active_job"] = active_jobs_by_target.get(int(r["id"]))

            plat_name = str(r.get("platform") or "")
            can_remote_edit = False
            can_remote_delete = False
            delete_mode = "manual_required"
            if (
                plat_name in OAUTH_PLATFORMS
                and int(r.get("social_account_id") or 0) > 0
                and int(r.get("account_is_active") or 0) == 1
                and str(r.get("account_status") or "") == "connected"
            ):
                try:
                    acc_tmp = SocialAccount(
                        id=int(r["social_account_id"]),
                        platform=plat_name,
                        external_account_id=str(r.get("account_external_id") or ""),
                        display_name=str(r.get("account_display_name") or ""),
                        status="connected",
                        granted_scopes=tuple(
                            str(s) for s in _parse_json_list(r.get("account_granted_scopes")) if str(s).strip()
                        ),
                        capabilities=_parse_json_dict(r.get("account_capabilities_json")),
                    )
                    prov_caps = get_social_provider(plat_name).capabilities(acc_tmp)
                    can_remote_edit = bool(prov_caps.can_edit_post)
                    can_remote_delete = bool(prov_caps.can_delete_post and prov_caps.delete_mode == "api")
                    delete_mode = str(prov_caps.delete_mode or "manual_required")
                except Exception:
                    pass
            entry["can_remote_edit"] = can_remote_edit
            entry["can_remote_delete"] = can_remote_delete
            entry["delete_mode"] = delete_mode
            items.append(entry)

        return {
            "items": items,
            "has_more": has_more,
            "next_cursor": next_cursor,
            "summary": summary_counts,
        }

    @router.post("/api/admin/social/targets/{target_id}/retry", status_code=202)
    def retry_social_target(
        target_id: int,
        payload: TargetRetryRequest | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        req = payload if payload is not None else TargetRetryRequest()
        if req.confirmed is not True:
            raise SocialAPIError(422, "confirmation_required", "Cần xác nhận rõ ràng (confirmed=true) để thử lại.")

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_jobs = table_name_fn("social_jobs")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần thử lại.")

            post_id = int(target_row["post_id"])
            post_row = _load_active_post(conn, post_id)
            plat = str(target_row["platform"])

            if req.idempotency_key and req.idempotency_key.strip():
                explicit_key = _normalize_idempotency_key(req.idempotency_key, default_key="")
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (explicit_key,))
                    existing_job = cur.fetchone()
                if existing_job:
                    if int(existing_job.get("target_id") or 0) != target_id or str(existing_job.get("job_type")) != "publish":
                        raise SocialAPIError(409, "idempotency_key_conflict", "Khóa idempotency_key đã thuộc tác vụ khác.")
                    if str(existing_job["state"]) in {"queued", "running", "succeeded"}:
                        return {
                            "job_id": int(existing_job["id"]),
                            "target_id": target_id,
                            "post_id": post_id,
                            "state": str(existing_job["state"]),
                            "idempotency_key": explicit_key,
                            "idempotent_replay": True,
                        }
            else:
                explicit_key = None

            if req.expected_target_version is not None:
                curr_ver = int(target_row.get("target_version") or 1)
                if curr_ver != int(req.expected_target_version):
                    raise SocialAPIError(
                        status_code=409,
                        code="target_version_conflict",
                        message="Dữ liệu kênh này vừa thay đổi từ phiên khác; hãy tải lại trang trước khi thử lại.",
                        platform=plat,
                    )

            if str(target_row.get("state")) != "failed":
                raise SocialAPIError(
                    status_code=409,
                    code="target_not_failed",
                    message="Chỉ có thể thử lại (retry) kênh đích đang ở trạng thái failed.",
                    platform=plat,
                )

            last_err_code = str(target_row.get("last_error_code") or "").strip()
            last_attempt_dt = target_row.get("last_attempt_at")
            last_synced_dt = target_row.get("last_synced_at")
            if last_err_code == "publish_outcome_uncertain" and not req.force_republish:
                synced_after_attempt = (
                    last_synced_dt is not None
                    and (last_attempt_dt is None or last_synced_dt >= last_attempt_dt)
                )
                if not synced_after_attempt:
                    raise SocialAPIError(
                        status_code=409,
                        code="publish_outcome_uncertain_sync_first",
                        message="Lượt gửi trước mất kết nối sau khi đã đẩy dữ liệu lên nền tảng nên chưa rõ bài đã tạo hay chưa. Vui lòng nhấn 'Đồng bộ' kiểm tra trước (hoặc truyền force_republish=true nếu chắc chắn muốn gửi lại) để tránh đăng trùng.",
                        platform=plat,
                    )

            existing_pub_id = str(target_row.get("provider_publish_id") or "").strip()
            terminal_bad_video_codes = {
                "invalid_video_id",
                "facebook_video_processing_failed",
                "missing_video_id",
            }
            preserve_checkpoint_pub_id = (
                not req.force_republish
                and bool(existing_pub_id)
                and (existing_pub_id.startswith("zalo_vid_ready:") or existing_pub_id.startswith("fb_vid:"))
                and last_err_code not in terminal_bad_video_codes
                and not last_err_code.startswith("zalo_video_verify_err_")
            )

            acc_obj = _validate_target_ready_for_publish(conn, target_row=target_row, post_row=post_row)
            conn.commit()
            now = utc_now()
            idem_key = explicit_key or f"retry:target:{target_id}:a:{int(target_row.get('attempt_count') or 0) + 1}:{secrets.token_hex(4)}"

            def _retry_enqueue_tx() -> tuple[dict[str, Any], bool]:
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                with conn.cursor() as lock_cur:
                    try:
                        lock_cur.execute(
                            f"SELECT id FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                            (target_id,),
                        )
                        lock_cur.fetchone()
                    except pymysql.err.OperationalError:
                        raise
                    except Exception:
                        pass
                j_row, replay = _find_or_enqueue_job(
                    conn,
                    target_id=target_id,
                    account_id=acc_obj.id,
                    job_type="publish",
                    idempotency_key=idem_key,
                    available_at=now,
                    now=now,
                )
                if not replay:
                    next_pub_id = existing_pub_id if preserve_checkpoint_pub_id else None
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='queued', `provider_publish_id`=%s, "
                            "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                            (next_pub_id, now, target_id),
                        )
                    reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="target_retry_queued",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=plat,
                        result_code="queued",
                        details={"job_id": int(j_row["id"]), "post_id": post_id},
                    )
                conn.commit()
                return j_row, replay

            job_row, is_replay = run_db_tx_with_deadlock_retry(_retry_enqueue_tx, max_attempts=3, conn=conn)

        return {
            "job_id": int(job_row["id"]),
            "target_id": target_id,
            "post_id": post_id,
            "state": str(job_row["state"]),
            "idempotency_key": idem_key,
            "idempotent_replay": is_replay,
        }

    @router.post("/api/admin/social/targets/{target_id}/delete", status_code=202)
    def delete_published_social_target(
        target_id: int,
        payload: TargetDeleteRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> Any:
        if payload.confirmed is not True:
            raise SocialAPIError(
                status_code=422,
                code="confirmation_required",
                message="Phải xác nhận rõ ràng (confirmed=true) trước khi xóa bài đã đăng.",
            )

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần xóa bài.")

            plat = str(target_row["platform"])
            post_id = int(target_row["post_id"])
            curr_state = str(target_row.get("state") or "")
            ext_post_id = str(target_row.get("external_post_id") or "").strip()
            ext_url = target_row.get("external_url")

            if payload.expected_target_version is not None:
                curr_ver = int(target_row.get("target_version") or 1)
                if curr_ver != int(payload.expected_target_version):
                    raise SocialAPIError(
                        status_code=409,
                        code="target_version_conflict",
                        message="Bài viết trên kênh này vừa được đồng bộ hoặc chỉnh sửa từ phiên khác. Hãy tải lại dữ liệu mới nhất trước khi gửi cập nhật API.",
                        platform=plat,
                    )

            if plat == "zalo_personal" or curr_state == "manually_shared":
                raise SocialAPIError(
                    status_code=409,
                    code="manual_required",
                    message="Bài chia sẻ thủ công trên Zalo cá nhân không có API xóa từ xa; hãy xóa trực tiếp trong ứng dụng Zalo.",
                    platform="zalo_personal",
                )

            if curr_state == "deleted":
                return JSONResponse(
                    status_code=200,
                    headers={"Cache-Control": "no-store"},
                    content={
                        "job_id": 0,
                        "target_id": target_id,
                        "post_id": post_id,
                        "state": "deleted",
                        "already_deleted": True,
                        "idempotent_replay": True,
                    },
                )

            has_explicit_idem = bool(payload.idempotency_key and payload.idempotency_key.strip())
            default_idem = f"delete:target:{target_id}:ext:{ext_post_id or 'none'}"
            if not has_explicit_idem:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT * FROM `{t_jobs}` WHERE target_id=%s AND job_type='delete' ORDER BY id DESC LIMIT 1",
                        (target_id,),
                    )
                    latest_del_job = cur.fetchone()
                if latest_del_job:
                    latest_st = str(latest_del_job.get("state") or "")
                    if latest_st in {"queued", "running"}:
                        return {
                            "job_id": int(latest_del_job["id"]),
                            "target_id": target_id,
                            "post_id": post_id,
                            "state": latest_st,
                            "idempotency_key": str(latest_del_job["idempotency_key"]),
                            "idempotent_replay": True,
                        }
                    if latest_st in {"failed", "cancelled", "succeeded"}:
                        default_idem = f"{default_idem}:r{int(latest_del_job['id']) + 1}"

            idem_key = _normalize_idempotency_key(payload.idempotency_key, default_key=default_idem)

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (idem_key,))
                existing_job = cur.fetchone()
            if existing_job and int(existing_job.get("target_id") or 0) == target_id and str(existing_job.get("job_type")) == "delete":
                if str(existing_job["state"]) in {"queued", "running", "succeeded"}:
                    return {
                        "job_id": int(existing_job["id"]),
                        "target_id": target_id,
                        "post_id": post_id,
                        "state": str(existing_job["state"]),
                        "idempotency_key": idem_key,
                        "idempotent_replay": True,
                    }

            if curr_state != "published" or not ext_post_id:
                raise SocialAPIError(
                    status_code=409,
                    code="target_not_published",
                    message="Chỉ có thể yêu cầu xóa bài trên nền tảng khi kênh đích đang ở trạng thái published kèm mã bài đăng hợp lệ.",
                    platform=plat,
                )

            social_account_id = int(target_row.get("social_account_id") or 0)
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (social_account_id,))
                acc_row = cur.fetchone()
            if (
                not acc_row
                or not int(acc_row.get("is_active") or 0)
                or str(acc_row.get("status")) != "connected"
                or not acc_row.get("access_token_ciphertext")
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="account_not_connected",
                    message="Tài khoản mạng xã hội đã ngắt kết nối; hãy kết nối lại hoặc xóa thủ công trên nền tảng.",
                    platform=plat,
                )

            acc_obj = SocialAccount(
                id=social_account_id,
                platform=plat,
                external_account_id=str(acc_row["external_account_id"]),
                display_name=str(acc_row.get("display_name") or ""),
                status=str(acc_row.get("status") or "connected"),
                granted_scopes=tuple(str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()),
                capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
            )
            provider = get_social_provider(plat)
            caps = provider.capabilities(acc_obj)

            # Truthfully block API deletion when platform/app lacks delete capability — NEVER fake deletion!
            if not caps.can_delete_post or caps.delete_mode != "api":
                err_code = "manual_required" if caps.delete_mode == "manual_required" else "unsupported"
                if plat == "facebook_page":
                    err_msg = "Meta giới hạn xóa bài qua API; hãy mở link bài trong Meta Business Suite để xóa thủ công."
                elif plat == "tiktok":
                    err_msg = "Ứng dụng TikTok chưa được cấp quyền video.manage để xóa bài qua API; hãy xóa trực tiếp trong TikTok."
                else:
                    err_msg = "Nền tảng hoặc tài khoản chưa cấp quyền xóa bài qua API; hãy xóa trực tiếp trên trang quản trị nền tảng."

                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="target_delete_blocked",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=plat,
                    result_code=err_code,
                    details={"external_post_id": ext_post_id},
                )
                conn.commit()
                return JSONResponse(
                    status_code=409,
                    headers={"Cache-Control": "no-store"},
                    content={
                        "code": err_code,
                        "message": err_msg,
                        "detail": err_msg,
                        "retryable": False,
                        "platform": plat,
                        "external_post_id": ext_post_id,
                        "external_url": ext_url,
                    },
                )

            conn.commit()
            now = utc_now()

            def _delete_target_enqueue_tx() -> tuple[dict[str, Any], bool]:
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                with conn.cursor() as lock_cur:
                    try:
                        lock_cur.execute(
                            f"SELECT id FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                            (target_id,),
                        )
                        lock_cur.fetchone()
                    except pymysql.err.OperationalError:
                        raise
                    except Exception:
                        pass
                j_row, replay = _find_or_enqueue_job(
                    conn,
                    target_id=target_id,
                    account_id=social_account_id,
                    job_type="delete",
                    idempotency_key=idem_key,
                    available_at=now,
                    now=now,
                )
                if not replay:
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='delete_queued', `updated_at`=%s WHERE id=%s",
                            (now, target_id),
                        )
                    reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="target_delete_queued",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=plat,
                        result_code="delete_queued",
                        details={"job_id": int(j_row["id"]), "external_post_id": ext_post_id},
                    )
                conn.commit()
                return j_row, replay

            job_row, is_replay = run_db_tx_with_deadlock_retry(_delete_target_enqueue_tx, max_attempts=3, conn=conn)

        return {
            "job_id": int(job_row["id"]),
            "target_id": target_id,
            "post_id": post_id,
            "state": str(job_row["state"]),
            "idempotency_key": idem_key,
            "idempotent_replay": is_replay,
        }

    @router.delete("/api/admin/social/targets/{target_id}")
    def purge_local_social_target(
        target_id: int,
        force_local: bool = Query(False),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_posts = table_name_fn("social_posts")
        t_targets = table_name_fn("social_post_targets")
        t_jobs = table_name_fn("social_jobs")
        t_packages = table_name_fn("social_share_packages")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy bản ghi kênh đích cần xóa.")

            plat = str(target_row.get("platform") or "")
            post_id = int(target_row["post_id"])
            curr_state = str(target_row.get("state") or "")

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id FROM `{t_jobs}` WHERE target_id=%s AND state='running' LIMIT 1",
                    (target_id,),
                )
                running_job = cur.fetchone()
            if curr_state in {"publishing", "delete_queued"} or running_job:
                raise SocialAPIError(
                    status_code=409,
                    code="target_has_inflight_job",
                    message="Kênh đích đang có tác vụ đang xử lý; vui lòng chờ hoàn tất trước khi xóa.",
                    platform=plat,
                )

            if curr_state == "published" and plat != "zalo_personal" and not force_local:
                raise SocialAPIError(
                    status_code=409,
                    code="target_still_published",
                    message="Kênh đích đang ở trạng thái đã đăng; hãy gỡ bài qua API hoặc đồng bộ xác nhận bài đã xóa trước khi dọn bản ghi.",
                    platform=plat,
                )

            now = utc_now()

            def _purge_target_tx() -> tuple[bool, int]:
                lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET `state`='cancelled', `updated_at`=%s "
                        "WHERE `target_id`=%s AND `state`='queued'",
                        (now, target_id),
                    )
                    cancelled_cnt = int(cur.rowcount or 0)
                    cur.execute(
                        f"UPDATE `{t_packages}` SET `revoked_at`=%s WHERE `target_id`=%s AND `revoked_at` IS NULL",
                        (now, target_id),
                    )
                    cur.execute(f"DELETE FROM `{t_targets}` WHERE id=%s", (target_id,))

                    cur.execute(
                        f"SELECT COUNT(*) AS cnt FROM `{t_targets}` WHERE post_id=%s",
                        (post_id,),
                    )
                    rem_row = cur.fetchone() or {}
                    remaining_targets = int(rem_row.get("cnt") or 0)
                    post_soft_deleted = False

                    if remaining_targets == 0:
                        cur.execute(
                            f"UPDATE `{t_packages}` SET `revoked_at`=%s WHERE `post_id`=%s AND `revoked_at` IS NULL",
                            (now, post_id),
                        )
                        cur.execute(
                            f"UPDATE `{t_posts}` SET `deleted_at`=%s, `state`='cancelled', "
                            "`updated_by_admin_id`=%s, `updated_at`=%s WHERE id=%s AND deleted_at IS NULL",
                            (now, admin_id, now, post_id),
                        )
                        post_soft_deleted = True
                    else:
                        reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)

                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="target_purged_locally",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=plat,
                        result_code="purged",
                        details={
                            "post_id": post_id,
                            "previous_state": curr_state,
                            "force_local": force_local,
                            "cancelled_jobs": cancelled_cnt,
                            "post_soft_deleted": post_soft_deleted,
                        },
                    )
                conn.commit()
                return post_soft_deleted, cancelled_cnt

            post_deleted, cancelled_jobs = run_db_tx_with_deadlock_retry(
                _purge_target_tx, max_attempts=3, conn=conn
            )

        return {
            "deleted": True,
            "target_id": target_id,
            "post_id": post_id,
            "post_deleted": post_deleted,
            "cancelled_jobs": cancelled_jobs,
        }

    def _execute_account_provider_call(
        conn: pymysql.Connection,
        *,
        account_id: int,
        call_fn: Callable[[Any, SocialAccount], Any],
    ) -> tuple[str, Any]:
        """
        Load a connected social account with decrypted tokens, proactively/reactively
        rotating single-use OAuth v4 tokens under row lock and persisting any refresh
        or `reauthorization_required` transition atomically.
        """
        t_accounts = table_name_fn("social_accounts")
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
            initial_row = cur.fetchone()
        conn.commit()
        if not initial_row:
            raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội.")
        plat = str(initial_row["platform"])
        if (
            not int(initial_row.get("is_active") or 0)
            or str(initial_row.get("status")) != "connected"
            or not initial_row.get("access_token_ciphertext")
        ):
            raise SocialAPIError(
                status_code=409,
                code="account_not_connected",
                message="Tài khoản mạng xã hội đã ngắt kết nối hoặc cần ủy quyền lại OAuth.",
                platform=plat,
            )

        def _build_acc(row_data: dict[str, Any]) -> tuple[SocialAccount, str | None]:
            ext_acc_id = str(row_data["external_account_id"])
            k_ver = int(row_data.get("token_key_version") or 1)
            p_access = decrypt_social_secret(
                str(row_data["access_token_ciphertext"]),
                aad_context=_account_aad(plat, ext_acc_id, "access_token"),
                key_version=k_ver,
            )
            p_refresh: str | None = None
            if row_data.get("refresh_token_ciphertext"):
                p_refresh = decrypt_social_secret(
                    str(row_data["refresh_token_ciphertext"]),
                    aad_context=_account_aad(plat, ext_acc_id, "refresh_token"),
                    key_version=k_ver,
                )
            sc = tuple(str(s) for s in _parse_json_list(row_data.get("granted_scopes")) if str(s).strip())
            cp = _parse_json_dict(row_data.get("capabilities_json"))
            a_exp = row_data.get("access_token_expires_at")
            r_exp = row_data.get("refresh_token_expires_at")
            if isinstance(a_exp, str):
                try:
                    a_exp = datetime.fromisoformat(a_exp.replace("Z", "")).replace(tzinfo=None)
                except ValueError:
                    a_exp = None
            if isinstance(r_exp, str):
                try:
                    r_exp = datetime.fromisoformat(r_exp.replace("Z", "")).replace(tzinfo=None)
                except ValueError:
                    r_exp = None
            return (
                SocialAccount(
                    id=account_id,
                    platform=plat,
                    external_account_id=ext_acc_id,
                    display_name=str(row_data.get("display_name") or ""),
                    status=str(row_data.get("status") or "connected"),
                    granted_scopes=sc,
                    capabilities=cp,
                    access_token=SecretStr(p_access),
                    refresh_token=SecretStr(p_refresh) if p_refresh else None,
                    access_token_expires_at=a_exp if isinstance(a_exp, datetime) else None,
                    refresh_token_expires_at=r_exp if isinstance(r_exp, datetime) else None,
                ),
                p_refresh,
            )

        provider = get_social_provider(plat)
        now = utc_now()
        acc_obj, plain_refresh = _build_acc(initial_row)

        def _rotate_token(*, force: bool) -> SocialAccount:
            nonlocal acc_obj, plain_refresh
            try:
                locked_row: dict[str, Any] | None = None
                with conn.cursor() as cur:
                    try:
                        cur.execute("SET SESSION innodb_lock_wait_timeout = 18")
                    except Exception:
                        pass
                    try:
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1 FOR UPDATE", (account_id,))
                        locked_row = cur.fetchone()
                    except pymysql.err.OperationalError as lock_exc:
                        errno = int(lock_exc.args[0]) if lock_exc.args and isinstance(lock_exc.args[0], int) else 0
                        if errno in (1205, 1213):
                            try:
                                conn.rollback()
                            except Exception:
                                pass
                            fresh_row: dict[str, Any] | None = None
                            try:
                                with conn.cursor() as read_cur:
                                    read_cur.execute(
                                        f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                                        (account_id,),
                                    )
                                    fresh_row = read_cur.fetchone()
                                conn.commit()
                            except Exception:
                                fresh_row = None
                            if fresh_row:
                                fresh_acc, fresh_ref = _build_acc(fresh_row)
                                if (
                                    fresh_row.get("access_token_ciphertext") != initial_row.get("access_token_ciphertext")
                                    and (
                                        fresh_acc.access_token_expires_at is None
                                        or fresh_acc.access_token_expires_at > (now + timedelta(seconds=60))
                                    )
                                ):
                                    acc_obj, plain_refresh = fresh_acc, fresh_ref
                                    return acc_obj
                            raise SocialAPIError(
                                status_code=503,
                                code="token_refresh_in_progress",
                                message="Tài khoản đang được làm mới phiên kết nối bởi tiến trình khác; hệ thống sẽ tự thử lại.",
                                retryable=True,
                                platform=plat,
                            ) from lock_exc
                        raise
                    except Exception as syntax_exc:
                        if isinstance(syntax_exc, SocialAPIError):
                            raise
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                        locked_row = cur.fetchone()
                if locked_row:
                    locked_acc, locked_ref = _build_acc(locked_row)
                    if (
                        locked_row.get("access_token_ciphertext") != initial_row.get("access_token_ciphertext")
                        and (
                            locked_acc.access_token_expires_at is None
                            or locked_acc.access_token_expires_at > (now + timedelta(seconds=60))
                        )
                    ):
                        conn.commit()
                        acc_obj, plain_refresh = locked_acc, locked_ref
                        return acc_obj
                    acc_obj, plain_refresh = locked_acc, locked_ref

                if acc_obj.refresh_token is None:
                    if force:
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_accounts}` SET `status`='reauthorization_required', "
                                "`last_error_code`='refresh_token_missing', `updated_at`=%s WHERE id=%s",
                                (now, account_id),
                            )
                        conn.commit()
                        raise SocialAPIError(
                            status_code=409,
                            code="reauthorization_required",
                            message="Access token đã hết hạn và tài khoản không có refresh token; hãy kết nối lại OAuth.",
                            platform=plat,
                        )
                    conn.commit()
                    return acc_obj

                try:
                    refreshed = provider.refresh_token(acc_obj)
                except SocialAPIError as ref_exc:
                    if ref_exc.status_code in {401, 403, 409} or ref_exc.code == "reauthorization_required":
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_accounts}` SET `status`='reauthorization_required', "
                                "`last_error_code`=%s, `updated_at`=%s WHERE id=%s",
                                (ref_exc.code[:80], now, account_id),
                            )
                        conn.commit()
                    else:
                        conn.rollback()
                    raise

                ext_id = acc_obj.external_account_id
                new_access_plain = refreshed.access_token.get_secret_value()
                new_refresh_plain = (
                    refreshed.refresh_token.get_secret_value()
                    if refreshed.refresh_token is not None
                    else plain_refresh
                )
                new_access_ct, active_ver = encrypt_social_secret(
                    new_access_plain,
                    aad_context=_account_aad(plat, ext_id, "access_token"),
                )
                new_refresh_ct: str | None = None
                if new_refresh_plain:
                    new_refresh_ct, _ = encrypt_social_secret(
                        new_refresh_plain,
                        aad_context=_account_aad(plat, ext_id, "refresh_token"),
                    )
                new_scopes = refreshed.granted_scopes or acc_obj.granted_scopes
                if refreshed.access_token_expires_at is not None:
                    new_a_exp = refreshed.access_token_expires_at
                elif (
                    acc_obj.access_token_expires_at is not None
                    and acc_obj.access_token_expires_at > (now + timedelta(seconds=60))
                ):
                    new_a_exp = acc_obj.access_token_expires_at
                else:
                    new_a_exp = None
                new_r_exp = refreshed.refresh_token_expires_at or acc_obj.refresh_token_expires_at
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_accounts}` SET `access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                        "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, `granted_scopes`=%s, "
                        "`token_key_version`=%s, `updated_at`=%s, `last_checked_at`=%s WHERE id=%s",
                        (
                            new_access_ct,
                            new_refresh_ct,
                            new_a_exp,
                            new_r_exp,
                            json.dumps(list(new_scopes), ensure_ascii=False, separators=(",", ":")),
                            active_ver,
                            now,
                            now,
                            account_id,
                        ),
                    )
                conn.commit()
                acc_obj.access_token = SecretStr(new_access_plain)
                acc_obj.refresh_token = SecretStr(new_refresh_plain) if new_refresh_plain else None
                acc_obj.granted_scopes = new_scopes
                acc_obj.access_token_expires_at = new_a_exp
                acc_obj.refresh_token_expires_at = new_r_exp
                plain_refresh = new_refresh_plain
                return acc_obj
            except BaseException:
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise

        if (
            acc_obj.access_token_expires_at is not None
            and acc_obj.access_token_expires_at <= (now + timedelta(seconds=60))
            and acc_obj.refresh_token is not None
        ):
            acc_obj = _rotate_token(force=False)

        try:
            return plat, call_fn(provider, acc_obj)
        except SocialAPIError as exc:
            if exc.code == "meta_err_190":
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_accounts}` SET `status`='reauthorization_required', "
                        "`last_error_code`='meta_err_190', `updated_at`=%s WHERE id=%s",
                        (now, account_id),
                    )
                conn.commit()
                raise SocialAPIError(
                    status_code=409,
                    code="reauthorization_required",
                    message=exc.message,
                    platform=plat,
                ) from exc
            if exc.code in {"zalo_token_expired", "tiktok_access_token_invalid"}:
                acc_obj = _rotate_token(force=True)
                try:
                    return plat, call_fn(provider, acc_obj)
                except SocialAPIError as retry_exc:
                    if retry_exc.code in {"zalo_token_expired", "tiktok_access_token_invalid"}:
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_accounts}` SET `status`='reauthorization_required', "
                                "`last_error_code`=%s, `updated_at`=%s WHERE id=%s",
                                (retry_exc.code[:80], now, account_id),
                            )
                        conn.commit()
                        raise SocialAPIError(
                            status_code=409,
                            code="reauthorization_required",
                            message="Token tài khoản không còn hiệu lực sau khi làm mới; hãy kết nối lại OAuth.",
                            platform=plat,
                        ) from retry_exc
                    raise
            raise

    @router.get("/api/social/media/{token}/{bucket}/{filename}")
    def serve_signed_public_social_media(
        token: str,
        bucket: str,
        filename: str,
    ) -> Response:
        clean_bucket = str(bucket or "").strip()
        clean_filename = str(filename or "").strip()
        if (
            clean_bucket not in SOCIAL_ALLOWED_MEDIA_BUCKETS
            or not SAFE_FILENAME_RE.fullmatch(clean_filename)
        ):
            raise SocialAPIError(
                status_code=404,
                code="media_not_found",
                message="Không tìm thấy tệp media yêu cầu.",
            )
        verify_media_delivery_token(token, clean_bucket, clean_filename)

        ext = Path(clean_filename).suffix.lower()
        media_meta = SOCIAL_MEDIA_TYPES.get(ext)
        if not media_meta:
            raise SocialAPIError(404, "media_not_found", "Định dạng tệp media không được hỗ trợ.")

        resolved = safe_upload_path_fn(clean_bucket, clean_filename)
        if resolved is None:
            raise SocialAPIError(404, "media_not_found", "Tệp media không tồn tại.")
        try:
            lstat_regular_file(resolved)
            raw_bytes = read_regular_file_nofollow(resolved)
        except FileNotFoundError as exc:
            raise SocialAPIError(404, "media_not_found", "Tệp media không tồn tại.") from exc
        except OSError as exc:
            raise SocialAPIError(403, "invalid_media_file", "Không thể đọc tệp media.") from exc

        _verify_media_magic(ext, raw_bytes)
        mime_type, _ = media_meta
        return Response(
            content=raw_bytes,
            media_type=mime_type,
            headers={
                "Cache-Control": "private, max-age=300",
                "X-Content-Type-Options": "nosniff",
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "Content-Disposition": f'inline; filename="{clean_filename}"',
            },
        )

    @router.get("/api/admin/social/accounts/{account_id}/remote-posts")
    def list_social_account_remote_posts(
        account_id: int,
        offset: int = Query(default=0, ge=0, le=10000),
        limit: int = Query(default=10, ge=1, le=50),
        article_type: str = Query(default="normal", max_length=32),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        def _invoke_list(provider: Any, acc: SocialAccount) -> dict[str, Any]:
            if not hasattr(provider, "list_posts"):
                raise SocialAPIError(
                    status_code=409,
                    code="unsupported",
                    message=f"Nền tảng {acc.platform} chưa hỗ trợ liệt kê bài đăng từ xa qua API.",
                    retryable=False,
                    platform=acc.platform,
                )
            caps = provider.capabilities(acc)
            if not caps.configured and acc.access_token is None:
                raise SocialAPIError(
                    status_code=503,
                    code="provider_not_configured",
                    message=f"Chưa cấu hình khóa ứng dụng cho nền tảng {acc.platform}.",
                    retryable=False,
                    platform=acc.platform,
                )
            if not caps.can_list_posts:
                raise SocialAPIError(
                    status_code=409,
                    code="permission_missing",
                    message=f"Tài khoản {acc.platform} chưa được cấp quyền đọc danh sách bài đăng từ xa qua API.",
                    retryable=False,
                    platform=acc.platform,
                )
            return provider.list_posts(acc, offset=offset, limit=limit, article_type=article_type)

        with connection_factory() as conn:
            plat, data = _execute_account_provider_call(conn, account_id=account_id, call_fn=_invoke_list)

        return {
            "account_id": account_id,
            "platform": plat,
            **data,
        }

    @router.post("/api/admin/social/targets/{target_id}/edit", status_code=202)
    def edit_published_social_target(
        target_id: int,
        payload: TargetEditRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> Any:
        if payload.confirmed is not True:
            raise SocialAPIError(
                status_code=422,
                code="confirmation_required",
                message="Phải xác nhận rõ ràng (confirmed=true) trước khi cập nhật bài đã đăng trên nền tảng.",
            )

        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần cập nhật.")

            plat = str(target_row["platform"])
            post_id = int(target_row["post_id"])
            curr_state = str(target_row.get("state") or "")
            ext_post_id = str(target_row.get("external_post_id") or "").strip()
            ext_url = target_row.get("external_url")

            if payload.expected_target_version is not None:
                curr_ver = int(target_row.get("target_version") or 1)
                if curr_ver != int(payload.expected_target_version):
                    raise SocialAPIError(
                        status_code=409,
                        code="target_version_conflict",
                        message="Bài viết trên kênh này vừa được đồng bộ hoặc chỉnh sửa từ phiên khác. Hãy tải lại dữ liệu mới nhất trước khi gửi cập nhật API.",
                        platform=plat,
                    )

            if plat == "zalo_personal" or curr_state == "manually_shared":
                raise SocialAPIError(
                    status_code=409,
                    code="manual_required",
                    message="Bài chia sẻ thủ công trên Zalo cá nhân không có API chỉnh sửa từ xa; hãy sửa trực tiếp trong ứng dụng Zalo.",
                    platform="zalo_personal",
                )

            if payload.platform_payload is not None:
                _assert_no_arbitrary_target_ids(payload.platform_payload, platform=plat)
                raw_candidate_payload = payload.platform_payload
            else:
                raw_candidate_payload = _parse_json_dict(target_row.get("platform_payload_json"))

            payload_digest = hashlib.sha256(
                json.dumps(raw_candidate_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()[:12]
            default_idem = f"edit:target:{target_id}:ext:{ext_post_id or 'none'}:h:{payload_digest}"
            idem_key = _normalize_idempotency_key(payload.idempotency_key, default_key=default_idem)

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1", (idem_key,))
                existing_job = cur.fetchone()
            if (
                existing_job
                and int(existing_job.get("target_id") or 0) == target_id
                and str(existing_job.get("job_type")) == "edit"
            ):
                if str(existing_job["state"]) in {"queued", "running", "succeeded"}:
                    return {
                        "job_id": int(existing_job["id"]),
                        "target_id": target_id,
                        "post_id": post_id,
                        "state": str(existing_job["state"]),
                        "idempotency_key": idem_key,
                        "idempotent_replay": True,
                    }

            if curr_state != "published" or not ext_post_id:
                raise SocialAPIError(
                    status_code=409,
                    code="target_not_published",
                    message="Chỉ có thể chỉnh sửa từ xa khi kênh đích đang ở trạng thái published kèm mã bài đăng hợp lệ.",
                    platform=plat,
                )

            post_row = _load_active_post(conn, post_id)
            social_account_id = int(target_row.get("social_account_id") or 0)
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (social_account_id,))
                acc_row = cur.fetchone()
            if (
                not acc_row
                or not int(acc_row.get("is_active") or 0)
                or str(acc_row.get("status")) != "connected"
                or not acc_row.get("access_token_ciphertext")
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="account_not_connected",
                    message="Tài khoản mạng xã hội đã ngắt kết nối; hãy kết nối lại trước khi chỉnh sửa bài đăng.",
                    platform=plat,
                )

            acc_obj = SocialAccount(
                id=social_account_id,
                platform=plat,
                external_account_id=str(acc_row["external_account_id"]),
                display_name=str(acc_row.get("display_name") or ""),
                status=str(acc_row.get("status") or "connected"),
                granted_scopes=tuple(str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()),
                capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
            )
            provider = get_social_provider(plat)
            caps = provider.capabilities(acc_obj)

            if not caps.can_edit_post:
                err_code = "manual_required" if plat == "tiktok" else "unsupported"
                err_msg = (
                    "Ứng dụng TikTok chưa được cấp quyền video.manage để chỉnh sửa bài đăng qua API."
                    if plat == "tiktok"
                    else "Nền tảng hoặc tài khoản chưa được cấp quyền chỉnh sửa bài đăng qua API."
                )
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="target_edit_blocked",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=plat,
                    result_code=err_code,
                    details={"external_post_id": ext_post_id},
                )
                conn.commit()
                return JSONResponse(
                    status_code=409,
                    headers={"Cache-Control": "no-store"},
                    content={
                        "code": err_code,
                        "message": err_msg,
                        "detail": err_msg,
                        "retryable": False,
                        "platform": plat,
                        "external_post_id": ext_post_id,
                        "external_url": ext_url,
                    },
                )

            post_media_raw = _parse_json_list(post_row.get("media_json"))
            existing_target_opts = _parse_json_dict(target_row.get("platform_payload_json"))
            baseline_media_raw = (
                existing_target_opts["media"]
                if "media" in existing_target_opts and isinstance(existing_target_opts.get("media"), list)
                else post_media_raw
            )

            # Meta Graph API does NOT support adding/removing/reordering photos on an
            # already-published Page post. Never accept a media mutation and falsely report
            # remote success!
            if plat == "facebook_page" and "media" in raw_candidate_payload:
                cand_media = raw_candidate_payload.get("media")
                if not isinstance(cand_media, list):
                    raise SocialAPIError(422, "invalid_media", "Danh sách media không hợp lệ.", platform=plat)
                old_pairs = [
                    (str(m.get("bucket") or "").strip(), str(m.get("filename") or "").strip())
                    for m in baseline_media_raw
                    if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                ]
                new_pairs = [
                    (str(m.get("bucket") or "").strip(), str(m.get("filename") or "").strip())
                    for m in cand_media
                    if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                ]
                if new_pairs != old_pairs:
                    raise SocialAPIError(
                        status_code=409,
                        code="facebook_media_edit_unsupported",
                        message="Meta Graph API chỉ cho phép sửa nội dung chữ của bài Facebook Fanpage đã đăng, không cho phép thêm, xóa hay đổi thứ tự ảnh từ xa. Hãy giữ nguyên bộ ảnh cũ hoặc dùng chức năng Nhân bản thành bài mới.",
                        platform=plat,
                    )
                raw_candidate_payload = {k: v for k, v in raw_candidate_payload.items() if k != "media"}

            candidate_media_source = (
                raw_candidate_payload["media"]
                if plat == "zalo_oa" and "media" in raw_candidate_payload and isinstance(raw_candidate_payload.get("media"), list)
                else baseline_media_raw
            )
            if plat == "zalo_oa" and "media" in raw_candidate_payload and isinstance(raw_candidate_payload.get("media"), list):
                def _extract_video_pair(items_list: list[Any]) -> list[tuple[str, str]]:
                    out_v: list[tuple[str, str]] = []
                    for it in items_list:
                        if not isinstance(it, dict):
                            continue
                        b_s = str(it.get("bucket") or "").strip()
                        f_s = str(it.get("filename") or "").strip()
                        if b_s and f_s and (
                            it.get("media_kind") == "video"
                            or Path(f_s).suffix.lower() in {".mp4", ".mov", ".webm"}
                        ):
                            out_v.append((b_s, f_s))
                    return out_v

                old_vids = _extract_video_pair(baseline_media_raw)
                new_vids = _extract_video_pair(raw_candidate_payload["media"])
                if old_vids != new_vids:
                    raise SocialAPIError(
                        status_code=409,
                        code="zalo_published_video_swap_unsupported",
                        message="Zalo OA không hỗ trợ thay đổi tệp video gốc hoặc chuyển đổi qua lại giữa bài Ảnh và bài Video trên bài đã xuất bản. Bạn vẫn có thể sửa Tiêu đề, Tóm tắt, Ảnh bìa 16:9, Trạng thái Ẩn/Hiện hoặc chọn Nhân bản thành bài mới.",
                        platform=plat,
                    )

            verified_media = validate_social_media_items(
                [
                    {
                        "bucket": m["bucket"],
                        "filename": m["filename"],
                        **({"caption": m["caption"]} if isinstance(m.get("caption"), str) else {}),
                        **({"alt_text": m["alt_text"]} if isinstance(m.get("alt_text"), str) else {}),
                        **({"role": m["role"]} if m.get("role") == "video_cover" else {}),
                    }
                    for m in candidate_media_source
                    if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                ],
                safe_upload_path_fn=safe_upload_path_fn,
                max_items=35 if plat == "tiktok" else MAX_MEDIA_ITEMS_PER_POST,
            )
            candidate_payload_for_provider = dict(raw_candidate_payload)
            if plat == "zalo_oa":
                if existing_target_opts.get("remote_video_id") and "remote_video_id" not in candidate_payload_for_provider:
                    candidate_payload_for_provider["remote_video_id"] = existing_target_opts["remote_video_id"]
                if "media" in raw_candidate_payload:
                    candidate_payload_for_provider["media"] = [
                        {
                            "bucket": vm["bucket"],
                            "filename": vm["filename"],
                            "media_kind": vm["media_kind"],
                            "caption": vm.get("caption"),
                            **({"alt_text": vm["alt_text"]} if vm.get("alt_text") else {}),
                            **({"role": vm["role"]} if vm.get("role") == "video_cover" else {}),
                        }
                        for vm in verified_media
                    ]
                    candidate_payload_for_provider.pop("cover_photo_url", None)

            cleaned_payload = provider.validate_target_payload(
                candidate_payload_for_provider,
                post_title=post_row.get("title"),
                post_body=str(post_row.get("body_text") or ""),
                media=verified_media,
                account=acc_obj,
            )
            candidate_target_row = {
                **target_row,
                "platform_payload_json": json.dumps(cleaned_payload, ensure_ascii=False, separators=(",", ":")),
            }
            _validate_target_ready_for_publish(conn, target_row=candidate_target_row, post_row=post_row)

            now = utc_now()
            job_row, is_replay = _find_or_enqueue_job(
                conn,
                target_id=target_id,
                account_id=social_account_id,
                job_type="edit",
                idempotency_key=idem_key,
                available_at=now,
                now=now,
                payload_dict={"platform_payload": cleaned_payload},
            )
            if not is_replay:
                write_social_audit_log(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="target_edit_queued",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=plat,
                    result_code="queued",
                    details={"job_id": int(job_row["id"]), "external_post_id": ext_post_id},
                )
                conn.commit()

        return {
            "job_id": int(job_row["id"]),
            "target_id": target_id,
            "post_id": post_id,
            "state": str(job_row["state"]),
            "idempotency_key": idem_key,
            "idempotent_replay": is_replay,
        }

    def _resolve_or_materialize_remote_image(
        remote_url: str,
        *,
        caption: str | None,
        role: str | None,
        known_local_items: list[dict[str, Any]],
        platform: str,
    ) -> dict[str, Any] | None:
        """
        Match a remote image URL to an existing local file first (by filename in URL or SHA-256),
        or download into deterministic content-addressed `upload/social/sync_<sha[:24]>.<ext>` so
        repeated syncs never duplicate files and never delete files shared by other channels.
        Returns None if the remote CDN URL is expired/unreachable.
        """
        clean_url = str(remote_url or "").strip()
        if not clean_url:
            return None

        # 1. Fast match if URL contains an existing known local filename (or its _16x9 derivative stem)
        url_path = urllib.parse.urlsplit(clean_url).path
        url_basename = Path(url_path).name
        url_stem_base = re.sub(r"_16x9$", "", Path(url_basename).stem)
        for known in known_local_items:
            kb = str(known.get("bucket") or "social").strip()
            kf = str(known.get("filename") or "").strip()
            if not kf:
                continue
            k_stem = re.sub(r"_16x9$", "", Path(kf).stem)
            if (kf == url_basename or (k_stem and len(k_stem) >= 8 and k_stem == url_stem_base)) and safe_upload_path_fn(kb, kf):
                item_out: dict[str, Any] = {"bucket": kb, "filename": kf, "media_kind": "image"}
                if caption:
                    item_out["caption"] = caption[:300]
                if role == "video_cover":
                    item_out["role"] = "video_cover"
                return item_out

        # 2. Download via SSRF-safe pinned HTTPS client and deduplicate by SHA-256
        downloaded = safe_download_public_image_bytes(clean_url, platform=platform)
        if downloaded is None:
            return None
        img_bytes, ext = downloaded
        try:
            Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(img_bytes)) as im:
                    im.verify()
        except Exception:
            return None

        digest = hashlib.sha256(img_bytes).hexdigest()
        for known in known_local_items:
            kb = str(known.get("bucket") or "social").strip()
            kf = str(known.get("filename") or "").strip()
            kpath = safe_upload_path_fn(kb, kf) if kf else None
            if kpath is not None and kpath.is_file():
                try:
                    if hashlib.sha256(kpath.read_bytes()).hexdigest() == digest:
                        item_out = {"bucket": kb, "filename": kf, "media_kind": "image"}
                        if caption:
                            item_out["caption"] = caption[:300]
                        if role == "video_cover":
                            item_out["role"] = "video_cover"
                        return item_out
                except OSError:
                    pass

        if upload_root_fn is None:
            return None
        social_dir = (upload_root_fn() / "social").resolve()
        social_dir.mkdir(parents=True, exist_ok=True)
        sync_fname = f"sync_{digest[:24]}{ext}"
        dest = social_dir / sync_fname
        if not dest.exists():
            if atomic_write_file_fn is not None:
                atomic_write_file_fn(dest, img_bytes)
            else:
                tmp_dest = social_dir / f".{sync_fname}.{secrets.token_hex(4)}.tmp"
                tmp_dest.write_bytes(img_bytes)
                os.replace(tmp_dest, dest)

        item_out = {"bucket": "social", "filename": sync_fname, "media_kind": "image"}
        if caption:
            item_out["caption"] = caption[:300]
        if role == "video_cover":
            item_out["role"] = "video_cover"
        return item_out

    def _safe_update_target_sync_columns(
        cur: Any,
        *,
        t_targets: str,
        target_id: int,
        set_clauses: list[str],
        base_params: list[Any],
        has_f3_cols: bool,
        new_version: int,
        synced_at: datetime,
        remote_deleted_at: datetime | None,
        sync_summary: dict[str, Any],
    ) -> None:
        clauses = list(set_clauses)
        params = list(base_params)
        if has_f3_cols:
            clauses.extend(
                [
                    "`target_version`=%s",
                    "`last_synced_at`=%s",
                    "`last_sync_summary_json`=%s",
                ]
            )
            params.extend(
                [
                    new_version,
                    synced_at,
                    json.dumps(sync_summary, ensure_ascii=False, separators=(",", ":"))[:4000],
                ]
            )
            if remote_deleted_at is not None:
                clauses.append("`remote_deleted_at`=%s")
                params.append(remote_deleted_at)
        params.append(target_id)
        cur.execute(f"UPDATE `{t_targets}` SET {', '.join(clauses)} WHERE id=%s", tuple(params))

    @router.post("/api/admin/social/targets/{target_id}/sync-status")
    def sync_social_target_remote_status(
        target_id: int,
        payload: TargetSyncRequest | None = Body(default=None),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")
        t_accounts = table_name_fn("social_accounts")
        t_jobs = table_name_fn("social_jobs")
        expected_ver = payload.expected_target_version if payload is not None else None

        with connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần đồng bộ.")

            has_f3_cols = "target_version" in target_row
            plat = str(target_row["platform"])
            post_id = int(target_row["post_id"])
            curr_state = str(target_row.get("state") or "")
            social_account_id = int(target_row.get("social_account_id") or 0)
            initial_version = int(target_row.get("target_version") or 1)

            if plat == "zalo_personal":
                raise SocialAPIError(
                    status_code=409,
                    code="manual_share_only",
                    message="Zalo cá nhân chia sẻ qua QR trên điện thoại, không có API đọc ngược nội dung bài đăng từ Nhật ký Zalo.",
                    platform="zalo_personal",
                )

            if expected_ver is not None and initial_version != int(expected_ver):
                raise SocialAPIError(
                    status_code=409,
                    code="sync_version_conflict",
                    message="Phiên bản dữ liệu kênh cục bộ đã thay đổi bởi thao tác khác. Hãy tải lại trang trước khi đồng bộ.",
                    platform=plat,
                )

            # Block concurrent sync if an active job is currently RUNNING on this target
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id, job_type FROM `{t_jobs}` WHERE target_id=%s AND state='running' LIMIT 1",
                    (target_id,),
                )
                running_job = cur.fetchone()
            if running_job:
                raise SocialAPIError(
                    status_code=409,
                    code="sync_conflict_job_running",
                    message=f"Kênh này đang có tác vụ '{running_job['job_type']}' đang xử lý (Job #{running_job['id']}). Vui lòng chờ tác vụ hoàn tất trước khi đồng bộ để tránh ghi đè lệch thứ tự.",
                    platform=plat,
                )

            has_recoverable_pub_id = bool(str(target_row.get("provider_publish_id") or "").strip())
            has_ext_post_id = bool(str(target_row.get("external_post_id") or "").strip())
            if curr_state not in {"publishing", "published", "queued_in_inbox"} and not (
                curr_state in {"failed", "deleted"} and (has_recoverable_pub_id or has_ext_post_id)
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="invalid_target_state",
                    message=f"Chỉ có thể đồng bộ từ xa cho kênh đã gửi hoặc đã đăng lên nền tảng (hiện tại: '{curr_state}').",
                    platform=plat,
                )

            now = utc_now()
            remote_detail: dict[str, Any] | None = None
            sync_summary: dict[str, Any] = {
                "synced_at": format_utc_iso8601(now),
                "outcome": "unchanged",
                "changed_fields": [],
                "unverified_fields": [],
            }

            if (curr_state in {"publishing", "queued_in_inbox"} or (curr_state == "failed" and has_recoverable_pub_id)) and not has_ext_post_id:
                provider_pub_id = str(target_row.get("provider_publish_id") or "").strip()
                if not provider_pub_id:
                    raise SocialAPIError(
                        status_code=409,
                        code="missing_provider_publish_id",
                        message="Kênh đích chưa có mã provider_publish_id để kiểm tra trạng thái xuất bản.",
                        platform=plat,
                    )
                _, poll_res = _execute_account_provider_call(
                    conn,
                    account_id=social_account_id,
                    call_fn=lambda prov, acc: prov.poll_status(acc, provider_pub_id),
                )
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE", (target_id,))
                    locked_tr = cur.fetchone()
                    live_ver = int((locked_tr or {}).get("target_version") or 1)
                    if live_ver != initial_version:
                        conn.rollback()
                        raise SocialAPIError(
                            status_code=409,
                            code="sync_version_conflict",
                            message="Có một lượt đồng bộ hoặc chỉnh sửa mới hơn vừa hoàn tất trước đó; đã chặn kết quả cũ ghi đè.",
                            platform=plat,
                        )
                    next_ver = live_ver + 1
                    if poll_res.status == "published":
                        ext_id = poll_res.external_post_id or poll_res.provider_publish_id or provider_pub_id
                        sync_summary["outcome"] = "updated"
                        sync_summary["changed_fields"] = ["state", "external_post_id"]
                        _safe_update_target_sync_columns(
                            cur,
                            t_targets=t_targets,
                            target_id=target_id,
                            set_clauses=[
                                "`state`='published'",
                                "`external_post_id`=%s",
                                "`external_url`=COALESCE(%s, `external_url`)",
                                "`published_at`=COALESCE(`published_at`, %s)",
                                "`last_error_code`=NULL",
                                "`last_error_message`=NULL",
                                "`updated_at`=%s",
                            ],
                            base_params=[ext_id, poll_res.external_url, now, now],
                            has_f3_cols=has_f3_cols,
                            new_version=next_ver,
                            synced_at=now,
                            remote_deleted_at=None,
                            sync_summary=sync_summary,
                        )
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                            "`last_error_code`='synced_via_api', `updated_at`=%s "
                            "WHERE target_id=%s AND job_type='poll_status' AND state='queued'",
                            (now, target_id),
                        )
                    elif poll_res.status == "queued_in_inbox":
                        sync_summary["outcome"] = "updated" if curr_state != "queued_in_inbox" else "unchanged"
                        if curr_state != "queued_in_inbox":
                            sync_summary["changed_fields"] = ["state"]
                        _safe_update_target_sync_columns(
                            cur,
                            t_targets=t_targets,
                            target_id=target_id,
                            set_clauses=[
                                "`state`='queued_in_inbox'",
                                "`external_post_id`=NULL",
                                "`last_error_code`=NULL",
                                "`last_error_message`=NULL",
                                "`updated_at`=%s",
                            ],
                            base_params=[now],
                            has_f3_cols=has_f3_cols,
                            new_version=next_ver if sync_summary["changed_fields"] else live_ver,
                            synced_at=now,
                            remote_deleted_at=None,
                            sync_summary=sync_summary,
                        )
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                            "`last_error_code`='synced_via_api', `updated_at`=%s "
                            "WHERE target_id=%s AND job_type='poll_status' AND state='queued'",
                            (now, target_id),
                        )
                    elif poll_res.status == "failed" and not poll_res.retryable:
                        safe_code = redact_sensitive_text(poll_res.error_code or "verify_failed", 80)
                        safe_msg = redact_sensitive_text(poll_res.error_message or "Nền tảng từ chối xuất bản bài đăng.", 300)
                        sync_summary["outcome"] = "updated"
                        sync_summary["changed_fields"] = ["state", "last_error_code"]
                        _safe_update_target_sync_columns(
                            cur,
                            t_targets=t_targets,
                            target_id=target_id,
                            set_clauses=[
                                "`state`='failed'",
                                "`last_error_code`=%s",
                                "`last_error_message`=%s",
                                "`updated_at`=%s",
                            ],
                            base_params=[safe_code, safe_msg, now],
                            has_f3_cols=has_f3_cols,
                            new_version=next_ver,
                            synced_at=now,
                            remote_deleted_at=None,
                            sync_summary=sync_summary,
                        )
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                            "`last_error_code`=%s, `updated_at`=%s "
                            "WHERE target_id=%s AND job_type='poll_status' AND state='queued'",
                            (safe_code, now, target_id),
                        )
                    reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                    write_social_audit_log(
                        conn,
                        table_name_fn=table_name_fn,
                        actor_admin_id=admin_id,
                        actor_label=admin_label,
                        action="target_reverse_synced",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=plat,
                        result_code=poll_res.status,
                        details={
                            "provider_publish_id": provider_pub_id,
                            "external_post_id": poll_res.external_post_id,
                            "changed_fields": sync_summary["changed_fields"],
                        },
                    )
                conn.commit()
            else:
                ext_post_id = str(target_row.get("external_post_id") or "").strip()
                if not ext_post_id:
                    raise SocialAPIError(
                        status_code=409,
                        code="missing_external_post_id",
                        message="Kênh đích chưa có mã bài đăng bên ngoài (external_post_id) để đồng bộ ngược.",
                        platform=plat,
                    )

                def _fetch_detail(prov: Any, acc: SocialAccount) -> dict[str, Any]:
                    if not hasattr(prov, "get_post_detail"):
                        raise SocialAPIError(
                            status_code=409,
                            code="unsupported",
                            message=f"Nền tảng {acc.platform} chưa hỗ trợ đọc chi tiết bài đăng từ xa qua API.",
                            platform=acc.platform,
                        )
                    return prov.get_post_detail(acc, ext_post_id)

                _, remote_detail = _execute_account_provider_call(
                    conn,
                    account_id=social_account_id,
                    call_fn=_fetch_detail,
                )
                rdetail = remote_detail or {}

                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_posts}` WHERE id=%s LIMIT 1", (post_id,))
                    post_row = cur.fetchone() or {}
                    cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE", (target_id,))
                    locked_tr = cur.fetchone()
                    if not locked_tr:
                        conn.rollback()
                        raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích cần đồng bộ.")
                    live_ver = int(locked_tr.get("target_version") or 1)
                    if live_ver != initial_version:
                        conn.rollback()
                        raise SocialAPIError(
                            status_code=409,
                            code="sync_version_conflict",
                            message="Kênh này vừa có chỉnh sửa hoặc lượt đồng bộ mới hơn hoàn tất trước đó; không ghi đè bằng kết quả cũ.",
                            platform=plat,
                        )

                    # Case A: Confirmed remote deletion -> soft-delete ONLY this channel & cancel stale jobs on this channel!
                    if rdetail.get("remote_deleted") is True:
                        changed_fields = ["state"] if str(locked_tr.get("state")) != "deleted" else []
                        sync_summary = {
                            "synced_at": format_utc_iso8601(now),
                            "outcome": "remote_deleted",
                            "changed_fields": changed_fields,
                            "unverified_fields": [],
                        }
                        next_ver = (live_ver + 1) if changed_fields else live_ver
                        _safe_update_target_sync_columns(
                            cur,
                            t_targets=t_targets,
                            target_id=target_id,
                            set_clauses=[
                                "`state`='deleted'",
                                "`last_error_code`='remote_post_deleted'",
                                "`last_error_message`='Bài đăng đã bị xóa trực tiếp trên nền tảng từ xa (đã xóa mềm kênh tại Sota).'",
                                "`updated_at`=%s",
                            ],
                            base_params=[now],
                            has_f3_cols=has_f3_cols,
                            new_version=next_ver,
                            synced_at=now,
                            remote_deleted_at=now,
                            sync_summary=sync_summary,
                        )
                        # Scenario 5.6: Cancel all pending queued jobs on THIS target only!
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                            "`last_error_code`='cancelled_remote_deleted', "
                            "`last_error_message`='Hủy tự động vì đồng bộ xác nhận bài đăng đã bị xóa từ xa.', "
                            "`updated_at`=%s WHERE target_id=%s AND state='queued'",
                            (now, target_id),
                        )
                        cancelled_jobs = int(cur.rowcount or 0)
                        reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                        write_social_audit_log(
                            conn,
                            table_name_fn=table_name_fn,
                            actor_admin_id=admin_id,
                            actor_label=admin_label,
                            action="target_reverse_synced",
                            object_type="social_post_target",
                            object_id=target_id,
                            platform=plat,
                            result_code="remote_deleted",
                            details={
                                "external_post_id": ext_post_id,
                                "changed_fields": changed_fields,
                                "cancelled_queued_jobs": cancelled_jobs,
                            },
                        )
                        conn.commit()
                    else:
                        # Case B: Authoritative per-channel reverse content sync (NEVER mutates parent post or sibling targets!)
                        old_opts = _parse_json_dict(locked_tr.get("platform_payload_json"))
                        new_opts = dict(old_opts)
                        post_media_list = _parse_json_list(post_row.get("media_json"))
                        current_channel_media = (
                            list(old_opts["media"])
                            if "media" in old_opts and isinstance(old_opts.get("media"), list)
                            else list(post_media_list)
                        )
                        known_media_pool = [*current_channel_media, *post_media_list]
                        present = set(rdetail.get("present_fields") or [])
                        changed_fields: list[str] = []
                        unverified_fields: list[str] = []

                        def _record_opt_change(field_label: str, key: str, new_val: Any, *, remove_if_empty: bool = False) -> None:
                            prev_val = new_opts.get(key)
                            if remove_if_empty and (new_val is None or new_val == "" or new_val == []):
                                if key in new_opts:
                                    new_opts.pop(key, None)
                                    if field_label not in changed_fields:
                                        changed_fields.append(field_label)
                            else:
                                if prev_val != new_val:
                                    new_opts[key] = new_val
                                    if field_label not in changed_fields:
                                        changed_fields.append(field_label)

                        if plat == "zalo_oa":
                            if "title" in present:
                                _record_opt_change("title", "title", str(rdetail.get("title") or "").strip()[:150])
                            if "description" in present:
                                # F3 + F4: If summary was cleared remotely (`""`), store `""` and NEVER regenerate!
                                _record_opt_change("description", "description", str(rdetail.get("description") or "").strip()[:300])
                            else:
                                unverified_fields.append("description")
                            if "author" in present:
                                _record_opt_change("author", "author", str(rdetail.get("author") or "").strip()[:50], remove_if_empty=True)
                            if "status" in present and rdetail.get("status") in {"show", "hide"}:
                                _record_opt_change("status", "status", rdetail["status"])
                            if "comment" in present and rdetail.get("comment") in {"show", "hide"}:
                                _record_opt_change("comment", "comment", rdetail["comment"])
                            if "body" in present and rdetail.get("body_text") is not None:
                                _record_opt_change("body_text", "body_text", str(rdetail.get("body_text") or "").strip()[:20000])
                            elif rdetail.get("type") != "video":
                                unverified_fields.append("body_text")

                            if rdetail.get("type") == "video":
                                if rdetail.get("remote_video_id"):
                                    _record_opt_change("remote_video_id", "remote_video_id", str(rdetail["remote_video_id"]).strip()[:128])
                                existing_videos = [m for m in current_channel_media if isinstance(m, dict) and str(m.get("media_kind") or "") == "video"]
                                next_vid_media = list(existing_videos[:1])
                                if not next_vid_media:
                                    unverified_fields.append("video (API chỉ trả video_id, không có tệp MP4 gốc)")
                                elif "video_cover" in present and rdetail.get("remote_video_avatar_url"):
                                    resolved_cov = _resolve_or_materialize_remote_image(
                                        str(rdetail["remote_video_avatar_url"]),
                                        caption=None,
                                        role="video_cover",
                                        known_local_items=known_media_pool,
                                        platform=plat,
                                    )
                                    if resolved_cov is not None:
                                        next_vid_media.append(resolved_cov)
                                        if next_vid_media != current_channel_media:
                                            new_opts["media"] = next_vid_media
                                            changed_fields.append("video_cover")
                                    else:
                                        unverified_fields.append("video_cover (URL ảnh bìa từ xa hết hạn — giữ nguyên bìa cục bộ)")
                            elif "cover" in present or "body" in present:
                                rem_imgs = rdetail.get("remote_images") if isinstance(rdetail.get("remote_images"), list) else []
                                resolved_imgs: list[dict[str, Any]] = []
                                expired_any = False
                                for idx_img, r_im in enumerate(rem_imgs[:10]):
                                    if not isinstance(r_im, dict) or not r_im.get("url"):
                                        continue
                                    mat = _resolve_or_materialize_remote_image(
                                        str(r_im["url"]),
                                        caption=r_im.get("caption"),
                                        role=None,
                                        known_local_items=known_media_pool,
                                        platform=plat,
                                    )
                                    if mat is None:
                                        # Fallback to previous slot if CDN URL expired so we never destroy valid local media!
                                        expired_any = True
                                        if idx_img < len(current_channel_media) and isinstance(current_channel_media[idx_img], dict):
                                            fallback_slot = dict(current_channel_media[idx_img])
                                            if r_im.get("caption") is not None:
                                                fallback_slot["caption"] = r_im["caption"]
                                            elif "caption" in fallback_slot and not r_im.get("is_cover"):
                                                fallback_slot.pop("caption", None)
                                            resolved_imgs.append(fallback_slot)
                                    else:
                                        resolved_imgs.append(mat)
                                if expired_any:
                                    unverified_fields.append("media (URL ảnh CDN từ xa hết hạn — giữ nguyên tệp ảnh cục bộ)")
                                if resolved_imgs or (not rem_imgs and not expired_any):
                                    norm_prev = [
                                        {
                                            "bucket": m.get("bucket"),
                                            "filename": m.get("filename"),
                                            "media_kind": m.get("media_kind", "image"),
                                            **({"caption": m["caption"]} if m.get("caption") else {}),
                                        }
                                        for m in current_channel_media
                                        if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                                    ]
                                    norm_next = [
                                        {
                                            "bucket": m.get("bucket"),
                                            "filename": m.get("filename"),
                                            "media_kind": m.get("media_kind", "image"),
                                            **({"caption": m["caption"]} if m.get("caption") else {}),
                                        }
                                        for m in resolved_imgs
                                    ]
                                    if norm_next != norm_prev or "media" not in new_opts:
                                        new_opts["media"] = norm_next
                                        new_opts.pop("cover_photo_url", None)
                                        new_opts.pop("image_captions", None)
                                        if norm_next != norm_prev:
                                            changed_fields.append("media")

                        elif plat == "facebook_page":
                            if "message" in present:
                                rem_msg = str(rdetail.get("message") or "").strip()[:63206]
                                # Remote message already includes any hashtags on the live post; clear separate hashtags array to avoid duplication!
                                if new_opts.get("message") != rem_msg:
                                    new_opts["message"] = rem_msg
                                    new_opts.pop("hashtags", None)
                                    changed_fields.append("message")
                            if "title" in present and rdetail.get("has_remote_video"):
                                _record_opt_change("title", "title", str(rdetail.get("title") or "").strip()[:255], remove_if_empty=True)
                            if "published" in present and isinstance(rdetail.get("published"), bool):
                                _record_opt_change("published", "published", bool(rdetail["published"]))
                            if "link" in present and rdetail.get("link"):
                                _record_opt_change("link", "link", str(rdetail["link"]).strip())
                            elif "attachments" in present and not rdetail.get("link") and "link" in new_opts:
                                new_opts.pop("link", None)
                                changed_fields.append("link")

                            if "attachments" in present:
                                if rdetail.get("has_remote_video"):
                                    unverified_fields.append("video (giữ nguyên tham chiếu video cục bộ)")
                                else:
                                    rem_imgs_fb = rdetail.get("remote_images") if isinstance(rdetail.get("remote_images"), list) else []
                                    if not rem_imgs_fb:
                                        # Explicitly confirmed no photo attachments remain on Facebook post
                                        if current_channel_media:
                                            new_opts["media"] = []
                                            changed_fields.append("media")
                                    else:
                                        resolved_fb: list[dict[str, Any]] = []
                                        expired_fb = False
                                        for idx_fb, r_im in enumerate(rem_imgs_fb[:10]):
                                            mat = _resolve_or_materialize_remote_image(
                                                str(r_im.get("url") or ""),
                                                caption=r_im.get("caption"),
                                                role=None,
                                                known_local_items=known_media_pool,
                                                platform=plat,
                                            )
                                            if mat is None:
                                                expired_fb = True
                                                if idx_fb < len(current_channel_media) and isinstance(current_channel_media[idx_fb], dict):
                                                    resolved_fb.append(dict(current_channel_media[idx_fb]))
                                            else:
                                                resolved_fb.append(mat)
                                        if expired_fb:
                                            unverified_fields.append("media (URL ảnh CDN Facebook hết hạn — giữ nguyên ảnh cục bộ)")
                                        norm_prev_fb = [
                                            {
                                                "bucket": m.get("bucket"),
                                                "filename": m.get("filename"),
                                                "media_kind": m.get("media_kind", "image"),
                                                **({"caption": m["caption"]} if m.get("caption") else {}),
                                            }
                                            for m in current_channel_media
                                            if isinstance(m, dict) and m.get("bucket") and m.get("filename")
                                        ]
                                        norm_next_fb = [
                                            {
                                                "bucket": m.get("bucket"),
                                                "filename": m.get("filename"),
                                                "media_kind": m.get("media_kind", "image"),
                                                **({"caption": m["caption"]} if m.get("caption") else {}),
                                            }
                                            for m in resolved_fb
                                        ]
                                        if (norm_next_fb or not expired_fb) and norm_next_fb != norm_prev_fb:
                                            new_opts["media"] = norm_next_fb
                                            changed_fields.append("media")
                            elif not rdetail.get("has_remote_video"):
                                unverified_fields.append("media")

                        new_url = rdetail.get("external_url")
                        clean_ext_url = (
                            new_url.strip()[:1000]
                            if isinstance(new_url, str) and new_url.strip()
                            else locked_tr.get("external_url")
                        )
                        if clean_ext_url != locked_tr.get("external_url"):
                            changed_fields.append("external_url")

                        if str(locked_tr.get("state")) != "published":
                            changed_fields.append("state")

                        sync_summary = {
                            "synced_at": format_utc_iso8601(now),
                            "outcome": "updated" if changed_fields else "unchanged",
                            "changed_fields": changed_fields,
                            "unverified_fields": unverified_fields,
                        }
                        next_ver = (live_ver + 1) if changed_fields else live_ver
                        new_payload_json = json.dumps(new_opts, ensure_ascii=False, separators=(",", ":"))

                        _safe_update_target_sync_columns(
                            cur,
                            t_targets=t_targets,
                            target_id=target_id,
                            set_clauses=[
                                "`state`='published'",
                                "`platform_payload_json`=%s",
                                "`external_url`=%s",
                                "`last_error_code`=NULL",
                                "`last_error_message`=NULL",
                                "`updated_at`=%s",
                            ],
                            base_params=[
                                new_payload_json,
                                clean_ext_url,
                                now if changed_fields else (locked_tr.get("updated_at") or now),
                            ],
                            has_f3_cols=has_f3_cols,
                            new_version=next_ver,
                            synced_at=now,
                            remote_deleted_at=None,
                            sync_summary=sync_summary,
                        )
                        if changed_fields:
                            reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                        write_social_audit_log(
                            conn,
                            table_name_fn=table_name_fn,
                            actor_admin_id=admin_id,
                            actor_label=admin_label,
                            action="target_reverse_synced",
                            object_type="social_post_target",
                            object_id=target_id,
                            platform=plat,
                            result_code="updated" if changed_fields else "unchanged",
                            details={
                                "external_post_id": ext_post_id,
                                "changed_fields": changed_fields,
                                "unverified_fields": unverified_fields,
                                "target_version": next_ver,
                            },
                        )
                        conn.commit()

            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT t.*, a.display_name AS account_display_name, "
                    f"a.external_account_id AS account_external_id, a.status AS account_status "
                    f"FROM `{t_targets}` t "
                    f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                    f"WHERE t.id=%s LIMIT 1",
                    (target_id,),
                )
                refreshed_target = cur.fetchone()

        return {
            "target": _serialize_target_row(refreshed_target),
            "remote_detail": remote_detail,
            "sync_summary": sync_summary,
        }

    @router.get("/api/admin/social/accounts/{account_id}/creator-info")
    def get_social_account_creator_info(
        account_id: int,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_accounts = table_name_fn("social_accounts")

        def _invoke_creator_info(prov: Any, acc: SocialAccount) -> dict[str, Any]:
            if acc.platform != "tiktok" or not hasattr(prov, "query_creator_info"):
                raise SocialAPIError(
                    status_code=409,
                    code="unsupported",
                    message=f"Nền tảng {acc.platform} không sử dụng API truy vấn creator-info riêng trước khi đăng.",
                    retryable=False,
                    platform=acc.platform,
                )
            if "video.publish" not in acc.granted_scopes:
                raise SocialAPIError(
                    status_code=409,
                    code="permission_missing",
                    message="Tài khoản TikTok chưa được cấp quyền video.publish để truy vấn creator-info.",
                    retryable=False,
                    platform="tiktok",
                )
            if acc.access_token is None:
                raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform="tiktok")
            return prov.query_creator_info(acc.access_token)

        now = utc_now()
        with connection_factory() as conn:
            plat, cinfo = _execute_account_provider_call(
                conn,
                account_id=account_id,
                call_fn=_invoke_creator_info,
            )
            with conn.cursor() as cur:
                cur.execute(f"SELECT capabilities_json FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                acc_row = cur.fetchone()
                stored_caps = _parse_json_dict(acc_row.get("capabilities_json") if acc_row else None)
                for key in (
                    "privacy_level_options",
                    "creator_nickname",
                    "creator_username",
                    "comment_disabled",
                    "duet_disabled",
                    "stitch_disabled",
                    "max_video_post_duration_sec",
                ):
                    if cinfo.get(key) is not None:
                        stored_caps[key] = cinfo[key]
                cur.execute(
                    f"UPDATE `{t_accounts}` SET `capabilities_json`=%s, `last_checked_at`=%s, `updated_at`=%s WHERE id=%s",
                    (
                        json.dumps(stored_caps, ensure_ascii=False, separators=(",", ":")),
                        now,
                        now,
                        account_id,
                    ),
                )
            conn.commit()

        audit_approved = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        raw_priv_opts = cinfo.get("privacy_level_options") if isinstance(cinfo.get("privacy_level_options"), list) else []
        effective_priv_opts = [p for p in raw_priv_opts if p == "SELF_ONLY"] if not audit_approved else list(raw_priv_opts)

        return {
            "account_id": account_id,
            "platform": plat,
            "audit_approved": audit_approved,
            "effective_privacy_level_options": effective_priv_opts,
            **cinfo,
        }

    @router.post("/api/admin/social/tiktok/reshape-media")
    async def reshape_tiktok_media_route(
        payload: TikTokReshapeMediaPayload,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        clean_bucket = payload.bucket.strip()
        clean_filename = payload.filename.strip()
        clean_kind = payload.media_kind.strip().lower()
        clean_mode = payload.mode.strip()

        if clean_bucket not in SOCIAL_ALLOWED_MEDIA_BUCKETS:
            raise SocialAPIError(
                status_code=422,
                code="disallowed_media_bucket",
                message=f"Kho media '{redact_sensitive_text(clean_bucket, 30)}' không được phép dùng cho bài đăng mạng xã hội.",
                retryable=False,
                platform="tiktok",
            )
        if not clean_filename or clean_filename.startswith("data:") or not SAFE_FILENAME_RE.fullmatch(clean_filename):
            raise SocialAPIError(
                status_code=422,
                code="invalid_media_filename",
                message="Tên tệp media không hợp lệ.",
                retryable=False,
                platform="tiktok",
            )
        if clean_kind not in {"image", "video"}:
            raise SocialAPIError(
                status_code=422,
                code="invalid_media_kind",
                message="Trường media_kind chỉ hỗ trợ 'image' hoặc 'video'.",
                retryable=False,
                platform="tiktok",
            )
        suffix = Path(clean_filename).suffix.lower()
        type_entry = SOCIAL_MEDIA_TYPES.get(suffix)
        if type_entry is None or type_entry[1] != clean_kind:
            raise SocialAPIError(
                status_code=422,
                code="media_kind_mismatch",
                message="Định dạng tệp không khớp với media_kind đã chọn.",
                retryable=False,
                platform="tiktok",
            )
        if clean_kind == "image" and clean_mode not in TIKTOK_IMAGE_RESHAPE_MODES:
            raise SocialAPIError(
                status_code=422,
                code="invalid_reshape_image_mode",
                message="Chế độ chuẩn hóa ảnh TikTok không hợp lệ.",
                retryable=False,
                platform="tiktok",
            )
        if clean_kind == "video" and clean_mode not in TIKTOK_VIDEO_RESHAPE_MODES:
            raise SocialAPIError(
                status_code=422,
                code="invalid_reshape_video_mode",
                message="Chế độ chuẩn hóa video TikTok không hợp lệ.",
                retryable=False,
                platform="tiktok",
            )

        resolved_path = safe_upload_path_fn(clean_bucket, clean_filename)
        if resolved_path is None:
            raise SocialAPIError(
                status_code=404,
                code="media_file_not_found",
                message=f"Không tìm thấy tệp media upload/{clean_bucket}/{clean_filename}.",
                retryable=False,
                platform="tiktok",
            )

        eff_upload_root = (upload_root_fn or _default_upload_root)()

        def _do_reshape_sync() -> dict[str, Any]:
            lstat_regular_file(resolved_path, not_found_detail="Không tìm thấy tệp media")
            with resolved_path.open("rb") as fp:
                header_bytes = fp.read(4096)
            _verify_media_magic(suffix, header_bytes)

            if clean_kind == "image":
                res = reshape_image_for_tiktok(
                    resolved_path,
                    upload_root=eff_upload_root,
                    bucket=clean_bucket,
                    filename=clean_filename,
                    mode=clean_mode,
                )
            else:
                res = reshape_video_for_tiktok(
                    resolved_path,
                    upload_root=eff_upload_root,
                    bucket=clean_bucket,
                    filename=clean_filename,
                    mode=clean_mode,
                )
            return {
                "bucket": res.bucket,
                "filename": res.filename,
                "media_kind": res.media_kind,
                "mime_type": res.mime_type,
                "size_bytes": res.size_bytes,
                "width": res.width,
                "height": res.height,
                "duration_sec": round(res.duration_sec, 2) if res.duration_sec is not None else None,
                "reshaped": res.reshaped,
            }

        return await run_in_threadpool(_do_reshape_sync)

    @router.get("/api/admin/social/tiktok/commercial-music")
    async def list_tiktok_commercial_music_route(
        region_code: str = Query(default="VN", min_length=2, max_length=8),
        time_window: int = Query(default=7, ge=1, le=90),
        limit: int = Query(default=20, ge=1, le=100),
        genre: str = Query(default="ALL", max_length=40),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        def _fetch_cml_sync() -> dict[str, Any]:
            prov = get_social_provider("tiktok")
            if hasattr(prov, "list_commercial_music"):
                try:
                    return getattr(prov, "list_commercial_music")(
                        region_code=region_code,
                        time_window=time_window,
                        limit=limit,
                        genre=genre,
                    )
                except TypeError:
                    return getattr(prov, "list_commercial_music")(
                        region_code=region_code,
                        time_window=time_window,
                        limit=limit,
                    )
            real_tt = get_real_social_provider("tiktok")
            return getattr(real_tt, "list_commercial_music")(
                region_code=region_code,
                time_window=time_window,
                limit=limit,
                genre=genre,
            )

        return await run_in_threadpool(_fetch_cml_sync)

    @router.get("/api/admin/social/link-preview")
    async def get_social_link_preview_route(
        url: str = Query(..., min_length=4, max_length=2048),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        from social_link_preview import fetch_social_link_preview

        return await run_in_threadpool(
            lambda: fetch_social_link_preview(
                url,
                connection_factory=connection_factory,
                table_name_fn=table_name_fn,
            )
        )

    @router.get("/api/admin/social/link-preview/image")
    async def get_social_link_preview_image_route(
        url: str = Query(..., min_length=8, max_length=2048),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> Response:
        from social_link_preview import fetch_social_link_preview_image

        img_bytes, mime_type = await run_in_threadpool(
            lambda: fetch_social_link_preview_image(url)
        )
        return Response(
            content=img_bytes,
            media_type=mime_type,
            headers={"Cache-Control": "private, max-age=600"},
        )

    @router.post("/api/social/webhooks/tiktok")
    async def handle_tiktok_publish_webhook(request: Request) -> dict[str, Any]:
        raw_body = await request.body()
        sig_header = request.headers.get("TikTok-Signature") or request.headers.get("tiktok-signature")
        verify_tiktok_webhook_signature(raw_body, sig_header)

        try:
            body_obj = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SocialAPIError(
                status_code=400,
                code="invalid_webhook_payload",
                message="Nội dung JSON của TikTok Webhook không hợp lệ.",
                platform="tiktok",
            ) from exc

        if not isinstance(body_obj, dict):
            raise SocialAPIError(400, "invalid_webhook_payload", "TikTok Webhook payload phải là JSON object.", platform="tiktok")

        configured_client_key = social_cfg("TIKTOK_CLIENT_KEY")
        event_client_key = str(body_obj.get("client_key") or "").strip()
        if configured_client_key and event_client_key and event_client_key != configured_client_key:
            raise SocialAPIError(
                status_code=401,
                code="invalid_webhook_client_key",
                message="client_key trong TikTok Webhook không khớp với ứng dụng đã cấu hình.",
                platform="tiktok",
            )

        event_name = str(body_obj.get("event") or "").strip().lower()
        user_openid = str(body_obj.get("user_openid") or "").strip()

        content_data: dict[str, Any] = {}
        raw_content = body_obj.get("content")
        if isinstance(raw_content, str) and raw_content.strip():
            try:
                parsed_content = json.loads(raw_content)
                if isinstance(parsed_content, dict):
                    content_data = parsed_content
            except json.JSONDecodeError as exc:
                raise SocialAPIError(
                    status_code=400,
                    code="invalid_webhook_payload",
                    message="Trường content trong TikTok Webhook không phải JSON hợp lệ.",
                    platform="tiktok",
                ) from exc
        elif isinstance(raw_content, dict):
            content_data = raw_content
        elif isinstance(body_obj.get("data"), dict):
            content_data = body_obj["data"]
        else:
            content_data = body_obj

        publish_id = str(content_data.get("publish_id") or body_obj.get("publish_id") or "").strip()
        if not publish_id or len(publish_id) > 191:
            return {"received": True, "matched": False}

        raw_post_ids = (
            content_data.get("publicaly_available_post_id")
            or content_data.get("publicly_available_post_id")
        )
        public_post_id: str | None = None
        if isinstance(raw_post_ids, list) and raw_post_ids and str(raw_post_ids[0]).strip():
            public_post_id = str(raw_post_ids[0]).strip()[:191]
        elif content_data.get("post_id") and str(content_data["post_id"]).strip():
            public_post_id = str(content_data["post_id"]).strip()[:191]

        status_upper = str(content_data.get("status") or "").strip().upper()
        outcome: str | None = None
        if event_name in {"post.publish.complete", "post.publish.publicly_available"} or status_upper == "PUBLISH_COMPLETE":
            outcome = "published"
        elif event_name in {"post.publish.inbox_delivered"} or status_upper == "SEND_TO_USER_INBOX":
            outcome = "queued_in_inbox"
        elif event_name in {"post.publish.failed"} or status_upper in {"FAILED", "PUBLISH_FAILED"}:
            outcome = "failed"

        if outcome is None:
            return {"received": True, "matched": False, "ignored_event": event_name or status_upper or "unknown"}

        def _reconcile_webhook_db_sync() -> dict[str, Any]:
            t_targets = table_name_fn("social_post_targets")
            t_accounts = table_name_fn("social_accounts")
            t_jobs = table_name_fn("social_jobs")
            now = utc_now()

            with connection_factory() as conn:
                def _webhook_tx() -> dict[str, Any]:
                    with conn.cursor() as cur:
                        cur.execute(
                            f"SELECT t.*, a.external_account_id AS account_external_id "
                            f"FROM `{t_targets}` t "
                            f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                            f"WHERE t.`platform`='tiktok' AND t.`provider_publish_id`=%s LIMIT 1",
                            (publish_id,),
                        )
                        t_row = cur.fetchone()
                    conn.commit()
                    if not t_row:
                        return {"received": True, "matched": False}

                    acc_openid = str(t_row.get("account_external_id") or "").strip()
                    if user_openid and acc_openid and user_openid != acc_openid:
                        raise SocialAPIError(
                            status_code=403,
                            code="webhook_account_mismatch",
                            message="user_openid trong TikTok Webhook không khớp với tài khoản sở hữu kênh đích.",
                            platform="tiktok",
                        )

                    target_id = int(t_row["id"])
                    post_id = int(t_row["post_id"])

                    # Consistent parent -> child lock ordering: social_posts -> social_post_targets -> social_jobs
                    lock_social_post_hierarchy_root(conn, table_name_fn=table_name_fn, post_id=post_id)
                    with conn.cursor() as cur:
                        try:
                            cur.execute(
                                f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                                (target_id,),
                            )
                            locked_t = cur.fetchone()
                            if locked_t:
                                t_row = locked_t
                        except pymysql.err.OperationalError:
                            raise
                        except Exception:
                            pass

                        curr_state = str(t_row.get("state") or "")
                        if curr_state == "deleted":
                            conn.commit()
                            return {"received": True, "matched": True, "reconciled": False, "target_id": target_id}

                        if curr_state == "published":
                            if outcome == "published" and public_post_id and t_row.get("external_post_id") != public_post_id:
                                cur.execute(
                                    f"UPDATE `{t_targets}` SET `external_post_id`=%s, `updated_at`=%s WHERE id=%s",
                                    (public_post_id, now, target_id),
                                )
                                conn.commit()
                                return {
                                    "received": True,
                                    "matched": True,
                                    "reconciled": True,
                                    "target_id": target_id,
                                    "target_state": "published",
                                }
                            conn.commit()
                            return {"received": True, "matched": True, "reconciled": False, "target_id": target_id}

                        if outcome == "published":
                            ext_id = public_post_id or publish_id
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='published', `external_post_id`=%s, "
                                "`published_at`=COALESCE(`published_at`, %s), `last_error_code`=NULL, "
                                "`last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                                (ext_id, now, now, target_id),
                            )
                        elif outcome == "queued_in_inbox":
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='queued_in_inbox', `external_post_id`=NULL, "
                                "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                                (now, target_id),
                            )
                        else:
                            raw_fail = str(content_data.get("fail_reason") or content_data.get("reason") or "publish_failed")
                            safe_code = f"tiktok_{re.sub(r'[^a-z0-9_]', '_', raw_fail.lower())[:50]}"
                            safe_msg = redact_sensitive_text(f"TikTok Webhook báo đăng bài không thành công ({raw_fail}).", 300)
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='failed', `last_error_code`=%s, "
                                "`last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                                (safe_code, safe_msg, now, target_id),
                            )

                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                            "`last_error_code`='resolved_by_webhook', `updated_at`=%s "
                            "WHERE target_id=%s AND job_type='poll_status' AND state='queued'",
                            (now, target_id),
                        )
                        reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)
                        write_social_audit_log(
                            conn,
                            table_name_fn=table_name_fn,
                            actor_admin_id=None,
                            actor_label="webhook:tiktok",
                            action="tiktok_webhook_reconciled",
                            object_type="social_post_target",
                            object_id=target_id,
                            platform="tiktok",
                            result_code=outcome,
                            details={"publish_id": publish_id, "event": event_name or status_upper},
                        )
                    conn.commit()
                    return {
                        "received": True,
                        "matched": True,
                        "reconciled": True,
                        "target_id": target_id,
                        "target_state": outcome,
                    }

                return run_db_tx_with_deadlock_retry(_webhook_tx, max_attempts=3, conn=conn)

        return await run_in_threadpool(_reconcile_webhook_db_sync)

    def _default_upload_root() -> Path:
        return Path(__file__).resolve().parents[1] / "upload"

    def _default_atomic_write(target: Path, content: bytes) -> None:
        temporary = target.parent / f".{target.name}.{secrets.token_hex(8)}.tmp"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(temporary, flags, 0o640)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
            os.replace(temporary, target)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    def _default_validate_media(filename: str, content: bytes) -> str:
        ext = Path(filename).suffix.lower()
        _verify_media_magic(ext, content)
        return ext

    router.include_router(
        create_social_ai_router(
            get_current_user=get_current_user,
            connection_factory=connection_factory,
            table_name_fn=table_name_fn,
            upload_root_fn=upload_root_fn or _default_upload_root,
            validate_media_bytes_fn=validate_media_bytes_fn or _default_validate_media,
            atomic_write_file_fn=atomic_write_file_fn or _default_atomic_write,
            enforce_ai_rate_limit_fn=enforce_ai_rate_limit_fn or (lambda _uid: None),
            audit_log_fn=write_social_audit_log,
            max_media_items_per_post=MAX_MEDIA_ITEMS_PER_POST,
            ai_executor_getter=lambda: SOCIAL_AI_EXECUTOR,
            ai_semaphore_getter=lambda: SOCIAL_AI_SEMAPHORE,
            ai_acquire_timeout_getter=lambda: SOCIAL_AI_ACQUIRE_TIMEOUT_SECONDS,
        )
    )

    router.include_router(
        create_social_share_router(
            get_current_user=get_current_user,
            connection_factory=connection_factory,
            table_name_fn=table_name_fn,
            safe_upload_path_fn=safe_upload_path_fn,
            allowed_media_buckets=SOCIAL_ALLOWED_MEDIA_BUCKETS,
            media_types=SOCIAL_MEDIA_TYPES,
            verify_media_magic_fn=_verify_media_magic,
            audit_log_fn=write_social_audit_log,
            serialize_target_fn=_serialize_target_row,
        )
    )

    router.include_router(
        create_social_activity_monitor_router(
            get_current_user=get_current_user,
            connection_factory=connection_factory,
            table_name_fn=table_name_fn,
            execute_account_provider_call_fn=_execute_account_provider_call,
        )
    )

    return router
