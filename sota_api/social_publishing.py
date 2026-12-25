from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import os
import re
import secrets
import urllib.parse
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import pymysql
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai_provider import public_ai_settings
from social_providers import (
    ALL_SOCIAL_PLATFORMS,
    OAUTH_PLATFORMS,
    SecretStr,
    SocialAccount,
    build_public_media_url,
    env_bool,
    get_oauth_redirect_allowlist,
    get_real_social_provider,
    get_social_media_public_base_url,
    get_social_provider,
    get_verified_tiktok_prefixes,
    is_public_https_url,
)
from social_security import (
    SocialAPIError,
    active_encryption_key_version,
    decrypt_social_secret,
    encrypt_social_secret,
    format_utc_iso8601,
    generate_one_time_token,
    generate_pkce_pair,
    has_encryption_key_configured,
    hash_one_time_token,
    parse_iso8601_to_utc,
    redact_sensitive_text,
    sanitize_audit_details,
    utc_now,
)
from thumb_service import lstat_regular_file, read_regular_file_nofollow
from social_ai import create_social_ai_router, get_social_image_ai_status
from social_share_page import create_social_share_router
from social_worker import reconcile_social_post_state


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
) -> list[dict[str, Any]]:
    if len(items) > MAX_MEDIA_ITEMS_PER_POST:
        raise SocialAPIError(
            status_code=422,
            code="too_many_media_items",
            message=f"Mỗi bài đăng tối đa {MAX_MEDIA_ITEMS_PER_POST} tệp media.",
            retryable=False,
        )

    validated: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for raw_item in items:
        if not isinstance(raw_item, dict):
            raise SocialAPIError(422, "invalid_media_item", "Mục media không đúng định dạng đối tượng.")
        _assert_no_forbidden_credentials(raw_item)
        allowed_item_keys = {"bucket", "filename", "alt_text"}
        extra_keys = set(raw_item.keys()) - allowed_item_keys
        if extra_keys:
            raise SocialAPIError(
                status_code=422,
                code="invalid_media_item",
                message="Mục media chỉ chấp nhận bucket, filename và alt_text từ kho media hiện hành.",
                retryable=False,
            )

        bucket = str(raw_item.get("bucket") or "").strip()
        filename = str(raw_item.get("filename") or "").strip()
        alt_text_raw = raw_item.get("alt_text")
        alt_text = str(alt_text_raw).strip()[:300] if isinstance(alt_text_raw, str) and alt_text_raw.strip() else None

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
        if media_kind == "image":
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

        pair = (bucket, filename)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        validated.append(
            {
                "media_id": f"{bucket}/{filename}",
                "bucket": bucket,
                "filename": filename,
                "path": f"upload/{bucket}/{filename}",
                "media_kind": media_kind,
                "mime_type": mime_type,
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "width": width,
                "height": height,
                "alt_text": alt_text,
            }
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
    base = (os.getenv("API_PUBLIC_BASE_URL", "").strip() or os.getenv("PUBLIC_BASE_URL", "").strip()).rstrip("/")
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
    media: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_MEDIA_ITEMS_PER_POST)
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
    media: list[dict[str, Any]] | None = Field(default=None, max_length=MAX_MEDIA_ITEMS_PER_POST)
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

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = True
    idempotency_key: str | None = Field(default=None, max_length=191)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
        return data


class TargetDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=191)

    @model_validator(mode="before")
    @classmethod
    def _scrub_credentials(cls, data: Any) -> Any:
        _assert_no_forbidden_credentials(data)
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
) -> dict[str, Any]:
    _assert_no_forbidden_credentials(payload)
    _assert_no_arbitrary_target_ids(payload, platform="zalo_personal")
    allowed = {"caption", "note", "share_url", "hashtags", "media"}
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
    if "media" in payload and payload["media"] is not None:
        if not isinstance(payload["media"], list) or safe_upload_path_fn is None:
            raise SocialAPIError(
                422,
                "invalid_media",
                "Danh sách media riêng cho Zalo cá nhân không hợp lệ.",
                platform="zalo_personal",
            )
        cleaned["media"] = validate_social_media_items(payload["media"], safe_upload_path_fn=safe_upload_path_fn)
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
        grouped: dict[int, list[dict[str, Any]]] = {pid: [] for pid in post_ids}
        for r in rows:
            pid = int(r["post_id"])
            grouped.setdefault(pid, []).append(_serialize_target_row(r))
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

    @router.get("/api/admin/social/capabilities")
    def get_social_capabilities(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        media_base = get_social_media_public_base_url()
        raw_media_env = (os.getenv("SOCIAL_MEDIA_PUBLIC_BASE_URL", "").strip() or os.getenv("PUBLIC_BASE_URL", "").strip())
        redirect_allowlist = get_oauth_redirect_allowlist()
        callback_base = (os.getenv("API_PUBLIC_BASE_URL", "").strip() or os.getenv("PUBLIC_BASE_URL", "").strip()).rstrip("/")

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

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
            row = cur.fetchone()
        if not row:
            raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội.")
        if not int(row.get("is_active") or 0) or row.get("status") == "disconnected" or not row.get("access_token_ciphertext"):
            raise SocialAPIError(
                status_code=409,
                code="account_disconnected",
                message="Tài khoản đã ngắt kết nối hoặc không còn token; hãy kết nối lại OAuth.",
                platform=str(row["platform"]),
            )

        platform = str(row["platform"])
        ext_id = str(row["external_account_id"])
        key_ver = int(row.get("token_key_version") or 1)
        plain_access = decrypt_social_secret(
            str(row["access_token_ciphertext"]),
            aad_context=_account_aad(platform, ext_id, "access_token"),
            key_version=key_ver,
        )
        plain_refresh: str | None = None
        if row.get("refresh_token_ciphertext"):
            plain_refresh = decrypt_social_secret(
                str(row["refresh_token_ciphertext"]),
                aad_context=_account_aad(platform, ext_id, "refresh_token"),
                key_version=key_ver,
            )

        scopes = tuple(str(s) for s in _parse_json_list(row.get("granted_scopes")) if str(s).strip())
        stored_caps = _parse_json_dict(row.get("capabilities_json"))
        acc_obj = SocialAccount(
            id=account_id,
            platform=platform,
            external_account_id=ext_id,
            display_name=str(row.get("display_name") or ""),
            status=str(row.get("status") or "connected"),
            granted_scopes=scopes,
            capabilities=stored_caps,
            access_token=SecretStr(plain_access),
            refresh_token=SecretStr(plain_refresh) if plain_refresh else None,
        )

        provider = get_social_provider(platform)
        now = utc_now()
        new_status = "connected"
        last_error_code: str | None = None
        new_access_plain = plain_access
        new_refresh_plain = plain_refresh
        access_exp = row.get("access_token_expires_at")
        refresh_exp = row.get("refresh_token_expires_at")

        # Refresh if expired and refresh_token exists, or probe account info without publishing.
        try:
            if isinstance(access_exp, datetime) and access_exp <= now and acc_obj.refresh_token is not None:
                refreshed = provider.refresh_token(acc_obj)
                new_access_plain = refreshed.access_token.get_secret_value()
                if refreshed.refresh_token is not None:
                    new_refresh_plain = refreshed.refresh_token.get_secret_value()
                access_exp = refreshed.access_token_expires_at or access_exp
                refresh_exp = refreshed.refresh_token_expires_at or refresh_exp
                if refreshed.granted_scopes:
                    scopes = refreshed.granted_scopes
                acc_obj.access_token = SecretStr(new_access_plain)
                acc_obj.granted_scopes = scopes
            elif platform == "facebook_page":
                refreshed = provider.refresh_token(acc_obj)
                tasks = refreshed.metadata.get("tasks")
                if isinstance(tasks, list):
                    stored_caps["page_tasks"] = tasks
                    acc_obj.capabilities = stored_caps
            else:
                provider.get_account(SecretStr(new_access_plain))
        except SocialAPIError as exc:
            if exc.status_code in {401, 403, 409}:
                new_status = "reauthorization_required"
                last_error_code = exc.code[:80]
            else:
                raise

        # Re-encrypt tokens with current active key version (enables zero-downtime key rotation).
        new_access_ct, active_ver = encrypt_social_secret(
            new_access_plain,
            aad_context=_account_aad(platform, ext_id, "access_token"),
        )
        new_refresh_ct: str | None = None
        if new_refresh_plain:
            new_refresh_ct, _ = encrypt_social_secret(
                new_refresh_plain,
                aad_context=_account_aad(platform, ext_id, "refresh_token"),
            )

        caps_dict = {**stored_caps, **provider.capabilities(acc_obj).to_dict()}
        caps_json = json.dumps(caps_dict, ensure_ascii=False, separators=(",", ":"))
        scopes_json = json.dumps(list(scopes), ensure_ascii=False, separators=(",", ":"))

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_accounts}` SET "
                "`status`=%s, `granted_scopes`=%s, `access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, `token_key_version`=%s, "
                "`capabilities_json`=%s, `updated_at`=%s, `last_checked_at`=%s, `last_error_code`=%s "
                "WHERE id=%s",
                (
                    new_status,
                    scopes_json,
                    new_access_ct,
                    new_refresh_ct,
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
                f"1 AS has_access_token, {1 if new_refresh_ct else 0} AS has_refresh_token, "
                f"access_token_expires_at, refresh_token_expires_at, token_key_version, capabilities_json, "
                f"connected_by_admin_id, created_at, updated_at, last_checked_at, last_error_code, is_active "
                f"FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                (account_id,),
            )
            updated_row = cur.fetchone()
            conn.commit()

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

        validated_media = validate_social_media_items(payload.media, safe_upload_path_fn=safe_upload_path_fn)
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

            locked_post_states = {"publishing", "published", "partial"}
            locked_target_states = {"publishing", "published", "delete_queued", "manually_shared"}
            if str(post_row.get("state")) in locked_post_states or any(
                t["state"] in locked_target_states for t in existing_targets
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="post_already_published",
                    message="Không thể ghi đè bài gốc đã đăng hoặc đang xử lý; hãy dùng thao tác chỉnh sửa riêng theo từng kênh.",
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
                new_media = validate_social_media_items(payload.media or [], safe_upload_path_fn=safe_upload_path_fn)
                updates["media_json"] = json.dumps(new_media, ensure_ascii=False, separators=(",", ":"))

            if "state" in fields_set and payload.state is not None:
                clean_state = payload.state.strip().lower()
                if clean_state not in {"draft", "ready", "cancelled"}:
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_state_transition",
                        message="Chỉ có thể cập nhật trực tiếp trạng thái bài nháp sang draft, ready hoặc cancelled.",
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

            # Ensure updated media/title remain compatible with existing OAuth targets.
            for t in existing_targets:
                plat = t["platform"]
                if plat in OAUTH_PLATFORMS:
                    provider = get_social_provider(plat)
                    provider.validate_target_payload(
                        t["platform_payload"],
                        post_title=new_title,
                        post_body=new_body,
                        media=new_media,
                        account=None,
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
            if remote_published:
                if not force_local:
                    raise SocialAPIError(
                        status_code=409,
                        code="post_has_published_targets",
                        message="Bài viết có kênh đích đã đăng qua API; hãy xóa theo từng kênh đích (hoặc truyền force_local=true nếu kênh chỉ hỗ trợ xóa thủ công và đã được gỡ ngoài nền tảng).",
                    )
                # Even with force_local=true, if an active connected account supports API delete, require deleting via API first.
                with conn.cursor() as cur:
                    for t in remote_published:
                        acc_id = int(t.get("social_account_id") or 0)
                        if acc_id <= 0:
                            continue
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (acc_id,))
                        acc_row = cur.fetchone()
                        if (
                            acc_row
                            and int(acc_row.get("is_active") or 0)
                            and str(acc_row.get("status")) == "connected"
                            and acc_row.get("access_token_ciphertext")
                        ):
                            acc_obj = SocialAccount(
                                id=acc_id,
                                platform=str(t["platform"]),
                                external_account_id=str(acc_row["external_account_id"]),
                                display_name=str(acc_row.get("display_name") or ""),
                                status=str(acc_row.get("status") or "connected"),
                                granted_scopes=tuple(
                                    str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()
                                ),
                                capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
                            )
                            caps = get_social_provider(str(t["platform"])).capabilities(acc_obj)
                            if caps.can_delete_post and caps.delete_mode == "api":
                                raise SocialAPIError(
                                    status_code=409,
                                    code="api_delete_available",
                                    message=f"Kênh '{t['platform']}' (target #{t['id']}) hỗ trợ xóa qua API; hãy gọi POST /api/admin/social/targets/{t['id']}/delete trước.",
                                    platform=str(t["platform"]),
                                )

            now = utc_now()
            target_ids = [int(t["id"]) for t in targets]
            cancelled_jobs = 0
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
                    cancelled_jobs = int(cur.rowcount or 0)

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
                    details={"cancelled_jobs": cancelled_jobs},
                )
            conn.commit()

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
                )
            else:
                if payload.social_account_id is None or int(payload.social_account_id) < 1:
                    raise SocialAPIError(
                        status_code=422,
                        code="social_account_required",
                        message="Kênh OAuth bắt buộc chọn social_account_id đã kết nối hợp lệ.",
                        platform=clean_plat,
                    )
                social_account_id = int(payload.social_account_id)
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
                    granted_scopes=tuple(str(s) for s in _parse_json_list(acc_row.get("granted_scopes")) if str(s).strip()),
                    capabilities=_parse_json_dict(acc_row.get("capabilities_json")),
                )
                provider = get_social_provider(clean_plat)
                cleaned_payload = provider.validate_target_payload(
                    payload.platform_payload,
                    post_title=post_title,
                    post_body=post_body,
                    media=post_media,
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

        return _serialize_target_row(created_target)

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

            _assert_no_arbitrary_target_ids(payload.platform_payload, platform=plat)

            if plat == "zalo_personal":
                if current_state not in {"manual_share_required", "draft", "failed"}:
                    raise SocialAPIError(
                        status_code=409,
                        code="target_not_editable",
                        message="Không thể chỉnh sửa kênh Zalo cá nhân đã hoàn tất xác nhận hoặc đã xóa.",
                        platform="zalo_personal",
                    )
                cleaned_payload = _validate_zalo_personal_payload(
                    payload.platform_payload,
                    safe_upload_path_fn=safe_upload_path_fn,
                )
                next_state = "manual_share_required"
            else:
                if current_state not in {"draft", "failed"}:
                    raise SocialAPIError(
                        status_code=409,
                        code="target_not_editable",
                        message="Không thể ghi đè trực tiếp cấu hình kênh đang xếp hàng hoặc đã đăng.",
                        platform=plat,
                    )
                social_account_id = int(target_row["social_account_id"])
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (social_account_id,))
                    acc_row = cur.fetchone()
                acc_obj: SocialAccount | None = None
                if acc_row:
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
                cleaned_payload = provider.validate_target_payload(
                    payload.platform_payload,
                    post_title=post_row.get("title"),
                    post_body=str(post_row.get("body_text") or ""),
                    media=_parse_json_list(post_row.get("media_json")),
                    account=acc_obj,
                )
                next_state = "draft"

            now = utc_now()
            payload_json = json.dumps(cleaned_payload, ensure_ascii=False, separators=(",", ":"))
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_targets}` SET `platform_payload_json`=%s, `state`=%s, `updated_at`=%s WHERE id=%s",
                    (payload_json, next_state, now, target_id),
                )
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
            conn.commit()

        return _serialize_target_row(updated_target)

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
        # Re-verify every media file on disk before accepting a publish/schedule job!
        verified_media = validate_social_media_items(
            [
                {"bucket": m["bucket"], "filename": m["filename"]}
                for m in post_media_raw
                if isinstance(m, dict) and m.get("bucket") and m.get("filename")
            ],
            safe_upload_path_fn=safe_upload_path_fn,
        )

        if verified_media and not get_social_media_public_base_url():
            raise SocialAPIError(
                status_code=409,
                code="media_public_domain_unconfigured",
                message="Chưa cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS công khai để nền tảng tải tệp media.",
                platform=plat,
            )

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
            eff_title = str(target_opts.get("title") or post_title).strip()
            eff_desc = str(target_opts.get("description") or "").strip()
            eff_body = str(target_opts.get("body_text") or post_body).strip()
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
            if not eff_desc or len(eff_desc) > 300:
                raise SocialAPIError(
                    422,
                    "zalo_description_required",
                    "Bài viết Zalo OA bắt buộc có mô tả tóm tắt (description) từ 1 đến 300 ký tự.",
                    platform="zalo_oa",
                )
            if not eff_body:
                raise SocialAPIError(422, "zalo_body_required", "Nội dung bài viết Zalo OA không được để trống.", platform="zalo_oa")
            if not has_cover:
                raise SocialAPIError(
                    422,
                    "zalo_cover_required",
                    "Bài viết Zalo OA bắt buộc đính kèm ảnh bìa hoặc cover_photo_url HTTPS.",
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
            has_img = any(m.get("media_kind") == "image" for m in verified_media)
            if not eff_msg and not target_opts.get("link") and not has_img:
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
                if privacy == "PUBLIC_TO_EVERYONE" and not env_bool("TIKTOK_APP_AUDIT_APPROVED", False):
                    raise SocialAPIError(
                        409,
                        "tiktok_unaudited_public_blocked",
                        "Ứng dụng TikTok chưa qua audit; không thể đăng trực tiếp ở chế độ PUBLIC_TO_EVERYONE.",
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
            verified_prefixes = get_verified_tiktok_prefixes()
            if not verified_prefixes:
                raise SocialAPIError(
                    409,
                    "tiktok_unverified_media_domain",
                    "Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES HTTPS đã xác minh cho TikTok.",
                    platform="tiktok",
                )
            for m in verified_media:
                ext = Path(str(m["filename"])).suffix.lower()
                chk_bucket = "social" if (m.get("media_kind") == "image" and ext == ".png") else str(m["bucket"])
                chk_name = "tt_converted.jpg" if (m.get("media_kind") == "image" and ext == ".png") else str(m["filename"])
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
            now = utc_now()
            job_row, is_replay = _find_or_enqueue_job(
                conn,
                target_id=target_id,
                account_id=acc_obj.id,
                job_type="publish",
                idempotency_key=idem_key,
                available_at=now,
                now=now,
            )
            if not is_replay:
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
                    details={"job_id": int(job_row["id"]), "post_id": post_id},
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

            schedulable: list[tuple[dict[str, Any], SocialAccount]] = []
            target_reports: list[dict[str, Any]] = []

            for tr in target_rows:
                tid = int(tr["id"])
                plat = str(tr["platform"])
                t_state = str(tr["state"])

                if plat == "zalo_personal":
                    target_reports.append(
                        {"target_id": tid, "platform": plat, "state": t_state, "scheduled": False, "reason": "manual_share_only"}
                    )
                    continue
                if t_state in {"published", "publishing", "delete_queued"}:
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

            enqueued_jobs: list[dict[str, Any]] = []
            epoch_tag = int((scheduled_utc - datetime(1970, 1, 1)).total_seconds())

            with conn.cursor() as cur:
                for tr, acc_obj in schedulable:
                    tid = int(tr["id"])
                    plat = str(tr["platform"])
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
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `state`='queued', `provider_publish_id`=NULL, "
                        "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                        (now, tid),
                    )
                    enqueued_jobs.append(
                        {
                            "job_id": int(job_row["id"]),
                            "target_id": tid,
                            "platform": plat,
                            "available_at": format_utc_iso8601(scheduled_utc),
                            "idempotency_key": idem_key,
                        }
                    )
                    target_reports.append(
                        {"target_id": tid, "platform": plat, "state": "queued", "scheduled": True, "job_id": int(job_row["id"])}
                    )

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
                        "job_count": len(enqueued_jobs),
                    },
                )
            conn.commit()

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

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s "
                "WHERE id=%s AND `state`='queued'",
                (now, job_id),
            )
            updated_count = int(cur.rowcount or 0)
            cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
            job_row = cur.fetchone()
            if not job_row:
                raise SocialAPIError(404, "job_not_found", "Không tìm thấy tác vụ hàng đợi.")
            if updated_count != 1:
                raise SocialAPIError(
                    status_code=409,
                    code="job_not_cancellable",
                    message=f"Không thể hủy tác vụ đang ở trạng thái '{job_row['state']}'.",
                )

            target_id = int(job_row["target_id"]) if job_row.get("target_id") is not None else None
            job_type = str(job_row["job_type"])
            plat: str | None = None
            if target_id is not None:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                t_row = cur.fetchone()
                if t_row:
                    plat = str(t_row["platform"])
                    post_id = int(t_row["post_id"])
                    cur.execute(
                        f"SELECT 1 FROM `{t_jobs}` WHERE target_id=%s AND state IN ('queued', 'running') LIMIT 1",
                        (target_id,),
                    )
                    still_active = cur.fetchone() is not None
                    if not still_active:
                        if job_type in {"publish", "poll_status"} and str(t_row["state"]) == "queued":
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='draft', `updated_at`=%s WHERE id=%s",
                                (now, target_id),
                            )
                        elif job_type == "delete" and str(t_row["state"]) == "delete_queued":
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
        from_ts: str | None = Query(default=None, alias="from", max_length=64),
        to_ts: str | None = Query(default=None, alias="to", max_length=64),
        limit: int = Query(default=20, ge=1, le=100),
        cursor: str | None = Query(default=None, max_length=256),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")
        t_accounts = table_name_fn("social_accounts")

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

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT t.*, p.title AS post_title, p.body_text AS post_body_text, p.state AS post_state, "
                f"a.display_name AS account_display_name, a.external_account_id AS account_external_id, "
                f"a.status AS account_status "
                f"FROM `{t_targets}` t "
                f"INNER JOIN `{t_posts}` p ON p.id = t.post_id "
                f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                f"WHERE {where_sql} "
                "ORDER BY t.`updated_at` DESC, t.`id` DESC LIMIT %s",
                [*params, fetch_limit],
            )
            rows = cur.fetchall()

        has_more = len(rows) > limit
        page_rows = rows[:limit]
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
            entry["post_body_preview"] = (body_txt[:157].rstrip() + "...") if len(body_txt) > 160 else body_txt
            entry["post_state"] = str(r.get("post_state") or "draft")
            items.append(entry)

        return {"items": items, "has_more": has_more, "next_cursor": next_cursor}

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

            if str(target_row.get("state")) != "failed":
                raise SocialAPIError(
                    status_code=409,
                    code="target_not_failed",
                    message="Chỉ có thể thử lại (retry) kênh đích đang ở trạng thái failed.",
                    platform=plat,
                )

            acc_obj = _validate_target_ready_for_publish(conn, target_row=target_row, post_row=post_row)
            now = utc_now()
            idem_key = explicit_key or f"retry:target:{target_id}:a:{int(target_row.get('attempt_count') or 0) + 1}:{secrets.token_hex(4)}"

            job_row, is_replay = _find_or_enqueue_job(
                conn,
                target_id=target_id,
                account_id=acc_obj.id,
                job_type="publish",
                idempotency_key=idem_key,
                available_at=now,
                now=now,
            )
            if not is_replay:
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `state`='queued', `provider_publish_id`=NULL, "
                        "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                        (now, target_id),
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
                    details={"job_id": int(job_row["id"]), "post_id": post_id},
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

            if plat == "zalo_personal" or curr_state == "manually_shared":
                raise SocialAPIError(
                    status_code=409,
                    code="manual_required",
                    message="Bài chia sẻ thủ công trên Zalo cá nhân không có API xóa từ xa; hãy xóa trực tiếp trong ứng dụng Zalo.",
                    platform="zalo_personal",
                )

            default_idem = f"delete:target:{target_id}:ext:{ext_post_id or 'none'}"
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

            now = utc_now()
            job_row, is_replay = _find_or_enqueue_job(
                conn,
                target_id=target_id,
                account_id=social_account_id,
                job_type="delete",
                idempotency_key=idem_key,
                available_at=now,
                now=now,
            )
            if not is_replay:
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

    return router
