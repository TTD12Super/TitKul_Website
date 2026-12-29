import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.provision_public_db_account import (
    build_config_view_statement,
    build_grant_statements,
    quote_account,
    update_env_credentials,
)


class PublicDatabaseProvisioningTests(unittest.TestCase):
    def test_grants_are_limited_to_public_content_and_form_inserts(self) -> None:
        grants = build_grant_statements("titkul_schema", "table_", "titkul_public_api", "127.0.0.1")

        self.assertEqual(len(grants), 11)
        self.assertTrue(all(statement.startswith("GRANT SELECT ON") for statement in grants[:7]))
        self.assertTrue(all(statement.startswith("GRANT INSERT ON") for statement in grants[7:9]))
        self.assertIn("`table_contact`", grants[7])
        self.assertIn("`table_newsletter`", grants[8])
        self.assertEqual(
            grants[9],
            "GRANT SELECT, INSERT, DELETE ON `titkul_schema`.`table_counter` TO 'titkul_public_api'@'127.0.0.1'",
        )
        self.assertEqual(
            grants[10],
            "GRANT SELECT, INSERT, UPDATE, DELETE ON `titkul_schema`.`table_user_online` TO 'titkul_public_api'@'127.0.0.1'",
        )
        self.assertIn("`titkul_public_api_config`", grants[6])
        self.assertFalse(any("ALL PRIVILEGES" in statement for statement in grants))

    def test_config_view_keeps_a_stable_existing_definer(self) -> None:
        statement = build_config_view_statement("titkul_schema", "table_", "sota_local_app", "127.0.0.1")

        self.assertIn("DEFINER='sota_local_app'@'127.0.0.1'", statement)
        self.assertIn("FROM `titkul_schema`.`table_setting`", statement)

    def test_identifiers_and_account_names_reject_sql_syntax(self) -> None:
        with self.assertRaises(ValueError):
            build_grant_statements("safe`; DROP USER root;--", "table_", "public", "127.0.0.1")
        with self.assertRaises(ValueError):
            quote_account("public' OR '1'='1", "127.0.0.1")

    def test_env_update_preserves_other_settings_and_restricts_file_mode(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / ".env"
            path.write_text("PUBLIC_DB_HOST=127.0.0.1\nPUBLIC_DB_USER=old\nOTHER_SETTING=kept\n", encoding="utf-8")

            update_env_credentials(path, "titkul_public_api", "generated-secret")

            content = path.read_text(encoding="utf-8")
            self.assertIn("PUBLIC_DB_HOST=127.0.0.1", content)
            self.assertIn("PUBLIC_DB_USER=titkul_public_api", content)
            self.assertIn("PUBLIC_DB_PASSWORD=generated-secret", content)
            self.assertIn("OTHER_SETTING=kept", content)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
