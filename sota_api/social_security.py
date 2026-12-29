from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


SOCIAL_SECRET_MAGIC = b"SST1"
SOCIAL_KEY_DERIVE_DOMAIN = b"sota-social-token-aead-v1\0"
SOCIAL_AAD_DOMAIN = b"sota-social-aead-aad-v1\0"
SOCIAL_MEDIA_SIG_DOMAIN = b"sota-social-media-delivery-v1\0"
MEDIA_DELIVERY_TOKEN_RE = re.compile(r"^v([1-9][0-9]{0,4})\.([1-9][0-9]{8,11})\.([A-Za-z0-9_-]{24,64})$")
MIN_ENCRYPTION_KEY_BYTES = 32
NONCE_BYTES = 12
TAG_MIN_BYTES = 16
MIN_DECODED_BLOB_BYTES = len(SOCIAL_SECRET_MAGIC) + 2 + NONCE_BYTES + TAG_MIN_BYTES

KEYRING_ITEM_RE = re.compile(r"^v([1-9][0-9]{0,4}):(.+)$", re.DOTALL)
KEYRING_PREFIX_RE = re.compile(r"^v[0-9]*:")

# Patterns for redacting secrets from error strings, logs, and audit metadata.
_BEARER_RE = re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_SENSITIVE_KV_QUERY_RE = re.compile(
    r"(?i)\b("
    r"access_token|refresh_token|page_access_token|user_access_token|appsecret_proof|"
    r"client_secret|app_secret|secret_key|api_key|x-goog-api-key|x-api-key|"
    r"authorization_code|code_verifier|code|password|passwd|pwd|id_token|user_token|login_session"
    r")\s*([=:])\s*([^\s&\"',;<>]+)"
)
_SENSITIVE_JSON_KV_RE = re.compile(
    r'(?i)("(?:'
    r"access_token|refresh_token|page_access_token|user_access_token|appsecret_proof|"
    r"client_secret|app_secret|secret_key|api_key|x-goog-api-key|x-api-key|"
    r"authorization_code|code_verifier|code|password|passwd|pwd|id_token|token|secret"
    r')"'
    r"\s*:\s*)"
    r'("[^"]*"|\'[^\']*\')'
)
_TRACEBACK_RE = re.compile(r"Traceback \(most recent call last\):.*", re.DOTALL)
_SENSITIVE_DICT_KEYS = frozenset({
    "access_token",
    "refresh_token",
    "page_access_token",
    "user_access_token",
    "appsecret_proof",
    "access_token_ciphertext",
    "refresh_token_ciphertext",
    "code_verifier",
    "code_verifier_ciphertext",
    "client_secret",
    "app_secret",
    "secret_key",
    "api_key",
    "authorization",
    "code",
    "authorization_code",
    "password",
    "passwd",
    "pwd",
    "phone",
    "phone_number",
    "token",
    "raw_token",
    "state",
})


class SocialAPIError(Exception):
    """Standardized error envelope for Social Publishing endpoints."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        platform: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = int(status_code)
        self.code = str(code).strip() or "social_api_error"
        self.message = redact_sensitive_text(message, max_len=400)
        self.retryable = bool(retryable)
        self.platform = str(platform).strip() if platform else None

    def to_payload(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "detail": self.message,
            "retryable": self.retryable,
            "platform": self.platform,
        }


_SOCIAL_HTTP_STATUS_CODES: dict[int, str] = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    410: "gone",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "rate_limited",
    502: "provider_error",
    503: "service_unavailable",
    504: "provider_timeout",
}


def _is_social_api_path(path: str) -> bool:
    return path == "/api/admin/social" or path == "/api/social" or path.startswith(("/api/admin/social/", "/api/social/"))


def register_social_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(SocialAPIError)
    async def _handle_social_api_error(_: Request, exc: SocialAPIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(),
            headers={"Cache-Control": "no-store"},
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_social_http_exception(request: Request, exc: StarletteHTTPException) -> Any:
        if not _is_social_api_path(request.url.path):
            return await http_exception_handler(request, exc)
        status_code = int(exc.status_code)
        code = _SOCIAL_HTTP_STATUS_CODES.get(status_code, f"http_{status_code}")
        raw_detail = exc.detail if isinstance(exc.detail, str) else json.dumps(exc.detail, ensure_ascii=False)
        safe_msg = redact_sensitive_text(raw_detail, max_len=400) or "Yêu cầu không hợp lệ."
        headers = dict(exc.headers or {})
        headers["Cache-Control"] = "no-store"
        return JSONResponse(
            status_code=status_code,
            content={
                "code": code,
                "message": safe_msg,
                "detail": safe_msg,
                "retryable": status_code in {429, 502, 503, 504},
                "platform": None,
            },
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_social_validation_error(request: Request, exc: RequestValidationError) -> Any:
        if not _is_social_api_path(request.url.path):
            return await request_validation_exception_handler(request, exc)
        safe_errors: list[dict[str, Any]] = []
        summaries: list[str] = []
        for err in exc.errors():
            loc_parts = [str(part) for part in err.get("loc", ()) if part != "body"]
            loc_str = ".".join(loc_parts) or "payload"
            err_msg = redact_sensitive_text(err.get("msg", "Dữ liệu không hợp lệ"), max_len=160)
            err_type = redact_sensitive_text(err.get("type", "value_error"), max_len=80)
            safe_errors.append({"field": loc_str, "type": err_type, "message": err_msg})
            if len(summaries) < 3:
                summaries.append(f"{loc_str}: {err_msg}")
        summary_msg = redact_sensitive_text("; ".join(summaries) or "Dữ liệu đầu vào không hợp lệ.", max_len=400)
        return JSONResponse(
            status_code=422,
            content={
                "code": "validation_error",
                "message": summary_msg,
                "detail": summary_msg,
                "errors": safe_errors,
                "retryable": False,
                "platform": None,
            },
            headers={"Cache-Control": "no-store"},
        )


def redact_sensitive_text(text: Any, max_len: int = 300) -> str:
    if text is None:
        return ""
    raw = str(text)
    if not raw:
        return ""

    cleaned = _TRACEBACK_RE.sub("[stacktrace_redacted]", raw)
    cleaned = _SENSITIVE_JSON_KV_RE.sub(r'\1"[REDACTED]"', cleaned)
    cleaned = _BEARER_RE.sub(r"\1 [REDACTED]", cleaned)
    cleaned = _JWT_RE.sub("[REDACTED_TOKEN]", cleaned)
    cleaned = _SENSITIVE_KV_QUERY_RE.sub(r"\1\2[REDACTED]", cleaned)

    # Strip control characters and collapse whitespace runs.
    cleaned = "".join(" " if (ord(ch) < 32 or ord(ch) == 127) else ch for ch in cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    limit = max(16, int(max_len))
    if len(cleaned) > limit:
        return cleaned[: limit - 3].rstrip() + "..."
    return cleaned


def _scrub_audit_value(value: Any, depth: int = 0) -> Any:
    if depth > 4:
        return "[truncated]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return redact_sensitive_text(value, max_len=240)
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for idx, (k, v) in enumerate(value.items()):
            if idx >= 40:
                break
            key_str = str(k)[:80]
            lower_key = key_str.lower()
            if lower_key in _SENSITIVE_DICT_KEYS or any(
                marker in lower_key for marker in ("secret", "token", "password", "verifier", "cookie")
            ):
                result[key_str] = "[REDACTED]"
            else:
                result[key_str] = _scrub_audit_value(v, depth + 1)
        return result
    if isinstance(value, (list, tuple)):
        return [_scrub_audit_value(item, depth + 1) for item in list(value)[:30]]
    return redact_sensitive_text(str(value), max_len=240)


def sanitize_audit_details(details: dict[str, Any] | None, max_json_len: int = 2000) -> str | None:
    if not details:
        return None
    scrubbed = _scrub_audit_value(details)
    serialized = json.dumps(scrubbed, ensure_ascii=False, separators=(",", ":"))
    if len(serialized) > max_json_len:
        serialized = json.dumps(
            {"truncated": True, "summary": redact_sensitive_text(serialized, max_len=max_json_len - 60)},
            ensure_ascii=False,
            separators=(",", ":"),
        )
    return serialized


def _derive_aead_key(version: int, raw_secret: str) -> bytes:
    secret_bytes = raw_secret.encode("utf-8")
    if len(secret_bytes) < MIN_ENCRYPTION_KEY_BYTES:
        raise SocialAPIError(
            status_code=503,
            code="encryption_key_missing",
            message="Khóa mã hóa SOCIAL_TOKEN_ENCRYPTION_KEY phải dài tối thiểu 32 byte cho mỗi phiên bản khóa.",
            retryable=False,
        )
    version_bytes = struct.pack(">H", version)
    return hashlib.sha256(SOCIAL_KEY_DERIVE_DOMAIN + version_bytes + secret_bytes).digest()


SOCIAL_MASTER_KEYFILE = Path(__file__).resolve().parent / ".runtime" / "social-token-master.key"


def ensure_social_encryption_key() -> bool:
    """
    Ensure a dedicated 256-bit+ SOCIAL_TOKEN_ENCRYPTION_KEY exists (either from environment
    or persisted in `.runtime/social-token-master.key` with 0600 permissions, isolated from
    JWT_SECRET and separate from MySQL ciphertext storage).
    """
    if has_encryption_key_configured():
        return True
    if "SOCIAL_TOKEN_ENCRYPTION_KEY" in os.environ and os.environ.get("SOCIAL_TOKEN_ENCRYPTION_KEY", "").strip() == "":
        # Respect explicit empty override in tests; only initialize keyfile if env var is unset or empty on disk
        pass
    new_key = f"v1:{secrets.token_urlsafe(48)}"
    SOCIAL_MASTER_KEYFILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(SOCIAL_MASTER_KEYFILE.parent, 0o700)
    except OSError:
        pass
    fd, tmp_name = tempfile.mkstemp(prefix=".social-key-", dir=SOCIAL_MASTER_KEYFILE.parent)
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write((new_key + "\n").encode("ascii"))
        os.replace(tmp_path, SOCIAL_MASTER_KEYFILE)
        os.chmod(SOCIAL_MASTER_KEYFILE, 0o600)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return True


def _load_key_ring() -> tuple[int, dict[int, bytes]]:
    """
    Parse SOCIAL_TOKEN_ENCRYPTION_KEY without ever falling back to JWT_SECRET.
    Supported formats:
      1) Versioned keyring: `v2:<key2_at_least_32_bytes>,v1:<key1_at_least_32_bytes>`
         The first listed version is the active encryption key version.
      2) Single secret (>= 32 UTF-8 bytes): mapped to version 1.
    """
    configured = os.getenv("SOCIAL_TOKEN_ENCRYPTION_KEY", "").strip()
    if (
        not configured
        and os.getenv("SOTA_SOCIAL_DISABLE_KEYFILE", "").strip() not in {"1", "true", "yes"}
        and SOCIAL_MASTER_KEYFILE.is_file()
        and not SOCIAL_MASTER_KEYFILE.is_symlink()
    ):
        try:
            configured = SOCIAL_MASTER_KEYFILE.read_text(encoding="ascii").strip()
        except OSError:
            configured = ""
    if not configured:
        raise SocialAPIError(
            status_code=503,
            code="encryption_key_missing",
            message="Chưa cấu hình SOCIAL_TOKEN_ENCRYPTION_KEY để bảo vệ token mạng xã hội.",
            retryable=False,
        )

    if KEYRING_PREFIX_RE.match(configured):
        ring: dict[int, bytes] = {}
        active_version: int | None = None
        for raw_entry in configured.split(","):
            entry = raw_entry.strip()
            if not entry:
                continue
            match = KEYRING_ITEM_RE.fullmatch(entry)
            if not match:
                raise SocialAPIError(
                    status_code=503,
                    code="encryption_key_missing",
                    message="Định dạng SOCIAL_TOKEN_ENCRYPTION_KEY không hợp lệ (dùng v2:<khóa_mới>,v1:<khóa_cũ>).",
                    retryable=False,
                )
            version = int(match.group(1))
            raw_secret = match.group(2).strip()
            if not (1 <= version <= 65535) or version in ring:
                raise SocialAPIError(
                    status_code=503,
                    code="encryption_key_missing",
                    message="Phiên bản khóa trong SOCIAL_TOKEN_ENCRYPTION_KEY không hợp lệ hoặc bị trùng.",
                    retryable=False,
                )
            ring[version] = _derive_aead_key(version, raw_secret)
            if active_version is None:
                active_version = version
        if active_version is None or not ring:
            raise SocialAPIError(
                status_code=503,
                code="encryption_key_missing",
                message="Chưa cấu hình khóa hợp lệ trong SOCIAL_TOKEN_ENCRYPTION_KEY.",
                retryable=False,
            )
        return active_version, ring

    derived = _derive_aead_key(1, configured)
    return 1, {1: derived}


def has_encryption_key_configured() -> bool:
    try:
        _load_key_ring()
        return True
    except SocialAPIError:
        return False


def active_encryption_key_version() -> int | None:
    try:
        active_version, _ = _load_key_ring()
        return active_version
    except SocialAPIError:
        return None


def _build_aad(version: int, aad_context: str) -> bytes:
    clean_ctx = str(aad_context).strip()
    if not clean_ctx:
        raise ValueError("aad_context must not be empty")
    return SOCIAL_AAD_DOMAIN + struct.pack(">H", version) + b"\0" + clean_ctx.encode("utf-8")


def encrypt_social_secret(plaintext: str, *, aad_context: str) -> tuple[str, int]:
    if not isinstance(plaintext, str) or not plaintext:
        raise ValueError("plaintext must be a non-empty string")
    active_version, ring = _load_key_ring()
    key = ring[active_version]
    nonce = secrets.token_bytes(NONCE_BYTES)
    aad = _build_aad(active_version, aad_context)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), aad)
    packed = SOCIAL_SECRET_MAGIC + struct.pack(">H", active_version) + nonce + ciphertext
    encoded = base64.urlsafe_b64encode(packed).rstrip(b"=").decode("ascii")
    return encoded, active_version


def decrypt_social_secret(blob: str, *, aad_context: str, key_version: int | None = None) -> str:
    if not isinstance(blob, str) or not blob.strip():
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message="Dữ liệu xác thực đã mã hóa bị trống hoặc không hợp lệ.",
            retryable=False,
        )
    _, ring = _load_key_ring()
    token_text = blob.strip()
    padding = "=" * (-len(token_text) % 4)
    try:
        raw = base64.urlsafe_b64decode((token_text + padding).encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message="Không giải mã được dữ liệu xác thực đã lưu (định dạng không hợp lệ).",
            retryable=False,
        ) from exc

    if len(raw) < MIN_DECODED_BLOB_BYTES or raw[:4] != SOCIAL_SECRET_MAGIC:
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message="Không giải mã được dữ liệu xác thực đã lưu (header không hợp lệ).",
            retryable=False,
        )

    embedded_version = struct.unpack(">H", raw[4:6])[0]
    if key_version is not None and int(key_version) != embedded_version:
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message="Phiên bản khóa của token không khớp với bản ghi tài khoản.",
            retryable=False,
        )

    key = ring.get(embedded_version)
    if key is None:
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message=f"Thiếu khóa giải mã phiên bản v{embedded_version} trong SOCIAL_TOKEN_ENCRYPTION_KEY.",
            retryable=False,
        )

    nonce = raw[6 : 6 + NONCE_BYTES]
    ciphertext = raw[6 + NONCE_BYTES :]
    aad = _build_aad(embedded_version, aad_context)
    try:
        plain_bytes = AESGCM(key).decrypt(nonce, ciphertext, aad)
        return plain_bytes.decode("utf-8")
    except (InvalidTag, UnicodeDecodeError, ValueError) as exc:
        raise SocialAPIError(
            status_code=503,
            code="token_decryption_failed",
            message="Không giải mã được token mạng xã hội; hãy kiểm tra khóa mã hóa hoặc kết nối lại tài khoản.",
            retryable=False,
        ) from exc


def rotate_social_secret(
    blob: str,
    *,
    aad_context: str,
    old_aad_context: str | None = None,
    key_version: int | None = None,
) -> tuple[str, int]:
    plaintext = decrypt_social_secret(
        blob,
        aad_context=old_aad_context if old_aad_context is not None else aad_context,
        key_version=key_version,
    )
    return encrypt_social_secret(plaintext, aad_context=aad_context)


def hash_one_time_token(raw_token: str) -> str:
    if not isinstance(raw_token, str) or not raw_token.strip():
        raise ValueError("raw_token must be a non-empty string")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_one_time_token(nbytes: int = 32) -> tuple[str, str]:
    size = max(16, int(nbytes))
    raw_token = secrets.token_urlsafe(size)
    return raw_token, hash_one_time_token(raw_token)


def generate_pkce_pair() -> tuple[str, str]:
    # 48 random bytes -> 64 base64url chars (RFC 7636 requires 43..128 chars).
    code_verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


def utc_now() -> datetime:
    """Return current UTC timestamp as naive DATETIME for MySQL storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def format_utc_iso8601(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return raw
        if parsed.tzinfo is not None and parsed.utcoffset() is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, datetime):
        dt = value
        if dt.tzinfo is not None and dt.utcoffset() is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(value)


def parse_iso8601_to_utc(value: str, *, field_name: str = "timestamp") -> tuple[datetime, str]:
    if not isinstance(value, str) or not value.strip():
        raise SocialAPIError(
            status_code=422,
            code="invalid_datetime",
            message=f"Trường {field_name} không được để trống và phải theo chuẩn ISO-8601 kèm múi giờ.",
            retryable=False,
        )
    raw = value.strip()
    # Normalize trailing Z/z and compact +HHMM/-HHMM offset if present.
    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    compact_tz = re.search(r"([+-][0-9]{2})([0-9]{2})$", normalized)
    if compact_tz:
        normalized = normalized[:-5] + f"{compact_tz.group(1)}:{compact_tz.group(2)}"

    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise SocialAPIError(
            status_code=422,
            code="invalid_datetime",
            message=f"Trường {field_name} không đúng định dạng ISO-8601 hợp lệ.",
            retryable=False,
        ) from exc

    offset = parsed.utcoffset()
    if parsed.tzinfo is None or offset is None:
        raise SocialAPIError(
            status_code=422,
            code="timezone_required",
            message=f"Trường {field_name} bắt buộc có múi giờ rõ ràng (ví dụ Z hoặc +07:00).",
            retryable=False,
        )

    total_minutes = int(offset.total_seconds() // 60)
    if total_minutes == 0:
        tz_label = "UTC"
    else:
        sign = "+" if total_minutes >= 0 else "-"
        abs_minutes = abs(total_minutes)
        tz_label = f"UTC{sign}{abs_minutes // 60:02d}:{abs_minutes % 60:02d}"

    utc_naive = parsed.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
    return utc_naive, tz_label


def sign_media_delivery_token(
    bucket: str,
    filename: str,
    *,
    ttl_seconds: int = 3600,
    now_epoch: int | None = None,
) -> tuple[str, int]:
    """
    Create a single-object, TTL-bounded HMAC-SHA256 delivery token bound to `(bucket, filename)`
    and keyed by the active `SOCIAL_TOKEN_ENCRYPTION_KEY` keyring version.
    """
    clean_bucket = str(bucket or "").strip("/")
    clean_filename = str(filename or "").strip("/")
    if not clean_bucket or not clean_filename or "/" in clean_bucket or "/" in clean_filename:
        raise ValueError("Invalid media bucket or filename for signed delivery token")
    active_version, ring = _load_key_ring()
    key = ring[active_version]
    clamped_ttl = max(60, min(86400, int(ttl_seconds)))
    base_now = int(now_epoch if now_epoch is not None else time.time())
    expires_epoch = base_now + clamped_ttl
    msg = (
        SOCIAL_MEDIA_SIG_DOMAIN
        + f"{active_version}\0{expires_epoch}\0{clean_bucket}\0{clean_filename}".encode("utf-8")
    )
    digest = hmac.new(key, msg, hashlib.sha256).digest()[:24]
    sig_b64 = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return f"v{active_version}.{expires_epoch}.{sig_b64}", expires_epoch


def verify_media_delivery_token(
    token: str,
    bucket: str,
    filename: str,
    *,
    now_epoch: int | None = None,
) -> None:
    """
    Verify a single-object signed media delivery token against the active/historical keyring.
    Raises `SocialAPIError` (403 on bad signature, 410 on expired TTL, 503 if keyring missing).
    """
    clean_bucket = str(bucket or "").strip("/")
    clean_filename = str(filename or "").strip("/")
    match = MEDIA_DELIVERY_TOKEN_RE.fullmatch(str(token or "").strip())
    if not match or not clean_bucket or not clean_filename or "/" in clean_bucket or "/" in clean_filename:
        raise SocialAPIError(
            status_code=403,
            code="invalid_media_signature",
            message="Chữ ký truy cập tệp media không hợp lệ.",
            retryable=False,
        )
    version = int(match.group(1))
    expires_epoch = int(match.group(2))
    provided_sig = match.group(3)

    _, ring = _load_key_ring()
    key = ring.get(version)
    if key is None:
        raise SocialAPIError(
            status_code=403,
            code="invalid_media_signature",
            message="Phiên bản khóa chữ ký tệp media không còn hiệu lực.",
            retryable=False,
        )

    msg = (
        SOCIAL_MEDIA_SIG_DOMAIN
        + f"{version}\0{expires_epoch}\0{clean_bucket}\0{clean_filename}".encode("utf-8")
    )
    expected_digest = hmac.new(key, msg, hashlib.sha256).digest()[:24]
    expected_sig = base64.urlsafe_b64encode(expected_digest).rstrip(b"=").decode("ascii")
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise SocialAPIError(
            status_code=403,
            code="invalid_media_signature",
            message="Chữ ký truy cập tệp media không khớp với đối tượng được cấp phép.",
            retryable=False,
        )

    curr_epoch = int(now_epoch if now_epoch is not None else time.time())
    if curr_epoch > expires_epoch:
        raise SocialAPIError(
            status_code=410,
            code="media_link_expired",
            message="Liên kết tải tệp media tạm thời đã hết hạn.",
            retryable=False,
        )

