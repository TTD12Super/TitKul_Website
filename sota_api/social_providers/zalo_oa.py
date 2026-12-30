from __future__ import annotations

import html
from html.parser import HTMLParser
import os
import re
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
    get_social_media_public_base_url,
    safe_provider_json_request,
    safe_provider_multipart_request,
    validate_public_https_url,
)
from social_config_store import social_cfg
from social_security import SocialAPIError, redact_sensitive_text, utc_now
from social_video_probe import ZALO_OA_MAX_VIDEO_BYTES


ZALO_ALLOWED_HOSTS = frozenset({"oauth.zaloapp.com", "openapi.zalo.me"})
ZALO_OAUTH_PERMISSION_URL = "https://oauth.zaloapp.com/v4/oa/permission"
ZALO_OAUTH_TOKEN_URL = "https://oauth.zaloapp.com/v4/oa/access_token"
ZALO_OA_INFO_URL = "https://openapi.zalo.me/v2.0/oa/getoa"
ZALO_ARTICLE_CREATE_URL = "https://openapi.zalo.me/v2.0/article/create"
ZALO_ARTICLE_VERIFY_URL = "https://openapi.zalo.me/v2.0/article/verify"
ZALO_ARTICLE_DETAIL_URL = "https://openapi.zalo.me/v2.0/article/getdetail"
ZALO_ARTICLE_SLICE_URL = "https://openapi.zalo.me/v2.0/article/getslice"
ZALO_ARTICLE_UPDATE_URL = "https://openapi.zalo.me/v2.0/article/update"
ZALO_ARTICLE_REMOVE_URL = "https://openapi.zalo.me/v2.0/article/remove"
ZALO_VIDEO_PREPARE_URL = "https://openapi.zalo.me/v2.0/article/upload_video/preparevideo"
ZALO_VIDEO_VERIFY_URL = "https://openapi.zalo.me/v2.0/article/upload_video/verify"

ZALO_TOKEN_ERROR_CODES = frozenset({-216, -217, -124, -220, -224})
# Zalo documents -201 as an invalid request field, so keep it in the normal
# publish-failure path instead of presenting it as a missing-permission error.
ZALO_PERMISSION_ERROR_CODES = frozenset({-204, -213, -230})
ZALO_PENDING_VERIFY_CODES = frozenset({-214, -20105, -20106})

_PURE_HASHTAG_LINE_RE = re.compile(r"^(?:#[^\s#]+\s*)+$")
_ZALO_PENDING_KEYWORDS = (
    "processing",
    "being processed",
    "please wait",
    "wait for a moment",
    "pending",
    "verifying",
    "in progress",
    "not ready",
    "try again",
    "đang xử lý",
    "chưa hoàn tất",
)


_ZALO_HTML_TAG_RE = re.compile(
    r"</?(?:p|div|br|span|strong|b|em|i|u|s|a|ul|ol|li|h[1-6]|blockquote|article|section|hr)\b[^>]*>",
    re.IGNORECASE,
)


class _ZaloHtmlToTextParser(HTMLParser):
    _BLOCK_END_TAGS = frozenset(
        {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "article", "section"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        ltag = tag.lower()
        if ltag == "br":
            self._chunks.append("\n")
        elif ltag == "hr":
            self._chunks.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._BLOCK_END_TAGS:
            self._chunks.append("\n\n")

    def handle_data(self, data: str) -> None:
        if data:
            self._chunks.append(data.replace("\u00a0", " "))

    def get_text(self) -> str:
        raw = "".join(self._chunks).replace("\r\n", "\n").replace("\r", "\n")
        lines = [ln.strip() for ln in raw.split("\n")]
        collapsed = "\n".join(lines)
        collapsed = re.sub(r"\n{3,}", "\n\n", collapsed)
        return collapsed.strip()


def zalo_html_to_plain_text(value: str | None) -> str:
    """
    Convert HTML-wrapped text blocks returned by Zalo OA `/v2.0/article/getdetail`
    (e.g. `<p>Đoạn 1</p>`, `<p>Dòng 1<br>Dòng 2</p>`) back into clean plain text
    without corrupting plain-text posts that contain literal `<` comparisons.
    """
    if not value:
        return ""
    raw = str(value)
    if not _ZALO_HTML_TAG_RE.search(raw):
        return raw.strip()
    parser = _ZaloHtmlToTextParser()
    parser.feed(html.unescape(raw))
    parser.close()
    return parser.get_text()


def _collapse_inline_ws(value: str) -> str:
    cleaned = "".join(" " if (ord(ch) < 32 or ord(ch) == 127) else ch for ch in value)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_zalo_error_code(data: Any, *, status_code: int = 200) -> int:
    """
    Safely normalize Zalo OpenAPI `error` field into an integer code without raising
    `ValueError`/`TypeError` when gateways or WAF/proxies emit string or dict error shapes.
    """
    raw_err = data.get("error") if isinstance(data, dict) else None
    if raw_err is None or raw_err == "" or raw_err is False:
        return 0 if status_code < 400 else -1
    if isinstance(raw_err, bool):
        return -1 if raw_err else 0
    if isinstance(raw_err, int):
        return raw_err
    if isinstance(raw_err, dict):
        nested_code = raw_err.get("code")
        if isinstance(nested_code, int) and not isinstance(nested_code, bool):
            return nested_code
        if nested_code is not None:
            try:
                return int(str(nested_code).strip())
            except (TypeError, ValueError, OverflowError):
                return -1
        return -1
    try:
        return int(str(raw_err).strip())
    except (TypeError, ValueError, OverflowError):
        lower = str(raw_err).strip().lower()
        if lower in {"0", "ok", "success"} and status_code < 400:
            return 0
        return -1


def _truncate_at_word_boundary(value: str, max_chars: int) -> str:
    clean = _collapse_inline_ws(value)
    if len(clean) <= max_chars:
        return clean
    if max_chars <= 4:
        return clean[:max_chars]
    cutoff = max_chars - 3
    prefix = clean[:cutoff]
    last_space = prefix.rfind(" ")
    if last_space >= int(cutoff * 0.6):
        prefix = prefix[:last_space]
    return prefix.rstrip(" ,;:-—–") + "..."


def derive_zalo_oa_title(
    opts_title: str | None,
    post_title: str | None,
    body_text: str,
) -> str:
    """
    Resolve Zalo OA Article title (`1..150` chars):
      1. Explicit `platform_payload.title` if non-empty.
      2. Parent `post.title` if non-empty.
      3. Auto-derived from the first non-empty, non-hashtag line of `body_text` (`<= 150` chars).
    """
    if isinstance(opts_title, str) and opts_title.strip():
        return _collapse_inline_ws(opts_title)
    if isinstance(post_title, str) and post_title.strip():
        return _collapse_inline_ws(post_title)

    raw_lines = [ln.strip() for ln in str(body_text or "").replace("\r\n", "\n").split("\n") if ln.strip()]
    for line in raw_lines:
        if not _PURE_HASHTAG_LINE_RE.fullmatch(line):
            candidate = _truncate_at_word_boundary(line, 150)
            if candidate:
                return candidate
    if raw_lines:
        return _truncate_at_word_boundary(raw_lines[0], 150)
    return ""


def derive_zalo_oa_description(
    opts_description: str | None,
    body_text: str = "",
    *,
    resolved_title: str = "",
) -> str:
    """
    Validate/normalize explicit Zalo OA Article summary `description` (`0..300` chars).
    F4 invariant: NEVER implicitly derives or copies `body_text` or `resolved_title` when
    `opts_description` is empty or omitted.
    """
    _ = (body_text, resolved_title)
    if isinstance(opts_description, str) and opts_description.strip():
        return opts_description.strip()
    return ""


class ZaloOAProvider:
    platform = "zalo_oa"
    uses_pkce = True

    def _credentials(self) -> tuple[str, str]:
        app_id = social_cfg("ZALO_APP_ID")
        app_secret = social_cfg("ZALO_APP_SECRET")
        return app_id, app_secret

    def _require_credentials(self) -> tuple[str, str]:
        app_id, app_secret = self._credentials()
        if not app_id or not app_secret:
            raise SocialAPIError(
                status_code=503,
                code="provider_not_configured",
                message="Chưa cấu hình ZALO_APP_ID và ZALO_APP_SECRET cho Zalo OA.",
                retryable=False,
                platform=self.platform,
            )
        return app_id, app_secret

    def _check_zalo_token_error(self, err_code: int, raw_message: Any = None) -> None:
        msg_low = str(raw_message or "").strip().lower()
        is_token_msg = err_code != 0 and any(
            phrase in msg_low
            for phrase in (
                "access_token is expired",
                "access token is expired",
                "invalid access_token",
                "invalid access token",
            )
        )
        if err_code in ZALO_TOKEN_ERROR_CODES or is_token_msg:
            raise SocialAPIError(
                status_code=401,
                code="zalo_token_expired",
                message="Access token Zalo OA đã hết hạn hoặc không hợp lệ; cần làm mới token.",
                retryable=True,
                platform=self.platform,
            )

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        app_id, app_secret = self._credentials()
        configured = bool(app_id and app_secret)
        media_base = get_social_media_public_base_url()
        scopes = tuple(account.granted_scopes) if account else ()

        warnings: list[str] = []
        if not configured:
            warnings.append("Thiếu cấu hình ZALO_APP_ID hoặc ZALO_APP_SECRET.")
        if not media_base:
            warnings.append("Cần cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS để cung cấp ảnh bìa và ảnh nội dung Zalo OA.")

        # If account connected, check if article management permission was explicitly denied/missing.
        has_article_perm = configured and (
            account is None
            or not scopes
            or any(s in scopes for s in ("oa.article.manage", "article", "manage_article", "oa.all"))
        )
        can_publish = bool(configured and has_article_perm)

        return CapabilitySet(
            platform=self.platform,
            configured=configured,
            oauth_supported=True,
            manual_share_only=False,
            password_login_supported=False,
            can_publish_text=can_publish,
            can_publish_image=bool(can_publish and media_base),
            can_publish_video=bool(can_publish and media_base),
            can_upload_draft=False,
            can_poll_status=can_publish,
            can_list_posts=can_publish,
            can_edit_post=can_publish,
            can_delete_post=can_publish,
            delete_mode="api" if can_publish else "unsupported",
            required_scopes=("oa.article.manage",),
            granted_scopes=scopes,
            warnings=tuple(warnings),
            notes=(
                "Bài viết Zalo OA (Article v2) hỗ trợ 1–10 ảnh HTTPS (ảnh đầu làm cover, các ảnh tiếp theo chèn vào nội dung bài viết); "
                "trường Tóm tắt (1–300 ký tự) mặc định trống khi lưu nháp và cần nhập hoặc nhấn 'Tự trích từ nội dung' trước khi xuất bản.",
            ),
        )

    def authorization_url(self, state: str, redirect_uri: str, *, code_challenge: str | None = None) -> str:
        app_id, _ = self._require_credentials()
        if not code_challenge:
            raise SocialAPIError(
                status_code=500,
                code="pkce_required",
                message="Zalo OA OAuth v4 yêu cầu PKCE code_challenge.",
                platform=self.platform,
            )
        query = {
            "app_id": app_id,
            "redirect_uri": redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
        }
        return f"{ZALO_OAUTH_PERMISSION_URL}?{urllib.parse.urlencode(query)}"

    def _parse_token_response(
        self,
        data: dict[str, Any],
        *,
        status_code: int = 200,
        is_refresh: bool = False,
    ) -> TokenResult:
        if status_code == 429 or status_code >= 500:
            raise SocialAPIError(
                status_code=502,
                code="zalo_oauth_unavailable",
                message="Máy chủ Zalo OAuth tạm thời quá tải hoặc gián đoạn.",
                retryable=True,
                platform=self.platform,
            )
        access_token = str(data.get("access_token") or "").strip()
        if not access_token:
            err_name = redact_sensitive_text(
                data.get("error_name") or data.get("error_reason") or data.get("error_description") or "oauth_exchange_failed",
                80,
            )
            if is_refresh:
                raise SocialAPIError(
                    status_code=401,
                    code="reauthorization_required",
                    message=f"Refresh token Zalo OA đã hết hạn hoặc đã được sử dụng ({err_name}); cần kết nối lại OAuth.",
                    retryable=False,
                    platform=self.platform,
                )
            raise SocialAPIError(
                status_code=502,
                code="zalo_oauth_failed",
                message=f"Zalo OAuth không cấp được access token ({err_name}).",
                retryable=False,
                platform=self.platform,
            )
        refresh_token = str(data.get("refresh_token") or "").strip()
        now = utc_now()
        try:
            expires_in = max(60, int(data.get("expires_in") or 90000))
        except (TypeError, ValueError):
            expires_in = 90000
        try:
            refresh_expires_in = max(3600, int(data.get("refresh_token_expires_in") or 7776000))
        except (TypeError, ValueError):
            refresh_expires_in = 7776000

        raw_scope = data.get("scope")
        scopes: tuple[str, ...]
        if isinstance(raw_scope, str) and raw_scope.strip():
            scopes = tuple(s.strip() for s in raw_scope.replace(",", " ").split() if s.strip())
        else:
            scopes = ("oa.article.manage",)

        return TokenResult(
            access_token=SecretStr(access_token),
            refresh_token=SecretStr(refresh_token) if refresh_token else None,
            access_token_expires_at=now + timedelta(seconds=expires_in),
            refresh_token_expires_at=(now + timedelta(seconds=refresh_expires_in)) if refresh_token else None,
            granted_scopes=scopes,
        )

    def exchange_code(self, code: str, redirect_uri: str, *, code_verifier: str | None = None) -> TokenResult:
        app_id, app_secret = self._require_credentials()
        form: dict[str, Any] = {
            "app_id": app_id,
            "code": code,
            "grant_type": "authorization_code",
        }
        if code_verifier:
            form["code_verifier"] = code_verifier
        resp = safe_provider_json_request(
            ZALO_OAUTH_TOKEN_URL,
            method="POST",
            headers={"secret_key": app_secret},
            form_body=form,
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        return self._parse_token_response(resp.data, status_code=resp.status_code, is_refresh=False)

    def refresh_token(self, account: SocialAccount) -> TokenResult:
        app_id, app_secret = self._require_credentials()
        if account.refresh_token is None:
            raise SocialAPIError(
                status_code=409,
                code="refresh_token_missing",
                message="Tài khoản Zalo OA không có refresh token; cần kết nối lại OAuth.",
                retryable=False,
                platform=self.platform,
            )
        resp = safe_provider_json_request(
            ZALO_OAUTH_TOKEN_URL,
            method="POST",
            headers={"secret_key": app_secret},
            form_body={
                "app_id": app_id,
                "refresh_token": account.refresh_token.get_secret_value(),
                "grant_type": "refresh_token",
            },
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        return self._parse_token_response(resp.data, status_code=resp.status_code, is_refresh=True)

    def get_account(self, token: SecretStr) -> AccountInfo:
        resp = safe_provider_json_request(
            ZALO_OA_INFO_URL,
            method="GET",
            headers={"access_token": token.get_secret_value()},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_code = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err_code)
        info = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        oa_id = str(info.get("oa_id") or "").strip()
        if resp.status_code >= 400 or err_code != 0 or not oa_id:
            raise SocialAPIError(
                status_code=502,
                code="zalo_oa_lookup_failed",
                message="Không đọc được thông tin Zalo Official Account từ OpenAPI.",
                retryable=resp.status_code == 429 or resp.status_code >= 500,
                platform=self.platform,
            )
        display_name = str(info.get("name") or f"Zalo OA {oa_id}").strip()[:255]
        scopes = ("oa.article.manage",)
        temp_acc = SocialAccount(
            id=0,
            platform=self.platform,
            external_account_id=oa_id,
            display_name=display_name,
            granted_scopes=scopes,
        )
        return AccountInfo(
            platform=self.platform,
            external_account_id=oa_id,
            display_name=display_name,
            granted_scopes=scopes,
            capabilities=self.capabilities(temp_acc),
        )

    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]:
        acct = self.get_account(token_result.access_token)
        if token_result.granted_scopes:
            temp_acc = SocialAccount(
                id=0,
                platform=self.platform,
                external_account_id=acct.external_account_id,
                display_name=acct.display_name,
                granted_scopes=token_result.granted_scopes,
            )
            acct = AccountInfo(
                platform=acct.platform,
                external_account_id=acct.external_account_id,
                display_name=acct.display_name,
                granted_scopes=token_result.granted_scopes,
                capabilities=self.capabilities(temp_acc),
                metadata=acct.metadata,
            )
        return [acct]

    def revoke_token(self, account: SocialAccount) -> ActionResult:
        return ActionResult(
            status="unsupported",
            code="local_wipe_only",
            message="Zalo OA không cung cấp API revoke token trực tiếp; đã xóa khóa xác thực cục bộ.",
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
            "title",
            "description",
            "author",
            "cover_photo_url",
            "status",
            "comment",
            "body_text",
            "image_captions",
            "media",
            "remote_video_id",
        }
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise SocialAPIError(
                status_code=422,
                code="invalid_platform_payload",
                message=f"Cấu hình Zalo OA chứa trường không hợp lệ: {', '.join(sorted(unknown)[:5])}.",
                platform=self.platform,
            )

        videos = [m for m in media if isinstance(m, dict) and str(m.get("media_kind") or "") == "video"]
        if len(videos) > 1:
            raise SocialAPIError(
                status_code=422,
                code="multiple_videos_forbidden",
                message="Mỗi bài Zalo OA chỉ hỗ trợ đính kèm tối đa 1 tệp video.",
                platform=self.platform,
            )
        if videos:
            vid = videos[0]
            fname_low = str(vid.get("filename") or "").lower()
            v_codec = str(vid.get("video_codec") or "h264").lower()
            v_size = int(vid.get("size_bytes") or 0)
            if not fname_low.endswith(".mp4") or v_codec not in {"h264", ""}:
                raise SocialAPIError(
                    status_code=422,
                    code="zalo_oa_video_format_invalid",
                    message="Zalo OA chỉ chấp nhận video định dạng MP4 (codec H.264/AVC).",
                    platform=self.platform,
                )
            if v_size > ZALO_OA_MAX_VIDEO_BYTES:
                raise SocialAPIError(
                    status_code=422,
                    code="zalo_oa_video_too_large",
                    message="Video gửi lên Zalo OA không được vượt quá 50 MB theo giới hạn Zalo OpenAPI.",
                    platform=self.platform,
                )
            regular_images = [
                m
                for m in media
                if isinstance(m, dict)
                and str(m.get("media_kind") or "") == "image"
                and str(m.get("role") or "") != "video_cover"
            ]
            if regular_images:
                raise SocialAPIError(
                    status_code=422,
                    code="mixed_image_and_video_forbidden",
                    message="Bài video Zalo OA không kết hợp chung với bộ ảnh bài viết (chỉ gắn 1 video và 1 ảnh bìa đại diện cho video).",
                    platform=self.platform,
                )

        cleaned: dict[str, Any] = {}
        raw_title = payload.get("title")
        if raw_title is not None:
            if not isinstance(raw_title, str):
                raise SocialAPIError(422, "invalid_title", "Tiêu đề bài Zalo OA phải là chuỗi văn bản.", platform=self.platform)
            title = raw_title.strip()
            if len(title) > 150:
                raise SocialAPIError(422, "title_too_long", "Tiêu đề bài viết Zalo OA tối đa 150 ký tự.", platform=self.platform)
            if title:
                cleaned["title"] = title
        elif post_title and len(post_title.strip()) > 150:
            raise SocialAPIError(
                422,
                "title_too_long",
                "Tiêu đề bài gốc vượt 150 ký tự; hãy nhập tiêu đề riêng <= 150 ký tự cho Zalo OA.",
                platform=self.platform,
            )

        raw_desc = payload.get("description")
        if raw_desc is not None:
            if not isinstance(raw_desc, str) or "\x00" in raw_desc:
                raise SocialAPIError(422, "invalid_description", "Mô tả bài viết Zalo OA phải là chuỗi văn bản.", platform=self.platform)
            desc = raw_desc.strip()
            if len(desc) > 300:
                raise SocialAPIError(422, "description_too_long", "Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.", platform=self.platform)
            cleaned["description"] = desc
        else:
            cleaned["description"] = ""

        raw_author = payload.get("author")
        if raw_author is not None:
            if not isinstance(raw_author, str) or len(raw_author.strip()) > 50:
                raise SocialAPIError(422, "invalid_author", "Tên tác giả bài Zalo OA tối đa 50 ký tự.", platform=self.platform)
            if raw_author.strip():
                cleaned["author"] = raw_author.strip()

        raw_cover = payload.get("cover_photo_url")
        if raw_cover is not None and str(raw_cover).strip():
            cleaned["cover_photo_url"] = validate_public_https_url(
                str(raw_cover),
                field_name="cover_photo_url",
                platform=self.platform,
            )

        for toggle_field in ("status", "comment"):
            if toggle_field in payload and payload[toggle_field] is not None:
                val = str(payload[toggle_field]).strip().lower()
                if val not in {"show", "hide"}:
                    raise SocialAPIError(
                        422,
                        "invalid_platform_payload",
                        f"Trường {toggle_field} của Zalo OA chỉ nhận 'show' hoặc 'hide'.",
                        platform=self.platform,
                    )
                cleaned[toggle_field] = val

        if "body_text" in payload and payload["body_text"] is not None:
            if not isinstance(payload["body_text"], str) or len(payload["body_text"]) > 20000:
                raise SocialAPIError(422, "invalid_body_text", "Nội dung riêng cho Zalo OA không hợp lệ.", platform=self.platform)
            norm_body = zalo_html_to_plain_text(payload["body_text"])
            if norm_body:
                cleaned["body_text"] = norm_body

        if "image_captions" in payload and payload["image_captions"] is not None:
            raw_caps = payload["image_captions"]
            if (
                not isinstance(raw_caps, list)
                or len(raw_caps) > 10
                or any(not isinstance(item, str) or len(item.strip()) > 300 for item in raw_caps)
            ):
                raise SocialAPIError(
                    422,
                    "invalid_image_captions",
                    "Danh sách chú thích ảnh (image_captions) tối đa 10 mục, mỗi mục tối đa 300 ký tự.",
                    platform=self.platform,
                )
            cleaned["image_captions"] = [_collapse_inline_ws(item) for item in raw_caps]

        if "media" in payload and payload["media"] is not None:
            raw_target_media = payload["media"]
            if not isinstance(raw_target_media, list) or len(raw_target_media) > 10:
                raise SocialAPIError(
                    422,
                    "invalid_media",
                    "Danh sách ảnh riêng của kênh Zalo OA tối đa 10 tệp.",
                    platform=self.platform,
                )
            normalized_target_media: list[dict[str, Any]] = []
            for entry in raw_target_media:
                if not isinstance(entry, dict):
                    raise SocialAPIError(422, "invalid_media_item", "Mục media Zalo OA không đúng định dạng.", platform=self.platform)
                b_val = str(entry.get("bucket") or "").strip()
                f_val = str(entry.get("filename") or "").strip()
                if not b_val or not f_val:
                    raise SocialAPIError(422, "invalid_media_item", "Mục media Zalo OA thiếu bucket hoặc filename.", platform=self.platform)
                if str(entry.get("media_kind") or "") == "video":
                    if not f_val.lower().endswith(".mp4"):
                        raise SocialAPIError(
                            422,
                            "zalo_oa_video_format_invalid",
                            "Zalo OA chỉ chấp nhận video định dạng MP4 (codec H.264/AVC).",
                            platform=self.platform,
                        )
                norm_item: dict[str, Any] = {"bucket": b_val, "filename": f_val}
                if isinstance(entry.get("role"), str) and entry["role"] == "video_cover":
                    norm_item["role"] = "video_cover"
                if isinstance(entry.get("caption"), str):
                    cap_clean = _collapse_inline_ws(entry["caption"])
                    if len(cap_clean) > 300:
                        raise SocialAPIError(422, "invalid_image_captions", "Chú thích từng ảnh tối đa 300 ký tự.", platform=self.platform)
                    norm_item["caption"] = cap_clean or None
                elif entry.get("caption") is None and "caption" in entry:
                    norm_item["caption"] = None
                if isinstance(entry.get("alt_text"), str) and entry["alt_text"].strip():
                    norm_item["alt_text"] = entry["alt_text"].strip()[:300]
                if isinstance(entry.get("media_kind"), str) and entry["media_kind"] in {"image", "video"}:
                    norm_item["media_kind"] = entry["media_kind"]
                normalized_target_media.append(norm_item)
            cleaned["media"] = normalized_target_media
            # Whenever explicit ordered media is attached, never let a stale cover_photo_url override image #1.
            if normalized_target_media and "cover_photo_url" not in payload:
                cleaned.pop("cover_photo_url", None)
        elif len(media) > 10:
            raise SocialAPIError(
                422,
                "invalid_media",
                "Kênh Zalo OA chỉ hỗ trợ tối đa 10 tệp đính kèm mỗi bài.",
                platform=self.platform,
            )

        if "remote_video_id" in payload and payload["remote_video_id"] is not None:
            if not isinstance(payload["remote_video_id"], str) or len(payload["remote_video_id"].strip()) > 128:
                raise SocialAPIError(422, "invalid_remote_video_id", "Mã remote_video_id Zalo OA không hợp lệ.", platform=self.platform)
            if payload["remote_video_id"].strip():
                cleaned["remote_video_id"] = payload["remote_video_id"].strip()

        return cleaned

    def _resolve_video_cover_url(self, payload: PublishPayload) -> str:
        opts = payload.platform_options or {}
        cover_assets = [m for m in payload.media if m.media_kind == "image" and m.role == "video_cover"]
        if not cover_assets:
            cover_assets = [m for m in payload.media if m.media_kind == "image"]
        if cover_assets:
            c_asset = cover_assets[0]
            raw_url = c_asset.public_url or build_public_media_url(
                c_asset.bucket,
                c_asset.filename,
                platform=self.platform,
            )
            return validate_public_https_url(raw_url, field_name="avatar", platform=self.platform)
        explicit_cover = str(opts.get("cover_photo_url") or "").strip()
        if explicit_cover:
            return validate_public_https_url(explicit_cover, field_name="avatar", platform=self.platform)
        raise SocialAPIError(
            status_code=422,
            code="zalo_video_cover_required",
            message="Bài video Zalo OA bắt buộc đính kèm 1 ảnh bìa đại diện (16:9) cho video.",
            platform=self.platform,
        )

    def _build_video_article_body(self, payload: PublishPayload, *, video_id: str) -> dict[str, Any]:
        opts = payload.platform_options or {}
        body_content = zalo_html_to_plain_text(str(opts.get("body_text") or payload.body_text or ""))
        title = derive_zalo_oa_title(
            opts.get("title") if isinstance(opts.get("title"), str) else None,
            payload.title,
            body_content,
        )
        if not title or len(title) > 150:
            raise SocialAPIError(
                status_code=422,
                code="zalo_title_required",
                message="Bài video Zalo OA bắt buộc có tiêu đề từ 1 đến 150 ký tự.",
                platform=self.platform,
            )
        description = derive_zalo_oa_description(
            opts.get("description") if isinstance(opts.get("description"), str) else None,
            body_content,
            resolved_title=title,
        )
        if not description:
            raise SocialAPIError(
                status_code=422,
                code="zalo_oa_description_required",
                message="Bài video Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi đăng.",
                retryable=False,
                platform=self.platform,
            )
        if len(description) > 300:
            raise SocialAPIError(
                status_code=422,
                code="description_too_long",
                message="Mô tả tóm tắt bài video Zalo OA tối đa 300 ký tự.",
                retryable=False,
                platform=self.platform,
            )
        avatar_url = self._resolve_video_cover_url(payload)
        article: dict[str, Any] = {
            "type": "video",
            "title": title,
            "description": description,
            "video_id": video_id,
            "avatar": avatar_url,
            "status": str(opts.get("status") or "show"),
            "comment": str(opts.get("comment") or "show"),
        }
        if opts.get("author"):
            article["author"] = str(opts["author"])[:50]
        return article

    def _upload_video_to_zalo(self, account: SocialAccount, video_asset: MediaAssetRef) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        if not video_asset.local_path or not os.path.isfile(video_asset.local_path):
            raise SocialAPIError(
                status_code=422,
                code="video_local_file_missing",
                message="Không tìm thấy tệp video nguồn trên máy chủ để gửi lên Zalo OA.",
                retryable=False,
                platform=self.platform,
            )
        if video_asset.size_bytes > ZALO_OA_MAX_VIDEO_BYTES:
            raise SocialAPIError(
                status_code=422,
                code="zalo_oa_video_too_large",
                message="Video gửi lên Zalo OA không được vượt quá 50 MB.",
                retryable=False,
                platform=self.platform,
            )
        resp = safe_provider_multipart_request(
            ZALO_VIDEO_PREPARE_URL,
            headers={"access_token": account.access_token.get_secret_value()},
            file_field_name="file",
            file_path=video_asset.local_path,
            file_name=video_asset.filename,
            file_mime="video/mp4",
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
            timeout=180.0,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            return PublishResult(
                status="failed",
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"zalo_http_{resp.status_code}",
                error_message="Zalo OA tạm thời quá tải khi tải tệp video lên.",
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err in ZALO_PERMISSION_ERROR_CODES:
            return PublishResult(
                status="unsupported",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(
                    resp.data.get("message") or "Ứng dụng hoặc OA chưa được cấp quyền tải video lên Zalo OA.",
                    220,
                ),
            )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        prep_tok = str(data.get("token") or "").strip()
        if err != 0 or not prep_tok:
            return PublishResult(
                status="failed",
                retryable=False,
                error_code=f"zalo_video_prep_err_{err}",
                error_message=redact_sensitive_text(resp.data.get("message") or "Zalo OA từ chối tệp video tải lên.", 220),
            )
        return PublishResult(status="publishing", provider_publish_id=f"zalo_vid_prep:{prep_tok}")

    def _create_video_article_from_ready_id(
        self,
        account: SocialAccount,
        video_id: str,
        payload: PublishPayload,
    ) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        article = self._build_video_article_body(payload, video_id=video_id)
        try:
            resp = safe_provider_json_request(
                ZALO_ARTICLE_CREATE_URL,
                method="POST",
                headers={"access_token": account.access_token.get_secret_value()},
                json_body=article,
                allowed_hosts=ZALO_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError as exc:
            if exc.code in {"provider_timeout", "provider_network_error"}:
                # Spec F2: Never blindly re-send article creation after an ambiguous network drop post-dispatch!
                return PublishResult(
                    status="failed",
                    provider_publish_id=f"zalo_vid_ready:{video_id}",
                    retryable=False,
                    error_code="publish_outcome_uncertain",
                    error_message="Mất kết nối sau khi gửi lệnh tạo bài video Zalo OA (video đã tải xong). Hãy bấm Đồng bộ kiểm tra trước khi thử lại để tránh tạo bài trùng.",
                )
            raise

        if resp.status_code == 429 or resp.status_code >= 500:
            return PublishResult(
                status="failed",
                provider_publish_id=f"zalo_vid_ready:{video_id}",
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"zalo_http_{resp.status_code}",
                error_message="Zalo OA tạm thời quá tải khi tạo bài viết video.",
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err in ZALO_PERMISSION_ERROR_CODES:
            return PublishResult(
                status="unsupported",
                provider_publish_id=f"zalo_vid_ready:{video_id}",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(
                    resp.data.get("message") or "OA chưa được cấp quyền tạo bài viết video.",
                    220,
                ),
            )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        verify_token = str(data.get("token") or "").strip()
        if err != 0 or not verify_token:
            return PublishResult(
                status="failed",
                provider_publish_id=f"zalo_vid_ready:{video_id}",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(resp.data.get("message") or "Zalo OA từ chối tạo bài viết video.", 220),
            )
        if callable(payload.checkpoint_fn):
            payload.checkpoint_fn(verify_token)
        return self.poll_status(account, verify_token)

    def advance_video_publish(
        self,
        account: SocialAccount,
        provider_id: str,
        payload: PublishPayload,
    ) -> PublishResult:
        """Advance multi-stage Zalo OA video upload -> video_id verification -> article creation."""
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        if provider_id.startswith("zalo_vid_ready:"):
            ready_vid_id = provider_id.split(":", 1)[1].strip()
            if not ready_vid_id:
                return PublishResult(status="failed", retryable=False, error_code="missing_video_id", error_message="Thiếu mã video_id Zalo OA.")
            return self._create_video_article_from_ready_id(account, ready_vid_id, payload)

        if not provider_id.startswith("zalo_vid_prep:"):
            return self.poll_status(account, provider_id)

        prep_tok = provider_id.split(":", 1)[1].strip()
        verify_url = f"{ZALO_VIDEO_VERIFY_URL}?{urllib.parse.urlencode({'token': prep_tok})}"
        resp = safe_provider_json_request(
            verify_url,
            method="GET",
            headers={"access_token": account.access_token.get_secret_value()},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        vid_status = data.get("status")
        video_id = str(data.get("video_id") or "").strip()

        if err == 0 and (vid_status == 1 or str(vid_status) == "1") and video_id:
            if callable(payload.checkpoint_fn):
                payload.checkpoint_fn(f"zalo_vid_ready:{video_id}")
            return self._create_video_article_from_ready_id(account, video_id, payload)

        raw_msg = str(resp.data.get("message") or "").strip()
        if err == 0 and vid_status in {3, "3", None, 0, "0"} and not video_id:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        if err in ZALO_PENDING_VERIFY_CODES or any(k in raw_msg.lower() for k in _ZALO_PENDING_KEYWORDS):
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        return PublishResult(
            status="failed",
            provider_publish_id=provider_id,
            retryable=False,
            error_code=f"zalo_video_verify_err_{err}_{vid_status}",
            error_message=redact_sensitive_text(raw_msg or "Zalo OA xử lý hoặc kiểm duyệt video thất bại.", 220),
        )

    def _build_article_body(self, payload: PublishPayload) -> dict[str, Any]:
        opts = payload.platform_options or {}
        if any(m.media_kind == "video" for m in payload.media):
            raise SocialAPIError(
                status_code=422,
                code="zalo_video_unsupported",
                message="Kênh Zalo OA Article hiện chỉ hỗ trợ bài viết văn bản kèm 1–10 hình ảnh, chưa hỗ trợ đính kèm tệp video trực tiếp.",
                platform=self.platform,
            )

        body_content = zalo_html_to_plain_text(str(opts.get("body_text") or payload.body_text or ""))
        if not body_content:
            raise SocialAPIError(
                status_code=422,
                code="zalo_body_required",
                message="Nội dung bài viết Zalo OA không được để trống.",
                platform=self.platform,
            )

        title = derive_zalo_oa_title(
            opts.get("title") if isinstance(opts.get("title"), str) else None,
            payload.title,
            body_content,
        )
        if not title or len(title) > 150:
            raise SocialAPIError(
                status_code=422,
                code="zalo_title_required",
                message="Zalo OA bắt buộc tiêu đề bài viết từ 1 đến 150 ký tự.",
                platform=self.platform,
            )

        raw_opt_desc = opts.get("description")
        description = raw_opt_desc.strip() if isinstance(raw_opt_desc, str) else ""
        if not description:
            raise SocialAPIError(
                status_code=422,
                code="zalo_oa_description_required",
                message="Bài viết Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi xuất bản hoặc cập nhật. Vui lòng bổ sung Tóm tắt hoặc nhấn 'Tự trích từ nội dung'.",
                retryable=False,
                platform=self.platform,
            )
        if len(description) > 300:
            raise SocialAPIError(
                status_code=422,
                code="description_too_long",
                message="Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.",
                retryable=False,
                platform=self.platform,
            )

        image_assets = [m for m in payload.media if m.media_kind == "image"]
        explicit_cover = str(opts.get("cover_photo_url") or "").strip()
        body_images: list[tuple[MediaAssetRef, str]] = []
        used_first_asset_as_cover = False

        # F1 rule: When images are attached, image #1 (index 0) is ALWAYS the OA cover
        # and images #2..#10 are body images in exact saved order. An explicit_cover URL
        # is only used when no attached image assets are present, preventing any stale
        # cover_photo_url from overriding a reordered or replaced first image.
        if image_assets:
            first_image = image_assets[0]
            used_first_asset_as_cover = True
            raw_cover_url = first_image.public_url or build_public_media_url(
                first_image.bucket,
                first_image.filename,
                platform=self.platform,
            )
            cover_url = validate_public_https_url(raw_cover_url, field_name="cover_photo_url", platform=self.platform)
            for asset in image_assets[1:]:
                resolved_url = asset.public_url or build_public_media_url(
                    asset.bucket,
                    asset.filename,
                    platform=self.platform,
                )
                body_images.append((asset, resolved_url))
        elif explicit_cover:
            cover_url = validate_public_https_url(
                explicit_cover,
                field_name="cover_photo_url",
                platform=self.platform,
            )
        else:
            raise SocialAPIError(
                status_code=422,
                code="zalo_cover_required",
                message="Bài viết Zalo OA bắt buộc có ảnh bìa (cover) qua URL HTTPS công khai.",
                platform=self.platform,
            )

        paragraphs = [
            p.strip()
            for p in re.split(r"\n\s*\n+", body_content.replace("\r\n", "\n"))
            if p.strip()
        ]
        if not paragraphs:
            paragraphs = [body_content]

        body_blocks: list[dict[str, Any]] = [{"type": "text", "content": para} for para in paragraphs]

        raw_captions = opts.get("image_captions") if isinstance(opts.get("image_captions"), list) else []
        any_asset_has_caption = any(a.caption is not None for a in image_assets)
        caption_offset = 1 if (used_first_asset_as_cover and len(raw_captions) == len(image_assets)) else 0
        for idx, (asset, raw_img_url) in enumerate(body_images[:9]):
            valid_img_url = validate_public_https_url(raw_img_url, field_name="media_url", platform=self.platform)
            img_block: dict[str, Any] = {"type": "image", "url": valid_img_url}
            cap_clean = ""
            if asset.caption is not None:
                cap_clean = _collapse_inline_ws(asset.caption)[:300]
            elif not any_asset_has_caption:
                cap_idx = idx + caption_offset
                if cap_idx < len(raw_captions) and isinstance(raw_captions[cap_idx], str):
                    cap_clean = _collapse_inline_ws(raw_captions[cap_idx])[:300]
            if cap_clean:
                img_block["caption"] = cap_clean
            body_blocks.append(img_block)

        article: dict[str, Any] = {
            "type": "normal",
            "title": title,
            "description": description,
            "status": str(opts.get("status") or "show"),
            "comment": str(opts.get("comment") or "show"),
            "cover": {
                "cover_type": "photo",
                "photo_url": cover_url,
                "status": "show",
            },
            "body": body_blocks,
        }
        if opts.get("author"):
            article["author"] = str(opts["author"])[:50]
        return article

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        video_assets = [m for m in payload.media if m.media_kind == "video"]
        if video_assets:
            # Validate title, summary, and 16:9 cover BEFORE uploading video bytes to Zalo!
            self._build_video_article_body(payload, video_id="preflight_check")
            prep_res = self._upload_video_to_zalo(account, video_assets[0])
            if prep_res.status != "publishing" or not prep_res.provider_publish_id:
                return prep_res
            if callable(payload.checkpoint_fn):
                payload.checkpoint_fn(prep_res.provider_publish_id)
            return self.advance_video_publish(account, prep_res.provider_publish_id, payload)

        article = self._build_article_body(payload)
        resp = safe_provider_json_request(
            ZALO_ARTICLE_CREATE_URL,
            method="POST",
            headers={"access_token": account.access_token.get_secret_value()},
            json_body=article,
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            return PublishResult(
                status="failed",
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"zalo_http_{resp.status_code}",
                error_message="Zalo OA tạm thời quá tải hoặc lỗi máy chủ.",
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err in ZALO_PERMISSION_ERROR_CODES:
            return PublishResult(
                status="unsupported",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(
                    resp.data.get("message") or "Ứng dụng hoặc OA chưa được cấp quyền đăng bài viết Article.",
                    220,
                ),
            )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        verify_token = str(data.get("token") or "").strip()
        if err != 0 or not verify_token:
            return PublishResult(
                status="failed",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(resp.data.get("message") or "Zalo OA từ chối tạo bài viết.", 220),
            )
        return PublishResult(status="publishing", provider_publish_id=verify_token)

    def _confirm_oa_token_alive_for_not_found(self, token_val: str) -> bool:
        """Double-check OA access_token liveness via /v2.0/oa/getoa before treating not-found as remote deletion."""
        try:
            oa_resp = safe_provider_json_request(
                ZALO_OA_INFO_URL,
                method="GET",
                headers={"access_token": token_val},
                allowed_hosts=ZALO_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError:
            return False
        if oa_resp.status_code >= 400:
            return False
        return _parse_zalo_error_code(oa_resp.data, status_code=oa_resp.status_code) == 0

    def get_post_detail(
        self,
        account: SocialAccount,
        article_id: str,
        *,
        tolerate_errors: bool = False,
    ) -> dict[str, Any]:
        clean_id = str(article_id or "").strip()
        if not clean_id:
            if tolerate_errors:
                return {}
            raise SocialAPIError(422, "invalid_article_id", "Mã bài viết Zalo OA không hợp lệ.", platform=self.platform)
        if account.access_token is None:
            if tolerate_errors:
                return {}
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)

        token_val = account.access_token.get_secret_value()
        try:
            detail_resp = safe_provider_json_request(
                f"{ZALO_ARTICLE_DETAIL_URL}?{urllib.parse.urlencode({'id': clean_id})}",
                method="GET",
                headers={"access_token": token_val},
                allowed_hosts=ZALO_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError:
            if tolerate_errors:
                return {}
            raise

        err = _parse_zalo_error_code(detail_resp.data, status_code=detail_resp.status_code)
        raw_msg = str(detail_resp.data.get("message") or "").strip()
        msg_low = raw_msg.lower()

        if not tolerate_errors:
            self._check_zalo_token_error(err, raw_msg)
            if detail_resp.status_code == 429 or detail_resp.status_code >= 500:
                raise SocialAPIError(
                    status_code=502,
                    code="zalo_provider_unavailable",
                    message="Zalo OA tạm thời gián đoạn hoặc giới hạn tần suất khi đọc chi tiết bài viết.",
                    retryable=True,
                    platform=self.platform,
                )
            if err in ZALO_PERMISSION_ERROR_CODES or detail_resp.status_code == 403:
                raise SocialAPIError(
                    status_code=403,
                    code="permission_missing",
                    message=redact_sensitive_text(raw_msg or "Ứng dụng hoặc tài khoản thiếu quyền đọc bài viết Zalo OA.", 220),
                    retryable=False,
                    platform=self.platform,
                )
            is_explicit_deleted_code = err in {-20101, -20102} or (
                err in {-201, -202}
                and any(
                    phrase in msg_low
                    for phrase in ("not exist", "not found", "deleted", "removed", "không tồn tại", "đã bị xóa")
                )
            )
            if is_explicit_deleted_code:
                # Double-check OA token liveness before confirming remote deletion!
                if self._confirm_oa_token_alive_for_not_found(token_val):
                    return {
                        "id": clean_id,
                        "remote_deleted": True,
                        "present_fields": [],
                    }
                raise SocialAPIError(
                    status_code=502,
                    code=f"zalo_ambiguous_not_found_{err}",
                    message="Zalo OA báo không tìm thấy bài viết nhưng không xác minh được trạng thái tài khoản OA; không tự động xóa bài để an toàn dữ liệu.",
                    retryable=True,
                    platform=self.platform,
                )
            if err != 0:
                raise SocialAPIError(
                    status_code=502,
                    code=f"zalo_err_{err}",
                    message=redact_sensitive_text(
                        raw_msg or "Không đọc được chi tiết bài viết trên Zalo OA.",
                        220,
                    ),
                    retryable=False,
                    platform=self.platform,
                )
        elif err != 0 or detail_resp.status_code >= 400:
            return {}

        raw = detail_resp.data.get("data") if isinstance(detail_resp.data.get("data"), dict) else {}
        if not raw and not tolerate_errors:
            raise SocialAPIError(
                status_code=502,
                code="zalo_empty_detail",
                message="Zalo OA trả về dữ liệu bài viết rỗng không xác định; giữ nguyên dữ liệu cục bộ.",
                retryable=True,
                platform=self.platform,
            )

        present_fields: list[str] = []
        art_type = str(raw.get("type") or "normal").strip().lower()

        title_val: str | None = None
        if "title" in raw and raw["title"] is not None:
            present_fields.append("title")
            title_val = str(raw["title"]).strip()

        desc_val: str | None = None
        if "description" in raw:
            present_fields.append("description")
            desc_val = str(raw["description"] or "").strip()

        author_val: str | None = None
        if "author" in raw:
            present_fields.append("author")
            author_val = str(raw["author"] or "").strip()

        status_val: str | None = None
        if "status" in raw and raw["status"] is not None:
            raw_st = raw["status"]
            if raw_st in {"show", "hide"}:
                status_val = str(raw_st)
                present_fields.append("status")
            elif raw_st in {1, "1", True, "visible", "published"}:
                status_val = "show"
                present_fields.append("status")
            elif raw_st in {0, "0", False, "hidden"}:
                status_val = "hide"
                present_fields.append("status")

        comment_val: str | None = None
        if "comment" in raw and raw["comment"] is not None:
            raw_cm = str(raw["comment"]).strip().lower()
            if raw_cm in {"show", "hide"}:
                comment_val = raw_cm
                present_fields.append("comment")

        link_val: str | None = None
        if "link" in raw or "url" in raw:
            present_fields.append("external_url")
            link_val = str(raw.get("link") or raw.get("url") or "").strip() or None

        body_text_val: str | None = None
        remote_images: list[dict[str, Any]] = []
        remote_video_id: str | None = None
        remote_video_avatar_url: str | None = None

        if art_type == "video":
            if isinstance(raw.get("video_id"), str) and raw["video_id"].strip():
                remote_video_id = raw["video_id"].strip()
                present_fields.append("video")
            raw_avatar = raw.get("avatar")
            if isinstance(raw_avatar, str) and raw_avatar.strip():
                remote_video_avatar_url = raw_avatar.strip()
                present_fields.append("video_cover")
            elif isinstance(raw.get("cover"), dict):
                cov = raw["cover"]
                if isinstance(cov.get("video_id"), str) and cov["video_id"].strip() and not remote_video_id:
                    remote_video_id = cov["video_id"].strip()
                    present_fields.append("video")
                if isinstance(cov.get("photo_url"), str) and cov["photo_url"].strip():
                    remote_video_avatar_url = cov["photo_url"].strip()
                    present_fields.append("video_cover")
        else:
            cover_obj = raw.get("cover")
            if isinstance(cover_obj, dict):
                present_fields.append("cover")
                c_url = str(cover_obj.get("photo_url") or "").strip()
                if c_url:
                    remote_images.append({"url": c_url, "caption": None, "is_cover": True})

            raw_body = raw.get("body")
            if isinstance(raw_body, list):
                present_fields.append("body")
                text_paras: list[str] = []
                for blk in raw_body:
                    if not isinstance(blk, dict):
                        continue
                    btype = str(blk.get("type") or "").strip().lower()
                    if btype == "text":
                        txt = zalo_html_to_plain_text(str(blk.get("content") or ""))
                        if txt:
                            text_paras.append(txt)
                    elif btype == "image":
                        i_url = str(blk.get("url") or "").strip()
                        i_cap = _collapse_inline_ws(str(blk.get("caption") or ""))[:300] or None
                        if i_url:
                            remote_images.append({"url": i_url, "caption": i_cap, "is_cover": False})
                body_text_val = "\n\n".join(text_paras)

        return {
            "id": str(raw.get("id") or clean_id).strip(),
            "remote_deleted": False,
            "present_fields": present_fields,
            "type": art_type,
            "title": title_val,
            "description": desc_val,
            "author": author_val,
            "body_text": body_text_val,
            "status": status_val,
            "comment": comment_val,
            "external_url": link_val,
            "remote_images": remote_images,
            "remote_video_id": remote_video_id,
            "remote_video_avatar_url": remote_video_avatar_url,
            "create_date": raw.get("create_date"),
            "update_date": raw.get("update_date"),
            "total_view": int(raw["total_view"]) if isinstance(raw.get("total_view"), int) else None,
            "total_share": int(raw["total_share"]) if isinstance(raw.get("total_share"), int) else None,
        }

    def list_posts(
        self,
        account: SocialAccount,
        *,
        offset: int = 0,
        limit: int = 10,
        article_type: str = "normal",
    ) -> dict[str, Any]:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        clean_type = str(article_type or "normal").strip().lower()
        if clean_type not in {"normal", "video"}:
            raise SocialAPIError(
                status_code=422,
                code="invalid_article_type",
                message="Loại bài viết Zalo OA (article_type) chỉ nhận 'normal' hoặc 'video'.",
                platform=self.platform,
            )
        clean_offset = max(0, min(10000, int(offset)))
        clean_limit = max(1, min(10, int(limit)))
        query = urllib.parse.urlencode({"offset": clean_offset, "limit": clean_limit, "type": clean_type})

        resp = safe_provider_json_request(
            f"{ZALO_ARTICLE_SLICE_URL}?{query}",
            method="GET",
            headers={"access_token": account.access_token.get_secret_value()},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise SocialAPIError(
                status_code=502,
                code="zalo_provider_unavailable",
                message="Zalo OA tạm thời quá tải hoặc gián đoạn khi tải danh sách bài viết.",
                retryable=True,
                platform=self.platform,
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err in ZALO_PERMISSION_ERROR_CODES:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message=redact_sensitive_text(
                    resp.data.get("message") or "Ứng dụng hoặc OA chưa cấp quyền đọc danh sách bài viết.",
                    220,
                ),
                retryable=False,
                platform=self.platform,
            )
        if err != 0:
            raise SocialAPIError(
                status_code=502,
                code=f"zalo_err_{err}",
                message=redact_sensitive_text(
                    resp.data.get("message") or "Không tải được danh sách bài viết Zalo OA.",
                    220,
                ),
                retryable=False,
                platform=self.platform,
            )

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        raw_medias = data.get("medias") if isinstance(data.get("medias"), list) else []
        try:
            total_count = max(0, int(data.get("total") if data.get("total") is not None else len(raw_medias)))
        except (TypeError, ValueError):
            total_count = len(raw_medias)

        items: list[dict[str, Any]] = []
        for entry in raw_medias[:clean_limit]:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("id") or "").strip()
            if not item_id:
                continue
            link = str(entry.get("link") or entry.get("url") or "").strip() or None
            items.append(
                {
                    "id": item_id,
                    "title": redact_sensitive_text(entry.get("title") or "", 200) or None,
                    "type": str(entry.get("type") or clean_type).strip()[:32],
                    "status": str(entry.get("status") or "").strip()[:32] or None,
                    "thumb": str(entry.get("thumb") or "").strip()[:500] or None,
                    "external_url": link,
                    "create_date": entry.get("create_date"),
                    "update_date": entry.get("update_date"),
                    "total_view": int(entry["total_view"]) if isinstance(entry.get("total_view"), int) else None,
                    "total_share": int(entry["total_share"]) if isinstance(entry.get("total_share"), int) else None,
                }
            )
        return {
            "platform": self.platform,
            "article_type": clean_type,
            "offset": clean_offset,
            "limit": clean_limit,
            "total": total_count,
            "items": items,
        }

    def get_activity_metrics(self, account: SocialAccount, *, limit: int = 200) -> dict[str, Any]:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        token_val = account.access_token.get_secret_value()

        oa_resp = safe_provider_json_request(
            ZALO_OA_INFO_URL,
            method="GET",
            headers={"access_token": token_val},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        oa_err = _parse_zalo_error_code(oa_resp.data, status_code=oa_resp.status_code)
        self._check_zalo_token_error(oa_err, oa_resp.data.get("message"))
        oa_data = oa_resp.data.get("data") if (oa_err == 0 and isinstance(oa_resp.data.get("data"), dict)) else {}

        followers_count = 0
        raw_followers = oa_data.get("num_follower")
        if raw_followers is not None:
            try:
                followers_count = max(0, int(raw_followers))
            except (TypeError, ValueError):
                followers_count = 0

        posts_out: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        target_normal = max(1, min(250, int(limit)))
        target_video = max(10, min(60, int(limit) // 3))
        for art_type, max_items in (("normal", target_normal), ("video", target_video)):
            fetched_for_type = 0
            offset = 0
            while fetched_for_type < max_items:
                # Zalo OpenAPI v2.0 /article/getslice enforces limit <= 10 per page!
                page_limit = min(10, max_items - fetched_for_type)
                try:
                    slice_res = self.list_posts(
                        account,
                        offset=offset,
                        limit=page_limit,
                        article_type=art_type,
                    )
                except SocialAPIError as exc:
                    if exc.code == "zalo_token_expired":
                        raise
                    break
                page_items = slice_res.get("items") or []
                if not page_items:
                    break
                for it in page_items:
                    ext_id = str(it.get("id") or "").strip()
                    if not ext_id or ext_id in seen_ids:
                        continue
                    seen_ids.add(ext_id)
                    views_val = max(0, int(it.get("total_view") or 0))
                    shares_val = max(0, int(it.get("total_share") or 0))
                    posts_out.append(
                        {
                            "external_post_id": ext_id,
                            "post_type": art_type,
                            "status": it.get("status") or "show",
                            "title": it.get("title") or f"Bài viết Zalo OA #{ext_id}",
                            "thumb_url": it.get("thumb"),
                            "external_url": it.get("external_url"),
                            "raw_created_at": it.get("create_date"),
                            "views": views_val,
                            "reactions": 0,
                            "comments": 0,
                            "shares": shares_val,
                            "reactions_breakdown": {
                                "like": 0,
                                "love": 0,
                                "haha": 0,
                                "wow": 0,
                                "sad": 0,
                                "angry": 0,
                            },
                        }
                    )
                fetched_for_type += len(page_items)
                offset += len(page_items)
                total_avail = int(slice_res.get("total") or 0)
                if len(page_items) < page_limit or (total_avail > 0 and offset >= total_avail):
                    break

        return {
            "followers_count": followers_count,
            "likes_or_fans_count": followers_count,
            "talking_about_count": 0,
            "is_verified": bool(oa_data.get("is_verified")),
            "posts": posts_out,
            "notes": [
                "Zalo OpenAPI v2.0 cung cấp số người quan tâm OA (num_follower), Lượt xem (total_view) và Lượt chia sẻ (total_share) cho từng bài viết & video; API bài viết không trả trường thả cảm xúc.",
            ],
        }

    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        resp = safe_provider_json_request(
            ZALO_ARTICLE_VERIFY_URL,
            method="POST",
            headers={"access_token": account.access_token.get_secret_value()},
            json_body={"token": provider_id},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code >= 500 or resp.status_code == 429:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))

        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        article_id = str(data.get("id") or "").strip()
        if err == 0 and article_id:
            detail = self.get_post_detail(account, article_id, tolerate_errors=True)
            link = detail.get("external_url") if isinstance(detail, dict) else None
            return PublishResult(
                status="published",
                external_post_id=article_id,
                external_url=link,
                provider_publish_id=provider_id,
            )

        raw_msg = str(resp.data.get("message") or "").strip()
        msg_lower = raw_msg.lower()
        is_pending = (
            (err == 0 and not article_id)
            or err in ZALO_PENDING_VERIFY_CODES
            or any(keyword in msg_lower for keyword in _ZALO_PENDING_KEYWORDS)
        )
        if is_pending:
            return PublishResult(
                status="publishing",
                provider_publish_id=provider_id,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )

        return PublishResult(
            status="failed",
            provider_publish_id=provider_id,
            retryable=False,
            error_code=f"zalo_verify_err_{err}",
            error_message=redact_sensitive_text(raw_msg or "Không xác nhận được bài viết Zalo OA.", 220),
        )

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu access token Zalo OA.")
        opts = payload.platform_options or {}
        has_video = any(m.media_kind == "video" for m in payload.media) or bool(str(opts.get("remote_video_id") or "").strip())
        if has_video:
            vid_id = str(opts.get("remote_video_id") or "").strip()
            if not vid_id:
                detail = self.get_post_detail(account, post_id, tolerate_errors=True)
                vid_id = str((detail or {}).get("remote_video_id") or "").strip()
            if not vid_id:
                return ActionResult(
                    status="failed",
                    code="zalo_remote_video_id_missing",
                    message="Không đọc được mã video_id của bài Zalo OA từ xa; hãy bấm Đồng bộ bài viết trước khi gửi cập nhật.",
                    retryable=False,
                )
            article = self._build_video_article_body(payload, video_id=vid_id)
        else:
            article = self._build_article_body(payload)
        article["id"] = post_id
        resp = safe_provider_json_request(
            ZALO_ARTICLE_UPDATE_URL,
            method="POST",
            headers={"access_token": account.access_token.get_secret_value()},
            json_body=article,
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            return ActionResult(
                status="failed",
                code=f"zalo_http_{resp.status_code}",
                message="Zalo OA tạm thời quá tải khi cập nhật bài viết.",
                retryable=True,
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err == 0:
            return ActionResult(status="succeeded", code="updated", message="Đã cập nhật bài viết Zalo OA.")
        if err in ZALO_PERMISSION_ERROR_CODES:
            return ActionResult(
                status="unsupported",
                code="unsupported",
                message="Ứng dụng hoặc OA chưa được cấp quyền cập nhật bài viết; hãy chỉnh sửa trong Zalo OA Manager.",
                retryable=False,
            )
        return ActionResult(
            status="failed",
            code=f"zalo_err_{err}",
            message=redact_sensitive_text(resp.data.get("message") or "Zalo OA không cho phép cập nhật bài viết.", 220),
            retryable=False,
        )

    def delete(self, account: SocialAccount, post_id: str) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu access token Zalo OA.")
        resp = safe_provider_json_request(
            ZALO_ARTICLE_REMOVE_URL,
            method="POST",
            headers={"access_token": account.access_token.get_secret_value()},
            json_body={"id": post_id},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            return ActionResult(
                status="failed",
                code=f"zalo_http_{resp.status_code}",
                message="Zalo OA tạm thời quá tải khi xóa bài viết.",
                retryable=True,
            )
        err = _parse_zalo_error_code(resp.data, status_code=resp.status_code)
        self._check_zalo_token_error(err, resp.data.get("message"))
        if err == 0:
            return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài viết Zalo OA.")
        if err in ZALO_PERMISSION_ERROR_CODES:
            return ActionResult(
                status="unsupported",
                code="unsupported",
                message="Ứng dụng hoặc OA chưa được cấp quyền xóa bài viết; hãy xóa trực tiếp trong Zalo OA Manager.",
                retryable=False,
            )
        return ActionResult(
            status="failed",
            code=f"zalo_err_{err}",
            message=redact_sensitive_text(resp.data.get("message") or "Không xóa được bài viết Zalo OA.", 220),
            retryable=False,
        )
