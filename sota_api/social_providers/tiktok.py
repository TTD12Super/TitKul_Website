from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.parse
from datetime import timedelta
from typing import Any

from social_providers.base import (
    AccountInfo,
    ActionResult,
    CapabilitySet,
    PublishPayload,
    PublishResult,
    SecretStr,
    SocialAccount,
    TokenResult,
    build_public_media_url,
    env_bool,
    get_verified_tiktok_prefixes,
    is_public_https_url,
    safe_provider_chunk_put_request,
    safe_provider_json_request,
)
from social_config_store import social_cfg
from social_security import SocialAPIError, redact_sensitive_text, utc_now
from tiktok_media_reshape import TIKTOK_IMAGE_RESHAPE_MODES, TIKTOK_VIDEO_RESHAPE_MODES


TIKTOK_ALLOWED_HOSTS = frozenset({"open.tiktokapis.com", "www.tiktok.com"})
TIKTOK_UPLOAD_HOST_SUFFIXES = (".tiktokapis.com", ".tiktokv.com")
TIKTOK_MIN_CHUNK_BYTES = 5 * 1024 * 1024
TIKTOK_TARGET_CHUNK_BYTES = 10 * 1024 * 1024

_CLIENT_TOKEN_LOCK = threading.Lock()
_CLIENT_TOKEN_CACHE: dict[str, tuple[SecretStr, float]] = {}

_CML_SCOPE_UNAVAILABLE_MESSAGE = (
    "Ứng dụng TikTok hiện chưa bật quyền discovery.cml.read (Commercial Music Library). "
    "Bạn vẫn có thể dùng Tự động ghép nhạc (auto_add_music) hoặc chọn nhạc trực tiếp trong Hộp thư TikTok."
)


def clear_tiktok_client_token_cache() -> None:
    """Clear in-memory TikTok client_credentials token cache (used by tests and config rotation)."""
    with _CLIENT_TOKEN_LOCK:
        _CLIENT_TOKEN_CACHE.clear()


def compute_tiktok_video_chunks(video_size: int) -> tuple[int, int, list[tuple[int, int]]]:
    """
    Compute `(chunk_size, total_chunk_count, [(slice_start, slice_length), ...])`
    following TikTok Content Posting API v2 `FILE_UPLOAD` transfer rules:
    - `< 5 MiB`: 1 whole-file chunk (`chunk_size = video_size`, `total_chunk_count = 1`)
    - `>= 5 MiB`: `chunk_size = min(video_size, 10 MiB)`, `total_chunk_count = floor(video_size / chunk_size)`,
      with the final chunk (`idx == total_chunk_count - 1`) absorbing the trailing remainder (`<= 20 MiB < 128 MiB`).
    """
    if video_size <= 0:
        raise SocialAPIError(
            status_code=422,
            code="empty_video_file",
            message="Tệp video TikTok rỗng (0 byte).",
            retryable=False,
            platform="tiktok",
        )
    if video_size < TIKTOK_MIN_CHUNK_BYTES:
        chunk_size = int(video_size)
        total_chunk_count = 1
    else:
        chunk_size = min(int(video_size), TIKTOK_TARGET_CHUNK_BYTES)
        total_chunk_count = int(video_size) // chunk_size
        if total_chunk_count == 1:
            chunk_size = int(video_size)

    ranges: list[tuple[int, int]] = []
    for idx in range(total_chunk_count):
        offset = idx * chunk_size
        part_len = (int(video_size) - offset) if (idx == total_chunk_count - 1) else chunk_size
        ranges.append((offset, part_len))
    return chunk_size, total_chunk_count, ranges
TIKTOK_AUTHORIZE_URL = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_API_BASE_URL = "https://open.tiktokapis.com"
TIKTOK_DEFAULT_SCOPES = ("user.info.basic", "video.publish", "video.upload")
TIKTOK_PRIVACY_LEVELS = frozenset({
    "PUBLIC_TO_EVERYONE",
    "MUTUAL_FOLLOW_FRIENDS",
    "FOLLOWER_OF_CREATOR",
    "SELF_ONLY",
})
TIKTOK_PHOTO_EXTENSIONS = frozenset({".jpg", ".jpeg", ".webp"})
TIKTOK_VIDEO_EXTENSIONS = frozenset({".mp4", ".webm", ".mov"})
TIKTOK_TOKEN_ERROR_CODES = frozenset({"access_token_invalid", "token_expired"})
TIKTOK_TRANSIENT_ERROR_CODES = frozenset({"rate_limit_exceeded", "internal_error", "temporarily_unavailable"})
TIKTOK_PROCESSING_STATUSES = frozenset({
    "PROCESSING_UPLOAD",
    "PROCESSING_DOWNLOAD",
    "PROCESSING_TRANSCODE",
    "IN_PROGRESS",
})


def _url_matches_verified_prefix(url: str, prefixes: tuple[str, ...]) -> bool:
    if not is_public_https_url(url) or not prefixes:
        return False
    return any(url.startswith(prefix) for prefix in prefixes)


def verify_tiktok_webhook_signature(
    raw_body: bytes,
    signature_header: str | None,
    *,
    now_epoch: int | None = None,
    tolerance_seconds: int = 300,
) -> None:
    """
    Verify TikTok webhook `TikTok-Signature: t=<unix_ts>,s=<hex_hmac_sha256>` header
    over `<timestamp>.<raw_body_utf8>` using `TIKTOK_WEBHOOK_SECRET` (or `TIKTOK_CLIENT_SECRET`
    when `TIKTOK_WEBHOOK_ENABLED=true`).
    """
    webhook_secret = social_cfg("TIKTOK_WEBHOOK_SECRET")
    if not webhook_secret and env_bool("TIKTOK_WEBHOOK_ENABLED", False):
        webhook_secret = social_cfg("TIKTOK_CLIENT_SECRET")
    if not webhook_secret:
        raise SocialAPIError(
            status_code=503,
            code="webhook_not_configured",
            message="Chưa cấu hình TIKTOK_WEBHOOK_SECRET để xác thực chữ ký Webhook TikTok.",
            retryable=False,
            platform="tiktok",
        )

    header_val = str(signature_header or "").strip()
    if not header_val:
        raise SocialAPIError(
            status_code=401,
            code="invalid_webhook_signature",
            message="Thiếu header chữ ký TikTok-Signature.",
            retryable=False,
            platform="tiktok",
        )

    ts_raw: str | None = None
    sig_hex: str | None = None
    for part in header_val.split(","):
        k, sep, v = part.strip().partition("=")
        if not sep:
            continue
        if k.strip() == "t":
            ts_raw = v.strip()
        elif k.strip() == "s":
            sig_hex = v.strip().lower()

    if not ts_raw or not ts_raw.isdigit() or not sig_hex or len(sig_hex) != 64:
        raise SocialAPIError(
            status_code=401,
            code="invalid_webhook_signature",
            message="Định dạng chữ ký TikTok-Signature không hợp lệ.",
            retryable=False,
            platform="tiktok",
        )

    ts_int = int(ts_raw)
    curr_epoch = int(now_epoch if now_epoch is not None else time.time())
    if abs(curr_epoch - ts_int) > max(30, int(tolerance_seconds)):
        raise SocialAPIError(
            status_code=401,
            code="webhook_timestamp_expired",
            message="Dấu thời gian của TikTok Webhook nằm ngoài cửa sổ chống phát lại (replay window).",
            retryable=False,
            platform="tiktok",
        )

    signed_payload = ts_raw.encode("ascii") + b"." + raw_body
    expected_hex = hmac.new(
        webhook_secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest().lower()

    if not hmac.compare_digest(expected_hex, sig_hex):
        raise SocialAPIError(
            status_code=401,
            code="invalid_webhook_signature",
            message="Chữ ký HMAC-SHA256 của TikTok Webhook không hợp lệ.",
            retryable=False,
            platform="tiktok",
        )


class TikTokProvider:
    platform = "tiktok"
    uses_pkce = True

    def _credentials(self) -> tuple[str, str]:
        return social_cfg("TIKTOK_CLIENT_KEY"), social_cfg("TIKTOK_CLIENT_SECRET")

    def _require_credentials(self) -> tuple[str, str]:
        client_key, client_secret = self._credentials()
        if not client_key or not client_secret:
            raise SocialAPIError(
                status_code=503,
                code="provider_not_configured",
                message="Chưa cấu hình TIKTOK_CLIENT_KEY và TIKTOK_CLIENT_SECRET cho TikTok.",
                retryable=False,
                platform=self.platform,
            )
        return client_key, client_secret

    def _check_tiktok_token_error(self, status_code: int, err_code: str) -> None:
        if status_code == 401 or err_code in TIKTOK_TOKEN_ERROR_CODES:
            raise SocialAPIError(
                status_code=401,
                code="tiktok_access_token_invalid",
                message="Access token TikTok đã hết hạn hoặc không hợp lệ.",
                retryable=True,
                platform=self.platform,
            )

    def _requested_scopes(self) -> tuple[str, ...]:
        raw = social_cfg("TIKTOK_OAUTH_SCOPES")
        if not raw:
            return TIKTOK_DEFAULT_SCOPES
        allowed = {
            "user.info.basic",
            "user.info.profile",
            "user.info.stats",
            "video.publish",
            "video.upload",
            "video.list",
            "video.manage",
        }
        parsed = [item.strip() for item in raw.split(",") if item.strip() in allowed]
        return tuple(dict.fromkeys(["user.info.basic", *parsed]))

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        client_key, client_secret = self._credentials()
        configured = bool(client_key and client_secret)
        audit_approved = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        verified_prefixes = get_verified_tiktok_prefixes()
        scopes = tuple(account.granted_scopes) if account else ()

        # Treat video.publish, video.upload, video.list, and video.manage strictly as independent capabilities.
        if account is None:
            req_scopes = self._requested_scopes()
            has_publish = configured and "video.publish" in req_scopes
            has_upload = configured and "video.upload" in req_scopes
            has_list = configured and "video.list" in req_scopes
            has_manage = configured and "video.manage" in req_scopes
        else:
            has_publish = configured and "video.publish" in scopes
            has_upload = configured and "video.upload" in scopes
            has_list = configured and "video.list" in scopes
            has_manage = configured and "video.manage" in scopes

        can_photo = bool((has_publish or has_upload) and verified_prefixes)
        can_video = bool(has_publish)

        warnings: list[str] = []
        if not configured:
            warnings.append("Thiếu cấu hình TIKTOK_CLIENT_KEY hoặc TIKTOK_CLIENT_SECRET.")
        if not audit_approved:
            warnings.append(
                "Ứng dụng TikTok chưa qua audit (TIKTOK_APP_AUDIT_APPROVED=false): đăng trực tiếp (DIRECT_POST) chỉ cho phép chế độ riêng tư SELF_ONLY hoặc dùng MEDIA_UPLOAD gửi bản nháp vào hộp thư."
            )
        if not verified_prefixes:
            warnings.append(
                "Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES HTTPS đã xác minh trong TikTok Developer Portal; bài PHOTO (PULL_FROM_URL) chưa khả dụng, nhưng bài VIDEO vẫn đăng trực tiếp qua FILE_UPLOAD."
            )

        return CapabilitySet(
            platform=self.platform,
            configured=configured,
            oauth_supported=True,
            manual_share_only=False,
            password_login_supported=False,
            can_publish_text=False,
            can_publish_image=can_photo,
            can_publish_video=can_video,
            can_upload_draft=bool(has_upload),
            can_poll_status=bool(has_publish or has_upload),
            can_list_posts=has_list,
            can_edit_post=has_manage,
            can_delete_post=has_manage,
            delete_mode="api" if has_manage else "unsupported",
            audit_approved=audit_approved,
            verified_media_prefixes=verified_prefixes,
            required_scopes=self._requested_scopes(),
            granted_scopes=scopes,
            warnings=tuple(warnings),
            notes=(
                "TikTok tách riêng quyền video.publish, video.upload, video.list và video.manage.",
                "Khởi tạo publish chỉ trả publish_id; bắt buộc poll /v2/post/publish/status/fetch/ hoặc nhận Webhook ký số tới khi hoàn tất. Bản nháp MEDIA_UPLOAD vào hộp thư có trạng thái riêng queued_in_inbox, không gộp giả thành published.",
            ),
        )

    def authorization_url(self, state: str, redirect_uri: str, *, code_challenge: str | None = None) -> str:
        client_key, _ = self._require_credentials()
        if not code_challenge:
            raise SocialAPIError(
                status_code=500,
                code="pkce_required",
                message="TikTok Login Kit v2 bắt buộc PKCE code_challenge (S256).",
                platform=self.platform,
            )
        query = {
            "client_key": client_key,
            "response_type": "code",
            "scope": ",".join(self._requested_scopes()),
            "redirect_uri": redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{TIKTOK_AUTHORIZE_URL}?{urllib.parse.urlencode(query)}"

    def _parse_token_response(
        self,
        data: dict[str, Any],
        status_code: int,
        *,
        is_refresh: bool = False,
    ) -> TokenResult:
        if status_code == 429 or status_code >= 500:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_oauth_unavailable",
                message="Máy chủ TikTok OAuth tạm thời quá tải hoặc gián đoạn.",
                retryable=True,
                platform=self.platform,
            )

        token_source = data
        if not token_source.get("access_token") and isinstance(data.get("data"), dict):
            token_source = data["data"]

        access_token = str(token_source.get("access_token") or "").strip()
        if status_code >= 400 or not access_token or data.get("error"):
            err_msg = redact_sensitive_text(
                data.get("error_description")
                or token_source.get("description")
                or data.get("error")
                or "TikTok OAuth không cấp được access token.",
                180,
            )
            if is_refresh:
                raise SocialAPIError(
                    status_code=401,
                    code="reauthorization_required",
                    message=f"Refresh token TikTok đã hết hạn hoặc bị thu hồi ({err_msg}); cần kết nối lại OAuth.",
                    retryable=False,
                    platform=self.platform,
                )
            raise SocialAPIError(
                status_code=502,
                code="tiktok_oauth_failed",
                message=err_msg,
                retryable=False,
                platform=self.platform,
            )
        refresh_token = str(token_source.get("refresh_token") or "").strip()
        open_id = str(token_source.get("open_id") or "").strip()
        raw_scope = str(token_source.get("scope") or "").strip()
        scopes = tuple(s.strip() for s in raw_scope.split(",") if s.strip())
        now = utc_now()
        try:
            expires_in = max(60, int(token_source.get("expires_in") or 86400))
        except (TypeError, ValueError):
            expires_in = 86400
        try:
            refresh_expires_in = max(3600, int(token_source.get("refresh_expires_in") or 31536000))
        except (TypeError, ValueError):
            refresh_expires_in = 31536000

        return TokenResult(
            access_token=SecretStr(access_token),
            refresh_token=SecretStr(refresh_token) if refresh_token else None,
            access_token_expires_at=now + timedelta(seconds=expires_in),
            refresh_token_expires_at=(now + timedelta(seconds=refresh_expires_in)) if refresh_token else None,
            granted_scopes=scopes,
            metadata={"open_id": open_id} if open_id else {},
        )

    def exchange_code(self, code: str, redirect_uri: str, *, code_verifier: str | None = None) -> TokenResult:
        client_key, client_secret = self._require_credentials()
        if not code_verifier:
            raise SocialAPIError(
                status_code=400,
                code="pkce_verifier_missing",
                message="Thiếu PKCE code_verifier khi đổi mã TikTok OAuth.",
                platform=self.platform,
            )
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/oauth/token/",
            method="POST",
            form_body={
                "client_key": client_key,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            },
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        return self._parse_token_response(resp.data, resp.status_code, is_refresh=False)

    def refresh_token(self, account: SocialAccount) -> TokenResult:
        client_key, client_secret = self._require_credentials()
        if account.refresh_token is None:
            raise SocialAPIError(
                status_code=409,
                code="refresh_token_missing",
                message="Tài khoản TikTok không có refresh token; cần kết nối lại OAuth.",
                platform=self.platform,
            )
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/oauth/token/",
            method="POST",
            form_body={
                "client_key": client_key,
                "client_secret": client_secret,
                "grant_type": "refresh_token",
                "refresh_token": account.refresh_token.get_secret_value(),
            },
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        return self._parse_token_response(resp.data, resp.status_code, is_refresh=True)

    def query_creator_info(self, token: SecretStr) -> dict[str, Any]:
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/post/creator_info/query/",
            method="POST",
            headers={"Authorization": f"Bearer {token.get_secret_value()}"},
            json_body={},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        if resp.status_code == 429 or resp.status_code >= 500 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_creator_info_unavailable",
                message="TikTok tạm thời quá tải khi truy vấn thông tin quyền đăng của creator.",
                retryable=True,
                platform=self.platform,
            )
        if resp.status_code >= 400 or err_code != "ok":
            raise SocialAPIError(
                status_code=409 if resp.status_code < 500 else 502,
                code=f"tiktok_{err_code}",
                message=redact_sensitive_text(
                    err_obj.get("message") or "TikTok từ chối truy vấn thông tin creator_info.",
                    220,
                ),
                retryable=False,
                platform=self.platform,
            )

        raw = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        privacy_opts = raw.get("privacy_level_options")
        clean_priv = (
            [str(p).strip().upper() for p in privacy_opts if isinstance(p, str) and str(p).strip()]
            if isinstance(privacy_opts, list)
            else []
        )
        max_dur: int | None = None
        if raw.get("max_video_post_duration_sec") is not None:
            try:
                max_dur = max(1, int(raw["max_video_post_duration_sec"]))
            except (TypeError, ValueError):
                max_dur = None

        return {
            "creator_username": str(raw.get("creator_username") or "").strip()[:120] or None,
            "creator_nickname": str(raw.get("creator_nickname") or "").strip()[:120] or None,
            "creator_avatar_url": str(raw.get("creator_avatar_url") or "").strip()[:500] or None,
            "privacy_level_options": clean_priv,
            "comment_disabled": bool(raw.get("comment_disabled", False)),
            "duet_disabled": bool(raw.get("duet_disabled", False)),
            "stitch_disabled": bool(raw.get("stitch_disabled", False)),
            "max_video_post_duration_sec": max_dur,
        }

    def get_account(self, token: SecretStr) -> AccountInfo:
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/user/info/?fields=open_id,display_name",
            method="GET",
            headers={"Authorization": f"Bearer {token.get_secret_value()}"},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        user = data.get("user") if isinstance(data.get("user"), dict) else {}
        open_id = str(user.get("open_id") or "").strip()
        if resp.status_code >= 400 or err_code != "ok" or not open_id:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_user_lookup_failed",
                message="Không đọc được thông tin tài khoản TikTok sau khi xác thực.",
                retryable=resp.status_code == 429 or resp.status_code >= 500,
                platform=self.platform,
            )
        display_name = str(user.get("display_name") or f"TikTok {open_id[:10]}").strip()[:255]
        return AccountInfo(
            platform=self.platform,
            external_account_id=open_id,
            display_name=display_name,
        )

    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]:
        acct = self.get_account(token_result.access_token)
        creator_meta: dict[str, Any] = {}
        if "video.publish" in token_result.granted_scopes:
            try:
                cinfo = self.query_creator_info(token_result.access_token)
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
                        creator_meta[key] = cinfo[key]
            except SocialAPIError:
                pass

        temp_acc = SocialAccount(
            id=0,
            platform=self.platform,
            external_account_id=acct.external_account_id,
            display_name=acct.display_name,
            granted_scopes=token_result.granted_scopes,
        )
        return [
            AccountInfo(
                platform=self.platform,
                external_account_id=acct.external_account_id,
                display_name=acct.display_name,
                granted_scopes=token_result.granted_scopes,
                capabilities=self.capabilities(temp_acc),
                metadata=creator_meta,
            )
        ]

    def revoke_token(self, account: SocialAccount) -> ActionResult:
        client_key, client_secret = self._credentials()
        if not client_key or not client_secret or account.access_token is None:
            return ActionResult(status="unsupported", code="local_wipe_only", message="Đã xóa token TikTok cục bộ.")
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/oauth/revoke/",
            method="POST",
            form_body={
                "client_key": client_key,
                "client_secret": client_secret,
                "token": account.access_token.get_secret_value(),
            },
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code < 400:
            return ActionResult(status="succeeded", code="revoked", message="Đã thu hồi token TikTok.")
        return ActionResult(
            status="failed",
            code="remote_revoke_failed",
            message="Không thu hồi được token trực tiếp trên TikTok; đã xóa token cục bộ.",
            retryable=False,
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
        allowed_keys = {
            "post_mode",
            "media_type",
            "privacy_level",
            "title",
            "caption",
            "description",
            "music_sound_id",
            "reshape_image_mode",
            "reshape_video_mode",
            "disable_comment",
            "disable_duet",
            "disable_stitch",
            "auto_add_music",
            "photo_cover_index",
            "video_cover_timestamp_ms",
            "brand_content_toggle",
            "brand_organic_toggle",
            "is_aigc",
            "media_urls",
            "media",
        }
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise SocialAPIError(
                status_code=422,
                code="invalid_platform_payload",
                message=f"Cấu hình TikTok chứa trường không hợp lệ: {', '.join(sorted(unknown)[:5])}.",
                platform=self.platform,
            )

        post_mode = str(payload.get("post_mode") or "DIRECT_POST").strip().upper()
        if post_mode not in {"DIRECT_POST", "MEDIA_UPLOAD"}:
            raise SocialAPIError(
                status_code=422,
                code="invalid_tiktok_post_mode",
                message="Trường post_mode của TikTok chỉ hỗ trợ DIRECT_POST hoặc MEDIA_UPLOAD.",
                platform=self.platform,
            )

        if account is not None and account.granted_scopes:
            if post_mode == "DIRECT_POST" and "video.publish" not in account.granted_scopes:
                raise SocialAPIError(
                    status_code=409,
                    code="permission_missing",
                    message="Tài khoản TikTok chưa được cấp quyền video.publish cho chế độ đăng trực tiếp.",
                    platform=self.platform,
                )
            if post_mode == "MEDIA_UPLOAD" and "video.upload" not in account.granted_scopes:
                raise SocialAPIError(
                    status_code=409,
                    code="permission_missing",
                    message="Tài khoản TikTok chưa được cấp quyền video.upload cho chế độ gửi bản nháp.",
                    platform=self.platform,
                )

        effective_media = media if media else (payload["media"] if isinstance(payload.get("media"), list) else [])
        video_items = [
            m
            for m in effective_media
            if isinstance(m, dict)
            and (
                m.get("media_kind") == "video"
                or Path(str(m.get("filename") or "")).suffix.lower() in TIKTOK_VIDEO_EXTENSIONS
            )
        ]
        photo_items = [
            m
            for m in effective_media
            if isinstance(m, dict)
            and m.get("role") != "video_cover"
            and m not in video_items
            and (
                m.get("media_kind") == "image"
                or Path(str(m.get("filename") or "")).suffix.lower() in (TIKTOK_PHOTO_EXTENSIONS | {".png"})
            )
        ]

        if video_items and (photo_items or payload.get("media_urls")):
            raise SocialAPIError(
                status_code=422,
                code="tiktok_mixed_media_unsupported",
                message="TikTok không hỗ trợ đăng chung video và hình ảnh trong cùng một bài; hãy chọn chỉ 1 video hoặc từ 1–35 ảnh.",
                platform=self.platform,
            )
        if len(video_items) > 1:
            raise SocialAPIError(
                status_code=422,
                code="tiktok_multiple_videos_unsupported",
                message="Mỗi bài đăng TikTok chỉ hỗ trợ tối đa 1 tệp video.",
                platform=self.platform,
            )
        if len(photo_items) > 35:
            raise SocialAPIError(
                status_code=422,
                code="tiktok_too_many_photos",
                message="TikTok PHOTO chỉ hỗ trợ tối đa 35 ảnh trong một bài.",
                platform=self.platform,
            )

        cleaned: dict[str, Any] = {"post_mode": post_mode}

        raw_media_type = payload.get("media_type")
        inferred_type: str | None = None
        if raw_media_type is not None:
            inferred_type = str(raw_media_type).strip().upper()
            if inferred_type not in {"VIDEO", "PHOTO"}:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_tiktok_media_type",
                    message="Trường media_type của TikTok chỉ hỗ trợ VIDEO hoặc PHOTO.",
                    platform=self.platform,
                )
            if inferred_type == "VIDEO" and (photo_items or payload.get("media_urls")):
                raise SocialAPIError(
                    status_code=422,
                    code="tiktok_media_type_mismatch",
                    message="media_type=VIDEO nhưng bài viết đang đính kèm hình ảnh.",
                    platform=self.platform,
                )
            if inferred_type == "PHOTO" and video_items:
                raise SocialAPIError(
                    status_code=422,
                    code="tiktok_media_type_mismatch",
                    message="media_type=PHOTO nhưng bài viết đang đính kèm tệp video.",
                    platform=self.platform,
                )
            cleaned["media_type"] = inferred_type
        elif video_items:
            inferred_type = "VIDEO"
            cleaned["media_type"] = "VIDEO"
        elif photo_items or payload.get("media_urls"):
            inferred_type = "PHOTO"
            cleaned["media_type"] = "PHOTO"

        privacy = payload.get("privacy_level")
        priv_val: str | None = None
        if privacy is not None:
            priv_val = str(privacy).strip().upper()
            if priv_val not in TIKTOK_PRIVACY_LEVELS:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_tiktok_privacy",
                    message="Giá trị privacy_level của TikTok không hợp lệ.",
                    platform=self.platform,
                )
            if (
                post_mode == "DIRECT_POST"
                and priv_val != "SELF_ONLY"
                and not env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="tiktok_unaudited_public_blocked",
                    message="Ứng dụng TikTok chưa qua audit (TIKTOK_APP_AUDIT_APPROVED=false); đăng trực tiếp chỉ cho phép chế độ riêng tư SELF_ONLY hoặc chuyển sang gửi bản nháp MEDIA_UPLOAD.",
                    retryable=False,
                    platform=self.platform,
                )
            if account is not None and isinstance(account.capabilities, dict):
                stored_opts = account.capabilities.get("privacy_level_options")
                if isinstance(stored_opts, list) and stored_opts and priv_val not in stored_opts:
                    raise SocialAPIError(
                        status_code=409,
                        code="tiktok_privacy_disallowed_for_creator",
                        message="Chế độ hiển thị đã chọn không nằm trong privacy_level_options của tài khoản TikTok này.",
                        retryable=False,
                        platform=self.platform,
                    )
            cleaned["privacy_level"] = priv_val

        verified_prefixes = get_verified_tiktok_prefixes()

        if inferred_type == "VIDEO" and video_items:
            vid_item = video_items[0]
            v_ext = Path(str(vid_item.get("filename") or "")).suffix.lower()
            if v_ext not in TIKTOK_VIDEO_EXTENSIONS:
                raise SocialAPIError(
                    status_code=422,
                    code="tiktok_invalid_video_format",
                    message="TikTok VIDEO chỉ hỗ trợ định dạng .mp4, .webm hoặc .mov.",
                    platform=self.platform,
                )
            # Note: TikTok VIDEO streams directly via FILE_UPLOAD without requiring TIKTOK_VERIFIED_MEDIA_PREFIXES.

        req_img_reshape = str(payload.get("reshape_image_mode") or "keep").strip()
        photo_count = len(photo_items)
        if inferred_type == "PHOTO":
            for item in photo_items:
                ext = Path(str(item.get("filename") or "")).suffix.lower()
                if ext not in (TIKTOK_PHOTO_EXTENSIONS | {".png"}):
                    raise SocialAPIError(
                        status_code=422,
                        code="tiktok_invalid_photo_format",
                        message="TikTok PHOTO chỉ hỗ trợ ảnh định dạng .jpg/.jpeg, .webp (hoặc .png nội bộ để tự chuyển sang .jpg).",
                        platform=self.platform,
                    )

            raw_urls = payload.get("media_urls")
            if raw_urls is not None:
                if not isinstance(raw_urls, list) or not raw_urls or len(raw_urls) > 35:
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_media_urls",
                        message="Danh sách media_urls cho TikTok PHOTO phải từ 1 đến 35 URL.",
                        platform=self.platform,
                    )
                validated_urls: list[str] = []
                for raw_u in raw_urls:
                    u_str = str(raw_u or "").strip()
                    if not is_public_https_url(u_str):
                        raise SocialAPIError(
                            status_code=422,
                            code="tiktok_unverified_media_domain",
                            message="TikTok PHOTO không chấp nhận URL nội bộ, localhost hoặc không phải HTTPS.",
                            platform=self.platform,
                        )
                    if not _url_matches_verified_prefix(u_str, verified_prefixes):
                        raise SocialAPIError(
                            status_code=409,
                            code="tiktok_unverified_media_domain",
                            message="URL ảnh TikTok không thuộc domain/prefix HTTPS đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                            platform=self.platform,
                        )
                    url_ext = Path(urllib.parse.urlsplit(u_str).path).suffix.lower()
                    if url_ext not in TIKTOK_PHOTO_EXTENSIONS:
                        raise SocialAPIError(
                            status_code=422,
                            code="tiktok_invalid_photo_format",
                            message="URL ảnh TikTok PHOTO phải có định dạng .jpg/.jpeg hoặc .webp.",
                            platform=self.platform,
                        )
                    validated_urls.append(u_str)
                cleaned["media_urls"] = validated_urls
                photo_count = len(validated_urls)
            elif photo_items and account is not None:
                if not verified_prefixes:
                    raise SocialAPIError(
                        status_code=409,
                        code="tiktok_unverified_media_domain",
                        message="Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES đã xác minh cho ảnh TikTok PHOTO.",
                        platform=self.platform,
                    )
                for item in photo_items:
                    item_ext = Path(str(item["filename"])).suffix.lower()
                    will_write_social_jpg = item_ext == ".png" or req_img_reshape != "keep"
                    check_bucket = "social" if will_write_social_jpg else str(item["bucket"])
                    check_name = "ttimg_converted.jpg" if will_write_social_jpg else str(item["filename"])
                    candidate_url = build_public_media_url(check_bucket, check_name, platform=self.platform)
                    if not _url_matches_verified_prefix(candidate_url, verified_prefixes):
                        raise SocialAPIError(
                            status_code=409,
                            code="tiktok_unverified_media_domain",
                            message="SOCIAL_MEDIA_PUBLIC_BASE_URL chưa khớp với prefix đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                            platform=self.platform,
                        )

        for str_key, limit in (("title", 90), ("caption", 2200), ("description", 4000)):
            if str_key in payload and payload[str_key] is not None:
                if not isinstance(payload[str_key], str) or len(payload[str_key].strip()) > limit:
                    raise SocialAPIError(
                        status_code=422,
                        code=f"invalid_{str_key}",
                        message=f"Trường {str_key} của TikTok vượt giới hạn {limit} ký tự.",
                        platform=self.platform,
                    )
                cleaned[str_key] = payload[str_key].strip()

        if "music_sound_id" in payload and payload["music_sound_id"] is not None:
            if not isinstance(payload["music_sound_id"], str):
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_music_sound_id",
                    message="Trường music_sound_id của TikTok phải là chuỗi văn bản.",
                    platform=self.platform,
                )
            clean_music_id = payload["music_sound_id"].strip()
            if len(clean_music_id) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in clean_music_id):
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_music_sound_id",
                    message="Trường music_sound_id của TikTok không hợp lệ (tối đa 128 ký tự).",
                    platform=self.platform,
                )
            if clean_music_id:
                cleaned["music_sound_id"] = clean_music_id

        if "reshape_image_mode" in payload and payload["reshape_image_mode"] is not None:
            if not isinstance(payload["reshape_image_mode"], str) or payload["reshape_image_mode"].strip() not in TIKTOK_IMAGE_RESHAPE_MODES:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_reshape_image_mode",
                    message="Trường reshape_image_mode của TikTok không hợp lệ.",
                    platform=self.platform,
                )
            cleaned["reshape_image_mode"] = payload["reshape_image_mode"].strip()

        if "reshape_video_mode" in payload and payload["reshape_video_mode"] is not None:
            if not isinstance(payload["reshape_video_mode"], str) or payload["reshape_video_mode"].strip() not in TIKTOK_VIDEO_RESHAPE_MODES:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_reshape_video_mode",
                    message="Trường reshape_video_mode của TikTok không hợp lệ.",
                    platform=self.platform,
                )
            cleaned["reshape_video_mode"] = payload["reshape_video_mode"].strip()

        for bool_key in (
            "disable_comment",
            "disable_duet",
            "disable_stitch",
            "auto_add_music",
            "brand_content_toggle",
            "brand_organic_toggle",
            "is_aigc",
        ):
            if bool_key in payload and payload[bool_key] is not None:
                if not isinstance(payload[bool_key], bool):
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_boolean_option",
                        message=f"Trường {bool_key} của TikTok phải là kiểu boolean.",
                        platform=self.platform,
                    )
                cleaned[bool_key] = payload[bool_key]

        if cleaned.get("brand_content_toggle") is True and priv_val == "SELF_ONLY":
            raise SocialAPIError(
                status_code=422,
                code="tiktok_branded_content_cannot_be_private",
                message="TikTok không cho phép bật nội dung thương hiệu trả phí (brand_content_toggle=true) ở chế độ riêng tư SELF_ONLY.",
                platform=self.platform,
            )

        if "photo_cover_index" in payload and payload["photo_cover_index"] is not None:
            idx = payload["photo_cover_index"]
            if isinstance(idx, bool) or not isinstance(idx, int) or not (0 <= idx <= 34):
                raise SocialAPIError(422, "invalid_photo_cover_index", "photo_cover_index không hợp lệ.", platform=self.platform)
            if photo_count > 0 and idx >= photo_count:
                raise SocialAPIError(
                    422,
                    "invalid_photo_cover_index",
                    f"photo_cover_index ({idx}) vượt quá số lượng ảnh đính kèm ({photo_count}).",
                    platform=self.platform,
                )
            cleaned["photo_cover_index"] = idx

        if "video_cover_timestamp_ms" in payload and payload["video_cover_timestamp_ms"] is not None:
            ts_ms = payload["video_cover_timestamp_ms"]
            if isinstance(ts_ms, bool) or not isinstance(ts_ms, int) or ts_ms < 0 or ts_ms > 3_600_000:
                raise SocialAPIError(
                    422,
                    "invalid_video_cover_timestamp_ms",
                    "video_cover_timestamp_ms phải là số nguyên không âm (0..3600000 ms).",
                    platform=self.platform,
                )
            cleaned["video_cover_timestamp_ms"] = ts_ms

        if "media" in payload and payload["media"] is not None:
            raw_tt_media = payload["media"]
            if not isinstance(raw_tt_media, list) or len(raw_tt_media) > 35:
                raise SocialAPIError(422, "invalid_media", "Danh sách media riêng của TikTok tối đa 35 mục.", platform=self.platform)
            norm_tt_media: list[dict[str, Any]] = []
            for entry in raw_tt_media:
                if not isinstance(entry, dict) or not entry.get("bucket") or not entry.get("filename"):
                    raise SocialAPIError(422, "invalid_media_item", "Mục media TikTok không hợp lệ.", platform=self.platform)
                norm_item: dict[str, Any] = {
                    "bucket": str(entry["bucket"]).strip(),
                    "filename": str(entry["filename"]).strip(),
                }
                if isinstance(entry.get("media_kind"), str) and entry["media_kind"] in {"image", "video"}:
                    norm_item["media_kind"] = entry["media_kind"]
                if isinstance(entry.get("role"), str) and entry["role"] == "video_cover":
                    norm_item["role"] = "video_cover"
                norm_tt_media.append(norm_item)
            cleaned["media"] = norm_tt_media

        return cleaned

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)

        opts = payload.platform_options or {}
        post_mode = str(opts.get("post_mode") or "DIRECT_POST").upper()
        privacy = str(opts.get("privacy_level") or "").upper()
        audit_approved = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        verified_prefixes = get_verified_tiktok_prefixes()

        creator_info: dict[str, Any] = {}
        if post_mode == "DIRECT_POST":
            if "video.publish" not in account.granted_scopes:
                raise SocialAPIError(409, "permission_missing", "Thiếu quyền video.publish trên TikTok.", platform=self.platform)
            if not privacy or privacy not in TIKTOK_PRIVACY_LEVELS:
                raise SocialAPIError(422, "privacy_required", "Đăng trực tiếp lên TikTok bắt buộc chọn privacy_level.", platform=self.platform)
            if privacy != "SELF_ONLY" and not audit_approved:
                raise SocialAPIError(
                    409,
                    "tiktok_unaudited_public_blocked",
                    "Ứng dụng TikTok chưa qua audit; đăng trực tiếp chỉ được phép ở chế độ riêng tư SELF_ONLY.",
                    platform=self.platform,
                )
            if opts.get("brand_content_toggle") is True and privacy == "SELF_ONLY":
                raise SocialAPIError(
                    422,
                    "tiktok_branded_content_cannot_be_private",
                    "TikTok không cho phép bật brand_content_toggle=true ở chế độ riêng tư SELF_ONLY.",
                    platform=self.platform,
                )
            creator_info = self.query_creator_info(account.access_token)
            allowed_priv = creator_info.get("privacy_level_options")
            if isinstance(allowed_priv, list) and allowed_priv and privacy not in allowed_priv:
                raise SocialAPIError(
                    409,
                    "tiktok_privacy_disallowed_for_creator",
                    "Chế độ hiển thị đã chọn không khả dụng cho tài khoản TikTok này.",
                    platform=self.platform,
                )
        else:
            if "video.upload" not in account.granted_scopes:
                raise SocialAPIError(409, "permission_missing", "Thiếu quyền video.upload trên TikTok.", platform=self.platform)

        videos = [m for m in payload.media if m.media_kind == "video"]
        photos = [m for m in payload.media if m.media_kind == "image" and m.role != "video_cover"]

        if videos and (photos or opts.get("media_urls")):
            raise SocialAPIError(
                422,
                "tiktok_mixed_media_unsupported",
                "TikTok không hỗ trợ đăng chung video và hình ảnh trong cùng một bài.",
                platform=self.platform,
            )
        if len(videos) > 1:
            raise SocialAPIError(
                422,
                "tiktok_multiple_videos_unsupported",
                "Mỗi bài đăng TikTok chỉ hỗ trợ tối đa 1 tệp video.",
                platform=self.platform,
            )

        caption = str(opts.get("caption") or payload.body_text or "").strip()[:2200]
        music_sound_id = str(opts.get("music_sound_id") or "").strip()[:128]
        auth_headers = {"Authorization": f"Bearer {account.access_token.get_secret_value()}"}

        eff_disable_comment = bool(opts.get("disable_comment", False)) or bool(creator_info.get("comment_disabled", False))
        eff_disable_duet = bool(opts.get("disable_duet", False)) or bool(creator_info.get("duet_disabled", False))
        eff_disable_stitch = bool(opts.get("disable_stitch", False)) or bool(creator_info.get("stitch_disabled", False))

        if videos:
            vid = videos[0]
            v_ext = Path(vid.filename).suffix.lower()
            if v_ext not in TIKTOK_VIDEO_EXTENSIONS:
                raise SocialAPIError(
                    422,
                    "tiktok_invalid_video_format",
                    "TikTok VIDEO chỉ hỗ trợ định dạng .mp4, .webm hoặc .mov.",
                    platform=self.platform,
                )

            local_video_path = Path(vid.local_path) if vid.local_path else None
            use_file_upload = bool(
                local_video_path is not None
                and local_video_path.is_file()
                and not local_video_path.is_symlink()
            )

            if use_file_upload and local_video_path is not None:
                video_size = int(os.path.getsize(local_video_path))
                chunk_size, total_chunk_count, chunk_ranges = compute_tiktok_video_chunks(video_size)
                source_info: dict[str, Any] = {
                    "source": "FILE_UPLOAD",
                    "video_size": video_size,
                    "chunk_size": chunk_size,
                    "total_chunk_count": total_chunk_count,
                }
            else:
                vid_url = vid.public_url or build_public_media_url(vid.bucket, vid.filename, platform=self.platform)
                if not _url_matches_verified_prefix(vid_url, verified_prefixes):
                    raise SocialAPIError(
                        409,
                        "tiktok_unverified_media_domain",
                        "URL video không thuộc domain HTTPS đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                        platform=self.platform,
                    )
                chunk_ranges = []
                video_size = 0
                source_info = {"source": "PULL_FROM_URL", "video_url": vid_url}

            if post_mode == "DIRECT_POST":
                endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/video/init/"
                video_post_info: dict[str, Any] = {
                    "title": caption,
                    "privacy_level": privacy,
                    "disable_comment": eff_disable_comment,
                    "disable_duet": eff_disable_duet,
                    "disable_stitch": eff_disable_stitch,
                }
                if opts.get("video_cover_timestamp_ms") is not None:
                    video_post_info["video_cover_timestamp_ms"] = int(opts["video_cover_timestamp_ms"])
                for flag_key in ("brand_content_toggle", "brand_organic_toggle", "is_aigc"):
                    if opts.get(flag_key) is not None:
                        video_post_info[flag_key] = bool(opts[flag_key])
                if music_sound_id:
                    video_post_info["music_sound_id"] = music_sound_id
                body: dict[str, Any] = {
                    "post_info": video_post_info,
                    "source_info": source_info,
                }
            else:
                endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/inbox/video/init/"
                body = {"source_info": source_info}

            resp = safe_provider_json_request(
                endpoint,
                method="POST",
                headers=auth_headers,
                json_body=body,
                allowed_hosts=TIKTOK_ALLOWED_HOSTS,
                platform=self.platform,
            )
            err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
            err_code = str(err_obj.get("code") or "ok").strip()
            self._check_tiktok_token_error(resp.status_code, err_code)

            data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
            publish_id = str(data.get("publish_id") or "").strip()

            if resp.status_code >= 400 or err_code != "ok" or not publish_id:
                retryable = resp.status_code in {429, 500, 502, 503, 504} or err_code in TIKTOK_TRANSIENT_ERROR_CODES
                return PublishResult(
                    status="failed",
                    retryable=retryable,
                    retry_after_seconds=resp.retry_after_seconds,
                    error_code=f"tiktok_{err_code}",
                    error_message=redact_sensitive_text(err_obj.get("message") or "TikTok từ chối khởi tạo lệnh đăng video.", 220),
                )

            if use_file_upload and local_video_path is not None:
                upload_url = str(data.get("upload_url") or "").strip()
                if not upload_url:
                    return PublishResult(
                        status="failed",
                        retryable=False,
                        error_code="tiktok_missing_upload_url",
                        error_message="TikTok không trả về upload_url cho chế độ tải tệp trực tiếp (FILE_UPLOAD).",
                    )
                ext_mime_map = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
                vid_mime = (
                    vid.mime_type.strip()
                    if (isinstance(vid.mime_type, str) and vid.mime_type.strip().startswith("video/"))
                    else ext_mime_map.get(v_ext, "video/mp4")
                )
                for slice_start, slice_len in chunk_ranges:
                    put_resp = safe_provider_chunk_put_request(
                        upload_url,
                        file_path=str(local_video_path),
                        slice_start=slice_start,
                        slice_length=slice_len,
                        total_size=video_size,
                        content_type=vid_mime,
                        allowed_host_suffixes=TIKTOK_UPLOAD_HOST_SUFFIXES,
                        platform=self.platform,
                    )
                    if put_resp.status_code not in {200, 201, 206}:
                        retryable_put = put_resp.status_code in {429, 500, 502, 503, 504}
                        return PublishResult(
                            status="failed",
                            retryable=retryable_put,
                            retry_after_seconds=put_resp.retry_after_seconds,
                            error_code=f"tiktok_upload_http_{put_resp.status_code}",
                            error_message=f"Tải chunk video lên máy chủ TikTok không thành công (HTTP {put_resp.status_code}).",
                        )
                if callable(payload.checkpoint_fn):
                    payload.checkpoint_fn(publish_id)

            return PublishResult(status="publishing", provider_publish_id=publish_id)

        elif photos or opts.get("media_urls"):
            photo_urls: list[str] = list(opts.get("media_urls") or [])
            if not photo_urls:
                for ph in photos[:35]:
                    ext = Path(ph.filename).suffix.lower()
                    if ext not in TIKTOK_PHOTO_EXTENSIONS:
                        raise SocialAPIError(
                            422,
                            "tiktok_invalid_photo_format",
                            "TikTok PHOTO chỉ hỗ trợ ảnh .jpg/.jpeg hoặc .webp.",
                            platform=self.platform,
                        )
                    photo_urls.append(ph.public_url or build_public_media_url(ph.bucket, ph.filename, platform=self.platform))
            for u_str in photo_urls:
                if not _url_matches_verified_prefix(u_str, verified_prefixes):
                    raise SocialAPIError(
                        409,
                        "tiktok_unverified_media_domain",
                        "URL ảnh TikTok không thuộc domain/prefix HTTPS đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                        platform=self.platform,
                    )
            cover_idx = int(opts.get("photo_cover_index", 0))
            if cover_idx < 0 or cover_idx >= len(photo_urls):
                cover_idx = 0

            raw_photo_desc = (
                opts["description"]
                if (isinstance(opts.get("description"), str) and opts["description"].strip())
                else (opts.get("caption") or payload.body_text or "")
            )
            photo_description = str(raw_photo_desc).strip()[:4000]
            photo_title = str(
                opts["title"] if (opts.get("title") is not None) else (payload.title or "")
            ).strip()[:90]

            endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/content/init/"
            post_info: dict[str, Any] = {
                "title": photo_title,
                "description": photo_description,
            }
            if post_mode == "DIRECT_POST":
                post_info["privacy_level"] = privacy
                post_info["disable_comment"] = eff_disable_comment
                post_info["auto_add_music"] = bool(opts.get("auto_add_music", True))
                if music_sound_id:
                    post_info["music_sound_id"] = music_sound_id
            elif opts.get("auto_add_music") is not None:
                post_info["auto_add_music"] = bool(opts["auto_add_music"])

            for flag_key in ("brand_content_toggle", "brand_organic_toggle", "is_aigc"):
                if opts.get(flag_key) is not None:
                    post_info[flag_key] = bool(opts[flag_key])

            body = {
                "post_info": post_info,
                "source_info": {
                    "source": "PULL_FROM_URL",
                    "photo_cover_index": cover_idx,
                    "photo_images": photo_urls,
                },
                "post_mode": post_mode,
                "media_type": "PHOTO",
            }
        else:
            raise SocialAPIError(
                422,
                "tiktok_media_required",
                "TikTok bắt buộc đính kèm video hoặc ảnh hợp lệ để đăng bài.",
                platform=self.platform,
            )

        resp = safe_provider_json_request(
            endpoint,
            method="POST",
            headers=auth_headers,
            json_body=body,
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        publish_id = str(data.get("publish_id") or "").strip()

        if resp.status_code >= 400 or err_code != "ok" or not publish_id:
            retryable = resp.status_code in {429, 500, 502, 503, 504} or err_code in TIKTOK_TRANSIENT_ERROR_CODES
            return PublishResult(
                status="failed",
                retryable=retryable,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"tiktok_{err_code}",
                error_message=redact_sensitive_text(err_obj.get("message") or "TikTok từ chối khởi tạo lệnh đăng bài.", 220),
            )

        # HTTP 200 on init is NEVER considered final published; must poll status/fetch or receive signed webhook!
        return PublishResult(status="publishing", provider_publish_id=publish_id)

    def get_post_detail(
        self,
        account: SocialAccount,
        post_id: str,
        *,
        tolerate_errors: bool = False,
    ) -> dict[str, Any]:
        clean_id = str(post_id or "").strip()
        if not clean_id:
            if tolerate_errors:
                return {}
            raise SocialAPIError(422, "invalid_post_id", "Mã bài đăng TikTok không hợp lệ.", platform=self.platform)
        if "video.list" not in account.granted_scopes:
            if tolerate_errors:
                return {}
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Tài khoản TikTok chưa được cấp quyền video.list để tra cứu chi tiết bài đăng từ xa.",
                retryable=False,
                platform=self.platform,
            )
        if account.access_token is None:
            if tolerate_errors:
                return {}
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)

        fields = "id,title,video_description,create_time,share_url,view_count,like_count,share_count"
        try:
            resp = safe_provider_json_request(
                f"{TIKTOK_API_BASE_URL}/v2/video/query/?fields={fields}",
                method="POST",
                headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
                json_body={"filters": {"video_ids": [clean_id]}},
                allowed_hosts=TIKTOK_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError:
            if tolerate_errors:
                return {}
            raise

        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        if not tolerate_errors:
            self._check_tiktok_token_error(resp.status_code, err_code)
            if resp.status_code == 429 or resp.status_code >= 500 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
                raise SocialAPIError(
                    status_code=502,
                    code="tiktok_provider_unavailable",
                    message="TikTok tạm thời quá tải khi truy vấn chi tiết video.",
                    retryable=True,
                    platform=self.platform,
                )
            if resp.status_code >= 400 or err_code != "ok":
                raise SocialAPIError(
                    status_code=502,
                    code=f"tiktok_{err_code}",
                    message=redact_sensitive_text(err_obj.get("message") or "Không đọc được chi tiết bài đăng TikTok.", 220),
                    retryable=False,
                    platform=self.platform,
                )
        elif resp.status_code >= 400 or err_code != "ok":
            return {}

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        videos = data.get("videos") if isinstance(data.get("videos"), list) else []
        match = next((v for v in videos if isinstance(v, dict) and str(v.get("id") or "") == clean_id), None)
        if match is None and videos and isinstance(videos[0], dict):
            match = videos[0]
        if not match:
            if tolerate_errors:
                return {}
            raise SocialAPIError(
                status_code=404,
                code="remote_post_not_found",
                message="Không tìm thấy bài đăng công khai tương ứng trên TikTok (bài có thể ở chế độ riêng tư SELF_ONLY hoặc đã bị xóa).",
                retryable=False,
                platform=self.platform,
            )

        share_url = str(match.get("share_url") or "").strip() or None
        return {
            "id": str(match.get("id") or clean_id),
            "title": redact_sensitive_text(match.get("title") or match.get("video_description") or "", 200) or None,
            "type": "video",
            "status": "published",
            "external_url": share_url,
            "create_date": match.get("create_time"),
            "total_view": int(match["view_count"]) if isinstance(match.get("view_count"), int) else None,
            "total_share": int(match["share_count"]) if isinstance(match.get("share_count"), int) else None,
        }

    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/post/publish/status/fetch/",
            method="POST",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            json_body={"publish_id": provider_id},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        status_text = str(data.get("status") or "").upper()

        if resp.status_code >= 500 or resp.status_code == 429 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        if err_code != "ok":
            return PublishResult(
                status="failed",
                provider_publish_id=provider_id,
                retryable=False,
                error_code=f"tiktok_{err_code}",
                error_message=redact_sensitive_text(err_obj.get("message") or "Không kiểm tra được trạng thái đăng TikTok.", 220),
            )

        if status_text == "PUBLISH_COMPLETE":
            post_ids = data.get("publicaly_available_post_id") or data.get("publicly_available_post_id") or []
            public_post_id = str(post_ids[0]).strip() if isinstance(post_ids, list) and post_ids and str(post_ids[0]).strip() else None
            ext_id = public_post_id or provider_id
            share_url: str | None = None
            if public_post_id and "video.list" in account.granted_scopes:
                detail = self.get_post_detail(account, public_post_id, tolerate_errors=True)
                if isinstance(detail.get("external_url"), str) and detail["external_url"].strip():
                    share_url = detail["external_url"].strip()
            return PublishResult(
                status="published",
                external_post_id=ext_id,
                external_url=share_url,
                provider_publish_id=provider_id,
            )
        if status_text == "SEND_TO_USER_INBOX":
            return PublishResult(
                status="queued_in_inbox",
                external_post_id=None,
                provider_publish_id=provider_id,
            )
        if status_text in TIKTOK_PROCESSING_STATUSES:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
            )
        fail_reason = redact_sensitive_text(data.get("fail_reason") or status_text or "publish_failed", 180)
        return PublishResult(
            status="failed",
            provider_publish_id=provider_id,
            retryable=False,
            error_code=f"tiktok_{fail_reason[:50].lower()}",
            error_message=f"TikTok báo đăng bài không thành công ({fail_reason}).",
        )

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        if "video.manage" not in account.granted_scopes:
            return ActionResult(
                status="unsupported",
                code="permission_missing",
                message="Ứng dụng TikTok chưa được cấp quyền video.manage để chỉnh sửa bài đăng.",
                retryable=False,
            )
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu access token TikTok.")

        opts = payload.platform_options or {}
        caption = str(opts.get("caption") or payload.body_text or "").strip()[:2200]
        edit_body: dict[str, Any] = {
            "video_id": post_id,
            "title": caption,
        }
        if opts.get("privacy_level") and str(opts["privacy_level"]).upper() in TIKTOK_PRIVACY_LEVELS:
            priv = str(opts["privacy_level"]).upper()
            if priv != "SELF_ONLY" and not env_bool("TIKTOK_APP_AUDIT_APPROVED", False):
                return ActionResult(
                    status="failed",
                    code="tiktok_unaudited_public_blocked",
                    message="Ứng dụng TikTok chưa qua audit; không thể đổi chế độ hiển thị sang công khai.",
                    retryable=False,
                )
            edit_body["privacy_level"] = priv

        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/post/manage/video/edit/",
            method="POST",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            json_body=edit_body,
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        if resp.status_code == 429 or resp.status_code >= 500 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
            return ActionResult(
                status="failed",
                code=f"tiktok_{err_code}",
                message="TikTok tạm thời quá tải khi cập nhật bài đăng.",
                retryable=True,
            )
        if resp.status_code < 400 and err_code == "ok":
            return ActionResult(status="succeeded", code="updated", message="Đã cập nhật bài đăng trên TikTok.")
        if resp.status_code in {403, 404, 405} or err_code in {"scope_not_authorized", "permission_denied", "not_found"}:
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message="TikTok yêu cầu chỉnh sửa thủ công trong ứng dụng TikTok cho bài đăng này.",
                retryable=False,
            )
        return ActionResult(
            status="failed",
            code=f"tiktok_{err_code}",
            message=redact_sensitive_text(err_obj.get("message") or "TikTok không cho phép chỉnh sửa bài đăng.", 220),
            retryable=False,
        )

    def delete(self, account: SocialAccount, post_id: str) -> ActionResult:
        if "video.manage" not in account.granted_scopes:
            return ActionResult(
                status="unsupported",
                code="permission_missing",
                message="Ứng dụng TikTok chưa được cấp quyền video.manage để xóa bài qua API; hãy xóa trực tiếp trong ứng dụng TikTok.",
                retryable=False,
            )
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu access token TikTok.")

        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/post/manage/video/delete/",
            method="POST",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            json_body={"video_id": post_id},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        if resp.status_code == 429 or resp.status_code >= 500 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
            return ActionResult(
                status="failed",
                code=f"tiktok_{err_code}",
                message="TikTok tạm thời quá tải khi xóa bài đăng.",
                retryable=True,
            )
        if resp.status_code < 400 and err_code == "ok":
            return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài đăng trên TikTok.")
        if resp.status_code in {403, 404, 405} or err_code in {"scope_not_authorized", "permission_denied", "not_found"}:
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message="TikTok yêu cầu xác nhận xóa bài trực tiếp trong ứng dụng TikTok.",
                retryable=False,
            )
        return ActionResult(
            status="failed",
            code=f"tiktok_{err_code}",
            message=redact_sensitive_text(err_obj.get("message") or "Không xóa được bài đăng TikTok.", 220),
            retryable=False,
        )

    def list_posts(
        self,
        account: SocialAccount,
        *,
        offset: int = 0,
        limit: int = 10,
        article_type: str = "normal",
    ) -> dict[str, Any]:
        if "video.list" not in account.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Ứng dụng TikTok chưa được cấp quyền video.list để đọc danh sách video công khai.",
                retryable=False,
                platform=self.platform,
            )
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)
        clean_limit = max(1, min(20, int(limit)))
        body: dict[str, Any] = {"max_count": clean_limit}
        if int(offset) > 0:
            body["cursor"] = int(offset)
        fields = "id,title,video_description,create_time,share_url,view_count,like_count,share_count"
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/video/list/?fields={fields}",
            method="POST",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            json_body=body,
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(err_obj.get("code") or "ok").strip()
        self._check_tiktok_token_error(resp.status_code, err_code)

        if resp.status_code == 429 or resp.status_code >= 500 or err_code in TIKTOK_TRANSIENT_ERROR_CODES:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_provider_unavailable",
                message="TikTok tạm thời quá tải khi tải danh sách video.",
                retryable=True,
                platform=self.platform,
            )
        if err_code != "ok":
            raise SocialAPIError(
                status_code=502,
                code=f"tiktok_{err_code}",
                message=redact_sensitive_text(err_obj.get("message") or "Không tải được danh sách video TikTok.", 220),
                retryable=False,
                platform=self.platform,
            )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        raw_videos = data.get("videos") if isinstance(data.get("videos"), list) else []
        items: list[dict[str, Any]] = []
        for v in raw_videos[:clean_limit]:
            if not isinstance(v, dict) or not v.get("id"):
                continue
            items.append(
                {
                    "id": str(v["id"]),
                    "title": redact_sensitive_text(v.get("title") or v.get("video_description") or "", 200) or None,
                    "type": "video",
                    "status": "published",
                    "external_url": str(v.get("share_url") or "").strip() or None,
                    "create_date": v.get("create_time"),
                    "total_view": int(v["view_count"]) if isinstance(v.get("view_count"), int) else None,
                    "total_share": int(v["share_count"]) if isinstance(v.get("share_count"), int) else None,
                }
            )
        return {
            "platform": self.platform,
            "offset": max(0, int(offset)),
            "limit": clean_limit,
            "has_more": bool(data.get("has_more")),
            "next_cursor": data.get("cursor"),
            "total": len(items),
            "items": items,
        }

    def get_activity_metrics(self, account: SocialAccount, *, limit: int = 200) -> dict[str, Any]:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)
        token_val = account.access_token.get_secret_value()
        auth_hdrs = {"Authorization": f"Bearer {token_val}"}
        scopes = set(account.granted_scopes or ())
        notes: list[str] = []

        followers = 0
        total_likes = 0
        video_count = 0
        if "user.info.stats" in scopes:
            u_resp = safe_provider_json_request(
                f"{TIKTOK_API_BASE_URL}/v2/user/info/?fields=open_id,display_name,follower_count,likes_count,video_count",
                method="GET",
                headers=auth_hdrs,
                allowed_hosts=TIKTOK_ALLOWED_HOSTS,
                platform=self.platform,
            )
            u_err = str((u_resp.data.get("error") or {}).get("code") or "ok").strip()
            self._check_tiktok_token_error(u_resp.status_code, u_err)
            u_obj = ((u_resp.data.get("data") or {}).get("user") or {}) if isinstance(u_resp.data.get("data"), dict) else {}
            try:
                followers = max(0, int(u_obj.get("follower_count") or 0))
                total_likes = max(0, int(u_obj.get("likes_count") or 0))
                video_count = max(0, int(u_obj.get("video_count") or 0))
            except (TypeError, ValueError):
                pass
        else:
            notes.append("Cấp thêm quyền user.info.stats trên TikTok Developer Portal để đọc số Follower và tổng Tim kênh.")

        posts_out: list[dict[str, Any]] = []
        if "video.list" in scopes:
            target_limit = max(1, min(200, int(limit)))
            fields = "id,title,video_description,create_time,cover_image_url,share_url,view_count,like_count,comment_count,share_count"
            cursor_val: Any = None
            seen_vids: set[str] = set()
            while len(posts_out) < target_limit:
                page_size = min(20, target_limit - len(posts_out))
                req_body: dict[str, Any] = {"max_count": page_size}
                if cursor_val is not None:
                    req_body["cursor"] = cursor_val
                v_resp = safe_provider_json_request(
                    f"{TIKTOK_API_BASE_URL}/v2/video/list/?fields={fields}",
                    method="POST",
                    headers=auth_hdrs,
                    json_body=req_body,
                    allowed_hosts=TIKTOK_ALLOWED_HOSTS,
                    platform=self.platform,
                )
                v_err = str((v_resp.data.get("error") or {}).get("code") or "ok").strip()
                self._check_tiktok_token_error(v_resp.status_code, v_err)
                v_data = v_resp.data.get("data") if isinstance(v_resp.data.get("data"), dict) else {}
                v_list = (v_data.get("videos") or []) if isinstance(v_data.get("videos"), list) else []
                if not v_list:
                    break
                for v in v_list:
                    if not isinstance(v, dict) or not v.get("id"):
                        continue
                    vid = str(v["id"]).strip()
                    if not vid or vid in seen_vids:
                        continue
                    seen_vids.add(vid)
                    likes_cnt = max(0, int(v.get("like_count") or 0))
                    posts_out.append(
                        {
                            "external_post_id": vid,
                            "post_type": "video",
                            "status": "published",
                            "title": redact_sensitive_text(v.get("title") or v.get("video_description") or "", 180) or f"Video TikTok #{vid[-6:]}",
                            "thumb_url": str(v.get("cover_image_url") or "").strip()[:580] or None,
                            "external_url": str(v.get("share_url") or "").strip()[:580] or None,
                            "raw_created_at": v.get("create_time"),
                            "views": max(0, int(v.get("view_count") or 0)),
                            "reactions": likes_cnt,
                            "comments": max(0, int(v.get("comment_count") or 0)),
                            "shares": max(0, int(v.get("share_count") or 0)),
                            "reactions_breakdown": {
                                "like": likes_cnt,
                                "love": 0,
                                "haha": 0,
                                "wow": 0,
                                "sad": 0,
                                "angry": 0,
                            },
                        }
                    )
                    if len(posts_out) >= target_limit:
                        break
                if not v_data.get("has_more") or v_data.get("cursor") is None or v_data.get("cursor") == cursor_val:
                    break
                cursor_val = v_data.get("cursor")
        else:
            notes.append("Cấp thêm quyền video.list trên TikTok Developer Portal để đọc Lượt xem, Tim, Bình luận và Chia sẻ từng video.")

        return {
            "followers_count": followers,
            "likes_or_fans_count": total_likes,
            "channel_video_count": video_count,
            "talking_about_count": 0,
            "posts": posts_out,
            "notes": notes or ["Lấy số liệu trực tiếp qua TikTok Display API v2."],
        }

    def _obtain_client_credentials_token(self, client_key: str, client_secret: str) -> SecretStr | None:
        cache_key = hashlib.sha256(f"{client_key}:{client_secret}".encode("utf-8")).hexdigest()
        now_mono = time.monotonic()
        with _CLIENT_TOKEN_LOCK:
            cached = _CLIENT_TOKEN_CACHE.get(cache_key)
            if cached is not None and now_mono < cached[1]:
                return cached[0]

        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/oauth/token/",
            method="POST",
            form_body={
                "client_key": client_key,
                "client_secret": client_secret,
                "grant_type": "client_credentials",
            },
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        token_source = resp.data
        if not token_source.get("access_token") and isinstance(resp.data.get("data"), dict):
            token_source = resp.data["data"]

        err_raw = str(
            resp.data.get("error")
            or (resp.data.get("error") or {}).get("code")
            if isinstance(resp.data.get("error"), dict)
            else resp.data.get("error") or ""
        ).strip().lower()

        if resp.status_code in {401, 403} or err_raw in {
            "scope_not_authorized",
            "unauthorized_client",
            "access_denied",
            "invalid_scope",
        }:
            return None

        access_token = str(token_source.get("access_token") or "").strip()
        if resp.status_code >= 400 or not access_token:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_client_token_failed",
                message="Không lấy được client access token từ TikTok OAuth v2.",
                retryable=resp.status_code in {429, 500, 502, 503, 504},
                platform=self.platform,
            )

        try:
            expires_in = max(60, int(token_source.get("expires_in") or 7200))
        except (TypeError, ValueError):
            expires_in = 7200

        ttl_seconds = max(30, min(86400, expires_in - 60))
        secret_tok = SecretStr(access_token)
        with _CLIENT_TOKEN_LOCK:
            _CLIENT_TOKEN_CACHE[cache_key] = (secret_tok, time.monotonic() + ttl_seconds)
        return secret_tok

    def list_commercial_music(
        self,
        *,
        region_code: str = "VN",
        time_window: int = 7,
        limit: int = 20,
        genre: str = "ALL",
    ) -> dict[str, Any]:
        """
        Fetch trending tracks from TikTok Commercial Music Library (CML).
        Returns HTTP-200-compatible status payload (`available=False`, `reason_code='cml_scope_not_authorized'`)
        when the TikTok app does not have `discovery.cml.read` enabled.
        """
        client_key, client_secret = self._credentials()
        if not client_key or not client_secret:
            return {
                "available": False,
                "reason_code": "provider_not_configured",
                "message": "Chưa cấu hình TIKTOK_CLIENT_KEY và TIKTOK_CLIENT_SECRET cho TikTok.",
                "items": [],
            }

        clean_region = re.sub(r"[^A-Za-z]", "", str(region_code or "VN")).upper()[:8] or "VN"
        clean_window = max(1, min(90, int(time_window or 7)))
        if clean_window <= 1:
            date_range = "1DAY"
        elif clean_window <= 7:
            date_range = "7DAY"
        elif clean_window <= 30:
            date_range = "30DAY"
        else:
            date_range = "90DAY"
        clean_limit = max(1, min(100, int(limit or 20)))

        client_token = self._obtain_client_credentials_token(client_key, client_secret)
        if client_token is None:
            return {
                "available": False,
                "reason_code": "cml_scope_not_authorized",
                "message": _CML_SCOPE_UNAVAILABLE_MESSAGE,
                "items": [],
            }

        clean_genre = re.sub(r"[^A-Za-z0-9_&/\-]", "", str(genre or "ALL")).upper()[:40] or "ALL"
        query_params = {
            "country_code": clean_region,
            "date_range": date_range,
        }
        if clean_genre != "ALL":
            query_params["genre"] = clean_genre
        query_str = urllib.parse.urlencode(query_params)
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/discovery/cml/trending_list/?{query_str}",
            method="GET",
            headers={"Authorization": f"Bearer {client_token.get_secret_value()}"},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )

        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = str(
            err_obj.get("code")
            or (resp.data.get("error") if isinstance(resp.data.get("error"), str) else "")
            or ("ok" if resp.status_code < 400 else "unknown")
        ).strip().lower()

        if resp.status_code in {401, 403} or err_code in {
            "scope_not_authorized",
            "access_token_invalid",
            "permission_denied",
            "unauthorized",
            "invalid_scope",
        }:
            if err_code == "access_token_invalid":
                cache_key = hashlib.sha256(f"{client_key}:{client_secret}".encode("utf-8")).hexdigest()
                with _CLIENT_TOKEN_LOCK:
                    _CLIENT_TOKEN_CACHE.pop(cache_key, None)
            return {
                "available": False,
                "reason_code": "cml_scope_not_authorized",
                "message": _CML_SCOPE_UNAVAILABLE_MESSAGE,
                "items": [],
            }

        if resp.status_code >= 400 or err_code != "ok":
            raise SocialAPIError(
                status_code=502,
                code=f"tiktok_cml_{err_code[:40]}",
                message=redact_sensitive_text(
                    err_obj.get("message") or "Không tải được danh sách Kho nhạc thương mại từ TikTok.",
                    220,
                ),
                retryable=resp.status_code in {429, 500, 502, 503, 504} or err_code in TIKTOK_TRANSIENT_ERROR_CODES,
                platform=self.platform,
            )

        raw_data = resp.data.get("data")
        raw_tracks: list[Any] = []
        if isinstance(raw_data, list):
            raw_tracks = raw_data
        elif isinstance(raw_data, dict):
            for list_key in ("trending_list", "songs", "music_list", "items", "list"):
                candidate_list = raw_data.get(list_key)
                if isinstance(candidate_list, list):
                    raw_tracks = candidate_list
                    break

        items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for track in raw_tracks:
            if not isinstance(track, dict):
                continue
            trending_clip = track.get("trending_song_clip") if isinstance(track.get("trending_song_clip"), dict) else {}
            full_clip = track.get("full_duration_song_clip") if isinstance(track.get("full_duration_song_clip"), dict) else {}

            clip_id = ""
            for cand_id in (
                track.get("song_clip_id"),
                trending_clip.get("song_clip_id"),
                full_clip.get("song_clip_id"),
                track.get("music_sound_id"),
                track.get("id"),
            ):
                s_id = str(cand_id or "").strip()
                if s_id and s_id != "-1":
                    clip_id = s_id[:128]
                    break
            if not clip_id or clip_id in seen_ids:
                continue
            seen_ids.add(clip_id)

            title = redact_sensitive_text(
                str(track.get("title") or track.get("commercial_music_name") or track.get("name") or f"Track #{clip_id[-6:]}").strip(),
                180,
            )
            artist = redact_sensitive_text(
                str(track.get("artist") or track.get("author") or "TikTok Commercial Audio").strip(),
                140,
            )
            raw_dur = (
                trending_clip.get("duration")
                if trending_clip.get("duration") is not None
                else (
                    track.get("duration_sec")
                    if track.get("duration_sec") is not None
                    else (
                        track.get("duration")
                        if track.get("duration") is not None
                        else full_clip.get("duration")
                    )
                )
            )
            try:
                dur_val = max(0, int(round(float(raw_dur)))) if raw_dur is not None else 0
            except (TypeError, ValueError):
                dur_val = 0

            raw_preview = str(
                trending_clip.get("preview_url")
                or track.get("preview_url")
                or full_clip.get("preview_url")
                or ""
            ).strip()
            preview_url = raw_preview if is_public_https_url(raw_preview) else None

            raw_cover = str(track.get("cover_url") or track.get("thumbnail_url") or "").strip()
            cover_url = raw_cover if is_public_https_url(raw_cover) else None

            items.append(
                {
                    "song_clip_id": clip_id,
                    "title": title,
                    "artist": artist,
                    "duration_sec": dur_val,
                    "preview_url": preview_url,
                    "cover_url": cover_url,
                }
            )
            if len(items) >= clean_limit:
                break

        return {
            "available": True,
            "region_code": clean_region,
            "time_window": clean_window,
            "items": items,
        }
