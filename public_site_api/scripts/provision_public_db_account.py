from __future__ import annotations

import os
import re
import secrets
import stat
import tempfile
from pathlib import Path
import pymysql
from pymysql.converters import escape_string


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
PUBLIC_SELECT_TABLES = ("product", "news", "news_list", "gallery", "photo", "static")
PUBLIC_INSERT_TABLES = ("contact", "newsletter")
PUBLIC_TELEMETRY_GRANTS: tuple[tuple[str, str], ...] = (
    ("counter", "SELECT, INSERT, DELETE"),
    ("user_online", "SELECT, INSERT, UPDATE, DELETE"),
)
PUBLIC_CONFIG_VIEW = "titkul_public_api_config"


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def quote_identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_$]+", value):
        raise ValueError("Database identifiers may contain only letters, numbers, underscore, and dollar")
    return f"`{value}`"


def quote_account(user: str, host: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", user):
        raise ValueError("Database username contains unsupported characters")
    if not re.fullmatch(r"[A-Za-z0-9_.:%-]+", host):
        raise ValueError("Database account host contains unsupported characters")
    return f"'{user}'@'{host}'"


def build_grant_statements(schema: str, prefix: str, user: str, host: str) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9_$]*", prefix):
        raise ValueError("Database table prefix contains unsupported characters")
    account = quote_account(user, host)
    database = quote_identifier(schema)
    statements = [
        f"GRANT SELECT ON {database}.{quote_identifier(prefix + name)} TO {account}"
        for name in PUBLIC_SELECT_TABLES
    ]
    statements.append(
        f"GRANT SELECT ON {database}.{quote_identifier(PUBLIC_CONFIG_VIEW)} TO {account}"
    )
    statements.extend(
        f"GRANT INSERT ON {database}.{quote_identifier(prefix + name)} TO {account}"
        for name in PUBLIC_INSERT_TABLES
    )
    statements.extend(
        f"GRANT {privileges} ON {database}.{quote_identifier(prefix + name)} TO {account}"
        for name, privileges in PUBLIC_TELEMETRY_GRANTS
    )
    return statements


def build_config_view_statement(schema: str, prefix: str, definer_user: str, definer_host: str) -> str:
    database = quote_identifier(schema)
    setting_table = quote_identifier(prefix + "setting")
    view_definer = quote_account(definer_user, definer_host)
    return f"""CREATE OR REPLACE DEFINER={view_definer} SQL SECURITY DEFINER VIEW {database}.{quote_identifier(PUBLIC_CONFIG_VIEW)} AS
SELECT
  CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.hotline')) ELSE NULL END AS hotline,
  CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.zalo')) ELSE NULL END AS zalo
FROM {database}.{setting_table}
ORDER BY `id` DESC
LIMIT 1"""


def update_env_credentials(path: Path, user: str, password: str) -> None:
    current = path.read_text(encoding="utf-8") if path.is_file() else ""
    replacements = {"PUBLIC_DB_USER": user, "PUBLIC_DB_PASSWORD": password}
    seen: set[str] = set()
    output: list[str] = []
    for raw_line in current.splitlines():
        line = raw_line.strip()
        if "=" in line and not line.startswith("#"):
            key = line.split("=", 1)[0].strip()
            if key in replacements:
                output.append(f"{key}={replacements[key]}")
                seen.add(key)
                continue
        output.append(raw_line)
    for key, value in replacements.items():
        if key not in seen:
            output.append(f"{key}={value}")

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            target.write("\n".join(output) + "\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary_name, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def required_admin_settings() -> dict[str, str]:
    keys = {
        "host": "PUBLIC_DB_ADMIN_HOST",
        "port": "PUBLIC_DB_ADMIN_PORT",
        "name": "PUBLIC_DB_ADMIN_NAME",
        "user": "PUBLIC_DB_ADMIN_USER",
        "password": "PUBLIC_DB_ADMIN_PASSWORD",
    }
    values = {field: os.getenv(environment_key, "") for field, environment_key in keys.items()}
    missing = [keys[field] for field, value in values.items() if not value]
    if missing:
        raise RuntimeError("Missing local administrator environment variables: " + ", ".join(missing))
    return values


def create_public_account() -> None:
    public_settings = read_env_file(ENV_PATH)
    for key in ("PUBLIC_DB_HOST", "PUBLIC_DB_PORT", "PUBLIC_DB_NAME", "PUBLIC_DB_USER", "PUBLIC_DB_PASSWORD"):
        if not public_settings.get(key):
            raise RuntimeError(f"Public API database setting {key} is missing from public_site_api/.env")

    admin = required_admin_settings()
    try:
        admin_port = int(admin["port"])
        public_port = int(public_settings["PUBLIC_DB_PORT"])
    except ValueError as error:
        raise RuntimeError("Database ports must be numeric") from error
    if (admin["host"], admin_port, admin["name"]) != (
        public_settings["PUBLIC_DB_HOST"],
        public_port,
        public_settings["PUBLIC_DB_NAME"],
    ):
        raise RuntimeError("Administrator connection must target the exact database host, port, and schema used by Public API")

    prefix = public_settings.get("PUBLIC_DB_PREFIX", "table_")
    username = os.getenv("PUBLIC_DB_LEAST_PRIV_USER", "titkul_public_api")
    default_account_host = "127.0.0.1" if public_settings["PUBLIC_DB_HOST"] in {"127.0.0.1", "localhost", "::1"} else ""
    account_host = os.getenv("PUBLIC_DB_LEAST_PRIV_HOST", default_account_host)
    if not account_host:
        raise RuntimeError("Set PUBLIC_DB_LEAST_PRIV_HOST to the Public API server address before remote provisioning")
    account = quote_account(username, account_host)
    schema = public_settings["PUBLIC_DB_NAME"]
    new_password = secrets.token_urlsafe(48)

    connection = pymysql.connect(
        host=admin["host"],
        port=admin_port,
        database=admin["name"],
        user=admin["user"],
        password=admin["password"],
        charset="utf8mb4",
        connect_timeout=5,
        autocommit=True,
    )
    created = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM mysql.user WHERE User=%s AND Host=%s LIMIT 1", (username, account_host))
            if cursor.fetchone():
                raise RuntimeError(f"Database account {username}@{account_host} already exists. Inspect it before provisioning.")

            cursor.execute(
                "SELECT DEFINER FROM information_schema.VIEWS WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s LIMIT 1",
                (schema, PUBLIC_CONFIG_VIEW),
            )
            existing_view = cursor.fetchone()
            if existing_view and existing_view[0]:
                definer_user, definer_host = existing_view[0].rsplit("@", 1)
            else:
                definer_user = os.getenv("PUBLIC_DB_VIEW_DEFINER_USER", public_settings["PUBLIC_DB_USER"])
                definer_host = os.getenv("PUBLIC_DB_VIEW_DEFINER_HOST", account_host)
                quote_account(definer_user, definer_host)
                cursor.execute(
                    "SELECT 1 FROM mysql.user WHERE User=%s AND Host=%s LIMIT 1",
                    (definer_user, definer_host),
                )
                if not cursor.fetchone():
                    raise RuntimeError("The configured public config view definer does not exist")

            cursor.execute(build_config_view_statement(schema, prefix, definer_user, definer_host))
            cursor.execute(f"CREATE USER {account} IDENTIFIED BY '{escape_string(new_password)}'")
            created = True
            for statement in build_grant_statements(schema, prefix, username, account_host):
                cursor.execute(statement)

        update_env_credentials(ENV_PATH, username, new_password)
    except Exception:
        if created:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"DROP USER {account}")
            except Exception:
                pass
        raise
    finally:
        connection.close()

    print("Created the dedicated Public API account and applied restricted table grants.")
    print("Updated public_site_api/.env with owner-only permissions. The new password was not printed.")
    print("Restart public_site_api, then verify its database health and public routes.")


if __name__ == "__main__":
    create_public_account()
