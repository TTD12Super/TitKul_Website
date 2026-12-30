from __future__ import annotations

import hashlib
import ipaddress
import os
import queue
import re
import json
import html
import secrets
import smtplib
import ssl
import threading
import time
from email.message import EmailMessage
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

import anyio.to_thread
import pymysql
from dotenv import load_dotenv
import httpx
from fastapi import FastAPI, HTTPException, Path as ApiPath, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator


load_dotenv(Path(__file__).with_name(".env"))


ROOT = Path(os.getenv("PUBLIC_SITE_ROOT", Path(__file__).resolve().parents[1])).resolve()
PREFIX = os.getenv("PUBLIC_DB_PREFIX", "table_")
ALLOWED_PREFIX = re.compile(r"^[A-Za-z0-9_]*$")
if not ALLOWED_PREFIX.fullmatch(PREFIX):
    raise RuntimeError("PUBLIC_DB_PREFIX contains unsupported characters")

def _parse_positive_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(1, int(raw))
    except ValueError:
        return default


def _parse_non_negative_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except ValueError:
        return default


def _parse_positive_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        val = float(raw)
        return val if val > 0 else default
    except ValueError:
        return default


@asynccontextmanager
async def lifespan(_: FastAPI):
    tokens = _parse_positive_int_env("PUBLIC_THREADPOOL_TOKENS", 64)
    anyio.to_thread.current_default_thread_limiter().total_tokens = tokens
    try:
        yield
    finally:
        reset_db_pool()


app = FastAPI(title="TITKUL Public Site API", version="0.1.0", lifespan=lifespan)
allowed_origins = [item.strip() for item in os.getenv("PUBLIC_ALLOWED_ORIGINS", "http://127.0.0.1:3001").split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Requested-With"],
)
_contact_attempts: dict[str, list[float]] = {}
_contact_attempts_lock = threading.Lock()
_registration_attempts: dict[str, list[float]] = {}
_registration_attempts_lock = threading.Lock()
_visit_attempts: dict[str, list[float]] = {}
_visit_attempts_lock = threading.Lock()

VISIT_COUNTER_LOCK_SECONDS = 15 * 60
VISIT_COUNTER_MAX_RECORDS = 100_000
ONLINE_WINDOW_SECONDS = 600
VISIT_SESSION_COOKIE = "titkul_sid"
VISIT_SESSION_RE = re.compile(r"^[a-f0-9]{32}$")
BOT_USER_AGENT_RE = re.compile(
    r"(?:bot|spider|crawler|slurp|headlesschrome|lighthouse|pagespeed|uptimerobot|"
    r"pingdom|facebookexternalhit|facebot|whatsapp|telegrambot|discordbot|"
    r"bytespider|claudebot|gptbot|curl/|wget/|python-httpx)",
    re.IGNORECASE,
)

# Public-page templates reference these buckets for article images, product
# screenshots, feature photos, and SEO/banner images. The legacy `static`
# upload directory is created by the admin but is not referenced by a public
# template in this checkout.
PUBLIC_MEDIA_BUCKETS = ("news", "photo", "product", "seopage")
PUBLIC_NEWS_IMAGE_FALLBACK = "/assets/images/titkul/practical/digital-transformation-event.png"
PUBLIC_PRODUCT_IMAGE_FALLBACK = "/assets/images/titkul/titkul-company-logo.png"
PUBLIC_PRODUCT_MEDIA_FALLBACK = "/assets/images/titkul/practical/school-solution-demo.png"
PUBLIC_VIDEO_IMAGE_FALLBACK = "/assets/images/titkul/practical/school-training.png"
PUBLIC_STATIC_IMAGE_FALLBACK = "/assets/images/titkul/practical/titkul-solutions-booth.png"
PUBLIC_IMAGE_EXTENSIONS = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".webp"}
PUBLIC_DOCUMENT_EXTENSIONS = {".pdf"}
PRIVATE_OR_TEMP_SEGMENTS = {".tmb", ".trash", "backup", "backups", "temp", "tmp"}
PRIVATE_OR_TEMP_SUFFIXES = {".bak", ".backup", ".old", ".orig", ".swp", "~"}


def public_image_path(value: Any, bucket: str, fallback: str) -> str:
    """Return a browser-safe image URL, mirroring the legacy PHP file check."""
    photo = str(value or "").strip()
    if not photo:
        return fallback
    if re.match(r"^(?:https?:)?//", photo, re.IGNORECASE):
        return photo

    if photo.startswith("/assets/"):
        relative = photo.lstrip("/")
        candidate = (ROOT / relative).resolve()
        try:
            candidate.relative_to(ROOT)
        except ValueError:
            return fallback
        return photo if candidate.is_file() else fallback

    normalized = photo.replace("\\", "/").lstrip("/")
    for prefix in (f"upload/{bucket}/", f"{bucket}/"):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break
    parts = normalized.split("/")
    if (
        bucket not in PUBLIC_MEDIA_BUCKETS
        or not normalized
        or any(part in {"", ".", ".."} or part.startswith(".") for part in parts)
        or any(part.lower() in PRIVATE_OR_TEMP_SEGMENTS for part in parts)
        or Path(parts[-1]).suffix.lower() not in PUBLIC_IMAGE_EXTENSIONS
        or Path(parts[-1]).name.lower().endswith(tuple(PRIVATE_OR_TEMP_SUFFIXES))
    ):
        return fallback

    candidate = (ROOT / "upload" / bucket / Path(*parts)).resolve()
    try:
        candidate.relative_to((ROOT / "upload" / bucket).resolve())
    except ValueError:
        return fallback
    if not candidate.is_file():
        return fallback
    return f"/upload/{bucket}/" + "/".join(quote(part, safe="") for part in parts)


def normalize_image_rows(items: list[dict[str, Any]], bucket: str, fallback: str) -> list[dict[str, Any]]:
    for item in items:
        if "photo" in item:
            item["photo"] = public_image_path(item.get("photo"), bucket, fallback)
    return items


def public_media_path_allowed(path: str, *, allow_documents: bool = False) -> bool:
    normalized = path.replace("\\", "/")
    parts = normalized.split("/")
    filename = parts[-1] if parts else ""
    lower_parts = [part.lower() for part in parts]
    lower_filename = filename.lower()
    allowed_extensions = PUBLIC_IMAGE_EXTENSIONS | (PUBLIC_DOCUMENT_EXTENSIONS if allow_documents else set())
    return bool(
        normalized
        and not normalized.startswith("/")
        and not any(part in {".", ".."} or part.startswith(".") for part in parts)
        and not any(part in PRIVATE_OR_TEMP_SEGMENTS for part in lower_parts)
        and Path(filename).suffix.lower() in allowed_extensions
        and not lower_filename.endswith(tuple(PRIVATE_OR_TEMP_SUFFIXES))
    )


def resolve_public_guide_file(filename: str) -> Path | None:
    if (
        "/" in filename
        or "\\" in filename
        or filename != Path(filename).name
        or not public_media_path_allowed(filename, allow_documents=True)
    ):
        return None
    if Path(filename).suffix.lower() not in PUBLIC_DOCUMENT_EXTENSIONS:
        return None
    for bucket_name in ("file", "news"):
        media_root = (ROOT / "upload" / bucket_name).resolve()
        file_path = (media_root / filename).resolve()
        try:
            file_path.relative_to(media_root)
        except ValueError:
            continue
        if file_path.is_file():
            return file_path
    return None


def public_guide_file_exists(filename: str) -> bool:
    return resolve_public_guide_file(filename) is not None


class PublicImageFiles(StaticFiles):
    async def get_response(self, path: str, scope: dict[str, Any]) -> Response:
        if not public_media_path_allowed(path):
            return Response(status_code=404)
        return await super().get_response(path.replace("\\", "/"), scope)

if (ROOT / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="site-assets")
for bucket in PUBLIC_MEDIA_BUCKETS:
    directory = ROOT / "upload" / bucket
    if directory.is_dir():
        app.mount(
            f"/upload/{bucket}",
            PublicImageFiles(directory=directory),
            name=f"site-{bucket}-media",
        )


def database_configured() -> bool:
    return all(os.getenv(name) for name in ("PUBLIC_DB_HOST", "PUBLIC_DB_NAME", "PUBLIC_DB_USER", "PUBLIC_DB_PASSWORD"))


@app.exception_handler(pymysql.MySQLError)
def database_error_handler(_: Request, __: pymysql.MySQLError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Public website database is unavailable"})


def table(name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError("Invalid table name")
    return f"`{PREFIX}{name}`"


# Multi-site publishing: one Sota + one public API serve several websites.
# Each news/case-study row stores the target sites in `table_news.sites` (comma list).
PUBLIC_SITE_CODES = ("main", "mamnon", "phothong")
SITE_QUERY_PATTERN = "^(" + "|".join(PUBLIC_SITE_CODES) + ")$"
_NEWS_SITES_COLUMN: dict[str, bool] = {}


def news_has_sites_column() -> bool:
    cached = _NEWS_SITES_COLUMN.get("value")
    if cached is not None:
        return cached
    try:
        found = one(f"SHOW COLUMNS FROM {table('news')} LIKE 'sites'") is not None
    except Exception:
        return False
    _NEWS_SITES_COLUMN["value"] = found
    return found


def news_site_clause(site: str) -> tuple[str, tuple[Any, ...]]:
    """SQL fragment restricting news rows to one website.

    Before migration 005 the column does not exist: the main site keeps showing
    everything and the new sites show nothing.
    """
    if not isinstance(site, str):
        site = "main"  # called directly from Python (Query default object), e.g. in tests
    if site not in PUBLIC_SITE_CODES:
        raise HTTPException(status_code=404, detail="Website not found")
    if not news_has_sites_column():
        return ("", ()) if site == "main" else (" AND 1=0", ())
    return (" AND FIND_IN_SET(%s, REPLACE(sites, ' ', ''))", (site,))


def case_study_floor(type_value: str, site: str) -> str:
    # Legacy main-site case studies below id 678 are old PHP records hidden on purpose.
    is_main = not isinstance(site, str) or site == "main"
    return " AND id >= 678" if type_value == "case-study" and is_main else ""


def json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


PUBLIC_DB_IDLE_PING_SECONDS = 10.0


def db_connect() -> pymysql.connections.Connection:
    if not database_configured():
        raise HTTPException(status_code=503, detail="Public website database is not configured")
    return pymysql.connect(
        host=os.environ["PUBLIC_DB_HOST"],
        port=int(os.getenv("PUBLIC_DB_PORT", "3306")),
        database=os.environ["PUBLIC_DB_NAME"],
        user=os.environ["PUBLIC_DB_USER"],
        password=os.environ["PUBLIC_DB_PASSWORD"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
        autocommit=False,
    )


_ORIGINAL_DB_CONNECT = db_connect
_ORIGINAL_PYMYSQL_CONNECT = pymysql.connect


def _is_db_conn_open(conn: Any) -> bool:
    if bool(getattr(conn, "_closed", False)):
        return False
    try:
        return bool(getattr(conn, "open", True))
    except AttributeError:
        return True


def _is_poolable_db_conn(conn: Any) -> bool:
    return isinstance(conn, pymysql.connections.Connection) or bool(getattr(conn, "_poolable", False))


def _safe_close_db_conn(conn: Any) -> None:
    try:
        conn.close()
    except Exception:
        pass


class _BoundedMySQLPool:
    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._idle: queue.LifoQueue[tuple[Any, float, int]] = queue.LifoQueue()
        self._total = 0
        self._generation = 0
        self._signature: tuple[Any, ...] | None = None

    def _config(self) -> tuple[int, int, float]:
        pool_size = _parse_positive_int_env("PUBLIC_DB_POOL_SIZE", 16)
        max_overflow = _parse_non_negative_int_env("PUBLIC_DB_MAX_OVERFLOW", 8)
        pool_timeout = _parse_positive_float_env("PUBLIC_DB_POOL_TIMEOUT", 8.0)
        return pool_size, max_overflow, pool_timeout

    def _current_signature(self, pool_size: int, max_overflow: int) -> tuple[Any, ...]:
        return (
            os.getenv("PUBLIC_DB_HOST", ""),
            os.getenv("PUBLIC_DB_PORT", "3306"),
            os.getenv("PUBLIC_DB_NAME", ""),
            os.getenv("PUBLIC_DB_USER", ""),
            pool_size,
            max_overflow,
            id(db_connect),
            id(pymysql.connect),
        )

    def _drain_idle_locked(self) -> list[Any]:
        drained: list[Any] = []
        while True:
            try:
                conn, _, _ = self._idle.get_nowait()
            except queue.Empty:
                break
            drained.append(conn)
        if drained:
            self._total = max(0, self._total - len(drained))
        self._generation += 1
        self._cond.notify_all()
        return drained

    def reset(self) -> None:
        with self._cond:
            drained = self._drain_idle_locked()
            self._signature = None
        for conn in drained:
            _safe_close_db_conn(conn)

    def stats(self) -> dict[str, int]:
        pool_size, max_overflow, _ = self._config()
        with self._cond:
            idle = self._idle.qsize()
            total = self._total
        return {
            "pool_size": pool_size,
            "max_overflow": max_overflow,
            "max_total": pool_size + max_overflow,
            "total": total,
            "idle": idle,
            "active": max(0, total - idle),
        }

    def acquire(self) -> tuple[Any, int]:
        if db_connect is _ORIGINAL_DB_CONNECT and pymysql.connect is _ORIGINAL_PYMYSQL_CONNECT and not database_configured():
            raise HTTPException(status_code=503, detail="Public website database is not configured")

        pool_size, max_overflow, pool_timeout = self._config()
        max_total = pool_size + max_overflow
        deadline = time.monotonic() + pool_timeout

        while True:
            stale_to_close: list[Any] = []
            candidate: tuple[Any, float, int] | None = None
            create_gen: int | None = None

            with self._cond:
                sig = self._current_signature(pool_size, max_overflow)
                if self._signature is not None and self._signature != sig:
                    stale_to_close = self._drain_idle_locked()
                self._signature = sig

                try:
                    candidate = self._idle.get_nowait()
                except queue.Empty:
                    if self._total < max_total:
                        self._total += 1
                        create_gen = self._generation
                    else:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            for old_conn in stale_to_close:
                                _safe_close_db_conn(old_conn)
                            raise HTTPException(status_code=503, detail="Public website database is busy")
                        self._cond.wait(timeout=remaining)

            for old_conn in stale_to_close:
                _safe_close_db_conn(old_conn)

            if candidate is not None:
                conn, returned_at, gen = candidate
                if not _is_db_conn_open(conn):
                    _safe_close_db_conn(conn)
                    with self._cond:
                        self._total = max(0, self._total - 1)
                        self._cond.notify()
                    continue
                if (time.monotonic() - returned_at) > PUBLIC_DB_IDLE_PING_SECONDS:
                    try:
                        conn.ping(reconnect=False)
                    except BaseException:
                        _safe_close_db_conn(conn)
                        with self._cond:
                            self._total = max(0, self._total - 1)
                            self._cond.notify()
                        continue
                return conn, gen

            if create_gen is not None:
                try:
                    conn = db_connect()
                except BaseException:
                    with self._cond:
                        self._total = max(0, self._total - 1)
                        self._cond.notify()
                    raise
                return conn, create_gen

    def release(self, conn: Any, gen: int, *, discard: bool = False) -> None:
        should_discard = discard or not _is_poolable_db_conn(conn) or not _is_db_conn_open(conn)
        if not should_discard:
            try:
                conn.rollback()
            except BaseException:
                should_discard = True

        pool_size, _, _ = self._config()
        close_conn = False
        with self._cond:
            if not should_discard and gen == self._generation and self._idle.qsize() < pool_size:
                self._idle.put_nowait((conn, time.monotonic(), gen))
                self._cond.notify()
            else:
                self._total = max(0, self._total - 1)
                self._cond.notify()
                close_conn = True

        if close_conn:
            _safe_close_db_conn(conn)


_PUBLIC_DB_POOL = _BoundedMySQLPool()


def reset_db_pool() -> None:
    _PUBLIC_DB_POOL.reset()


@contextmanager
def connection() -> Iterator[pymysql.connections.Connection]:
    conn, gen = _PUBLIC_DB_POOL.acquire()
    discard = False
    try:
        yield conn
    except (pymysql.MySQLError, OSError, EOFError):
        discard = True
        raise
    except HTTPException:
        raise
    except BaseException:
        discard = True
        raise
    finally:
        _PUBLIC_DB_POOL.release(conn, gen, discard=discard)


def rows(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    try:
        with connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                return [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    except HTTPException:
        raise
    except pymysql.MySQLError as error:
        raise HTTPException(status_code=503, detail="Public website database query failed") from error


def one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    found = rows(sql, params)
    return found[0] if found else None


def lang_columns(lang: str) -> tuple[str, str, str]:
    # Language is constrained before interpolation into legacy column names.
    language = "en" if lang == "en" else "vi"
    return (f"ten{language}", f"mota{language}", f"noidung{language}")


def localized_column(vietnamese: str, english: str, lang: str) -> str:
    if lang == "en":
        return f"COALESCE(NULLIF(TRIM(`{english}`), ''), NULLIF(TRIM(`{vietnamese}`), ''))"
    return f"NULLIF(TRIM(`{vietnamese}`), '')"


def product_select(lang: str) -> str:
    title = localized_column("tenvi", "tenen", lang)
    summary = localized_column("motavi", "motaen", lang)
    body = localized_column("noidungvi", "noidungen", lang)
    return f"id, type, {title} AS title, tenkhongdauvi AS slug_vi, tenkhongdauen AS slug_en, {summary} AS summary, {body} AS body, photo, gia AS price, giamoi AS sale_price, masp AS code, noibat AS featured, ngaytao AS created_at"


def article_select(lang: str) -> str:
    title = localized_column("tenvi", "tenen", lang)
    summary = localized_column("motavi", "motaen", lang)
    body = localized_column("noidungvi", "noidungen", lang)
    return f"id, id_list, type, {title} AS title, tenkhongdauvi AS slug_vi, tenkhongdauen AS slug_en, {summary} AS summary, {body} AS body, photo, ngaytao AS created_at, noibat AS featured, diachi AS address, nghenghiep AS occupation, link"


class ContactRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    ten: str = Field(min_length=2, max_length=150)
    dienthoai: str = Field(min_length=7, max_length=40)
    email: str = Field(default="", max_length=254)
    diachi: str = Field(default="", max_length=500)
    tieude: str = Field(default="Liên hệ từ website", max_length=250)
    noidung: str = Field(default="", max_length=10_000)
    linhvuc: list[str] = Field(default_factory=list, max_length=16)
    captcha_token: str = Field(default="", max_length=4096)


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    website: str = Field(default="", max_length=250)
    donvi: str = Field(min_length=1, max_length=250)
    daidien: str = Field(min_length=1, max_length=250)
    chucvu: str = Field(default="", max_length=250)
    diachi: str = Field(default="", max_length=500)
    dienthoai: str = Field(min_length=8, max_length=20, pattern=r"^[0-9+().\s-]{8,20}$")
    email: str = Field(default="", max_length=250)
    soluong_hocsinh: str = Field(default="", max_length=20)
    soluong_canbo: str = Field(default="", max_length=20)
    soluong_camera: str = Field(default="", max_length=20)
    soluong_coso: str = Field(default="", max_length=20)
    dichvu: list[str] = Field(default_factory=list, max_length=16)
    dichvu_khac: str = Field(default="", max_length=250)
    hinhthuc: list[str] = Field(default_factory=list, max_length=16)
    ghichu: str = Field(default="", max_length=2000)

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str) -> str:
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Email không hợp lệ")
        return value

    @field_validator("soluong_hocsinh", "soluong_canbo", "soluong_camera", "soluong_coso")
    @classmethod
    def validate_optional_count(cls, value: str) -> str:
        if value and not value.isdigit():
            raise ValueError("Số lượng phải là số nguyên không âm")
        return value


class TrainingRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    website: str = Field(default="", max_length=250)
    donvi: str = Field(min_length=1, max_length=250)
    daidien: str = Field(min_length=1, max_length=250)
    chucvu: str = Field(min_length=1, max_length=250)
    diachi: str = Field(default="", max_length=500)
    dienthoai: str = Field(min_length=8, max_length=20, pattern=r"^[0-9+().\s-]{8,20}$")
    soluong_hocsinh: str = Field(min_length=1, max_length=20)
    soluong_canbo: str = Field(min_length=1, max_length=20)
    dichvu: list[str] = Field(default_factory=list, max_length=16)
    thoigian_taphuan: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    ghichu: str = Field(default="", max_length=2000)

    @field_validator("soluong_hocsinh", "soluong_canbo")
    @classmethod
    def validate_count(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("Số lượng phải là số nguyên không âm")
        return value

    @field_validator("thoigian_taphuan")
    @classmethod
    def validate_training_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value


class VisitTrackRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    session_id: str = Field(default="", max_length=64)
    path: str = Field(default="", max_length=500)


def _trusted_proxy_hosts() -> set[str]:
    configured = {
        item.strip()
        for item in os.getenv("PUBLIC_TRUSTED_PROXIES", "").split(",")
        if item.strip()
    }
    return {"127.0.0.1", "::1", "localhost", *configured}


def _normalize_valid_ip(raw_value: str) -> str | None:
    candidate = raw_value.strip()
    if not candidate:
        return None
    if candidate.startswith("[") and "]" in candidate:
        candidate = candidate[1:candidate.index("]")]
    elif candidate.count(":") == 1 and "." in candidate:
        candidate = candidate.split(":", 1)[0]
    try:
        parsed = ipaddress.ip_address(candidate)
    except ValueError:
        return None
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        return str(parsed.ipv4_mapped)
    return str(parsed)


def resolve_client_ip(request: Request) -> str:
    peer_raw = request.client.host if request.client and request.client.host else ""
    peer_ip = _normalize_valid_ip(peer_raw) or (peer_raw if peer_raw in {"localhost"} else "0.0.0.0")
    if peer_ip in _trusted_proxy_hosts() or peer_raw in _trusted_proxy_hosts():
        for header_name in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip"):
            raw_header = request.headers.get(header_name, "")
            if not raw_header:
                continue
            for part in raw_header.split(","):
                normalized = _normalize_valid_ip(part)
                if normalized:
                    return normalized
    return peer_ip if peer_ip != "localhost" else "127.0.0.1"


def format_counter_ip(ip_address: str) -> str:
    cleaned = (ip_address or "0.0.0.0").strip() or "0.0.0.0"
    if len(cleaned) <= 16:
        return cleaned
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:13]
    return f"v6:{digest}"


def is_non_human_visit(request: Request) -> bool:
    for header_name in ("purpose", "sec-purpose", "x-purpose"):
        purpose_val = request.headers.get(header_name, "").lower()
        if "prefetch" in purpose_val or "preview" in purpose_val:
            return True
    if request.headers.get("next-router-prefetch") or request.headers.get("x-middleware-prefetch"):
        return True
    user_agent = request.headers.get("user-agent", "")
    if user_agent and BOT_USER_AGENT_RE.search(user_agent):
        return True
    return False


def allow_visit_heartbeat(client_ip: str, now_monotonic: float | None = None) -> bool:
    now = now_monotonic if now_monotonic is not None else time.monotonic()
    cutoff = now - 60.0
    with _visit_attempts_lock:
        if len(_visit_attempts) > 2048:
            stale_keys = [
                key for key, timestamps in _visit_attempts.items()
                if not timestamps or timestamps[-1] <= cutoff
            ]
            for key in stale_keys:
                _visit_attempts.pop(key, None)
        recent = [ts for ts in _visit_attempts.get(client_ip, []) if ts > cutoff]
        if len(recent) >= 30:
            _visit_attempts[client_ip] = recent
            return False
        recent.append(now)
        _visit_attempts[client_ip] = recent
        return True


def resolve_visit_session_id(cookie_value: str | None, payload_session_id: str | None = None) -> str:
    for candidate in (cookie_value or "", payload_session_id or ""):
        normalized = candidate.strip().lower()
        if VISIT_SESSION_RE.fullmatch(normalized):
            return normalized
    return secrets.token_hex(16)


def record_public_visit(client_ip: str, session_id: str, now_ts: int | None = None) -> dict[str, Any]:
    now = int(now_ts if now_ts is not None else time.time())
    counter_ip = format_counter_ip(client_ip)
    online_ip = (client_ip or "0.0.0.0").strip()[:255] or "0.0.0.0"
    counter_tbl = table("counter")
    online_tbl = table("user_online")

    try:
        with connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"SELECT 1 AS hit FROM {counter_tbl} WHERE `ip` = %s AND `tm` > %s LIMIT 1",
                    (counter_ip, now - VISIT_COUNTER_LOCK_SECONDS),
                )
                counted_visit = cursor.fetchone() is None
                if counted_visit:
                    cursor.execute(
                        f"INSERT INTO {counter_tbl} (`tm`, `ip`) VALUES (%s, %s)",
                        (now, counter_ip),
                    )
                    inserted_id = int(cursor.lastrowid or 0)
                    cutoff_id = inserted_id + 1 - VISIT_COUNTER_MAX_RECORDS
                    if cutoff_id > 0:
                        cursor.execute(
                            f"DELETE FROM {counter_tbl} WHERE `id` < %s",
                            (cutoff_id,),
                        )

                cursor.execute(
                    f"SELECT 1 AS hit FROM {online_tbl} WHERE `session` = %s LIMIT 1",
                    (session_id,),
                )
                if cursor.fetchone() is None:
                    cursor.execute(
                        f"INSERT INTO {online_tbl} (`session`, `time`, `ip`) VALUES (%s, %s, %s)",
                        (session_id, now, online_ip),
                    )
                else:
                    cursor.execute(
                        f"UPDATE {online_tbl} SET `time` = %s, `ip` = %s WHERE `session` = %s",
                        (now, online_ip, session_id),
                    )

                cursor.execute(
                    f"DELETE FROM {online_tbl} WHERE `time` < %s",
                    (now - ONLINE_WINDOW_SECONDS,),
                )
            conn.commit()
    except HTTPException:
        raise
    except pymysql.MySQLError as error:
        raise HTTPException(status_code=503, detail="Visit statistics could not be stored") from error

    return {
        "success": True,
        "tracked": True,
        "counted_visit": counted_visit,
        "session_id": session_id,
    }


@app.post("/api/public/visit")
def track_public_visit(request: Request, payload: VisitTrackRequest | None = None) -> JSONResponse:
    if is_non_human_visit(request):
        return JSONResponse(content={"success": True, "tracked": False})

    client_ip = resolve_client_ip(request)
    if not allow_visit_heartbeat(client_ip):
        return JSONResponse(content={"success": True, "tracked": False})

    session_id = resolve_visit_session_id(
        request.cookies.get(VISIT_SESSION_COOKIE),
        payload.session_id if payload else None,
    )
    result = record_public_visit(client_ip=client_ip, session_id=session_id)
    response = JSONResponse(content=result)
    is_secure = (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower() == "https"
    )
    response.set_cookie(
        key=VISIT_SESSION_COOKIE,
        value=session_id,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/",
    )
    return response


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"service": "titkul-public-site-api", "status": "ok", "database_configured": database_configured()}


@app.get("/api/public/home")
def home(view: str = Query(default="landing", pattern="^(landing|current)$"), lang: str = Query(default="vi", pattern="^(vi|en)$"), site: str = Query(default="main", pattern=SITE_QUERY_PATTERN)) -> dict[str, Any]:
    title = localized_column("tenvi", "tenen", lang)
    summary = localized_column("motavi", "motaen", lang)
    with connection() as conn:
        with conn.cursor() as cursor:
            if site == "main":
                cursor.execute(
                    f"SELECT {product_select(lang)} FROM {table('product')} WHERE type=%s AND hienthi>0 AND noibat>0 ORDER BY stt, id DESC LIMIT 0, 12",
                    ("san-pham",),
                )
                products = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
            else:
                products = []
            site_sql, site_params = news_site_clause(site)
            if site in {"mamnon", "phothong"}:
                dedicated_cs_type = f"case-study-{site}"
                cursor.execute(
                    f"SELECT id, type, {title} AS title, tenkhongdauvi AS slug_vi, {summary} AS summary, photo, ngaytao AS created_at, noibat AS featured FROM {table('news')} WHERE ((type IN ('tin-tuc', 'dich-vu', 'huong-dan', 'tinh-nang'){site_sql}) OR type=%s) AND hienthi>0 AND noibat>0 ORDER BY stt, id DESC LIMIT 0, 24",
                    (*site_params, dedicated_cs_type),
                )
            else:
                news_types = ("tin-tuc", "dich-vu", "huong-dan", "tinh-nang", "case-study")
                placeholders = ",".join(["%s"] * len(news_types))
                cursor.execute(
                    f"SELECT id, type, {title} AS title, tenkhongdauvi AS slug_vi, {summary} AS summary, photo, ngaytao AS created_at, noibat AS featured FROM {table('news')} WHERE type IN ({placeholders}) AND hienthi>0 AND noibat>0{site_sql} ORDER BY stt, id DESC LIMIT 0, 24",
                    (*news_types, *site_params),
                )
            articles = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(products, "product", PUBLIC_PRODUCT_IMAGE_FALLBACK)
    normalize_image_rows(articles, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {"view": view, "lang": lang, "products": products, "articles": articles}


@app.get("/api/public/products")
def list_products(lang: str = Query(default="vi", pattern="^(vi|en)$"), page: int = Query(default=1, ge=1), limit: int = Query(default=12, ge=1, le=60)) -> dict[str, Any]:
    select = product_select(lang)
    offset = (page - 1) * limit
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table('product')} WHERE type=%s AND hienthi>0", ("san-pham",))
            total = int(cursor.fetchone()["total"])
            cursor.execute(f"SELECT {select} FROM {table('product')} WHERE type=%s AND hienthi>0 ORDER BY stt, id DESC LIMIT %s OFFSET %s", ("san-pham", limit, offset))
            items = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(items, "product", PUBLIC_PRODUCT_IMAGE_FALLBACK)
    return {"items": items, "page": page, "limit": limit, "total": total}


@app.get("/api/public/products/by-slug/{slug}")
def get_product(slug: str, lang: str = Query(default="vi", pattern="^(vi|en)$")) -> dict[str, Any]:
    select = product_select(lang)
    slug_column = localized_column("tenkhongdauvi", "tenkhongdauen", lang)
    product = one(f"SELECT {select} FROM {table('product')} WHERE {slug_column}=%s AND type=%s AND hienthi>0 LIMIT 1", (slug, "san-pham"))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product["photo"] = public_image_path(product.get("photo"), "product", PUBLIC_PRODUCT_MEDIA_FALLBACK)
    gallery_title = localized_column("tenvi", "tenen", lang)
    images = rows(f"SELECT photo, {gallery_title} AS title, link_video, taptin FROM {table('gallery')} WHERE id_photo=%s AND com='product' AND type='san-pham' AND kind='man' AND val='san-pham' AND hienthi>0 ORDER BY stt, id DESC", (product["id"],))
    videos = rows(f"SELECT {gallery_title} AS title, link_video FROM {table('gallery')} WHERE id_photo=%s AND com='product' AND type='san-pham' AND kind='man' AND val='video' AND hienthi>0 ORDER BY stt, id DESC", (product["id"],))
    photo_title = localized_column("tenvi", "tenen", lang)
    photo_summary = localized_column("motavi", "motaen", lang)
    capabilities = rows(f"SELECT id, {photo_title} AS title, {photo_summary} AS description, photo FROM {table('photo')} WHERE type='chuc-nang' AND link=%s AND act<>'photo_static' AND hienthi>0 ORDER BY stt, id DESC", (product["slug_vi"],))
    highlights = rows(f"SELECT id, {photo_title} AS title, photo FROM {table('photo')} WHERE type='tinh-nang-sp' AND link=%s AND act<>'photo_static' AND hienthi>0 ORDER BY stt, id DESC", (product["slug_vi"],))
    benefits = rows(f"SELECT id, {photo_title} AS title, {photo_summary} AS description, photo FROM {table('photo')} WHERE type='loi-ich' AND link=%s AND act<>'photo_static' AND hienthi>0 ORDER BY stt, id DESC", (product["slug_vi"],))
    guide_list = one(f"SELECT id FROM {table('news_list')} WHERE tenkhongdauvi=%s AND type='huong-dan' AND hienthi>0 LIMIT 1", (f"hdsd-{product['slug_vi']}",))
    guides = []
    if guide_list:
        guides = rows(f"SELECT id, {photo_title} AS title, tenkhongdauvi AS slug_vi, photo FROM {table('news')} WHERE id_list=%s AND type='huong-dan' AND hienthi>0 ORDER BY stt, id DESC", (guide_list["id"],))
    normalize_image_rows(images, "product", PUBLIC_PRODUCT_MEDIA_FALLBACK)
    normalize_image_rows(capabilities, "photo", "")
    normalize_image_rows(highlights, "photo", "")
    normalize_image_rows(benefits, "photo", "")
    normalize_image_rows(guides, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {
        "item": product,
        "gallery": images,
        "videos": videos,
        "detail_content": {
            "capabilities": capabilities,
            "highlights": highlights,
            "benefits": benefits,
            "guides": guides,
        },
    }


_DEDICATED_CASE_STUDY_BY_SITE = {
    "mamnon": "case-study-mamnon",
    "phothong": "case-study-phothong",
}


def _list_dedicated_case_studies_impl(case_type: str, site_code: str, lang: str, page: int, limit: int) -> dict[str, Any]:
    select = article_select(lang)
    offset = (page - 1) * limit
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table('news')} WHERE type=%s AND hienthi>0", (case_type,))
            total = int(cursor.fetchone()["total"])
            cursor.execute(
                f"SELECT {select} FROM {table('news')} WHERE type=%s AND hienthi>0 ORDER BY stt, id DESC LIMIT %s OFFSET %s",
                (case_type, limit, offset),
            )
            items = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(items, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {"items": items, "page": page, "limit": limit, "total": total, "type": case_type, "site": site_code}


def _get_dedicated_case_study_impl(case_type: str, slug: str, lang: str) -> dict[str, Any]:
    select = article_select(lang)
    slug_column = localized_column("tenkhongdauvi", "tenkhongdauen", lang)
    item = one(f"SELECT {select} FROM {table('news')} WHERE {slug_column}=%s AND type=%s AND hienthi>0 LIMIT 1", (slug, case_type))
    if item is None:
        raise HTTPException(status_code=404, detail=f"{case_type} not found")
    item["photo"] = public_image_path(item.get("photo"), "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    gallery_title = localized_column("tenvi", "tenen", lang)
    gallery = rows(
        f"SELECT photo, {gallery_title} AS title, link_video, taptin, val FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND hienthi>0 ORDER BY stt, id DESC",
        (item["id"], case_type),
    )
    videos = rows(
        f"SELECT photo, {gallery_title} AS title, link_video, taptin, val FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND val='video' AND hienthi>0 ORDER BY stt, id DESC",
        (item["id"], case_type),
    )
    stats = rows(
        f"SELECT {gallery_title} AS title, link_video FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND val='stats' AND hienthi>0 ORDER BY stt, id ASC LIMIT 4",
        (item["id"], case_type),
    )
    quote = one(
        f"SELECT {gallery_title} AS title, link_video FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND val='quote' AND hienthi>0 ORDER BY stt, id ASC LIMIT 1",
        (item["id"], case_type),
    )
    related = rows(
        f"SELECT {select} FROM {table('news')} WHERE id<>%s AND type=%s AND hienthi>0 ORDER BY stt, id DESC LIMIT 3",
        (item["id"], case_type),
    )
    normalize_image_rows(gallery, "news", item["photo"])
    normalize_image_rows(videos, "news", item["photo"])
    normalize_image_rows(related, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {"item": item, "gallery": gallery, "videos": videos, "stats": stats, "quote": quote, "related": related}


@app.get("/api/public/mamnon/case-studies")
def list_mamnon_public_case_studies(
    lang: str = Query(default="vi", pattern="^(vi|en)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=6, ge=1, le=60),
) -> dict[str, Any]:
    return _list_dedicated_case_studies_impl("case-study-mamnon", "mamnon", lang=lang, page=page, limit=limit)


@app.get("/api/public/mamnon/case-studies/by-slug/{slug}")
def get_mamnon_public_case_study(
    slug: str,
    lang: str = Query(default="vi", pattern="^(vi|en)$"),
) -> dict[str, Any]:
    return _get_dedicated_case_study_impl("case-study-mamnon", slug=slug, lang=lang)


@app.get("/api/public/phothong/case-studies")
def list_phothong_public_case_studies(
    lang: str = Query(default="vi", pattern="^(vi|en)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=6, ge=1, le=60),
) -> dict[str, Any]:
    return _list_dedicated_case_studies_impl("case-study-phothong", "phothong", lang=lang, page=page, limit=limit)


@app.get("/api/public/phothong/case-studies/by-slug/{slug}")
def get_phothong_public_case_study(
    slug: str,
    lang: str = Query(default="vi", pattern="^(vi|en)$"),
) -> dict[str, Any]:
    return _get_dedicated_case_study_impl("case-study-phothong", slug=slug, lang=lang)


# ---------------------------------------------------------------------------
# Per-website HDSD (user guides) managed in Sota as `guide-main`,
# `guide-mamnon`, `guide-phothong`. Column mapping: diachi=product,
# nghenghiep=audience, link=external URL, video=uploaded PDF in upload/file.
# ---------------------------------------------------------------------------
SITE_GUIDE_TYPES = {"main": "guide-main", "mamnon": "guide-mamnon", "phothong": "guide-phothong"}
SITE_GUIDE_PRODUCTS = {"website", "miniapp", "h2school", "hdschool"}


def _site_guide_format(link: str, filename: str, title: str = "") -> str:
    if filename:
        return "PDF"
    lower = link.lower().split("?")[0]
    if "video" in title.lower() or "youtube.com" in lower or "youtu.be" in lower or lower.endswith((".mp4", ".webm", ".mov")):
        return "Video"
    if lower.endswith(".pdf") or "drive.google.com/file/" in lower:
        return "PDF"
    if lower.endswith((".doc", ".docx")) or "docs.google.com/document" in lower:
        return "Word"
    return "Tài liệu"


@app.get("/api/public/site-guides")
def list_site_guides(
    site: str = Query(default="main", pattern=SITE_QUERY_PATTERN),
    lang: str = Query(default="vi", pattern="^(vi|en)$"),
) -> dict[str, Any]:
    guide_type = SITE_GUIDE_TYPES[site]
    title = localized_column("tenvi", "tenen", lang)
    summary = localized_column("motavi", "motaen", lang)
    items = rows(
        f"SELECT id, {title} AS title, {summary} AS summary, photo, diachi AS product, nghenghiep AS audience, link, video AS filename "
        f"FROM {table('news')} WHERE type=%s AND hienthi>0 ORDER BY stt, id DESC LIMIT 200",
        (guide_type,),
    )
    result: list[dict[str, Any]] = []
    for row in items:
        product = str(row.get("product") or "").strip().lower()
        if product not in SITE_GUIDE_PRODUCTS:
            continue
        link = str(row.get("link") or "").strip()
        filename = str(row.get("filename") or "").strip()
        file_ok = bool(filename) and public_guide_file_exists(filename)
        if file_ok:
            href = f"/public-media/site-guides/{int(row['id'])}"
        elif re.match(r"^https?://", link, re.IGNORECASE):
            href = link
        else:
            continue
        guide_title = html.unescape(str(row.get("title") or "")).strip() or "Tài liệu hướng dẫn"
        result.append({
            "id": int(row["id"]),
            "title": guide_title,
            "summary": html.unescape(str(row.get("summary") or "")).strip(),
            "photo": public_image_path(row.get("photo"), "news", "") if row.get("photo") else "",
            "product": product,
            "audience": str(row.get("audience") or "").strip() or "Tài liệu chung",
            "href": href,
            "format": _site_guide_format(link if not file_ok else "", filename if file_ok else "", guide_title),
        })
    return {"items": result, "site": site, "type": guide_type}


@app.get("/api/public/site-guides/{guide_id}/file")
def get_site_guide_file(guide_id: int = ApiPath(ge=1)) -> FileResponse:
    row = one(
        f"SELECT video AS filename FROM {table('news')} WHERE id=%s AND type IN ('guide-main','guide-mamnon','guide-phothong') AND hienthi>0 LIMIT 1",
        (guide_id,),
    )
    filename = str((row or {}).get("filename") or "").strip()
    file_path = resolve_public_guide_file(filename) if filename else None
    if file_path is None:
        raise HTTPException(status_code=404, detail="Guide file not found")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(file_path.name)}", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/api/public/articles")
def list_articles(type: str = Query(min_length=2, max_length=40), lang: str = Query(default="vi", pattern="^(vi|en)$"), page: int = Query(default=1, ge=1), limit: int = Query(default=6, ge=1, le=60), site: str = Query(default="main", pattern=SITE_QUERY_PATTERN)) -> dict[str, Any]:
    if type in {"case-study-mamnon", "case-study-phothong"}:
        expected_site = "mamnon" if type == "case-study-mamnon" else "phothong"
        if site != expected_site:
            raise HTTPException(status_code=404, detail=f"{type} is isolated to site={expected_site}")
        return _list_dedicated_case_studies_impl(type, expected_site, lang=lang, page=page, limit=limit)
    if site in _DEDICATED_CASE_STUDY_BY_SITE and type == "case-study":
        return _list_dedicated_case_studies_impl(_DEDICATED_CASE_STUDY_BY_SITE[site], site, lang=lang, page=page, limit=limit)
    if type not in {"tin-tuc", "du-an", "dich-vu", "tinh-nang", "huong-dan", "case-study"}:
        raise HTTPException(status_code=404, detail="Article collection not found")
    select = article_select(lang)
    offset = (page - 1) * limit
    site_sql, site_params = news_site_clause(site)
    floor_clause = case_study_floor(type, site) + site_sql
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table('news')} WHERE type=%s AND hienthi>0{floor_clause}", (type, *site_params))
            total = int(cursor.fetchone()["total"])
            cursor.execute(f"SELECT {select} FROM {table('news')} WHERE type=%s AND hienthi>0{floor_clause} ORDER BY stt, id DESC LIMIT %s OFFSET %s", (type, *site_params, limit, offset))
            items = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(items, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {"items": items, "page": page, "limit": limit, "total": total, "type": type, "site": site}


@app.get("/api/public/articles/by-slug/{slug}")
def get_article(slug: str, type: str = Query(min_length=2, max_length=40), lang: str = Query(default="vi", pattern="^(vi|en)$"), site: str = Query(default="main", pattern=SITE_QUERY_PATTERN)) -> dict[str, Any]:
    if type in {"case-study-mamnon", "case-study-phothong"}:
        expected_site = "mamnon" if type == "case-study-mamnon" else "phothong"
        if site != expected_site:
            raise HTTPException(status_code=404, detail=f"{type} is isolated to site={expected_site}")
        return _get_dedicated_case_study_impl(type, slug=slug, lang=lang)
    if site in _DEDICATED_CASE_STUDY_BY_SITE and type == "case-study":
        return _get_dedicated_case_study_impl(_DEDICATED_CASE_STUDY_BY_SITE[site], slug=slug, lang=lang)
    if type not in {"tin-tuc", "du-an", "dich-vu", "tinh-nang", "huong-dan", "case-study", "video"}:
        raise HTTPException(status_code=404, detail="Article collection not found")
    select = article_select(lang)
    slug_column = localized_column("tenkhongdauvi", "tenkhongdauen", lang)
    site_sql, site_params = news_site_clause(site)
    floor_clause = case_study_floor(type, site) + site_sql
    item = one(f"SELECT {select} FROM {table('news')} WHERE {slug_column}=%s AND type=%s AND hienthi>0{floor_clause} LIMIT 1", (slug, type, *site_params))
    if item is None:
        raise HTTPException(status_code=404, detail="Article not found")
    item["photo"] = public_image_path(item.get("photo"), "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    gallery_title = localized_column("tenvi", "tenen", lang)
    gallery = rows(f"SELECT photo, {gallery_title} AS title, link_video, taptin, val FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND hienthi>0 ORDER BY stt, id DESC", (item["id"], type))
    videos = rows(f"SELECT photo, {gallery_title} AS title, link_video, taptin, val FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND val='video' AND hienthi>0 ORDER BY stt, id DESC", (item["id"], type))
    if type == "huong-dan":
        for attachment in gallery:
            filename = str(attachment.get("taptin") or "").strip()
            if filename:
                attachment["file_available"] = public_guide_file_exists(filename)
    stats = []
    quote = None
    if type == "case-study":
        stats = rows(f"SELECT {gallery_title} AS title, link_video FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type='case-study' AND kind='man' AND val='stats' AND hienthi>0 ORDER BY stt, id ASC LIMIT 4", (item["id"],))
        quote = one(f"SELECT {gallery_title} AS title, link_video FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type='case-study' AND kind='man' AND val='quote' AND hienthi>0 ORDER BY stt, id ASC LIMIT 1", (item["id"],))
    related = rows(
        f"SELECT {select} FROM {table('news')} WHERE id<>%s AND id_list=%s AND type=%s AND hienthi>0{floor_clause} ORDER BY stt, id DESC LIMIT 3",
        (item["id"], item.get("id_list") or 0, type, *site_params),
    )
    normalize_image_rows(gallery, "news", item["photo"])
    normalize_image_rows(videos, "news", item["photo"])
    normalize_image_rows(related, "news", PUBLIC_NEWS_IMAGE_FALLBACK)
    return {"item": item, "gallery": gallery, "videos": videos, "stats": stats, "quote": quote, "related": related}


@app.get("/api/public/guides/{slug}/files/{filename}")
def get_public_guide_file(slug: str, filename: str) -> FileResponse:
    if (
        "/" in filename
        or "\\" in filename
        or filename != Path(filename).name
        or not public_media_path_allowed(filename, allow_documents=True)
        or Path(filename).suffix.lower() not in PUBLIC_DOCUMENT_EXTENSIONS
    ):
        raise HTTPException(status_code=404, detail="Guide file not found")

    article = one(
        f"SELECT id FROM {table('news')} WHERE tenkhongdauvi=%s AND type=%s AND hienthi>0 LIMIT 1",
        (slug, "huong-dan"),
    )
    if article is None:
        raise HTTPException(status_code=404, detail="Guide file not found")

    attachment = one(
        f"SELECT id FROM {table('gallery')} WHERE id_photo=%s AND com='news' AND type=%s AND kind='man' AND hienthi>0 AND taptin=%s LIMIT 1",
        (article["id"], "huong-dan", filename),
    )
    if attachment is None:
        raise HTTPException(status_code=404, detail="Guide file not found")

    file_path = resolve_public_guide_file(filename)
    if file_path is None:
        raise HTTPException(status_code=404, detail="Guide file not found")

    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=filename,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.get("/api/public/pages/{type}")
def get_static_page(type: str = ApiPath(min_length=2, max_length=40), lang: str = Query(default="vi", pattern="^(vi|en)$")) -> dict[str, Any]:
    title = localized_column("tenvi", "tenen", lang)
    summary = localized_column("motavi", "motaen", lang)
    body = localized_column("noidungvi", "noidungen", lang)
    allowed = {"gioi-thieu", "van-ban-phap-ly"}
    if type not in allowed:
        raise HTTPException(status_code=404, detail="Page not found")
    item = one(f"SELECT id, type, {title} AS title, {summary} AS summary, {body} AS body, photo, options FROM {table('static')} WHERE type=%s LIMIT 1", (type,))
    if item is None:
        raise HTTPException(status_code=404, detail="Page not found")
    item["photo"] = public_image_path(item.get("photo"), "news", PUBLIC_STATIC_IMAGE_FALLBACK)
    return {"item": item}


@app.get("/api/public/videos")
def list_videos(lang: str = Query(default="vi", pattern="^(vi|en)$"), page: int = Query(default=1, ge=1), limit: int = Query(default=10, ge=1, le=60)) -> dict[str, Any]:
    offset = (page - 1) * limit
    video_title = localized_column("tenvi", "tenen", lang)
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table('news')} WHERE type=%s AND hienthi>0 AND tenvi<>%s", ("video", "Hướng dẫn thanh toán học phí trên Ứng dụng HDSchool"))
            total = int(cursor.fetchone()["total"]) + 1
            cursor.execute(f"SELECT id, {video_title} AS title, video, photo FROM {table('news')} WHERE type=%s AND hienthi>0 AND tenvi<>%s ORDER BY stt, id DESC LIMIT %s OFFSET %s", ("video", "Hướng dẫn thanh toán học phí trên Ứng dụng HDSchool", max(limit - 1, 1) if page == 1 else limit, max(offset - 1, 0) if page > 1 else 0))
            items = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(items, "news", PUBLIC_VIDEO_IMAGE_FALLBACK)
    if page == 1:
        items.insert(0, {"title": "Giới thiệu công ty TitKul", "video": "https://drive.google.com/file/d/1HtgEjqED1LygDM6dpWxcXKCqA0ssngM8/view?usp=sharing", "photo": "/assets/images/titkul/titkul-company-logo.png", "featured": True})
    return {"items": items, "page": page, "limit": limit, "total": total}


@app.get("/api/public/search")
def search_products(q: str = Query(min_length=1, max_length=120), lang: str = Query(default="vi", pattern="^(vi|en)$"), page: int = Query(default=1, ge=1)) -> dict[str, Any]:
    title = localized_column("tenvi", "tenen", lang)
    normalized = f"%{q.strip()}%"
    offset = (page - 1) * 20
    select = product_select(lang)
    with connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table('product')} WHERE ({title} LIKE %s OR tenkhongdauvi LIKE %s OR tenkhongdauen LIKE %s) AND hienthi>0", (normalized, normalized, normalized))
            total = int(cursor.fetchone()["total"])
            cursor.execute(f"SELECT {select} FROM {table('product')} WHERE ({title} LIKE %s OR tenkhongdauvi LIKE %s OR tenkhongdauen LIKE %s) AND hienthi>0 ORDER BY stt, id DESC LIMIT 20 OFFSET %s", (normalized, normalized, normalized, offset))
            items = [{key: json_value(value) for key, value in row.items()} for row in cursor.fetchall()]
    normalize_image_rows(items, "product", PUBLIC_PRODUCT_IMAGE_FALLBACK)
    return {"items": items, "page": page, "limit": 20, "total": total, "query": q}


@app.get("/api/public/config")
def public_config() -> dict[str, Any]:
    setting = one("SELECT hotline, zalo FROM `titkul_public_api_config` LIMIT 1") or {}
    hotline = str(setting.get("hotline") or "").strip()[:40]
    zalo = str(setting.get("zalo") or "").strip()[:40]
    return {
        "recaptcha_active": os.getenv("PUBLIC_RECAPTCHA_ACTIVE", "false").lower() == "true",
        "recaptcha_site_key": os.getenv("PUBLIC_RECAPTCHA_SITE_KEY", ""),
        "hotline": hotline,
        "zalo": zalo,
    }


def enforce_contact_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    cutoff = now - 900
    with _contact_attempts_lock:
        recent = [item for item in _contact_attempts.get(client_ip, []) if item > cutoff]
        if len(recent) >= 5:
            raise HTTPException(status_code=429, detail="Please wait before sending another contact request")
        recent.append(now)
        _contact_attempts[client_ip] = recent


def enforce_registration_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    cutoff = now - 900
    with _registration_attempts_lock:
        recent = [item for item in _registration_attempts.get(client_ip, []) if item > cutoff]
        if len(recent) >= 5:
            raise HTTPException(status_code=429, detail="Vui lòng chờ trước khi gửi phiếu tiếp theo")
        recent.append(now)
        _registration_attempts[client_ip] = recent


def _escaped_submission_text(value: str) -> str:
    return html.escape(value.strip(), quote=True)


REGISTRATION_SERVICES = (
    "Hệ thống điểm danh bằng Camera AI",
    "Kiểm soát ra vào / an ninh cổng trường",
    "Quản lý học sinh, hồ sơ học tập",
    "Quản lý nhân sự, cán bộ - giáo viên",
    "Cổng thông tin điện tử nhà trường",
    "Thông báo, liên lạc phụ huynh - nhà trường",
    "Khác",
)
CONSULTATION_METHODS = (
    "Gọi điện tư vấn",
    "Gặp trực tiếp / khảo sát tại đơn vị",
    "Demo trực tuyến",
    "Gửi báo giá qua email",
)
TRAINING_SERVICES = (*REGISTRATION_SERVICES[:-1], "Truy xuất nguồn gốc")


def build_registration_newsletter(payload: RegistrationRequest, created_at: int | None = None) -> dict[str, Any]:
    donvi = _escaped_submission_text(payload.donvi)
    daidien = _escaped_submission_text(payload.daidien)
    chucvu = _escaped_submission_text(payload.chucvu)
    diachi = _escaped_submission_text(payload.diachi)
    dienthoai = _escaped_submission_text(payload.dienthoai)
    email = _escaped_submission_text(payload.email)
    counts = (
        ("Số lượng học sinh", payload.soluong_hocsinh),
        ("Số lượng cán bộ, giáo viên", payload.soluong_canbo),
        ("Số điểm/cổng cần lắp camera", payload.soluong_camera),
        ("Số cơ sở / chi nhánh", payload.soluong_coso),
    )
    services = [_escaped_submission_text(item) for item in payload.dichvu if item in REGISTRATION_SERVICES]
    other_service = _escaped_submission_text(payload.dichvu_khac)
    if "Khác" in services:
        index = services.index("Khác")
        services[index] = "Khác" + (f": {other_service}" if other_service else "")
    methods = [_escaped_submission_text(item) for item in payload.hinhthuc if item in CONSULTATION_METHODS]

    content = "[PHIẾU ĐĂNG KÝ QR]\n"
    if chucvu:
        content += f"Chức vụ: {chucvu}\n"
    count_lines = [f"{label}: {_escaped_submission_text(value)}" for label, value in counts if value]
    if count_lines:
        content += "\n— QUY MÔ ĐƠN VỊ —\n" + "\n".join(count_lines) + "\n"
    if services:
        content += "\n— DỊCH VỤ QUAN TÂM —\n- " + "\n- ".join(services) + "\n"
    if methods:
        content += "\n— HÌNH THỨC TƯ VẤN MONG MUỐN —\n- " + "\n- ".join(methods) + "\n"
    note = _escaped_submission_text(payload.ghichu)
    if note:
        content += "\n— GHI CHÚ THÊM —\n" + note + "\n"

    return {
        "ten": daidien,
        "dienthoai": dienthoai,
        "email": email,
        "diachi": diachi,
        "chude": donvi,
        "noidung": content,
        "type": "dang-ky-tu-van",
        "ngaytao": created_at or int(datetime.now().timestamp()),
        "stt": 1,
        "tinhtrang": 0,
        "hienthi": 0,
    }


def build_training_newsletter(payload: TrainingRequest, created_at: int | None = None) -> dict[str, Any]:
    donvi = _escaped_submission_text(payload.donvi)
    daidien = _escaped_submission_text(payload.daidien)
    chucvu = _escaped_submission_text(payload.chucvu)
    diachi = _escaped_submission_text(payload.diachi)
    dienthoai = _escaped_submission_text(payload.dienthoai)
    hocsinh = _escaped_submission_text(payload.soluong_hocsinh)
    canbo = _escaped_submission_text(payload.soluong_canbo)
    date_text = date.fromisoformat(payload.thoigian_taphuan).strftime("%d/%m/%Y")
    services = [_escaped_submission_text(item) for item in payload.dichvu if item in TRAINING_SERVICES]

    content = "[PHIẾU ĐĂNG KÝ TẬP HUẤN QR]\n"
    content += f"Chức vụ: {chucvu}\n"
    content += "\n— QUY MÔ ĐƠN VỊ —\n"
    content += f"Số lượng học sinh: {hocsinh}\n"
    content += f"Số lượng cán bộ, giáo viên: {canbo}\n"
    if services:
        content += "\n— DỊCH VỤ QUAN TÂM —\n- " + "\n- ".join(services) + "\n"
    content += "\n— THỜI GIAN TẬP HUẤN MONG MUỐN —\n" + date_text + "\n"
    note = _escaped_submission_text(payload.ghichu)
    if note:
        content += "\n— GHI CHÚ THÊM —\n" + note + "\n"

    return {
        "ten": daidien,
        "dienthoai": dienthoai,
        "email": "",
        "diachi": diachi,
        "chude": donvi,
        "noidung": content,
        "type": "dang-ky-tap-huan",
        "ngaytao": created_at or int(datetime.now().timestamp()),
        "stt": 1,
        "tinhtrang": 0,
        "hienthi": 0,
    }


def insert_public_newsletter(data: dict[str, Any]) -> None:
    try:
        with connection() as conn:
            with conn.cursor() as cursor:
                columns = ", ".join(f"`{column}`" for column in data)
                values = ", ".join(["%s"] * len(data))
                cursor.execute(f"INSERT INTO {table('newsletter')} ({columns}) VALUES ({values})", tuple(data.values()))
            conn.commit()
    except HTTPException:
        raise
    except pymysql.MySQLError as error:
        raise HTTPException(status_code=503, detail="Phiếu đăng ký chưa thể được lưu") from error


def notify_public_newsletter(data: dict[str, Any], subject: str) -> None:
    host = os.getenv("PUBLIC_SMTP_HOST", "").strip()
    recipient = os.getenv("PUBLIC_ADMIN_EMAIL", "").strip()
    sender = os.getenv("PUBLIC_SMTP_SENDER", "").strip() or os.getenv("PUBLIC_SMTP_USER", "").strip()
    if not host or not recipient or not sender:
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    if data.get("email"):
        message["Reply-To"] = data["email"]
    message.set_content(
        "Bạn nhận được một phiếu đăng ký mới từ website TITKUL.\n\n"
        f"Đơn vị: {data.get('chude', '')}\n"
        f"Người đại diện: {data.get('ten', '')}\n"
        f"Điện thoại: {data.get('dienthoai', '')}\n"
        f"Email: {data.get('email', '')}\n"
        f"Địa chỉ: {data.get('diachi', '')}\n\n"
        f"{data.get('noidung', '')}"
    )
    port = int(os.getenv("PUBLIC_SMTP_PORT", "587"))
    username = os.getenv("PUBLIC_SMTP_USER", "").strip()
    password = os.getenv("PUBLIC_SMTP_PASSWORD", "")
    use_ssl = os.getenv("PUBLIC_SMTP_SSL", "false").lower() == "true"
    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=8, context=ssl.create_default_context()) as client:
                if username:
                    client.login(username, password)
                client.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=8) as client:
                client.ehlo()
                if os.getenv("PUBLIC_SMTP_STARTTLS", "true").lower() == "true":
                    client.starttls(context=ssl.create_default_context())
                    client.ehlo()
                if username:
                    client.login(username, password)
                client.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError):
        # The legacy handlers also treat notification mail as best-effort.
        return


@app.post("/api/public/registration", status_code=201)
def create_registration(payload: RegistrationRequest, request: Request) -> dict[str, Any]:
    if payload.website:
        return {"success": True, "message": "Gửi phiếu đăng ký thành công!"}
    client_ip = resolve_client_ip(request) if request.client else "unknown"
    enforce_registration_rate_limit(client_ip)
    data = build_registration_newsletter(payload)
    insert_public_newsletter(data)
    notify_public_newsletter(data, "Phiếu đăng ký dịch vụ TITKUL (QR)")
    return {"success": True, "message": "Gửi phiếu đăng ký thành công! Chúng tôi sẽ liên hệ quý Thầy/Cô trong thời gian sớm nhất."}


@app.post("/api/public/training-registration", status_code=201)
def create_training_registration(payload: TrainingRequest, request: Request) -> dict[str, Any]:
    if payload.website:
        return {"success": True, "message": "Gửi phiếu đăng ký tập huấn thành công!"}
    client_ip = resolve_client_ip(request) if request.client else "unknown"
    enforce_registration_rate_limit(client_ip)
    data = build_training_newsletter(payload)
    insert_public_newsletter(data)
    notify_public_newsletter(data, "Phiếu đăng ký tập huấn TITKUL (QR)")
    return {"success": True, "message": "Gửi phiếu đăng ký tập huấn thành công! Chúng tôi sẽ chủ động liên hệ để xác nhận lịch tập huấn."}


@app.post("/api/public/contact", status_code=201)
def create_contact(payload: ContactRequest, request: Request) -> dict[str, Any]:
    client_ip = resolve_client_ip(request) if request.client else "unknown"
    enforce_contact_rate_limit(client_ip)
    captcha_active = os.getenv("PUBLIC_RECAPTCHA_ACTIVE", "false").lower() == "true"
    if captcha_active:
        token = payload.captcha_token
        secret = os.getenv("PUBLIC_RECAPTCHA_SECRET", "")
        verify_url = os.getenv("PUBLIC_RECAPTCHA_VERIFY_URL", "https://www.google.com/recaptcha/api/siteverify")
        if not token or not secret or not verify_url.startswith("https://"):
            raise HTTPException(status_code=400, detail="Captcha verification is unavailable")
        try:
            verification = httpx.post(verify_url, data={"secret": secret, "response": token, "remoteip": client_ip}, timeout=5.0)
            verification.raise_for_status()
            captcha_result = verification.json()
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(status_code=503, detail="Captcha verification is unavailable") from error
        if not captcha_result.get("success"):
            raise HTTPException(status_code=400, detail="Captcha verification failed")
    data = {
        "ten": payload.ten,
        "diachi": payload.diachi,
        "dienthoai": payload.dienthoai,
        "email": payload.email,
        "tieude": payload.tieude,
        "noidung": payload.noidung,
        "linhvuc": ", ".join(payload.linhvuc),
        "ngaytao": int(datetime.now().timestamp()),
        "type": "contact",
        "stt": 1,
    }
    try:
        with connection() as conn:
            with conn.cursor() as cursor:
                columns = ", ".join(f"`{column}`" for column in data)
                values = ", ".join(["%s"] * len(data))
                cursor.execute(f"INSERT INTO {table('contact')} ({columns}) VALUES ({values})", tuple(data.values()))
            conn.commit()
    except HTTPException:
        raise
    except pymysql.MySQLError as error:
        raise HTTPException(status_code=503, detail="Contact request could not be stored") from error
    return {"success": True}
