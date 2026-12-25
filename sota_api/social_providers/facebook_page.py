from __future__ import annotations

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
    env_bool,
    get_social_media_public_base_url,
    safe_provider_json_request,
    validate_public_https_url,
)
from social_security import SocialAPIError, redact_sensitive_text, utc_now


META_ALLOWED_HOSTS = frozenset({"graph.facebook.com", "www.facebook.com"})
META_DIALOG_OAUTH_URL = "https://www.facebook.com/v21.0/dialog/oauth"
META_GRAPH_BASE_URL = "https://graph.facebook.com/v21.0"
META_REQUIRED_SCOPES = ("pages_show_list", "pages_read_engagement", "pages_manage_posts")
META_MANUAL_DELETE_MESSAGE = (
    "Meta giới hạn xóa bài qua API; hãy mở link bài trong Meta Business Suite để xóa thủ công."
)
META_ID_RE = re.compile(r"^[0-9A-Za-z_:-]{1,128}$")


class FacebookPageProvider:
    platform = "facebook_page"
    uses_pkce = False

    def _credentials(self) -> tuple[str, str]:
        return os.getenv("META_APP_ID", "").strip(), os.getenv("META_APP_SECRET", "").strip()

    def _require_credentials(self) -> tuple[str, str]:
        app_id, app_secret = self._credentials()
        if not app_id or not app_secret:
            raise SocialAPIError(
                status_code=503,
                code="provider_not_configured",
                message="Chưa cấu hình META_APP_ID và META_APP_SECRET cho Facebook Page.",
                retryable=False,
                platform=self.platform,
            )
        return app_id, app_secret

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        app_id, app_secret = self._credentials()
        configured = bool(app_id and app_secret)
        delete_api_approved = env_bool("META_APP_DELETE_API_APPROVED", False)
        media_base = get_social_media_public_base_url()
        scopes = tuple(account.granted_scopes) if account else ()

        has_manage_posts = (
            configured
            and (account is None or "pages_manage_posts" in scopes)
            and (account is None or "task:CREATE_CONTENT" in scopes or not scopes or "pages_manage_posts" in scopes)
        )
        # If account exists and explicitly recorded tasks without CREATE_CONTENT, disable publish.
        if account is not None and isinstance(account.capabilities, dict):
            page_tasks = account.capabilities.get("page_tasks")
            if isinstance(page_tasks, list) and "CREATE_CONTENT" not in page_tasks:
                has_manage_posts = False

        can_delete = bool(configured and has_manage_posts and delete_api_approved)
        warnings: list[str] = []
        if not configured:
            warnings.append("Thiếu cấu hình META_APP_ID hoặc META_APP_SECRET.")
        if not media_base:
            warnings.append("Cần cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS để đăng ảnh lên Facebook Page.")
        if not delete_api_approved:
            warnings.append(META_MANUAL_DELETE_MESSAGE)

        return CapabilitySet(
            platform=self.platform,
            configured=configured,
            oauth_supported=True,
            manual_share_only=False,
            password_login_supported=False,
            can_publish_text=bool(has_manage_posts),
            can_publish_image=bool(has_manage_posts and media_base),
            can_publish_video=False,
            can_upload_draft=False,
            can_poll_status=False,
            can_list_posts=bool(configured and (account is None or "pages_read_engagement" in scopes)),
            can_edit_post=bool(has_manage_posts),
            can_delete_post=can_delete,
            delete_mode="api" if can_delete else "manual_required",
            required_scopes=META_REQUIRED_SCOPES,
            granted_scopes=scopes,
            warnings=tuple(warnings),
            notes=(
                "Mỗi kết nối gắn cố định với Page ID và Page Access Token có quyền CREATE_CONTENT.",
            ),
        )

    def authorization_url(self, state: str, redirect_uri: str, *, code_challenge: str | None = None) -> str:
        app_id, _ = self._require_credentials()
        query = {
            "client_id": app_id,
            "redirect_uri": redirect_uri,
            "state": state,
            "response_type": "code",
            "scope": ",".join(META_REQUIRED_SCOPES),
        }
        return f"{META_DIALOG_OAUTH_URL}?{urllib.parse.urlencode(query)}"

    def exchange_code(self, code: str, redirect_uri: str, *, code_verifier: str | None = None) -> TokenResult:
        app_id, app_secret = self._require_credentials()
        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/oauth/access_token",
            method="POST",
            form_body={
                "client_id": app_id,
                "client_secret": app_secret,
                "redirect_uri": redirect_uri,
                "code": code,
            },
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        short_token = str(resp.data.get("access_token") or "").strip()
        if resp.status_code >= 400 or not short_token:
            err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
            msg = redact_sensitive_text(err_obj.get("message") or "Meta OAuth không cấp được access token.", 180)
            raise SocialAPIError(
                status_code=502,
                code="meta_oauth_failed",
                message=msg,
                retryable=resp.status_code >= 500,
                platform=self.platform,
            )

        # Exchange for long-lived user token before fetching Page tokens.
        ll_resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/oauth/access_token",
            method="POST",
            form_body={
                "grant_type": "fb_exchange_token",
                "client_id": app_id,
                "client_secret": app_secret,
                "fb_exchange_token": short_token,
            },
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        user_token = str(ll_resp.data.get("access_token") or "").strip() or short_token
        raw_expires = ll_resp.data.get("expires_in") or resp.data.get("expires_in")
        expires_at = None
        if raw_expires is not None:
            try:
                expires_at = utc_now() + timedelta(seconds=max(60, int(raw_expires)))
            except (TypeError, ValueError):
                expires_at = None

        perm_resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/me/permissions",
            method="GET",
            headers={"Authorization": f"Bearer {user_token}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        granted: list[str] = []
        raw_perms = perm_resp.data.get("data")
        if isinstance(raw_perms, list):
            for item in raw_perms:
                if isinstance(item, dict) and item.get("status") == "granted" and item.get("permission"):
                    granted.append(str(item["permission"]).strip())
        if not granted:
            granted = list(META_REQUIRED_SCOPES)

        return TokenResult(
            access_token=SecretStr(user_token),
            access_token_expires_at=expires_at,
            granted_scopes=tuple(sorted(set(granted))),
        )

    def refresh_token(self, account: SocialAccount) -> TokenResult:
        if account.access_token is None:
            raise SocialAPIError(
                status_code=409,
                code="token_missing",
                message="Thiếu Page Access Token; cần kết nối lại Facebook Page.",
                platform=self.platform,
            )
        # Inspect Page info to verify the Page token is still valid.
        page_id = account.external_account_id
        if not META_ID_RE.fullmatch(page_id):
            raise SocialAPIError(422, "invalid_page_id", "Page ID không hợp lệ.", platform=self.platform)
        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/{page_id}?fields=id,name,tasks",
            method="GET",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code >= 400 or not resp.data.get("id"):
            raise SocialAPIError(
                status_code=409,
                code="reauthorization_required",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
                platform=self.platform,
            )
        return TokenResult(
            access_token=account.access_token,
            access_token_expires_at=account.access_token_expires_at,
            granted_scopes=account.granted_scopes,
            metadata={"tasks": resp.data.get("tasks") if isinstance(resp.data.get("tasks"), list) else []},
        )

    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]:
        if "pages_manage_posts" not in token_result.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Tài khoản Facebook chưa cấp quyền pages_manage_posts để đăng bài lên Page.",
                platform=self.platform,
            )

        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/me/accounts?fields=id,name,access_token,tasks",
            method="GET",
            headers={"Authorization": f"Bearer {token_result.access_token.get_secret_value()}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code >= 400:
            raise SocialAPIError(
                status_code=502,
                code="meta_pages_lookup_failed",
                message="Không tải được danh sách Facebook Page từ Meta Graph API.",
                retryable=resp.status_code >= 500,
                platform=self.platform,
            )

        pages = resp.data.get("data")
        if not isinstance(pages, list):
            return []

        eligible: list[AccountInfo] = []
        for page in pages:
            if not isinstance(page, dict):
                continue
            page_id = str(page.get("id") or "").strip()
            page_name = str(page.get("name") or f"Page {page_id}").strip()[:255]
            page_token = str(page.get("access_token") or "").strip()
            raw_tasks = page.get("tasks")
            tasks = [str(t).strip().upper() for t in raw_tasks if isinstance(t, str)] if isinstance(raw_tasks, list) else []
            if not page_id or not META_ID_RE.fullmatch(page_id) or not page_token:
                continue
            if "CREATE_CONTENT" not in tasks:
                continue

            scopes = tuple(sorted(set(token_result.granted_scopes) | {"task:CREATE_CONTENT"}))
            temp_acc = SocialAccount(
                id=0,
                platform=self.platform,
                external_account_id=page_id,
                display_name=page_name,
                granted_scopes=scopes,
                capabilities={"page_tasks": tasks},
            )
            eligible.append(
                AccountInfo(
                    platform=self.platform,
                    external_account_id=page_id,
                    display_name=page_name,
                    granted_scopes=scopes,
                    account_access_token=SecretStr(page_token),
                    capabilities=self.capabilities(temp_acc),
                    metadata={"page_tasks": tasks},
                )
            )

        if not eligible:
            raise SocialAPIError(
                status_code=409,
                code="no_eligible_facebook_page",
                message="Không tìm thấy Facebook Page nào có quyền CREATE_CONTENT và pages_manage_posts.",
                platform=self.platform,
            )
        return eligible

    def get_account(self, token: SecretStr) -> AccountInfo:
        accounts = self.get_accounts(TokenResult(access_token=token, granted_scopes=META_REQUIRED_SCOPES))
        return accounts[0]

    def revoke_token(self, account: SocialAccount) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="succeeded", code="already_cleared", message="Không còn token cục bộ.")
        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/me/permissions",
            method="DELETE",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code < 400:
            return ActionResult(status="succeeded", code="revoked", message="Đã thu hồi quyền ứng dụng trên Meta.")
        return ActionResult(
            status="failed",
            code="remote_revoke_failed",
            message="Không thu hồi được token trực tiếp trên Meta; đã xóa token cục bộ.",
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
        allowed_keys = {"message", "link", "hashtags", "published"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise SocialAPIError(
                status_code=422,
                code="invalid_platform_payload",
                message=f"Cấu hình Facebook Page chứa trường không được phép: {', '.join(sorted(unknown)[:5])}.",
                platform=self.platform,
            )

        if any(item.get("media_kind") == "video" for item in media):
            raise SocialAPIError(
                status_code=422,
                code="facebook_video_unsupported",
                message="Kênh Facebook Page hiện chỉ hỗ trợ đăng bài văn bản/liên kết và hình ảnh.",
                platform=self.platform,
            )

        cleaned: dict[str, Any] = {}
        if "message" in payload and payload["message"] is not None:
            if not isinstance(payload["message"], str) or len(payload["message"]) > 63206:
                raise SocialAPIError(422, "invalid_message", "Nội dung Facebook Page vượt giới hạn cho phép.", platform=self.platform)
            cleaned["message"] = payload["message"].strip()

        if "link" in payload and payload["link"] is not None and str(payload["link"]).strip():
            cleaned["link"] = validate_public_https_url(str(payload["link"]), field_name="link", platform=self.platform)

        if "hashtags" in payload and payload["hashtags"] is not None:
            raw_tags = payload["hashtags"]
            if not isinstance(raw_tags, list) or len(raw_tags) > 30 or any(not isinstance(t, str) or len(t) > 80 for t in raw_tags):
                raise SocialAPIError(422, "invalid_hashtags", "Danh sách hashtags không hợp lệ (tối đa 30 thẻ).", platform=self.platform)
            cleaned["hashtags"] = [t.strip() for t in raw_tags if t.strip()]

        if "published" in payload and payload["published"] is not None:
            if not isinstance(payload["published"], bool):
                raise SocialAPIError(422, "invalid_published_flag", "Trường published phải là kiểu boolean.", platform=self.platform)
            cleaned["published"] = payload["published"]

        return cleaned

    def _compose_message(self, payload: PublishPayload) -> str:
        opts = payload.platform_options or {}
        base_msg = str(opts.get("message") or payload.body_text or "").strip()
        tags = opts.get("hashtags")
        if isinstance(tags, list) and tags:
            formatted_tags = " ".join(t if str(t).startswith("#") else f"#{t}" for t in tags if str(t).strip())
            if formatted_tags:
                base_msg = f"{base_msg}\n\n{formatted_tags}".strip()
        return base_msg

    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)
        page_id = account.external_account_id
        if not META_ID_RE.fullmatch(page_id):
            raise SocialAPIError(422, "invalid_page_id", "Page ID không hợp lệ.", platform=self.platform)

        if "pages_manage_posts" not in account.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Tài khoản Facebook Page thiếu quyền pages_manage_posts.",
                platform=self.platform,
            )

        token_val = account.access_token.get_secret_value()
        auth_headers = {"Authorization": f"Bearer {token_val}"}
        message = self._compose_message(payload)
        opts = payload.platform_options or {}
        images = [m for m in payload.media if m.media_kind == "image"]

        if images:
            if len(images) == 1:
                img_url = images[0].public_url or build_public_media_url(
                    images[0].bucket, images[0].filename, platform=self.platform
                )
                resp = safe_provider_json_request(
                    f"{META_GRAPH_BASE_URL}/{page_id}/photos",
                    method="POST",
                    headers=auth_headers,
                    form_body={"url": img_url, "caption": message, "published": "true"},
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
            else:
                media_fbids: list[str] = []
                for img in images[:10]:
                    img_url = img.public_url or build_public_media_url(img.bucket, img.filename, platform=self.platform)
                    up_resp = safe_provider_json_request(
                        f"{META_GRAPH_BASE_URL}/{page_id}/photos",
                        method="POST",
                        headers=auth_headers,
                        form_body={"url": img_url, "published": "false"},
                        allowed_hosts=META_ALLOWED_HOSTS,
                        platform=self.platform,
                    )
                    photo_id = str(up_resp.data.get("id") or "").strip()
                    if up_resp.status_code >= 400 or not photo_id:
                        return self._graph_publish_failure(up_resp)
                    media_fbids.append(photo_id)
                feed_body: dict[str, Any] = {
                    "message": message,
                    "attached_media": [{"media_fbid": fbid} for fbid in media_fbids],
                }
                resp = safe_provider_json_request(
                    f"{META_GRAPH_BASE_URL}/{page_id}/feed",
                    method="POST",
                    headers=auth_headers,
                    json_body=feed_body,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
        else:
            form_payload: dict[str, Any] = {"message": message}
            if opts.get("link"):
                form_payload["link"] = validate_public_https_url(str(opts["link"]), field_name="link", platform=self.platform)
            if not message and not form_payload.get("link"):
                raise SocialAPIError(
                    status_code=422,
                    code="facebook_content_required",
                    message="Bài đăng Facebook Page cần nội dung văn bản, liên kết hoặc hình ảnh.",
                    platform=self.platform,
                )
            resp = safe_provider_json_request(
                f"{META_GRAPH_BASE_URL}/{page_id}/feed",
                method="POST",
                headers=auth_headers,
                form_body=form_payload,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )

        post_id = str(resp.data.get("post_id") or resp.data.get("id") or "").strip()
        if resp.status_code >= 400 or not post_id:
            return self._graph_publish_failure(resp)

        return PublishResult(
            status="published",
            external_post_id=post_id,
            external_url=f"https://www.facebook.com/{post_id}",
        )

    def _graph_publish_failure(self, resp: Any) -> PublishResult:
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        retryable = resp.status_code in {429, 500, 502, 503, 504} or err_code in {1, 2, 4, 17, 32, 613}
        return PublishResult(
            status="failed",
            retryable=bool(retryable),
            retry_after_seconds=resp.retry_after_seconds,
            error_code=f"meta_err_{err_code}" if err_code is not None else f"meta_http_{resp.status_code}",
            error_message=redact_sensitive_text(
                err_obj.get("message") or "Meta Graph API từ chối đăng bài lên Facebook Page.",
                220,
            ),
        )

    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult:
        return PublishResult(
            status="published",
            external_post_id=provider_id,
            external_url=f"https://www.facebook.com/{provider_id}",
        )

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu Page Access Token.")
        if not META_ID_RE.fullmatch(post_id):
            return ActionResult(status="failed", code="invalid_post_id", message="Mã bài đăng Facebook không hợp lệ.")
        message = self._compose_message(payload)
        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/{post_id}",
            method="POST",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            form_body={"message": message},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code < 400 and resp.data.get("success") is not False:
            return ActionResult(status="succeeded", code="updated", message="Đã cập nhật nội dung bài đăng Facebook Page.")
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        return ActionResult(
            status="failed",
            code=f"meta_err_{err_obj.get('code', resp.status_code)}",
            message=redact_sensitive_text(err_obj.get("message") or "Meta không cho phép chỉnh sửa bài đăng này.", 220),
            retryable=resp.status_code >= 500,
        )

    def delete(self, account: SocialAccount, post_id: str) -> ActionResult:
        if not env_bool("META_APP_DELETE_API_APPROVED", False) or "pages_manage_posts" not in account.granted_scopes:
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message=META_MANUAL_DELETE_MESSAGE,
                retryable=False,
                external_url=f"https://www.facebook.com/{post_id}" if META_ID_RE.fullmatch(post_id) else None,
            )
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu Page Access Token.")
        if not META_ID_RE.fullmatch(post_id):
            return ActionResult(status="failed", code="invalid_post_id", message="Mã bài đăng Facebook không hợp lệ.")

        resp = safe_provider_json_request(
            f"{META_GRAPH_BASE_URL}/{post_id}",
            method="DELETE",
            headers={"Authorization": f"Bearer {account.access_token.get_secret_value()}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code < 400 and resp.data.get("success") is True:
            return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài đăng trên Facebook Page.")

        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        if resp.status_code in {400, 403} or err_code in {3, 10, 100, 200}:
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message=META_MANUAL_DELETE_MESSAGE,
                retryable=False,
                external_url=f"https://www.facebook.com/{post_id}",
            )
        return ActionResult(
            status="failed",
            code=f"meta_err_{err_code or resp.status_code}",
            message=redact_sensitive_text(err_obj.get("message") or "Không xóa được bài đăng Facebook Page.", 220),
            retryable=resp.status_code >= 500,
        )
