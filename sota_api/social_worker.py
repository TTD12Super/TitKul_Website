from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import secrets
import signal
import socket
import sys
import time
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import pymysql
from PIL import Image

from social_providers import (
    ActionResult,
    MediaAssetRef,
    OAUTH_PLATFORMS,
    PublishPayload,
    PublishResult,
    SecretStr,
    SocialAccount,
    build_public_media_url,
    get_social_provider,
)
from social_security import (
    SocialAPIError,
    decrypt_social_secret,
    encrypt_social_secret,
    format_utc_iso8601,
    redact_sensitive_text,
    utc_now,
)
from thumb_service import lstat_regular_file, read_regular_file_nofollow


AUTH_FAILURE_CODES = frozenset({
    "reauthorization_required",
    "token_missing",
    "refresh_token_missing",
    "token_decryption_failed",
    "meta_err_190",
    "tiktok_access_token_invalid",
    "zalo_err_-216",
})


def _parse_db_dt(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None, microsecond=0)
    if isinstance(raw, str):
        clean = raw.strip().replace("Z", "")
        if not clean:
            return None
        try:
            return datetime.fromisoformat(clean).replace(tzinfo=None, microsecond=0)
        except ValueError:
            return None
    return None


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


def compute_backoff_seconds(attempt: int, retry_after_seconds: int | None = None) -> int:
    if retry_after_seconds is not None and int(retry_after_seconds) > 0:
        return min(86400, max(1, int(retry_after_seconds)))
    exp = max(0, min(10, int(attempt)))
    return min(3600, 30 * (2 ** exp))


def reconcile_social_post_state(
    conn: pymysql.Connection,
    *,
    table_name_fn: Callable[[str], str],
    post_id: int,
    now: datetime | None = None,
) -> str:
    """
    Reconcile parent `table_social_posts.state` truthfully from all active targets.
    Partial failure across multiple targets becomes `'partial'`, NEVER `'published'`.
    """
    ts = now or utc_now()
    t_posts = table_name_fn("social_posts")
    t_targets = table_name_fn("social_post_targets")

    with conn.cursor() as cur:
        cur.execute(
            f"SELECT state, scheduled_at, deleted_at FROM `{t_posts}` WHERE id=%s LIMIT 1",
            (post_id,),
        )
        post_row = cur.fetchone()
        if not post_row or post_row.get("deleted_at") is not None:
            return "cancelled"
        current_post_state = str(post_row.get("state") or "draft")
        if current_post_state == "cancelled":
            return "cancelled"

        cur.execute(
            f"SELECT platform, state FROM `{t_targets}` WHERE post_id=%s AND state != 'deleted'",
            (post_id,),
        )
        target_rows = cur.fetchall()

        if not target_rows:
            next_state = "draft"
        else:
            states = [str(r["state"]) for r in target_rows]
            done_states = {"published", "manually_shared"}
            inflight_states = {"queued", "publishing", "delete_queued"}
            failed_states = {"failed", "unsupported"}

            if any(s in inflight_states for s in states):
                sched_dt = _parse_db_dt(post_row.get("scheduled_at"))
                oauth_states = [str(r["state"]) for r in target_rows if str(r["platform"]) in OAUTH_PLATFORMS]
                if (
                    current_post_state == "scheduled"
                    and sched_dt is not None
                    and sched_dt > ts
                    and oauth_states
                    and all(s == "queued" for s in oauth_states)
                    and not any(s in failed_states for s in states)
                ):
                    next_state = "scheduled"
                else:
                    next_state = "publishing"
            elif all(s in done_states for s in states):
                next_state = "published"
            elif any(s in done_states for s in states):
                next_state = "partial"
            elif any(s in failed_states for s in states):
                next_state = "failed"
            else:
                next_state = "draft"

        cur.execute(
            f"UPDATE `{t_posts}` SET `state`=%s, `updated_at`=%s WHERE id=%s AND deleted_at IS NULL",
            (next_state, ts, post_id),
        )
    return next_state


def _atomic_write_bytes(target: Path, content: bytes) -> None:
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


def _account_aad(platform: str, external_account_id: str, token_kind: str) -> str:
    return f"social_account:{platform}:{external_account_id}:{token_kind}"


class SocialWorker:
    """
    Standalone MySQL lease-based worker for Social Publishing jobs.
    Uses atomic conditional UPDATE without SKIP LOCKED and guarantees crash-safe idempotency.
    """

    def __init__(
        self,
        *,
        connection_factory: Callable[[], Any],
        table_name_fn: Callable[[str], str],
        safe_upload_path_fn: Callable[[str, Any], Path | None],
        upload_root_fn: Callable[[], Path],
        audit_log_fn: Callable[..., None],
        allowed_media_buckets: frozenset[str],
        worker_id: str | None = None,
        lease_seconds: int = 90,
        poll_initial_delay_seconds: int = 10,
    ) -> None:
        self._connection_factory = connection_factory
        self._table_name = table_name_fn
        self._safe_upload_path = safe_upload_path_fn
        self._upload_root = upload_root_fn
        self._audit_log = audit_log_fn
        self._allowed_buckets = allowed_media_buckets
        self.worker_id = (worker_id or f"{socket.gethostname()}:{os.getpid()}:{secrets.token_hex(4)}")[:128]
        self.lease_seconds = max(15, int(lease_seconds))
        self.poll_initial_delay_seconds = max(1, int(poll_initial_delay_seconds))

    def claim_next_job(self, *, now: datetime | None = None, scan_limit: int = 10) -> dict[str, Any] | None:
        ts = now or utc_now()
        lease_until = ts + timedelta(seconds=self.lease_seconds)
        t_jobs = self._table_name("social_jobs")

        with self._connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id FROM `{t_jobs}` "
                    "WHERE (`state`='queued' AND `available_at` <= %s) "
                    "   OR (`state`='running' AND `lease_until` < %s) "
                    "ORDER BY `available_at` ASC, `id` ASC LIMIT %s",
                    (ts, ts, max(1, int(scan_limit))),
                )
                candidates = [int(r["id"]) for r in cur.fetchall()]

            for job_id in candidates:
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET "
                        "`state`='running', `locked_by`=%s, `lease_until`=%s, `updated_at`=%s "
                        "WHERE id=%s AND ("
                        "  (`state`='queued' AND `available_at` <= %s) "
                        "  OR (`state`='running' AND `lease_until` < %s)"
                        ")",
                        (self.worker_id, lease_until, ts, job_id, ts, ts),
                    )
                    claimed = int(cur.rowcount or 0) == 1
                conn.commit()
                if claimed:
                    with conn.cursor() as cur:
                        cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
                        row = cur.fetchone()
                    if row:
                        return row
        return None

    def run_once(self, *, max_jobs: int = 20, now: datetime | None = None) -> list[dict[str, Any]]:
        processed: list[dict[str, Any]] = []
        for _ in range(max(1, int(max_jobs))):
            job_row = self.claim_next_job(now=now)
            if job_row is None:
                break
            outcome = self.process_claimed_job(job_row, now=now)
            processed.append(outcome)
        return processed

    def _prepare_account_with_valid_token(
        self,
        conn: pymysql.Connection,
        account_row: dict[str, Any],
        *,
        now: datetime,
    ) -> SocialAccount:
        platform = str(account_row["platform"])
        account_id = int(account_row["id"])
        ext_id = str(account_row["external_account_id"])

        if (
            not int(account_row.get("is_active") or 0)
            or str(account_row.get("status")) != "connected"
            or not account_row.get("access_token_ciphertext")
        ):
            raise SocialAPIError(
                status_code=409,
                code="account_not_connected",
                message="Tài khoản mạng xã hội đã ngắt kết nối hoặc cần cấp quyền lại.",
                retryable=False,
                platform=platform,
            )

        key_ver = int(account_row.get("token_key_version") or 1)
        plain_access = decrypt_social_secret(
            str(account_row["access_token_ciphertext"]),
            aad_context=_account_aad(platform, ext_id, "access_token"),
            key_version=key_ver,
        )
        plain_refresh: str | None = None
        if account_row.get("refresh_token_ciphertext"):
            plain_refresh = decrypt_social_secret(
                str(account_row["refresh_token_ciphertext"]),
                aad_context=_account_aad(platform, ext_id, "refresh_token"),
                key_version=key_ver,
            )

        scopes = tuple(str(s) for s in _parse_json_list(account_row.get("granted_scopes")) if str(s).strip())
        caps = _parse_json_dict(account_row.get("capabilities_json"))
        access_exp = _parse_db_dt(account_row.get("access_token_expires_at"))
        refresh_exp = _parse_db_dt(account_row.get("refresh_token_expires_at"))

        acc_obj = SocialAccount(
            id=account_id,
            platform=platform,
            external_account_id=ext_id,
            display_name=str(account_row.get("display_name") or ""),
            status=str(account_row.get("status") or "connected"),
            granted_scopes=scopes,
            capabilities=caps,
            access_token=SecretStr(plain_access),
            refresh_token=SecretStr(plain_refresh) if plain_refresh else None,
            access_token_expires_at=access_exp,
            refresh_token_expires_at=refresh_exp,
        )

        # Proactively refresh if token is expired or expiring within 60 seconds.
        if access_exp is not None and access_exp <= (now + timedelta(seconds=60)) and acc_obj.refresh_token is not None:
            provider = get_social_provider(platform)
            refreshed = provider.refresh_token(acc_obj)
            new_access_plain = refreshed.access_token.get_secret_value()
            new_refresh_plain = (
                refreshed.refresh_token.get_secret_value()
                if refreshed.refresh_token is not None
                else plain_refresh
            )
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
            new_scopes = refreshed.granted_scopes or scopes
            new_access_exp = refreshed.access_token_expires_at or access_exp
            new_refresh_exp = refreshed.refresh_token_expires_at or refresh_exp

            t_accounts = self._table_name("social_accounts")
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_accounts}` SET "
                    "`access_token_ciphertext`=%s, `refresh_token_ciphertext`=%s, "
                    "`access_token_expires_at`=%s, `refresh_token_expires_at`=%s, "
                    "`granted_scopes`=%s, `token_key_version`=%s, `updated_at`=%s, `last_checked_at`=%s "
                    "WHERE id=%s",
                    (
                        new_access_ct,
                        new_refresh_ct,
                        new_access_exp,
                        new_refresh_exp,
                        json.dumps(list(new_scopes), ensure_ascii=False, separators=(",", ":")),
                        active_ver,
                        now,
                        now,
                        account_id,
                    ),
                )
            conn.commit()
            acc_obj.access_token = SecretStr(new_access_plain)
            acc_obj.refresh_token = SecretStr(new_refresh_plain) if new_refresh_plain else None
            acc_obj.granted_scopes = new_scopes
            acc_obj.access_token_expires_at = new_access_exp
            acc_obj.refresh_token_expires_at = new_refresh_exp

        return acc_obj

    def _convert_png_to_tiktok_jpeg_if_needed(self, bucket: str, filename: str, raw_bytes: bytes) -> tuple[str, str, bytes]:
        suffix = Path(filename).suffix.lower()
        if suffix != ".png":
            return bucket, filename, raw_bytes

        try:
            Image.MAX_IMAGE_PIXELS = 20_000_000
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw_bytes)) as opened:
                    rgba = opened.convert("RGBA")
                    rgb = Image.new("RGB", rgba.size, (255, 255, 255))
                    rgb.paste(rgba, mask=rgba.getchannel("A"))
                    out = io.BytesIO()
                    rgb.save(out, format="JPEG", quality=90, optimize=True)
                    jpg_bytes = out.getvalue()
        except Exception as exc:
            raise SocialAPIError(
                status_code=422,
                code="tiktok_invalid_photo_format",
                message="Không chuyển đổi được ảnh PNG sang JPEG cho TikTok PHOTO.",
                retryable=False,
                platform="tiktok",
            ) from exc

        digest = hashlib.sha256(raw_bytes).hexdigest()[:24]
        jpg_name = f"tt_{digest}.jpg"
        upload_root = self._upload_root()
        social_dir = upload_root / "social"
        if social_dir.is_symlink():
            raise SocialAPIError(422, "invalid_upload_dir", "Thư mục upload/social không hợp lệ.", platform="tiktok")
        resolved_dir = social_dir.resolve()
        if not resolved_dir.is_relative_to(upload_root.resolve()):
            raise SocialAPIError(422, "invalid_upload_dir", "Đường dẫn upload/social không hợp lệ.", platform="tiktok")
        resolved_dir.mkdir(mode=0o750, parents=True, exist_ok=True)
        dest = resolved_dir / jpg_name
        if not dest.exists():
            _atomic_write_bytes(dest, jpg_bytes)
        return "social", jpg_name, jpg_bytes

    def _build_media_asset_refs(self, raw_media_list: list[Any], *, platform: str) -> tuple[MediaAssetRef, ...]:
        refs: list[MediaAssetRef] = []
        for item in raw_media_list:
            if not isinstance(item, dict):
                continue
            bucket = str(item.get("bucket") or "").strip()
            filename = str(item.get("filename") or "").strip()
            if bucket not in self._allowed_buckets:
                raise SocialAPIError(
                    status_code=422,
                    code="disallowed_media_bucket",
                    message="Tệp media không thuộc thư mục được phép xuất bản.",
                    retryable=False,
                    platform=platform,
                )
            resolved = self._safe_upload_path(bucket, filename)
            if resolved is None:
                raise SocialAPIError(
                    status_code=422,
                    code="media_file_not_found",
                    message=f"Tệp media đính kèm upload/{bucket}/{filename} không còn tồn tại.",
                    retryable=False,
                    platform=platform,
                )
            lstat_regular_file(resolved)
            raw_bytes = read_regular_file_nofollow(resolved)
            media_kind = str(item.get("media_kind") or "image")
            mime_type = str(item.get("mime_type") or "image/jpeg")

            eff_bucket, eff_filename, eff_bytes = bucket, filename, raw_bytes
            if platform == "tiktok" and media_kind == "image" and Path(filename).suffix.lower() == ".png":
                eff_bucket, eff_filename, eff_bytes = self._convert_png_to_tiktok_jpeg_if_needed(
                    bucket, filename, raw_bytes
                )
                mime_type = "image/jpeg"

            pub_url = build_public_media_url(eff_bucket, eff_filename, platform=platform)
            refs.append(
                MediaAssetRef(
                    bucket=eff_bucket,
                    filename=eff_filename,
                    mime_type=mime_type,
                    media_kind=media_kind,
                    size_bytes=len(eff_bytes),
                    sha256=hashlib.sha256(eff_bytes).hexdigest(),
                    width=int(item["width"]) if isinstance(item.get("width"), int) else None,
                    height=int(item["height"]) if isinstance(item.get("height"), int) else None,
                    public_url=pub_url,
                )
            )
        return tuple(refs)

    def _enqueue_poll_status_job(
        self,
        conn: pymysql.Connection,
        *,
        target_id: int,
        account_id: int,
        provider_publish_id: str,
        now: datetime,
    ) -> int:
        t_jobs = self._table_name("social_jobs")
        idem_key = f"poll:target:{target_id}:pub:{provider_publish_id}"[:191]
        available_at = now + timedelta(seconds=self.poll_initial_delay_seconds)
        payload_json = json.dumps(
            {"provider_publish_id": provider_publish_id},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT id, state FROM `{t_jobs}` WHERE idempotency_key=%s LIMIT 1",
                (idem_key,),
            )
            existing = cur.fetchone()
            if existing:
                poll_job_id = int(existing["id"])
                if str(existing["state"]) in {"failed", "cancelled", "dead_letter"}:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET `state`='queued', `available_at`=%s, `attempt_count`=0, "
                        "`lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s WHERE id=%s",
                        (available_at, now, poll_job_id),
                    )
                return poll_job_id

            cur.execute(
                f"INSERT INTO `{t_jobs}` "
                "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                "`max_attempts`, `lease_until`, `locked_by`, `idempotency_key`, `payload_json`, `created_at`, `updated_at`) "
                "VALUES (%s, %s, 'poll_status', 'queued', %s, 0, 8, NULL, NULL, %s, %s, %s, %s)",
                (target_id, account_id, available_at, idem_key, payload_json, now, now),
            )
            return int(cur.lastrowid)

    def _finish_job_succeeded(
        self,
        conn: pymysql.Connection,
        *,
        job_id: int,
        result_dict: dict[str, Any],
        now: datetime,
    ) -> None:
        t_jobs = self._table_name("social_jobs")
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_jobs}` SET `state`='succeeded', `lease_until`=NULL, `locked_by`=NULL, "
                "`result_json`=%s, `last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                (
                    json.dumps(result_dict, ensure_ascii=False, separators=(",", ":"))[:4000],
                    now,
                    job_id,
                ),
            )

    def _finish_job_cancelled(
        self,
        conn: pymysql.Connection,
        *,
        job_id: int,
        reason: str,
        now: datetime,
    ) -> dict[str, Any]:
        t_jobs = self._table_name("social_jobs")
        safe_reason = redact_sensitive_text(reason, 200)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                "`last_error_code`='cancelled', `last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                (safe_reason, now, job_id),
            )
        conn.commit()
        return {"job_id": job_id, "state": "cancelled", "reason": safe_reason}

    def _handle_job_failure(
        self,
        conn: pymysql.Connection,
        *,
        job_row: dict[str, Any],
        target_row: dict[str, Any] | None,
        account_id: int | None,
        platform: str | None,
        error_code: str,
        error_message: str,
        retryable: bool,
        retry_after_seconds: int | None,
        now: datetime,
        keep_target_published_on_delete_fail: bool = True,
    ) -> dict[str, Any]:
        job_id = int(job_row["id"])
        job_type = str(job_row["job_type"])
        attempt = int(job_row.get("attempt_count") or 0) + 1
        max_attempts = max(1, int(job_row.get("max_attempts") or 4))

        safe_code = redact_sensitive_text(error_code or "provider_error", 80).replace(" ", "_")[:80]
        safe_msg = redact_sensitive_text(error_message or "Tác vụ mạng xã hội gặp lỗi.", 480)

        t_jobs = self._table_name("social_jobs")
        t_targets = self._table_name("social_post_targets")
        t_accounts = self._table_name("social_accounts")

        will_retry = bool(retryable and attempt < max_attempts)
        if will_retry:
            delay = compute_backoff_seconds(attempt, retry_after_seconds)
            next_available = now + timedelta(seconds=delay)
            final_job_state = "queued"
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_jobs}` SET `state`='queued', `attempt_count`=%s, `available_at`=%s, "
                    "`lease_until`=NULL, `locked_by`=NULL, `last_error_code`=%s, `last_error_message`=%s, `updated_at`=%s "
                    "WHERE id=%s",
                    (attempt, next_available, safe_code, safe_msg, now, job_id),
                )
                if target_row is not None:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `last_attempt_at`=%s, `attempt_count`=`attempt_count` + 1, "
                        "`last_error_code`=%s, `last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                        (now, safe_code, safe_msg, now, int(target_row["id"])),
                    )
        else:
            final_job_state = "dead_letter" if retryable else "failed"
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_jobs}` SET `state`=%s, `attempt_count`=%s, `lease_until`=NULL, `locked_by`=NULL, "
                    "`last_error_code`=%s, `last_error_message`=%s, `updated_at`=%s WHERE id=%s",
                    (final_job_state, attempt, safe_code, safe_msg, now, job_id),
                )

                if account_id and (
                    safe_code in AUTH_FAILURE_CODES
                    or "reauth" in safe_code
                    or "190" in safe_code
                    or "token_expired" in safe_code
                ):
                    cur.execute(
                        f"UPDATE `{t_accounts}` SET `status`='reauthorization_required', "
                        "`last_error_code`=%s, `updated_at`=%s WHERE id=%s",
                        (safe_code, now, account_id),
                    )

                if target_row is not None:
                    tid = int(target_row["id"])
                    pid = int(target_row["post_id"])
                    if job_type == "delete" and keep_target_published_on_delete_fail:
                        next_target_state = "published"
                    else:
                        next_target_state = "failed"
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `state`=%s, `last_attempt_at`=%s, "
                        "`attempt_count`=`attempt_count` + 1, `last_error_code`=%s, `last_error_message`=%s, "
                        "`updated_at`=%s WHERE id=%s",
                        (next_target_state, now, safe_code, safe_msg, now, tid),
                    )
                    reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=pid, now=now)

                self._audit_log(
                    conn,
                    table_name_fn=self._table_name,
                    actor_admin_id=None,
                    actor_label=f"worker:{self.worker_id[:40]}",
                    action=f"job_{final_job_state}",
                    object_type="social_job",
                    object_id=job_id,
                    platform=platform,
                    result_code=safe_code,
                    details={
                        "job_type": job_type,
                        "target_id": int(target_row["id"]) if target_row else None,
                        "attempt_count": attempt,
                        "retryable": retryable,
                    },
                )

        conn.commit()
        return {
            "job_id": job_id,
            "job_type": job_type,
            "state": final_job_state,
            "attempt_count": attempt,
            "error_code": safe_code,
            "retryable": retryable,
        }

    def process_claimed_job(self, job_row: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
        ts = now or utc_now()
        job_id = int(job_row["id"])
        job_type = str(job_row["job_type"])
        target_id = int(job_row["target_id"]) if job_row.get("target_id") else None
        account_id = int(job_row["account_id"]) if job_row.get("account_id") else None

        t_targets = self._table_name("social_post_targets")
        t_posts = self._table_name("social_posts")
        t_accounts = self._table_name("social_accounts")

        with self._connection_factory() as conn:
            if job_type == "refresh_account":
                if not account_id:
                    return self._finish_job_cancelled(conn, job_id=job_id, reason="missing_account_id", now=ts)
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                    acc_row = cur.fetchone()
                if not acc_row:
                    return self._finish_job_cancelled(conn, job_id=job_id, reason="account_not_found", now=ts)
                plat = str(acc_row["platform"])
                try:
                    self._prepare_account_with_valid_token(conn, acc_row, now=ts)
                    self._finish_job_succeeded(conn, job_id=job_id, result_dict={"refreshed": True}, now=ts)
                    conn.commit()
                    return {"job_id": job_id, "job_type": job_type, "state": "succeeded"}
                except SocialAPIError as exc:
                    return self._handle_job_failure(
                        conn,
                        job_row=job_row,
                        target_row=None,
                        account_id=account_id,
                        platform=plat,
                        error_code=exc.code,
                        error_message=exc.message,
                        retryable=exc.retryable,
                        retry_after_seconds=None,
                        now=ts,
                    )

            if not target_id:
                return self._finish_job_cancelled(conn, job_id=job_id, reason="missing_target_id", now=ts)

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
                target_row = cur.fetchone()
            if not target_row:
                return self._finish_job_cancelled(conn, job_id=job_id, reason="target_not_found", now=ts)

            post_id = int(target_row["post_id"])
            platform = str(target_row["platform"])
            eff_account_id = int(target_row.get("social_account_id") or account_id or 0)

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_posts}` WHERE id=%s LIMIT 1", (post_id,))
                post_row = cur.fetchone()
            if not post_row or post_row.get("deleted_at") is not None or str(post_row.get("state")) == "cancelled":
                if job_type != "delete":
                    return self._finish_job_cancelled(conn, job_id=job_id, reason="post_deleted_or_cancelled", now=ts)

            if platform == "zalo_personal":
                return self._finish_job_cancelled(conn, job_id=job_id, reason="manual_share_only", now=ts)

            # =================================================================
            # CRASH-RECOVERY / RECLAIM IDEMPOTENCY BEFORE CALLING PROVIDER!
            # =================================================================
            if job_type == "publish":
                if str(target_row.get("state")) == "published" or bool(target_row.get("external_post_id")):
                    self._finish_job_succeeded(
                        conn,
                        job_id=job_id,
                        result_dict={
                            "reconciled": True,
                            "external_post_id": target_row.get("external_post_id"),
                            "external_url": target_row.get("external_url"),
                        },
                        now=ts,
                    )
                    reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)
                    self._audit_log(
                        conn,
                        table_name_fn=self._table_name,
                        actor_admin_id=None,
                        actor_label=f"worker:{self.worker_id[:40]}",
                        action="job_reconciled_already_published",
                        object_type="social_post_target",
                        object_id=target_id,
                        platform=platform,
                        result_code="published",
                        details={"job_id": job_id},
                    )
                    conn.commit()
                    return {"job_id": job_id, "job_type": job_type, "state": "succeeded", "reconciled": True}

                if str(target_row.get("state")) not in {"queued", "publishing"}:
                    return self._finish_job_cancelled(
                        conn,
                        job_id=job_id,
                        reason=f"target_state_{target_row.get('state')}",
                        now=ts,
                    )

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (eff_account_id,))
                acc_row = cur.fetchone()
            if not acc_row:
                return self._handle_job_failure(
                    conn,
                    job_row=job_row,
                    target_row=target_row,
                    account_id=None,
                    platform=platform,
                    error_code="account_not_found",
                    error_message="Không tìm thấy tài khoản kết nối cho kênh đích này.",
                    retryable=False,
                    retry_after_seconds=None,
                    now=ts,
                )

            try:
                acc_obj = self._prepare_account_with_valid_token(conn, acc_row, now=ts)
                provider = get_social_provider(platform)

                if job_type == "publish":
                    # Reclaim check 2: if provider_publish_id was already stored before worker restart,
                    # poll status instead of calling provider.publish a second time!
                    existing_pub_id = str(target_row.get("provider_publish_id") or "").strip()
                    if existing_pub_id:
                        poll_res = provider.poll_status(acc_obj, existing_pub_id)
                        return self._apply_publish_or_poll_result(
                            conn,
                            job_row=job_row,
                            target_row=target_row,
                            account_id=eff_account_id,
                            platform=platform,
                            res=poll_res,
                            is_poll=True,
                            now=ts,
                        )

                    # Mark target as 'publishing' before making the network request.
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='publishing', `last_attempt_at`=%s, `updated_at`=%s WHERE id=%s",
                            (ts, ts, target_id),
                        )
                        reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)
                    conn.commit()

                    target_opts = _parse_json_dict(target_row.get("platform_payload_json"))
                    raw_media = target_opts.get("media") if isinstance(target_opts.get("media"), list) else _parse_json_list(post_row.get("media_json"))
                    media_refs = self._build_media_asset_refs(raw_media, platform=platform)

                    pub_payload = PublishPayload(
                        body_text=str(post_row.get("body_text") or ""),
                        title=str(post_row["title"]) if post_row.get("title") else None,
                        media=media_refs,
                        platform_options=target_opts,
                    )
                    pub_res = provider.publish(acc_obj, pub_payload, str(job_row["idempotency_key"]))
                    return self._apply_publish_or_poll_result(
                        conn,
                        job_row=job_row,
                        target_row=target_row,
                        account_id=eff_account_id,
                        platform=platform,
                        res=pub_res,
                        is_poll=False,
                        now=ts,
                    )

                if job_type == "poll_status":
                    job_payload = _parse_json_dict(job_row.get("payload_json"))
                    provider_pub_id = str(
                        target_row.get("provider_publish_id") or job_payload.get("provider_publish_id") or ""
                    ).strip()
                    if not provider_pub_id:
                        return self._handle_job_failure(
                            conn,
                            job_row=job_row,
                            target_row=target_row,
                            account_id=eff_account_id,
                            platform=platform,
                            error_code="missing_provider_publish_id",
                            error_message="Thiếu mã provider_publish_id để truy vấn trạng thái bài đăng.",
                            retryable=False,
                            retry_after_seconds=None,
                            now=ts,
                        )
                    poll_res = provider.poll_status(acc_obj, provider_pub_id)
                    return self._apply_publish_or_poll_result(
                        conn,
                        job_row=job_row,
                        target_row=target_row,
                        account_id=eff_account_id,
                        platform=platform,
                        res=poll_res,
                        is_poll=True,
                        now=ts,
                    )

                if job_type == "delete":
                    ext_post_id = str(target_row.get("external_post_id") or "").strip()
                    if not ext_post_id:
                        return self._handle_job_failure(
                            conn,
                            job_row=job_row,
                            target_row=target_row,
                            account_id=eff_account_id,
                            platform=platform,
                            error_code="missing_external_post_id",
                            error_message="Kênh đích không có external_post_id để xóa qua API.",
                            retryable=False,
                            retry_after_seconds=None,
                            now=ts,
                        )
                    act_res: ActionResult = provider.delete(acc_obj, ext_post_id)
                    if act_res.status == "succeeded":
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='deleted', `last_error_code`=NULL, "
                                "`last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                                (ts, target_id),
                            )
                        self._finish_job_succeeded(
                            conn,
                            job_id=job_id,
                            result_dict={"status": "deleted", "external_post_id": ext_post_id},
                            now=ts,
                        )
                        reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)
                        self._audit_log(
                            conn,
                            table_name_fn=self._table_name,
                            actor_admin_id=None,
                            actor_label=f"worker:{self.worker_id[:40]}",
                            action="target_deleted",
                            object_type="social_post_target",
                            object_id=target_id,
                            platform=platform,
                            result_code="deleted",
                            details={"external_post_id": ext_post_id},
                        )
                        conn.commit()
                        return {"job_id": job_id, "job_type": "delete", "state": "succeeded"}

                    # manual_required / unsupported / failed -> restore target.state = 'published'!
                    return self._handle_job_failure(
                        conn,
                        job_row=job_row,
                        target_row=target_row,
                        account_id=eff_account_id,
                        platform=platform,
                        error_code=act_res.code,
                        error_message=act_res.message,
                        retryable=bool(act_res.retryable and act_res.status == "failed"),
                        retry_after_seconds=None,
                        now=ts,
                        keep_target_published_on_delete_fail=True,
                    )

                return self._finish_job_cancelled(conn, job_id=job_id, reason=f"unsupported_job_type_{job_type}", now=ts)

            except SocialAPIError as exc:
                return self._handle_job_failure(
                    conn,
                    job_row=job_row,
                    target_row=target_row,
                    account_id=eff_account_id,
                    platform=platform,
                    error_code=exc.code,
                    error_message=exc.message,
                    retryable=exc.retryable,
                    retry_after_seconds=None,
                    now=ts,
                )
            except Exception as exc:
                return self._handle_job_failure(
                    conn,
                    job_row=job_row,
                    target_row=target_row,
                    account_id=eff_account_id,
                    platform=platform,
                    error_code="worker_unexpected_error",
                    error_message=redact_sensitive_text(str(exc), 240),
                    retryable=False,
                    retry_after_seconds=None,
                    now=ts,
                )

    def _apply_publish_or_poll_result(
        self,
        conn: pymysql.Connection,
        *,
        job_row: dict[str, Any],
        target_row: dict[str, Any],
        account_id: int,
        platform: str,
        res: PublishResult,
        is_poll: bool,
        now: datetime,
    ) -> dict[str, Any]:
        job_id = int(job_row["id"])
        target_id = int(target_row["id"])
        post_id = int(target_row["post_id"])
        t_targets = self._table_name("social_post_targets")
        t_jobs = self._table_name("social_jobs")

        if res.status in {"published", "queued_in_inbox"}:
            ext_id = res.external_post_id or res.provider_publish_id
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_targets}` SET "
                    "`state`='published', `external_post_id`=%s, `external_url`=%s, "
                    "`provider_publish_id`=COALESCE(%s, `provider_publish_id`), "
                    "`published_at`=%s, `last_attempt_at`=%s, "
                    "`attempt_count`=`attempt_count` + %s, "
                    "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s "
                    "WHERE id=%s",
                    (
                        ext_id,
                        res.external_url,
                        res.provider_publish_id,
                        now,
                        now,
                        0 if is_poll else 1,
                        now,
                        target_id,
                    ),
                )
            self._finish_job_succeeded(
                conn,
                job_id=job_id,
                result_dict={
                    "status": res.status,
                    "external_post_id": ext_id,
                    "external_url": res.external_url,
                    "provider_publish_id": res.provider_publish_id,
                },
                now=now,
            )
            post_state = reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=now)
            self._audit_log(
                conn,
                table_name_fn=self._table_name,
                actor_admin_id=None,
                actor_label=f"worker:{self.worker_id[:40]}",
                action="target_published",
                object_type="social_post_target",
                object_id=target_id,
                platform=platform,
                result_code=res.status,
                details={
                    "external_post_id": ext_id,
                    "post_state": post_state,
                },
            )
            conn.commit()
            return {"job_id": job_id, "job_type": str(job_row["job_type"]), "state": "succeeded", "target_state": "published"}

        if res.status in {"publishing", "processing"}:
            pub_id = str(res.provider_publish_id or target_row.get("provider_publish_id") or "").strip()
            if not is_poll:
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET `state`='publishing', `provider_publish_id`=%s, "
                        "`last_attempt_at`=%s, `attempt_count`=`attempt_count` + 1, "
                        "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                        (pub_id, now, now, target_id),
                    )
                poll_job_id = self._enqueue_poll_status_job(
                    conn,
                    target_id=target_id,
                    account_id=account_id,
                    provider_publish_id=pub_id,
                    now=now,
                )
                self._finish_job_succeeded(
                    conn,
                    job_id=job_id,
                    result_dict={"status": "publishing", "provider_publish_id": pub_id, "poll_job_id": poll_job_id},
                    now=now,
                )
                reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=now)
                conn.commit()
                return {
                    "job_id": job_id,
                    "job_type": str(job_row["job_type"]),
                    "state": "succeeded",
                    "target_state": "publishing",
                    "poll_job_id": poll_job_id,
                }

            # In-flight poll_status job: reschedule with exponential backoff until max_attempts!
            attempt = int(job_row.get("attempt_count") or 0) + 1
            max_attempts = max(1, int(job_row.get("max_attempts") or 8))
            if attempt < max_attempts:
                delay = compute_backoff_seconds(attempt, res.retry_after_seconds)
                next_at = now + timedelta(seconds=delay)
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET `state`='queued', `attempt_count`=%s, `available_at`=%s, "
                        "`lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s WHERE id=%s",
                        (attempt, next_at, now, job_id),
                    )
                conn.commit()
                return {
                    "job_id": job_id,
                    "job_type": "poll_status",
                    "state": "queued",
                    "target_state": "publishing",
                    "next_available_at": format_utc_iso8601(next_at),
                }

            return self._handle_job_failure(
                conn,
                job_row=job_row,
                target_row=target_row,
                account_id=account_id,
                platform=platform,
                error_code="poll_timeout",
                error_message="Quá số lần kiểm tra trạng thái nhưng nền tảng chưa hoàn tất xuất bản bài đăng.",
                retryable=True,
                retry_after_seconds=None,
                now=now,
            )

        # Failed / unsupported
        return self._handle_job_failure(
            conn,
            job_row=job_row,
            target_row=target_row,
            account_id=account_id,
            platform=platform,
            error_code=res.error_code or "publish_failed",
            error_message=res.error_message or "Nền tảng từ chối xuất bản bài đăng.",
            retryable=bool(res.retryable and res.status != "unsupported"),
            retry_after_seconds=res.retry_after_seconds,
            now=now,
        )


def build_default_worker(
    *,
    worker_id: str | None = None,
    lease_seconds: int = 90,
    poll_initial_delay_seconds: int = 10,
) -> SocialWorker:
    import app as app_module
    from social_publishing import SOCIAL_ALLOWED_MEDIA_BUCKETS, write_social_audit_log

    return SocialWorker(
        connection_factory=lambda: app_module.connection(),
        table_name_fn=lambda res: app_module.table_name(res),
        safe_upload_path_fn=lambda b, f: app_module.safe_upload_path(b, f),
        upload_root_fn=lambda: app_module.UPLOAD_ROOT,
        audit_log_fn=write_social_audit_log,
        allowed_media_buckets=SOCIAL_ALLOWED_MEDIA_BUCKETS,
        worker_id=worker_id,
        lease_seconds=lease_seconds,
        poll_initial_delay_seconds=poll_initial_delay_seconds,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TITKUL Sota Social Publishing MySQL Lease Worker")
    parser.add_argument("--once", action="store_true", help="Claim and process due jobs once, then exit.")
    parser.add_argument("--interval", type=float, default=5.0, help="Poll interval in seconds in daemon mode.")
    parser.add_argument("--batch-size", type=int, default=10, help="Max jobs processed per poll cycle.")
    parser.add_argument("--lease-seconds", type=int, default=90, help="Job lease timeout in seconds.")
    parser.add_argument("--worker-id", type=str, default=None, help="Optional worker identifier.")
    args = parser.parse_args(argv)

    worker = build_default_worker(
        worker_id=args.worker_id,
        lease_seconds=max(15, args.lease_seconds),
    )

    if args.once:
        outcomes = worker.run_once(max_jobs=max(1, args.batch_size))
        print(json.dumps({"worker_id": worker.worker_id, "processed": len(outcomes), "jobs": outcomes}, ensure_ascii=False))
        return 0

    stop_requested = False

    def _handle_stop(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    sleep_interval = max(1.0, float(args.interval))
    while not stop_requested:
        outcomes = worker.run_once(max_jobs=max(1, args.batch_size))
        if not outcomes and not stop_requested:
            time.sleep(sleep_interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
