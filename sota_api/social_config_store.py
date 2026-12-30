from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import secrets
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from social_security import (
    SocialAPIError,
    decrypt_social_secret,
    encrypt_social_secret,
    has_encryption_key_configured,
)

SOCIAL_CONFIG_PATH = Path(__file__).resolve().parent / ".runtime" / "social-provider-config.enc"
_FALLBACK_MAGIC = b"SSC1"
_CONFIG_AAD = "social_runtime_provider_config:v1"

_ALLOWED_CONFIG_KEYS = frozenset({
    "SOCIAL_MEDIA_PUBLIC_BASE_URL",
    "R2_ENDPOINT_URL",
    "R2_BUCKET_NAME",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "API_PUBLIC_BASE_URL",
    "SOCIAL_OAUTH_REDIRECT_ALLOWLIST",
    "ZALO_APP_ID",
    "ZALO_APP_SECRET",
    "META_APP_ID",
    "META_APP_SECRET",
    "META_APP_DELETE_API_APPROVED",
    "TIKTOK_CLIENT_KEY",
    "TIKTOK_CLIENT_SECRET",
    "TIKTOK_ENV_MODE",
    "TIKTOK_PROD_CLIENT_KEY",
    "TIKTOK_PROD_CLIENT_SECRET",
    "TIKTOK_SANDBOX_CLIENT_KEY",
    "TIKTOK_SANDBOX_CLIENT_SECRET",
    "TIKTOK_WEBHOOK_SECRET",
    "TIKTOK_OAUTH_SCOPES",
    "TIKTOK_APP_AUDIT_APPROVED",
    "TIKTOK_VERIFIED_MEDIA_PREFIXES",
})

_CACHE: dict[str, Any] = {"mtime_ns": None, "data": {}}


def _fallback_key() -> bytes:
    jwt_sec = os.getenv("JWT_SECRET", "").strip()
    if len(jwt_sec) < 32:
        raise SocialAPIError(
            status_code=503,
            code="encryption_key_missing",
            message="Cần cấu hình SOCIAL_TOKEN_ENCRYPTION_KEY hoặc JWT_SECRET tối thiểu 32 ký tự để mã hóa cấu hình.",
            retryable=False,
        )
    return hashlib.sha256(b"sota-social-provider-config-v1\0" + jwt_sec.encode("utf-8")).digest()


def _read_stored_config() -> dict[str, str]:
    if os.getenv("SOTA_SOCIAL_IGNORE_RUNTIME_FILE", "").strip() in {"1", "true", "yes"}:
        return {}
    if not SOCIAL_CONFIG_PATH.exists():
        _CACHE["mtime_ns"] = None
        _CACHE["data"] = {}
        return {}
    try:
        st = SOCIAL_CONFIG_PATH.stat()
    except OSError:
        return {}
    if _CACHE["mtime_ns"] == st.st_mtime_ns and isinstance(_CACHE["data"], dict):
        return dict(_CACHE["data"])

    try:
        raw_bytes = SOCIAL_CONFIG_PATH.read_bytes()
        if raw_bytes.startswith(_FALLBACK_MAGIC):
            if len(raw_bytes) < 32:
                return {}
            plain = AESGCM(_fallback_key()).decrypt(raw_bytes[4:16], raw_bytes[16:], _CONFIG_AAD.encode("utf-8"))
            parsed = json.loads(plain.decode("utf-8"))
        else:
            blob_str = raw_bytes.decode("ascii").strip()
            plain_str = decrypt_social_secret(blob_str, aad_context=_CONFIG_AAD)
            parsed = json.loads(plain_str)
    except Exception:
        return {}

    if not isinstance(parsed, dict):
        return {}
    cleaned = {
        str(k): str(v)
        for k, v in parsed.items()
        if k in _ALLOWED_CONFIG_KEYS and v is not None
    }
    _CACHE["mtime_ns"] = st.st_mtime_ns
    _CACHE["data"] = cleaned
    return dict(cleaned)


def _write_stored_config(values: dict[str, str]) -> None:
    clean_map = {k: str(v) for k, v in values.items() if k in _ALLOWED_CONFIG_KEYS}
    plain_json = json.dumps(clean_map, ensure_ascii=False, separators=(",", ":"))

    if has_encryption_key_configured():
        ciphertext_b64, _ = encrypt_social_secret(plain_json, aad_context=_CONFIG_AAD)
        payload_bytes = ciphertext_b64.encode("ascii")
    else:
        nonce = secrets.token_bytes(12)
        ct = AESGCM(_fallback_key()).encrypt(nonce, plain_json.encode("utf-8"), _CONFIG_AAD.encode("utf-8"))
        payload_bytes = _FALLBACK_MAGIC + nonce + ct

    SOCIAL_CONFIG_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(SOCIAL_CONFIG_PATH.parent, 0o700)
    except OSError:
        pass

    fd, tmp_name = tempfile.mkstemp(prefix=".social-cfg-", dir=SOCIAL_CONFIG_PATH.parent)
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(payload_bytes)
        os.replace(tmp_path, SOCIAL_CONFIG_PATH)
        os.chmod(SOCIAL_CONFIG_PATH, 0o600)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    _CACHE["mtime_ns"] = None
    _CACHE["data"] = {}


def social_cfg(name: str, default: str = "") -> str:
    stored = _read_stored_config()
    if name in stored:
        val = stored[name].strip()
        if val != "":
            return val
    env_val = os.getenv(name)
    if env_val is not None and env_val.strip() != "":
        return env_val.strip()
    return default


def social_cfg_bool(name: str, default: bool = False) -> bool:
    stored = _read_stored_config()
    if name in stored and stored[name].strip() != "":
        return stored[name].strip().lower() in {"1", "true", "yes", "on"}
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _secret_hint(val: str) -> str:
    clean = val.strip()
    if not clean:
        return ""
    if len(clean) <= 4:
        return "••••"
    return f"••••{clean[-4:]}"


def get_public_social_provider_config(*, request_base_url: str = "") -> dict[str, Any]:
    zalo_id = social_cfg("ZALO_APP_ID")
    zalo_sec = social_cfg("ZALO_APP_SECRET")

    meta_id = social_cfg("META_APP_ID")
    meta_sec = social_cfg("META_APP_SECRET")
    meta_del = social_cfg_bool("META_APP_DELETE_API_APPROVED", False)

    tt_key = social_cfg("TIKTOK_CLIENT_KEY")
    tt_sec = social_cfg("TIKTOK_CLIENT_SECRET")
    tt_wh = social_cfg("TIKTOK_WEBHOOK_SECRET")
    tt_scopes = social_cfg("TIKTOK_OAUTH_SCOPES", "user.info.basic,video.publish,video.upload")
    tt_audit = social_cfg_bool("TIKTOK_APP_AUDIT_APPROVED", False)
    tt_prefixes = social_cfg("TIKTOK_VERIFIED_MEDIA_PREFIXES")

    stored_map = _read_stored_config()
    env_public_base = os.getenv("PUBLIC_BASE_URL", "").strip()
    https_env_base = env_public_base if env_public_base.lower().startswith("https://") else ""
    if "SOCIAL_MEDIA_PUBLIC_BASE_URL" in stored_map:
        media_base = stored_map["SOCIAL_MEDIA_PUBLIC_BASE_URL"].strip()
    else:
        media_base = social_cfg("SOCIAL_MEDIA_PUBLIC_BASE_URL") or https_env_base
    if "API_PUBLIC_BASE_URL" in stored_map:
        api_base = stored_map["API_PUBLIC_BASE_URL"].strip()
    else:
        api_base = social_cfg("API_PUBLIC_BASE_URL") or https_env_base
    allowlist = social_cfg("SOCIAL_OAUTH_REDIRECT_ALLOWLIST")
    r2_endpoint = social_cfg("R2_ENDPOINT_URL")
    r2_bucket = social_cfg("R2_BUCKET_NAME")
    r2_access_key = social_cfg("R2_ACCESS_KEY_ID")
    r2_secret_key = social_cfg("R2_SECRET_ACCESS_KEY")
    try:
        r2_sdk_available = importlib.util.find_spec("boto3") is not None
    except (ImportError, ValueError):
        r2_sdk_available = False
    r2_credentials_configured = bool(r2_endpoint and r2_bucket and r2_access_key and r2_secret_key)

    cb_root = (api_base or request_base_url).rstrip("/")

    return {
        "general": {
            "social_media_public_base_url": media_base,
            "api_public_base_url": api_base,
            "oauth_redirect_allowlist": allowlist,
            "callbacks": {
                "zalo_oa": f"{cb_root}/api/social/oauth/zalo_oa/callback" if cb_root else "/api/social/oauth/zalo_oa/callback",
                "facebook_page": f"{cb_root}/api/social/oauth/facebook_page/callback" if cb_root else "/api/social/oauth/facebook_page/callback",
                "tiktok": f"{cb_root}/api/social/oauth/tiktok/callback" if cb_root else "/api/social/oauth/tiktok/callback",
                "tiktok_webhook": f"{cb_root}/api/social/webhooks/tiktok" if cb_root else "/api/social/webhooks/tiktok",
            },
            "r2_storage": {
                "endpoint_url": r2_endpoint,
                "bucket_name": r2_bucket,
                "has_access_key_id": bool(r2_access_key),
                "access_key_id_hint": _secret_hint(r2_access_key),
                "has_secret_access_key": bool(r2_secret_key),
                "secret_access_key_hint": _secret_hint(r2_secret_key),
                "credentials_configured": r2_credentials_configured,
                "sdk_available": r2_sdk_available,
                "configured": r2_credentials_configured and r2_sdk_available,
            },
        },
        "zalo_oa": {
            "app_id": zalo_id,
            "has_app_secret": bool(zalo_sec),
            "app_secret_hint": _secret_hint(zalo_sec),
            "configured": bool(zalo_id and zalo_sec),
        },
        "facebook_page": {
            "app_id": meta_id,
            "has_app_secret": bool(meta_sec),
            "app_secret_hint": _secret_hint(meta_sec),
            "delete_api_approved": meta_del,
            "configured": bool(meta_id and meta_sec),
        },
        "tiktok": {
            "env_mode": social_cfg("TIKTOK_ENV_MODE", "production") if social_cfg("TIKTOK_ENV_MODE") in {"sandbox", "production"} else "production",
            "client_key": tt_key,
            "has_client_secret": bool(tt_sec),
            "client_secret_hint": _secret_hint(tt_sec),
            "prod_client_key": social_cfg("TIKTOK_PROD_CLIENT_KEY"),
            "has_prod_client_secret": bool(social_cfg("TIKTOK_PROD_CLIENT_SECRET")),
            "prod_client_secret_hint": _secret_hint(social_cfg("TIKTOK_PROD_CLIENT_SECRET")),
            "sandbox_client_key": social_cfg("TIKTOK_SANDBOX_CLIENT_KEY"),
            "has_sandbox_client_secret": bool(social_cfg("TIKTOK_SANDBOX_CLIENT_SECRET")),
            "sandbox_client_secret_hint": _secret_hint(social_cfg("TIKTOK_SANDBOX_CLIENT_SECRET")),
            "has_webhook_secret": bool(tt_wh),
            "webhook_secret_hint": _secret_hint(tt_wh),
            "oauth_scopes": tt_scopes,
            "audit_approved": tt_audit,
            "verified_media_prefixes": tt_prefixes,
            "configured": bool(tt_key and tt_sec),
        },
    }


def _clean_single_line(val: str | None, *, field_name: str, max_len: int = 500) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if len(s) > max_len or any(ord(ch) < 32 or ord(ch) == 127 for ch in s):
        raise SocialAPIError(
            status_code=422,
            code="invalid_config_field",
            message=f"Trường cấu hình '{field_name}' chứa ký tự không hợp lệ hoặc vượt quá độ dài cho phép.",
            retryable=False,
        )
    return s


def save_social_provider_config(
    payload: dict[str, Any],
    *,
    is_public_https_url_fn: Any,
    request_base_url: str = "",
) -> dict[str, Any]:
    stored = _read_stored_config()

    def _set_text(env_key: str, raw_val: Any, *, max_len: int = 500) -> None:
        if raw_val is None:
            return
        cleaned = _clean_single_line(str(raw_val), field_name=env_key, max_len=max_len)
        stored[env_key] = cleaned

    def _set_secret(env_key: str, raw_val: Any, clear_flag: bool) -> None:
        if clear_flag:
            stored[env_key] = ""
            return
        if raw_val is None or str(raw_val).strip() == "":
            return
        cleaned = _clean_single_line(str(raw_val), field_name=env_key, max_len=2048)
        if len(cleaned) < 6:
            raise SocialAPIError(
                status_code=422,
                code="secret_too_short",
                message=f"Khóa bí mật '{env_key}' quá ngắn.",
                retryable=False,
            )
        stored[env_key] = cleaned

    if "social_media_public_base_url" in payload and payload["social_media_public_base_url"] is not None:
        u = _clean_single_line(payload["social_media_public_base_url"], field_name="social_media_public_base_url").rstrip("/")
        if u and not is_public_https_url_fn(u):
            raise SocialAPIError(
                status_code=422,
                code="invalid_public_https_url",
                message="Domain Media Công khai (SOCIAL_MEDIA_PUBLIC_BASE_URL) phải là URL HTTPS công khai hợp lệ (ví dụ: https://titkul.vn).",
                retryable=False,
            )
        stored["SOCIAL_MEDIA_PUBLIC_BASE_URL"] = u

    if "r2_endpoint_url" in payload and payload["r2_endpoint_url"] is not None:
        endpoint = _clean_single_line(payload["r2_endpoint_url"], field_name="r2_endpoint_url", max_len=500).rstrip("/")
        if endpoint:
            try:
                parsed = urllib.parse.urlsplit(endpoint)
                host = (parsed.hostname or "").lower()
                valid_endpoint = (
                    parsed.scheme == "https"
                    and bool(re.fullmatch(r"[a-z0-9-]+\.r2\.cloudflarestorage\.com", host))
                    and parsed.username is None
                    and parsed.password is None
                    and parsed.port is None
                    and parsed.path in {"", "/"}
                    and not parsed.query
                    and not parsed.fragment
                )
            except ValueError:
                valid_endpoint = False
            if not valid_endpoint:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_r2_endpoint",
                    message="R2 Endpoint phải có dạng https://<account-id>.r2.cloudflarestorage.com, không kèm tên bucket.",
                    retryable=False,
                )
        stored["R2_ENDPOINT_URL"] = endpoint

    if "r2_bucket_name" in payload and payload["r2_bucket_name"] is not None:
        bucket = _clean_single_line(payload["r2_bucket_name"], field_name="r2_bucket_name", max_len=63).lower()
        if bucket and not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])", bucket):
            raise SocialAPIError(
                status_code=422,
                code="invalid_r2_bucket",
                message="Tên bucket R2 phải gồm 3–63 ký tự chữ thường, số hoặc dấu gạch ngang.",
                retryable=False,
            )
        stored["R2_BUCKET_NAME"] = bucket

    _set_secret("R2_ACCESS_KEY_ID", payload.get("r2_access_key_id"), bool(payload.get("clear_r2_access_key_id")))
    _set_secret("R2_SECRET_ACCESS_KEY", payload.get("r2_secret_access_key"), bool(payload.get("clear_r2_secret_access_key")))

    if "api_public_base_url" in payload and payload["api_public_base_url"] is not None:
        u = _clean_single_line(payload["api_public_base_url"], field_name="api_public_base_url").rstrip("/")
        if u and not is_public_https_url_fn(u):
            raise SocialAPIError(
                status_code=422,
                code="invalid_public_https_url",
                message="Domain API Công khai (API_PUBLIC_BASE_URL) phải là URL HTTPS công khai hợp lệ.",
                retryable=False,
            )
        stored["API_PUBLIC_BASE_URL"] = u

    if "oauth_redirect_allowlist" in payload:
        _set_text("SOCIAL_OAUTH_REDIRECT_ALLOWLIST", payload.get("oauth_redirect_allowlist"), max_len=1500)

    if "zalo_app_id" in payload:
        _set_text("ZALO_APP_ID", payload.get("zalo_app_id"), max_len=128)
    _set_secret("ZALO_APP_SECRET", payload.get("zalo_app_secret"), bool(payload.get("clear_zalo_app_secret")))

    if "meta_app_id" in payload:
        _set_text("META_APP_ID", payload.get("meta_app_id"), max_len=128)
    _set_secret("META_APP_SECRET", payload.get("meta_app_secret"), bool(payload.get("clear_meta_app_secret")))
    if "meta_delete_api_approved" in payload and payload["meta_delete_api_approved"] is not None:
        stored["META_APP_DELETE_API_APPROVED"] = "true" if bool(payload["meta_delete_api_approved"]) else "false"

    if "tiktok_prod_client_key" in payload:
        _set_text("TIKTOK_PROD_CLIENT_KEY", payload.get("tiktok_prod_client_key"), max_len=128)
    _set_secret(
        "TIKTOK_PROD_CLIENT_SECRET",
        payload.get("tiktok_prod_client_secret"),
        bool(payload.get("clear_tiktok_prod_client_secret")),
    )
    if "tiktok_sandbox_client_key" in payload:
        _set_text("TIKTOK_SANDBOX_CLIENT_KEY", payload.get("tiktok_sandbox_client_key"), max_len=128)
    _set_secret(
        "TIKTOK_SANDBOX_CLIENT_SECRET",
        payload.get("tiktok_sandbox_client_secret"),
        bool(payload.get("clear_tiktok_sandbox_client_secret")),
    )

    if "tiktok_env_mode" in payload and payload["tiktok_env_mode"] is not None:
        mode_raw = _clean_single_line(payload["tiktok_env_mode"], field_name="tiktok_env_mode", max_len=32).lower()
        if mode_raw not in {"sandbox", "production"}:
            raise SocialAPIError(
                status_code=422,
                code="invalid_tiktok_env_mode",
                message="Chế độ môi trường TikTok chỉ nhận 'sandbox' hoặc 'production'.",
                retryable=False,
            )
        stored["TIKTOK_ENV_MODE"] = mode_raw

    if "tiktok_client_key" in payload:
        _set_text("TIKTOK_CLIENT_KEY", payload.get("tiktok_client_key"), max_len=128)
    _set_secret("TIKTOK_CLIENT_SECRET", payload.get("tiktok_client_secret"), bool(payload.get("clear_tiktok_client_secret")))

    # Synchronize active TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET with selected env_mode when dual slots are stored
    eff_tt_mode = stored.get("TIKTOK_ENV_MODE", "").strip().lower()
    if eff_tt_mode in {"sandbox", "production"}:
        slot_prefix = "TIKTOK_SANDBOX" if eff_tt_mode == "sandbox" else "TIKTOK_PROD"
        if "tiktok_client_key" in payload and payload.get("tiktok_client_key") is not None and f"tiktok_{eff_tt_mode}_client_key" not in payload:
            stored[f"{slot_prefix}_CLIENT_KEY"] = stored.get("TIKTOK_CLIENT_KEY", "")
        if payload.get("tiktok_client_secret") and not payload.get(f"tiktok_{eff_tt_mode}_client_secret"):
            stored[f"{slot_prefix}_CLIENT_SECRET"] = stored.get("TIKTOK_CLIENT_SECRET", "")
        slot_key = stored.get(f"{slot_prefix}_CLIENT_KEY", "").strip()
        slot_sec = stored.get(f"{slot_prefix}_CLIENT_SECRET", "").strip()
        if slot_key:
            stored["TIKTOK_CLIENT_KEY"] = slot_key
        if slot_sec:
            stored["TIKTOK_CLIENT_SECRET"] = slot_sec
    _set_secret("TIKTOK_WEBHOOK_SECRET", payload.get("tiktok_webhook_secret"), bool(payload.get("clear_tiktok_webhook_secret")))
    if "tiktok_oauth_scopes" in payload:
        _set_text("TIKTOK_OAUTH_SCOPES", payload.get("tiktok_oauth_scopes"), max_len=300)
    if "tiktok_audit_approved" in payload and payload["tiktok_audit_approved"] is not None:
        stored["TIKTOK_APP_AUDIT_APPROVED"] = "true" if bool(payload["tiktok_audit_approved"]) else "false"
    if "tiktok_verified_media_prefixes" in payload and payload["tiktok_verified_media_prefixes"] is not None:
        raw_pref = _clean_single_line(
            payload["tiktok_verified_media_prefixes"],
            field_name="tiktok_verified_media_prefixes",
            max_len=1500,
        )
        for part in [p.strip() for p in raw_pref.split(",") if p.strip()]:
            if not is_public_https_url_fn(part):
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_public_https_url",
                    message=f"URL prefix đã xác minh TikTok '{part}' phải là HTTPS công khai hợp lệ.",
                    retryable=False,
                )
        stored["TIKTOK_VERIFIED_MEDIA_PREFIXES"] = raw_pref

    _write_stored_config(stored)
    return get_public_social_provider_config(request_base_url=request_base_url)
