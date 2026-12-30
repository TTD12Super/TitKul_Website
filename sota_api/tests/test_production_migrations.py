from __future__ import annotations

import re
import unittest
from typing import Any

from scripts.apply_production_migrations import (
    MIGRATIONS_DIR,
    PUBLIC_CONFIG_VIEW,
    apply_all_migrations,
    build_public_config_view_sql,
    split_sql_statements,
)


class _SimulatedLegacyTitkulDB:
    """
    Simulates an existing production MariaDB database loaded from the original Titkul dump:
      - `table_user` ALREADY has `password_hash_v2` (from 001), so an unguarded `ADD COLUMN`
        would blow up with `1060 Duplicate column name`!
      - `table_news` does NOT yet have `sites` (005).
      - `table_setting` exists with JSON `options` containing `hotline` and `zalo`.
      - None of `002`..`004` social tables exist yet.
      - `titkul_public_api_config` either does NOT exist or was created as a legacy `BASE TABLE`.
    """

    def __init__(self, *, prefix: str = "table_", precreate_config_as_table: bool = False) -> None:
        self.prefix = prefix
        self.tables: dict[str, str] = {
            f"{prefix}user": "BASE TABLE",
            f"{prefix}news": "BASE TABLE",
            f"{prefix}setting": "BASE TABLE",
        }
        if precreate_config_as_table:
            self.tables[PUBLIC_CONFIG_VIEW] = "BASE TABLE"
        self.columns: dict[str, set[str]] = {
            f"{prefix}user": {"id", "username", "password", "password_hash_v2"},
            f"{prefix}news": {"id", "tenvi", "tenkhongdauvi", "type"},
            f"{prefix}setting": {"id", "options", "tenvi"},
        }
        self.migrations_recorded: set[str] = set()
        self.executed_sql: list[str] = []
        self.commits = 0

    def cursor(self) -> "_SimulatedMigrationCursor":
        return _SimulatedMigrationCursor(self)

    def commit(self) -> None:
        self.commits += 1


class _SimulatedMigrationCursor:
    _CREATE_TABLE_RE = re.compile(r"^CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+`([^`]+)`", re.IGNORECASE)
    _ADD_COLUMN_RE = re.compile(r"^ALTER\s+TABLE\s+`([^`]+)`\s+ADD\s+COLUMN\s+`([^`]+)`", re.IGNORECASE)
    _DROP_TABLE_RE = re.compile(r"^DROP\s+TABLE\s+`([^`]+)`", re.IGNORECASE)
    _CREATE_VIEW_RE = re.compile(
        r"^CREATE\s+OR\s+REPLACE\s+SQL\s+SECURITY\s+INVOKER\s+VIEW\s+`([^`]+)`",
        re.IGNORECASE,
    )

    def __init__(self, db: _SimulatedLegacyTitkulDB) -> None:
        self._db = db
        self._rows: list[Any] = []

    def __enter__(self) -> "_SimulatedMigrationCursor":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def execute(self, sql: str, params: Any = None) -> int:
        norm = " ".join(sql.strip().split())
        self._db.executed_sql.append(norm)
        self._rows = []

        if "FROM INFORMATION_SCHEMA.TABLES" in norm.upper():
            _, tbl = params
            t_type = self._db.tables.get(tbl)
            if t_type is not None:
                self._rows = [{"TABLE_TYPE": t_type}]
            return len(self._rows)

        if "FROM INFORMATION_SCHEMA.COLUMNS" in norm.upper():
            _, tbl, col = params
            if col in self._db.columns.get(tbl, set()):
                self._rows = [{"1": 1}]
            return len(self._rows)

        m_ct = self._CREATE_TABLE_RE.match(norm)
        if m_ct:
            tbl = m_ct.group(1)
            self._db.tables.setdefault(tbl, "BASE TABLE")
            self._db.columns.setdefault(tbl, {"id", "updated_at"})
            return 0

        m_ac = self._ADD_COLUMN_RE.match(norm)
        if m_ac:
            tbl, col = m_ac.group(1), m_ac.group(2)
            if col in self._db.columns.get(tbl, set()):
                raise AssertionError(f"Duplicate column `{col}` added without INFORMATION_SCHEMA check on `{tbl}`!")
            self._db.columns.setdefault(tbl, set()).add(col)
            return 1

        m_dt = self._DROP_TABLE_RE.match(norm)
        if m_dt:
            tbl = m_dt.group(1)
            if self._db.tables.get(tbl) != "BASE TABLE":
                raise AssertionError(f"Attempted DROP TABLE on non-table `{tbl}`")
            del self._db.tables[tbl]
            return 0

        m_cv = self._CREATE_VIEW_RE.match(norm)
        if m_cv:
            view_name = m_cv.group(1)
            if self._db.tables.get(view_name) == "BASE TABLE":
                raise AssertionError(f"Cannot CREATE OR REPLACE VIEW over existing BASE TABLE `{view_name}`!")
            self._db.tables[view_name] = "VIEW"
            return 0

        if norm.upper().startswith("INSERT IGNORE INTO"):
            ver, _ = params
            self._db.migrations_recorded.add(str(ver))
            return 1

        if norm.upper().startswith("UPDATE "):
            return 0

        if f"FROM `{PUBLIC_CONFIG_VIEW}`" in norm:
            if self._db.tables.get(PUBLIC_CONFIG_VIEW) != "VIEW":
                raise AssertionError(f"`{PUBLIC_CONFIG_VIEW}` is not a VIEW!")
            self._rows = [{"hotline": "02877787972", "zalo": "0942429989"}]
            return 1

        raise AssertionError(f"Unexpected SQL in migration test: {norm}")

    def fetchone(self) -> Any:
        return self._rows.pop(0) if self._rows else None


class ProductionMigrationRunnerTests(unittest.TestCase):
    def test_01_upgrades_legacy_titkul_dump_and_is_strictly_idempotent_on_rerun(self) -> None:
        sim_db = _SimulatedLegacyTitkulDB(prefix="table_", precreate_config_as_table=False)

        # First run on legacy Titkul DB (already has 001 password_hash_v2, missing 002..005 & view)
        first = apply_all_migrations(sim_db, schema="sota_titkul", prefix="table_", migrations_dir=MIGRATIONS_DIR)
        self.assertTrue(first["ok"])
        self.assertEqual(sim_db.commits, 1)

        # Verify 001 was NOT re-added (since legacy DB already had password_hash_v2)
        self.assertFalse(any("001: added" in a for a in first["actions"]))

        # Verify all 7 social publishing tables from 002 + 2 activity monitor tables from 004 exist
        for expected_tbl in (
            "table_social_accounts",
            "table_social_posts",
            "table_social_post_targets",
            "table_social_jobs",
            "table_social_oauth_states",
            "table_social_share_packages",
            "table_social_audit_logs",
            "table_social_account_daily_metrics",
            "table_social_post_daily_metrics",
            "table_schema_migrations",
        ):
            self.assertEqual(sim_db.tables.get(expected_tbl), "BASE TABLE", expected_tbl)

        # Verify 003 reverse-sync columns added to social_post_targets
        self.assertTrue(
            {"target_version", "last_synced_at", "remote_deleted_at", "last_sync_summary_json"}.issubset(
                sim_db.columns["table_social_post_targets"]
            )
        )
        # Verify 005 multi-site `sites` column added to table_news
        self.assertIn("sites", sim_db.columns["table_news"])
        # Verify `titkul_public_api_config` is a live SQL VIEW
        self.assertEqual(sim_db.tables.get(PUBLIC_CONFIG_VIEW), "VIEW")

        # Second run on the now-migrated DB MUST add zero columns and succeed cleanly!
        second = apply_all_migrations(sim_db, schema="sota_titkul", prefix="table_", migrations_dir=MIGRATIONS_DIR)
        self.assertTrue(second["ok"])
        self.assertFalse(any("added " in a for a in second["actions"]), second["actions"])

    def test_02_converts_bootstrap_base_table_into_canonical_view_and_supports_custom_prefix(self) -> None:
        sim_db = _SimulatedLegacyTitkulDB(prefix="sota_", precreate_config_as_table=True)
        sim_db.columns["sota_user"].discard("password_hash_v2")

        res = apply_all_migrations(sim_db, schema="titkul_prod", prefix="sota_", migrations_dir=MIGRATIONS_DIR)
        self.assertTrue(res["ok"])
        self.assertIn("001: added sota_user.password_hash_v2", res["actions"])
        self.assertIn("view: replaced bootstrap table titkul_public_api_config with SQL VIEW", res["actions"])
        self.assertEqual(sim_db.tables.get(PUBLIC_CONFIG_VIEW), "VIEW")
        self.assertEqual(sim_db.tables.get("sota_social_jobs"), "BASE TABLE")
        self.assertIn("FROM `sota_setting`", build_public_config_view_sql("sota_"))

    def test_03_split_sql_statements_rewrites_custom_prefix_and_strips_comments(self) -> None:
        sql = "-- comment\nCREATE TABLE IF NOT EXISTS `table_social_jobs` (`id` INT);\n-- trailing\n"
        stmts = split_sql_statements(sql, prefix="custom_")
        self.assertEqual(stmts, ["CREATE TABLE IF NOT EXISTS `custom_social_jobs` (`id` INT)"])


if __name__ == "__main__":
    unittest.main()
