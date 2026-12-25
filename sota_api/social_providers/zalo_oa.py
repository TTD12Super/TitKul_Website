from __future__ import annotations

import os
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
    validate_public_https_url,
)
from social_security import SocialAPIError, redact_sensitive_text, utc_now


ZALO_ALLOWED_HOSTS = frozenset({"oauth.zaloapp.com", "openapi.zalo.me"})
ZALO_OAUTH_PERMISSION_URL = "https://oauth.zaloapp.com/v4/oa/permission"
ZALO_OAUTH_TOKEN_URL = "https://oauth.zaloapp.com/v4/oa/access_token"
ZALO_OA_INFO_URL = "https://openapi.zalo.me/v2.0/oa/getoa"
ZALO_ARTICLE_CREATE_URL = "https://openapi.zalo.me/v2.0/article/create"
ZALO_ARTICLE_VERIFY_URL = "https://openapi.zalo.me/v2.0/article/verify"
ZALO_ARTICLE_DETAIL_URL = "https://openapi.zalo.me/v2.0/article/getdetail"
ZALO_ARTICLE_UPDATE_URL = "https://openapi.zalo.me/v2.0/article/update"
ZALO_ARTICLE_REMOVE_URL = "https://openapi.zalo.me/v2.0/article/remove"


class ZaloOAProvider:
    platform = "zalo_oa"
    uses_pkce = True

    def _credentials(self) -> tuple[str, str]:
        app_id = os.getenv("ZALO_APP_ID", "").strip()
        app_secret = os.getenv("ZALO_APP_SECRET", "").strip()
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

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        app_id, app_secret = self._credentials()
        configured = bool(app_id and app_secret)
        media_base = get_social_media_public_base_url()
        scopes = tuple(account.granted_scopes) if account else ()

        warnings: list[str] = []
        if not configured:
            warnings.append("Thiếu cấu hình ZALO_APP_ID hoặc ZALO_APP_SECRET.")
        if not media_base:
            warnings.append("Cần cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS để cung cấp ảnh bìa bài viết Zalo OA.")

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
            can_publish_video=False,
            can_upload_draft=False,
            can_poll_status=can_publish,
            can_list_posts=False,
            can_edit_post=can_publish,
            can_delete_post=can_publish,
            delete_mode="api" if can_publish else "unsupported",
            required_scopes=("oa.article.manage",),
            granted_scopes=scopes,
            warnings=tuple(warnings),
            notes=(
                "Bài viết Zalo OA (Article v2) yêu cầu tiêu đề (<=150 ký tự), mô tả tóm tắt (<=300 ký tự) và URL ảnh bìa HTTPS.",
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

    def _parse_token_response(self, data: dict[str, Any]) -> TokenResult:
        access_token = str(data.get("access_token") or "").strip()
        if not access_token:
            err_name = redact_sensitive_text(data.get("error_name") or data.get("error_reason") or "oauth_exchange_failed", 80)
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
        return self._parse_token_response(resp.data)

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
        return self._parse_token_response(resp.data)

    def get_account(self, token: SecretStr) -> AccountInfo:
        resp = safe_provider_json_request(
            ZALO_OA_INFO_URL,
            method="GET",
            headers={"access_token": token.get_secret_value()},
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_code = resp.data.get("error", 0)
        info = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        oa_id = str(info.get("oa_id") or "").strip()
        if resp.status_code >= 400 or int(err_code or 0) != 0 or not oa_id:
            raise SocialAPIError(
                status_code=502,
                code="zalo_oa_lookup_failed",
                message="Không đọc được thông tin Zalo Official Account từ OpenAPI.",
                retryable=resp.status_code >= 500,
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
        allowed_keys = {"title", "description", "author", "cover_photo_url", "status", "comment", "body_text"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise SocialAPIError(
                status_code=422,
                code="invalid_platform_payload",
                message=f"Cấu hình Zalo OA chứa trường không hợp lệ: {', '.join(sorted(unknown)[:5])}.",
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
            if not isinstance(raw_desc, str):
                raise SocialAPIError(422, "invalid_description", "Mô tả bài viết Zalo OA phải là chuỗi văn bản.", platform=self.platform)
            desc = raw_desc.strip()
            if len(desc) > 300:
                raise SocialAPIError(422, "description_too_long", "Mô tả tóm tắt bài viết Zalo OA tối đa 300 ký tự.", platform=self.platform)
            cleaned["description"] = desc

        raw_author = payload.get("author")
        if raw_author is not None:
            if not isinstance(raw_author, str) or len(raw_author.strip()) > 50:
                raise SocialAPIError(422, "invalid_author", "Tên tác giả bài Zalo OA tối đa 50 ký tự.", platform=self.platform)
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
            cleaned["body_text"] = payload["body_text"].strip()

        return cleaned

    def _build_article_body(self, payload: PublishPayload) -> dict[str, Any]:
        opts = payload.platform_options or {}
        title = str(opts.get("title") or payload.title or "").strip()
        if not title or len(title) > 150:
            raise SocialAPIError(
                status_code=422,
                code="zalo_title_required",
                message="Zalo OA bắt buộc tiêu đề bài viết từ 1 đến 150 ký tự.",
                platform=self.platform,
            )

        body_content = str(opts.get("body_text") or payload.body_text or "").strip()
        if not body_content:
            raise SocialAPIError(
                status_code=422,
                code="zalo_body_required",
                message="Nội dung bài viết Zalo OA không được để trống.",
                platform=self.platform,
            )

        description = str(opts.get("description") or "").strip()
        if not description or len(description) > 300:
            raise SocialAPIError(
                status_code=422,
                code="zalo_description_required",
                message="Zalo OA bắt buộc mô tả tóm tắt (description) từ 1 đến 300 ký tự.",
                platform=self.platform,
            )

        cover_url = str(opts.get("cover_photo_url") or "").strip()
        if not cover_url:
            first_image = next((m for m in payload.media if m.media_kind == "image"), None)
            if first_image is not None:
                cover_url = first_image.public_url or build_public_media_url(
                    first_image.bucket, first_image.filename, platform=self.platform
                )
        if not cover_url:
            raise SocialAPIError(
                status_code=422,
                code="zalo_cover_required",
                message="Bài viết Zalo OA bắt buộc có ảnh bìa (cover) qua URL HTTPS công khai.",
                platform=self.platform,
            )
        cover_url = validate_public_https_url(cover_url, field_name="cover_photo_url", platform=self.platform)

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
            "body": [{"type": "text", "content": body_content}],
        }
        if opts.get("author"):
            article["author"] = str(opts["author"])[:50]
        return article

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu access token Zalo OA.", platform=self.platform)
        article = self._build_article_body(payload)
        resp = safe_provider_json_request(
            ZALO_ARTICLE_CREATE_URL,
            method="POST",
            headers={"access_token": account.access_token.get_secret_value()},
            json_body=article,
            allowed_hosts=ZALO_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err = int(resp.data.get("error") or 0)
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        verify_token = str(data.get("token") or "").strip()
        if resp.status_code == 429 or resp.status_code >= 500:
            return PublishResult(
                status="failed",
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
                error_code=f"zalo_http_{resp.status_code}",
                error_message="Zalo OA tạm thời quá tải hoặc lỗi máy chủ.",
            )
        if err != 0 or not verify_token:
            return PublishResult(
                status="failed",
                retryable=False,
                error_code=f"zalo_err_{err}",
                error_message=redact_sensitive_text(resp.data.get("message") or "Zalo OA từ chối tạo bài viết.", 220),
            )
        return PublishResult(status="publishing", provider_publish_id=verify_token)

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
        err = int(resp.data.get("error") or 0)
        data = resp.data.get("data") if isinstance(resp.data.get("data"), dict) else {}
        article_id = str(data.get("id") or "").strip()
        if err == 0 and article_id:
            detail_resp = safe_provider_json_request(
                f"{ZALO_ARTICLE_DETAIL_URL}?{urllib.parse.urlencode({'id': article_id})}",
                method="GET",
                headers={"access_token": account.access_token.get_secret_value()},
                allowed_hosts=ZALO_ALLOWED_HOSTS,
                platform=self.platform,
            )
            detail_data = detail_resp.data.get("data") if isinstance(detail_resp.data.get("data"), dict) else {}
            link = str(detail_data.get("link") or detail_data.get("url") or "").strip() or None
            return PublishResult(
                status="published",
                external_post_id=article_id,
                external_url=link,
                provider_publish_id=provider_id,
            )
        if resp.status_code >= 500 or resp.status_code == 429:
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
            error_message=redact_sensitive_text(resp.data.get("message") or "Không xác nhận được bài viết Zalo OA.", 220),
        )

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu access token Zalo OA.")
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
        err = int(resp.data.get("error") or 0)
        if err == 0:
            return ActionResult(status="succeeded", code="updated", message="Đã cập nhật bài viết Zalo OA.")
        return ActionResult(
            status="failed",
            code=f"zalo_err_{err}",
            message=redact_sensitive_text(resp.data.get("message") or "Zalo OA không cho phép cập nhật bài viết.", 220),
            retryable=resp.status_code >= 500,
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
        err = int(resp.data.get("error") or 0)
        if err == 0:
            return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài viết Zalo OA.")
        if err in {-201, -213, -230}:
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
            retryable=resp.status_code >= 500,
        )
