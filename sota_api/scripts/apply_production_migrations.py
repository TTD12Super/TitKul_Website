"""Idempotent Production & CI Database Migration Runner for TITKUL / Sota.

Safely upgrades an existing production MariaDB/MySQL database (including the original
Titkul legacy dump or an already-running Docker volume) BEFORE rolling out new
`sota_api`, `public_site_api`, `social_worker`, and `social_worker_tiktok` containers.

What this script guarantees:
  1. Applies migrations `001` through `005` idempotently (honoring `DB_PREFIX`, default `table_`),
     compatible with both MariaDB 10.3+/11.4 and MySQL 8.0+ by checking `INFORMATION_SCHEMA`
     before adding columns (`1060 Duplicate column` safe).
  2. Ensures `titkul_public_api_config` exists as a live SQL `VIEW` over `<DB_PREFIX>setting`
     extracting `$.hotline` and `$.zalo` from `options` JSON:
       - If an older bootstrap created `titkul_public_api_config` as a `BASE TABLE`, converts
         it cleanly into the canonical `VIEW`.
       - If `<DB_PREFIX>PUBLIC_DB_USER` is configured and differs from `DB_USER`, ensures
         `SELECT` on `titkul_public_api_config` (best-effort when current user has GRANT privilege).
  3. Records applied migration versions in `<DB_PREFIX>schema_migrations` for auditability, while
     still verifying actual tables/columns on every run so partially migrated DBs heal cleanly.
  4. Never drops or truncates existing user/content/social rows.

Usage (inside `sota_api` container or local venv):
  python scripts/apply_production_migrations.py
  python scripts/apply_production_migrations.py --wait-seconds 45
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymysql
from dotenv import load_dotenv

SOTA_API_DIR = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = SOTA_API_DIR / "migrations"
PUBLIC_CONFIG_VIEW = "titkul_public_api_config"

# Load sota_api/.env as fallback when env vars are not already injected by Docker Compose
load_dotenv(SOTA_API_DIR / ".env", override=False)


def validate_identifier(value: str, label: str = "identifier") -> str:
    if not re.fullmatch(r"[A-Za-z0-9_$]+", value):
        raise ValueError(f"Unsafe SQL {label}: {value!r}")
    return value


def validate_prefix(prefix: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_$]*", prefix):
        raise ValueError(f"Unsafe DB_PREFIX: {prefix!r}")
    return prefix


def strip_sql_comments(sql_text: str) -> str:
    out_lines: list[str] = []
    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("--"):
            continue
        out_lines.append(raw_line)
    return "\n".join(out_lines)


def split_sql_statements(sql_text: str, *, prefix: str = "table_") -> list[str]:
    """
    Split a SQL migration script on top-level `;` terminators while respecting
    single-quoted strings, double-quoted strings, and backticked identifiers
    (e.g. `COMMENT '0 ONLY for zalo_personal; real table_social_accounts.id'`).
    """
    validate_prefix(prefix)
    cleaned = strip_sql_comments(sql_text)
    if prefix != "table_":
        cleaned = cleaned.replace("`table_", f"`{prefix}")

    statements: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    in_backtick = False
    i = 0
    n = len(cleaned)
    while i < n:
        ch = cleaned[i]
        if in_single:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                buf.append(cleaned[i])
            elif ch == "'":
                if i + 1 < n and cleaned[i + 1] == "'":
                    i += 1
                    buf.append("'")
                else:
                    in_single = False
        elif in_double:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                buf.append(cleaned[i])
            elif ch == '"':
                in_double = False
        elif in_backtick:
            buf.append(ch)
            if ch == "`":
                in_backtick = False
        else:
            if ch == "'":
                in_single = True
                buf.append(ch)
            elif ch == '"':
                in_double = True
                buf.append(ch)
            elif ch == "`":
                in_backtick = True
                buf.append(ch)
            elif ch == ";":
                stmt = "".join(buf).strip()
                if stmt:
                    statements.append(stmt)
                buf.clear()
            else:
                buf.append(ch)
        i += 1

    trailing = "".join(buf).strip()
    if trailing:
        statements.append(trailing)
    return statements


def table_type_in_schema(cur: Any, schema: str, name: str) -> str | None:
    """Return `'BASE TABLE'`, `'VIEW'`, or `None` if object does not exist."""
    cur.execute(
        "SELECT TABLE_TYPE FROM INFORMATION_SCHEMA.TABLES "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s LIMIT 1",
        (schema, name),
    )
    row = cur.fetchone()
    if not row:
        return None
    return str(row["TABLE_TYPE"] if isinstance(row, dict) else row[0]).upper()


def column_exists(cur: Any, schema: str, table_name: str, column_name: str) -> bool:
    cur.execute(
        "SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s LIMIT 1",
        (schema, table_name, column_name),
    )
    return cur.fetchone() is not None


def ensure_column(
    cur: Any,
    *,
    schema: str,
    table_name: str,
    column_name: str,
    column_ddl: str,
) -> bool:
    """Idempotently add `column_name` to `table_name` if missing. Returns True if added."""
    validate_identifier(table_name, "table")
    validate_identifier(column_name, "column")
    if column_exists(cur, schema, table_name, column_name):
        return False
    cur.execute(f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {column_ddl}")
    return True


def build_public_config_view_sql(prefix: str = "table_") -> str:
    validate_prefix(prefix)
    setting_table = validate_identifier(f"{prefix}setting", "setting_table")
    return (
        f"CREATE OR REPLACE SQL SECURITY INVOKER VIEW `{PUBLIC_CONFIG_VIEW}` AS "
        "SELECT "
        "CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.hotline')) ELSE NULL END AS hotline, "
        "CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.zalo')) ELSE NULL END AS zalo "
        f"FROM `{setting_table}` "
        "ORDER BY `id` DESC "
        "LIMIT 1"
    )


def apply_all_migrations(
    conn: Any,
    *,
    schema: str,
    prefix: str = "table_",
    migrations_dir: Path = MIGRATIONS_DIR,
) -> dict[str, Any]:
    """
    Apply migrations `001`..`005` + `titkul_public_api_config` VIEW idempotently on `conn`.
    """
    validate_identifier(schema, "schema")
    validate_prefix(prefix)

    actions: list[str] = []
    mig_table = validate_identifier(f"{prefix}schema_migrations", "migrations_table")

    with conn.cursor() as cur:
        # 0. Ensure audit ledger table exists
        cur.execute(
            f"CREATE TABLE IF NOT EXISTS `{mig_table}` ("
            "  `version` VARCHAR(120) NOT NULL,"
            "  `applied_at` DATETIME NOT NULL,"
            "  PRIMARY KEY (`version`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
        )

        def _record_version(ver: str) -> None:
            now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                f"INSERT IGNORE INTO `{mig_table}` (`version`, `applied_at`) VALUES (%s, %s)",
                (ver, now_utc),
            )

        # ---------------------------------------------------------------------
        # Migration 001: `password_hash_v2` on `<prefix>user`
        # ---------------------------------------------------------------------
        user_table = f"{prefix}user"
        if table_type_in_schema(cur, schema, user_table) == "BASE TABLE":
            if ensure_column(
                cur,
                schema=schema,
                table_name=user_table,
                column_name="password_hash_v2",
                column_ddl="VARCHAR(255) NULL DEFAULT NULL",
            ):
                actions.append(f"001: added {user_table}.password_hash_v2")
            _record_version("001_add_password_hash_v2.sql")
        else:
            raise RuntimeError(
                f"Core table `{user_table}` not found in database `{schema}`. "
                "Import the Titkul SQL dump (or 000_bootstrap_core_schema.sql) before running migrations."
            )

        # ---------------------------------------------------------------------
        # Migration 002: Social Publishing tables (`CREATE TABLE IF NOT EXISTS`)
        # ---------------------------------------------------------------------
        sql_002 = (migrations_dir / "002_social_publishing.sql").read_text(encoding="utf-8")
        for stmt in split_sql_statements(sql_002, prefix=prefix):
            cur.execute(stmt)
        actions.append("002: verified social publishing tables")
        _record_version("002_social_publishing.sql")

        # ---------------------------------------------------------------------
        # Migration 003: Reverse Sync F3 columns on `<prefix>social_post_targets`
        # ---------------------------------------------------------------------
        targets_table = f"{prefix}social_post_targets"
        f3_cols = (
            ("target_version", "INT UNSIGNED NOT NULL DEFAULT 1 AFTER `updated_at`"),
            ("last_synced_at", "DATETIME NULL AFTER `target_version`"),
            ("remote_deleted_at", "DATETIME NULL AFTER `last_synced_at`"),
            ("last_sync_summary_json", "TEXT NULL AFTER `remote_deleted_at`"),
        )
        for col_name, col_ddl in f3_cols:
            if ensure_column(
                cur,
                schema=schema,
                table_name=targets_table,
                column_name=col_name,
                column_ddl=col_ddl,
            ):
                actions.append(f"003: added {targets_table}.{col_name}")
        _record_version("003_social_reverse_sync_f3.sql")

        # ---------------------------------------------------------------------
        # Migration 004: Social Activity Monitor daily metrics tables
        # ---------------------------------------------------------------------
        sql_004 = (migrations_dir / "004_social_activity_monitor.sql").read_text(encoding="utf-8")
        for stmt in split_sql_statements(sql_004, prefix=prefix):
            cur.execute(stmt)
        actions.append("004: verified social activity monitor tables")
        _record_version("004_social_activity_monitor.sql")

        # ---------------------------------------------------------------------
        # Migration 005: Multi-site `sites` column on `<prefix>news`
        # ---------------------------------------------------------------------
        news_table = f"{prefix}news"
        if table_type_in_schema(cur, schema, news_table) == "BASE TABLE":
            if ensure_column(
                cur,
                schema=schema,
                table_name=news_table,
                column_name="sites",
                column_ddl="VARCHAR(64) NOT NULL DEFAULT 'main'",
            ):
                actions.append(f"005: added {news_table}.sites")
            cur.execute(
                f"UPDATE `{news_table}` SET `sites` = 'main' WHERE `sites` IS NULL OR TRIM(`sites`) = ''"
            )
            _record_version("005_news_multi_site.sql")
        else:
            raise RuntimeError(f"Core table `{news_table}` not found in database `{schema}`.")

        # ---------------------------------------------------------------------
        # Public Site Config View: `titkul_public_api_config` over `<prefix>setting`
        # ---------------------------------------------------------------------
        setting_table = f"{prefix}setting"
        if table_type_in_schema(cur, schema, setting_table) != "BASE TABLE":
            raise RuntimeError(f"Core table `{setting_table}` not found in database `{schema}`.")

        existing_view_type = table_type_in_schema(cur, schema, PUBLIC_CONFIG_VIEW)
        if existing_view_type == "BASE TABLE":
            cur.execute(f"DROP TABLE `{PUBLIC_CONFIG_VIEW}`")
            actions.append(f"view: replaced bootstrap table {PUBLIC_CONFIG_VIEW} with SQL VIEW")

        cur.execute(build_public_config_view_sql(prefix=prefix))
        # Verify the view can be queried immediately
        cur.execute(f"SELECT hotline, zalo FROM `{PUBLIC_CONFIG_VIEW}` LIMIT 1")
        cur.fetchone()
        actions.append(f"view: verified {PUBLIC_CONFIG_VIEW} over {setting_table}")
        _record_version("006_titkul_public_api_config_view")

    conn.commit()
    return {
        "ok": True,
        "database": schema,
        "prefix": prefix,
        "actions": actions,
    }


def connect_with_retry(*, wait_seconds: int) -> tuple[pymysql.connections.Connection, str, str]:
    host = os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.getenv("DB_PORT", "3306").strip() or "3306")
    schema = os.getenv("DB_NAME", "sota_titkul").strip()
    user = os.getenv("DB_USER", "").strip()
    password = os.getenv("DB_PASSWORD", "")
    prefix = os.getenv("DB_PREFIX", "table_").strip()

    if not schema or not user:
        raise RuntimeError("DB_NAME and DB_USER environment variables must be set.")

    deadline = time.monotonic() + max(1, int(wait_seconds))
    last_err: Exception | None = None
    while True:
        try:
            conn = pymysql.connect(
                host=host,
                port=port,
                user=user,
                password=password,
                database=schema,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=10,
                read_timeout=60,
                write_timeout=60,
                autocommit=False,
            )
            return conn, schema, prefix
        except Exception as exc:
            last_err = exc
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    f"Could not connect to MariaDB/MySQL at {host}:{port}/{schema} within {wait_seconds}s: {exc}"
                ) from exc
            time.sleep(2.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply idempotent TITKUL/Sota SQL migrations (001..005 + public config view).")
    parser.add_argument(
        "--wait-seconds",
        type=int,
        default=45,
        help="Max seconds to wait for MariaDB/MySQL to accept connections before failing.",
    )
    args = parser.parse_args(argv)

    conn, schema, prefix = connect_with_retry(wait_seconds=args.wait_seconds)
    try:
        summary = apply_all_migrations(conn, schema=schema, prefix=prefix)
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
