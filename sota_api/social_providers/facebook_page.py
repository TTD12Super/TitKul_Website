from __future__ import annotations

import hashlib
import hmac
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
    safe_provider_multipart_request,
    validate_public_https_url,
    validate_public_web_url,
)
from social_config_store import social_cfg, social_cfg_bool
from social_security import SocialAPIError, redact_sensitive_text, utc_now
from social_video_probe import FACEBOOK_MAX_VIDEO_BYTES


META_ALLOWED_HOSTS = frozenset({"graph.facebook.com", "graph-video.facebook.com", "www.facebook.com"})
META_DIALOG_OAUTH_URL = "https://www.facebook.com/v21.0/dialog/oauth"
META_GRAPH_BASE_URL = "https://graph.facebook.com/v21.0"
META_GRAPH_VIDEO_BASE_URL = "https://graph-video.facebook.com/v21.0"
META_REQUIRED_SCOPES = ("pages_show_list", "pages_read_engagement", "pages_manage_posts")
META_MANUAL_DELETE_MESSAGE = (
    "Meta giới hạn xóa bài qua API; hãy mở link bài trong Meta Business Suite để xóa thủ công."
)
META_MANUAL_EDIT_MESSAGE = (
    "Meta không cho phép chỉnh sửa loại bài đăng này qua API; hãy mở link bài trong Meta Business Suite để sửa thủ công."
)
META_ID_RE = re.compile(r"^[0-9A-Za-z_:-]{1,128}$")
META_CURSOR_RE = re.compile(r"^[0-9A-Za-z_=-]{1,512}$")

META_TRANSIENT_ERROR_CODES = frozenset({1, 2, 4, 17, 32, 613})
META_AUTH_ERROR_CODES = frozenset({190, 102})
META_PERMISSION_ERROR_CODES = frozenset({3, 10, 200})


class FacebookPageProvider:
    platform = "facebook_page"
    uses_pkce = False

    def _credentials(self) -> tuple[str, str]:
        return social_cfg("META_APP_ID"), social_cfg("META_APP_SECRET")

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

    def _build_appsecret_proof(self, token_value: str) -> str | None:
        _, app_secret = self._credentials()
        if not app_secret or not token_value:
            return None
        return hmac.new(
            app_secret.encode("utf-8"),
            token_value.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _graph_url(self, path: str, *, query: dict[str, Any] | None = None, token_value: str | None = None) -> str:
        clean_path = path if path.startswith("/") else f"/{path}"
        params: dict[str, Any] = dict(query or {})
        if token_value:
            proof = self._build_appsecret_proof(token_value)
            if proof:
                params["appsecret_proof"] = proof
        if params:
            return f"{META_GRAPH_BASE_URL}{clean_path}?{urllib.parse.urlencode(params)}"
        return f"{META_GRAPH_BASE_URL}{clean_path}"

    def _graph_video_url(self, path: str, *, query: dict[str, Any] | None = None, token_value: str | None = None) -> str:
        clean_path = path if path.startswith("/") else f"/{path}"
        params: dict[str, Any] = dict(query or {})
        if token_value:
            proof = self._build_appsecret_proof(token_value)
            if proof:
                params["appsecret_proof"] = proof
        if params:
            return f"{META_GRAPH_VIDEO_BASE_URL}{clean_path}?{urllib.parse.urlencode(params)}"
        return f"{META_GRAPH_VIDEO_BASE_URL}{clean_path}"

    def _check_graph_auth_or_transient_error(
        self,
        resp: Any,
        *,
        default_code: str,
        default_message: str,
    ) -> None:
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        msg = redact_sensitive_text(err_obj.get("message") or default_message, 220)
        if err_code in META_AUTH_ERROR_CODES or resp.status_code == 401:
            raise SocialAPIError(
                status_code=401,
                code="meta_err_190",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
                retryable=False,
                platform=self.platform,
            )
        if resp.status_code in {429, 500, 502, 503, 504} or err_code in META_TRANSIENT_ERROR_CODES:
            raise SocialAPIError(
                status_code=502,
                code=f"meta_err_{err_code}" if err_code is not None else "meta_provider_unavailable",
                message=msg,
                retryable=True,
                platform=self.platform,
            )
        if err_code in META_PERMISSION_ERROR_CODES or resp.status_code == 403:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message=msg,
                retryable=False,
                platform=self.platform,
            )
        if resp.status_code >= 400 or err_obj:
            raise SocialAPIError(
                status_code=502,
                code=f"meta_err_{err_code}" if err_code is not None else default_code,
                message=msg,
                retryable=False,
                platform=self.platform,
            )

    def capabilities(self, account: SocialAccount | None = None) -> CapabilitySet:
        app_id, app_secret = self._credentials()
        configured = bool(app_id and app_secret)
        delete_api_approved = social_cfg_bool("META_APP_DELETE_API_APPROVED", True)
        media_base = get_social_media_public_base_url()
        scopes = tuple(account.granted_scopes) if account else ()

        has_create_task = True
        if account is not None and isinstance(account.capabilities, dict):
            page_tasks = account.capabilities.get("page_tasks")
            if isinstance(page_tasks, list) and "CREATE_CONTENT" not in page_tasks:
                has_create_task = False

        account_ready = configured or (account is not None and account.status == "connected")
        has_manage_posts = bool(
            account_ready
            and has_create_task
            and (account is None or "pages_manage_posts" in scopes)
        )
        can_read_posts = bool(
            account_ready
            and (account is None or "pages_read_engagement" in scopes)
        )
        can_delete = bool(account_ready and has_manage_posts and delete_api_approved)

        warnings: list[str] = []
        if not configured:
            warnings.append(
                "Chưa điền META_APP_ID / META_APP_SECRET (cần cho đăng nhập OAuth và ký bảo mật appsecret_proof; vẫn có thể dùng Page Access Token trực tiếp nếu App không bắt buộc appsecret_proof)."
            )
        if not media_base:
            warnings.append("Cần cấu hình SOCIAL_MEDIA_PUBLIC_BASE_URL HTTPS để đăng ảnh lên Facebook Page.")
        if account is not None and not has_create_task:
            warnings.append("Tài khoản quản trị hiện không còn quyền tác vụ CREATE_CONTENT trên Facebook Page này.")
        if not delete_api_approved:
            warnings.append(META_MANUAL_DELETE_MESSAGE)

        return CapabilitySet(
            platform=self.platform,
            configured=configured,
            oauth_supported=True,
            manual_share_only=False,
            password_login_supported=False,
            can_publish_text=has_manage_posts,
            can_publish_image=bool(has_manage_posts and media_base),
            can_publish_video=has_manage_posts,
            can_upload_draft=False,
            can_poll_status=has_manage_posts,
            can_list_posts=can_read_posts,
            can_edit_post=has_manage_posts,
            can_delete_post=can_delete,
            delete_mode="api" if can_delete else "manual_required",
            required_scopes=META_REQUIRED_SCOPES,
            granted_scopes=scopes,
            warnings=tuple(warnings),
            notes=(
                "Mỗi kết nối gắn cố định với Page ID và Page Access Token có quyền CREATE_CONTENT (kèm appsecret_proof HMAC-SHA256).",
                "Hỗ trợ đăng bài văn bản, liên kết, 1 ảnh hoặc album nhiều ảnh (2–10 ảnh unpublished media_fbid) và tra cứu bài đăng của Page.",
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
                retryable=resp.status_code == 429 or resp.status_code >= 500,
                platform=self.platform,
            )

        # Exchange short-lived User Token for long-lived User Token before fetching Page Access Tokens.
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
            self._graph_url("/me/permissions", token_value=user_token),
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
        elif perm_resp.status_code < 400:
            # Fallback only when /me/permissions returned 200 without granular list.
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
        page_id = account.external_account_id
        if not META_ID_RE.fullmatch(page_id):
            raise SocialAPIError(422, "invalid_page_id", "Page ID không hợp lệ.", platform=self.platform)

        token_val = account.access_token.get_secret_value()
        resp = safe_provider_json_request(
            self._graph_url(f"/{page_id}", query={"fields": "id,name,tasks"}, token_value=token_val),
            method="GET",
            headers={"Authorization": f"Bearer {token_val}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        if resp.status_code in {429, 500, 502, 503, 504} or err_code in META_TRANSIENT_ERROR_CODES:
            raise SocialAPIError(
                status_code=502,
                code="meta_provider_unavailable",
                message="Meta Graph API tạm thời gián đoạn khi kiểm tra Page Access Token.",
                retryable=True,
                platform=self.platform,
            )
        if resp.status_code >= 400 or not resp.data.get("id"):
            raise SocialAPIError(
                status_code=409,
                code="reauthorization_required",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
                retryable=False,
                platform=self.platform,
            )

        raw_tasks = resp.data.get("tasks")
        tasks = [str(t).strip().upper() for t in raw_tasks if isinstance(t, str)] if isinstance(raw_tasks, list) else []
        updated_scopes = set(account.granted_scopes)
        if raw_tasks is not None:
            if "CREATE_CONTENT" in tasks:
                updated_scopes.add("task:CREATE_CONTENT")
            else:
                updated_scopes.discard("task:CREATE_CONTENT")

        return TokenResult(
            access_token=account.access_token,
            access_token_expires_at=account.access_token_expires_at,
            granted_scopes=tuple(sorted(updated_scopes)),
            metadata={"tasks": tasks} if raw_tasks is not None else {},
        )

    def get_accounts(self, token_result: TokenResult) -> list[AccountInfo]:
        if "pages_manage_posts" not in token_result.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Tài khoản Facebook chưa cấp quyền pages_manage_posts để đăng bài lên Page.",
                platform=self.platform,
            )
        if "pages_show_list" not in token_result.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Tài khoản Facebook chưa cấp quyền pages_show_list để liệt kê danh sách Page quản trị.",
                platform=self.platform,
            )

        user_token = token_result.access_token.get_secret_value()
        all_pages: list[dict[str, Any]] = []
        after_cursor: str | None = None

        # Safely paginate up to 4 pages (up to 200 Facebook Pages) using validated Graph cursors.
        for _ in range(4):
            query: dict[str, Any] = {"fields": "id,name,access_token,tasks", "limit": 50}
            if after_cursor:
                query["after"] = after_cursor
            resp = safe_provider_json_request(
                self._graph_url("/me/accounts", query=query, token_value=user_token),
                method="GET",
                headers={"Authorization": f"Bearer {user_token}"},
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            if resp.status_code >= 400:
                self._check_graph_auth_or_transient_error(
                    resp,
                    default_code="meta_pages_lookup_failed",
                    default_message="Không tải được danh sách Facebook Page từ Meta Graph API.",
                )
            batch = resp.data.get("data")
            if isinstance(batch, list):
                all_pages.extend(item for item in batch if isinstance(item, dict))

            paging = resp.data.get("paging") if isinstance(resp.data.get("paging"), dict) else {}
            cursors = paging.get("cursors") if isinstance(paging.get("cursors"), dict) else {}
            next_after = str(cursors.get("after") or "").strip()
            has_next = bool(paging.get("next")) and bool(next_after) and META_CURSOR_RE.fullmatch(next_after) is not None
            if not has_next or next_after == after_cursor:
                break
            after_cursor = next_after

        eligible: list[AccountInfo] = []
        seen_ids: set[str] = set()
        for page in all_pages:
            page_id = str(page.get("id") or "").strip()
            page_name = str(page.get("name") or f"Page {page_id}").strip()[:255]
            page_token = str(page.get("access_token") or "").strip()
            raw_tasks = page.get("tasks")
            tasks = [str(t).strip().upper() for t in raw_tasks if isinstance(t, str)] if isinstance(raw_tasks, list) else []
            if not page_id or page_id in seen_ids or not META_ID_RE.fullmatch(page_id) or not page_token:
                continue
            if "CREATE_CONTENT" not in tasks:
                continue
            seen_ids.add(page_id)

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

    def get_account(self, token: SecretStr, *, preferred_external_id: str | None = None) -> AccountInfo:
        token_val = token.get_secret_value()
        pref_id = (preferred_external_id or "").strip()

        # Probe /me?metadata=1&fields=id,name first so both direct Page Access Tokens
        # AND User Access Tokens (which manage 1..N Pages via /me/accounts) work seamlessly!
        me_resp = safe_provider_json_request(
            self._graph_url("/me", query={"fields": "id,name", "metadata": "1"}, token_value=token_val),
            method="GET",
            headers={"Authorization": f"Bearer {token_val}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if me_resp.status_code >= 400 or isinstance(me_resp.data.get("error"), dict):
            self._check_graph_auth_or_transient_error(
                me_resp,
                default_code="meta_token_verify_failed",
                default_message="Không xác thực được Access Token với Meta Graph API.",
            )

        meta_type = ""
        if isinstance(me_resp.data.get("metadata"), dict):
            meta_type = str(me_resp.data["metadata"].get("type") or "").strip().lower()

        if meta_type == "page":
            page_id = str(me_resp.data.get("id") or "").strip()
            page_name = str(me_resp.data.get("name") or f"Page {page_id}").strip()[:255]
            if not page_id or not META_ID_RE.fullmatch(page_id):
                raise SocialAPIError(422, "invalid_page_id", "Meta Graph API không trả về Page ID hợp lệ.", platform=self.platform)
            if pref_id and pref_id != page_id:
                raise SocialAPIError(
                    status_code=409,
                    code="page_id_mismatch",
                    message=f"Page Access Token này thuộc về Page '{page_name}' (ID: {page_id}), không khớp với Page ID '{pref_id}' bạn nhập.",
                    platform=self.platform,
                )
            scopes = (*META_REQUIRED_SCOPES, "task:CREATE_CONTENT")
            temp_acc = SocialAccount(
                id=0,
                platform=self.platform,
                external_account_id=page_id,
                display_name=page_name,
                granted_scopes=scopes,
                capabilities={"page_tasks": ["CREATE_CONTENT"]},
            )
            return AccountInfo(
                platform=self.platform,
                external_account_id=page_id,
                display_name=page_name,
                granted_scopes=scopes,
                account_access_token=token,
                capabilities=self.capabilities(temp_acc),
                metadata={"page_tasks": ["CREATE_CONTENT"], "token_kind": "page_access_token"},
            )

        # Otherwise treat as User Access Token -> auto-upgrade to Long-Lived User Token
        # when META_APP_ID + META_APP_SECRET are configured so /me/accounts yields a
        # NEVER-EXPIRING Page Access Token automatically!
        effective_user_token = token
        app_id, app_secret = self._credentials()
        if app_id and app_secret:
            try:
                ll_resp = safe_provider_json_request(
                    f"{META_GRAPH_BASE_URL}/oauth/access_token",
                    method="POST",
                    form_body={
                        "grant_type": "fb_exchange_token",
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "fb_exchange_token": token_val,
                    },
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
                upgraded_tok = str(ll_resp.data.get("access_token") or "").strip()
                if ll_resp.status_code < 400 and upgraded_tok:
                    effective_user_token = SecretStr(upgraded_tok)
            except SocialAPIError:
                pass

        try:
            accounts = self.get_accounts(TokenResult(access_token=effective_user_token, granted_scopes=META_REQUIRED_SCOPES))
        except SocialAPIError as exc:
            # Fallback if a Page token had metadata stripped by proxy and /me/accounts returned (#100)
            if exc.code == "meta_err_100" and me_resp.data.get("id"):
                page_id = str(me_resp.data["id"]).strip()
                page_name = str(me_resp.data.get("name") or f"Page {page_id}").strip()[:255]
                scopes = (*META_REQUIRED_SCOPES, "task:CREATE_CONTENT")
                temp_acc = SocialAccount(
                    id=0,
                    platform=self.platform,
                    external_account_id=page_id,
                    display_name=page_name,
                    granted_scopes=scopes,
                    capabilities={"page_tasks": ["CREATE_CONTENT"]},
                )
                return AccountInfo(
                    platform=self.platform,
                    external_account_id=page_id,
                    display_name=page_name,
                    granted_scopes=scopes,
                    account_access_token=token,
                    capabilities=self.capabilities(temp_acc),
                    metadata={"page_tasks": ["CREATE_CONTENT"], "token_kind": "page_access_token"},
                )
            raise

        if pref_id:
            matched = next((a for a in accounts if a.external_account_id == pref_id), None)
            if matched is None:
                avail = ", ".join(f"{a.display_name} ({a.external_account_id})" for a in accounts[:5])
                raise SocialAPIError(
                    status_code=409,
                    code="page_id_not_found_in_token",
                    message=f"Không tìm thấy Page ID '{pref_id}' trong danh sách Page của Token này. Các Page hợp lệ: {avail}",
                    platform=self.platform,
                )
            return matched
        return accounts[0]

    def revoke_token(self, account: SocialAccount) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="succeeded", code="already_cleared", message="Không còn token cục bộ.")
        token_val = account.access_token.get_secret_value()
        resp = safe_provider_json_request(
            self._graph_url("/me/permissions", token_value=token_val),
            method="DELETE",
            headers={"Authorization": f"Bearer {token_val}"},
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
        allowed_keys = {"message", "link", "hashtags", "published", "title", "media"}
        unknown = set(payload.keys()) - allowed_keys
        if unknown:
            raise SocialAPIError(
                status_code=422,
                code="invalid_platform_payload",
                message=f"Cấu hình Facebook Page chứa trường không được phép: {', '.join(sorted(unknown)[:5])}.",
                platform=self.platform,
            )

        videos = [item for item in media if isinstance(item, dict) and item.get("media_kind") == "video"]
        if len(videos) > 1:
            raise SocialAPIError(
                status_code=422,
                code="multiple_videos_forbidden",
                message="Mỗi bài Facebook Fanpage chỉ đính kèm tối đa 1 tệp video.",
                platform=self.platform,
            )
        if videos:
            vid = videos[0]
            fname_low = str(vid.get("filename") or "").lower()
            v_size = int(vid.get("size_bytes") or 0)
            if not (fname_low.endswith(".mp4") or fname_low.endswith(".mov")):
                raise SocialAPIError(
                    status_code=422,
                    code="facebook_video_format_invalid",
                    message="Facebook Fanpage chỉ hỗ trợ đăng video thường định dạng MP4 hoặc MOV (không nhận WebM).",
                    platform=self.platform,
                )
            if v_size > FACEBOOK_MAX_VIDEO_BYTES:
                raise SocialAPIError(
                    status_code=422,
                    code="facebook_video_too_large",
                    message=f"Video Facebook Fanpage vượt giới hạn {FACEBOOK_MAX_VIDEO_BYTES // (1024 * 1024)} MB.",
                    platform=self.platform,
                )
            regular_imgs = [
                item
                for item in media
                if isinstance(item, dict)
                and item.get("media_kind") == "image"
                and item.get("role") != "video_cover"
            ]
            if regular_imgs:
                raise SocialAPIError(
                    status_code=422,
                    code="mixed_image_and_video_forbidden",
                    message="Bài video Facebook Fanpage không kết hợp chung với album nhiều ảnh.",
                    platform=self.platform,
                )

        cleaned: dict[str, Any] = {}
        if "title" in payload and payload["title"] is not None:
            if not isinstance(payload["title"], str) or len(payload["title"].strip()) > 255:
                raise SocialAPIError(422, "invalid_title", "Tiêu đề video Facebook tối đa 255 ký tự.", platform=self.platform)
            if payload["title"].strip():
                cleaned["title"] = payload["title"].strip()
        if "message" in payload and payload["message"] is not None:
            if not isinstance(payload["message"], str) or len(payload["message"]) > 63206:
                raise SocialAPIError(422, "invalid_message", "Nội dung Facebook Page vượt giới hạn cho phép.", platform=self.platform)
            cleaned["message"] = payload["message"].strip()

        if "link" in payload and payload["link"] is not None and str(payload["link"]).strip():
            cleaned["link"] = validate_public_web_url(str(payload["link"]), field_name="link", platform=self.platform)

        if "hashtags" in payload and payload["hashtags"] is not None:
            raw_tags = payload["hashtags"]
            if not isinstance(raw_tags, list) or len(raw_tags) > 30 or any(not isinstance(t, str) or len(t) > 80 for t in raw_tags):
                raise SocialAPIError(422, "invalid_hashtags", "Danh sách hashtags không hợp lệ (tối đa 30 thẻ).", platform=self.platform)
            cleaned["hashtags"] = [t.strip() for t in raw_tags if t.strip()]

        if "published" in payload and payload["published"] is not None:
            if not isinstance(payload["published"], bool):
                raise SocialAPIError(422, "invalid_published_flag", "Trường published phải là kiểu boolean.", platform=self.platform)
            cleaned["published"] = payload["published"]

        if "media" in payload and payload["media"] is not None:
            raw_fb_media = payload["media"]
            if not isinstance(raw_fb_media, list) or len(raw_fb_media) > 10:
                raise SocialAPIError(422, "invalid_media", "Danh sách media riêng của Facebook Page tối đa 10 mục.", platform=self.platform)
            norm_fb_media: list[dict[str, Any]] = []
            for entry in raw_fb_media:
                if not isinstance(entry, dict):
                    raise SocialAPIError(422, "invalid_media_item", "Mục media Facebook Page không đúng định dạng.", platform=self.platform)
                b_val = str(entry.get("bucket") or "").strip()
                f_val = str(entry.get("filename") or "").strip()
                if not b_val or not f_val:
                    raise SocialAPIError(422, "invalid_media_item", "Mục media Facebook Page thiếu bucket hoặc filename.", platform=self.platform)
                norm_item: dict[str, Any] = {"bucket": b_val, "filename": f_val}
                if isinstance(entry.get("media_kind"), str) and entry["media_kind"] in {"image", "video"}:
                    norm_item["media_kind"] = entry["media_kind"]
                if isinstance(entry.get("role"), str) and entry["role"] == "video_cover":
                    norm_item["role"] = "video_cover"
                if isinstance(entry.get("caption"), str) and entry["caption"].strip():
                    norm_item["caption"] = " ".join(entry["caption"].split())[:300]
                if isinstance(entry.get("alt_text"), str) and entry["alt_text"].strip():
                    norm_item["alt_text"] = entry["alt_text"].strip()[:300]
                norm_fb_media.append(norm_item)
            cleaned["media"] = norm_fb_media
        elif len(media) > 10:
            raise SocialAPIError(
                status_code=422,
                code="invalid_media",
                message="Kênh Facebook Fanpage chỉ hỗ trợ tối đa 10 tệp đính kèm mỗi bài.",
                platform=self.platform,
            )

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

    def _confirm_page_token_alive_for_not_found(self, account: SocialAccount, token_val: str) -> bool:
        """
        Verify Page ID & token liveness before treating Meta error 100/subcode 33 as a confirmed remote deletion.
        Meta returns error 100/33 for BOTH deleted posts AND revoked/missing permissions, so this check is mandatory!
        """
        page_id = str(account.external_account_id or "").strip()
        if not page_id or not META_ID_RE.fullmatch(page_id):
            return False
        try:
            p_resp = safe_provider_json_request(
                self._graph_url(f"/{page_id}", query={"fields": "id,name"}, token_value=token_val),
                method="GET",
                headers={"Authorization": f"Bearer {token_val}"},
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError:
            return False
        if p_resp.status_code >= 400 or isinstance(p_resp.data.get("error"), dict):
            return False
        return str(p_resp.data.get("id") or "").strip() == page_id

    def _confirm_page_read_engagement_alive(self, account: SocialAccount, token_val: str) -> bool:
        """
        Verify that the Page Access Token actively has `pages_read_engagement` on this Page.
        Meta Graph API v19+/v21+ returns `(#10) Object does not exist, cannot be loaded due to missing permission...`
        when a Page post has been deleted directly on Facebook (because the deleted ID is no longer associated with
        the Page, causing Graph API to fall back to public-content permission error #10).
        Probing `/{page_id}/published_posts?fields=id&limit=1` proves `pages_read_engagement` works on this Page,
        confirming 100% that the target post ID itself was deleted rather than a permission revocation.
        """
        if not self._confirm_page_token_alive_for_not_found(account, token_val):
            return False
        page_id = str(account.external_account_id or "").strip()
        try:
            feed_resp = safe_provider_json_request(
                self._graph_url(
                    f"/{page_id}/published_posts",
                    query={"fields": "id", "limit": 1},
                    token_value=token_val,
                ),
                method="GET",
                headers={"Authorization": f"Bearer {token_val}"},
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
        except SocialAPIError:
            return False
        if feed_resp.status_code >= 400 or isinstance(feed_resp.data.get("error"), dict):
            return False
        return isinstance(feed_resp.data.get("data"), list)

    def get_post_detail(
        self,
        account: SocialAccount,
        post_id: str,
        *,
        tolerate_errors: bool = False,
    ) -> dict[str, Any]:
        clean_id = str(post_id or "").strip()
        if not clean_id or not META_ID_RE.fullmatch(clean_id):
            if tolerate_errors:
                return {}
            raise SocialAPIError(422, "invalid_post_id", "Mã bài đăng Facebook Page không hợp lệ.", platform=self.platform)
        if account.access_token is None:
            if tolerate_errors:
                return {}
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)

        token_val = account.access_token.get_secret_value()
        is_likely_video_node = "_" not in clean_id
        post_fields = (
            "id,message,created_time,updated_time,permalink_url,is_published,is_hidden,"
            "attachments{media_type,type,url,title,description,media{image{src,width,height},source},"
            "subattachments{media_type,type,description,media{image{src,width,height}}}}"
        )
        video_fields = "id,title,description,created_time,updated_time,permalink_url,published,status,thumbnails{uri,is_preferred}"

        try:
            resp = safe_provider_json_request(
                self._graph_url(
                    f"/{clean_id}",
                    query={"fields": video_fields if is_likely_video_node else post_fields},
                    token_value=token_val,
                ),
                method="GET",
                headers={"Authorization": f"Bearer {token_val}"},
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            err_first = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
            # Fallback if a non-underscore ID is actually a Photo/Post node or vice-versa (error 100 nonexisting field)
            if (
                resp.status_code == 400
                and err_first.get("code") == 100
                and "nonexisting field" in str(err_first.get("message") or "").lower()
            ):
                is_likely_video_node = not is_likely_video_node
                resp = safe_provider_json_request(
                    self._graph_url(
                        f"/{clean_id}",
                        query={"fields": video_fields if is_likely_video_node else post_fields},
                        token_value=token_val,
                    ),
                    method="GET",
                    headers={"Authorization": f"Bearer {token_val}"},
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
        except SocialAPIError:
            if tolerate_errors:
                return {}
            raise

        if resp.status_code >= 400 or isinstance(resp.data.get("error"), dict):
            if tolerate_errors:
                return {}
            err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
            err_code = err_obj.get("code")
            err_subcode = err_obj.get("error_subcode")
            err_msg_low = str(err_obj.get("message") or "").lower()
            # Meta Graph API v19+/v21+ returns (#10) "Object does not exist..." for deleted Page posts.
            # Check confirmed deletion BEFORE _check_graph_auth_or_transient_error maps code 10 -> permission_missing,
            # while verifying live `pages_read_engagement` on the Page so real permission loss is never misclassified!
            if (
                err_code == 10
                and resp.status_code not in {401, 429, 500, 502, 503, 504}
                and "does not exist" in err_msg_low
                and self._confirm_page_read_engagement_alive(account, token_val)
            ):
                return {
                    "id": clean_id,
                    "remote_deleted": True,
                    "present_fields": [],
                }
            # Non-destructive check for 401, 403, 429, 5xx first!
            self._check_graph_auth_or_transient_error(
                resp,
                default_code="meta_post_lookup_failed",
                default_message="Không đọc được chi tiết bài đăng từ Meta Graph API.",
            )
            if err_code in META_PERMISSION_ERROR_CODES or resp.status_code == 403:
                raise SocialAPIError(
                    status_code=403,
                    code=f"meta_err_{err_code or 403}",
                    message=redact_sensitive_text(
                        err_obj.get("message") or "Thiếu quyền truy cập bài đăng trên Facebook Page; không xóa dữ liệu cục bộ.",
                        220,
                    ),
                    retryable=False,
                    platform=self.platform,
                )
            if (err_code == 100 and (err_subcode == 33 or resp.status_code in {400, 404})) or err_code == 803:
                if self._confirm_page_token_alive_for_not_found(account, token_val):
                    return {
                        "id": clean_id,
                        "remote_deleted": True,
                        "present_fields": [],
                    }
                raise SocialAPIError(
                    status_code=502,
                    code="meta_ambiguous_not_found",
                    message="Meta báo không tìm thấy đối tượng nhưng không xác minh được quyền truy cập Page; không tự xóa bài để bảo toàn dữ liệu.",
                    retryable=True,
                    platform=self.platform,
                )
            raise SocialAPIError(
                status_code=502,
                code=f"meta_err_{err_code or resp.status_code}",
                message=redact_sensitive_text(err_obj.get("message") or "Không đọc được chi tiết bài đăng từ Meta Graph API.", 220),
                retryable=False,
                platform=self.platform,
            )

        raw = resp.data
        present_fields: list[str] = []
        raw_perm = str(raw.get("permalink_url") or "").strip()
        if raw_perm:
            present_fields.append("external_url")
            permalink = f"https://www.facebook.com{raw_perm}" if raw_perm.startswith("/") else raw_perm
        else:
            permalink = f"https://www.facebook.com/{clean_id}"

        msg_val: str | None = None
        title_val: str | None = None
        is_pub_bool: bool | None = None
        remote_images: list[dict[str, Any]] = []
        remote_link: str | None = None
        has_remote_video = False

        if is_likely_video_node and ("description" in raw or "published" in raw or "status" in raw):
            has_remote_video = True
            present_fields.append("video")
            if "description" in raw:
                present_fields.append("message")
                msg_val = str(raw.get("description") or "").strip()[:63206]
            else:
                # Meta omits `description` when a video's caption was cleared to empty
                present_fields.append("message")
                msg_val = ""
            if "title" in raw:
                present_fields.append("title")
                title_val = str(raw.get("title") or "").strip()[:255]
            if "published" in raw and isinstance(raw.get("published"), bool):
                present_fields.append("published")
                is_pub_bool = bool(raw["published"])
        else:
            # On PagePost nodes, Meta omits `message` when the post text was cleared or empty
            present_fields.append("message")
            msg_val = str(raw.get("message") or "").strip()[:63206]

            if "is_published" in raw or "is_hidden" in raw:
                present_fields.append("published")
                is_pub = bool(raw.get("is_published", True))
                is_hid = bool(raw.get("is_hidden", False))
                is_pub_bool = bool(is_pub and not is_hid)

            att_root = raw.get("attachments")
            if isinstance(att_root, dict) and isinstance(att_root.get("data"), list):
                present_fields.append("attachments")
                for att in att_root["data"]:
                    if not isinstance(att, dict):
                        continue
                    mtype = str(att.get("media_type") or att.get("type") or "").lower()
                    if "video" in mtype:
                        has_remote_video = True
                    elif mtype in {"link", "share"} and isinstance(att.get("url"), str) and att["url"].strip():
                        cand_link = att["url"].strip()
                        if is_public_https_url := cand_link.startswith("https://"):
                            remote_link = cand_link
                            present_fields.append("link")
                    sub_root = att.get("subattachments")
                    if isinstance(sub_root, dict) and isinstance(sub_root.get("data"), list) and sub_root["data"]:
                        for sub in sub_root["data"][:10]:
                            if not isinstance(sub, dict):
                                continue
                            s_type = str(sub.get("media_type") or sub.get("type") or "").lower()
                            if "video" in s_type:
                                has_remote_video = True
                                continue
                            img_src = (
                                ((sub.get("media") or {}).get("image") or {}).get("src")
                                if isinstance(sub.get("media"), dict)
                                else None
                            )
                            if isinstance(img_src, str) and img_src.strip():
                                cap = str(sub.get("description") or "").strip()[:300] or None
                                remote_images.append({"url": img_src.strip(), "caption": cap})
                    else:
                        img_src = (
                            ((att.get("media") or {}).get("image") or {}).get("src")
                            if isinstance(att.get("media"), dict)
                            else None
                        )
                        if isinstance(img_src, str) and img_src.strip() and "photo" in mtype:
                            cap = str(att.get("description") or "").strip()[:300] or None
                            remote_images.append({"url": img_src.strip(), "caption": cap})

        return {
            "id": str(raw.get("id") or clean_id),
            "remote_deleted": False,
            "present_fields": present_fields,
            "title": title_val if title_val is not None else (redact_sensitive_text(msg_val or "", 140) or None),
            "message": msg_val,
            "published": is_pub_bool,
            "status": "published" if (is_pub_bool is not False) else "unpublished",
            "link": remote_link,
            "remote_images": remote_images,
            "has_remote_video": has_remote_video,
            "external_url": permalink,
            "create_date": raw.get("created_time"),
            "update_date": raw.get("updated_time"),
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
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)
        if "pages_read_engagement" not in account.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Facebook Page chưa được cấp quyền pages_read_engagement để tra cứu danh sách bài đăng.",
                retryable=False,
                platform=self.platform,
            )
        page_id = account.external_account_id
        if not META_ID_RE.fullmatch(page_id):
            raise SocialAPIError(422, "invalid_page_id", "Page ID không hợp lệ.", platform=self.platform)

        clean_offset = max(0, min(200, int(offset)))
        clean_limit = max(1, min(50, int(limit)))
        fetch_count = min(100, clean_offset + clean_limit)
        token_val = account.access_token.get_secret_value()

        resp = safe_provider_json_request(
            self._graph_url(
                f"/{page_id}/published_posts",
                query={
                    "fields": "id,message,created_time,permalink_url,full_picture,is_published",
                    "limit": fetch_count,
                },
                token_value=token_val,
            ),
            method="GET",
            headers={"Authorization": f"Bearer {token_val}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code >= 400 or isinstance(resp.data.get("error"), dict):
            self._check_graph_auth_or_transient_error(
                resp,
                default_code="meta_posts_list_failed",
                default_message="Không tải được danh sách bài đăng của Facebook Page.",
            )

        raw_posts = resp.data.get("data") if isinstance(resp.data.get("data"), list) else []
        sliced = raw_posts[clean_offset : clean_offset + clean_limit]
        items: list[dict[str, Any]] = []
        for entry in sliced:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            pid = str(entry["id"]).strip()
            msg_txt = str(entry.get("message") or "").strip()
            permalink = str(entry.get("permalink_url") or "").strip() or f"https://www.facebook.com/{pid}"
            items.append(
                {
                    "id": pid,
                    "title": redact_sensitive_text(msg_txt, 140) or None,
                    "type": "post",
                    "status": "published" if entry.get("is_published", True) else "unpublished",
                    "thumb": str(entry.get("full_picture") or "").strip()[:500] or None,
                    "external_url": permalink,
                    "create_date": entry.get("created_time"),
                }
            )

        paging = resp.data.get("paging") if isinstance(resp.data.get("paging"), dict) else {}
        cursors = paging.get("cursors") if isinstance(paging.get("cursors"), dict) else {}
        has_more = len(raw_posts) > (clean_offset + clean_limit) or bool(paging.get("next"))
        return {
            "platform": self.platform,
            "offset": clean_offset,
            "limit": clean_limit,
            "total": len(items),
            "has_more": has_more,
            "next_cursor": str(cursors.get("after") or "").strip() or None,
            "items": items,
        }

    def get_activity_metrics(self, account: SocialAccount, *, limit: int = 200) -> dict[str, Any]:
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)
        if "pages_read_engagement" not in account.granted_scopes:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Facebook Fanpage cần quyền pages_read_engagement để đọc số liệu tương tác và cảm xúc.",
                retryable=False,
                platform=self.platform,
            )
        page_id = account.external_account_id
        if not META_ID_RE.fullmatch(page_id):
            raise SocialAPIError(422, "invalid_page_id", "Page ID không hợp lệ.", platform=self.platform)

        token_val = account.access_token.get_secret_value()
        auth_hdrs = {"Authorization": f"Bearer {token_val}"}

        # 1. Page overview metrics
        page_resp = safe_provider_json_request(
            self._graph_url(
                f"/{page_id}",
                query={"fields": "id,name,followers_count,fan_count,talking_about_count,link"},
                token_value=token_val,
            ),
            method="GET",
            headers=auth_hdrs,
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if page_resp.status_code >= 400 or isinstance(page_resp.data.get("error"), dict):
            self._check_graph_auth_or_transient_error(
                page_resp,
                default_code="meta_page_overview_failed",
                default_message="Không đọc được chỉ số tổng quan của Facebook Fanpage.",
            )
        followers = max(0, int(page_resp.data.get("followers_count") or 0))
        fans = max(0, int(page_resp.data.get("fan_count") or followers))
        talking_about = max(0, int(page_resp.data.get("talking_about_count") or 0))

        # 2. Optional video views lookup (graceful fallback if endpoint or fields restricted)
        video_views_by_id: dict[str, int] = {}
        video_views_by_url: dict[str, int] = {}
        try:
            vid_resp = safe_provider_json_request(
                self._graph_url(
                    f"/{page_id}/videos",
                    query={"fields": "id,permalink_url,views", "limit": "50"},
                    token_value=token_val,
                ),
                method="GET",
                headers=auth_hdrs,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            if vid_resp.status_code < 400 and isinstance(vid_resp.data.get("data"), list):
                for v_entry in vid_resp.data["data"]:
                    if not isinstance(v_entry, dict):
                        continue
                    v_id = str(v_entry.get("id") or "").strip()
                    v_views = max(0, int(v_entry.get("views") or 0))
                    v_perm = str(v_entry.get("permalink_url") or "").strip()
                    if v_id:
                        video_views_by_id[v_id] = v_views
                    if v_perm:
                        video_views_by_url[v_perm.rstrip("/")] = v_views
        except SocialAPIError:
            pass

        # 3. Published posts with cursor pagination + full 6-emotion reaction breakdown
        clean_limit = max(1, min(250, int(limit)))
        rich_fields = (
            "id,message,created_time,permalink_url,full_picture,is_published,shares,"
            "comments.limit(0).summary(1),reactions.limit(0).summary(1),"
            "reactions.type(LIKE).limit(0).summary(1).as(rx_like),"
            "reactions.type(LOVE).limit(0).summary(1).as(rx_love),"
            "reactions.type(HAHA).limit(0).summary(1).as(rx_haha),"
            "reactions.type(WOW).limit(0).summary(1).as(rx_wow),"
            "reactions.type(SAD).limit(0).summary(1).as(rx_sad),"
            "reactions.type(ANGRY).limit(0).summary(1).as(rx_angry)"
        )
        basic_fields = (
            "id,message,created_time,permalink_url,full_picture,is_published,shares,"
            "comments.limit(0).summary(1),reactions.limit(0).summary(1)"
        )
        active_fields = rich_fields
        raw_posts: list[dict[str, Any]] = []
        after_cursor: str | None = None
        seen_cursors: set[str] = set()

        while len(raw_posts) < clean_limit:
            page_size = min(50, clean_limit - len(raw_posts))
            q_params: dict[str, Any] = {"fields": active_fields, "limit": page_size}
            if after_cursor:
                q_params["after"] = after_cursor
            posts_resp = safe_provider_json_request(
                self._graph_url(
                    f"/{page_id}/published_posts",
                    query=q_params,
                    token_value=token_val,
                ),
                method="GET",
                headers=auth_hdrs,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            if (posts_resp.status_code >= 400 or isinstance(posts_resp.data.get("error"), dict)) and active_fields == rich_fields and not raw_posts:
                active_fields = basic_fields
                q_params["fields"] = active_fields
                posts_resp = safe_provider_json_request(
                    self._graph_url(
                        f"/{page_id}/published_posts",
                        query=q_params,
                        token_value=token_val,
                    ),
                    method="GET",
                    headers=auth_hdrs,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
            if posts_resp.status_code >= 400 or isinstance(posts_resp.data.get("error"), dict):
                if raw_posts:
                    break
                self._check_graph_auth_or_transient_error(
                    posts_resp,
                    default_code="meta_posts_metrics_failed",
                    default_message="Không đọc được số liệu tương tác bài đăng Facebook Fanpage.",
                )

            batch = posts_resp.data.get("data") if isinstance(posts_resp.data.get("data"), list) else []
            if not batch:
                break
            raw_posts.extend(e for e in batch if isinstance(e, dict))
            paging = posts_resp.data.get("paging") if isinstance(posts_resp.data.get("paging"), dict) else {}
            cursors = paging.get("cursors") if isinstance(paging.get("cursors"), dict) else {}
            next_after = str(cursors.get("after") or "").strip()
            if not next_after or not paging.get("next") or next_after in seen_cursors:
                break
            seen_cursors.add(next_after)
            after_cursor = next_after

        def _summary_count(obj: Any) -> int:
            if isinstance(obj, dict) and isinstance(obj.get("summary"), dict):
                try:
                    return max(0, int(obj["summary"].get("total_count") or 0))
                except (TypeError, ValueError):
                    return 0
            return 0

        posts_out: list[dict[str, Any]] = []
        seen_post_ids: set[str] = set()
        for entry in raw_posts[:clean_limit]:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            ext_id = str(entry["id"]).strip()
            if ext_id in seen_post_ids:
                continue
            seen_post_ids.add(ext_id)
            msg_txt = str(entry.get("message") or "").strip()
            first_line = next((ln.strip() for ln in msg_txt.splitlines() if ln.strip()), "")
            permalink = str(entry.get("permalink_url") or "").strip() or f"https://www.facebook.com/{ext_id}"
            shares_obj = entry.get("shares") if isinstance(entry.get("shares"), dict) else {}
            try:
                shares_cnt = max(0, int(shares_obj.get("count") or 0))
            except (TypeError, ValueError):
                shares_cnt = 0
            comments_cnt = _summary_count(entry.get("comments"))
            reactions_total = _summary_count(entry.get("reactions"))

            rx_breakdown = {
                "like": _summary_count(entry.get("rx_like")),
                "love": _summary_count(entry.get("rx_love")),
                "haha": _summary_count(entry.get("rx_haha")),
                "wow": _summary_count(entry.get("rx_wow")),
                "sad": _summary_count(entry.get("rx_sad")),
                "angry": _summary_count(entry.get("rx_angry")),
            }
            rx_sum_parts = sum(rx_breakdown.values())
            if reactions_total > rx_sum_parts and "rx_like" not in entry:
                rx_breakdown["like"] = reactions_total
            elif rx_sum_parts > reactions_total:
                reactions_total = rx_sum_parts

            # Match video views if this post corresponds to a Page video
            views_cnt = 0
            suffix_id = ext_id.split("_")[-1]
            if suffix_id in video_views_by_id:
                views_cnt = video_views_by_id[suffix_id]
            else:
                for v_path, v_val in video_views_by_url.items():
                    if v_path and v_path in permalink:
                        views_cnt = v_val
                        break

            is_vid = "/videos/" in permalink or suffix_id in video_views_by_id
            posts_out.append(
                {
                    "external_post_id": ext_id,
                    "post_type": "video" if is_vid else "post",
                    "status": "published" if entry.get("is_published", True) else "unpublished",
                    "title": redact_sensitive_text(first_line or msg_txt, 180) or f"Bài đăng Fanpage #{suffix_id}",
                    "thumb_url": str(entry.get("full_picture") or "").strip()[:580] or None,
                    "external_url": permalink[:580],
                    "raw_created_at": entry.get("created_time"),
                    "views": views_cnt,
                    "reactions": reactions_total,
                    "comments": comments_cnt,
                    "shares": shares_cnt,
                    "reactions_breakdown": rx_breakdown,
                }
            )

        return {
            "followers_count": followers,
            "likes_or_fans_count": fans,
            "talking_about_count": talking_about,
            "posts": posts_out,
            "notes": [
                "Lấy trực tiếp 6 loại thả cảm xúc (Thích, Yêu thích, Haha, Wow, Buồn, Phẫn nộ), Bình luận và Chia sẻ trên từng bài đăng qua Graph API v21.0.",
            ],
        }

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
        page_tasks = account.capabilities.get("page_tasks") if isinstance(account.capabilities, dict) else None
        if isinstance(page_tasks, list) and "CREATE_CONTENT" not in page_tasks:
            raise SocialAPIError(
                status_code=409,
                code="permission_missing",
                message="Facebook Page chưa cấp quyền tác vụ CREATE_CONTENT.",
                platform=self.platform,
            )

        videos = [m for m in payload.media if m.media_kind == "video"]
        if videos:
            return self._publish_video(
                account=account,
                page_id=page_id,
                video_asset=videos[0],
                payload=payload,
            )

        token_val = account.access_token.get_secret_value()
        auth_headers = {"Authorization": f"Bearer {token_val}"}
        message = self._compose_message(payload)
        opts = payload.platform_options or {}
        is_published = bool(opts.get("published", True))
        images = [m for m in payload.media if m.media_kind == "image"]

        if images:
            if len(images) == 1:
                raw_url = images[0].public_url or build_public_media_url(
                    images[0].bucket, images[0].filename, platform=self.platform
                )
                img_url = validate_public_https_url(raw_url, field_name="media_url", platform=self.platform)
                photo_form: dict[str, Any] = {
                    "url": img_url,
                    "published": "true" if is_published else "false",
                }
                if message:
                    photo_form["caption"] = message
                resp = safe_provider_json_request(
                    self._graph_url(f"/{page_id}/photos", token_value=token_val),
                    method="POST",
                    headers=auth_headers,
                    form_body=photo_form,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
            else:
                media_fbids: list[str] = []
                for img in images[:10]:
                    raw_url = img.public_url or build_public_media_url(img.bucket, img.filename, platform=self.platform)
                    img_url = validate_public_https_url(raw_url, field_name="media_url", platform=self.platform)
                    up_resp = safe_provider_json_request(
                        self._graph_url(f"/{page_id}/photos", token_value=token_val),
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
                    "attached_media": [{"media_fbid": fbid} for fbid in media_fbids],
                    "published": is_published,
                }
                if message:
                    feed_body["message"] = message
                resp = safe_provider_json_request(
                    self._graph_url(f"/{page_id}/feed", token_value=token_val),
                    method="POST",
                    headers=auth_headers,
                    json_body=feed_body,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
        else:
            from social_link_preview import extract_first_public_web_url

            form_payload: dict[str, Any] = {"published": "true" if is_published else "false"}
            if message:
                form_payload["message"] = message
            if opts.get("link"):
                form_payload["link"] = validate_public_web_url(str(opts["link"]), field_name="link", platform=self.platform)
            elif message:
                inferred_link = extract_first_public_web_url(message)
                if inferred_link:
                    form_payload["link"] = inferred_link
            if not message and not form_payload.get("link"):
                raise SocialAPIError(
                    status_code=422,
                    code="facebook_content_required",
                    message="Bài đăng Facebook Page cần nội dung văn bản, liên kết hoặc hình ảnh.",
                    platform=self.platform,
                )
            resp = safe_provider_json_request(
                self._graph_url(f"/{page_id}/feed", token_value=token_val),
                method="POST",
                headers=auth_headers,
                form_body=form_payload,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )

        post_id = str(resp.data.get("post_id") or resp.data.get("id") or "").strip()
        if resp.status_code >= 400 or not post_id:
            return self._graph_publish_failure(resp)

        ext_url = f"https://www.facebook.com/{post_id}"
        if "pages_read_engagement" in account.granted_scopes:
            detail = self.get_post_detail(account, post_id, tolerate_errors=True)
            if isinstance(detail.get("external_url"), str) and detail["external_url"].strip():
                ext_url = detail["external_url"].strip()

        return PublishResult(
            status="published",
            external_post_id=post_id,
            external_url=ext_url,
        )

    def _graph_publish_failure(self, resp: Any) -> PublishResult:
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        if err_code in META_AUTH_ERROR_CODES or resp.status_code == 401:
            return PublishResult(
                status="failed",
                retryable=False,
                error_code="meta_err_190",
                error_message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
            )
        if err_code in META_PERMISSION_ERROR_CODES or resp.status_code == 403:
            return PublishResult(
                status="unsupported",
                retryable=False,
                error_code=f"meta_err_{err_code}" if err_code is not None else "permission_missing",
                error_message=redact_sensitive_text(
                    err_obj.get("message") or "Ứng dụng hoặc Page thiếu quyền đăng nội dung lên Facebook Page.",
                    220,
                ),
            )
        retryable = resp.status_code in {429, 500, 502, 503, 504} or err_code in META_TRANSIENT_ERROR_CODES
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

    def _publish_video(
        self,
        *,
        account: SocialAccount,
        page_id: str,
        video_asset: Any,
        payload: PublishPayload,
    ) -> PublishResult:
        """Official Meta Graph Video Resumable Upload (start -> transfer -> finish) without R2."""
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)
        if not video_asset.local_path or not os.path.isfile(video_asset.local_path):
            raise SocialAPIError(
                status_code=422,
                code="video_local_file_missing",
                message="Không tìm thấy tệp video nguồn trên máy chủ để tải lên Facebook Fanpage.",
                retryable=False,
                platform=self.platform,
            )
        fname_low = video_asset.filename.lower()
        if not (fname_low.endswith(".mp4") or fname_low.endswith(".mov")):
            raise SocialAPIError(
                status_code=422,
                code="facebook_video_format_invalid",
                message="Facebook Fanpage chỉ hỗ trợ đăng video thường định dạng MP4 hoặc MOV.",
                retryable=False,
                platform=self.platform,
            )
        file_size = os.path.getsize(video_asset.local_path)
        if file_size <= 0 or file_size > FACEBOOK_MAX_VIDEO_BYTES:
            raise SocialAPIError(
                status_code=422,
                code="facebook_video_too_large",
                message=f"Dung lượng video Facebook Fanpage không hợp lệ (tối đa {FACEBOOK_MAX_VIDEO_BYTES // (1024 * 1024)} MB).",
                retryable=False,
                platform=self.platform,
            )

        token_val = account.access_token.get_secret_value()
        auth_headers = {"Authorization": f"Bearer {token_val}"}
        video_endpoint = self._graph_video_url(f"/{page_id}/videos", token_value=token_val)

        # Phase 1: start
        start_resp = safe_provider_json_request(
            video_endpoint,
            method="POST",
            headers=auth_headers,
            form_body={
                "upload_phase": "start",
                "file_size": str(file_size),
            },
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
            timeout=30.0,
        )
        if start_resp.status_code >= 400:
            return self._graph_publish_failure(start_resp)
        upload_session_id = str(start_resp.data.get("upload_session_id") or "").strip()
        video_id = str(start_resp.data.get("video_id") or "").strip()
        try:
            start_offset = int(start_resp.data.get("start_offset", 0))
            end_offset = int(start_resp.data.get("end_offset", 0))
        except (TypeError, ValueError):
            start_offset, end_offset = 0, 0
        if not upload_session_id or not video_id:
            return self._graph_publish_failure(start_resp)

        # Phase 2: transfer slices directly from disk (O(1) RAM)
        safety_chunks = 0
        while start_offset < end_offset and safety_chunks < 400:
            safety_chunks += 1
            chunk_len = end_offset - start_offset
            transfer_resp = safe_provider_multipart_request(
                video_endpoint,
                headers=auth_headers,
                fields={
                    "upload_phase": "transfer",
                    "upload_session_id": upload_session_id,
                    "start_offset": str(start_offset),
                },
                file_field_name="video_file_chunk",
                file_path=video_asset.local_path,
                file_name=video_asset.filename,
                file_mime=video_asset.mime_type or "video/mp4",
                slice_start=start_offset,
                slice_length=chunk_len,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
                timeout=120.0,
            )
            if transfer_resp.status_code >= 400:
                return self._graph_publish_failure(transfer_resp)
            try:
                next_start = int(transfer_resp.data.get("start_offset", end_offset))
                next_end = int(transfer_resp.data.get("end_offset", end_offset))
            except (TypeError, ValueError):
                return PublishResult(
                    status="failed",
                    retryable=True,
                    error_code="facebook_video_transfer_offset_invalid",
                    error_message="Meta Graph Video API trả về vị trí chunk không hợp lệ.",
                )
            if next_start <= start_offset and next_start < next_end:
                return PublishResult(
                    status="failed",
                    retryable=True,
                    error_code="facebook_video_transfer_stalled",
                    error_message="Luồng truyền chunk video Facebook bị kẹt tiến trình.",
                )
            start_offset, end_offset = next_start, next_end

        # Checkpoint video_id BEFORE finish so if network drops during finish, reclaim/poll reconciles
        # the already-created video_id instead of uploading a duplicate video!
        if callable(payload.checkpoint_fn):
            payload.checkpoint_fn(f"fb_vid:{video_id}")

        # Phase 3: finish
        opts = payload.platform_options or {}
        is_published = bool(opts.get("published", True))
        message = self._compose_message(payload)
        vid_title = str(opts.get("title") or payload.title or "").strip()[:255]

        cover_assets = [m for m in payload.media if m.media_kind == "image" and m.role == "video_cover"]
        finish_fields: dict[str, Any] = {
            "upload_phase": "finish",
            "upload_session_id": upload_session_id,
            "published": "true" if is_published else "false",
        }
        if message:
            finish_fields["description"] = message
        if vid_title:
            finish_fields["title"] = vid_title

        try:
            if cover_assets and cover_assets[0].local_path and os.path.isfile(cover_assets[0].local_path):
                finish_resp = safe_provider_multipart_request(
                    video_endpoint,
                    headers=auth_headers,
                    fields=finish_fields,
                    file_field_name="thumb",
                    file_path=cover_assets[0].local_path,
                    file_name=cover_assets[0].filename,
                    file_mime=cover_assets[0].mime_type or "image/jpeg",
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                    timeout=60.0,
                )
            else:
                finish_resp = safe_provider_json_request(
                    video_endpoint,
                    method="POST",
                    headers=auth_headers,
                    form_body=finish_fields,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                    timeout=60.0,
                )
        except SocialAPIError as exc:
            if exc.code in {"provider_timeout", "provider_network_error"}:
                # Reconcile via poll_status rather than re-uploading a duplicate video!
                return self.poll_status(account, f"fb_vid:{video_id}")
            raise

        if finish_resp.status_code >= 400 or finish_resp.data.get("success") is False:
            return self._graph_publish_failure(finish_resp)

        return self.poll_status(account, f"fb_vid:{video_id}")

    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult:
        clean_pid = str(provider_id or "").strip()
        if clean_pid.startswith("fb_vid:"):
            video_id = clean_pid.split(":", 1)[1].strip()
        else:
            video_id = clean_pid
        if not video_id or not META_ID_RE.fullmatch(video_id):
            return PublishResult(
                status="failed",
                retryable=False,
                error_code="invalid_video_id",
                error_message="Mã video Facebook không hợp lệ khi kiểm tra trạng thái.",
            )
        if account.access_token is None:
            raise SocialAPIError(409, "token_missing", "Thiếu Page Access Token.", platform=self.platform)

        # If legacy non-prefixed post_id, keep instant resolution
        if not clean_pid.startswith("fb_vid:"):
            return PublishResult(
                status="published",
                external_post_id=video_id,
                external_url=f"https://www.facebook.com/{video_id}",
            )

        token_val = account.access_token.get_secret_value()
        page_id = str(account.external_account_id or "").strip()
        resp = safe_provider_json_request(
            self._graph_url(
                f"/{video_id}",
                query={"fields": "id,status,permalink_url,published"},
                token_value=token_val,
            ),
            method="GET",
            headers={"Authorization": f"Bearer {token_val}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code in {429, 500, 502, 503, 504}:
            return PublishResult(
                status="publishing",
                provider_publish_id=clean_pid,
                retryable=True,
                retry_after_seconds=resp.retry_after_seconds,
            )
        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        if err_code in META_AUTH_ERROR_CODES or resp.status_code == 401:
            raise SocialAPIError(
                status_code=401,
                code="meta_err_190",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi.",
                retryable=False,
                platform=self.platform,
            )
        if resp.status_code >= 400:
            return PublishResult(
                status="failed",
                provider_publish_id=clean_pid,
                retryable=err_code in META_TRANSIENT_ERROR_CODES,
                error_code=f"meta_video_status_err_{err_code or resp.status_code}",
                error_message=redact_sensitive_text(err_obj.get("message") or "Không đọc được trạng thái xử lý video trên Facebook.", 220),
            )

        status_obj = resp.data.get("status") if isinstance(resp.data.get("status"), dict) else {}
        vid_status = str(status_obj.get("video_status") or "ready").strip().lower()
        if vid_status in {"processing", "uploading"}:
            return PublishResult(
                status="publishing",
                provider_publish_id=clean_pid,
                retryable=True,
            )
        if vid_status in {"error", "expired"}:
            proc_err = status_obj.get("processing_phase", {}) if isinstance(status_obj.get("processing_phase"), dict) else {}
            err_detail = str(proc_err.get("error", {}).get("message") if isinstance(proc_err.get("error"), dict) else "") or "Facebook báo lỗi khi mã hóa tệp video."
            return PublishResult(
                status="failed",
                provider_publish_id=clean_pid,
                retryable=False,
                error_code="facebook_video_processing_failed",
                error_message=redact_sensitive_text(err_detail, 220),
            )

        raw_perm = str(resp.data.get("permalink_url") or "").strip()
        if raw_perm.startswith("http://") or raw_perm.startswith("https://"):
            ext_url = raw_perm
        elif raw_perm.startswith("/"):
            ext_url = f"https://www.facebook.com{raw_perm}"
        elif page_id:
            ext_url = f"https://www.facebook.com/{page_id}/videos/{video_id}"
        else:
            ext_url = f"https://www.facebook.com/{video_id}"

        return PublishResult(
            status="published",
            external_post_id=video_id,
            external_url=ext_url,
            provider_publish_id=clean_pid,
        )

    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult:
        if account.access_token is None:
            return ActionResult(status="failed", code="token_missing", message="Thiếu Page Access Token.")
        if "pages_manage_posts" not in account.granted_scopes:
            return ActionResult(
                status="unsupported",
                code="permission_missing",
                message="Tài khoản Facebook Page thiếu quyền pages_manage_posts để chỉnh sửa bài đăng.",
                retryable=False,
            )
        if not META_ID_RE.fullmatch(post_id):
            return ActionResult(status="failed", code="invalid_post_id", message="Mã bài đăng Facebook không hợp lệ.")

        message = self._compose_message(payload)
        if not message:
            return ActionResult(
                status="failed",
                code="facebook_message_required",
                message="Nội dung văn bản cập nhật bài đăng Facebook Page không được để trống.",
                retryable=False,
            )

        opts = payload.platform_options or {}
        token_val = account.access_token.get_secret_value()
        is_video_node = ("_" not in post_id) or any(m.media_kind == "video" for m in payload.media)

        if is_video_node:
            form_data: dict[str, Any] = {"description": message}
            vid_title = str(opts.get("title") or payload.title or "").strip()[:255]
            if vid_title:
                form_data["title"] = vid_title
            if isinstance(opts.get("published"), bool):
                form_data["published"] = "true" if opts["published"] else "false"
            resp = safe_provider_json_request(
                self._graph_url(f"/{post_id}", token_value=token_val),
                method="POST",
                headers={"Authorization": f"Bearer {token_val}"},
                form_body=form_data,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            if (
                "published" in form_data
                and (resp.status_code >= 400 or isinstance(resp.data.get("error"), dict))
            ):
                fallback_video_form: dict[str, Any] = {"description": message}
                if vid_title:
                    fallback_video_form["title"] = vid_title
                resp = safe_provider_json_request(
                    self._graph_url(f"/{post_id}", token_value=token_val),
                    method="POST",
                    headers={"Authorization": f"Bearer {token_val}"},
                    form_body=fallback_video_form,
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
        else:
            form_data = {"message": message}
            if opts.get("published") is True:
                form_data["is_published"] = "true"
            resp = safe_provider_json_request(
                self._graph_url(f"/{post_id}", token_value=token_val),
                method="POST",
                headers={"Authorization": f"Bearer {token_val}"},
                form_body=form_data,
                allowed_hosts=META_ALLOWED_HOSTS,
                platform=self.platform,
            )
            if (
                "is_published" in form_data
                and (resp.status_code >= 400 or isinstance(resp.data.get("error"), dict))
            ):
                resp = safe_provider_json_request(
                    self._graph_url(f"/{post_id}", token_value=token_val),
                    method="POST",
                    headers={"Authorization": f"Bearer {token_val}"},
                    form_body={"message": message},
                    allowed_hosts=META_ALLOWED_HOSTS,
                    platform=self.platform,
                )
        if resp.status_code < 400 and resp.data.get("success") is not False and not isinstance(resp.data.get("error"), dict):
            return ActionResult(status="succeeded", code="updated", message="Đã cập nhật nội dung bài đăng Facebook Page.")

        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        if err_code in META_AUTH_ERROR_CODES or resp.status_code == 401:
            return ActionResult(
                status="failed",
                code="meta_err_190",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
                retryable=False,
            )
        if resp.status_code in {429, 500, 502, 503, 504} or err_code in META_TRANSIENT_ERROR_CODES:
            return ActionResult(
                status="failed",
                code=f"meta_err_{err_code or resp.status_code}",
                message="Meta Graph API tạm thời quá tải khi cập nhật bài đăng.",
                retryable=True,
            )
        if err_code in {3, 10, 100, 200} or resp.status_code == 403:
            return ActionResult(
                status="manual_required",
                code="manual_required",
                message=META_MANUAL_EDIT_MESSAGE,
                retryable=False,
                external_url=f"https://www.facebook.com/{post_id}",
            )
        return ActionResult(
            status="failed",
            code=f"meta_err_{err_code or resp.status_code}",
            message=redact_sensitive_text(err_obj.get("message") or "Meta không cho phép chỉnh sửa bài đăng này.", 220),
            retryable=False,
        )

    def delete(self, account: SocialAccount, post_id: str) -> ActionResult:
        if not social_cfg_bool("META_APP_DELETE_API_APPROVED", True) or "pages_manage_posts" not in account.granted_scopes:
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

        token_val = account.access_token.get_secret_value()
        resp = safe_provider_json_request(
            self._graph_url(f"/{post_id}", token_value=token_val),
            method="DELETE",
            headers={"Authorization": f"Bearer {token_val}"},
            allowed_hosts=META_ALLOWED_HOSTS,
            platform=self.platform,
        )
        if resp.status_code < 400 and resp.data.get("success") is True:
            return ActionResult(status="succeeded", code="deleted", message="Đã xóa bài đăng trên Facebook Page.")

        err_obj = resp.data.get("error") if isinstance(resp.data.get("error"), dict) else {}
        err_code = err_obj.get("code")
        err_subcode = err_obj.get("error_subcode")
        err_msg_low = str(err_obj.get("message") or "").lower()
        if err_code in META_AUTH_ERROR_CODES or resp.status_code == 401:
            return ActionResult(
                status="failed",
                code="meta_err_190",
                message="Page Access Token đã hết hiệu lực hoặc bị thu hồi; hãy kết nối lại Facebook Page.",
                retryable=False,
            )
        if resp.status_code in {429, 500, 502, 503, 504} or err_code in META_TRANSIENT_ERROR_CODES:
            return ActionResult(
                status="failed",
                code=f"meta_err_{err_code or resp.status_code}",
                message="Meta Graph API tạm thời quá tải khi xóa bài đăng.",
                retryable=True,
            )
        # If the post was already deleted directly on Facebook before Sota sent DELETE, treat as idempotent success!
        if (
            (err_code == 100 and (err_subcode == 33 or "does not exist" in err_msg_low))
            or err_code == 803
        ) and self._confirm_page_token_alive_for_not_found(account, token_val):
            return ActionResult(
                status="succeeded",
                code="already_deleted_remotely",
                message="Bài đăng đã được xóa trên Facebook Page từ trước; đã gỡ khỏi hệ thống.",
            )
        if (
            err_code == 10
            and "does not exist" in err_msg_low
            and self._confirm_page_read_engagement_alive(account, token_val)
        ):
            return ActionResult(
                status="succeeded",
                code="already_deleted_remotely",
                message="Bài đăng đã được xóa trên Facebook Page từ trước; đã gỡ khỏi hệ thống.",
            )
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
            retryable=False,
        )
