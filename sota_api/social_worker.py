from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import random
import secrets
import signal
import socket
import sys
import threading
import time
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from dotenv import load_dotenv

# The worker runs as a separate process from FastAPI, so it must load the same
# project environment before building provider payloads such as public media URLs.
load_dotenv(Path(__file__).with_name(".env"))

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
from social_video_probe import probe_video_file, validate_video_for_platform
from tiktok_media_reshape import reshape_image_for_tiktok, reshape_video_for_tiktok
from social_media_storage import (
    R2StorageConfigurationError,
    R2StorageUploadError,
    ensure_16x9_image_bytes,
    upload_media_to_r2,
)
from thumb_service import lstat_regular_file, read_regular_file_nofollow


AUTH_FAILURE_CODES = frozenset({
    "reauthorization_required",
    "token_missing",
    "refresh_token_missing",
    "token_decryption_failed",
    "meta_err_190",
    "tiktok_access_token_invalid",
    "zalo_token_expired",
    "zalo_err_-216",
    "zalo_err_-217",
    "zalo_err_-124",
})

REACTIVE_REFRESH_CODES = frozenset({
    "zalo_token_expired",
    "tiktok_access_token_invalid",
})

DEFAULT_WORKER_HEARTBEAT_PATH = Path(__file__).with_name(".runtime") / "social-worker-heartbeat.json"
DEFAULT_GENERAL_WORKER_HEARTBEAT_PATH = (
    Path(__file__).with_name(".runtime") / "social-worker-general-heartbeat.json"
)
DEFAULT_TIKTOK_WORKER_HEARTBEAT_PATH = (
    Path(__file__).with_name(".runtime") / "social-worker-tiktok-heartbeat.json"
)

WORKER_QUEUE_ALL = "all"
WORKER_QUEUE_GENERAL = "general"
WORKER_QUEUE_TIKTOK = "tiktok"
WORKER_QUEUE_TIKTOK_PRIORITY = "tiktok_priority"
VALID_WORKER_QUEUES = (
    WORKER_QUEUE_ALL,
    WORKER_QUEUE_GENERAL,
    WORKER_QUEUE_TIKTOK,
    WORKER_QUEUE_TIKTOK_PRIORITY,
)


def normalize_worker_queue(raw_queue: str | None) -> str:
    val = str(raw_queue or WORKER_QUEUE_ALL).strip().lower()
    if val not in VALID_WORKER_QUEUES:
        raise ValueError(f"Unsupported worker queue {raw_queue!r}; expected one of {VALID_WORKER_QUEUES}.")
    return val


def build_job_queue_sql_filter(
    queue: str,
    *,
    target_alias: str = "t",
    account_alias: str = "a",
) -> str:
    """
    Build the SQL predicate filtering `social_jobs` by actual destination platform
    (`COALESCE(t.platform, a.platform)` via LEFT JOINs on `social_post_targets` and
    `social_accounts`) BEFORE `ORDER BY` and `LIMIT`:
      - `tiktok` / `tiktok_priority` (primary pass): strictly jobs whose target (or fallback
        account when target_id is NULL/missing) belongs to `'tiktok'`.
      - `general`: all non-TikTok platforms (`facebook_page`, `zalo_oa`, `zalo_personal`, etc.)
        PLUS platform-unaffiliated / targetless / orphaned-target jobs (`IS NULL`).
      - `all`: no platform restriction (single-worker backward-compatible mode).
    """
    norm_q = normalize_worker_queue(queue)
    eff_plat = f"COALESCE({target_alias}.`platform`, {account_alias}.`platform`)"
    if norm_q in (WORKER_QUEUE_TIKTOK, WORKER_QUEUE_TIKTOK_PRIORITY):
        return f"({eff_plat} = 'tiktok')"
    if norm_q == WORKER_QUEUE_GENERAL:
        return f"({eff_plat} IS NULL OR {eff_plat} <> 'tiktok')"
    return ""


class JobLeaseLostError(Exception):
    """Raised when a worker loses ownership of a running job lease (`locked_by` changed or state changed)."""


class JobPreemptedForPriorityQueueError(Exception):
    """Raised when `tiktok_priority` worker safely yields an assisted general job back to `queued` so Worker 1 takes over while Worker 2 immediately handles newly arrived TikTok work."""


def is_retryable_db_lock_error(exc: BaseException) -> bool:
    if isinstance(exc, pymysql.err.OperationalError) and exc.args:
        try:
            return int(exc.args[0]) in (1213, 1205)
        except (TypeError, ValueError):
            return False
    return False


def _rollback_captured_connections(fn: Callable[[], Any], explicit_conn: Any | None) -> None:
    seen_ids: set[int] = set()
    candidates: list[Any] = []
    if explicit_conn is not None:
        candidates.append(explicit_conn)
    closure = getattr(fn, "__closure__", None)
    if closure:
        for cell in closure:
            try:
                val = cell.cell_contents
            except ValueError:
                continue
            if callable(getattr(val, "rollback", None)) and callable(getattr(val, "cursor", None)):
                candidates.append(val)
    for conn_obj in candidates:
        obj_id = id(conn_obj)
        if obj_id in seen_ids:
            continue
        seen_ids.add(obj_id)
        try:
            conn_obj.rollback()
        except Exception:
            pass


def run_db_tx_with_deadlock_retry(
    fn: Callable[[], Any],
    max_attempts: int = 3,
    *,
    conn: Any | None = None,
    base_delay_seconds: float = 0.04,
) -> Any:
    """
    Execute a DB state-transition callable `fn`, catching InnoDB Deadlock (1213)
    and short lock-wait timeout (1205), rolling back safely, sleeping jittered
    exponential backoff (`0.04 * (2 ** attempt) + random`), and retrying.
    """
    attempts = max(1, int(max_attempts))
    for attempt in range(attempts):
        try:
            return fn()
        except pymysql.err.OperationalError as exc:
            if not is_retryable_db_lock_error(exc):
                raise
            _rollback_captured_connections(fn, conn)
            if attempt + 1 >= attempts:
                raise
            delay = float(base_delay_seconds) * (2 ** attempt) + random.uniform(0.0, float(base_delay_seconds))
            time.sleep(max(0.0, delay))
    raise RuntimeError("unreachable")


def lock_social_post_hierarchy_root(
    conn: Any,
    *,
    table_name_fn: Callable[[str], str],
    post_id: int | None,
) -> None:
    """
    Acquire parent `social_posts` row lock first before mutating child
    `social_post_targets` and `social_jobs` rows in the same transaction,
    enforcing consistent `social_posts -> social_post_targets -> social_jobs` lock ordering.
    """
    if not post_id or int(post_id) <= 0:
        return
    t_posts = table_name_fn("social_posts")
    with conn.cursor() as cur:
        try:
            cur.execute(
                f"SELECT id FROM `{t_posts}` WHERE id=%s LIMIT 1 FOR UPDATE",
                (int(post_id),),
            )
            cur.fetchone()
        except pymysql.err.OperationalError:
            raise
        except Exception:
            # Allow unit-test fake/mock cursors that do not implement FOR UPDATE syntax.
            pass


def resolve_worker_heartbeat_path(
    explicit_path: Path | str | None = None,
    *,
    queue: str = WORKER_QUEUE_ALL,
) -> Path:
    if explicit_path is not None and str(explicit_path).strip():
        return Path(explicit_path)
    norm_q = normalize_worker_queue(queue)
    env_override = os.getenv("SOCIAL_WORKER_HEARTBEAT_PATH", "").strip()
    if env_override:
        return Path(env_override)
    if norm_q in (WORKER_QUEUE_TIKTOK, WORKER_QUEUE_TIKTOK_PRIORITY):
        tk_env = os.getenv("SOCIAL_WORKER_TIKTOK_HEARTBEAT_PATH", "").strip()
        return Path(tk_env) if tk_env else DEFAULT_TIKTOK_WORKER_HEARTBEAT_PATH
    if norm_q == WORKER_QUEUE_GENERAL:
        gen_env = os.getenv("SOCIAL_WORKER_GENERAL_HEARTBEAT_PATH", "").strip()
        return Path(gen_env) if gen_env else DEFAULT_GENERAL_WORKER_HEARTBEAT_PATH
    return DEFAULT_WORKER_HEARTBEAT_PATH


def write_worker_heartbeat(
    *,
    status: str,
    worker_id: str,
    started_at: datetime,
    interval_seconds: float,
    lease_seconds: int,
    jobs_processed_total: int,
    jobs_failed_total: int,
    jobs_yielded_total: int = 0,
    queue: str = WORKER_QUEUE_ALL,
    pid: int | None = None,
    now: datetime | None = None,
    now_epoch: float | None = None,
    heartbeat_path: Path | str | None = None,
) -> Path:
    """
    Atomically write worker health heartbeat JSON with `0o600` permissions and zero secrets.
    """
    norm_q = normalize_worker_queue(queue)
    target = resolve_worker_heartbeat_path(heartbeat_path, queue=norm_q)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    ts = now or utc_now()
    if now_epoch is not None:
        epoch_val = round(float(now_epoch), 3)
    elif now is not None:
        dt_utc = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
        epoch_val = round(float(dt_utc.timestamp()), 3)
    else:
        epoch_val = round(time.time(), 3)

    clean_status = "running" if str(status).strip().lower() == "running" else "stopped"
    payload = {
        "status": clean_status,
        "queue": norm_q,
        "worker_id": redact_sensitive_text(str(worker_id or ""), 128),
        "pid": int(pid if pid is not None else os.getpid()),
        "started_at": format_utc_iso8601(started_at) or format_utc_iso8601(ts),
        "last_heartbeat_at": format_utc_iso8601(ts),
        "last_heartbeat_epoch": epoch_val,
        "interval_seconds": round(max(0.1, float(interval_seconds)), 3),
        "lease_seconds": max(1, int(lease_seconds)),
        "jobs_processed_total": max(0, int(jobs_processed_total)),
        "jobs_failed_total": max(0, int(jobs_failed_total)),
        "jobs_yielded_total": max(0, int(jobs_yielded_total)),
    }
    encoded = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    temporary = target.parent / f".{target.name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(temporary, flags, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
        os.replace(temporary, target)
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return target


def read_worker_heartbeat(heartbeat_path: Path | str | None = None) -> dict[str, Any] | None:
    target = resolve_worker_heartbeat_path(heartbeat_path)
    try:
        if not target.is_file() or target.is_symlink():
            return None
        raw = target.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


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
            inbox_draft_states = {"queued_in_inbox"}
            inflight_states = {"queued", "publishing", "delete_queued"}
            failed_states = {"failed", "unsupported"}

            if any(s in inflight_states for s in states):
                sched_dt = _parse_db_dt(post_row.get("scheduled_at"))
                oauth_states = [str(r["state"]) for r in target_rows if str(r["platform"]) in OAUTH_PLATFORMS]
                actively_running = any(s in {"publishing", "delete_queued"} for s in states)
                has_future_scheduled_queue = (
                    not actively_running
                    and sched_dt is not None
                    and sched_dt > ts
                    and any(s == "queued" for s in oauth_states)
                )
                if has_future_scheduled_queue:
                    if any(s in done_states or s in inbox_draft_states for s in states):
                        next_state = "partial"
                    elif current_post_state == "scheduled" and not any(s in failed_states for s in states):
                        next_state = "scheduled"
                    else:
                        next_state = "publishing"
                else:
                    next_state = "publishing"
            elif all(s in done_states for s in states):
                next_state = "published"
            elif any(s in done_states or s in inbox_draft_states for s in states):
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
        queue: str = WORKER_QUEUE_ALL,
        heartbeat_path: Path | str | None = None,
        lease_seconds: int = 90,
        poll_initial_delay_seconds: int = 10,
        lease_heartbeat_interval: float | None = None,
        enable_lease_heartbeat: bool = True,
        preempt_after_seconds: float = 8.0,
    ) -> None:
        self._connection_factory = connection_factory
        self._table_name = table_name_fn
        self._safe_upload_path = safe_upload_path_fn
        self._upload_root = upload_root_fn
        self._audit_log = audit_log_fn
        self._allowed_buckets = allowed_media_buckets
        self.queue = normalize_worker_queue(queue)
        self._heartbeat_path = Path(heartbeat_path) if heartbeat_path is not None and str(heartbeat_path).strip() else None
        default_wid = (
            f"{socket.gethostname()}:{os.getpid()}:{secrets.token_hex(4)}"
            if self.queue == WORKER_QUEUE_ALL
            else f"{socket.gethostname()}:{self.queue}:{os.getpid()}:{secrets.token_hex(4)}"
        )
        self.worker_id = (worker_id or default_wid)[:128]
        self.lease_seconds = max(15, int(lease_seconds))
        self.poll_initial_delay_seconds = max(1, int(poll_initial_delay_seconds))
        self._lease_heartbeat_interval = lease_heartbeat_interval
        self._enable_lease_heartbeat = bool(enable_lease_heartbeat)
        self.preempt_after_seconds = max(0.05, float(preempt_after_seconds))
        self.started_at = utc_now()
        self.jobs_processed_total = 0
        self.jobs_failed_total = 0
        self.jobs_yielded_total = 0

    def should_capture_activity_snapshots(self) -> bool:
        """
        Ensure only ONE worker runs periodic engagement metric snapshots when split into
        two workers (`general` + `tiktok`), while keeping single-worker (`all`) behavior intact.
        """
        return self.queue in (WORKER_QUEUE_ALL, WORKER_QUEUE_GENERAL)

    def write_heartbeat(
        self,
        *,
        status: str = "running",
        interval_seconds: float = 5.0,
        heartbeat_path: Path | str | None = None,
        now: datetime | None = None,
        now_epoch: float | None = None,
    ) -> Path:
        eff_hb_path = heartbeat_path if heartbeat_path is not None else self._heartbeat_path
        return write_worker_heartbeat(
            status=status,
            worker_id=self.worker_id,
            started_at=self.started_at,
            interval_seconds=interval_seconds,
            lease_seconds=int(self.lease_seconds),
            jobs_processed_total=self.jobs_processed_total,
            jobs_failed_total=self.jobs_failed_total,
            jobs_yielded_total=self.jobs_yielded_total,
            queue=self.queue,
            now=now,
            now_epoch=now_epoch,
            heartbeat_path=eff_hb_path,
        )

    def has_due_tiktok_job(self, *, now: datetime | None = None) -> bool:
        """Fast SQL check whether at least 1 TikTok job (queued or expired-lease) is waiting right now."""
        ts = now or utc_now()
        t_jobs = self._table_name("social_jobs")
        t_targets = self._table_name("social_post_targets")
        t_accounts = self._table_name("social_accounts")
        tt_pred = build_job_queue_sql_filter(WORKER_QUEUE_TIKTOK, target_alias="t", account_alias="a")
        with self._connection_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT j.id FROM `{t_jobs}` j "
                    f"LEFT JOIN `{t_targets}` t ON t.id = j.target_id "
                    f"LEFT JOIN `{t_accounts}` a ON a.id = COALESCE(t.social_account_id, j.account_id) "
                    "WHERE ("
                    "  (j.`state`='queued' AND j.`available_at` <= %s) "
                    "  OR (j.`state`='running' AND j.`lease_until` < %s)"
                    f") AND {tt_pred} "
                    "LIMIT 1",
                    (ts, ts),
                )
                found = cur.fetchone() is not None
            conn.commit()
        return found

    def _claim_from_partition(
        self,
        conn: Any,
        *,
        partition_queue: str,
        ts: datetime,
        lease_until: datetime,
        scan_limit: int,
    ) -> dict[str, Any] | None:
        t_jobs = self._table_name("social_jobs")
        t_targets = self._table_name("social_post_targets")
        t_accounts = self._table_name("social_accounts")
        queue_sql_pred = build_job_queue_sql_filter(partition_queue, target_alias="t", account_alias="a")

        def _claim_tx() -> dict[str, Any] | None:
            with conn.cursor() as cur:
                if partition_queue == WORKER_QUEUE_ALL:
                    cur.execute(
                        f"SELECT id FROM `{t_jobs}` "
                        "WHERE (`state`='queued' AND `available_at` <= %s) "
                        "   OR (`state`='running' AND `lease_until` < %s) "
                        "ORDER BY `available_at` ASC, `id` ASC LIMIT %s",
                        (ts, ts, max(1, int(scan_limit))),
                    )
                else:
                    cur.execute(
                        f"SELECT j.id FROM `{t_jobs}` j "
                        f"LEFT JOIN `{t_targets}` t ON t.id = j.target_id "
                        f"LEFT JOIN `{t_accounts}` a ON a.id = COALESCE(t.social_account_id, j.account_id) "
                        "WHERE ("
                        "  (j.`state`='queued' AND j.`available_at` <= %s) "
                        "  OR (j.`state`='running' AND j.`lease_until` < %s)"
                        f") AND {queue_sql_pred} "
                        "ORDER BY j.`available_at` ASC, j.`id` ASC LIMIT %s",
                        (ts, ts, max(1, int(scan_limit))),
                    )
                candidates = [int(r["id"]) for r in cur.fetchall()]
            conn.commit()

            for job_id in candidates:
                with conn.cursor() as cur:
                    if partition_queue == WORKER_QUEUE_ALL:
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET "
                            "`state`='running', `locked_by`=%s, `lease_until`=%s, `updated_at`=%s "
                            "WHERE id=%s AND ("
                            "  (`state`='queued' AND `available_at` <= %s) "
                            "  OR (`state`='running' AND `lease_until` < %s)"
                            ")",
                            (self.worker_id, lease_until, ts, job_id, ts, ts),
                        )
                    else:
                        cur.execute(
                            f"UPDATE `{t_jobs}` j "
                            f"LEFT JOIN `{t_targets}` t ON t.id = j.target_id "
                            f"LEFT JOIN `{t_accounts}` a ON a.id = COALESCE(t.social_account_id, j.account_id) "
                            "SET j.`state`='running', j.`locked_by`=%s, j.`lease_until`=%s, j.`updated_at`=%s "
                            "WHERE j.id=%s AND ("
                            "  (j.`state`='queued' AND j.`available_at` <= %s) "
                            "  OR (j.`state`='running' AND j.`lease_until` < %s)"
                            f") AND {queue_sql_pred}",
                            (self.worker_id, lease_until, ts, job_id, ts, ts),
                        )
                    claimed = int(cur.rowcount or 0) == 1
                conn.commit()
                if claimed:
                    with conn.cursor() as cur:
                        cur.execute(f"SELECT * FROM `{t_jobs}` WHERE id=%s LIMIT 1", (job_id,))
                        row = cur.fetchone()
                    conn.commit()
                    if row:
                        row = dict(row)
                        row["_claimed_partition"] = partition_queue
                        return row
            return None

        return run_db_tx_with_deadlock_retry(_claim_tx, max_attempts=3, conn=conn)

    def claim_next_job(self, *, now: datetime | None = None, scan_limit: int = 10) -> dict[str, Any] | None:
        ts = now or utc_now()
        lease_until = ts + timedelta(seconds=self.lease_seconds)

        with self._connection_factory() as conn:
            if self.queue == WORKER_QUEUE_TIKTOK_PRIORITY:
                # 1. Always prioritize TikTok jobs first (exclusive to Worker 2).
                tt_row = self._claim_from_partition(
                    conn,
                    partition_queue=WORKER_QUEUE_TIKTOK,
                    ts=ts,
                    lease_until=lease_until,
                    scan_limit=scan_limit,
                )
                if tt_row is not None:
                    return tt_row
                # 2. Only when TikTok queue is completely idle, assist Worker 1 with 1 general job!
                return self._claim_from_partition(
                    conn,
                    partition_queue=WORKER_QUEUE_GENERAL,
                    ts=ts,
                    lease_until=lease_until,
                    scan_limit=scan_limit,
                )

            return self._claim_from_partition(
                conn,
                partition_queue=self.queue,
                ts=ts,
                lease_until=lease_until,
                scan_limit=scan_limit,
            )

    def run_once(self, *, max_jobs: int = 20, now: datetime | None = None) -> list[dict[str, Any]]:
        processed: list[dict[str, Any]] = []
        for _ in range(max(1, int(max_jobs))):
            job_row = self.claim_next_job(now=now)
            if job_row is None:
                break
            outcome = self.process_claimed_job(job_row, now=now)
            processed.append(outcome)
            if outcome.get("state") == "yielded_for_tiktok":
                self.jobs_yielded_total += 1
            elif outcome.get("state") != "lease_lost_aborted":
                self.jobs_processed_total += 1
                if outcome.get("state") in {"failed", "dead_letter"} or outcome.get("error_code"):
                    self.jobs_failed_total += 1
        return processed

    def _prepare_account_with_valid_token(
        self,
        conn: pymysql.Connection,
        account_row: dict[str, Any],
        *,
        now: datetime,
        force_refresh: bool = False,
    ) -> SocialAccount:
        platform = str(account_row["platform"])
        account_id = int(account_row["id"])
        t_accounts = self._table_name("social_accounts")

        def _validate_and_decrypt(row_data: dict[str, Any]) -> tuple[SocialAccount, str | None]:
            if (
                not int(row_data.get("is_active") or 0)
                or str(row_data.get("status")) != "connected"
                or not row_data.get("access_token_ciphertext")
            ):
                raise SocialAPIError(
                    status_code=409,
                    code="account_not_connected",
                    message="Tài khoản mạng xã hội đã ngắt kết nối hoặc cần cấp quyền lại.",
                    retryable=False,
                    platform=platform,
                )
            ext_acc_id = str(row_data["external_account_id"])
            k_ver = int(row_data.get("token_key_version") or 1)
            p_access = decrypt_social_secret(
                str(row_data["access_token_ciphertext"]),
                aad_context=_account_aad(platform, ext_acc_id, "access_token"),
                key_version=k_ver,
            )
            p_refresh: str | None = None
            if row_data.get("refresh_token_ciphertext"):
                p_refresh = decrypt_social_secret(
                    str(row_data["refresh_token_ciphertext"]),
                    aad_context=_account_aad(platform, ext_acc_id, "refresh_token"),
                    key_version=k_ver,
                )
            sc = tuple(str(s) for s in _parse_json_list(row_data.get("granted_scopes")) if str(s).strip())
            cp = _parse_json_dict(row_data.get("capabilities_json"))
            a_exp = _parse_db_dt(row_data.get("access_token_expires_at"))
            r_exp = _parse_db_dt(row_data.get("refresh_token_expires_at"))
            return (
                SocialAccount(
                    id=account_id,
                    platform=platform,
                    external_account_id=ext_acc_id,
                    display_name=str(row_data.get("display_name") or ""),
                    status=str(row_data.get("status") or "connected"),
                    granted_scopes=sc,
                    capabilities=cp,
                    access_token=SecretStr(p_access),
                    refresh_token=SecretStr(p_refresh) if p_refresh else None,
                    access_token_expires_at=a_exp,
                    refresh_token_expires_at=r_exp,
                ),
                p_refresh,
            )

        acc_obj, plain_refresh = _validate_and_decrypt(account_row)
        access_exp = acc_obj.access_token_expires_at
        needs_proactive = access_exp is not None and access_exp <= (now + timedelta(seconds=60))

        if force_refresh or (needs_proactive and acc_obj.refresh_token is not None):
            # Acquire row lock before refreshing single-use tokens (Zalo OAuth v4) so concurrent
            # workers reuse an already-rotated token instead of burning the old refresh token.
            try:
                locked_row: dict[str, Any] | None = None
                with conn.cursor() as cur:
                    try:
                        cur.execute("SET SESSION innodb_lock_wait_timeout = 18")
                    except Exception:
                        pass
                    try:
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1 FOR UPDATE", (account_id,))
                        locked_row = cur.fetchone()
                    except pymysql.err.OperationalError as lock_exc:
                        errno = int(lock_exc.args[0]) if lock_exc.args and isinstance(lock_exc.args[0], int) else 0
                        if errno in (1205, 1213):
                            try:
                                conn.rollback()
                            except Exception:
                                pass
                            fresh_row: dict[str, Any] | None = None
                            try:
                                with conn.cursor() as read_cur:
                                    read_cur.execute(
                                        f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1",
                                        (account_id,),
                                    )
                                    fresh_row = read_cur.fetchone()
                                conn.commit()
                            except Exception:
                                fresh_row = None
                            if fresh_row:
                                fresh_acc, _ = _validate_and_decrypt(fresh_row)
                                if (
                                    fresh_row.get("access_token_ciphertext") != account_row.get("access_token_ciphertext")
                                    and (
                                        fresh_acc.access_token_expires_at is None
                                        or fresh_acc.access_token_expires_at > (now + timedelta(seconds=60))
                                    )
                                ):
                                    return fresh_acc
                            raise SocialAPIError(
                                status_code=503,
                                code="token_refresh_in_progress",
                                message="Tài khoản đang được làm mới phiên kết nối bởi tiến trình khác; hệ thống sẽ tự thử lại.",
                                retryable=True,
                                platform=platform,
                            ) from lock_exc
                        raise
                    except Exception as syntax_exc:
                        if isinstance(syntax_exc, SocialAPIError):
                            raise
                        # Only fall back to plain SELECT if unit-test fake/mock rejects FOR UPDATE syntax.
                        cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                        locked_row = cur.fetchone()

                if locked_row:
                    locked_acc, locked_refresh = _validate_and_decrypt(locked_row)
                    token_already_rotated = (
                        locked_row.get("access_token_ciphertext") != account_row.get("access_token_ciphertext")
                        and (
                            locked_acc.access_token_expires_at is None
                            or locked_acc.access_token_expires_at > (now + timedelta(seconds=60))
                        )
                    )
                    if token_already_rotated:
                        conn.commit()
                        return locked_acc
                    acc_obj, plain_refresh = locked_acc, locked_refresh

                if acc_obj.refresh_token is None:
                    conn.commit()
                    if force_refresh:
                        raise SocialAPIError(
                            status_code=401,
                            code="reauthorization_required",
                            message="Access token đã hết hạn và tài khoản không có refresh token; cần kết nối lại OAuth.",
                            retryable=False,
                            platform=platform,
                        )
                    return acc_obj

                ext_id = acc_obj.external_account_id
                scopes = acc_obj.granted_scopes
                refresh_exp = acc_obj.refresh_token_expires_at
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
                if refreshed.access_token_expires_at is not None:
                    new_access_exp = refreshed.access_token_expires_at
                elif (
                    acc_obj.access_token_expires_at is not None
                    and acc_obj.access_token_expires_at > (now + timedelta(seconds=60))
                ):
                    new_access_exp = acc_obj.access_token_expires_at
                else:
                    new_access_exp = None
                new_refresh_exp = refreshed.refresh_token_expires_at or refresh_exp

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
            except BaseException:
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise
        else:
            # Close any implicit read snapshot before making external provider HTTP calls.
            conn.commit()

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

    def _ensure_zalo_oa_16x9_image_if_needed(
        self,
        bucket: str,
        filename: str,
        raw_bytes: bytes,
        existing_mime: str,
    ) -> tuple[str, str, bytes, str, int, int]:
        try:
            out_bytes, reshaped, out_w, out_h = ensure_16x9_image_bytes(raw_bytes)
        except Exception as exc:
            raise SocialAPIError(
                status_code=422,
                code="zalo_oa_invalid_cover_image",
                message="Không xử lý được ảnh bìa 16:9 cho Zalo OA.",
                retryable=False,
                platform="zalo_oa",
            ) from exc

        if not reshaped:
            return bucket, filename, raw_bytes, existing_mime, out_w, out_h

        digest = hashlib.sha256(raw_bytes).hexdigest()[:24]
        jpg_name = f"zoa16x9_{digest}.jpg"
        upload_root = self._upload_root()
        social_dir = upload_root / "social"
        if social_dir.is_symlink():
            raise SocialAPIError(422, "invalid_upload_dir", "Thư mục upload/social không hợp lệ.", platform="zalo_oa")
        resolved_dir = social_dir.resolve()
        if not resolved_dir.is_relative_to(upload_root.resolve()):
            raise SocialAPIError(422, "invalid_upload_dir", "Đường dẫn upload/social không hợp lệ.", platform="zalo_oa")
        resolved_dir.mkdir(mode=0o750, parents=True, exist_ok=True)
        dest = resolved_dir / jpg_name
        if not dest.exists():
            _atomic_write_bytes(dest, out_bytes)
        else:
            out_bytes = read_regular_file_nofollow(dest)
        return "social", jpg_name, out_bytes, "image/jpeg", out_w, out_h

    def _renew_job_lease(self, conn: pymysql.Connection, *, job_id: int, now: datetime | None = None) -> bool:
        ts = now or utc_now()
        new_lease = ts + timedelta(seconds=self.lease_seconds)
        t_jobs = self._table_name("social_jobs")
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_jobs}` SET `lease_until`=%s, `updated_at`=%s "
                "WHERE id=%s AND `state`='running' AND `locked_by`=%s",
                (new_lease, ts, job_id, self.worker_id),
            )
            owned = int(cur.rowcount or 0) == 1
            if not owned:
                # When PyMySQL connects without CLIENT_FOUND_ROWS, a renewal within the exact
                # same 1-second DATETIME tick matches the row with 0 changed column values.
                cur.execute(
                    f"SELECT `state`, `locked_by` FROM `{t_jobs}` WHERE id=%s LIMIT 1",
                    (job_id,),
                )
                chk = cur.fetchone()
                if (
                    isinstance(chk, dict)
                    and str(chk.get("state") or "") == "running"
                    and str(chk.get("locked_by") or "") == self.worker_id
                ):
                    owned = True
        conn.commit()
        return owned

    def _assert_job_lease_owned(
        self,
        conn: pymysql.Connection,
        *,
        job_id: int,
        now: datetime | None = None,
    ) -> None:
        still_owned = run_db_tx_with_deadlock_retry(
            lambda: self._renew_job_lease(conn, job_id=job_id, now=now),
            max_attempts=3,
            conn=conn,
        )
        if not still_owned:
            raise JobLeaseLostError(f"Worker {self.worker_id} lost lease ownership of job #{job_id}")

    def _yield_assisted_job_back_to_queue(
        self,
        conn: Any,
        *,
        job_row: dict[str, Any],
        target_row: dict[str, Any] | None,
        revert_target_to_queued: bool,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """
        Safely hand an assisted non-TikTok job back to `state='queued'` (without incrementing
        `attempt_count` or recording an error) so Worker 1 (`social_worker`) picks it up immediately,
        freeing Worker 2 (`social_worker_tiktok`) to process newly arrived TikTok jobs right away.
        """
        ts = now or utc_now()
        job_id = int(job_row["id"])
        job_type = str(job_row["job_type"])
        t_jobs = self._table_name("social_jobs")
        t_targets = self._table_name("social_post_targets")

        def _yield_tx() -> bool:
            if target_row is not None and revert_target_to_queued:
                post_id = int(target_row["post_id"])
                target_id = int(target_row["id"])
                lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                with conn.cursor() as cur:
                    # Only revert target state from 'publishing' -> 'queued' if no provider_publish_id
                    # checkpoint was written yet; if a checkpoint exists, keep 'publishing' + checkpoint
                    # intact so Worker 1 resumes seamlessly from that checkpoint without duplicate post!
                    if not str(target_row.get("provider_publish_id") or "").strip():
                        cur.execute(
                            f"UPDATE `{t_targets}` SET `state`='queued', `updated_at`=%s "
                            "WHERE id=%s AND `state`='publishing' AND (`provider_publish_id` IS NULL OR `provider_publish_id`='')",
                            (ts, target_id),
                        )
                reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)

            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_jobs}` SET `state`='queued', `lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s "
                    "WHERE id=%s AND `state`='running' AND `locked_by`=%s",
                    (ts, job_id, self.worker_id),
                )
                released = int(cur.rowcount or 0) == 1
            if not released:
                conn.rollback()
                return False
            conn.commit()
            return True

        ok = run_db_tx_with_deadlock_retry(_yield_tx, max_attempts=3, conn=conn)
        if not ok:
            return {"job_id": job_id, "state": "lease_lost_aborted"}
        return {
            "job_id": job_id,
            "job_type": job_type,
            "state": "yielded_for_tiktok",
        }

    @contextlib.contextmanager
    def _lease_heartbeat_guard(
        self,
        job_id: int,
        *,
        is_assisted_general_job: bool = False,
        job_started_mono: float | None = None,
        preempt_event: threading.Event | None = None,
    ) -> Iterator[threading.Event]:
        """
        Keep renewing `table_social_jobs.lease_until` on a short-lived background DB connection
        while the worker thread prepares/uploads media, setting `lease_lost` immediately if renewal
        returns `False` OR (when `is_assisted_general_job=True` on `tiktok_priority` worker) setting
        both `preempt_event` and `lease_lost` once elapsed time >= `self.preempt_after_seconds` and
        a TikTok job becomes due in the database.
        """
        lease_lost = threading.Event()
        watch_preempt = bool(
            is_assisted_general_job
            and self.queue == WORKER_QUEUE_TIKTOK_PRIORITY
            and preempt_event is not None
        )
        if not self._enable_lease_heartbeat and not watch_preempt:
            yield lease_lost
            return

        stop_event = threading.Event()
        start_mono = job_started_mono if job_started_mono is not None else time.monotonic()
        base_hb_interval = (
            max(0.02, float(self._lease_heartbeat_interval))
            if self._lease_heartbeat_interval is not None
            else (
                max(5.0, float(self.lease_seconds) / 3.0)
                if self.lease_seconds >= 15
                else max(0.05, float(self.lease_seconds) / 3.0)
            )
        )
        poll_interval = min(base_hb_interval, max(0.05, min(1.5, self.preempt_after_seconds / 2.0))) if watch_preempt else base_hb_interval

        def _heartbeat_loop() -> None:
            last_renew_mono = time.monotonic()
            while not stop_event.wait(poll_interval):
                now_mono = time.monotonic()
                try:
                    if self._enable_lease_heartbeat and (now_mono - last_renew_mono) >= base_hb_interval:
                        last_renew_mono = now_mono
                        with self._connection_factory() as hb_conn:
                            owned = run_db_tx_with_deadlock_retry(
                                lambda: self._renew_job_lease(hb_conn, job_id=job_id),
                                max_attempts=2,
                                conn=hb_conn,
                            )
                        if not owned:
                            lease_lost.set()
                            return

                    if watch_preempt and (now_mono - start_mono) >= self.preempt_after_seconds:
                        if self.has_due_tiktok_job():
                            assert preempt_event is not None
                            preempt_event.set()
                            lease_lost.set()
                            return
                except Exception:
                    # Main thread performs definitive `_assert_job_lease_owned` check on exit.
                    pass

        hb_thread = threading.Thread(
            target=_heartbeat_loop,
            name=f"social-lease-hb-{job_id}",
            daemon=True,
        )
        hb_thread.start()
        try:
            yield lease_lost
        finally:
            stop_event.set()
            hb_thread.join(timeout=2.0)

    def _build_media_asset_refs(
        self,
        raw_media_list: list[Any],
        *,
        platform: str,
        abort_event: threading.Event | None = None,
        platform_options: dict[str, Any] | None = None,
    ) -> tuple[MediaAssetRef, ...]:
        opts = platform_options or {}
        max_platform_items = 35 if platform == "tiktok" else 10
        if len(raw_media_list) > max_platform_items:
            raise SocialAPIError(
                status_code=422,
                code="too_many_media_items",
                message=f"Kênh {platform} chỉ hỗ trợ tối đa {max_platform_items} tệp đính kèm mỗi bài.",
                retryable=False,
                platform=platform,
            )
        refs: list[MediaAssetRef] = []
        for item in raw_media_list:
            if abort_event is not None and abort_event.is_set():
                raise JobLeaseLostError("Lease lost during media upload")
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
            suffix_low = Path(filename).suffix.lower()
            is_video_file = suffix_low in {".mp4", ".mov", ".webm"} or str(item.get("media_kind") or "") == "video"
            item_role = "video_cover" if item.get("role") == "video_cover" else None
            raw_cap = item.get("caption")
            item_caption = " ".join(raw_cap.split())[:300] if isinstance(raw_cap, str) else None
            if item_caption == "":
                item_caption = None
            raw_alt = item.get("alt_text")
            item_alt = raw_alt.strip()[:300] if isinstance(raw_alt, str) and raw_alt.strip() else None

            # F2 & M1.1 invariant: Videos on Zalo OA, Facebook & TikTok stream directly from local disk
            # in O(1) RAM WITHOUT uploading to Cloudflare R2!
            if is_video_file and platform in {"zalo_oa", "facebook_page", "tiktok"}:
                vmeta = probe_video_file(resolved)
                validate_video_for_platform(vmeta, platform)

                eff_v_bucket = bucket
                eff_v_filename = filename
                eff_v_path = resolved
                eff_v_sha256: str | None = None

                if platform == "tiktok":
                    req_v_mode = str(opts.get("reshape_video_mode") or "keep").strip() or "keep"
                    reshaped_vid = reshape_video_for_tiktok(
                        resolved,
                        upload_root=self._upload_root(),
                        bucket=bucket,
                        filename=filename,
                        mode=req_v_mode,
                    )
                    eff_v_bucket = reshaped_vid.bucket
                    eff_v_filename = reshaped_vid.filename
                    eff_v_path = reshaped_vid.path
                    eff_v_sha256 = reshaped_vid.sha256
                    if reshaped_vid.reshaped:
                        vmeta = probe_video_file(eff_v_path)

                if eff_v_sha256 is None:
                    sha = hashlib.sha256()
                    with eff_v_path.open("rb") as vf:
                        while True:
                            vchunk = vf.read(1024 * 1024)
                            if not vchunk:
                                break
                            sha.update(vchunk)
                    eff_v_sha256 = sha.hexdigest()

                refs.append(
                    MediaAssetRef(
                        bucket=eff_v_bucket,
                        filename=eff_v_filename,
                        mime_type=vmeta.mime_type,
                        media_kind="video",
                        size_bytes=vmeta.size_bytes,
                        sha256=eff_v_sha256,
                        width=vmeta.width,
                        height=vmeta.height,
                        public_url=None,
                        caption=item_caption,
                        alt_text=item_alt,
                        role=None,
                        local_path=str(eff_v_path),
                        duration_sec=vmeta.duration_sec,
                        video_codec=vmeta.video_codec,
                    )
                )
                continue

            raw_bytes = read_regular_file_nofollow(resolved)
            media_kind = "video" if is_video_file else str(item.get("media_kind") or "image")
            mime_type = str(item.get("mime_type") or "image/jpeg")

            eff_bucket, eff_filename, eff_bytes = bucket, filename, raw_bytes
            eff_local_path = resolved
            eff_width = int(item["width"]) if isinstance(item.get("width"), int) else None
            eff_height = int(item["height"]) if isinstance(item.get("height"), int) else None

            # TikTok ignores image video_cover (uses video_cover_timestamp_ms), so skip R2 upload for it.
            if platform == "tiktok" and media_kind == "image" and item_role == "video_cover":
                continue

            # Facebook video cover thumbnail streams directly as multipart `thumb` without R2!
            if platform == "facebook_page" and media_kind == "image" and item_role == "video_cover":
                refs.append(
                    MediaAssetRef(
                        bucket=eff_bucket,
                        filename=eff_filename,
                        mime_type=mime_type,
                        media_kind="image",
                        size_bytes=len(eff_bytes),
                        sha256=hashlib.sha256(eff_bytes).hexdigest(),
                        width=eff_width,
                        height=eff_height,
                        public_url=None,
                        caption=item_caption,
                        alt_text=item_alt,
                        role="video_cover",
                        local_path=str(resolved),
                    )
                )
                continue

            if platform == "zalo_oa" and media_kind == "image":
                eff_bucket, eff_filename, eff_bytes, mime_type, eff_width, eff_height = (
                    self._ensure_zalo_oa_16x9_image_if_needed(bucket, filename, raw_bytes, mime_type)
                )
            elif platform == "tiktok" and media_kind == "image":
                req_i_mode = str(opts.get("reshape_image_mode") or "keep").strip() or "keep"
                reshaped_img = reshape_image_for_tiktok(
                    resolved,
                    upload_root=self._upload_root(),
                    bucket=bucket,
                    filename=filename,
                    mode=req_i_mode,
                )
                eff_bucket = reshaped_img.bucket
                eff_filename = reshaped_img.filename
                eff_local_path = reshaped_img.path
                mime_type = reshaped_img.mime_type
                eff_width = reshaped_img.width
                eff_height = reshaped_img.height
                if reshaped_img.reshaped:
                    eff_bytes = read_regular_file_nofollow(eff_local_path)

            try:
                upload_media_to_r2(eff_bucket, eff_filename, eff_bytes, mime_type)
            except R2StorageConfigurationError as exc:
                raise SocialAPIError(
                    status_code=503,
                    code="r2_storage_config_invalid",
                    message="Cấu hình lưu media R2 chưa đầy đủ hoặc chưa hợp lệ.",
                    retryable=False,
                    platform=platform,
                ) from exc
            except R2StorageUploadError as exc:
                raise SocialAPIError(
                    status_code=502,
                    code="r2_media_upload_failed",
                    message="Sota không tải được media lên R2. Kiểm tra quyền Object Read & Write, bucket và kết nối R2.",
                    retryable=True,
                    platform=platform,
                ) from exc

            if abort_event is not None and abort_event.is_set():
                raise JobLeaseLostError("Lease lost after media upload")
            pub_url = build_public_media_url(eff_bucket, eff_filename, platform=platform)
            refs.append(
                MediaAssetRef(
                    bucket=eff_bucket,
                    filename=eff_filename,
                    mime_type=mime_type,
                    media_kind=media_kind,
                    size_bytes=len(eff_bytes),
                    sha256=hashlib.sha256(eff_bytes).hexdigest(),
                    width=eff_width,
                    height=eff_height,
                    public_url=pub_url,
                    caption=item_caption,
                    alt_text=item_alt,
                    role=item_role,
                    local_path=str(eff_local_path),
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
    ) -> bool:
        t_jobs = self._table_name("social_jobs")
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE `{t_jobs}` SET `state`='succeeded', `lease_until`=NULL, `locked_by`=NULL, "
                "`result_json`=%s, `last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s "
                "WHERE id=%s AND (`locked_by`=%s OR `locked_by` IS NULL) AND `state` != 'cancelled'",
                (
                    json.dumps(result_dict, ensure_ascii=False, separators=(",", ":"))[:4000],
                    now,
                    job_id,
                    self.worker_id,
                ),
            )
            return int(cur.rowcount or 0) == 1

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

        def _tx() -> None:
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_jobs}` SET `state`='cancelled', `lease_until`=NULL, `locked_by`=NULL, "
                    "`last_error_code`='cancelled', `last_error_message`=%s, `updated_at`=%s "
                    "WHERE id=%s AND (`locked_by`=%s OR `locked_by` IS NULL)",
                    (safe_reason, now, job_id, self.worker_id),
                )
            conn.commit()

        run_db_tx_with_deadlock_retry(_tx, max_attempts=3, conn=conn)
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

        def _failure_tx() -> dict[str, Any]:
            if target_row is not None:
                lock_social_post_hierarchy_root(
                    conn,
                    table_name_fn=self._table_name,
                    post_id=int(target_row["post_id"]),
                )
                with conn.cursor() as lock_cur:
                    try:
                        lock_cur.execute(
                            f"SELECT id FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                            (int(target_row["id"]),),
                        )
                        lock_cur.fetchone()
                    except pymysql.err.OperationalError:
                        raise
                    except Exception:
                        pass

            if will_retry:
                delay = compute_backoff_seconds(attempt, retry_after_seconds)
                next_available = now + timedelta(seconds=delay)
                final_job_state = "queued"
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_jobs}` SET `state`='queued', `attempt_count`=%s, `available_at`=%s, "
                        "`lease_until`=NULL, `locked_by`=NULL, `last_error_code`=%s, `last_error_message`=%s, `updated_at`=%s "
                        "WHERE id=%s AND (`locked_by`=%s OR `locked_by` IS NULL) AND `state` NOT IN ('succeeded', 'cancelled')",
                        (attempt, next_available, safe_code, safe_msg, now, job_id, self.worker_id),
                    )
                    if int(cur.rowcount or 0) == 0:
                        conn.rollback()
                        return {"job_id": job_id, "state": "lease_lost_aborted"}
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
                        "`last_error_code`=%s, `last_error_message`=%s, `updated_at`=%s "
                        "WHERE id=%s AND (`locked_by`=%s OR `locked_by` IS NULL) AND `state` NOT IN ('succeeded', 'cancelled')",
                        (final_job_state, attempt, safe_code, safe_msg, now, job_id, self.worker_id),
                    )
                    if int(cur.rowcount or 0) == 0:
                        conn.rollback()
                        return {"job_id": job_id, "state": "lease_lost_aborted"}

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
                        if job_type in {"delete", "edit"} and keep_target_published_on_delete_fail:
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

        return run_db_tx_with_deadlock_retry(_failure_tx, max_attempts=3, conn=conn)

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
                    self._assert_job_lease_owned(conn, job_id=job_id)

                    def _finish_refresh_tx() -> bool:
                        ok = self._finish_job_succeeded(conn, job_id=job_id, result_dict={"refreshed": True}, now=ts)
                        conn.commit()
                        return ok

                    if not run_db_tx_with_deadlock_retry(_finish_refresh_tx, max_attempts=3, conn=conn):
                        return {"job_id": job_id, "state": "lease_lost_aborted"}
                    return {"job_id": job_id, "job_type": job_type, "state": "succeeded"}
                except JobLeaseLostError:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    return {"job_id": job_id, "state": "lease_lost_aborted"}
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
            is_assisted_general_job = (
                self.queue == WORKER_QUEUE_TIKTOK_PRIORITY and platform != "tiktok"
            )
            job_started_mono = time.monotonic()
            preempt_event = threading.Event()
            marked_publishing_this_run = False

            def _check_preempt_boundary() -> None:
                if not is_assisted_general_job:
                    return
                if preempt_event.is_set():
                    raise JobPreemptedForPriorityQueueError(f"Preempting assisted {platform} job #{job_id} for TikTok")
                if (time.monotonic() - job_started_mono) >= self.preempt_after_seconds and self.has_due_tiktok_job():
                    preempt_event.set()
                    raise JobPreemptedForPriorityQueueError(f"Preempting assisted {platform} job #{job_id} for TikTok")

            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_posts}` WHERE id=%s LIMIT 1", (post_id,))
                post_row = cur.fetchone()
            if not post_row or post_row.get("deleted_at") is not None or str(post_row.get("state")) == "cancelled":
                if job_type != "delete":
                    return self._finish_job_cancelled(conn, job_id=job_id, reason="post_deleted_or_cancelled", now=ts)

            if platform == "zalo_personal":
                return self._finish_job_cancelled(conn, job_id=job_id, reason="manual_share_only", now=ts)

            # Scenario 5.6: If reverse sync confirmed this channel post was deleted remotely,
            # stale publish / poll_status / edit / retry jobs MUST NEVER recreate the post!
            if str(target_row.get("state") or "") == "deleted" and job_type in {"publish", "poll_status", "edit"}:
                return self._finish_job_cancelled(conn, job_id=job_id, reason="target_remotely_deleted", now=ts)

            # =================================================================
            # CRASH-RECOVERY / RECLAIM IDEMPOTENCY BEFORE CALLING PROVIDER!
            # =================================================================
            if job_type == "publish":
                if str(target_row.get("state")) in {"published", "queued_in_inbox"} or bool(target_row.get("external_post_id")):
                    reconciled_state = "queued_in_inbox" if str(target_row.get("state")) == "queued_in_inbox" else "published"

                    def _reconcile_already_published_tx() -> bool:
                        lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                        if not self._finish_job_succeeded(
                            conn,
                            job_id=job_id,
                            result_dict={
                                "reconciled": True,
                                "status": reconciled_state,
                                "external_post_id": target_row.get("external_post_id"),
                                "external_url": target_row.get("external_url"),
                            },
                            now=ts,
                        ):
                            conn.rollback()
                            return False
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
                            result_code=reconciled_state,
                            details={"job_id": job_id},
                        )
                        conn.commit()
                        return True

                    if not run_db_tx_with_deadlock_retry(_reconcile_already_published_tx, max_attempts=3, conn=conn):
                        return {"job_id": job_id, "state": "lease_lost_aborted"}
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
                _check_preempt_boundary()
                self._assert_job_lease_owned(conn, job_id=job_id)
                provider = get_social_provider(platform)

                def _call_with_reactive_refresh(op_fn: Callable[[SocialAccount], Any]) -> Any:
                    nonlocal acc_obj
                    try:
                        return op_fn(acc_obj)
                    except SocialAPIError as token_exc:
                        if token_exc.code not in REACTIVE_REFRESH_CODES:
                            raise
                        acc_obj = self._prepare_account_with_valid_token(
                            conn,
                            acc_row,
                            now=ts,
                            force_refresh=True,
                        )
                        self._assert_job_lease_owned(conn, job_id=job_id)
                        try:
                            return op_fn(acc_obj)
                        except SocialAPIError as retry_exc:
                            if retry_exc.code in REACTIVE_REFRESH_CODES:
                                raise SocialAPIError(
                                    status_code=401,
                                    code="reauthorization_required",
                                    message=retry_exc.message,
                                    retryable=False,
                                    platform=platform,
                                ) from retry_exc
                            raise

                def _persist_checkpoint(new_pub_id: str) -> None:
                    clean_cp = str(new_pub_id or "").strip()
                    if not clean_cp:
                        return
                    self._assert_job_lease_owned(conn, job_id=job_id)

                    def _cp_tx() -> None:
                        lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `provider_publish_id`=%s, `updated_at`=%s WHERE id=%s",
                                (clean_cp, utc_now(), target_id),
                            )
                        conn.commit()

                    run_db_tx_with_deadlock_retry(_cp_tx, max_attempts=3, conn=conn)
                    target_row["provider_publish_id"] = clean_cp
                    # Safe checkpoint persisted to DB (e.g. Zalo OA video_id verified): if TikTok arrived
                    # after `preempt_after_seconds`, yield right here BEFORE creating the article so
                    # Worker 1 resumes from `clean_cp` with zero duplicate post risk!
                    _check_preempt_boundary()

                if job_type == "publish":
                    # Reclaim check 2: if provider_publish_id was already stored before worker restart,
                    # poll/advance status instead of calling provider.publish a second time!
                    existing_pub_id = str(target_row.get("provider_publish_id") or "").strip()
                    if existing_pub_id:
                        if platform == "zalo_oa" and existing_pub_id.startswith("zalo_vid_") and hasattr(provider, "advance_video_publish"):
                            target_opts_cp = _parse_json_dict(target_row.get("platform_payload_json"))
                            raw_media_cp = target_opts_cp.get("media") if isinstance(target_opts_cp.get("media"), list) else _parse_json_list(post_row.get("media_json"))
                            with self._lease_heartbeat_guard(
                                job_id,
                                is_assisted_general_job=is_assisted_general_job,
                                job_started_mono=job_started_mono,
                                preempt_event=preempt_event,
                            ) as lease_lost:
                                media_refs_cp = self._build_media_asset_refs(raw_media_cp, platform=platform, abort_event=lease_lost)
                                _check_preempt_boundary()
                                self._assert_job_lease_owned(conn, job_id=job_id)
                                cp_payload = PublishPayload(
                                    body_text=str(post_row.get("body_text") or ""),
                                    title=str(post_row["title"]) if post_row.get("title") else None,
                                    media=media_refs_cp,
                                    platform_options=target_opts_cp,
                                    checkpoint_fn=_persist_checkpoint,
                                )
                                poll_res = _call_with_reactive_refresh(
                                    lambda a: getattr(provider, "advance_video_publish")(a, existing_pub_id, cp_payload)
                                )
                        else:
                            _check_preempt_boundary()
                            poll_res = _call_with_reactive_refresh(lambda a: provider.poll_status(a, existing_pub_id))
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

                    was_target_queued = str(target_row.get("state") or "") == "queued"

                    # Mark target as 'publishing' before making the network request.
                    def _mark_publishing_tx() -> None:
                        lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `state`='publishing', `last_attempt_at`=%s, `updated_at`=%s WHERE id=%s",
                                (ts, ts, target_id),
                            )
                        reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)
                        conn.commit()

                    run_db_tx_with_deadlock_retry(_mark_publishing_tx, max_attempts=3, conn=conn)
                    marked_publishing_this_run = was_target_queued

                    target_opts = _parse_json_dict(target_row.get("platform_payload_json"))
                    raw_media = target_opts.get("media") if isinstance(target_opts.get("media"), list) else _parse_json_list(post_row.get("media_json"))
                    with self._lease_heartbeat_guard(
                        job_id,
                        is_assisted_general_job=is_assisted_general_job,
                        job_started_mono=job_started_mono,
                        preempt_event=preempt_event,
                    ) as lease_lost:
                        media_refs = self._build_media_asset_refs(
                            raw_media,
                            platform=platform,
                            abort_event=lease_lost,
                            platform_options=target_opts,
                        )
                        _check_preempt_boundary()
                        if lease_lost.is_set():
                            raise JobLeaseLostError(f"Worker {self.worker_id} lost lease during media upload for job #{job_id}")
                        self._assert_job_lease_owned(conn, job_id=job_id)

                        pub_payload = PublishPayload(
                            body_text=str(post_row.get("body_text") or ""),
                            title=str(post_row["title"]) if post_row.get("title") else None,
                            media=media_refs,
                            platform_options=target_opts,
                            checkpoint_fn=_persist_checkpoint,
                        )
                        pub_res = _call_with_reactive_refresh(
                            lambda a: provider.publish(a, pub_payload, str(job_row["idempotency_key"]))
                        )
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
                    if platform == "zalo_oa" and provider_pub_id.startswith("zalo_vid_") and hasattr(provider, "advance_video_publish"):
                        target_opts_poll = _parse_json_dict(target_row.get("platform_payload_json"))
                        raw_media_poll = target_opts_poll.get("media") if isinstance(target_opts_poll.get("media"), list) else _parse_json_list(post_row.get("media_json"))
                        with self._lease_heartbeat_guard(
                            job_id,
                            is_assisted_general_job=is_assisted_general_job,
                            job_started_mono=job_started_mono,
                            preempt_event=preempt_event,
                        ) as lease_lost:
                            media_refs_poll = self._build_media_asset_refs(raw_media_poll, platform=platform, abort_event=lease_lost)
                            _check_preempt_boundary()
                            self._assert_job_lease_owned(conn, job_id=job_id)
                            poll_payload = PublishPayload(
                                body_text=str(post_row.get("body_text") or ""),
                                title=str(post_row["title"]) if post_row.get("title") else None,
                                media=media_refs_poll,
                                platform_options=target_opts_poll,
                                checkpoint_fn=_persist_checkpoint,
                            )
                            poll_res = _call_with_reactive_refresh(
                                lambda a: getattr(provider, "advance_video_publish")(a, provider_pub_id, poll_payload)
                            )
                    else:
                        _check_preempt_boundary()
                        poll_res = _call_with_reactive_refresh(lambda a: provider.poll_status(a, provider_pub_id))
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

                if job_type == "edit":
                    ext_post_id = str(target_row.get("external_post_id") or "").strip()
                    curr_target_state = str(target_row.get("state") or "")
                    if curr_target_state != "published" or not ext_post_id:
                        return self._handle_job_failure(
                            conn,
                            job_row=job_row,
                            target_row=target_row,
                            account_id=eff_account_id,
                            platform=platform,
                            error_code="target_not_published",
                            error_message="Chỉ có thể chỉnh sửa từ xa khi kênh đích đang ở trạng thái published kèm mã bài đăng hợp lệ.",
                            retryable=False,
                            retry_after_seconds=None,
                            now=ts,
                            keep_target_published_on_delete_fail=(curr_target_state == "published"),
                        )

                    job_payload = _parse_json_dict(job_row.get("payload_json"))
                    candidate_opts = (
                        job_payload.get("platform_payload")
                        if isinstance(job_payload.get("platform_payload"), dict)
                        else _parse_json_dict(target_row.get("platform_payload_json"))
                    )
                    raw_media = (
                        candidate_opts.get("media")
                        if isinstance(candidate_opts.get("media"), list)
                        else _parse_json_list(post_row.get("media_json"))
                    )
                    with self._lease_heartbeat_guard(
                        job_id,
                        is_assisted_general_job=is_assisted_general_job,
                        job_started_mono=job_started_mono,
                        preempt_event=preempt_event,
                    ) as lease_lost:
                        media_refs = self._build_media_asset_refs(
                            raw_media,
                            platform=platform,
                            abort_event=lease_lost,
                        )
                        _check_preempt_boundary()
                        if lease_lost.is_set():
                            raise JobLeaseLostError(f"Worker {self.worker_id} lost lease during edit media upload for job #{job_id}")
                        self._assert_job_lease_owned(conn, job_id=job_id)
                        pub_payload = PublishPayload(
                            body_text=str(post_row.get("body_text") or ""),
                            title=str(post_row["title"]) if post_row.get("title") else None,
                            media=media_refs,
                            platform_options=candidate_opts,
                        )
                        edit_res: ActionResult = _call_with_reactive_refresh(
                            lambda a: provider.edit(a, ext_post_id, pub_payload)
                        )
                    if edit_res.status == "succeeded":
                        new_payload_json = json.dumps(candidate_opts, ensure_ascii=False, separators=(",", ":"))

                        def _edit_done_tx() -> bool:
                            lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                            with conn.cursor() as cur:
                                cur.execute(
                                    f"SELECT state FROM `{t_targets}` WHERE id=%s LIMIT 1 FOR UPDATE",
                                    (target_id,),
                                )
                                live_tr = cur.fetchone()
                                if not live_tr or str(live_tr.get("state") or "") == "deleted":
                                    conn.rollback()
                                    return False
                                cur.execute(
                                    f"UPDATE `{t_targets}` SET `platform_payload_json`=%s, `state`='published', "
                                    "`last_attempt_at`=%s, `last_error_code`=NULL, `last_error_message`=NULL, "
                                    "`updated_at`=%s WHERE id=%s AND `state` != 'deleted'",
                                    (new_payload_json, ts, ts, target_id),
                                )
                            if not self._finish_job_succeeded(
                                conn,
                                job_id=job_id,
                                result_dict={"status": "edited", "external_post_id": ext_post_id},
                                now=ts,
                            ):
                                conn.rollback()
                                return False
                            reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=ts)
                            self._audit_log(
                                conn,
                                table_name_fn=self._table_name,
                                actor_admin_id=None,
                                actor_label=f"worker:{self.worker_id[:40]}",
                                action="target_edited",
                                object_type="social_post_target",
                                object_id=target_id,
                                platform=platform,
                                result_code="edited",
                                details={"external_post_id": ext_post_id},
                            )
                            conn.commit()
                            return True

                        if not run_db_tx_with_deadlock_retry(_edit_done_tx, max_attempts=3, conn=conn):
                            return {"job_id": job_id, "state": "lease_lost_aborted"}
                        return {"job_id": job_id, "job_type": "edit", "state": "succeeded"}

                    return self._handle_job_failure(
                        conn,
                        job_row=job_row,
                        target_row=target_row,
                        account_id=eff_account_id,
                        platform=platform,
                        error_code=edit_res.code,
                        error_message=edit_res.message,
                        retryable=bool(edit_res.retryable and edit_res.status == "failed"),
                        retry_after_seconds=None,
                        now=ts,
                        keep_target_published_on_delete_fail=True,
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
                            keep_target_published_on_delete_fail=(str(target_row.get("state")) == "published"),
                        )
                    with self._lease_heartbeat_guard(
                        job_id,
                        is_assisted_general_job=is_assisted_general_job,
                        job_started_mono=job_started_mono,
                        preempt_event=preempt_event,
                    ) as lease_lost:
                        _check_preempt_boundary()
                        if lease_lost.is_set():
                            raise JobLeaseLostError(f"Worker {self.worker_id} lost lease before delete for job #{job_id}")
                        self._assert_job_lease_owned(conn, job_id=job_id)
                        act_res: ActionResult = _call_with_reactive_refresh(lambda a: provider.delete(a, ext_post_id))
                    if act_res.status == "succeeded":
                        def _delete_done_tx() -> bool:
                            lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                            with conn.cursor() as cur:
                                cur.execute(
                                    f"UPDATE `{t_targets}` SET `state`='deleted', `last_error_code`=NULL, "
                                    "`last_error_message`=NULL, `updated_at`=%s WHERE id=%s",
                                    (ts, target_id),
                                )
                            if not self._finish_job_succeeded(
                                conn,
                                job_id=job_id,
                                result_dict={"status": "deleted", "external_post_id": ext_post_id},
                                now=ts,
                            ):
                                conn.rollback()
                                return False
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
                            return True

                        if not run_db_tx_with_deadlock_retry(_delete_done_tx, max_attempts=3, conn=conn):
                            return {"job_id": job_id, "state": "lease_lost_aborted"}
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

            except JobPreemptedForPriorityQueueError:
                try:
                    conn.rollback()
                except Exception:
                    pass
                return self._yield_assisted_job_back_to_queue(
                    conn,
                    job_row=job_row,
                    target_row=target_row,
                    revert_target_to_queued=marked_publishing_this_run,
                    now=utc_now(),
                )
            except JobLeaseLostError:
                try:
                    conn.rollback()
                except Exception:
                    pass
                if is_assisted_general_job and preempt_event.is_set():
                    return self._yield_assisted_job_back_to_queue(
                        conn,
                        job_row=job_row,
                        target_row=target_row,
                        revert_target_to_queued=marked_publishing_this_run,
                        now=utc_now(),
                    )
                return {"job_id": job_id, "state": "lease_lost_aborted"}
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

        if res.status == "published":
            ext_id = res.external_post_id or res.provider_publish_id

            def _published_tx() -> dict[str, Any]:
                lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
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
                if not self._finish_job_succeeded(
                    conn,
                    job_id=job_id,
                    result_dict={
                        "status": "published",
                        "external_post_id": ext_id,
                        "external_url": res.external_url,
                        "provider_publish_id": res.provider_publish_id,
                    },
                    now=now,
                ):
                    conn.rollback()
                    return {"job_id": job_id, "state": "lease_lost_aborted"}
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
                    result_code="published",
                    details={
                        "external_post_id": ext_id,
                        "post_state": post_state,
                    },
                )
                conn.commit()
                return {"job_id": job_id, "job_type": str(job_row["job_type"]), "state": "succeeded", "target_state": "published"}

            return run_db_tx_with_deadlock_retry(_published_tx, max_attempts=3, conn=conn)

        if res.status == "queued_in_inbox":
            # Truthful TikTok MEDIA_UPLOAD draft delivery: draft is in creator's TikTok inbox, NOT published live yet!
            def _inbox_tx() -> dict[str, Any]:
                lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{t_targets}` SET "
                        "`state`='queued_in_inbox', `external_post_id`=NULL, `external_url`=NULL, "
                        "`provider_publish_id`=COALESCE(%s, `provider_publish_id`), "
                        "`published_at`=NULL, `last_attempt_at`=%s, "
                        "`attempt_count`=`attempt_count` + %s, "
                        "`last_error_code`=NULL, `last_error_message`=NULL, `updated_at`=%s "
                        "WHERE id=%s",
                        (
                            res.provider_publish_id,
                            now,
                            0 if is_poll else 1,
                            now,
                            target_id,
                        ),
                    )
                if not self._finish_job_succeeded(
                    conn,
                    job_id=job_id,
                    result_dict={
                        "status": "queued_in_inbox",
                        "external_post_id": None,
                        "provider_publish_id": res.provider_publish_id,
                    },
                    now=now,
                ):
                    conn.rollback()
                    return {"job_id": job_id, "state": "lease_lost_aborted"}
                post_state = reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=now)
                self._audit_log(
                    conn,
                    table_name_fn=self._table_name,
                    actor_admin_id=None,
                    actor_label=f"worker:{self.worker_id[:40]}",
                    action="target_draft_queued_in_inbox",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=platform,
                    result_code="queued_in_inbox",
                    details={
                        "provider_publish_id": res.provider_publish_id,
                        "post_state": post_state,
                    },
                )
                conn.commit()
                return {"job_id": job_id, "job_type": str(job_row["job_type"]), "state": "succeeded", "target_state": "queued_in_inbox"}

            return run_db_tx_with_deadlock_retry(_inbox_tx, max_attempts=3, conn=conn)

        if res.status in {"publishing", "processing"}:
            pub_id = str(res.provider_publish_id or target_row.get("provider_publish_id") or "").strip()
            if not is_poll:
                def _publishing_tx() -> dict[str, Any]:
                    lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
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
                    if not self._finish_job_succeeded(
                        conn,
                        job_id=job_id,
                        result_dict={"status": "publishing", "provider_publish_id": pub_id, "poll_job_id": poll_job_id},
                        now=now,
                    ):
                        conn.rollback()
                        return {"job_id": job_id, "state": "lease_lost_aborted"}
                    reconcile_social_post_state(conn, table_name_fn=self._table_name, post_id=post_id, now=now)
                    conn.commit()
                    return {
                        "job_id": job_id,
                        "job_type": str(job_row["job_type"]),
                        "state": "succeeded",
                        "target_state": "publishing",
                        "poll_job_id": poll_job_id,
                    }

                return run_db_tx_with_deadlock_retry(_publishing_tx, max_attempts=3, conn=conn)

            # In-flight poll_status job: reschedule with exponential backoff until max_attempts!
            attempt = int(job_row.get("attempt_count") or 0) + 1
            max_attempts = max(1, int(job_row.get("max_attempts") or 8))
            if attempt < max_attempts:
                delay = compute_backoff_seconds(attempt, res.retry_after_seconds)
                next_at = now + timedelta(seconds=delay)

                def _resched_poll_tx() -> dict[str, Any]:
                    if pub_id and pub_id != str(target_row.get("provider_publish_id") or ""):
                        lock_social_post_hierarchy_root(conn, table_name_fn=self._table_name, post_id=post_id)
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_targets}` SET `provider_publish_id`=%s, `updated_at`=%s WHERE id=%s",
                                (pub_id, now, target_id),
                            )
                    with conn.cursor() as cur:
                        cur.execute(
                            f"UPDATE `{t_jobs}` SET `state`='queued', `attempt_count`=%s, `available_at`=%s, "
                            "`lease_until`=NULL, `locked_by`=NULL, `updated_at`=%s "
                            "WHERE id=%s AND (`locked_by`=%s OR `locked_by` IS NULL)",
                            (attempt, next_at, now, job_id, self.worker_id),
                        )
                        if int(cur.rowcount or 0) == 0:
                            conn.rollback()
                            return {"job_id": job_id, "state": "lease_lost_aborted"}
                    conn.commit()
                    return {
                        "job_id": job_id,
                        "job_type": "poll_status",
                        "state": "queued",
                        "target_state": "publishing",
                        "next_available_at": format_utc_iso8601(next_at),
                    }

                return run_db_tx_with_deadlock_retry(_resched_poll_tx, max_attempts=3, conn=conn)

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

    def capture_daily_activity_snapshots(self, *, now: datetime | None = None) -> dict[str, Any]:
        """
        Capture daily engagement & reaction snapshots for connected Zalo OA, Facebook Fanpage,
        and TikTok accounts into `table_social_account_daily_metrics` and `table_social_post_daily_metrics`.
        """
        from social_activity_monitor import collect_raw_activity_snapshot

        ts_now = now or utc_now()
        t_accounts = self._table_name("social_accounts")

        def _worker_exec_account_call(
            conn: pymysql.Connection,
            *,
            account_id: int,
            call_fn: Callable[[Any, SocialAccount], Any],
        ) -> tuple[str, Any]:
            with conn.cursor() as cur:
                cur.execute(f"SELECT * FROM `{t_accounts}` WHERE id=%s LIMIT 1", (account_id,))
                acc_row = cur.fetchone()
            conn.commit()
            if not acc_row:
                raise SocialAPIError(404, "account_not_found", "Không tìm thấy tài khoản mạng xã hội.")
            plat = str(acc_row["platform"])
            provider = get_social_provider(plat)
            acc_obj = self._prepare_account_with_valid_token(conn, acc_row, now=ts_now, force_refresh=False)
            try:
                return plat, call_fn(provider, acc_obj)
            except SocialAPIError as exc:
                if exc.code in {"zalo_token_expired", "tiktok_access_token_invalid"}:
                    acc_obj = self._prepare_account_with_valid_token(conn, acc_row, now=ts_now, force_refresh=True)
                    return plat, call_fn(provider, acc_obj)
                raise

        return collect_raw_activity_snapshot(
            connection_factory=self._connection_factory,
            table_name_fn=self._table_name,
            execute_account_provider_call_fn=_worker_exec_account_call,
            force_refresh=True,
            now_utc=ts_now,
        )


def build_default_worker(
    *,
    worker_id: str | None = None,
    queue: str = WORKER_QUEUE_ALL,
    heartbeat_path: Path | str | None = None,
    lease_seconds: int = 90,
    poll_initial_delay_seconds: int = 10,
    preempt_after_seconds: float = 8.0,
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
        queue=queue,
        heartbeat_path=heartbeat_path,
        lease_seconds=lease_seconds,
        poll_initial_delay_seconds=poll_initial_delay_seconds,
        preempt_after_seconds=preempt_after_seconds,
    )


def build_cli_parser() -> argparse.ArgumentParser:
    env_default_queue = os.getenv("SOCIAL_WORKER_QUEUE", WORKER_QUEUE_ALL).strip().lower() or WORKER_QUEUE_ALL
    if env_default_queue not in VALID_WORKER_QUEUES:
        env_default_queue = WORKER_QUEUE_ALL
    env_preempt = float(os.getenv("SOCIAL_WORKER_PREEMPT_SECONDS", "8.0").strip() or "8.0")
    parser = argparse.ArgumentParser(description="TITKUL Sota Social Publishing MySQL Lease Worker")
    parser.add_argument(
        "--queue",
        choices=VALID_WORKER_QUEUES,
        default=env_default_queue,
        help=(
            "Queue partition to process: 'tiktok_priority' (prioritizes TikTok exclusively first, assists general jobs "
            "when TikTok is idle and yields back to Worker 1 if a TikTok job arrives after --preempt-after-seconds), "
            "'tiktok' (TikTok jobs only), 'general' (non-TikTok + shared/targetless jobs), or 'all' (single-worker default)."
        ),
    )
    parser.add_argument(
        "--preempt-after-seconds",
        type=float,
        default=env_preempt,
        help="When running --queue tiktok_priority, max seconds an assisted non-TikTok job runs before yielding back to 'queued' if a TikTok job arrives (default: 8s).",
    )
    parser.add_argument(
        "--heartbeat-path",
        type=str,
        default=None,
        help="Optional path to worker heartbeat JSON file (defaults to SOCIAL_WORKER_HEARTBEAT_PATH or queue-specific .runtime file).",
    )
    parser.add_argument("--once", action="store_true", help="Claim and process due jobs once, then exit.")
    parser.add_argument("--interval", type=float, default=5.0, help="Poll interval in seconds in daemon mode.")
    parser.add_argument("--batch-size", type=int, default=10, help="Max jobs processed per poll cycle.")
    parser.add_argument("--lease-seconds", type=int, default=90, help="Job lease timeout in seconds.")
    parser.add_argument("--worker-id", type=str, default=None, help="Optional worker identifier.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_cli_parser()
    args = parser.parse_args(argv)

    worker = build_default_worker(
        worker_id=args.worker_id,
        queue=args.queue,
        heartbeat_path=args.heartbeat_path,
        lease_seconds=max(15, args.lease_seconds),
        preempt_after_seconds=max(0.1, float(args.preempt_after_seconds)),
    )

    sleep_interval = max(1.0, float(args.interval))
    if args.once:
        outcomes = worker.run_once(max_jobs=max(1, args.batch_size))
        if args.heartbeat_path or os.getenv("SOCIAL_WORKER_HEARTBEAT_PATH", "").strip():
            try:
                worker.write_heartbeat(status="running", interval_seconds=sleep_interval)
            except Exception:
                pass
        print(
            json.dumps(
                {
                    "worker_id": worker.worker_id,
                    "queue": worker.queue,
                    "processed": len(outcomes),
                    "jobs": outcomes,
                },
                ensure_ascii=False,
            )
        )
        return 0

    stop_requested = False

    def _handle_stop(_signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    try:
        worker.write_heartbeat(status="running", interval_seconds=sleep_interval)
    except Exception:
        pass

    try:
        last_activity_snapshot_mono = 0.0
        snapshot_interval_sec = 4 * 3600.0  # Auto-snapshot social engagement metrics every 4 hours
        capture_snapshots = worker.should_capture_activity_snapshots()
        while not stop_requested:
            try:
                worker.write_heartbeat(status="running", interval_seconds=sleep_interval)
            except Exception:
                pass
            outcomes = worker.run_once(max_jobs=max(1, args.batch_size))
            now_mono = time.monotonic()
            if capture_snapshots and not outcomes and (now_mono - last_activity_snapshot_mono) >= snapshot_interval_sec:
                last_activity_snapshot_mono = now_mono
                try:
                    worker.capture_daily_activity_snapshots()
                except Exception:
                    pass
            try:
                worker.write_heartbeat(status="running", interval_seconds=sleep_interval)
            except Exception:
                pass
            if not outcomes and not stop_requested:
                time.sleep(sleep_interval)
    finally:
        try:
            worker.write_heartbeat(status="stopped", interval_seconds=sleep_interval)
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
