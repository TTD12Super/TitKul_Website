from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import os
import stat
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import httpx
import pymysql
from fastapi import FastAPI
from PIL import Image

import social_ai
import social_media_storage
import social_publishing
from social_media_storage import (
    R2StorageConfig,
    R2StorageUploadError,
    build_r2_public_media_url,
    clear_s3_client_cache,
    upload_media_to_r2,
)
from social_providers import PublishResult, SecretStr, SocialAccount, TokenResult
from social_publishing import create_social_publishing_router
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    register_social_exception_handlers,
    utc_now,
)
from social_worker import (
    JobLeaseLostError,
    SocialWorker,
    read_worker_heartbeat,
    run_db_tx_with_deadlock_retry,
)


class InMemoryTransactionalSocialDB:
    """
    Thread-safe transactional MySQL/InnoDB simulator supporting:
      - `SELECT ... FOR UPDATE` per-row exclusive locking with `innodb_lock_wait_timeout` (raises MySQL 1205)
      - Per-connection staged writes with `commit()` and `rollback()`
      - Conditional `UPDATE` rowcount semantics for `social_jobs`, `social_post_targets`, `social_posts`, `social_accounts`
      - Per-connection lock acquisition trace to verify consistent `social_posts -> social_post_targets -> social_jobs` order
      - Optional fault injection (`1213` deadlock) on commit/update
    """

    def __init__(self) -> None:
        self._cond = threading.Condition(threading.RLock())
        self.tables: dict[str, dict[int, dict[str, Any]]] = {
            "table_social_posts": {},
            "table_social_post_targets": {},
            "table_social_jobs": {},
            "table_social_accounts": {},
            "table_social_audit_logs": {},
        }
        self._auto_inc: dict[str, int] = {k: 1 for k in self.tables}
        # (table_name, row_id) -> owning connection id
        self._row_locks: dict[tuple[str, int], int] = {}
        self.lock_order_history: list[list[str]] = []
        self.deadlock_budget: int = 0

    def insert_seed(self, table: str, row: dict[str, Any]) -> int:
        with self._cond:
            rid = int(row.get("id") or self._auto_inc[table])
            self._auto_inc[table] = max(self._auto_inc[table], rid + 1)
            stored = copy.deepcopy(row)
            stored["id"] = rid
            self.tables[table][rid] = stored
            return rid

    @contextlib.contextmanager
    def connection(self):
        conn = _SimConnection(self)
        try:
            yield conn
        finally:
            conn.close()

    def acquire_row_lock(self, conn_id: int, table: str, row_id: int, timeout_sec: float) -> None:
        key = (table, row_id)
        deadline = time.monotonic() + max(0.01, float(timeout_sec))
        with self._cond:
            while True:
                owner = self._row_locks.get(key)
                if owner is None or owner == conn_id:
                    self._row_locks[key] = conn_id
                    return
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise pymysql.err.OperationalError(
                        1205,
                        "Lock wait timeout exceeded; try restarting transaction",
                    )
                self._cond.wait(timeout=min(0.05, remaining))

    def release_all_locks(self, conn_id: int) -> None:
        with self._cond:
            to_del = [k for k, owner in self._row_locks.items() if owner == conn_id]
            for k in to_del:
                del self._row_locks[k]
            if to_del:
                self._cond.notify_all()


class _SimConnection:
    _next_id = 1
    _id_lock = threading.Lock()

    def __init__(self, db: InMemoryTransactionalSocialDB) -> None:
        with _SimConnection._id_lock:
            self.conn_id = _SimConnection._next_id
            _SimConnection._next_id += 1
        self.db = db
        self.lock_wait_timeout: float = 18.0
        # staged row mutations: (table, row_id) -> dict | None
        self._staged: dict[tuple[str, int], dict[str, Any]] = {}
        self._tx_tables_locked: list[str] = []
        self.rollbacks = 0
        self.commits = 0
        self.session_timeout_history: list[int] = []

    def _record_table_lock(self, table: str) -> None:
        if not self._tx_tables_locked or self._tx_tables_locked[-1] != table:
            self._tx_tables_locked.append(table)

    def _get_visible_row(self, table: str, row_id: int) -> dict[str, Any] | None:
        key = (table, row_id)
        if key in self._staged:
            return copy.deepcopy(self._staged[key])
        base = self.db.tables[table].get(row_id)
        return copy.deepcopy(base) if base is not None else None

    def _all_visible_rows(self, table: str) -> list[dict[str, Any]]:
        ids = set(self.db.tables[table].keys()) | {rid for (tbl, rid) in self._staged if tbl == table}
        out: list[dict[str, Any]] = []
        for rid in sorted(ids):
            row = self._get_visible_row(table, rid)
            if row is not None:
                out.append(row)
        return out

    def cursor(self):
        return _SimCursor(self)

    def commit(self) -> None:
        with self.db._cond:
            if self._staged and self.db.deadlock_budget > 0:
                self.db.deadlock_budget -= 1
                raise pymysql.err.OperationalError(
                    1213,
                    "Deadlock found when trying to get lock; try restarting transaction",
                )
            for (table, rid), row in self._staged.items():
                self.db.tables[table][rid] = copy.deepcopy(row)
            if len(self._tx_tables_locked) >= 2:
                self.db.lock_order_history.append(list(self._tx_tables_locked))
            self._staged.clear()
            self._tx_tables_locked.clear()
            self.commits += 1
            self.db.release_all_locks(self.conn_id)

    def rollback(self) -> None:
        with self.db._cond:
            self._staged.clear()
            self._tx_tables_locked.clear()
            self.rollbacks += 1
            self.db.release_all_locks(self.conn_id)

    def close(self) -> None:
        self.rollback()


class _SimCursor:
    def __init__(self, conn: _SimConnection) -> None:
        self.conn = conn
        self.rowcount: int = 0
        self.lastrowid: int = 0
        self._rows: list[dict[str, Any]] = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows.pop(0) if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        out = list(self._rows)
        self._rows.clear()
        return out

    def execute(self, sql: str, params: Any = None) -> int:
        norm = " ".join(sql.strip().split())
        args = tuple(params) if isinstance(params, (list, tuple)) else (() if params is None else (params,))
        self._rows = []
        self.rowcount = 0

        if norm.upper().startswith("SET SESSION INNODB_LOCK_WAIT_TIMEOUT"):
            val = int(norm.split("=")[1].strip())
            self.conn.lock_wait_timeout = float(val)
            self.conn.session_timeout_history.append(val)
            return 0

        if norm.upper() == "SELECT 1 AS OK":
            self._rows = [{"ok": 1}]
            self.rowcount = 1
            return 1

        # Health queue aggregate query
        if "AS queued_total" in norm and "`table_social_jobs`" in norm:
            overdue_cutoff, now1, now2, failed_cutoff = args
            with self.conn.db._cond:
                rows = self.conn._all_visible_rows("table_social_jobs")
            queued_total = sum(1 for r in rows if r.get("state") == "queued")
            queued_overdue = sum(
                1
                for r in rows
                if r.get("state") == "queued"
                and isinstance(r.get("available_at"), datetime)
                and r["available_at"] <= overdue_cutoff
            )
            running_active = sum(
                1
                for r in rows
                if r.get("state") == "running"
                and (r.get("lease_until") is None or r["lease_until"] >= now1)
            )
            running_expired = sum(
                1
                for r in rows
                if r.get("state") == "running"
                and isinstance(r.get("lease_until"), datetime)
                and r["lease_until"] < now2
            )
            failed_24h = sum(
                1
                for r in rows
                if r.get("state") in ("failed", "dead_letter")
                and isinstance(r.get("updated_at"), datetime)
                and r["updated_at"] >= failed_cutoff
            )
            dead_letter_total = sum(1 for r in rows if r.get("state") == "dead_letter")
            self._rows = [
                {
                    "queued_total": queued_total,
                    "queued_overdue": queued_overdue,
                    "running_active": running_active,
                    "running_lease_expired": running_expired,
                    "failed_24h": failed_24h,
                    "dead_letter_total": dead_letter_total,
                }
            ]
            self.rowcount = 1
            return 1

        for_update = norm.upper().endswith("FOR UPDATE")

        # Parent hierarchy lock / SELECT on social_posts
        if "`table_social_posts`" in norm and norm.upper().startswith("SELECT"):
            pid = int(args[0])
            if for_update:
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_posts",
                    pid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_posts")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_posts", pid)
            if row is not None and ("deleted_at IS NULL" not in norm or row.get("deleted_at") is None):
                self._rows = [row]
                self.rowcount = 1
            return self.rowcount

        # SELECT on social_accounts
        if "`table_social_accounts`" in norm and norm.upper().startswith("SELECT"):
            aid = int(args[0])
            if for_update:
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_accounts",
                    aid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_accounts")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_accounts", aid)
            if row is not None:
                self._rows = [row]
                self.rowcount = 1
            return self.rowcount

        # UPDATE on social_accounts
        if norm.upper().startswith("UPDATE `TABLE_SOCIAL_ACCOUNTS`"):
            aid = int(args[-1])
            self.conn.db.acquire_row_lock(
                self.conn.conn_id,
                "table_social_accounts",
                aid,
                self.conn.lock_wait_timeout,
            )
            self.conn._record_table_lock("table_social_accounts")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_accounts", aid)
                if row is None:
                    return 0
                if "`access_token_ciphertext`=%s" in norm and "`status`=%s" in norm:
                    (
                        row["status"],
                        row["granted_scopes"],
                        row["access_token_ciphertext"],
                        row["refresh_token_ciphertext"],
                        row["access_token_expires_at"],
                        row["refresh_token_expires_at"],
                        row["token_key_version"],
                        row["capabilities_json"],
                        row["updated_at"],
                        row["last_checked_at"],
                        row["last_error_code"],
                        _,
                    ) = args
                elif "`access_token_ciphertext`=%s" in norm:
                    (
                        row["access_token_ciphertext"],
                        row["refresh_token_ciphertext"],
                        row["access_token_expires_at"],
                        row["refresh_token_expires_at"],
                        row["granted_scopes"],
                        row["token_key_version"],
                        row["updated_at"],
                        row["last_checked_at"],
                        _,
                    ) = args
                elif "`status`='reauthorization_required'" in norm:
                    row["status"] = "reauthorization_required"
                    row["last_error_code"] = args[0]
                    row["updated_at"] = args[1]
                self.conn._staged[("table_social_accounts", aid)] = row
                self.rowcount = 1
                return 1

        # SELECT on social_post_targets
        if "`table_social_post_targets`" in norm and norm.upper().startswith("SELECT"):
            if "WHERE t.`platform`='tiktok' AND t.`provider_publish_id`=%s" in norm:
                pub_id = str(args[0])
                with self.conn.db._cond:
                    for tr in self.conn._all_visible_rows("table_social_post_targets"):
                        if tr.get("platform") == "tiktok" and tr.get("provider_publish_id") == pub_id:
                            acc_id = int(tr.get("social_account_id") or 0)
                            acc = self.conn._get_visible_row("table_social_accounts", acc_id) if acc_id > 0 else None
                            merged = dict(tr)
                            merged["account_external_id"] = acc.get("external_account_id") if acc else None
                            self._rows = [merged]
                            self.rowcount = 1
                            break
                return self.rowcount
            if "WHERE post_id=%s" in norm:
                pid = int(args[0])
                with self.conn.db._cond:
                    all_t = [
                        r
                        for r in self.conn._all_visible_rows("table_social_post_targets")
                        if int(r["post_id"]) == pid
                        and ("state != 'deleted'" not in norm or r.get("state") != "deleted")
                    ]
                self._rows = all_t
                self.rowcount = len(all_t)
                return self.rowcount
            tid = int(args[0])
            if for_update:
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_post_targets",
                    tid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_post_targets")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_post_targets", tid)
            if row is not None:
                self._rows = [row]
                self.rowcount = 1
            return self.rowcount

        # UPDATE on social_post_targets
        if norm.upper().startswith("UPDATE `TABLE_SOCIAL_POST_TARGETS`"):
            tid = int(args[-1])
            self.conn.db.acquire_row_lock(
                self.conn.conn_id,
                "table_social_post_targets",
                tid,
                self.conn.lock_wait_timeout,
            )
            self.conn._record_table_lock("table_social_post_targets")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_post_targets", tid)
                if row is None:
                    return 0
                if "`state`='publishing', `last_attempt_at`=%s" in norm:
                    row["state"] = "publishing"
                    row["last_attempt_at"] = args[0]
                    row["updated_at"] = args[1]
                elif "`state`='published', `external_post_id`=%s, `external_url`=%s" in norm:
                    ext_id, ext_url, prov_pub_id, pub_at, last_att, inc_att, upd_at, _ = args
                    row["state"] = "published"
                    row["external_post_id"] = ext_id
                    row["external_url"] = ext_url
                    if prov_pub_id:
                        row["provider_publish_id"] = prov_pub_id
                    row["published_at"] = pub_at
                    row["last_attempt_at"] = last_att
                    row["attempt_count"] = int(row.get("attempt_count") or 0) + int(inc_att)
                    row["last_error_code"] = None
                    row["last_error_message"] = None
                    row["updated_at"] = upd_at
                elif "`state`='published', `external_post_id`=%s" in norm:
                    ext_id, pub_at, upd_at, _ = args
                    row["state"] = "published"
                    row["external_post_id"] = ext_id
                    row["published_at"] = row.get("published_at") or pub_at
                    row["last_error_code"] = None
                    row["last_error_message"] = None
                    row["updated_at"] = upd_at
                elif "`state`='queued'" in norm:
                    row["state"] = "queued"
                    row["last_error_code"] = None
                    row["last_error_message"] = None
                    row["updated_at"] = args[0]
                elif "`state`=%s, `last_attempt_at`=%s" in norm:
                    next_st, last_att, err_c, err_m, upd_at, _ = args
                    row["state"] = next_st
                    row["last_attempt_at"] = last_att
                    row["attempt_count"] = int(row.get("attempt_count") or 0) + 1
                    row["last_error_code"] = err_c
                    row["last_error_message"] = err_m
                    row["updated_at"] = upd_at
                elif "`last_attempt_at`=%s, `attempt_count`=`attempt_count` + 1" in norm:
                    last_att, err_c, err_m, upd_at, _ = args
                    row["last_attempt_at"] = last_att
                    row["attempt_count"] = int(row.get("attempt_count") or 0) + 1
                    row["last_error_code"] = err_c
                    row["last_error_message"] = err_m
                    row["updated_at"] = upd_at
                self.conn._staged[("table_social_post_targets", tid)] = row
                self.rowcount = 1
                return 1

        # UPDATE on social_posts
        if norm.upper().startswith("UPDATE `TABLE_SOCIAL_POSTS`"):
            pid = int(args[-1])
            self.conn.db.acquire_row_lock(
                self.conn.conn_id,
                "table_social_posts",
                pid,
                self.conn.lock_wait_timeout,
            )
            self.conn._record_table_lock("table_social_posts")
            with self.conn.db._cond:
                row = self.conn._get_visible_row("table_social_posts", pid)
                if row is None or row.get("deleted_at") is not None:
                    return 0
                row["state"] = args[0]
                row["updated_at"] = args[1]
                self.conn._staged[("table_social_posts", pid)] = row
                self.rowcount = 1
                return 1

        # SELECT on social_jobs
        if "`table_social_jobs`" in norm and norm.upper().startswith("SELECT"):
            with self.conn.db._cond:
                all_jobs = self.conn._all_visible_rows("table_social_jobs")
            if "ORDER BY `available_at` ASC" in norm:
                ts1, ts2, lim = args[0], args[1], int(args[2])
                cands = [
                    r
                    for r in all_jobs
                    if (r.get("state") == "queued" and r.get("available_at") <= ts1)
                    or (
                        r.get("state") == "running"
                        and r.get("lease_until") is not None
                        and r.get("lease_until") < ts2
                    )
                ]
                cands.sort(key=lambda r: (r.get("available_at") or datetime.min, int(r["id"])))
                self._rows = [{"id": r["id"]} for r in cands[:lim]]
                self.rowcount = len(self._rows)
                return self.rowcount
            if "WHERE idempotency_key=%s" in norm:
                ik = str(args[0])
                found = [r for r in all_jobs if r.get("idempotency_key") == ik]
                self._rows = found[:1]
                self.rowcount = len(self._rows)
                return self.rowcount
            if "WHERE target_id=%s AND job_type=%s AND state IN ('queued', 'running')" in norm:
                tid, jtype = int(args[0]), str(args[1])
                found = [
                    r
                    for r in all_jobs
                    if int(r.get("target_id") or 0) == tid
                    and r.get("job_type") == jtype
                    and r.get("state") in ("queued", "running")
                ]
                self._rows = found[:1]
                self.rowcount = len(self._rows)
                return self.rowcount
            jid = int(args[0])
            found = [r for r in all_jobs if int(r["id"]) == jid]
            self._rows = found[:1]
            self.rowcount = len(self._rows)
            return self.rowcount

        # INSERT INTO social_jobs
        if norm.upper().startswith("INSERT INTO `TABLE_SOCIAL_JOBS`"):
            target_id, account_id, job_type, avail_at, idem_key, payload_json, created_at, updated_at = args
            self.conn._record_table_lock("table_social_jobs")
            with self.conn.db._cond:
                jid = self.conn.db._auto_inc["table_social_jobs"]
                self.conn.db._auto_inc["table_social_jobs"] += 1
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._staged[("table_social_jobs", jid)] = {
                    "id": jid,
                    "target_id": target_id,
                    "account_id": account_id,
                    "job_type": job_type,
                    "state": "queued",
                    "available_at": avail_at,
                    "attempt_count": 0,
                    "max_attempts": 4,
                    "lease_until": None,
                    "locked_by": None,
                    "idempotency_key": idem_key,
                    "payload_json": payload_json,
                    "result_json": None,
                    "last_error_code": None,
                    "last_error_message": None,
                    "created_at": created_at,
                    "updated_at": updated_at,
                }
                self.lastrowid = jid
                self.rowcount = 1
                return 1

        # UPDATE on social_jobs
        if norm.upper().startswith("UPDATE `TABLE_SOCIAL_JOBS`"):
            # Webhook cancel poll_status jobs by target_id
            if "WHERE target_id=%s AND job_type='poll_status' AND state='queued'" in norm:
                upd_at, tid = args[0], int(args[1])
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    matched = 0
                    for r in self.conn._all_visible_rows("table_social_jobs"):
                        if (
                            int(r.get("target_id") or 0) == tid
                            and r.get("job_type") == "poll_status"
                            and r.get("state") == "queued"
                        ):
                            jid = int(r["id"])
                            self.conn.db.acquire_row_lock(
                                self.conn.conn_id,
                                "table_social_jobs",
                                jid,
                                self.conn.lock_wait_timeout,
                            )
                            r["state"] = "cancelled"
                            r["lease_until"] = None
                            r["locked_by"] = None
                            r["last_error_code"] = "resolved_by_webhook"
                            r["updated_at"] = upd_at
                            self.conn._staged[("table_social_jobs", jid)] = r
                            matched += 1
                    self.rowcount = matched
                    return matched

            # Claim job UPDATE
            if "`state`='running', `locked_by`=%s, `lease_until`=%s" in norm:
                worker_id, lease_until, ts, jid, ts_q, ts_r = args
                jid = int(jid)
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    row = self.conn._get_visible_row("table_social_jobs", jid)
                    if row is None:
                        return 0
                    claimable = (row.get("state") == "queued" and row.get("available_at") <= ts_q) or (
                        row.get("state") == "running"
                        and row.get("lease_until") is not None
                        and row.get("lease_until") < ts_r
                    )
                    if not claimable:
                        self.rowcount = 0
                        return 0
                    row["state"] = "running"
                    row["locked_by"] = worker_id
                    row["lease_until"] = lease_until
                    row["updated_at"] = ts
                    self.conn._staged[("table_social_jobs", jid)] = row
                    self.rowcount = 1
                    return 1

            # Lease renewal UPDATE (mimics MySQL without CLIENT_FOUND_ROWS: 0 if unchanged!)
            if "WHERE id=%s AND `state`='running' AND `locked_by`=%s" in norm:
                new_lease, ts, jid, worker_id = args
                jid = int(jid)
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    row = self.conn._get_visible_row("table_social_jobs", jid)
                    if (
                        row is None
                        or row.get("state") != "running"
                        or row.get("locked_by") != worker_id
                    ):
                        self.rowcount = 0
                        return 0
                    changed = row.get("lease_until") != new_lease or row.get("updated_at") != ts
                    row["lease_until"] = new_lease
                    row["updated_at"] = ts
                    self.conn._staged[("table_social_jobs", jid)] = row
                    self.rowcount = 1 if changed else 0
                    return self.rowcount

            # Finish succeeded UPDATE
            if "SET `state`='succeeded'" in norm:
                res_json, ts, jid, worker_id = args
                jid = int(jid)
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    row = self.conn._get_visible_row("table_social_jobs", jid)
                    if (
                        row is None
                        or row.get("locked_by") not in (None, worker_id)
                        or row.get("state") == "cancelled"
                    ):
                        self.rowcount = 0
                        return 0
                    row["state"] = "succeeded"
                    row["lease_until"] = None
                    row["locked_by"] = None
                    row["result_json"] = res_json
                    row["last_error_code"] = None
                    row["last_error_message"] = None
                    row["updated_at"] = ts
                    self.conn._staged[("table_social_jobs", jid)] = row
                    self.rowcount = 1
                    return 1

            # Retryable failure UPDATE -> queued
            if "SET `state`='queued', `attempt_count`=%s, `available_at`=%s" in norm:
                attempt, next_av, err_c, err_m, ts, jid, worker_id = args
                jid = int(jid)
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    row = self.conn._get_visible_row("table_social_jobs", jid)
                    if (
                        row is None
                        or row.get("locked_by") not in (None, worker_id)
                        or row.get("state") in ("succeeded", "cancelled")
                    ):
                        self.rowcount = 0
                        return 0
                    row["state"] = "queued"
                    row["attempt_count"] = attempt
                    row["available_at"] = next_av
                    row["lease_until"] = None
                    row["locked_by"] = None
                    row["last_error_code"] = err_c
                    row["last_error_message"] = err_m
                    row["updated_at"] = ts
                    self.conn._staged[("table_social_jobs", jid)] = row
                    self.rowcount = 1
                    return 1

            # Terminal failure UPDATE -> failed / dead_letter
            if "SET `state`=%s, `attempt_count`=%s, `lease_until`=NULL" in norm:
                final_st, attempt, err_c, err_m, ts, jid, worker_id = args
                jid = int(jid)
                self.conn.db.acquire_row_lock(
                    self.conn.conn_id,
                    "table_social_jobs",
                    jid,
                    self.conn.lock_wait_timeout,
                )
                self.conn._record_table_lock("table_social_jobs")
                with self.conn.db._cond:
                    row = self.conn._get_visible_row("table_social_jobs", jid)
                    if (
                        row is None
                        or row.get("locked_by") not in (None, worker_id)
                        or row.get("state") in ("succeeded", "cancelled")
                    ):
                        self.rowcount = 0
                        return 0
                    row["state"] = final_st
                    row["attempt_count"] = attempt
                    row["lease_until"] = None
                    row["locked_by"] = None
                    row["last_error_code"] = err_c
                    row["last_error_message"] = err_m
                    row["updated_at"] = ts
                    self.conn._staged[("table_social_jobs", jid)] = row
                    self.rowcount = 1
                    return 1

        # INSERT audit log
        if norm.upper().startswith("INSERT INTO `TABLE_SOCIAL_AUDIT_LOGS`"):
            with self.conn.db._cond:
                aid = self.conn.db._auto_inc["table_social_audit_logs"]
                self.conn.db._auto_inc["table_social_audit_logs"] += 1
                self.conn._staged[("table_social_audit_logs", aid)] = {"id": aid, "args": args}
                self.lastrowid = aid
                self.rowcount = 1
                return 1

        raise AssertionError(f"Unhandled SQL in simulator: {norm}")


class WorkerReliabilityAndMonitoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.upload_root = Path(self.temp_dir.name) / "upload"
        (self.upload_root / "social").mkdir(parents=True, exist_ok=True)
        self.sample_img = self.upload_root / "social" / "cover16x9.jpg"
        Image.new("RGB", (1280, 720), (30, 120, 210)).save(self.sample_img, format="JPEG", quality=88)

        self.env_patch = patch.dict(
            os.environ,
            {
                "SOCIAL_TOKEN_ENCRYPTION_KEY": "v1:unit-test-encryption-key-with-at-least-32-bytes-entropy!!",
                "SOCIAL_MEDIA_PUBLIC_BASE_URL": "https://media.titkul.test",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.temp_dir.cleanup()

    def _safe_upload_path(self, bucket: str, filename: Any) -> Path | None:
        candidate = (self.upload_root / str(bucket) / str(filename)).resolve()
        if candidate.is_file() and candidate.is_relative_to(self.upload_root.resolve()):
            return candidate
        return None

    def _seed_connected_account(
        self,
        db: InMemoryTransactionalSocialDB,
        *,
        platform: str = "zalo_oa",
        external_id: str = "oa_998877",
        access_token: str = "initial-access-token",
        refresh_token: str | None = "single-use-refresh-token-v1",
        access_expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        acc_ct, ver = encrypt_social_secret(
            access_token,
            aad_context=f"social_account:{platform}:{external_id}:access_token",
        )
        ref_ct = None
        if refresh_token:
            ref_ct, _ = encrypt_social_secret(
                refresh_token,
                aad_context=f"social_account:{platform}:{external_id}:refresh_token",
            )
        now = utc_now()
        row = {
            "id": 1,
            "platform": platform,
            "external_account_id": external_id,
            "display_name": "TITKUL Official",
            "status": "connected",
            "is_active": 1,
            "granted_scopes": json.dumps(["pages_manage_posts", "pages_show_list", "pages_read_engagement"]),
            "capabilities_json": json.dumps({}),
            "access_token_ciphertext": acc_ct,
            "refresh_token_ciphertext": ref_ct,
            "access_token_expires_at": access_expires_at if access_expires_at is not None else (now + timedelta(hours=2)),
            "refresh_token_expires_at": now + timedelta(days=30),
            "token_key_version": ver,
            "created_at": now,
            "updated_at": now,
            "last_checked_at": now,
            "last_error_code": None,
        }
        db.insert_seed("table_social_accounts", row)
        return copy.deepcopy(db.tables["table_social_accounts"][1])

    def _seed_publish_job(self, db: InMemoryTransactionalSocialDB, *, platform: str = "zalo_oa") -> int:
        now = utc_now()
        db.insert_seed(
            "table_social_posts",
            {
                "id": 10,
                "title": "Thông báo mới",
                "body_text": "Nội dung bài viết kiểm thử độ tin cậy worker.",
                "media_json": json.dumps(
                    [{"bucket": "social", "filename": "cover16x9.jpg", "media_kind": "image", "mime_type": "image/jpeg"}]
                ),
                "state": "publishing",
                "scheduled_at": None,
                "deleted_at": None,
                "created_at": now,
                "updated_at": now,
            },
        )
        db.insert_seed(
            "table_social_post_targets",
            {
                "id": 20,
                "post_id": 10,
                "platform": platform,
                "social_account_id": 1,
                "platform_payload_json": json.dumps(
                    {"title": "Thông báo mới", "description": "Tóm tắt bài viết", "body_text": "Nội dung chi tiết"}
                ),
                "state": "queued",
                "external_post_id": None,
                "external_url": None,
                "provider_publish_id": None,
                "published_at": None,
                "last_attempt_at": None,
                "attempt_count": 0,
                "last_error_code": None,
                "last_error_message": None,
                "created_at": now,
                "updated_at": now,
            },
        )
        return db.insert_seed(
            "table_social_jobs",
            {
                "id": 30,
                "target_id": 20,
                "account_id": 1,
                "job_type": "publish",
                "state": "queued",
                "available_at": now - timedelta(seconds=5),
                "attempt_count": 0,
                "max_attempts": 4,
                "lease_until": None,
                "locked_by": None,
                "idempotency_key": "publish:target:20:a:0",
                "payload_json": None,
                "result_json": None,
                "last_error_code": None,
                "last_error_message": None,
                "created_at": now,
                "updated_at": now,
            },
        )

    def _make_worker(
        self,
        db: InMemoryTransactionalSocialDB,
        *,
        worker_id: str,
        lease_seconds: float = 15,
        enable_lease_heartbeat: bool = True,
        lease_heartbeat_interval: float | None = None,
    ) -> SocialWorker:
        worker = SocialWorker(
            connection_factory=db.connection,
            table_name_fn=lambda name: f"table_{name}",
            safe_upload_path_fn=self._safe_upload_path,
            upload_root_fn=lambda: self.upload_root,
            audit_log_fn=lambda *a, **kw: None,
            allowed_media_buckets=frozenset({"social"}),
            worker_id=worker_id,
            lease_seconds=max(15, int(lease_seconds)),
            lease_heartbeat_interval=lease_heartbeat_interval,
            enable_lease_heartbeat=enable_lease_heartbeat,
        )
        if lease_seconds < 15:
            worker.lease_seconds = lease_seconds  # type: ignore[assignment]
        return worker

    # =========================================================================
    # 1. LEASE EXPIRY RACE & BACKGROUND HEARTBEAT GUARD TESTS
    # =========================================================================
    def test_worker_lease_steal_aborts_duplicate_publish_and_preserves_winner_state(self) -> None:
        db = InMemoryTransactionalSocialDB()
        self._seed_connected_account(db)
        self._seed_publish_job(db)

        # Simulate stalled heartbeat on Worker 1 while R2 upload exceeds lease_seconds
        worker1 = self._make_worker(db, worker_id="worker-1", lease_seconds=1.0, enable_lease_heartbeat=False)
        worker2 = self._make_worker(db, worker_id="worker-2", lease_seconds=15.0, enable_lease_heartbeat=True)

        upload_started = threading.Event()
        allow_w1_finish_upload = threading.Event()
        publish_calls: list[str] = []
        publish_lock = threading.Lock()

        class FakeProvider:
            def publish(self, account: SocialAccount, payload: Any, idem_key: str) -> PublishResult:
                with publish_lock:
                    publish_calls.append(idem_key)
                return PublishResult(
                    status="published",
                    external_post_id="zoa_art_1001",
                    external_url="https://oa.zalo.me/art/1001",
                )

        def fake_r2_upload(bucket: str, filename: str, content: bytes, mime: str) -> bool:
            if threading.current_thread().name == "w1-thread":
                upload_started.set()
                allow_w1_finish_upload.wait(timeout=5.0)
            return True

        w1_result: dict[str, Any] = {}
        w2_result: dict[str, Any] = {}

        with (
            patch("social_worker.get_social_provider", return_value=FakeProvider()),
            patch("social_worker.upload_media_to_r2", side_effect=fake_r2_upload),
        ):
            t0 = utc_now()
            claimed_w1 = worker1.claim_next_job(now=t0)
            self.assertIsNotNone(claimed_w1)

            def _run_w1() -> None:
                w1_result.update(worker1.process_claimed_job(claimed_w1, now=t0))

            t_w1 = threading.Thread(target=_run_w1, name="w1-thread")
            t_w1.start()
            self.assertTrue(upload_started.wait(timeout=3.0))

            # Advance simulated clock past Worker 1's 1s lease so Worker 2 steals the expired lease
            t_expired = t0 + timedelta(seconds=3)
            claimed_w2 = worker2.claim_next_job(now=t_expired)
            self.assertIsNotNone(claimed_w2)
            self.assertEqual(claimed_w2["locked_by"], "worker-2")

            # Worker 2 completes publishing while Worker 1 is still finishing upload
            w2_result.update(worker2.process_claimed_job(claimed_w2, now=t_expired))
            allow_w1_finish_upload.set()
            t_w1.join(timeout=5.0)

        self.assertEqual(w2_result.get("state"), "succeeded")
        self.assertEqual(w1_result, {"job_id": 30, "state": "lease_lost_aborted"})
        # Provider publish MUST ONLY BE CALLED ONCE!
        self.assertEqual(len(publish_calls), 1)
        self.assertEqual(db.tables["table_social_jobs"][30]["state"], "succeeded")
        self.assertEqual(db.tables["table_social_post_targets"][20]["state"], "published")
        self.assertEqual(db.tables["table_social_post_targets"][20]["external_post_id"], "zoa_art_1001")

        # Zombie _handle_job_failure guard: delayed Worker 1 failure must NOT clobber succeeded job
        with db.connection() as zombie_conn:
            zombie_fail = worker1._handle_job_failure(
                zombie_conn,
                job_row=claimed_w1,
                target_row=db.tables["table_social_post_targets"][20],
                account_id=1,
                platform="zalo_oa",
                error_code="network_timeout",
                error_message="Delayed zombie failure",
                retryable=False,
                retry_after_seconds=None,
                now=t_expired + timedelta(seconds=5),
            )
        self.assertEqual(zombie_fail.get("state"), "lease_lost_aborted")
        self.assertEqual(db.tables["table_social_jobs"][30]["state"], "succeeded")
        self.assertEqual(db.tables["table_social_post_targets"][20]["state"], "published")

    def test_lease_heartbeat_guard_keeps_renewing_lease_during_slow_upload_preventing_steal(self) -> None:
        db = InMemoryTransactionalSocialDB()
        self._seed_connected_account(db)
        self._seed_publish_job(db)

        # Short 0.24s lease with 0.05s background heartbeat interval
        worker1 = self._make_worker(
            db,
            worker_id="worker-hb-1",
            lease_seconds=0.24,
            enable_lease_heartbeat=True,
            lease_heartbeat_interval=0.05,
        )
        worker2 = self._make_worker(
            db,
            worker_id="worker-hb-2",
            lease_seconds=0.24,
            enable_lease_heartbeat=True,
        )

        publish_count = 0

        class FakeProvider:
            def publish(self, account: SocialAccount, payload: Any, idem_key: str) -> PublishResult:
                nonlocal publish_count
                publish_count += 1
                return PublishResult(
                    status="published",
                    external_post_id="zoa_art_2002",
                    external_url="https://oa.zalo.me/art/2002",
                )

        upload_entered = threading.Event()

        def slow_r2_upload(bucket: str, filename: str, content: bytes, mime: str) -> bool:
            upload_entered.set()
            # Exceeds 0.24s lease more than 2x while heartbeat thread renews in background!
            time.sleep(0.55)
            return True

        # Use high-resolution wall timestamps for sub-second lease test
        high_res_now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)
        steal_attempts: list[Any] = []
        w1_outcome: dict[str, Any] = {}

        with (
            patch("social_worker.utc_now", side_effect=high_res_now),
            patch("social_worker.get_social_provider", return_value=FakeProvider()),
            patch("social_worker.upload_media_to_r2", side_effect=slow_r2_upload),
        ):
            claimed = worker1.claim_next_job()
            self.assertIsNotNone(claimed)

            def _run_w1() -> None:
                w1_outcome.update(worker1.process_claimed_job(claimed))

            t_w1 = threading.Thread(target=_run_w1)
            t_w1.start()
            self.assertTrue(upload_entered.wait(timeout=2.0))

            # Worker 2 tries to steal after original 0.24s lease would have expired
            time.sleep(0.30)
            steal_attempts.append(worker2.claim_next_job())
            time.sleep(0.15)
            steal_attempts.append(worker2.claim_next_job())

            t_w1.join(timeout=5.0)

        self.assertEqual(steal_attempts, [None, None], "Worker 2 must NOT steal an actively heartbeated lease")
        self.assertEqual(w1_outcome.get("state"), "succeeded")
        self.assertEqual(publish_count, 1)
        self.assertEqual(db.tables["table_social_post_targets"][20]["state"], "published")

    # =========================================================================
    # 2. 10-THREAD ZALO OA SINGLE-USE REFRESH TOKEN RACE & 1205 TIMEOUT TESTS
    # =========================================================================
    def test_ten_concurrent_threads_refresh_single_use_zalo_token_only_once(self) -> None:
        db = InMemoryTransactionalSocialDB()
        now = utc_now()
        initial_row = self._seed_connected_account(
            db,
            platform="zalo_oa",
            external_id="oa_single_use",
            access_token="expired-zalo-access",
            refresh_token="zalo-single-use-refresh-1",
            access_expires_at=now - timedelta(seconds=30),
        )
        worker = self._make_worker(db, worker_id="worker-tok")

        used_refresh_tokens: set[str] = set()
        refresh_lock = threading.Lock()
        refresh_calls = 0

        class StrictSingleUseZaloProvider:
            def refresh_token(self, account: SocialAccount) -> TokenResult:
                nonlocal refresh_calls
                rt = account.refresh_token.get_secret_value() if account.refresh_token else ""
                with refresh_lock:
                    if rt in used_refresh_tokens:
                        raise AssertionError(f"Single-use Zalo OA refresh token {rt} was burned more than once!")
                    used_refresh_tokens.add(rt)
                    refresh_calls += 1
                # Hold FOR UPDATE row lock across realistic OAuth HTTP latency
                time.sleep(0.08)
                return TokenResult(
                    access_token=SecretStr("fresh-zalo-access-v2"),
                    refresh_token=SecretStr("zalo-single-use-refresh-2"),
                    access_token_expires_at=now + timedelta(hours=25),
                    refresh_token_expires_at=now + timedelta(days=90),
                )

        barrier = threading.Barrier(10)
        results: list[str] = []
        errors: list[BaseException] = []
        seen_timeouts: list[int] = []
        res_lock = threading.Lock()

        def _worker_thread() -> None:
            try:
                with db.connection() as conn:
                    barrier.wait(timeout=5.0)
                    acc = worker._prepare_account_with_valid_token(conn, copy.deepcopy(initial_row), now=now)
                    with res_lock:
                        results.append(acc.access_token.get_secret_value())
                        seen_timeouts.extend(conn.session_timeout_history)
            except BaseException as exc:
                with res_lock:
                    errors.append(exc)

        with patch("social_worker.get_social_provider", return_value=StrictSingleUseZaloProvider()):
            threads = [threading.Thread(target=_worker_thread) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=10.0)

        self.assertEqual(errors, [])
        self.assertEqual(refresh_calls, 1, "Single-use refresh token MUST be refreshed exactly once across 10 threads")
        self.assertEqual(results, ["fresh-zalo-access-v2"] * 10)
        self.assertTrue(all(t == 18 for t in seen_timeouts) and len(seen_timeouts) >= 10)

    def test_lock_wait_timeout_1205_raises_retryable_in_progress_never_unlocked_refresh(self) -> None:
        db = InMemoryTransactionalSocialDB()
        now = utc_now()
        initial_row = self._seed_connected_account(
            db,
            platform="zalo_oa",
            external_id="oa_slow_net",
            access_token="expired-zalo-access",
            refresh_token="zalo-single-use-rt",
            access_expires_at=now - timedelta(seconds=20),
        )
        worker = self._make_worker(db, worker_id="worker-timeout")

        unlocked_refresh_calls = 0

        classForbiddenProvider: Any

        class ForbiddenRefreshProvider:
            def refresh_token(self, account: SocialAccount) -> TokenResult:
                nonlocal unlocked_refresh_calls
                unlocked_refresh_calls += 1
                raise AssertionError("Must NEVER call provider.refresh_token unlocked after 1205 timeout!")

        # Hold the account row lock on another connection to trigger MySQL 1205 on waiting threads
        with (
            patch("social_worker.get_social_provider", return_value=ForbiddenRefreshProvider()),
            db.connection() as holder_conn,
        ):
            with holder_conn.cursor() as hcur:
                hcur.execute("SELECT * FROM `table_social_accounts` WHERE id=%s LIMIT 1 FOR UPDATE", (1,))

            # Force fast 0.05s lock wait timeout on waiting connection while still verifying SQL sets 18s
            orig_acquire = db.acquire_row_lock

            def fast_timeout_acquire(conn_id: int, table: str, row_id: int, timeout_sec: float) -> None:
                eff = 0.05 if conn_id != holder_conn.conn_id else timeout_sec
                return orig_acquire(conn_id, table, row_id, eff)

            with patch.object(db, "acquire_row_lock", side_effect=fast_timeout_acquire):
                with db.connection() as waiter_conn:
                    with self.assertRaises(SocialAPIError) as ctx:
                        worker._prepare_account_with_valid_token(waiter_conn, initial_row, now=now)
                    self.assertEqual(waiter_conn.session_timeout_history, [18])
                    self.assertGreaterEqual(waiter_conn.rollbacks, 1)

        self.assertEqual(unlocked_refresh_calls, 0)
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertEqual(ctx.exception.code, "token_refresh_in_progress")
        self.assertTrue(ctx.exception.retryable)

    # =========================================================================
    # 3. MYSQL 1213 DEADLOCK RETRY & PARENT-TO-CHILD LOCK ORDERING TESTS
    # =========================================================================
    def test_deadlock_1213_rolls_back_and_succeeds_on_retry_with_parent_first_lock_order(self) -> None:
        # Direct unit test of run_db_tx_with_deadlock_retry(fn, max_attempts=3)
        fake_conn = MagicMock()
        attempts = 0

        def flaky_tx() -> str:
            nonlocal attempts
            attempts += 1
            fake_conn.cursor()
            if attempts < 3:
                raise pymysql.err.OperationalError(1213, "Deadlock found when trying to get lock")
            fake_conn.commit()
            return "committed_ok"

        outcome = run_db_tx_with_deadlock_retry(flaky_tx, max_attempts=3)
        self.assertEqual(outcome, "committed_ok")
        self.assertEqual(attempts, 3)
        self.assertEqual(fake_conn.rollback.call_count, 2)
        self.assertEqual(fake_conn.commit.call_count, 1)

        # End-to-end worker completion with injected 1213 deadlock + lock-order verification
        db = InMemoryTransactionalSocialDB()
        self._seed_connected_account(db, platform="facebook_page")
        self._seed_publish_job(db, platform="facebook_page")
        worker = self._make_worker(db, worker_id="worker-dl")

        class FakeFBProvider:
            def publish(self, account: SocialAccount, payload: Any, idem_key: str) -> PublishResult:
                # Inject 2 InnoDB 1213 deadlocks on the upcoming completion transaction!
                db.deadlock_budget = 2
                return PublishResult(
                    status="published",
                    external_post_id="fb_post_777",
                    external_url="https://facebook.com/777",
                )

        with (
            patch("social_worker.get_social_provider", return_value=FakeFBProvider()),
            patch("social_worker.upload_media_to_r2", return_value=True),
        ):
            res = worker.run_once(max_jobs=1)

        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["state"], "succeeded")
        self.assertEqual(db.deadlock_budget, 0)
        self.assertEqual(db.tables["table_social_post_targets"][20]["state"], "published")
        self.assertEqual(db.tables["table_social_posts"][10]["state"], "published")

        # Verify multi-table transactions locked parent social_posts BEFORE child targets/jobs
        multi_locks = [seq for seq in db.lock_order_history if "table_social_post_targets" in seq]
        self.assertTrue(len(multi_locks) >= 2)
        for seq in multi_locks:
            self.assertEqual(
                seq[0],
                "table_social_posts",
                f"Expected parent table_social_posts locked first, got {seq}",
            )
            if "table_social_jobs" in seq:
                self.assertLess(
                    seq.index("table_social_post_targets"),
                    seq.index("table_social_jobs"),
                    f"Expected social_post_targets before social_jobs, got {seq}",
                )

    # =========================================================================
    # 4. R2 S3 CLIENT POOLING & R2 + SOCIAL AI CONCURRENCY ISOLATION TESTS
    # =========================================================================
    def test_r2_s3_client_pooling_and_upload_semaphore_cap(self) -> None:
        clear_s3_client_cache()
        cfg1 = R2StorageConfig(
            endpoint_url="https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com",
            bucket_name="titkul-social-media",
            access_key_id="acc-key-1",
            secret_access_key="secret-key-1",
            public_base_url="",
        )
        cfg2 = R2StorageConfig(
            endpoint_url="https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com",
            bucket_name="titkul-social-media",
            access_key_id="acc-key-1",
            secret_access_key="rotated-secret-key-2",
            public_base_url="",
        )

        created_clients: list[MagicMock] = []

        def fake_boto_client(service_name: str, **kwargs: Any) -> MagicMock:
            self.assertEqual(service_name, "s3")
            botocore_cfg = kwargs["config"]
            self.assertEqual(botocore_cfg.max_pool_connections, 16)
            self.assertEqual(botocore_cfg.connect_timeout, 4)
            self.assertEqual(botocore_cfg.read_timeout, 15)
            client = MagicMock()
            client.head_object.return_value = {}
            client.generate_presigned_url.return_value = (
                "https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com/presigned"
            )
            created_clients.append(client)
            return client

        with patch("boto3.client", side_effect=fake_boto_client) as mock_boto:
            for i in range(6):
                self.assertTrue(upload_media_to_r2("social", f"img-{i}.jpg", b"abc", "image/jpeg", config=cfg1))
                url = build_r2_public_media_url("social", f"img-{i}.jpg", cfg1)
                self.assertTrue(url.startswith("https://"))
            self.assertEqual(mock_boto.call_count, 1, "S3 client must be cached and reused for identical config")

            self.assertTrue(upload_media_to_r2("social", "img-rot.jpg", b"abc", "image/jpeg", config=cfg2))
            self.assertEqual(mock_boto.call_count, 2, "Rotated secret key must get its own cached S3 client")

        clear_s3_client_cache()

        # Bounded semaphore cap test: 2 slots active -> 3rd upload times out with "R2 upload queue busy"
        slots_full = threading.Barrier(2)
        release_uploads = threading.Event()

        class SlowR2Client:
            def head_object(self, **kwargs: Any) -> dict[str, Any]:
                slots_full.wait(timeout=3.0)
                release_uploads.wait(timeout=3.0)
                return {}

        with (
            patch.object(social_media_storage, "R2_UPLOAD_SEMAPHORE", threading.BoundedSemaphore(2)),
            patch.object(social_media_storage, "R2_UPLOAD_ACQUIRE_TIMEOUT_SECONDS", 0.08),
        ):
            bg_threads = [
                threading.Thread(
                    target=lambda idx=i: upload_media_to_r2(
                        "social",
                        f"slow-{idx}.jpg",
                        b"abc",
                        "image/jpeg",
                        config=cfg1,
                        client_factory=lambda _c: SlowR2Client(),
                    )
                )
                for i in range(2)
            ]
            for t in bg_threads:
                t.start()
            # Give the 2 threads a moment to reach the barrier inside head_object
            time.sleep(0.05)

            with self.assertRaises(R2StorageUploadError) as busy_ctx:
                upload_media_to_r2(
                    "social",
                    "overflow.jpg",
                    b"abc",
                    "image/jpeg",
                    config=cfg1,
                    client_factory=lambda _c: SlowR2Client(),
                )
            self.assertIn("R2 upload queue busy", str(busy_ctx.exception))

            release_uploads.set()
            for t in bg_threads:
                t.join(timeout=3.0)

    def test_social_ai_dedicated_executor_and_429_concurrency_cap_without_starving_fastapi(self) -> None:
        db = InMemoryTransactionalSocialDB()
        now = utc_now()
        db.insert_seed(
            "table_social_posts",
            {
                "id": 1,
                "title": "Chủ đề AI",
                "body_text": "Nội dung bài gốc kiểm thử AI pool.",
                "media_json": "[]",
                "state": "draft",
                "scheduled_at": None,
                "deleted_at": None,
                "created_at": now,
                "updated_at": now,
            },
        )

        app = FastAPI()
        register_social_exception_handlers(app)
        app.include_router(
            create_social_publishing_router(
                get_current_user=lambda: {"id": 1, "username": "admin"},
                connection_factory=db.connection,
                table_name_fn=lambda name: f"table_{name}",
                safe_upload_path_fn=self._safe_upload_path,
                upload_root_fn=lambda: self.upload_root,
            )
        )

        # Normal synchronous FastAPI endpoint using FastAPI's default main threadpool
        @app.get("/api/ping")
        def ping_sync() -> dict[str, str]:
            return {"pong": threading.current_thread().name}

        ai_thread_names: list[str] = []
        ai_lock = threading.Lock()

        def slow_generate_text(prompt: str) -> str:
            with ai_lock:
                ai_thread_names.append(threading.current_thread().name)
            time.sleep(0.35)
            return json.dumps(
                {"platforms": {"facebook_page": {"caption": "Nội dung AI gợi ý", "hashtags": ["#titkul"]}}}
            )

        async def _run_concurrent_burst() -> tuple[list[httpx.Response], float]:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                ai_tasks = [
                    asyncio.create_task(
                        client.post(
                            "/api/admin/social/posts/1/generate-copy",
                            json={"topic": "Kiểm thử chịu tải AI", "language": "vi", "platforms": ["facebook_page"]},
                        )
                    )
                    for _ in range(8)
                ]
                await asyncio.sleep(0.04)
                t_ping0 = time.perf_counter()
                ping_resp = await client.get("/api/ping")
                ping_ms = (time.perf_counter() - t_ping0) * 1000.0
                self.assertEqual(ping_resp.status_code, 200)
                responses = await asyncio.gather(*ai_tasks)
                return list(responses), ping_ms

        with (
            patch.object(social_publishing, "SOCIAL_AI_SEMAPHORE", threading.BoundedSemaphore(2)),
            patch.object(social_publishing, "SOCIAL_AI_ACQUIRE_TIMEOUT_SECONDS", 0.08),
            patch.object(social_ai, "get_ai_settings", return_value={"provider": "openai", "model": "gpt-4o-mini", "api_key": "sk-test-dummy"}),
            patch.object(social_ai, "generate_text", side_effect=slow_generate_text),
        ):
            responses, ping_latency_ms = asyncio.run(_run_concurrent_burst())

        ok_resps = [r for r in responses if r.status_code == 200]
        limited_resps = [r for r in responses if r.status_code == 429]
        self.assertEqual(len(ok_resps), 2)
        self.assertEqual(len(limited_resps), 6)
        for r429 in limited_resps:
            body = r429.json()
            self.assertEqual(body["code"], "ai_concurrency_limit")
            self.assertTrue(body["retryable"])
        self.assertTrue(all(name.startswith("social-ai") for name in ai_thread_names))
        self.assertLess(ping_latency_ms, 150.0, "Main FastAPI threadpool must remain responsive during AI burst")

    # =========================================================================
    # 5. WORKER HEARTBEAT WRITER & /api/admin/social/health MONITORING TESTS
    # =========================================================================
    def test_worker_heartbeat_writer_and_health_endpoint_alerting(self) -> None:
        db = InMemoryTransactionalSocialDB()
        hb_path = Path(self.temp_dir.name) / "runtime" / "social-worker-heartbeat.json"

        app = FastAPI()
        register_social_exception_handlers(app)
        app.include_router(
            create_social_publishing_router(
                get_current_user=lambda: {"id": 1, "username": "admin"},
                connection_factory=db.connection,
                table_name_fn=lambda name: f"table_{name}",
                safe_upload_path_fn=self._safe_upload_path,
                upload_root_fn=lambda: self.upload_root,
            )
        )

        async def _fetch_health() -> dict[str, Any]:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                resp = await client.get("/api/admin/social/health")
                self.assertEqual(resp.status_code, 200)
                return resp.json()

        worker = self._make_worker(db, worker_id="worker-health-01", lease_seconds=90)

        with patch.dict(os.environ, {"SOCIAL_WORKER_HEARTBEAT_PATH": str(hb_path)}):
            # Case 1: Missing heartbeat file, empty queue -> offline warning
            h_missing = asyncio.run(_fetch_health())
            self.assertEqual(h_missing["worker"]["status"], "offline")
            self.assertEqual(h_missing["status"], "degraded")
            self.assertIn("worker_offline", [a["code"] for a in h_missing["alerts"]])

            # Case 2: Worker writes active heartbeat -> 0o600 file, healthy & 0 alerts
            worker.write_heartbeat(status="running", interval_seconds=5.0)
            self.assertTrue(hb_path.is_file())
            self.assertEqual(stat.S_IMODE(hb_path.stat().st_mode), 0o600)
            hb_data = read_worker_heartbeat(hb_path)
            assert hb_data is not None
            for required_key in (
                "status",
                "worker_id",
                "pid",
                "started_at",
                "last_heartbeat_at",
                "last_heartbeat_epoch",
                "interval_seconds",
                "lease_seconds",
                "jobs_processed_total",
                "jobs_failed_total",
            ):
                self.assertIn(required_key, hb_data)

            h_online = asyncio.run(_fetch_health())
            self.assertEqual(h_online["status"], "healthy")
            self.assertEqual(h_online["worker"]["status"], "online")
            self.assertEqual(h_online["alerts"], [])

            # Case 3: Stale heartbeat (> max(35, interval * 4)) + overdue queued + expired lease + dead_letter
            now = utc_now()
            db.insert_seed(
                "table_social_jobs",
                {
                    "id": 101,
                    "target_id": 1,
                    "account_id": 1,
                    "job_type": "publish",
                    "state": "queued",
                    "available_at": now - timedelta(seconds=180),
                    "lease_until": None,
                    "updated_at": now - timedelta(seconds=180),
                },
            )
            db.insert_seed(
                "table_social_jobs",
                {
                    "id": 102,
                    "target_id": 2,
                    "account_id": 1,
                    "job_type": "publish",
                    "state": "running",
                    "available_at": now - timedelta(seconds=200),
                    "lease_until": now - timedelta(seconds=30),
                    "updated_at": now - timedelta(seconds=120),
                },
            )
            db.insert_seed(
                "table_social_jobs",
                {
                    "id": 103,
                    "target_id": 3,
                    "account_id": 1,
                    "job_type": "publish",
                    "state": "dead_letter",
                    "available_at": now - timedelta(minutes=10),
                    "lease_until": None,
                    "updated_at": now - timedelta(minutes=5),
                },
            )
            worker.write_heartbeat(
                status="running",
                interval_seconds=5.0,
                now=now - timedelta(seconds=75),
                now_epoch=time.time() - 75.0,
            )
            h_stale = asyncio.run(_fetch_health())
            self.assertEqual(h_stale["status"], "critical")
            self.assertEqual(h_stale["worker"]["status"], "stale")
            self.assertEqual(h_stale["queue"]["queued_total"], 1)
            self.assertEqual(h_stale["queue"]["queued_overdue"], 1)
            self.assertEqual(h_stale["queue"]["running_lease_expired"], 1)
            self.assertEqual(h_stale["queue"]["dead_letter_total"], 1)
            self.assertEqual(h_stale["queue"]["failed_24h"], 1)
            alert_codes = {a["code"] for a in h_stale["alerts"]}
            self.assertTrue(
                {"worker_heartbeat_stale", "queue_overdue_jobs", "running_lease_expired", "dead_letter_jobs"}.issubset(
                    alert_codes
                )
            )

            # Case 4: Graceful worker shutdown with queued jobs -> critical worker_offline_with_queued_jobs
            worker.write_heartbeat(status="stopped", interval_seconds=5.0)
            h_stopped = asyncio.run(_fetch_health())
            self.assertEqual(h_stopped["status"], "critical")
            self.assertEqual(h_stopped["worker"]["status"], "offline")
            self.assertIn("worker_offline_with_queued_jobs", {a["code"] for a in h_stopped["alerts"]})


if __name__ == "__main__":
    unittest.main()
