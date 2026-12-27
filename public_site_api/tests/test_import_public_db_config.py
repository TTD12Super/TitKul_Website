import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.import_public_db_config import (
    build_public_environment,
    format_env_value,
    read_source_environment,
    write_environment_file,
)


class PublicDatabaseImporterTests(unittest.TestCase):
    def source(self) -> dict[str, str]:
        return {
            "DB_HOST": "127.0.0.1",
            "DB_USER": "public_user",
            "DB_PASSWORD": "test-only-secret",
            "DB_NAME": "titkul_public",
        }

    def test_build_maps_legacy_db_variables_and_safe_defaults(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            entries = build_public_environment(self.source(), root)

        self.assertEqual(entries["PUBLIC_DB_HOST"], "127.0.0.1")
        self.assertEqual(entries["PUBLIC_DB_USER"], "public_user")
        self.assertEqual(entries["PUBLIC_DB_PASSWORD"], "test-only-secret")
        self.assertEqual(entries["PUBLIC_DB_NAME"], "titkul_public")
        self.assertEqual(entries["PUBLIC_DB_PORT"], "3306")
        self.assertEqual(entries["PUBLIC_DB_PREFIX"], "table_")
        self.assertEqual(entries["PUBLIC_RECAPTCHA_ACTIVE"], "false")
        self.assertEqual(entries["PUBLIC_SITE_ROOT"], str(root.resolve()))

    def test_optional_public_settings_are_preserved(self) -> None:
        source = self.source()
        source.update(
            {
                "DB_PORT": "3307",
                "DB_PREFIX": "site_",
                "PUBLIC_ALLOWED_ORIGINS": "https://public.example.test",
                "PUBLIC_RECAPTCHA_ACTIVE": "true",
                "PUBLIC_RECAPTCHA_SITE_KEY": "site-test-key",
                "PUBLIC_RECAPTCHA_SECRET": "secret-test-value",
            }
        )
        entries = build_public_environment(source, Path("/workspace"))

        self.assertEqual(entries["PUBLIC_DB_PORT"], "3307")
        self.assertEqual(entries["PUBLIC_DB_PREFIX"], "site_")
        self.assertEqual(entries["PUBLIC_ALLOWED_ORIGINS"], "https://public.example.test")
        self.assertEqual(entries["PUBLIC_RECAPTCHA_ACTIVE"], "true")
        self.assertEqual(entries["PUBLIC_RECAPTCHA_SITE_KEY"], "site-test-key")
        self.assertEqual(entries["PUBLIC_RECAPTCHA_SECRET"], "secret-test-value")

    def test_required_database_names_are_reported_without_values(self) -> None:
        source = self.source()
        source.pop("DB_PASSWORD")

        with self.assertRaisesRegex(ValueError, "DB_PASSWORD") as raised:
            build_public_environment(source, Path("/workspace"))

        self.assertNotIn("test-only-secret", str(raised.exception))

    def test_env_file_reader_handles_quoted_values(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            source_path = Path(temporary_directory) / ".env"
            source_path.write_text('DB_HOST="db.local"\nDB_USER=public_user\n# ignored\n', encoding="utf-8")

            values = read_source_environment(source_path)

        self.assertEqual(values, {"DB_HOST": "db.local", "DB_USER": "public_user"})

    def test_writer_refuses_overwrite_and_sets_private_permissions(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            target = Path(temporary_directory) / ".env"
            target.write_text("OLD=value\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_environment_file(target, {"PUBLIC_DB_PASSWORD": "test-only-secret"})

            write_environment_file(target, {"PUBLIC_DB_PASSWORD": "test-only-secret"}, force=True)
            mode = stat.S_IMODE(target.stat().st_mode)

        self.assertEqual(mode, 0o600)

    def test_env_formatter_escapes_quotes_and_removes_newlines(self) -> None:
        self.assertEqual(format_env_value('a"b\nc'), '"a\\"bc"')


if __name__ == "__main__":
    unittest.main()
