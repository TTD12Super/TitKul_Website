from __future__ import annotations

import os
from pathlib import Path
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
    safe_provider_json_request,
)
from social_security import SocialAPIError, redact_sensitive_text, utc_now


TIKTOK_ALLOWED_HOSTS = frozenset({"open.tiktokapis.com", "www.tiktok.com"})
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


def _url_matches_verified_prefix(url: str, prefixes: tuple[str, ...]) -> bool:
    if not is_public_https_url(url) or not prefixes:
        return False
    return any(url.startswith(prefix) for prefix in prefixes)


class TikTokProvider:
    platform = "tiktok"
    uses_pkce = True

    def _credentials(self) -> tuple[str, str]:
        return os.getenv("TIKTOK_CLIENT_KEY", "").strip(), os.getenv("TIKTOK_CLIENT_SECRET", "").strip()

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

    def _requested_scopes(self) -> tuple[str, ...]:
        raw = os.getenv("TIKTOK_OAUTH_SCOPES", "").strip()
        if not raw:
            return TIKTOK_DEFAULT_SCOPES
        allowed = {"user.info.basic", "video.publish", "video.upload", "video.list", "video.manage"}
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
        can_video = bool(has_publish and verified_prefixes)

        warnings: list[str] = []
        if not configured:
            warnings.append("Thiếu cấu hình TIKTOK_CLIENT_KEY hoặc TIKTOK_CLIENT_SECRET.")
        if not audit_approved:
            warnings.append(
                "Ứng dụng TikTok chưa qua audit (TIKTOK_APP_AUDIT_APPROVED=false): đăng trực tiếp chỉ hỗ trợ chế độ riêng tư (SELF_ONLY) hoặc gửi bản nháp vào hộp thư."
            )
        if not verified_prefixes:
            warnings.append(
                "Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES HTTPS đã xác minh trong TikTok Developer Portal; không thể PULL_FROM_URL cho ảnh/video."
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
            can_upload_draft=bool(has_upload and verified_prefixes),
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
                "Khởi tạo publish chỉ trả publish_id; cần poll /v2/post/publish/status/fetch/ tới khi hoàn tất.",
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

    def _parse_token_response(self, data: dict[str, Any], status_code: int) -> TokenResult:
        access_token = str(data.get("access_token") or "").strip()
        if status_code >= 400 or not access_token:
            err_msg = redact_sensitive_text(
                data.get("error_description") or data.get("error") or "TikTok OAuth không cấp được access token.",
                180,
            )
            raise SocialAPIError(
                status_code=502,
                code="tiktok_oauth_failed",
                message=err_msg,
                retryable=status_code >= 500,
                platform=self.platform,
            )
        refresh_token = str(data.get("refresh_token") or "").strip()
        open_id = str(data.get("open_id") or "").strip()
        raw_scope = str(data.get("scope") or "").strip()
        scopes = tuple(s.strip() for s in raw_scope.split(",") if s.strip())
        now = utc_now()
        try:
            expires_in = max(60, int(data.get("expires_in") or 86400))
        except (TypeError, ValueError):
            expires_in = 86400
        try:
            refresh_expires_in = max(3600, int(data.get("refresh_expires_in") or 31536000))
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
        return self._parse_token_response(resp.data, resp.status_code)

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
        return self._parse_token_response(resp.data, resp.status_code)

    def query_creator_info(self, token: SecretStr) -> dict[str, Any]:
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/post/creator_info/query/",
            method="POST",
            headers={"Authorization": f"Bearer {token.get_secret_value()}"},
            json_body={},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        return data

    def get_account(self, token: SecretStr) -> AccountInfo:
        resp = safe_provider_json_request(
            f"{TIKTOK_API_BASE_URL}/v2/user/info/?fields=open_id,display_name",
            method="GET",
            headers={"Authorization": f"Bearer {token.get_secret_value()}"},
            allowed_hosts=TIKTOK_ALLOWED_HOSTS,
            platform=self.platform,
        )
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        user = data.get("user") if isinstance(data.get("user"), dict) else {}
        open_id = str(user.get("open_id") or "").strip()
        if resp.status_code >= 400 or not open_id:
            raise SocialAPIError(
                status_code=502,
                code="tiktok_user_lookup_failed",
                message="Không đọc được thông tin tài khoản TikTok sau khi xác thực.",
                retryable=resp.status_code >= 500,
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
                privacy_opts = cinfo.get("privacy_level_options")
                if isinstance(privacy_opts, list):
                    creator_meta["privacy_level_options"] = [str(p) for p in privacy_opts if isinstance(p, str)]
                if cinfo.get("creator_nickname"):
                    creator_meta["creator_nickname"] = str(cinfo["creator_nickname"])[:120]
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
            "disable_comment",
            "disable_duet",
            "disable_stitch",
            "auto_add_music",
            "photo_cover_index",
            "media_urls",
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
            cleaned["media_type"] = inferred_type
        elif media:
            kinds = {str(m.get("media_kind")) for m in media}
            inferred_type = "VIDEO" if "video" in kinds else "PHOTO"
            cleaned["media_type"] = inferred_type

        privacy = payload.get("privacy_level")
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
                and priv_val == "PUBLIC_TO_EVERYONE"
                and not env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="tiktok_unaudited_public_blocked",
                    message="Ứng dụng TikTok chưa qua audit (TIKTOK_APP_AUDIT_APPROVED=false); không thể đăng trực tiếp ở chế độ PUBLIC_TO_EVERYONE.",
                    retryable=False,
                    platform=self.platform,
                )
            cleaned["privacy_level"] = priv_val

        # Validate PHOTO media formats and verified prefixes strictly!
        verified_prefixes = get_verified_tiktok_prefixes()
        if inferred_type == "PHOTO":
            photo_items = [m for m in media if m.get("media_kind") == "image"]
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
            elif photo_items:
                if not verified_prefixes:
                    raise SocialAPIError(
                        status_code=409,
                        code="tiktok_unverified_media_domain",
                        message="Chưa cấu hình TIKTOK_VERIFIED_MEDIA_PREFIXES đã xác minh cho ảnh TikTok PHOTO.",
                        platform=self.platform,
                    )
                for item in photo_items:
                    item_ext = Path(str(item["filename"])).suffix.lower()
                    check_bucket = "social" if item_ext == ".png" else str(item["bucket"])
                    check_name = "tt_converted.jpg" if item_ext == ".png" else str(item["filename"])
                    candidate_url = build_public_media_url(check_bucket, check_name, platform=self.platform)
                    if not _url_matches_verified_prefix(candidate_url, verified_prefixes):
                        raise SocialAPIError(
                            status_code=409,
                            code="tiktok_unverified_media_domain",
                            message="SOCIAL_MEDIA_PUBLIC_BASE_URL chưa khớp với prefix đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                            platform=self.platform,
                        )

        for str_key, limit in (("title", 90), ("caption", 2200)):
            if str_key in payload and payload[str_key] is not None:
                if not isinstance(payload[str_key], str) or len(payload[str_key].strip()) > limit:
                    raise SocialAPIError(
                        status_code=422,
                        code=f"invalid_{str_key}",
                        message=f"Trường {str_key} của TikTok vượt giới hạn {limit} ký tự.",
                        platform=self.platform,
                    )
                cleaned[str_key] = payload[str_key].strip()

        for bool_key in ("disable_comment", "disable_duet", "disable_stitch", "auto_add_music"):
            if bool_key in payload and payload[bool_key] is not None:
                if not isinstance(payload[bool_key], bool):
                    raise SocialAPIError(
                        status_code=422,
                        code="invalid_boolean_option",
                        message=f"Trường {bool_key} của TikTok phải là kiểu boolean.",
                        platform=self.platform,
                    )
                cleaned[bool_key] = payload[bool_key]

        if "photo_cover_index" in payload and payload["photo_cover_index"] is not None:
            idx = payload["photo_cover_index"]
            if isinstance(idx, bool) or not isinstance(idx, int) or not (0 <= idx <= 34):
                raise SocialAPIError(422, "invalid_photo_cover_index", "photo_cover_index không hợp lệ.", platform=self.platform)
            cleaned["photo_cover_index"] = idx

        return cleaned

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token TikTok.", platform=self.platform)

        opts = payload.platform_options or {}
        post_mode = str(opts.get("post_mode") or "DIRECT_POST").upper()
        privacy = str(opts.get("privacy_level") or "").upper()
        audit_approved = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        verified_prefixes = get_verified_tiktok_prefixes()

        if post_mode == "DIRECT_POST":
            if "video.publish" not in account.granted_scopes:
                raise SocialAPIError(409, "permission_missing", "Thiếu quyền video.publish trên TikTok.", platform=self.platform)
            if not privacy or privacy not in TIKTOK_PRIVACY_LEVELS:
                raise SocialAPIError(422, "privacy_required", "Đăng trực tiếp lên TikTok bắt buộc chọn privacy_level.", platform=self.platform)
            if privacy == "PUBLIC_TO_EVERYONE" and not audit_approved:
                raise SocialAPIError(
                    409,
                    "tiktok_unaudited_public_blocked",
                    "Ứng dụng TikTok chưa qua audit; không được đăng trực tiếp ở chế độ công khai.",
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
        photos = [m for m in payload.media if m.media_kind == "image"]
        caption = str(opts.get("caption") or payload.body_text or "").strip()[:2200]
        auth_headers = {"Authorization": f"Bearer {account.access_token.get_secret_value()}"}

        if videos:
            vid = videos[0]
            vid_url = vid.public_url or build_public_media_url(vid.bucket, vid.filename, platform=self.platform)
            if not _url_matches_verified_prefix(vid_url, verified_prefixes):
                raise SocialAPIError(
                    409,
                    "tiktok_unverified_media_domain",
                    "URL video không thuộc domain HTTPS đã xác minh trong TIKTOK_VERIFIED_MEDIA_PREFIXES.",
                    platform=self.platform,
                )
            if post_mode == "DIRECT_POST":
                endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/video/init/"
                body: dict[str, Any] = {
                    "post_info": {
                        "title": caption,
                        "privacy_level": privacy,
                        "disable_comment": bool(opts.get("disable_comment", False)),
                        "disable_duet": bool(opts.get("disable_duet", False)),
                        "disable_stitch": bool(opts.get("disable_stitch", False)),
                    },
                    "source_info": {"source": "PULL_FROM_URL", "video_url": vid_url},
                }
            else:
                endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/inbox/video/init/"
                body = {"source_info": {"source": "PULL_FROM_URL", "video_url": vid_url}}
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
            endpoint = f"{TIKTOK_API_BASE_URL}/v2/post/publish/content/init/"
            post_info: dict[str, Any] = {
                "title": str(opts.get("title") or payload.title or "")[:90],
                "description": caption,
            }
            if post_mode == "DIRECT_POST":
                post_info["privacy_level"] = privacy
                post_info["disable_comment"] = bool(opts.get("disable_comment", False))
                post_info["auto_add_music"] = bool(opts.get("auto_add_music", True))
            body = {
                "post_info": post_info,
                "source_info": {
                    "source": "PULL_FROM_URL",
                    "photo_cover_index": int(opts.get("photo_cover_index", 0)),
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
        err_code = str(err_obj.get("code") or "ok")
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        publish_id = str(data.get("publish_id") or "").strip()

        if resp.status_code >= 400 or err_code != "ok" or not publish_id:
            retryable = resp.status_code in {429, 500, 502, 503, 504} or err_code in {"rate_limit_exceeded", "internal_error"}
            return PublishResult(
                status="failed",
                retryable=retryable,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"tiktok_{err_code}",
                error_message=redact_sensitive_text(err_obj.get("message") or "TikTok từ chối khởi tạo lệnh đăng bài.", 220),
            )

        # HTTP 200 on init is NEVER considered final published; must poll status/fetch!
        return PublishResult(status="publishing", provider_publish_id=publish_id)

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
        err_code = str(err_obj.get("code") or "ok")
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        status_text = str(data.get("status") or "").upper()

        if resp.status_code >= 500 or resp.status_code == 429:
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
            ext_id = str(post_ids[0]) if isinstance(post_ids, list) and post_ids else provider_id
            return PublishResult(
                status="published",
                external_post_id=ext_id,
                provider_publish_id=provider_id,
            )
        if status_text == "SEND_TO_USER_INBOX":
            return PublishResult(
                status="queued_in_inbox",
                provider_publish_id=provider_id,
            )
        if status_text in {"PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD"}:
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
        return ActionResult(
            status="manual_required",
            code="manual_required",
            message="Hãy chỉnh sửa trực tiếp bài đăng trong ứng dụng TikTok.",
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
        return ActionResult(
            status="manual_required",
            code="manual_required",
            message="Hãy xác nhận xóa bài trực tiếp trong ứng dụng TikTok.",
            retryable=False,
        )
