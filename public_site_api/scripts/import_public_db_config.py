from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Mapping

from dotenv import dotenv_values


def read_source_environment(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return {
        key: str(value)
        for key, value in dotenv_values(path).items()
        if key and value is not None
    }


def build_public_environment(source: Mapping[str, str], project_root: Path) -> dict[str, str]:
    required = {
        "DB_HOST": "PUBLIC_DB_HOST",
        "DB_USER": "PUBLIC_DB_USER",
        "DB_PASSWORD": "PUBLIC_DB_PASSWORD",
        "DB_NAME": "PUBLIC_DB_NAME",
    }
    missing = [key for key in required if not str(source.get(key, "")).strip()]
    if missing:
        raise ValueError("Missing required legacy database variables: " + ", ".join(missing))

    entries = {
        public_key: str(source[legacy_key])
        for legacy_key, public_key in required.items()
    }
    entries.update(
        {
            "PUBLIC_DB_PORT": str(source.get("DB_PORT", "3306")).strip() or "3306",
            "PUBLIC_DB_PREFIX": str(source.get("DB_PREFIX", "table_")).strip() or "table_",
            "PUBLIC_ALLOWED_ORIGINS": str(source.get("PUBLIC_ALLOWED_ORIGINS", "http://127.0.0.1:3001")).strip(),
            "PUBLIC_SITE_ROOT": str(project_root.resolve()),
            "PUBLIC_RECAPTCHA_ACTIVE": str(source.get("PUBLIC_RECAPTCHA_ACTIVE", "false")).strip().lower(),
            "PUBLIC_RECAPTCHA_VERIFY_URL": str(
                source.get("PUBLIC_RECAPTCHA_VERIFY_URL", "https://www.google.com/recaptcha/api/siteverify")
            ).strip(),
            "PUBLIC_RECAPTCHA_SITE_KEY": str(source.get("PUBLIC_RECAPTCHA_SITE_KEY", "")).strip(),
            "PUBLIC_RECAPTCHA_SECRET": str(source.get("PUBLIC_RECAPTCHA_SECRET", "")).strip(),
        }
    )
    return entries


def format_env_value(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "")
    return f'"{escaped}"'


def write_environment_file(path: Path, entries: Mapping[str, str], *, force: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        raise FileExistsError("The target environment file already exists. Back it up and pass --force to replace it.")

    content = "\n".join(f"{key}={format_env_value(value)}" for key, value in entries.items()) + "\n"
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            os.fchmod(temporary_file.fileno(), 0o600)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
        os.chmod(path, 0o600)
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def main(argv: list[str] | None = None) -> int:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Import legacy DB_* environment variables into the public FastAPI .env file."
    )
    parser.add_argument(
        "--source-env",
        type=Path,
        default=project_root / ".env",
        help="Source dotenv file. Process environment variables take precedence.",
    )
    parser.add_argument("--force", action="store_true", help="Replace an existing public API .env file.")
    args = parser.parse_args(argv)

    source = read_source_environment(args.source_env)
    source.update(os.environ)
    target = Path(__file__).resolve().parents[1] / ".env"
    try:
        entries = build_public_environment(source, project_root)
        write_environment_file(target, entries, force=args.force)
    except (FileExistsError, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2

    print("Created the public API environment file with owner-only permissions. Values were not displayed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
