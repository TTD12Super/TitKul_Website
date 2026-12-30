from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from smtp_service import HOSTNAME_LABEL_RE, _is_public_ip
from social_config_store import social_cfg, social_cfg_bool
from social_media_storage import (
    R2StorageConfigurationError,
    R2StorageUploadError,
    build_r2_public_media_url,
    get_r2_storage_config,
)
from social_security import SocialAPIError, redact_sensitive_text, utc_now


OAUTH_PLATFORMS = frozenset({"zalo_oa", "facebook_page", "tiktok"})
ALL_SOCIAL_PLATFORMS = frozenset({"zalo_personal", "zalo_oa", "facebook_page", "tiktok"})
MAX_SOCIAL_RESPONSE_BYTES = 2 * 1024 * 1024
DEFAULT_HTTP_TIMEOUT_SECONDS = 15.0


def env_bool(name: str, default: bool = False) -> bool:
    return social_cfg_bool(name, default)


class SecretStr:
    """Wrapper preventing accidental token/secret exposure in logs, repr, or tracebacks."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        if not isinstance(value, str) or not value:
            raise ValueError("SecretStr requires a non-empty string")
        self._value = value

    def get_secret_value(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "SecretStr('***')"

    def __str__(self) -> str:
        return "***"

    def __bool__(self) -> bool:
        return bool(self._value)


@dataclass(frozen=True)
class CapabilitySet:
    platform: str
    configured: bool
    oauth_supported: bool = True
    manual_share_only: bool = False
    password_login_supported: bool = False
    can_publish_text: bool = False
    can_publish_image: bool = False
    can_publish_video: bool = False
    can_upload_draft: bool = False
    can_poll_status: bool = False
    can_list_posts: bool = False
    can_edit_post: bool = False
    can_delete_post: bool = False
    delete_mode: str = "unsupported"  # api | manual_required | unsupported
    audit_approved: bool | None = None
    verified_media_prefixes: tuple[str, ...] = ()
    required_scopes: tuple[str, ...] = ()
    granted_scopes: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "platform": self.platform,
            "configured": self.configured,
            "oauth_supported": self.oauth_supported,
            "manual_share_only": self.manual_share_only,
            "password_login_supported": self.password_login_supported,
            "can_publish_text": self.can_publish_text,
            "can_publish_image": self.can_publish_image,
            "can_publish_video": self.can_publish_video,
            "can_upload_draft": self.can_upload_draft,
            "can_poll_status": self.can_poll_status,
            "can_list_posts": self.can_list_posts,
            "can_edit_post": self.can_edit_post,
            "can_delete_post": self.can_delete_post,
            "delete_mode": self.delete_mode,
            "required_scopes": list(self.required_scopes),
            "granted_scopes": list(self.granted_scopes),
            "warnings": list(self.warnings),
            "notes": list(self.notes),
        }
        if self.audit_approved is not None:
            payload["audit_approved"] = self.audit_approved
        if self.verified_media_prefixes:
            payload["verified_media_prefixes"] = list(self.verified_media_prefixes)
        return payload


@dataclass
class SocialAccount:
    id: int
    platform: str
    external_account_id: str
    display_name: str
    status: str = "connected"
    granted_scopes: tuple[str, ...] = ()
    capabilities: dict[str, Any] = field(default_factory=dict)
    access_token: SecretStr | None = None
    refresh_token: SecretStr | None = None
    access_token_expires_at: datetime | None = None
    refresh_token_expires_at: datetime | None = None


SocialAccountRecord = SocialAccount


@dataclass
class TokenResult:
    access_token: SecretStr
    refresh_token: SecretStr | None = None
    access_token_expires_at: datetime | None = None
    refresh_token_expires_at: datetime | None = None
    granted_scopes: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AccountInfo:
    platform: str
    external_account_id: str
    display_name: str
    granted_scopes: tuple[str, ...] = ()
    account_access_token: SecretStr | None = None
    capabilities: CapabilitySet | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MediaAssetRef:
    bucket: str
    filename: str
    mime_type: str
    media_kind: str  # image | video
    size_bytes: int
    sha256: str
    width: int | None = None
    height: int | None = None
    public_url: str | None = None
    caption: str | None = None
    alt_text: str | None = None
    role: str | None = None  # None | "video_cover"
    local_path: str | None = None
    duration_sec: float | None = None
    video_codec: str | None = None


@dataclass
class PublishPayload:
    body_text: str
    title: str | None = None
    media: tuple[MediaAssetRef, ...] = ()
    platform_options: dict[str, Any] = field(default_factory=dict)
    checkpoint_fn: Any | None = None


@dataclass
class PublishResult:
    status: str  # published | publishing | queued_in_inbox | failed | unsupported
    external_post_id: str | None = None
    external_url: str | None = None
    provider_publish_id: str | None = None
    retryable: bool = False
    retry_after_seconds: int | None = None
    error_code: str | None = None
    error_message: str | None = None


@dataclass
class ActionResult:
    status: str  # succeeded | manual_required | unsupported | failed
    code: str
    message: str
    retryable: bool = False
    external_url: str | None = None


@dataclass(frozen=True)
class SocialHTTPResponse:
    status_code: int
    headers: dict[str, str]
    data: dict[str, Any]
    retry_after_seconds: int | None = None


@runtime_checkable
class SocialProvider(Protocol):
    platform: str
    uses_pkce: bool

    def authorization_url(self, state: str, redirect_uri: str, *, code_challenge: str | None = None) -> str: ...
    def exchange_code(self, code: str, redirect_uri: str, *, code_verifier: str | None = None) -> TokenResult: ...
    def refresh_token(self, account: SocialAccount) -> TokenResult: ...
    def get_account(self, token: SecretStr) -> AccountInfo: ...
    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]: ...
    def revoke_token(self, account: SocialAccount) -> ActionResult: ...
    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet: ...
    def validate_target_payload(
        self,
        payload: dict[str, Any],
        *,
        post_title: str | None,
        post_body: str,
        media: list[dict[str, Any]],
        account: SocialAccount | None = None,
    ) -> dict[str, Any]: ...
    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult: ...
    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult: ...
    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult: ...
    def delete(self, account: SocialAccount, post_id: str) -> ActionResult: ...


def _is_forbidden_hostname(hostname: str) -> bool:
    lower = hostname.lower().rstrip(".")
    if not lower:
        return True
    if lower in {"localhost", "ip6-localhost", "ip6-loopback"}:
        return True
    if lower.endswith((".localhost", ".local", ".internal", ".home.arpa")):
        return True
    try:
        ip_obj = ipaddress.ip_address(lower)
    except ValueError:
        ip_obj = None
    if ip_obj is not None:
        return not _is_public_ip(ip_obj)
    labels = lower.split(".")
    if len(lower) > 253 or len(labels) < 2 or labels[-1].isdigit():
        return True
    if any(not HOSTNAME_LABEL_RE.fullmatch(label) for label in labels):
        return True
    return False


def is_public_web_url(url: str, *, allow_http: bool = True) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False
    raw = url.strip()
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in raw):
        return False
    try:
        parsed = urllib.parse.urlsplit(raw)
        scheme = parsed.scheme.lower()
        hostname = (parsed.hostname or "").rstrip(".")
        port = parsed.port
    except ValueError:
        return False
    allowed_schemes = {"https", "http"} if allow_http else {"https"}
    if (
        scheme not in allowed_schemes
        or not hostname
        or "%" in hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        return False
    if scheme == "https" and port not in (None, 443):
        return False
    if scheme == "http" and port not in (None, 80):
        return False
    return not _is_forbidden_hostname(hostname)


def is_public_https_url(url: str) -> bool:
    return is_public_web_url(url, allow_http=False)


def validate_public_web_url(url: str, *, field_name: str = "url", platform: str | None = None) -> str:
    clean = str(url or "").strip()
    if not is_public_web_url(clean, allow_http=True):
        raise SocialAPIError(
            status_code=422,
            code="invalid_public_web_url",
            message=f"Trường {field_name} phải là URL HTTP/HTTPS công khai hợp lệ (không trỏ vào localhost hoặc mạng nội bộ).",
            retryable=False,
            platform=platform,
        )
    return clean


def validate_public_https_url(url: str, *, field_name: str = "url", platform: str | None = None) -> str:
    clean = str(url or "").strip()
    if not is_public_https_url(clean):
        raise SocialAPIError(
            status_code=422,
            code="invalid_public_https_url",
            message=f"Trường {field_name} phải là URL HTTPS công khai hợp lệ (không trỏ vào localhost hoặc mạng nội bộ).",
            retryable=False,
            platform=platform,
        )
    return clean


def get_social_media_public_base_url() -> str | None:
    try:
        r2_config = get_r2_storage_config()
    except R2StorageConfigurationError:
        r2_config = None
    if r2_config is not None:
        if r2_config.public_base_url and is_public_https_url(r2_config.public_base_url):
            return r2_config.public_base_url
        return f"{r2_config.endpoint_url}/{r2_config.bucket_name}"

    raw = (social_cfg("SOCIAL_MEDIA_PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL", "").strip()).rstrip("/")
    if not raw or not is_public_https_url(raw):
        return None
    parsed = urllib.parse.urlsplit(raw)
    if parsed.query:
        return None
    return raw


def build_signed_public_media_url(
    bucket: str,
    filename: str,
    *,
    platform: str | None = None,
    ttl_seconds: int | None = None,
) -> str:
    base = get_social_media_public_base_url()
    if not base:
        raise SocialAPIError(
            status_code=409,
            code="media_public_domain_unconfigured",
            message="Chưa cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS công khai để nền tảng mạng xã hội tải tệp media.",
            retryable=False,
            platform=platform,
        )
    from social_security import sign_media_delivery_token

    raw_ttl = ttl_seconds
    if raw_ttl is None:
        try:
            raw_ttl = int(os.getenv("SOCIAL_MEDIA_SIGNED_URL_TTL_SECONDS", "3600"))
        except ValueError:
            raw_ttl = 3600
    clean_bucket = bucket.strip("/")
    clean_filename = filename.strip("/")
    sig_token, _ = sign_media_delivery_token(clean_bucket, clean_filename, ttl_seconds=raw_ttl)
    safe_bucket = urllib.parse.quote(clean_bucket, safe="")
    safe_filename = urllib.parse.quote(clean_filename, safe="._-")
    return f"{base}/api/social/media/{sig_token}/{safe_bucket}/{safe_filename}"


def build_public_media_url(bucket: str, filename: str, *, platform: str | None = None) -> str:
    try:
        r2_config = get_r2_storage_config()
    except R2StorageConfigurationError as exc:
        raise SocialAPIError(
            status_code=503,
            code="r2_storage_config_invalid",
            message="Cấu hình R2 chưa đầy đủ hoặc chưa hợp lệ. Kiểm tra Endpoint, bucket và khóa truy cập R2.",
            retryable=False,
            platform=platform,
        ) from exc
    if r2_config is not None:
        try:
            return build_r2_public_media_url(bucket, filename, r2_config)
        except R2StorageConfigurationError as exc:
            raise SocialAPIError(
                status_code=422,
                code="r2_media_path_invalid",
                message="Đường dẫn media không hợp lệ để tải lên R2.",
                retryable=False,
                platform=platform,
            ) from exc
        except R2StorageUploadError as exc:
            raise SocialAPIError(
                status_code=502,
                code="r2_presigned_url_failed",
                message="Không tạo được liên kết tải media công khai từ R2.",
                retryable=False,
                platform=platform,
            ) from exc

    base = get_social_media_public_base_url()
    if not base:
        raise SocialAPIError(
            status_code=409,
            code="media_public_domain_unconfigured",
            message="Chưa cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS công khai để nền tảng mạng xã hội tải tệp media.",
            retryable=False,
            platform=platform,
        )
    if env_bool("SOCIAL_MEDIA_SIGNED_URL_ENABLED", False):
        return build_signed_public_media_url(bucket, filename, platform=platform)
    safe_bucket = urllib.parse.quote(bucket.strip("/"), safe="")
    safe_filename = urllib.parse.quote(filename.strip("/"), safe="._-")
    return f"{base}/upload/{safe_bucket}/{safe_filename}"


def get_verified_tiktok_prefixes() -> tuple[str, ...]:
    raw = social_cfg("TIKTOK_VERIFIED_MEDIA_PREFIXES")
    if not raw:
        return ()
    prefixes: list[str] = []
    for candidate in raw.split(","):
        item = candidate.strip()
        if not item:
            continue
        if is_public_https_url(item):
            normalized = item.rstrip("/") + "/"
            if normalized not in prefixes:
                prefixes.append(normalized)
    return tuple(prefixes)


def get_oauth_redirect_allowlist() -> tuple[str, ...]:
    raw = social_cfg("SOCIAL_OAUTH_REDIRECT_ALLOWLIST")
    if not raw:
        return ()
    is_prod = os.getenv("APP_ENV", "").strip().lower() == "production"
    allowed: list[str] = []
    for candidate in raw.split(","):
        item = candidate.strip()
        if not item or any(ord(ch) < 33 or ord(ch) == 127 for ch in item):
            continue
        try:
            parsed = urllib.parse.urlsplit(item)
            host = (parsed.hostname or "").lower()
            port = parsed.port
        except ValueError:
            continue
        if parsed.username is not None or parsed.password is not None or parsed.fragment or "*" in item:
            continue
        if port is not None and not (1 <= port <= 65535):
            continue
        if parsed.scheme == "https" and host and not _is_forbidden_hostname(host):
            if item not in allowed:
                allowed.append(item)
        elif not is_prod and parsed.scheme in {"http", "https"} and host in {"localhost", "127.0.0.1"}:
            if item not in allowed:
                allowed.append(item)
    return tuple(allowed)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(
        self,
        host: str,
        port: int | None = None,
        *,
        pinned_ips: tuple[str, ...],
        sni_hostname: str,
        context: ssl.SSLContext,
        timeout: float | None = DEFAULT_HTTP_TIMEOUT_SECONDS,
        **kwargs: Any,
    ) -> None:
        super().__init__(host, port=port, context=context, timeout=timeout, **kwargs)
        self._pinned_ips = pinned_ips
        self._sni_hostname = sni_hostname

    def connect(self) -> None:
        last_exc: Exception | None = None
        target_port = self.port or 443
        full_timeout = self.timeout
        per_ip_timeout = (
            min(float(full_timeout), 6.0)
            if (full_timeout is not None and len(self._pinned_ips) > 1 and float(full_timeout) > 6.0)
            else full_timeout
        )
        for ip_str in self._pinned_ips:
            ip_obj = ipaddress.ip_address(ip_str)
            if not _is_public_ip(ip_obj):
                raise OSError("Pinned IP is not public")
            raw_sock: socket.socket | None = None
            try:
                raw_sock = socket.create_connection((ip_str, target_port), per_ip_timeout, self.source_address)
                if self._tunnel_host:
                    self.sock = raw_sock
                    self._tunnel()
                tls_sock = self._context.wrap_socket(raw_sock, server_hostname=self._sni_hostname)
                if full_timeout is not None:
                    tls_sock.settimeout(full_timeout)
                self.sock = tls_sock
                return
            except Exception as exc:
                last_exc = exc
                if raw_sock is not None:
                    try:
                        raw_sock.close()
                    except Exception:
                        pass
        if last_exc is not None:
            raise last_exc
        raise OSError("No pinned public IP available")


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pinned_ips: list[str], sni_hostname: str, context: ssl.SSLContext | None = None) -> None:
        tls_ctx = context or ssl.create_default_context()
        tls_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        self._tls_context = tls_ctx
        super().__init__(context=self._tls_context)
        self._pinned_ips = tuple(pinned_ips)
        self._sni_hostname = sni_hostname

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(self._make_connection, req, context=self._tls_context)

    def _make_connection(self, host: str, **kwargs: Any) -> _PinnedHTTPSConnection:
        kwargs.pop("context", None)
        return _PinnedHTTPSConnection(
            host,
            pinned_ips=self._pinned_ips,
            sni_hostname=self._sni_hostname,
            context=self._tls_context,
            **kwargs,
        )


def _hostname_matches_allowlist(
    hostname: str,
    *,
    allowed_hosts: frozenset[str] | None,
    allowed_host_suffixes: tuple[str, ...] | None,
) -> bool:
    if allowed_hosts is None and allowed_host_suffixes is None:
        return True
    if allowed_hosts is not None and hostname in allowed_hosts:
        return True
    if allowed_host_suffixes is not None:
        for raw_suf in allowed_host_suffixes:
            clean_suf = str(raw_suf or "").lower().rstrip(".")
            if not clean_suf:
                continue
            if clean_suf.startswith("."):
                if hostname.endswith(clean_suf) and len(hostname) > len(clean_suf):
                    return True
            elif hostname == clean_suf:
                return True
    return False


def _resolve_pinned_public_ips(
    url: str,
    *,
    allowed_hosts: frozenset[str] | None,
    platform: str,
    allowed_host_suffixes: tuple[str, ...] | None = None,
) -> tuple[str, list[str]]:
    if not is_public_https_url(url):
        raise SocialAPIError(
            status_code=422,
            code="unsafe_provider_url",
            message="Địa chỉ kết nối API mạng xã hội không hợp lệ hoặc không an toàn.",
            retryable=False,
            platform=platform,
        )
    parsed = urllib.parse.urlsplit(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not _hostname_matches_allowlist(
        hostname,
        allowed_hosts=allowed_hosts,
        allowed_host_suffixes=allowed_host_suffixes,
    ):
        raise SocialAPIError(
            status_code=422,
            code="disallowed_provider_host",
            message="Máy chủ API mạng xã hội không nằm trong danh sách cho phép.",
            retryable=False,
            platform=platform,
        )
    port = parsed.port or 443
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_dns_error",
            message="Không phân giải được máy chủ API mạng xã hội.",
            retryable=True,
            platform=platform,
        ) from exc

    pinned_ips: list[str] = []
    for info in addr_infos:
        if info and len(info) > 4 and info[4]:
            raw_ip = str(info[4][0]).split("%", 1)[0]
            try:
                resolved = ipaddress.ip_address(raw_ip)
            except ValueError as exc:
                raise SocialAPIError(
                    status_code=502,
                    code="provider_dns_error",
                    message="Địa chỉ IP máy chủ API mạng xã hội không hợp lệ.",
                    retryable=False,
                    platform=platform,
                ) from exc
            if not _is_public_ip(resolved):
                raise SocialAPIError(
                    status_code=422,
                    code="ssrf_blocked",
                    message="Từ chối kết nối tới địa chỉ IP nội bộ hoặc không công khai.",
                    retryable=False,
                    platform=platform,
                )
            ip_text = str(resolved)
            if ip_text not in pinned_ips:
                pinned_ips.append(ip_text)

    if not pinned_ips:
        raise SocialAPIError(
            status_code=502,
            code="provider_dns_error",
            message="Không tìm thấy địa chỉ IP công khai cho máy chủ API mạng xã hội.",
            retryable=True,
            platform=platform,
        )
    # Prefer IPv4 before IPv6 so broken local IPv6 routes do not stall TLS handshakes
    pinned_ips.sort(key=lambda ip_s: 0 if isinstance(ipaddress.ip_address(ip_s), ipaddress.IPv4Address) else 1)
    return hostname, pinned_ips


def _parse_retry_after(raw_header: str | None) -> int | None:
    if not raw_header:
        return None
    clean = raw_header.strip()
    if clean.isdigit():
        return min(86400, max(1, int(clean)))
    return None


def safe_provider_json_request(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    form_body: dict[str, Any] | None = None,
    allowed_hosts: frozenset[str] | None = None,
    platform: str,
    timeout: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    max_bytes: int = MAX_SOCIAL_RESPONSE_BYTES,
) -> SocialHTTPResponse:
    """
    Pinned-IP HTTPS client with TLS verification, no redirects, 2 MB max response,
    and automatic secret redaction on errors.
    """
    if json_body is not None and form_body is not None:
        raise ValueError("Specify at most one of json_body or form_body")

    sni_hostname, pinned_ips = _resolve_pinned_public_ips(url, allowed_hosts=allowed_hosts, platform=platform)
    req_headers: dict[str, str] = {"Accept": "application/json", "User-Agent": "TITKUL-SotaSocial/1.0"}
    if headers:
        req_headers.update(headers)

    encoded_body: bytes | None = None
    if json_body is not None:
        req_headers.setdefault("Content-Type", "application/json; charset=utf-8")
        encoded_body = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    elif form_body is not None:
        req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        encoded_body = urllib.parse.urlencode(
            {k: str(v) for k, v in form_body.items() if v is not None}
        ).encode("utf-8")

    request = urllib.request.Request(url, data=encoded_body, headers=req_headers, method=method.upper())
    opener = urllib.request.build_opener(_NoRedirect, _PinnedHTTPSHandler(pinned_ips, sni_hostname))

    status_code = 0
    resp_headers: dict[str, str] = {}
    raw_bytes = b""
    try:
        with opener.open(request, timeout=timeout) as response:
            status_code = int(getattr(response, "status", 200))
            resp_headers = {k.lower(): v for k, v in response.headers.items()}
            raw_bytes = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        resp_headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        if 300 <= status_code < 400:
            raise SocialAPIError(
                status_code=502,
                code="provider_redirect_blocked",
                message="Từ chối chuyển hướng HTTP không mong đợi từ máy chủ mạng xã hội.",
                retryable=False,
                platform=platform,
            ) from None
        try:
            raw_bytes = exc.read(min(max_bytes, 65536))
        except OSError:
            raw_bytes = b""
    except (TimeoutError, socket.timeout) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_timeout",
            message="Kết nối tới máy chủ mạng xã hội bị quá thời gian chờ.",
            retryable=True,
            platform=platform,
        ) from exc
    except (urllib.error.URLError, ssl.SSLError, OSError, http.client.HTTPException) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_network_error",
            message=f"Lỗi kết nối tới máy chủ mạng xã hội: {redact_sensitive_text(str(exc), max_len=140)}",
            retryable=True,
            platform=platform,
        ) from None

    if len(raw_bytes) > max_bytes:
        raise SocialAPIError(
            status_code=502,
            code="provider_response_too_large",
            message="Phản hồi từ máy chủ mạng xã hội vượt giới hạn 2 MB.",
            retryable=False,
            platform=platform,
        )

    parsed_json: dict[str, Any] = {}
    if raw_bytes.strip():
        try:
            decoded = json.loads(raw_bytes.decode("utf-8"))
            parsed_json = decoded if isinstance(decoded, dict) else {"data": decoded}
        except (UnicodeDecodeError, json.JSONDecodeError):
            if status_code >= 400:
                parsed_json = {"error_text": redact_sensitive_text(raw_bytes.decode("utf-8", errors="replace"), max_len=200)}
            else:
                raise SocialAPIError(
                    status_code=502,
                    code="provider_invalid_json",
                    message="Máy chủ mạng xã hội trả về dữ liệu JSON không hợp lệ.",
                    retryable=status_code >= 500,
                    platform=platform,
                )

    return SocialHTTPResponse(
        status_code=status_code,
        headers=resp_headers,
        data=parsed_json,
        retry_after_seconds=_parse_retry_after(resp_headers.get("retry-after")),
    )


def safe_provider_multipart_request(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    fields: dict[str, Any] | None = None,
    file_field_name: str,
    file_path: str,
    file_name: str,
    file_mime: str,
    slice_start: int = 0,
    slice_length: int | None = None,
    extra_files: list[tuple[str, str, bytes, str]] | None = None,
    allowed_hosts: frozenset[str] | None = None,
    platform: str,
    timeout: float = 120.0,
    max_bytes: int = MAX_SOCIAL_RESPONSE_BYTES,
) -> SocialHTTPResponse:
    """Stream multipart/form-data from disk in 256 KiB chunks with O(1) RAM and pinned public IPs."""
    import secrets as _secrets

    sni_hostname, pinned_ips = _resolve_pinned_public_ips(url, allowed_hosts=allowed_hosts, platform=platform)
    parsed = urllib.parse.urlsplit(url)
    target_path = parsed.path or "/"
    if parsed.query:
        target_path = f"{target_path}?{parsed.query}"
    port = parsed.port or 443

    st_size = os.path.getsize(file_path)
    if slice_start < 0 or slice_start > st_size:
        raise ValueError("Invalid multipart slice_start")
    rem = st_size - slice_start
    part_len = rem if slice_length is None else min(rem, max(0, int(slice_length)))

    boundary = f"----SotaSocialBoundary{_secrets.token_hex(16)}"
    b_bytes = boundary.encode("ascii")

    preamble_chunks: list[bytes] = []
    for k, v in (fields or {}).items():
        if v is None:
            continue
        safe_k = str(k).replace('"', "").replace("\r", "").replace("\n", "")
        val_bytes = str(v).encode("utf-8")
        preamble_chunks.append(
            b"--" + b_bytes + b"\r\n"
            + f'Content-Disposition: form-data; name="{safe_k}"\r\n\r\n'.encode("utf-8")
            + val_bytes + b"\r\n"
        )

    for ef_field, ef_name, ef_bytes, ef_mime in (extra_files or []):
        safe_ef_field = ef_field.replace('"', "").replace("\r", "").replace("\n", "")
        safe_ef_name = ef_name.replace('"', "_").replace("\r", "").replace("\n", "")
        preamble_chunks.append(
            b"--" + b_bytes + b"\r\n"
            + f'Content-Disposition: form-data; name="{safe_ef_field}"; filename="{safe_ef_name}"\r\n'.encode("utf-8")
            + f"Content-Type: {ef_mime}\r\n\r\n".encode("ascii")
            + ef_bytes + b"\r\n"
        )

    safe_f_field = file_field_name.replace('"', "").replace("\r", "").replace("\n", "")
    safe_f_name = file_name.replace('"', "_").replace("\r", "").replace("\n", "")
    file_header = (
        b"--" + b_bytes + b"\r\n"
        + f'Content-Disposition: form-data; name="{safe_f_field}"; filename="{safe_f_name}"\r\n'.encode("utf-8")
        + f"Content-Type: {file_mime}\r\n\r\n".encode("ascii")
    )
    epilogue = b"\r\n--" + b_bytes + b"--\r\n"

    preamble = b"".join(preamble_chunks) + file_header
    total_content_length = len(preamble) + part_len + len(epilogue)

    tls_ctx = ssl.create_default_context()
    tls_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    conn = _PinnedHTTPSConnection(
        sni_hostname,
        port=port,
        pinned_ips=tuple(pinned_ips),
        sni_hostname=sni_hostname,
        timeout=timeout,
        context=tls_ctx,
    )

    req_headers: dict[str, str] = {
        "Accept": "application/json",
        "User-Agent": "TITKUL-SotaSocial/1.0",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Content-Length": str(total_content_length),
    }
    if headers:
        req_headers.update(headers)

    status_code = 0
    resp_headers: dict[str, str] = {}
    raw_bytes = b""
    try:
        conn.connect()
        conn.putrequest("POST", target_path)
        for hk, hv in req_headers.items():
            conn.putheader(hk, hv)
        conn.endheaders()

        conn.send(preamble)
        sent = 0
        with open(file_path, "rb") as fp:
            fp.seek(slice_start)
            while sent < part_len:
                to_read = min(256 * 1024, part_len - sent)
                chunk = fp.read(to_read)
                if not chunk:
                    break
                conn.send(chunk)
                sent += len(chunk)
        conn.send(epilogue)

        resp = conn.getresponse()
        status_code = int(resp.status)
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        if 300 <= status_code < 400:
            raise SocialAPIError(
                status_code=502,
                code="provider_redirect_blocked",
                message="Từ chối chuyển hướng HTTP không mong đợi khi tải tệp lên mạng xã hội.",
                retryable=False,
                platform=platform,
            )
        raw_bytes = resp.read(max_bytes + 1)
    except SocialAPIError:
        raise
    except (TimeoutError, socket.timeout) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_timeout",
            message="Tải tệp lên máy chủ mạng xã hội bị quá thời gian chờ.",
            retryable=True,
            platform=platform,
        ) from exc
    except (ssl.SSLError, OSError, http.client.HTTPException) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_network_error",
            message=f"Lỗi mạng khi tải tệp lên máy chủ mạng xã hội: {redact_sensitive_text(str(exc), max_len=140)}",
            retryable=True,
            platform=platform,
        ) from None
    finally:
        try:
            conn.close()
        except Exception:
            pass

    if len(raw_bytes) > max_bytes:
        raise SocialAPIError(
            status_code=502,
            code="provider_response_too_large",
            message="Phản hồi từ máy chủ mạng xã hội vượt giới hạn 2 MB.",
            retryable=False,
            platform=platform,
        )

    parsed_json: dict[str, Any] = {}
    if raw_bytes.strip():
        try:
            decoded = json.loads(raw_bytes.decode("utf-8"))
            parsed_json = decoded if isinstance(decoded, dict) else {"data": decoded}
        except (UnicodeDecodeError, json.JSONDecodeError):
            if status_code >= 400:
                parsed_json = {"error_text": redact_sensitive_text(raw_bytes.decode("utf-8", errors="replace"), max_len=200)}
            else:
                raise SocialAPIError(
                    status_code=502,
                    code="provider_invalid_json",
                    message="Máy chủ mạng xã hội trả về dữ liệu JSON không hợp lệ.",
                    retryable=status_code >= 500,
                    platform=platform,
                )

    return SocialHTTPResponse(
        status_code=status_code,
        headers=resp_headers,
        data=parsed_json,
        retry_after_seconds=_parse_retry_after(resp_headers.get("retry-after")),
    )


def safe_provider_chunk_put_request(
    url: str,
    *,
    file_path: str,
    slice_start: int,
    slice_length: int,
    total_size: int,
    content_type: str,
    allowed_hosts: frozenset[str] | None = None,
    allowed_host_suffixes: tuple[str, ...] | None = None,
    headers: dict[str, str] | None = None,
    platform: str,
    timeout: float = 180.0,
    max_bytes: int = MAX_SOCIAL_RESPONSE_BYTES,
) -> SocialHTTPResponse:
    """
    Stream a binary slice via HTTPS PUT directly from disk in O(1) RAM (256 KiB buffers)
    over SSRF-pinned public IPs (`_PinnedHTTPSConnection`), setting `Content-Range`
    and never forwarding `Authorization` headers to pre-signed upload endpoints.
    """
    sni_hostname, pinned_ips = _resolve_pinned_public_ips(
        url,
        allowed_hosts=allowed_hosts,
        allowed_host_suffixes=allowed_host_suffixes,
        platform=platform,
    )
    parsed = urllib.parse.urlsplit(url)
    target_path = parsed.path or "/"
    if parsed.query:
        target_path = f"{target_path}?{parsed.query}"
    port = parsed.port or 443

    st_size = os.path.getsize(file_path)
    if (
        total_size <= 0
        or slice_length <= 0
        or slice_start < 0
        or slice_start + slice_length > total_size
        or slice_start + slice_length > st_size
    ):
        raise ValueError("Invalid chunk PUT byte range")

    slice_end = slice_start + slice_length - 1
    req_headers: dict[str, str] = {
        "User-Agent": "TITKUL-SotaSocial/1.0",
        "Content-Type": content_type,
        "Content-Length": str(slice_length),
        "Content-Range": f"bytes {slice_start}-{slice_end}/{total_size}",
    }
    if headers:
        for hk, hv in headers.items():
            if hk.strip().lower() == "authorization":
                continue
            req_headers[hk] = hv

    tls_ctx = ssl.create_default_context()
    tls_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    conn = _PinnedHTTPSConnection(
        sni_hostname,
        port=port,
        pinned_ips=tuple(pinned_ips),
        sni_hostname=sni_hostname,
        timeout=timeout,
        context=tls_ctx,
    )

    status_code = 0
    resp_headers: dict[str, str] = {}
    raw_bytes = b""
    try:
        conn.connect()
        conn.putrequest("PUT", target_path)
        for hk, hv in req_headers.items():
            conn.putheader(hk, hv)
        conn.endheaders()

        sent = 0
        with open(file_path, "rb") as fp:
            fp.seek(slice_start)
            while sent < slice_length:
                to_read = min(256 * 1024, slice_length - sent)
                chunk = fp.read(to_read)
                if not chunk:
                    break
                conn.send(chunk)
                sent += len(chunk)

        if sent != slice_length:
            raise SocialAPIError(
                status_code=502,
                code="provider_chunk_short_read",
                message="Không đọc đủ dữ liệu tệp video cục bộ khi gửi chunk.",
                retryable=True,
                platform=platform,
            )

        resp = conn.getresponse()
        status_code = int(resp.status)
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        if 300 <= status_code < 400:
            raise SocialAPIError(
                status_code=502,
                code="provider_redirect_blocked",
                message="Từ chối chuyển hướng HTTP không mong đợi khi tải chunk video lên mạng xã hội.",
                retryable=False,
                platform=platform,
            )
        raw_bytes = resp.read(max_bytes + 1)
    except SocialAPIError:
        raise
    except (TimeoutError, socket.timeout) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_timeout",
            message="Tải chunk video lên máy chủ mạng xã hội bị quá thời gian chờ.",
            retryable=True,
            platform=platform,
        ) from exc
    except (ssl.SSLError, OSError, http.client.HTTPException) as exc:
        raise SocialAPIError(
            status_code=502,
            code="provider_network_error",
            message=f"Lỗi mạng khi tải chunk video lên máy chủ mạng xã hội: {redact_sensitive_text(str(exc), max_len=140)}",
            retryable=True,
            platform=platform,
        ) from None
    finally:
        try:
            conn.close()
        except Exception:
            pass

    if len(raw_bytes) > max_bytes:
        raise SocialAPIError(
            status_code=502,
            code="provider_response_too_large",
            message="Phản hồi từ máy chủ tải tệp mạng xã hội vượt giới hạn 2 MB.",
            retryable=False,
            platform=platform,
        )

    parsed_json: dict[str, Any] = {}
    if raw_bytes.strip():
        try:
            decoded = json.loads(raw_bytes.decode("utf-8"))
            parsed_json = decoded if isinstance(decoded, dict) else {"data": decoded}
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed_json = {
                "raw_text": redact_sensitive_text(raw_bytes.decode("utf-8", errors="replace"), max_len=200)
            }

    return SocialHTTPResponse(
        status_code=status_code,
        headers=resp_headers,
        data=parsed_json,
        retry_after_seconds=_parse_retry_after(resp_headers.get("retry-after")),
    )


def safe_download_public_image_bytes(
    url: str,
    *,
    platform: str,
    timeout: float = 12.0,
    max_bytes: int = 15 * 1024 * 1024,
) -> tuple[bytes, str] | None:
    """
    SSRF-safe HTTPS image fetcher for F3 reverse sync.
    Validates public IP on every hop (max 2 HTTPS redirects), caps size at 15 MiB,
    and returns `(image_bytes, canonical_ext)` or `None` if expired/unreachable.
    """
    current_url = str(url or "").strip()
    if not current_url or not is_public_https_url(current_url):
        return None

    for _hop in range(3):
        try:
            sni_hostname, pinned_ips = _resolve_pinned_public_ips(
                current_url,
                allowed_hosts=None,
                platform=platform,
            )
        except SocialAPIError:
            return None

        req = urllib.request.Request(
            current_url,
            headers={"User-Agent": "TITKUL-SotaSocialSync/1.0", "Accept": "image/*,*/*;q=0.8"},
            method="GET",
        )
        opener = urllib.request.build_opener(_NoRedirect, _PinnedHTTPSHandler(pinned_ips, sni_hostname))
        try:
            with opener.open(req, timeout=timeout) as resp:
                code = int(getattr(resp, "status", 200))
                if 200 <= code < 300:
                    data = resp.read(max_bytes + 1)
                    if not data or len(data) > max_bytes:
                        return None
                    if data.startswith(b"\xff\xd8\xff"):
                        return data, ".jpg"
                    if data.startswith(b"\x89PNG\r\n\x1a\n"):
                        return data, ".png"
                    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
                        return data, ".webp"
                    if data.startswith((b"GIF87a", b"GIF89a")):
                        return data, ".gif"
                    return None
                return None
        except urllib.error.HTTPError as exc:
            if exc.code in {301, 302, 303, 307, 308} and exc.headers:
                loc = (exc.headers.get("Location") or "").strip()
                if loc:
                    next_url = urllib.parse.urljoin(current_url, loc)
                    if is_public_https_url(next_url):
                        current_url = next_url
                        continue
            return None
        except Exception:
            return None
    return None


class FakeTestSocialProvider:
    """
    Deterministic in-memory provider strictly gated for automated non-production testing.
    Refuses to instantiate or execute in APP_ENV=production or without SOTA_SOCIAL_ENABLE_TEST_PROVIDER=true.
    """

    def __init__(self, platform: str) -> None:
        if platform not in OAUTH_PLATFORMS:
            raise ValueError(f"Unsupported test provider platform: {platform}")
        self.platform = platform
        self.uses_pkce = platform in {"zalo_oa", "tiktok"}
        self._ensure_test_mode_allowed()

    def _ensure_test_mode_allowed(self) -> None:
        app_env = os.getenv("APP_ENV", "").strip().lower()
        enabled = os.getenv("SOTA_SOCIAL_ENABLE_TEST_PROVIDER", "").strip().lower() == "true"
        if app_env == "production" or not enabled:
            raise SocialAPIError(
                status_code=403,
                code="test_provider_disabled",
                message="FakeTestSocialProvider bị khóa trong production và chỉ bật khi SOTA_SOCIAL_ENABLE_TEST_PROVIDER=true.",
                retryable=False,
                platform=self.platform,
            )

    def authorization_url(self, state: str, redirect_uri: str, *, code_challenge: str | None = None) -> str:
        self._ensure_test_mode_allowed()
        if self.uses_pkce and not code_challenge:
            raise SocialAPIError(
                status_code=500,
                code="pkce_required",
                message="Provider yêu cầu PKCE code_challenge.",
                platform=self.platform,
            )
        params: dict[str, str] = {"state": state, "redirect_uri": redirect_uri}
        if code_challenge:
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"
        return f"https://test-oauth.example.invalid/{self.platform}/authorize?{urllib.parse.urlencode(params)}"

    def exchange_code(self, code: str, redirect_uri: str, *, code_verifier: str | None = None) -> TokenResult:
        self._ensure_test_mode_allowed()
        if self.uses_pkce and (not code_verifier or len(code_verifier) < 43):
            raise SocialAPIError(
                status_code=400,
                code="invalid_pkce_verifier",
                message="Thiếu hoặc sai định dạng PKCE code_verifier.",
                platform=self.platform,
            )
        if code == "bad_code":
            raise SocialAPIError(
                status_code=400,
                code="oauth_code_invalid",
                message="Mã xác thực OAuth không hợp lệ hoặc đã hết hạn.",
                platform=self.platform,
            )
        now = utc_now()
        default_scopes: dict[str, tuple[str, ...]] = {
            "zalo_oa": ("oa.article.manage", "oa.info"),
            "facebook_page": ("pages_show_list", "pages_read_engagement", "pages_manage_posts"),
            "tiktok": ("user.info.basic", "video.publish", "video.upload"),
        }
        digest = hashlib.sha256(f"{self.platform}:{code}:{redirect_uri}".encode("utf-8")).hexdigest()[:16]
        return TokenResult(
            access_token=SecretStr(f"test_access_{self.platform}_{digest}"),
            refresh_token=SecretStr(f"test_refresh_{self.platform}_{digest}") if self.platform != "facebook_page" else None,
            access_token_expires_at=now + timedelta(hours=24),
            refresh_token_expires_at=(now + timedelta(days=30)) if self.platform != "facebook_page" else None,
            granted_scopes=default_scopes[self.platform],
            metadata={"code_tag": code[:24]},
        )

    def refresh_token(self, account: SocialAccount) -> TokenResult:
        self._ensure_test_mode_allowed()
        now = utc_now()
        return TokenResult(
            access_token=SecretStr(f"test_refreshed_access_{self.platform}_{account.external_account_id}"),
            refresh_token=account.refresh_token,
            access_token_expires_at=now + timedelta(hours=24),
            refresh_token_expires_at=account.refresh_token_expires_at,
            granted_scopes=account.granted_scopes,
        )

    def get_account(self, token: SecretStr) -> AccountInfo:
        self._ensure_test_mode_allowed()
        accounts = self.get_accounts(
            TokenResult(
                access_token=token,
                granted_scopes=("pages_manage_posts", "oa.article.manage", "video.publish", "video.upload"),
            )
        )
        return accounts[0]

    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]:
        self._ensure_test_mode_allowed()
        if token_result.metadata.get("code_tag") == "no_pages":
            return []
        ext_map = {
            "zalo_oa": ("oa_test_1001", "Zalo OA Thử Nghiệm"),
            "facebook_page": ("fb_page_test_2002", "Facebook Page Thử Nghiệm"),
            "tiktok": ("tt_open_test_3003", "TikTok Creator Thử Nghiệm"),
        }
        ext_id, name = ext_map[self.platform]
        dummy_acc = SocialAccount(
            id=0,
            platform=self.platform,
            external_account_id=ext_id,
            display_name=name,
            granted_scopes=token_result.granted_scopes,
        )
        page_token = (
            SecretStr(f"test_page_token_{ext_id}")
            if self.platform == "facebook_page"
            else None
        )
        return [
            AccountInfo(
                platform=self.platform,
                external_account_id=ext_id,
                display_name=name,
                granted_scopes=token_result.granted_scopes,
                account_access_token=page_token,
                capabilities=self.capabilities(dummy_acc),
                metadata={"tasks": ["CREATE_CONTENT"]} if self.platform == "facebook_page" else {},
            )
        ]

    def revoke_token(self, account: SocialAccount) -> ActionResult:
        self._ensure_test_mode_allowed()
        return ActionResult(
            status="succeeded",
            code="revoked",
            message="Đã thu hồi token thử nghiệm.",
            retryable=False,
        )

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        self._ensure_test_mode_allowed()
        scopes = tuple(account.granted_scopes) if account else ()
        if self.platform == "facebook_page":
            delete_approved = env_bool("META_APP_DELETE_API_APPROVED", False)
            return CapabilitySet(
                platform="facebook_page",
                configured=True,
                can_publish_text=True,
                can_publish_image=True,
                can_list_posts=(not account) or ("pages_read_engagement" in scopes),
                can_edit_post=True,
                can_delete_post=delete_approved,
                delete_mode="api" if delete_approved else "manual_required",
                required_scopes=("pages_show_list", "pages_read_engagement", "pages_manage_posts"),
                granted_scopes=scopes,
            )
        if self.platform == "tiktok":
            audit_ok = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
            prefixes = get_verified_tiktok_prefixes()
            has_manage = "video.manage" in scopes
            return CapabilitySet(
                platform="tiktok",
                configured=True,
                can_publish_image=bool(prefixes),
                can_publish_video="video.publish" in scopes or not account,
                can_upload_draft="video.upload" in scopes or not account,
                can_poll_status=True,
                can_list_posts="video.list" in scopes,
                can_edit_post=has_manage,
                can_delete_post=has_manage,
                delete_mode="api" if has_manage else "manual_required",
                audit_approved=audit_ok,
                verified_media_prefixes=prefixes,
                required_scopes=("user.info.basic", "video.publish", "video.upload"),
                granted_scopes=scopes,
            )
        return CapabilitySet(
            platform="zalo_oa",
            configured=True,
            can_publish_text=True,
            can_publish_image=True,
            can_poll_status=True,
            can_list_posts=True,
            can_edit_post=True,
            can_delete_post=True,
            delete_mode="api",
            required_scopes=("oa.article.manage",),
            granted_scopes=scopes,
        )

    def validate_target_payload(
        self,
        payload: dict[str, Any],
        *,
        post_title: str | None,
        post_body: str,
        media: list[dict[str, Any]],
        account: SocialAccount | None = None,
    ) -> dict[str, Any]:
        self._ensure_test_mode_allowed()
        from social_providers import get_real_social_provider

        return get_real_social_provider(self.platform).validate_target_payload(
            payload,
            post_title=post_title,
            post_body=post_body,
            media=media,
            account=account,
        )

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        self._ensure_test_mode_allowed()
        if self.platform == "zalo_oa":
            opts = payload.platform_options or {}
            raw_desc = opts.get("description")
            desc = raw_desc.strip() if isinstance(raw_desc, str) else ""
            if not desc:
                raise SocialAPIError(
                    status_code=422,
                    code="zalo_oa_description_required",
                    message="Bài viết Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi xuất bản hoặc cập nhật. Vui lòng bổ sung Tóm tắt hoặc nhấn 'Tự trích từ nội dung'.",
                    retryable=False,
                    platform="zalo_oa",
                )
            if len(desc) > 300:
                raise SocialAPIError(
                    status_code=422,
                    code="description_too_long",
                    message="Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.",
                    retryable=False,
                    platform="zalo_oa",
                )
        ext_id = f"{self.platform}_post_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:10]}"
        if self.platform == "tiktok":
            opts = payload.platform_options or {}
            if str(opts.get("post_mode") or "DIRECT_POST").upper() == "MEDIA_UPLOAD":
                return PublishResult(status="publishing", provider_publish_id=f"pub_inbox_{ext_id}")
            return PublishResult(status="publishing", provider_publish_id=f"pub_{ext_id}")
        return PublishResult(
            status="published",
            external_post_id=ext_id,
            external_url=f"https://example.com/{self.platform}/{ext_id}",
        )

    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult:
        self._ensure_test_mode_allowed()
        if self.platform == "tiktok" and provider_id.startswith("pub_inbox_"):
            return PublishResult(
                status="queued_in_inbox",
                external_post_id=None,
                provider_publish_id=provider_id,
            )
        return PublishResult(
            status="published",
            external_post_id=provider_id.removeprefix("pub_"),
            external_url=f"https://example.com/{self.platform}/{provider_id}",
            provider_publish_id=provider_id,
        )

    def query_creator_info(self, token: SecretStr) -> dict[str, Any]:
        self._ensure_test_mode_allowed()
        if self.platform != "tiktok":
            raise SocialAPIError(409, "unsupported", "Chỉ hỗ trợ creator_info cho TikTok.", platform=self.platform)
        audit_ok = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        priv_opts = (
            ["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY"]
            if audit_ok
            else ["SELF_ONLY"]
        )
        return {
            "creator_username": "titkul_test_creator",
            "creator_nickname": "TikTok Creator Thử Nghiệm",
            "creator_avatar_url": None,
            "privacy_level_options": priv_opts,
            "comment_disabled": False,
            "duet_disabled": False,
            "stitch_disabled": False,
            "max_video_post_duration_sec": 600,
        }

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        self._ensure_test_mode_allowed()
        if self.platform == "zalo_oa":
            opts = payload.platform_options or {}
            raw_desc = opts.get("description")
            desc = raw_desc.strip() if isinstance(raw_desc, str) else ""
            if not desc:
                raise SocialAPIError(
                    status_code=422,
                    code="zalo_oa_description_required",
                    message="Bài viết Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi xuất bản hoặc cập nhật. Vui lòng bổ sung Tóm tắt hoặc nhấn 'Tự trích từ nội dung'.",
                    retryable=False,
                    platform="zalo_oa",
                )
            if len(desc) > 300:
                raise SocialAPIError(
                    status_code=422,
                    code="description_too_long",
                    message="Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.",
                    retryable=False,
                    platform="zalo_oa",
                )
        return ActionResult(status="succeeded", code="edited", message="Đã cập nhật bài thử nghiệm.")

    def delete(self, account: SocialAccount, post_id: str) -> ActionResult:
        self._ensure_test_mode_allowed()
        if self.platform == "facebook_page" and not env_bool("META_APP_DELETE_API_APPROVED", False):
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message="Meta giới hạn xóa bài qua API; hãy mở link bài trong Meta Business Suite để xóa thủ công.",
                retryable=False,
            )
        return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài thử nghiệm.")

    def list_posts(
        self,
        account: SocialAccount,
        *,
        offset: int = 0,
        limit: int = 10,
        article_type: str = "normal",
    ) -> dict[str, Any]:
        self._ensure_test_mode_allowed()
        caps = self.capabilities(account)
        if not caps.can_list_posts:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message=f"Tài khoản {self.platform} chưa được cấp quyền đọc danh sách bài đăng qua API.",
                retryable=False,
                platform=self.platform,
            )
        clean_offset = max(0, int(offset))
        clean_limit = max(1, min(50, int(limit)))
        return {
            "platform": self.platform,
            "offset": clean_offset,
            "limit": clean_limit,
            "total": 1,
            "items": [
                {
                    "id": f"{self.platform}_remote_demo_1",
                    "title": f"Bài viết thử nghiệm trên {self.platform}",
                    "type": article_type,
                    "status": "show",
                }
            ],
        }

    def get_post_detail(
        self,
        account: SocialAccount,
        post_id: str,
        *,
        tolerate_errors: bool = False,
    ) -> dict[str, Any]:
        self._ensure_test_mode_allowed()
        return {
            "id": post_id,
            "title": f"Chi tiết bài {post_id}",
            "status": "show",
            "external_url": f"https://example.com/{self.platform}/{post_id}",
        }

    def list_commercial_music(
        self,
        *,
        region_code: str = "VN",
        time_window: int = 7,
        limit: int = 20,
    ) -> dict[str, Any]:
        self._ensure_test_mode_allowed()
        if self.platform != "tiktok":
            raise SocialAPIError(409, "unsupported", "Chỉ hỗ trợ kho nhạc thương mại cho TikTok.", platform=self.platform)
        return {
            "available": True,
            "region_code": str(region_code or "VN").upper()[:8],
            "time_window": int(time_window),
            "items": [
                {
                    "song_clip_id": "test_cml_clip_001",
                    "title": "Upbeat Commercial Track",
                    "artist": "TikTok Studio Sound",
                    "duration_sec": 30,
                    "preview_url": "https://cdn.tiktokapis.com/cml/test_preview_001.mp3",
                    "cover_url": "https://cdn.tiktokapis.com/cml/test_cover_001.jpg",
                }
            ][: max(1, int(limit))],
        }
