from __future__ import annotations

import asyncio
import base64
import calendar
from concurrent.futures import ThreadPoolExecutor
import copy
import html
import hashlib
import hmac
import inspect
import io
import ipaddress
import json
import math
import mimetypes
import os
import queue
import re
import secrets
import smtplib
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import warnings
import zipfile
from contextlib import asynccontextmanager, contextmanager
import email.utils
from datetime import date, datetime, time as time_value, timedelta
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from threading import Lock
from typing import Any, Callable, Iterator

import anyio.to_thread
import pymysql
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from pymysql.cursors import DictCursor
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as StarletteUploadFile
from starlette.responses import HTMLResponse, StreamingResponse
from elfinder_api import create_elfinder_router
from ai_provider import (
    generate_text, get_ai_settings, get_onesignal_credentials, get_onesignal_settings, list_models, public_ai_settings,
    save_ai_settings, save_onesignal_settings,
)
from qr_code import render_qr_png
from smtp_service import (
    get_smtp_settings,
    is_valid_single_email,
    open_smtp_client,
    public_smtp_settings,
    save_smtp_settings,
    send_individual_emails,
)
from social_media_storage import (
    R2StorageConfigurationError,
    R2StorageUploadError,
    build_r2_public_media_url,
    ensure_16x9_image_bytes,
    get_r2_storage_config,
    upload_media_to_r2,
)
import thumb_service as _thumb_service
from thumb_service import (
    ALL_THUMB_BUCKETS,
    IMAGE_PROCESS_SEMAPHORE,
    PRIVATE_THUMB_BUCKETS,
    THUMB_IMAGE_EXTENSIONS,
    THUMB_OUTPUT_FORMATS,
    build_thumb_cache_key,
    if_none_match_matches,
    image_process_guard,
    lstat_regular_file,
    parse_thumb_spec,
    parse_watermark_query,
    read_cached_thumb_bytes,
    read_regular_file_nofollow,
    render_thumbnail_bytes,
    resolve_thumb_cache_dir,
    thumb_singleflight_lock,
    write_cached_thumb_bytes,
)
from module_config import GUIDE_AUDIENCES, GUIDE_SITE_TYPES, NEWS_CONFIG, PRODUCT_CONFIG, PUBLIC_SITE_CODES, SEOPAGE_CONFIG, STATIC_CONFIG, build_admin_module_config
from rich_html import decode_legacy_entity_html, normalize_cke_html
from social_publishing import create_social_publishing_router
from social_security import register_social_exception_handlers


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(Path(__file__).with_name(".env"))


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default)


TABLES = frozenset(
    "city contact counter danhgia district excel gallery lang member news news_cat "
    "news_item news_list news_sub newsletter order order_detail permission "
    "permission_group photo product product_brand product_cat product_doday "
    "product_item product_list product_mau product_size product_sub pushonesignal "
    "seo seopage setting social_account_daily_metrics social_accounts social_audit_logs "
    "social_jobs social_oauth_states social_post_daily_metrics social_post_targets "
    "social_posts social_share_packages "
    "static status street tags user user_limit user_log "
    "user_online wards".split()
)
READ_ONLY_TABLES = frozenset({"counter", "user_log", "user_online", "user_limit"})
# Mirrors the Sota feature switches currently set in libraries/config-type.php.
DISABLED_RESOURCES = frozenset({"permission", "permission_group", "tags"})
GENERIC_ACCOUNT_RESOURCES = frozenset({"user", "member"})
SCOPED_ONLY_RESOURCES = frozenset({
    "contact", "newsletter", "gallery", "setting", "static", "seopage", "photo", "seo", "danhgia",
    "social_accounts", "social_posts", "social_post_targets", "social_jobs",
    "social_oauth_states", "social_share_packages", "social_audit_logs",
    "social_account_daily_metrics", "social_post_daily_metrics",
})
ORDER_RESOURCES = frozenset({"order", "order_detail"})
SENSITIVE_FIELDS = frozenset({
    "password", "password_hash_v2", "login_session", "user_token", "quyen", "maxacnhan"
})
IDENTIFIER = re.compile(r"^[a-zA-Z0-9_]+$")
UPLOAD_ROOT = ROOT / "upload"
AI_RATE_LOCK = Lock()
AI_RATE_LOG: dict[int, list[float]] = {}
EMAIL_RATE_LOCK = Lock()
EMAIL_RATE_LOG: dict[int, list[float]] = {}
RESET_RATE_LOCK = Lock()
RESET_RATE_LOG: dict[str, list[float]] = {}
LOGIN_BURST_LOCK = Lock()
LOGIN_BURST_LOG: dict[str, list[float]] = {}

_INITIAL_IMAGE_PROCESS_SEMAPHORE = IMAGE_PROCESS_SEMAPHORE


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


def _active_image_semaphore() -> threading.BoundedSemaphore:
    if IMAGE_PROCESS_SEMAPHORE is not _INITIAL_IMAGE_PROCESS_SEMAPHORE:
        return IMAGE_PROCESS_SEMAPHORE
    return _thumb_service.IMAGE_PROCESS_SEMAPHORE


HEAVY_TASK_EXECUTOR = ThreadPoolExecutor(
    max_workers=_parse_positive_int_env("SOTA_HEAVY_POOL_WORKERS", 6),
    thread_name_prefix="sota-heavy",
)
HEAVY_AI_SEMAPHORE = threading.BoundedSemaphore(_parse_positive_int_env("SOTA_HEAVY_AI_CONCURRENCY", 4))
HEAVY_IO_SEMAPHORE = threading.BoundedSemaphore(_parse_positive_int_env("SOTA_HEAVY_IO_CONCURRENCY", 6))

LOGIN_CRYPTO_SEMAPHORE = threading.BoundedSemaphore(_parse_positive_int_env("SOTA_LOGIN_CONCURRENCY", 4))
LOGIN_CRYPTO_TIMEOUT_SECONDS = _parse_positive_float_env("SOTA_LOGIN_CRYPTO_TIMEOUT", 5.0)
LOGIN_CRYPTO_BUSY_DETAIL = "Máy chủ đang xử lý nhiều yêu cầu đăng nhập, vui lòng thử lại sau"
LOGIN_TASK_EXECUTOR = ThreadPoolExecutor(
    max_workers=max(8, _parse_positive_int_env("SOTA_LOGIN_CONCURRENCY", 4)),
    thread_name_prefix="sota-login",
)
_LOGIN_CRYPTO_LOCAL = threading.local()


async def _acquire_semaphore_async(
    semaphore: threading.BoundedSemaphore,
    timeout_sec: float,
    busy_detail: str,
    *,
    busy_status_code: int = 503,
) -> None:
    if semaphore.acquire(blocking=False):
        return
    deadline = time.monotonic() + max(0.0, timeout_sec)
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise HTTPException(status_code=busy_status_code, detail=busy_detail)
        await asyncio.sleep(min(0.01, max(0.001, remaining)))
        if semaphore.acquire(blocking=False):
            return


async def run_in_heavy_pool(
    semaphore: threading.BoundedSemaphore,
    timeout_sec: float,
    busy_detail: str,
    fn: Callable[..., Any],
    *args: Any,
    busy_status_code: int = 503,
    executor: ThreadPoolExecutor | None = None,
    mark_local: threading.local | None = None,
) -> Any:
    await _acquire_semaphore_async(
        semaphore,
        timeout_sec,
        busy_detail,
        busy_status_code=busy_status_code,
    )
    target_executor = executor if executor is not None else HEAVY_TASK_EXECUTOR
    sem_id = id(semaphore)

    def _worker() -> Any:
        held_set: set[int] | None = None
        if mark_local is not None:
            held_set = getattr(mark_local, "held", None)
            if held_set is None:
                held_set = set()
                mark_local.held = held_set
            held_set.add(sem_id)
        try:
            return fn(*args)
        finally:
            if held_set is not None:
                held_set.discard(sem_id)
            semaphore.release()

    loop = asyncio.get_running_loop()
    try:
        fut = loop.run_in_executor(target_executor, _worker)
    except BaseException:
        semaphore.release()
        raise
    return await fut


class RequestBodyLimitMiddleware:
    def __init__(self, app: Any, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        raw_length = headers.get(b"content-length", b"")
        if raw_length.isdigit() and int(raw_length) > self.max_bytes:
            await self._reject(send)
            return

        received = 0
        blocked = False
        response_started = False

        async def limited_receive() -> dict[str, Any]:
            nonlocal received, blocked, response_started
            if blocked:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    blocked = True
                    if not response_started:
                        response_started = True
                        await self._reject(send)
                    return {"type": "http.disconnect"}
            return message

        async def limited_send(message: dict[str, Any]) -> None:
            nonlocal response_started
            if blocked:
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        await self.app(scope, limited_receive, limited_send)

    async def _reject(self, send: Any) -> None:
        body = b'{"detail":"Request body exceeds size limit"}'
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(body)).encode())],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_runtime_config()
    tokens = _parse_positive_int_env("SOTA_THREADPOOL_TOKENS", 64)
    anyio.to_thread.current_default_thread_limiter().total_tokens = tokens
    try:
        yield
    finally:
        reset_db_pool()


app = FastAPI(
    title="TITKUL Sota API",
    version="0.1.0",
    description="FastAPI migration layer for the legacy Sota admin backend.",
    docs_url=None if os.getenv("APP_ENV", "").strip().lower() == "production" else "/docs",
    redoc_url=None if os.getenv("APP_ENV", "").strip().lower() == "production" else "/redoc",
    openapi_url=None if os.getenv("APP_ENV", "").strip().lower() == "production" else "/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(RequestBodyLimitMiddleware, max_bytes=28 * 1024 * 1024)
bearer = HTTPBearer(auto_error=False)
trusted_origins = [item.strip().rstrip("/") for item in env("TRUSTED_ORIGINS").split(",") if item.strip() and item.strip() != "*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=trusted_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 28 * 1024 * 1024:
        return Response(status_code=413, content="Request vượt giới hạn dung lượng")
    response = await call_next(request)
    if (
        response.status_code < 400
        and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and request.url.path not in {"/api/media/watermark/preview", "/api/inbox/newsletter/send-email"}
        and request.url.path.startswith((
            "/api/resources/",
            "/api/content/",
            "/api/catalog/",
            "/api/inbox/",
            "/api/galleries/",
            "/api/galleries",
            "/api/photos/",
            "/api/photos",
            "/api/admin/status",
            "/api/admin/stt",
            "/api/media/",
            "/api/import/",
            "/api/orders",
            "/api/elfinder",
            "/api/admin/accounts/",
            "/api/auth/profile",
            "/api/languages/compile",
        ))
    ):
        try:
            clear_thumbs = request.url.path.startswith("/api/photos/static/watermark")
            await run_in_threadpool(clear_cache_files, clear_thumbs)
        except (OSError, HTTPException, RuntimeError):
            pass
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not (
        (
            response.status_code < 400
            and request.url.path.startswith("/api/media/thumb/")
            and "cache-control" in response.headers
        )
        or response.headers.get("cache-control") == "private, no-store"
    ):
        response.headers["Cache-Control"] = "no-store"
    if env("APP_ENV").strip().lower() == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def db_prefix() -> str:
    prefix = env("DB_PREFIX", "table_")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", prefix):
        raise RuntimeError("DB_PREFIX phải chỉ chứa chữ, số và dấu gạch dưới")
    return prefix


def validate_runtime_config() -> None:
    mode = env("APP_ENV", "development").strip().lower()
    if mode not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV phải là development, test hoặc production")
    db_prefix()
    if mode != "production":
        return

    secret = env("JWT_SECRET")
    if len(secret.encode("utf-8")) < 32 or secret == "replace_with_a_random_secret_at_least_32_characters":
        raise RuntimeError("Production cần JWT_SECRET ngẫu nhiên tối thiểu 32 byte")
    if not env_bool("COOKIE_SECURE"):
        raise RuntimeError("Production bắt buộc COOKIE_SECURE=true")
    missing = [name for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD") if not env(name)]
    if missing:
        raise RuntimeError("Production thiếu cấu hình database bắt buộc")

    if not trusted_origins:
        raise RuntimeError("Production cần khai báo TRUSTED_ORIGINS HTTPS cụ thể")
    for origin in trusted_origins:
        try:
            parsed = urllib.parse.urlsplit(origin)
            valid = (
                parsed.scheme == "https"
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
                and (parsed.port is None or 1 <= parsed.port <= 65535)
                and parsed.path in {"", "/"}
                and not parsed.query
                and not parsed.fragment
                and "*" not in origin
            )
        except ValueError:
            valid = False
        if not valid:
            raise RuntimeError("TRUSTED_ORIGINS chỉ nhận origin HTTPS, không có path hoặc wildcard")

    public_base_url = urllib.parse.urlsplit(env("PUBLIC_BASE_URL").strip())
    if (
        public_base_url.scheme != "https"
        or not public_base_url.hostname
        or public_base_url.username is not None
        or public_base_url.password is not None
        or (public_base_url.port is not None and not 1 <= public_base_url.port <= 65535)
        or public_base_url.query
        or public_base_url.fragment
    ):
        raise RuntimeError("Production cần PUBLIC_BASE_URL HTTPS hợp lệ")
    api_base_value = env("API_PUBLIC_BASE_URL").strip()
    if api_base_value:
        api_base_url = urllib.parse.urlsplit(api_base_value)
        if (
            api_base_url.scheme != "https"
            or not api_base_url.hostname
            or api_base_url.username is not None
            or api_base_url.password is not None
            or (api_base_url.port is not None and not 1 <= api_base_url.port <= 65535)
            or api_base_url.path not in {"", "/"}
            or api_base_url.query
            or api_base_url.fragment
        ):
            raise RuntimeError("API_PUBLIC_BASE_URL phải là origin HTTPS hợp lệ")


def db_connect() -> pymysql.Connection:
    required = ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD")
    missing = [key for key in required if not env(key)]
    if missing:
        raise RuntimeError("Database settings are incomplete")
    return pymysql.connect(
        host=env("DB_HOST"),
        port=int(env("DB_PORT", "3306")),
        user=env("DB_USER"),
        password=env("DB_PASSWORD"),
        database=env("DB_NAME"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=8,
        read_timeout=20,
        write_timeout=20,
    )


SOTA_DB_IDLE_PING_SECONDS = 10.0
_ORIGINAL_SOTA_DB_CONNECT = db_connect
_ORIGINAL_SOTA_PYMYSQL_CONNECT = pymysql.connect


def _is_sota_db_conn_open(conn: Any) -> bool:
    if bool(getattr(conn, "_closed", False)):
        return False
    try:
        return bool(getattr(conn, "open", True))
    except AttributeError:
        return True


def _is_poolable_sota_db_conn(conn: Any) -> bool:
    return isinstance(conn, pymysql.connections.Connection) or bool(getattr(conn, "_poolable", False))


def _safe_close_sota_db_conn(conn: Any) -> None:
    try:
        conn.close()
    except Exception:
        pass


class _BoundedSotaMySQLPool:
    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._idle: queue.LifoQueue[tuple[Any, float, int]] = queue.LifoQueue()
        self._total = 0
        self._generation = 0
        self._signature: tuple[Any, ...] | None = None

    def _config(self) -> tuple[int, int, float]:
        pool_size = _parse_positive_int_env("DB_POOL_SIZE", 20)
        max_overflow = _parse_non_negative_int_env("DB_MAX_OVERFLOW", 10)
        pool_timeout = _parse_positive_float_env("DB_POOL_TIMEOUT", 10.0)
        return pool_size, max_overflow, pool_timeout

    def _current_signature(self, pool_size: int, max_overflow: int) -> tuple[Any, ...]:
        return (
            env("DB_HOST"),
            env("DB_PORT", "3306"),
            env("DB_NAME"),
            env("DB_USER"),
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
            _safe_close_sota_db_conn(conn)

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
                                _safe_close_sota_db_conn(old_conn)
                            raise HTTPException(
                                status_code=503,
                                detail="Máy chủ CSDL đang bận, vui lòng thử lại",
                            )
                        self._cond.wait(timeout=remaining)

            for old_conn in stale_to_close:
                _safe_close_sota_db_conn(old_conn)

            if candidate is not None:
                conn, returned_at, gen = candidate
                if not _is_sota_db_conn_open(conn):
                    _safe_close_sota_db_conn(conn)
                    with self._cond:
                        self._total = max(0, self._total - 1)
                        self._cond.notify()
                    continue
                if (time.monotonic() - returned_at) > SOTA_DB_IDLE_PING_SECONDS:
                    try:
                        conn.ping(reconnect=False)
                    except BaseException:
                        _safe_close_sota_db_conn(conn)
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
        should_discard = discard or not _is_poolable_sota_db_conn(conn) or not _is_sota_db_conn_open(conn)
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
            _safe_close_sota_db_conn(conn)


_SOTA_DB_POOL = _BoundedSotaMySQLPool()


def reset_db_pool() -> None:
    _SOTA_DB_POOL.reset()


@contextmanager
def connection() -> Iterator[pymysql.Connection]:
    conn, gen = _SOTA_DB_POOL.acquire()
    discard = False
    try:
        yield conn
    except (pymysql.MySQLError, OSError, EOFError):
        discard = True
        raise
    except HTTPException:
        raise
    finally:
        _SOTA_DB_POOL.release(conn, gen, discard=discard)


def table_name(resource: str) -> str:
    resource = resource.removeprefix("table_")
    if resource not in TABLES:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhóm dữ liệu")
    if resource in DISABLED_RESOURCES:
        raise HTTPException(status_code=404, detail="Chức năng này đang tắt trong cấu hình Sota")
    return f"{db_prefix()}{resource}"


def generic_resource_name(resource: str) -> str:
    name = resource.removeprefix("table_")
    if name in GENERIC_ACCOUNT_RESOURCES:
        raise HTTPException(status_code=404, detail="Tài khoản chỉ được truy cập qua API hồ sơ an toàn")
    if name == "lang" and not env_bool("SOTA_LANGUAGE_TOOLS_ENABLED"):
        raise HTTPException(status_code=404, detail="Quản lý ngôn ngữ đang tắt trong cấu hình Sota")
    if name in SCOPED_ONLY_RESOURCES:
        raise HTTPException(status_code=404, detail="Nhóm dữ liệu này chỉ được truy cập qua API có phạm vi")
    if name in ORDER_RESOURCES:
        raise HTTPException(status_code=404, detail="Đơn hàng chỉ được truy cập qua API đơn hàng có kiểm tra liên kết")
    return name


def configured_resources(name: str) -> set[str]:
    return {item.strip().removeprefix("table_") for item in env(name).split(",") if item.strip()}


def configured_newsletter_types() -> set[str]:
    configured = configured_resources("SOTA_NEWSLETTER_TYPES")
    return configured or {"newsletter", "dang-ky-tu-van", "dang-ky-tap-huan"}


def require_active_newsletter_type(type_value: str) -> None:
    if type_value not in configured_newsletter_types():
        raise HTTPException(status_code=404, detail="Loại đăng ký này không được bật trong Sota")


def require_configured_resource(name: str, resource: str) -> None:
    if resource not in configured_resources(name):
        raise HTTPException(status_code=404, detail="Chức năng này đang tắt trong cấu hình hiện tại")


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name, "true" if default else "false").strip().lower()
    return value in {"1", "true", "yes", "on"}


_TABLE_COLUMNS_CACHE: dict[str, tuple[float, list[str], str | None]] = {}
_TABLE_COLUMNS_CACHE_LOCK = Lock()
_TABLE_COLUMNS_TTL_SECONDS = 300.0


def table_columns(conn: pymysql.Connection, table: str) -> tuple[list[str], str | None]:
    now = time.monotonic()
    with _TABLE_COLUMNS_CACHE_LOCK:
        cached = _TABLE_COLUMNS_CACHE.get(table)
        if cached is not None and (now - cached[0]) < _TABLE_COLUMNS_TTL_SECONDS:
            return list(cached[1]), cached[2]
    with conn.cursor() as cur:
        cur.execute(f"SHOW COLUMNS FROM `{table}`")
        rows = cur.fetchall()
    columns = [row["Field"] for row in rows]
    primary = next((row["Field"] for row in rows if row["Key"] == "PRI"), None)
    with _TABLE_COLUMNS_CACHE_LOCK:
        if len(_TABLE_COLUMNS_CACHE) > 256:
            _TABLE_COLUMNS_CACHE.clear()
        _TABLE_COLUMNS_CACHE[table] = (now, columns, primary)
    return list(columns), primary


def _prune_rate_log(store: dict[Any, list[float]], now: float, window_seconds: float, *, max_keys: int = 4096) -> None:
    if len(store) <= 64:
        return
    expired_keys = [k for k, stamps in store.items() if not stamps or (now - stamps[-1]) >= window_seconds]
    for k in expired_keys:
        store.pop(k, None)
    if len(store) >= max_keys:
        oldest_key = min(store, key=lambda k: store[k][-1] if store[k] else 0.0)
        store.pop(oldest_key, None)


def json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date, time_value)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode("ascii")
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_safe(item) for item in value]
    return value


_RICH_HTML_READ_RESOURCES = frozenset(
    {
        "news",
        "product",
        "static",
        "seopage",
        "news_list",
        "news_cat",
        "news_item",
        "news_sub",
        "product_list",
        "product_cat",
        "product_item",
        "product_sub",
        "product_brand",
    }
)
_RICH_HTML_COLUMNS = ("noidungvi", "noidungen", "motavi", "motaen", "motanganvi", "motanganen")


def scrub_row(resource: str, row: dict[str, Any]) -> dict[str, Any]:
    if resource == "user" or resource == "member":
        return {key: value for key, value in row.items() if key not in SENSITIVE_FIELDS and key != "quyen"}
    if resource in _RICH_HTML_READ_RESOURCES:
        out: dict[str, Any] | None = None
        for col in _RICH_HTML_COLUMNS:
            val = row.get(col)
            if isinstance(val, str) and "&" in val:
                decoded = decode_legacy_entity_html(val)
                if decoded != val:
                    if out is None:
                        out = dict(row)
                    out[col] = decoded
        if out is not None:
            return out
    return row


def normalize_cke_fields_for_write(resource: str, type_value: str, data: dict[str, Any]) -> None:
    """Normalize CKEditor-enabled rich HTML fields (matching old PHP Sota CKEditor 4)."""
    noidung_cke = False
    mota_cke = False
    motangan_cke = False
    if resource == "news":
        cfg = NEWS_CONFIG.get(type_value, {})
        noidung_cke = bool(cfg.get("noidung_cke"))
        mota_cke = bool(cfg.get("mota_cke"))
        motangan_cke = bool(cfg.get("motangan_cke"))
    elif resource == "product":
        cfg = PRODUCT_CONFIG.get(type_value, {})
        noidung_cke = bool(cfg.get("noidung_cke"))
        mota_cke = bool(cfg.get("mota_cke"))
        motangan_cke = bool(cfg.get("motangan_cke"))
    elif resource == "static":
        cfg = STATIC_CONFIG.get(type_value, {})
        noidung_cke = bool(cfg.get("noidung_cke"))
        mota_cke = bool(cfg.get("mota_cke"))
    elif resource == "seopage":
        cfg = SEOPAGE_CONFIG.get(type_value, {})
        noidung_cke = bool(cfg.get("noidung_cke"))
        mota_cke = bool(cfg.get("mota_cke"))
    elif "_" in resource and resource.split("_", 1)[0] in {"product", "news"}:
        prefix, suffix = resource.split("_", 1)
        parent_cfg = (PRODUCT_CONFIG if prefix == "product" else NEWS_CONFIG).get(type_value, {})
        noidung_cke = bool(parent_cfg.get(f"noidung_cke_{suffix}"))
        mota_cke = bool(parent_cfg.get(f"mota_cke_{suffix}"))

    groups: list[tuple[bool, tuple[str, ...]]] = [
        (noidung_cke, ("noidungvi", "noidungen")),
        (mota_cke, ("motavi", "motaen")),
        (motangan_cke, ("motanganvi", "motanganen")),
    ]
    for enabled, cols in groups:
        if not enabled:
            continue
        for col in cols:
            if col in data and isinstance(data[col], str):
                data[col] = normalize_cke_html(data[col])


def encode_token(user_id: int, username: str, role: int, session_key: str) -> str:
    secret = env("JWT_SECRET")
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="JWT_SECRET cần có ít nhất 32 ký tự")
    payload = json.dumps(
        {
            "sub": user_id,
            "username": username,
            "role": role,
            "session": session_key,
            "exp": int(time.time()) + 3600,
        },
        separators=(",", ":"),
    ).encode()
    body = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return body.decode() + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        body_text, sig_text = token.split(".", 1)
        secret = env("JWT_SECRET")
        if len(secret) < 32:
            return None
        expected = hmac.new(secret.encode(), body_text.encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(sig_text + "=" * (-len(sig_text) % 4))
        if not hmac.compare_digest(expected, supplied):
            return None
        raw = base64.urlsafe_b64decode(body_text + "=" * (-len(body_text) % 4))
        payload = json.loads(raw)
        if not isinstance(payload, dict) or int(payload.get("sub", 0)) < 1 or int(payload.get("exp", 0)) < int(time.time()):
            return None
        if not isinstance(payload.get("session"), str) or not payload["session"]:
            return None
        return payload
    except (ValueError, TypeError, UnicodeDecodeError, AttributeError, json.JSONDecodeError):
        return None


def load_user(user_id: int) -> dict[str, Any] | None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, username, role, quyen, login_session, user_token, hienthi, lastlogin FROM `"
            + table_name("user")
            + "` WHERE id=%s LIMIT 1",
            (user_id,),
        )
        return cur.fetchone()


SESSION_IDLE_TIMEOUT_SECONDS = 3600
SESSION_TOUCH_INTERVAL_SECONDS = 300


def session_is_fresh(row: dict[str, Any]) -> bool:
    try:
        age = int(time.time()) - int(row.get("lastlogin") or 0)
    except (TypeError, ValueError):
        return False
    return -60 <= age <= SESSION_IDLE_TIMEOUT_SECONDS


def touch_user_session(row: dict[str, Any]) -> None:
    try:
        lastlogin = int(row.get("lastlogin") or 0)
    except (TypeError, ValueError):
        return
    now = int(time.time())
    if now - lastlogin < SESSION_TOUCH_INTERVAL_SECONDS:
        return
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"UPDATE `{table_name('user')}` SET lastlogin=%s WHERE id=%s AND lastlogin=%s",
            (now, row["id"], lastlogin),
        )
        conn.commit()


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict[str, Any]:
    if credentials and credentials.scheme.lower() == "bearer":
        payload = decode_token(credentials.credentials)
        if payload:
            row = load_user(int(payload["sub"]))
            if (
                row
                and int(row["hienthi"] or 0) > 0
                and session_is_fresh(row)
                and hmac.compare_digest(str(row["user_token"] or ""), str(payload.get("session", "")))
            ):
                # Sota's check_permission() grants the full admin UI to role 3.
                if int(row["role"] or 0) != 3:
                    raise HTTPException(status_code=403, detail="API quản trị chỉ dành cho tài khoản admin")
                touch_user_session(row)
                return {"id": row["id"], "username": row["username"], "role": row["role"]}
    legacy_id = request.cookies.get("login_admin", "")
    legacy_session = request.cookies.get("login_session", "")
    if re.fullmatch(r"[0-9]{1,20}", legacy_id) and int(legacy_id) > 0 and legacy_session:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin", "")
            try:
                parsed = urllib.parse.urlparse(origin)
                origin_host = (parsed.hostname or "").lower()
                origin_port = parsed.port
            except ValueError:
                raise HTTPException(status_code=403, detail="Origin không hợp lệ cho thao tác cookie")
            request_host = (request.url.hostname or "").lower()
            local_hosts = {"localhost", "127.0.0.1", "::1"}
            trusted = {item.strip().lower() for item in env("TRUSTED_ORIGINS").split(",") if item.strip()}
            request_origin = f"{request.url.scheme}://{request.url.netloc}".lower().rstrip("/")
            same_origin = origin.lower().rstrip("/") == request_origin
            local_same_origin = origin_host in local_hosts and request_host in local_hosts and origin_port == request.url.port
            if origin.lower().rstrip("/") not in {item.rstrip("/") for item in trusted} and not (
                same_origin or local_same_origin
            ):
                raise HTTPException(status_code=403, detail="Origin không được phép cho thao tác cookie")
        row = load_user(int(legacy_id))
        if row and int(row["hienthi"] or 0) > 0 and session_is_fresh(row) and hmac.compare_digest(
            str(row["login_session"] or ""), legacy_session
        ):
            if int(row["role"] or 0) != 3:
                raise HTTPException(status_code=403, detail="API quản trị chỉ dành cho tài khoản admin")
            touch_user_session(row)
            return {"id": row["id"], "username": row["username"], "role": row["role"]}
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cần đăng nhập Sota")


app.include_router(create_elfinder_router(get_current_user, lambda: UPLOAD_ROOT / "elfinder"))
register_social_exception_handlers(app)
app.include_router(
    create_social_publishing_router(
        get_current_user=get_current_user,
        connection_factory=lambda: connection(),
        table_name_fn=lambda resource: table_name(resource),
        safe_upload_path_fn=lambda bucket, filename: safe_upload_path(bucket, filename),
        upload_root_fn=lambda: UPLOAD_ROOT,
        validate_media_bytes_fn=lambda filename, content: validate_media_bytes(filename, content),
        atomic_write_file_fn=lambda target, content: atomic_write_file(target, content),
        enforce_ai_rate_limit_fn=lambda user_id: enforce_ai_rate_limit(user_id),
    )
)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=512)
    remember: bool = False


class ProfilePayload(BaseModel):
    data: dict[str, Any]


class PasswordChangePayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=12, max_length=256)


class RecordPayload(BaseModel):
    data: dict[str, Any]


class ScopedRecordPayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)


class ScopedBulkDeletePayload(BaseModel):
    type: str = Field(min_length=1, max_length=100)
    ids: list[int] = Field(min_length=1, max_length=200)


class OrderDeletePayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


class OrderSavePayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)


class AccountSavePayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)
    password: str | None = Field(default=None, max_length=512)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "sota-api"}


@app.get("/api/health/db")
def health_db() -> dict[str, Any]:
    try:
        with connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return {"status": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không kết nối được CSDL Sota") from exc


PASSWORD_ITERATIONS = 600_000


@contextmanager
def login_crypto_guard(timeout_sec: float | None = None) -> Iterator[None]:
    sem = LOGIN_CRYPTO_SEMAPHORE
    held: set[int] | None = getattr(_LOGIN_CRYPTO_LOCAL, "held", None)
    if held is None:
        held = set()
        _LOGIN_CRYPTO_LOCAL.held = held
    sem_id = id(sem)
    if sem_id in held:
        yield
        return
    wait_timeout = (
        _parse_positive_float_env("SOTA_LOGIN_CRYPTO_TIMEOUT", LOGIN_CRYPTO_TIMEOUT_SECONDS)
        if timeout_sec is None
        else timeout_sec
    )
    if not sem.acquire(timeout=wait_timeout):
        raise HTTPException(status_code=503, detail=LOGIN_CRYPTO_BUSY_DETAIL)
    held.add(sem_id)
    try:
        yield
    finally:
        held.discard(sem_id)
        sem.release()


def enforce_login_burst_rate_limit(ip: str) -> None:
    limit = _parse_positive_int_env("SOTA_LOGIN_BURST_PER_MINUTE", 20)
    now = time.monotonic()
    window = 60.0
    with LOGIN_BURST_LOCK:
        _prune_rate_log(LOGIN_BURST_LOG, now, window)
        recent = [ts for ts in LOGIN_BURST_LOG.get(ip, []) if (now - ts) < window]
        if len(recent) >= limit:
            LOGIN_BURST_LOG[ip] = recent
            raise HTTPException(
                status_code=429,
                detail="Quá nhiều yêu cầu đăng nhập từ địa chỉ IP này, vui lòng thử lại sau",
            )
        recent.append(now)
        LOGIN_BURST_LOG[ip] = recent


def hash_password_v2(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    with login_crypto_guard():
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS, dklen=32)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password_v2(password: str, stored: str) -> bool:
    try:
        algorithm, iteration_text, salt_text, digest_text = stored.split("$", 3)
        iterations = int(iteration_text)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 2_000_000:
            return False
        salt = bytes.fromhex(salt_text)
        expected = bytes.fromhex(digest_text)
        if len(salt) != 16 or len(expected) != 32:
            return False
    except (ValueError, TypeError):
        return False
    with login_crypto_guard():
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations, dklen=32)
    return hmac.compare_digest(actual, expected)


def _resolve_sota_client_ip(request: Request) -> str:
    peer_raw = request.client.host if request.client and request.client.host else ""
    if not peer_raw:
        return "unknown"
    trusted = {"127.0.0.1", "::1", "localhost"} | {
        item.strip() for item in env("SOTA_TRUSTED_PROXIES").split(",") if item.strip()
    }
    def _norm(raw_val: str) -> str | None:
        cand = raw_val.strip()
        if not cand:
            return None
        if cand.startswith("[") and "]" in cand:
            cand = cand[1:cand.index("]")]
        elif cand.count(":") == 1 and "." in cand:
            cand = cand.split(":", 1)[0]
        try:
            parsed = ipaddress.ip_address(cand)
        except ValueError:
            return None
        if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
            return str(parsed.ipv4_mapped)
        return str(parsed)

    peer_norm = _norm(peer_raw) or peer_raw
    if peer_norm in trusted or peer_raw in trusted:
        for hdr in ("cf-connecting-ip", "x-forwarded-for", "x-real-ip"):
            raw_hdr = request.headers.get(hdr, "")
            if not raw_hdr:
                continue
            for part in raw_hdr.split(","):
                valid_ip = _norm(part)
                if valid_ip:
                    return valid_ip
    return peer_norm


@app.post("/api/auth/login")
async def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    secret, salt = env("SOTA_LEGACY_SECRET"), env("SOTA_LEGACY_SALT")
    if len(env("JWT_SECRET")) < 32:
        raise HTTPException(status_code=503, detail="JWT_SECRET cần có ít nhất 32 ký tự")

    ip = _resolve_sota_client_ip(request)
    enforce_login_burst_rate_limit(ip)

    def _login_sync() -> tuple[dict[str, Any], str, str]:
        now = int(time.time())
        limit = int(env("SOTA_LOGIN_ATTEMPT", "5"))
        delay = int(env("SOTA_LOGIN_DELAY", "900"))
        with connection() as conn, conn.cursor() as cur:
            user_table, limit_table, log_table = table_name("user"), table_name("user_limit"), table_name("user_log")
            user_columns, _ = table_columns(conn, user_table)
            if not (secret and salt) and "password_hash_v2" not in user_columns:
                raise HTTPException(status_code=503, detail="Chưa có hash hiện đại hoặc khóa legacy ổn định để xác minh mật khẩu")
            cur.execute(
                f"SELECT id,login_attempts,locked_time FROM `{limit_table}` WHERE login_ip=%s ORDER BY id DESC LIMIT 1",
                (ip,),
            )
            attempt_row = cur.fetchone()
            if attempt_row and int(attempt_row["locked_time"] or 0) and now - int(attempt_row["locked_time"]) <= delay:
                raise HTTPException(status_code=429, detail="Tài khoản/IP đang tạm khóa đăng nhập")
            if attempt_row and int(attempt_row["locked_time"] or 0) and now - int(attempt_row["locked_time"]) > delay:
                cur.execute(
                    f"UPDATE `{limit_table}` SET login_attempts=0,attempt_time=%s,locked_time=0 WHERE id=%s",
                    (now, attempt_row["id"]),
                )

            password_v2_column = ",password_hash_v2" if "password_hash_v2" in user_columns else ""
            cur.execute(
                f"SELECT id,username,password,role,quyen,hienthi{password_v2_column} FROM `{user_table}` WHERE username=%s AND hienthi>0 LIMIT 1",
                (payload.username,),
            )
            user = cur.fetchone()
            valid = False
            used_legacy_hash = False
            if user:
                stored_v2 = str(user.get("password_hash_v2") or "") if "password_hash_v2" in user_columns else ""
                if stored_v2:
                    valid = verify_password_v2(payload.password, stored_v2)
                elif secret and salt:
                    computed = hashlib.md5((secret + payload.password + salt).encode()).hexdigest()
                    valid = hmac.compare_digest(str(user["password"] or ""), computed)
                    used_legacy_hash = valid
                else:
                    # Do not distinguish an unupgraded account from an unknown username.
                    valid = False
            if valid and int(user.get("role") or 0) != 3:
                # Do not issue an API session to a non-admin Sota account.
                valid = False
            if not valid:
                if attempt_row:
                    tries = int(attempt_row["login_attempts"] or 0) + 1
                    locked = now if tries >= limit else int(attempt_row["locked_time"] or 0)
                    cur.execute(
                        f"UPDATE `{limit_table}` SET login_attempts=%s,attempt_time=%s,locked_time=%s WHERE id=%s",
                        (tries, now, locked, attempt_row["id"]),
                    )
                else:
                    cur.execute(
                        f"INSERT INTO `{limit_table}` (login_ip,login_attempts,attempt_time,locked_time) VALUES (%s,1,%s,0)",
                        (ip, now),
                    )
                conn.commit()
                raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu")

            session_hash = secrets.token_hex(16)
            user_token = secrets.token_hex(16)
            update_password_v2 = (
                ",password_hash_v2=%s" if used_legacy_hash and "password_hash_v2" in user_columns else ""
            )
            update_values: list[Any] = [session_hash, now, user_token, session_hash]
            if update_password_v2:
                update_values.append(hash_password_v2(payload.password))
            update_values.append(user["id"])
            cur.execute(
                f"UPDATE `{user_table}` SET login_session=%s,lastlogin=%s,user_token=%s,quyen=%s{update_password_v2} WHERE id=%s",
                update_values,
            )
            agent = request.headers.get("user-agent", "")[:255]
            cur.execute(
                f"INSERT INTO `{log_table}` (id_user,ip,timelog,user_agent) VALUES (%s,%s,%s,%s)",
                (user["id"], ip, now, agent),
            )
            if attempt_row:
                cur.execute(
                    f"UPDATE `{limit_table}` SET login_attempts=0,locked_time=0,attempt_time=%s WHERE id=%s",
                    (now, attempt_row["id"]),
                )
            conn.commit()
            return user, session_hash, user_token

    login_timeout = _parse_positive_float_env("SOTA_LOGIN_CRYPTO_TIMEOUT", LOGIN_CRYPTO_TIMEOUT_SECONDS)
    user, session_hash, user_token = await run_in_heavy_pool(
        LOGIN_CRYPTO_SEMAPHORE,
        login_timeout,
        LOGIN_CRYPTO_BUSY_DETAIL,
        _login_sync,
        executor=LOGIN_TASK_EXECUTOR,
        mark_local=_LOGIN_CRYPTO_LOCAL,
    )

    cookie_secure = env("COOKIE_SECURE", "true" if env("APP_ENV").lower() == "production" else "false").lower() in {"1", "true", "yes"}
    response.set_cookie(
        "login_admin", str(user["id"]), httponly=True, secure=cookie_secure, samesite="lax", path="/",
        max_age=86400 if payload.remember else None,
    )
    response.set_cookie(
        "login_session", session_hash, httponly=True, secure=cookie_secure, samesite="lax", path="/",
        max_age=86400 if payload.remember else None,
    )
    return {
        "success": True,
        "access_token": encode_token(int(user["id"]), str(user["username"]), int(user["role"] or 0), user_token),
        "token_type": "bearer",
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]},
    }


@app.get("/api/auth/me")
def auth_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"user": user}


@app.get("/api/auth/profile")
def auth_profile(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT id,username,role,ten,dienthoai,email,diachi,gioitinh,ngaysinh,avatar,hienthi FROM `{table_name('user')}` WHERE id=%s LIMIT 1",
            (user["id"],),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ tài khoản")
    return {"user": json_safe(row)}


def _assert_finite_json_value(value: Any, *, field_name: str = "data") -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise HTTPException(status_code=422, detail=f"Giá trị số tại trường '{field_name}' không hợp lệ (NaN/Infinity)")
    if isinstance(value, dict):
        for k, v in value.items():
            _assert_finite_json_value(v, field_name=f"{field_name}.{k}")
    elif isinstance(value, (list, tuple)):
        for item in value:
            _assert_finite_json_value(item, field_name=field_name)


def normalize_account_profile_fields(data: dict[str, Any]) -> None:
    for key, val in data.items():
        if isinstance(val, (dict, list)):
            raise HTTPException(status_code=422, detail=f"Trường hồ sơ '{key}' không chấp nhận object hoặc mảng")
        if isinstance(val, float) and not math.isfinite(val):
            raise HTTPException(status_code=422, detail=f"Giá trị số tại trường '{key}' không hợp lệ")
    if "ngaysinh" in data:
        raw_birth = data["ngaysinh"]
        if isinstance(raw_birth, bool):
            raise HTTPException(status_code=422, detail="Ngày sinh không hợp lệ")
        if isinstance(raw_birth, str):
            birth = raw_birth.strip()
            if birth:
                try:
                    data["ngaysinh"] = int(datetime.strptime(birth, "%d/%m/%Y").timestamp()) if "/" in birth else int(birth)
                except (ValueError, OverflowError) as exc:
                    raise HTTPException(status_code=422, detail="Ngày sinh cần theo định dạng ngày/tháng/năm") from exc
            else:
                data["ngaysinh"] = 0
        elif raw_birth in (None, ""):
            data["ngaysinh"] = 0
        else:
            try:
                data["ngaysinh"] = int(raw_birth)
            except (TypeError, ValueError, OverflowError) as exc:
                raise HTTPException(status_code=422, detail="Ngày sinh không hợp lệ") from exc
    if "gioitinh" in data:
        if isinstance(data["gioitinh"], bool):
            raise HTTPException(status_code=422, detail="Giới tính không hợp lệ")
        try:
            gender = int(data["gioitinh"] or 0)
        except (TypeError, ValueError, OverflowError) as exc:
            raise HTTPException(status_code=422, detail="Giới tính không hợp lệ") from exc
        if gender not in {0, 1, 2}:
            raise HTTPException(status_code=422, detail="Giới tính không hợp lệ")
        data["gioitinh"] = gender


@app.patch("/api/auth/profile")
def update_auth_profile(payload: ProfilePayload, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    allowed = {"ten", "dienthoai", "email", "diachi", "gioitinh", "ngaysinh", "avatar"}
    data = dict(payload.data)
    if "username" in data:
        if isinstance(data["username"], (dict, list)):
            raise HTTPException(status_code=422, detail="Tên đăng nhập không hợp lệ")
        if str(data["username"] or "").strip() == str(user["username"]):
            data.pop("username")
        else:
            raise HTTPException(status_code=400, detail="Không thể thay đổi tên đăng nhập tại hồ sơ cá nhân")
    if not data or set(data) - allowed:
        raise HTTPException(status_code=400, detail="Hồ sơ chỉ nhận tên, liên hệ, giới tính, ngày sinh và avatar")
    normalize_account_profile_fields(data)
    if "email" in data and data["email"] and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", str(data["email"])):
        raise HTTPException(status_code=400, detail="Email không hợp lệ")
    if data.get("avatar"):
        avatar = str(data["avatar"])
        if safe_upload_path("user", avatar) is None:
            raise HTTPException(status_code=400, detail="Avatar phải là tệp đã tải lên thư mục user")
    user_table = table_name("user")
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, user_table)
        if set(data) - set(columns):
            raise HTTPException(status_code=409, detail="Schema Sota không có trường hồ sơ yêu cầu")
        if "avatar" in data and "avatar" in columns:
            cur.execute(f"SELECT avatar FROM `{user_table}` WHERE id=%s LIMIT 1", (user["id"],))
            existing = cur.fetchone()
            old_avatar = str(existing.get("avatar") or "") if existing else ""
            new_avatar = str(data.get("avatar") or "")
            if old_avatar and new_avatar != old_avatar:
                files_to_remove.append(("user", old_avatar))
        cur.execute(
            f"UPDATE `{user_table}` SET " + ",".join(f"`{key}`=%s" for key in data) + " WHERE id=%s",
            [*data.values(), user["id"]],
        )
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"success": True}


@app.post("/api/auth/change-password")
def change_password(
    payload: PasswordChangePayload,
    response: Response,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    secret, salt = env("SOTA_LEGACY_SECRET"), env("SOTA_LEGACY_SALT")
    table = table_name("user")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        if "password_hash_v2" not in columns:
            raise HTTPException(status_code=503, detail="Cần áp dụng migration password_hash_v2 trước")
        cur.execute(f"SELECT password,password_hash_v2 FROM `{table}` WHERE id=%s LIMIT 1", (user["id"],))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
        stored_v2 = str(row["password_hash_v2"] or "")
        valid = verify_password_v2(payload.current_password, stored_v2) if stored_v2 else False
        if not valid and secret and salt:
            expected = hashlib.md5((secret + payload.current_password + salt).encode()).hexdigest()
            valid = hmac.compare_digest(str(row["password"] or ""), expected)
        if not valid:
            if not stored_v2 and not (secret and salt):
                raise HTTPException(status_code=409, detail="Tài khoản cần đặt lại mật khẩu qua email trước khi đổi mật khẩu")
            raise HTTPException(status_code=401, detail="Mật khẩu hiện tại không đúng")
        legacy_hash = hashlib.md5((secret + payload.new_password + salt).encode()).hexdigest() if (secret and salt) else ""
        cur.execute(
            f"UPDATE `{table}` SET password=%s,password_hash_v2=%s,login_session='',user_token=%s,quyen='' WHERE id=%s",
            (legacy_hash, hash_password_v2(payload.new_password), secrets.token_hex(16), user["id"]),
        )
        conn.commit()
    response.delete_cookie("login_admin", path="/")
    response.delete_cookie("login_session", path="/")
    return {"success": True, "reauth_required": True}


@app.post("/api/auth/logout", status_code=204)
def logout(response: Response, user: dict[str, Any] = Depends(get_current_user)) -> None:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"UPDATE `{table_name('user')}` SET user_token=%s,login_session='',quyen='' WHERE id=%s",
            (secrets.token_hex(16), user["id"]),
        )
        conn.commit()
    response.delete_cookie("login_admin", path="/")
    response.delete_cookie("login_session", path="/")


class ForgotPasswordPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ResetPasswordPayload(BaseModel):
    token: str = Field(min_length=20, max_length=2048)
    new_password: str = Field(min_length=12, max_length=256)


def enforce_reset_rate_limit(ip: str) -> None:
    now = time.time()
    with RESET_RATE_LOCK:
        _prune_rate_log(RESET_RATE_LOG, now, 900.0)
        recent = [item for item in RESET_RATE_LOG.get(ip, []) if now - item < 900]
        if len(recent) >= 5:
            raise HTTPException(status_code=429, detail="Vui lòng thử lại sau")
        recent.append(now)
        RESET_RATE_LOG[ip] = recent


def password_reset_binding(legacy_hash: str, modern_hash: str) -> str:
    material = json.dumps([legacy_hash, modern_hash], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(material.encode()).hexdigest()


def encode_reset_token(user_id: int, email: str, password_hash: str, password_hash_v2: str = "") -> str:
    secret = env("JWT_SECRET")
    claims = {
        "sub": user_id,
        "email": email,
        "pwd": password_reset_binding(password_hash, password_hash_v2),
        "purpose": "password-reset",
        "exp": int(time.time()) + 1200,
    }
    body = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode()).rstrip(b"=")
    signature = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return body.decode() + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def decode_reset_token(token: str) -> dict[str, Any] | None:
    try:
        body, signature = token.split(".", 1)
        secret = env("JWT_SECRET")
        if len(secret) < 32:
            return None
        expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        if not hmac.compare_digest(expected, supplied):
            return None
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if not isinstance(claims, dict) or int(claims.get("sub", 0)) < 1 or claims.get("purpose") != "password-reset" or int(claims.get("exp", 0)) < int(time.time()):
            return None
        if not isinstance(claims.get("email"), str) or not isinstance(claims.get("pwd"), str):
            return None
        return claims
    except (ValueError, TypeError, UnicodeDecodeError, AttributeError, json.JSONDecodeError):
        return None


def send_reset_email(to_email: str, username: str, token: str) -> None:
    smtp_cfg = get_smtp_settings()
    smtp_host = str(smtp_cfg.get("host") or "").strip()
    smtp_from = str(smtp_cfg.get("from_email") or "").strip()
    smtp_from_name = str(smtp_cfg.get("from_name") or "").strip()
    smtp_reply_to = str(smtp_cfg.get("reply_to") or "").strip()
    public_base = (env("API_PUBLIC_BASE_URL").strip() or env("PUBLIC_BASE_URL").strip()).rstrip("/")
    if not smtp_host or not smtp_from or not public_base:
        return
    link = public_base + "/api/auth/reset-password?token=" + urllib.parse.quote(token, safe="")
    message = EmailMessage()
    message["Subject"] = "Yêu cầu đặt lại mật khẩu TITKUL"
    message["From"] = email.utils.formataddr((smtp_from_name, smtp_from)) if smtp_from_name else smtp_from
    message["To"] = to_email
    if smtp_reply_to:
        message["Reply-To"] = smtp_reply_to
    message.set_content(
        f"Xin chào {username},\n\nMở liên kết sau trong 20 phút để đặt mật khẩu mới:\n{link}\n\n"
        "Nếu bạn không yêu cầu thao tác này, hãy bỏ qua email."
    )
    with open_smtp_client(smtp_cfg, timeout=15) as client:
        client.send_message(message)


@app.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordPayload, request: Request) -> dict[str, bool]:
    ip = request.client.host if request.client else "unknown"
    enforce_reset_rate_limit(ip)
    email_value = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email_value):
        raise HTTPException(status_code=400, detail="Email không hợp lệ")
    # The response is identical whether an account exists or email delivery is configured.
    if len(env("JWT_SECRET")) >= 32:
        try:
            with connection() as conn, conn.cursor() as cur:
                table = table_name("user")
                columns, _ = table_columns(conn, table)
                if {"id", "username", "email", "password", "role"}.issubset(columns):
                    modern_column = ",password_hash_v2" if "password_hash_v2" in columns else ""
                    cur.execute(f"SELECT id,username,email,password{modern_column} FROM `{table}` WHERE LOWER(email)=%s AND hienthi>0 AND role=3 LIMIT 1", (email_value,))
                    row = cur.fetchone()
                    smtp_cfg = get_smtp_settings()
                    public_base = (env("API_PUBLIC_BASE_URL").strip() or env("PUBLIC_BASE_URL").strip()).rstrip("/")
                    if row and smtp_cfg.get("host") and smtp_cfg.get("from_email") and public_base:
                        token = encode_reset_token(
                            int(row["id"]),
                            str(row["email"]),
                            str(row["password"] or ""),
                            str(row.get("password_hash_v2") or ""),
                        )
                        send_reset_email(str(row["email"]), str(row["username"]), token)
        except Exception:
            # Avoid leaking account existence or SMTP/DB details to the requester.
            pass
    return {"success": True}


@app.post("/api/auth/reset-password")
def reset_password(payload: ResetPasswordPayload, response: Response) -> dict[str, bool]:
    claims = decode_reset_token(payload.token)
    if not claims:
        raise HTTPException(status_code=400, detail="Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn")
    table = table_name("user")
    secret, salt = env("SOTA_LEGACY_SECRET"), env("SOTA_LEGACY_SALT")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        if "password_hash_v2" not in columns:
            raise HTTPException(status_code=503, detail="Cần áp dụng migration password_hash_v2 trước")
        cur.execute(f"SELECT password,password_hash_v2 FROM `{table}` WHERE id=%s AND email=%s AND hienthi>0 AND role=3 LIMIT 1", (claims.get("sub"), claims.get("email")))
        row = cur.fetchone()
        current_binding = password_reset_binding(str(row["password"] or ""), str(row["password_hash_v2"] or "")) if row else ""
        if not row or not hmac.compare_digest(current_binding, str(claims.get("pwd", ""))):
            raise HTTPException(status_code=400, detail="Liên kết đặt lại mật khẩu không hợp lệ hoặc đã được dùng")
        legacy_hash = hashlib.md5((secret + payload.new_password + salt).encode()).hexdigest() if (secret and salt) else ""
        cur.execute(
            f"UPDATE `{table}` SET password=%s,password_hash_v2=%s,login_session='',user_token=%s,quyen='' WHERE id=%s",
            (legacy_hash, hash_password_v2(payload.new_password), secrets.token_hex(16), claims["sub"]),
        )
        conn.commit()
    response.delete_cookie("login_admin", path="/")
    response.delete_cookie("login_session", path="/")
    return {"success": True, "reauth_required": True}


@app.get("/api/auth/reset-password", response_class=HTMLResponse)
def reset_password_page(token: str = Query(..., min_length=20, max_length=2048)) -> HTMLResponse:
    if not decode_reset_token(token):
        return HTMLResponse(
            "<!doctype html><html lang='vi'><meta charset='utf-8'><title>Đặt lại mật khẩu</title>"
            "<main><h1>Liên kết không hợp lệ hoặc đã hết hạn</h1><p>Hãy yêu cầu liên kết mới.</p></main></html>",
            status_code=400,
        )
    page = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
<title>Đặt lại mật khẩu TITKUL</title>
<style>body{font:16px system-ui,sans-serif;max-width:440px;margin:10vh auto;padding:24px;color:#20252b}label,input,button{display:block;width:100%;box-sizing:border-box;margin:12px 0}input,button{padding:12px;border:1px solid #bbc3ca;border-radius:6px}button{background:#1466cc;color:white;border:0;cursor:pointer}#message{min-height:1.5em}</style></head>
<body><main><h1>Đặt lại mật khẩu</h1><form id="reset-form">
<label for="new-password">Mật khẩu mới (ít nhất 12 ký tự)</label><input id="new-password" type="password" minlength="12" maxlength="256" autocomplete="new-password" required>
<button type="submit">Lưu mật khẩu mới</button></form><p id="message" role="status"></p></main>
<script>const form=document.getElementById('reset-form');const message=document.getElementById('message');form.addEventListener('submit',async function(event){event.preventDefault();message.textContent='Đang cập nhật…';try{const response=await fetch('/api/auth/reset-password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:new URLSearchParams(location.search).get('token'),new_password:document.getElementById('new-password').value})});const result=await response.json();if(!response.ok)throw new Error(result.detail||'Không thể cập nhật mật khẩu');form.hidden=true;message.textContent='Đã đặt lại mật khẩu. Bạn có thể đăng nhập bằng mật khẩu mới.'}catch(error){message.textContent=error.message}});</script></body></html>"""
    return HTMLResponse(page)


@app.get("/api/resources")
def resources(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "resources": sorted(
            TABLES
            - DISABLED_RESOURCES
            - GENERIC_ACCOUNT_RESOURCES
            - SCOPED_ONLY_RESOURCES
            - ORDER_RESOURCES
            - ({"lang"} if not env_bool("SOTA_LANGUAGE_TOOLS_ENABLED") else set())
        ),
        "read_only": sorted(READ_ONLY_TABLES - DISABLED_RESOURCES),
        "disabled": sorted(DISABLED_RESOURCES),
    }


@app.get("/api/resources/{resource}")
def list_records(
    resource: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = Query(None, max_length=200),
    filters: str | None = Query(None, max_length=4000),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name(generic_resource_name(resource))
    resource = resource.removeprefix("table_")
    try:
        filter_values = json.loads(filters) if filters else {}
        if not isinstance(filter_values, dict):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="filters phải là object JSON")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        clauses: list[str] = []
        params: list[Any] = []
        for key, value in filter_values.items():
            if key not in columns:
                raise HTTPException(status_code=400, detail=f"Bộ lọc không hợp lệ: {key}")
            if value is None:
                clauses.append(f"`{key}` IS NULL")
            elif isinstance(value, (dict, list)) or (isinstance(value, float) and not math.isfinite(value)):
                raise HTTPException(status_code=400, detail=f"Giá trị bộ lọc không hợp lệ: {key}")
            else:
                clauses.append(f"`{key}`=%s")
                params.append(value)
        if search:
            searchable = [c for c in columns if c not in SENSITIVE_FIELDS and c not in {"quyen"}]
            if searchable:
                clauses.append("(" + " OR ".join(f"CAST(`{col}` AS CHAR) LIKE %s" for col in searchable) + ")")
                params.extend([f"%{search}%"] * len(searchable))
        where_sql = " WHERE " + " AND ".join(clauses) if clauses else ""
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}`{where_sql}", params)
        total = int(cur.fetchone()["total"])
        order = f"`stt` ASC, `{primary}` DESC" if primary and "stt" in columns else f"`{primary}` DESC" if primary else "1"
        cur.execute(
            f"SELECT * FROM `{table}`{where_sql} ORDER BY {order} LIMIT %s OFFSET %s",
            [*params, page_size, (page - 1) * page_size],
        )
        rows = [scrub_row(resource, row) for row in cur.fetchall()]
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


@app.get("/api/resources/{resource}/{record_id}")
def get_record(resource: str, record_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    table = table_name(generic_resource_name(resource))
    resource = resource.removeprefix("table_")
    with connection() as conn, conn.cursor() as cur:
        _, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng chưa có khóa chính để tra cứu")
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s LIMIT 1", (record_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu")
    return {"item": json_safe(scrub_row(resource, row))}


@app.get("/api/orders")
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0),
    payment: int | None = Query(None, ge=0),
    city: int | None = Query(None, ge=0),
    district: int | None = Query(None, ge=0),
    wards: int | None = Query(None, ge=0),
    date_from: int | None = Query(None, ge=0),
    date_to: int | None = Query(None, ge=0),
    price_from: float | None = Query(None, ge=0, allow_inf_nan=False),
    price_to: float | None = Query(None, ge=0, allow_inf_nan=False),
    keyword: str | None = Query(None, max_length=200),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table, detail_table = table_name("order"), table_name("order_detail")
    clauses, params = ["id<>0"], []
    if status is not None:
        clauses.append("`tinhtrang`=%s")
        params.append(status)
    for field, value in (("httt", payment), ("city", city), ("district", district), ("wards", wards)):
        if value:
            clauses.append(f"`{field}`=%s")
            params.append(value)
    if date_from is not None:
        clauses.append("ngaytao>=%s")
        params.append(date_from)
    if date_to is not None:
        clauses.append("ngaytao<=%s")
        params.append(date_to)
    if price_from is not None:
        clauses.append("tonggia>=%s")
        params.append(price_from)
    if price_to is not None:
        clauses.append("tonggia<=%s")
        params.append(price_to)
    if keyword:
        clauses.append("(hoten LIKE %s OR email LIKE %s OR dienthoai LIKE %s OR madonhang LIKE %s)")
        params.extend([f"%{keyword}%"] * 4)
    where = " AND ".join(clauses)
    with connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS total,MIN(tonggia) AS min_total,MAX(tonggia) AS max_total FROM `{table}` WHERE {where}", params)
        summary = cur.fetchone()
        cur.execute(
            f"SELECT * FROM `{table}` WHERE {where} ORDER BY ngaytao DESC LIMIT %s OFFSET %s",
            [*params, page_size, (page - 1) * page_size],
        )
        items = cur.fetchall()
        cur.execute(f"SELECT tinhtrang,COUNT(*) AS count,COALESCE(SUM(tonggia),0) AS total FROM `{table}` GROUP BY tinhtrang")
        status_rows = cur.fetchall()
    return {
        "items": json_safe(items), "page": page, "page_size": page_size, "total": int(summary["total"] or 0),
        "min_total": float(summary["min_total"] or 0), "max_total": float(summary["max_total"] or 0),
        "status_totals": {str(int(row["tinhtrang"] or 0)): {"count": int(row["count"]), "total": float(row["total"] or 0)} for row in status_rows},
    }


@app.get("/api/orders/{order_id}")
def get_order(order_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT * FROM `{table_name('order')}` WHERE id=%s LIMIT 1", (order_id,))
        order = cur.fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        cur.execute(f"SELECT * FROM `{table_name('order_detail')}` WHERE id_order=%s ORDER BY id DESC", (order_id,))
        details = cur.fetchall()
    return {"item": json_safe(order), "details": json_safe(details)}


@app.patch("/api/orders/{order_id}")
def update_order(order_id: int, payload: OrderSavePayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    table = table_name("order")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = clean_write_data("order", dict(payload.data), columns, primary)
        cur.execute(f"SELECT id FROM `{table}` WHERE id=%s LIMIT 1", (order_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng")
        cur.execute(f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in data) + " WHERE id=%s", [*data.values(), order_id])
        conn.commit()
    return {"id": order_id, "success": True}


@app.delete("/api/orders/{order_id}")
def delete_order(order_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return delete_orders([order_id])


@app.delete("/api/orders")
def bulk_delete_orders(payload: OrderDeletePayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return delete_orders(sorted(set(payload.ids)))


def delete_orders(ids: list[int]) -> dict[str, Any]:
    if not ids or len(ids) > 200 or any(item < 1 for item in ids):
        raise HTTPException(status_code=400, detail="Danh sách mã đơn không hợp lệ")
    deleted = 0
    with connection() as conn, conn.cursor() as cur:
        for order_id in ids:
            cur.execute(f"SELECT id FROM `{table_name('order')}` WHERE id=%s LIMIT 1", (order_id,))
            if not cur.fetchone():
                continue
            cur.execute(f"DELETE FROM `{table_name('order_detail')}` WHERE id_order=%s", (order_id,))
            cur.execute(f"DELETE FROM `{table_name('order')}` WHERE id=%s", (order_id,))
            deleted += cur.rowcount
        conn.commit()
    return {"deleted": deleted, "success": True}


def account_table(resource: str) -> str:
    if resource not in GENERIC_ACCOUNT_RESOURCES:
        raise HTTPException(status_code=404, detail="Loại tài khoản không được hỗ trợ")
    return table_name(resource)


def ensure_active_admin_remains(cur: Any, removed_ids: list[int]) -> None:
    table = table_name("user")
    placeholders = ",".join(["%s"] * len(removed_ids)) if removed_ids else ""
    where = "role=3 AND hienthi>0"
    params: list[int] = []
    if removed_ids:
        where += f" AND id NOT IN ({placeholders})"
        params.extend(removed_ids)
    cur.execute(f"SELECT COUNT(*) AS n FROM `{table}` WHERE {where}", params)
    if int(cur.fetchone()["n"] or 0) < 1:
        raise HTTPException(status_code=409, detail="Không thể xóa hoặc tắt quản trị viên cuối cùng")


@app.get("/api/admin/accounts/{resource}")
def list_accounts(
    resource: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    keyword: str | None = Query(None, max_length=200),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = account_table(resource)
    clauses = ["id<>1"] if resource == "user" else ["id<>0"]
    params: list[Any] = []
    if keyword:
        clauses.append("(username LIKE %s OR ten LIKE %s)")
        params.extend([f"%{keyword}%"] * 2)
    where = " AND ".join(clauses)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        order = "stt,id DESC" if "stt" in columns else f"`{primary}` DESC"
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}` WHERE {where}", params)
        total = int(cur.fetchone()["total"] or 0)
        cur.execute(f"SELECT * FROM `{table}` WHERE {where} ORDER BY {order} LIMIT %s OFFSET %s", [*params, page_size, (page - 1) * page_size])
        rows = [scrub_row(resource, row) for row in cur.fetchall()]
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


@app.get("/api/admin/accounts/{resource}/{account_id}")
def get_account(resource: str, account_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    table = account_table(resource)
    if resource == "user" and account_id == 1:
        raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
    with connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT * FROM `{table}` WHERE id=%s LIMIT 1", (account_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    return {"item": json_safe(scrub_row(resource, row))}


def save_account(resource: str, payload: AccountSavePayload, account_id: int | None = None, actor_id: int | None = None) -> dict[str, Any]:
    table = account_table(resource)
    if resource == "user" and account_id == 1:
        raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
    if payload.password is not None and payload.password != "" and len(payload.password) < 12:
        raise HTTPException(status_code=422, detail="Mật khẩu mới cần có ít nhất 12 ký tự")
    data = dict(payload.data)
    for field in SENSITIVE_FIELDS:
        data.pop(field, None)
    normalize_account_profile_fields(data)
    secret, salt = env("SOTA_LEGACY_SECRET"), env("SOTA_LEGACY_SALT")
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = clean_write_data(resource, data, columns, primary)
        if data.get("avatar") not in (None, "") and safe_upload_path("user", str(data["avatar"])) is None:
            raise HTTPException(status_code=400, detail="Avatar phải là tệp đã tải lên thư mục user")
        if resource == "user":
            data["role"] = 3
            if payload.password and "password_hash_v2" not in columns:
                raise HTTPException(status_code=503, detail="Cần áp dụng migration password_hash_v2 trước")
        if "username" in data:
            username = str(data["username"]).strip()
            if not re.fullmatch(r"[A-Za-z0-9_.@+-]{3,100}", username):
                raise HTTPException(status_code=422, detail="Tên đăng nhập chỉ dùng chữ, số và . _ @ + -")
            data["username"] = username
            cur.execute(f"SELECT id FROM `{table}` WHERE username=%s AND id<>%s LIMIT 1", (username, account_id or 0))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Tên đăng nhập đã tồn tại")
        elif not account_id:
            raise HTTPException(status_code=422, detail="Tài khoản mới cần có tên đăng nhập")
        if not account_id:
            if not payload.password:
                raise HTTPException(status_code=422, detail="Tài khoản mới cần có mật khẩu")
            if "hienthi" in columns and "hienthi" not in data:
                data["hienthi"] = 1
            if resource == "user":
                data["password_hash_v2"] = hash_password_v2(payload.password)
                data["password"] = hashlib.md5((secret + payload.password + salt).encode()).hexdigest() if (secret and salt) else ""
            else:
                data["password"] = hashlib.md5(payload.password.encode()).hexdigest()
        elif payload.password:
            if resource == "user":
                data["password_hash_v2"] = hash_password_v2(payload.password)
                data["password"] = hashlib.md5((secret + payload.password + salt).encode()).hexdigest() if (secret and salt) else ""
                if "user_token" in columns:
                    data["user_token"] = secrets.token_hex(16)
                if "login_session" in columns:
                    data["login_session"] = ""
                if "quyen" in columns:
                    data["quyen"] = ""
            else:
                data["password"] = hashlib.md5(payload.password.encode()).hexdigest()
        if not account_id and "ngaytao" in columns and "ngaytao" not in data:
            data["ngaytao"] = int(time.time())
        keys = list(data)
        if account_id:
            select_cols = ["id", "hienthi"]
            if resource == "user" and "role" in columns:
                select_cols.append("role")
            if "avatar" in columns:
                select_cols.append("avatar")
            cur.execute(f"SELECT {','.join(f'`{c}`' for c in select_cols)} FROM `{table}` WHERE id=%s LIMIT 1", (account_id,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
            if resource == "user" and data.get("hienthi") is not None:
                try:
                    requested_visible = int(data["hienthi"])
                except (TypeError, ValueError) as exc:
                    raise HTTPException(status_code=422, detail="Trạng thái tài khoản không hợp lệ") from exc
                if requested_visible not in {0, 1}:
                    raise HTTPException(status_code=422, detail="Trạng thái tài khoản không hợp lệ")
                if requested_visible == 0 and int(existing.get("hienthi") or 0) > 0:
                    if actor_id == account_id:
                        raise HTTPException(status_code=409, detail="Không thể tắt tài khoản đang đăng nhập")
                    if int(existing.get("role") or 0) == 3:
                        ensure_active_admin_remains(cur, [account_id])
            if "avatar" in data and "avatar" in columns:
                old_avatar = str(existing.get("avatar") or "")
                new_avatar = str(data.get("avatar") or "")
                if old_avatar and new_avatar != old_avatar:
                    files_to_remove.append(("user", old_avatar))
            if keys:
                cur.execute(f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in keys) + " WHERE id=%s", [data[key] for key in keys] + [account_id])
            saved_id = account_id
        else:
            cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [data[key] for key in keys])
            saved_id = int(cur.lastrowid)
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"id": saved_id, "success": True}


@app.post("/api/admin/accounts/{resource}", status_code=201)
def create_account(resource: str, payload: AccountSavePayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return save_account(resource, payload, actor_id=int(_["id"]))


@app.patch("/api/admin/accounts/{resource}/{account_id}")
def update_account(resource: str, account_id: int, payload: AccountSavePayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return save_account(resource, payload, account_id, int(_["id"]))


@app.delete("/api/admin/accounts/{resource}/{account_id}")
def delete_account(resource: str, account_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    current_user = _
    if resource not in GENERIC_ACCOUNT_RESOURCES or (resource == "user" and account_id in {1, int(current_user["id"])}):
        raise HTTPException(status_code=403, detail="Không được xóa tài khoản này")
    table = account_table(resource)
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        select_cols = ["id"]
        if resource == "user":
            select_cols.extend(c for c in ("role", "hienthi") if c in columns)
        if "avatar" in columns:
            select_cols.append("avatar")
        cur.execute(f"SELECT {','.join(f'`{c}`' for c in select_cols)} FROM `{table}` WHERE id=%s LIMIT 1", (account_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
        if resource == "user" and int(row.get("role") or 0) == 3 and int(row.get("hienthi") or 0) > 0:
            ensure_active_admin_remains(cur, [account_id])
        if row.get("avatar"):
            files_to_remove.append(("user", str(row["avatar"])))
        cur.execute(f"DELETE FROM `{table}` WHERE id=%s", (account_id,))
        deleted = cur.rowcount
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    remove_unreferenced_uploads(files_to_remove)
    return {"deleted": 1, "success": True}


@app.delete("/api/admin/accounts/{resource}")
def bulk_delete_accounts(resource: str, payload: OrderDeletePayload, current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if resource not in GENERIC_ACCOUNT_RESOURCES:
        raise HTTPException(status_code=404, detail="Loại tài khoản không được hỗ trợ")
    ids = sorted(set(payload.ids))
    if len(ids) > 200 or any(item < 1 for item in ids):
        raise HTTPException(status_code=400, detail="Danh sách tài khoản không hợp lệ")
    if resource == "user":
        ids = [item for item in ids if item not in {1, int(current_user["id"])}]
    table = account_table(resource)
    if not ids:
        return {"deleted": 0, "success": True}
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        if resource == "user":
            ensure_active_admin_remains(cur, ids)
        placeholders = ",".join(["%s"] * len(ids))
        if "avatar" in columns:
            cur.execute(f"SELECT avatar FROM `{table}` WHERE id IN ({placeholders})", ids)
            for row in cur.fetchall() or []:
                if row and row.get("avatar"):
                    files_to_remove.append(("user", str(row["avatar"])))
        cur.execute(f"DELETE FROM `{table}` WHERE id IN ({placeholders})", ids)
        deleted = cur.rowcount
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"deleted": deleted, "success": True}


JSON_COLUMN_NAMES = frozenset({"options", "options2"})


def clean_write_data(resource: str, data: dict[str, Any], columns: list[str], primary: str | None) -> dict[str, Any]:
    unknown = set(data) - set(columns)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Có trường không tồn tại: {', '.join(sorted(unknown))}")
    if resource in {"user", "member"} and set(data) & SENSITIVE_FIELDS:
        raise HTTPException(status_code=400, detail="Trường xác thực chỉ được cập nhật qua luồng quản lý người dùng riêng")
    if primary:
        data.pop(primary, None)
    if not data:
        raise HTTPException(status_code=400, detail="Không có trường dữ liệu để lưu")
    normalized: dict[str, Any] = {}
    for key, value in data.items():
        _assert_finite_json_value(value, field_name=key)
        if isinstance(value, (dict, list)):
            if key in JSON_COLUMN_NAMES or key.endswith("_json"):
                normalized[key] = json.dumps(value, ensure_ascii=False, allow_nan=False)
            else:
                raise HTTPException(
                    status_code=422,
                    detail=f"Trường '{key}' phải là kiểu dữ liệu đơn (chuỗi/số), không chấp nhận object hoặc mảng",
                )
        else:
            normalized[key] = value
    return normalized


def validate_upload_references(resource: str, data: dict[str, Any], component: str | None = None) -> None:
    bucket = component or {
        "product": "product", "product_mau": "color", "news": "news", "photo": "photo",
        "static": "news", "seopage": "seopage", "tags": "tags", "pushonesignal": "sync",
    }.get(resource, "")
    for field in ("photo", "photo1", "icon", "banner"):
        filename = data.get(field)
        if filename in (None, ""):
            continue
        field_bucket = "seopage" if field == "banner" and resource == "seopage" else bucket
        if not field_bucket or safe_upload_path(field_bucket, filename) is None:
            raise HTTPException(status_code=400, detail=f"Tệp {field} không hợp lệ hoặc chưa được tải lên")
    filename = data.get("taptin")
    if filename not in (None, "") and safe_upload_path("file", filename) is None:
        raise HTTPException(status_code=400, detail="Tệp đính kèm không hợp lệ hoặc chưa được tải lên")


def prepare_legacy_generic_write(resource: str, data: dict[str, Any], columns: list[str], creating: bool) -> None:
    now = int(time.time())
    if resource in {"city", "district", "wards", "street"}:
        if "ten" in data and "tenkhongdau" in columns:
            data["tenkhongdau"] = title_slug(str(data.get("ten") or ""))
        if "hienthi" in columns:
            data["hienthi"] = int(bool(data.get("hienthi", 0)))
        timestamp_field = "ngaytao" if creating else "ngaysua"
        if timestamp_field in columns:
            data[timestamp_field] = now
        if resource == "wards" and "gia" in data:
            data["gia"] = str(data["gia"] or "0").replace(",", "")
    elif resource == "pushonesignal" and "date" in columns:
        data["date"] = now


@app.post("/api/resources/{resource}", status_code=201)
def create_record(resource: str, payload: RecordPayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    normalized_resource = resource.removeprefix("table_")
    if normalized_resource in {"product", "news", *TAXONOMY_DELETE_ACTIONS.keys()}:
        raise HTTPException(status_code=405, detail="Dùng API lưu nội dung/danh mục có type và scope SEO/gallery")
    table = table_name(generic_resource_name(resource))
    if normalized_resource in READ_ONLY_TABLES:
        raise HTTPException(status_code=405, detail="Nhóm dữ liệu này chỉ đọc")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = clean_write_data(normalized_resource, dict(payload.data), columns, primary)
        prepare_legacy_generic_write(normalized_resource, data, columns, creating=True)
        validate_upload_references(normalized_resource, data)
        keys = list(data)
        cur.execute(
            f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})",
            [data[key] for key in keys],
        )
        record_id = cur.lastrowid
        conn.commit()
    return {"id": record_id, "success": True}


@app.patch("/api/resources/{resource}/sort")
def sort_records(
    resource: str,
    payload: dict[str, list[int]],
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    normalized_resource = resource.removeprefix("table_")
    if normalized_resource in {"product", "news", *TAXONOMY_DELETE_ACTIONS.keys()}:
        raise HTTPException(status_code=405, detail="Dùng API lưu có type để giữ đúng scope nội dung")
    table = table_name(generic_resource_name(resource))
    if normalized_resource in READ_ONLY_TABLES:
        raise HTTPException(status_code=405, detail="Nhóm dữ liệu này chỉ đọc")
    ids = payload.get("ids", [])
    if not isinstance(ids, list) or len(ids) > 1000 or any(not isinstance(item, int) or item < 1 for item in ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if "stt" not in columns or not primary:
            raise HTTPException(status_code=409, detail="Bảng này không hỗ trợ sắp xếp")
        ordered_pairs = sorted(
            ((record_id, position) for position, record_id in enumerate(ids, 1)),
            key=lambda pair: pair[0],
        )
        for record_id, position in ordered_pairs:
            cur.execute(f"UPDATE `{table}` SET `stt`=%s WHERE `{primary}`=%s", (position, record_id))
        conn.commit()
    return {"updated": len(ids)}


@app.patch("/api/resources/{resource}/{record_id}")
def update_record(
    resource: str,
    record_id: int,
    payload: RecordPayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    normalized_resource = resource.removeprefix("table_")
    if normalized_resource in {"product", "news", *TAXONOMY_DELETE_ACTIONS.keys()}:
        raise HTTPException(status_code=405, detail="Dùng API lưu nội dung/danh mục có type và scope SEO/gallery")
    table = table_name(generic_resource_name(resource))
    resource = normalized_resource
    if resource in READ_ONLY_TABLES:
        raise HTTPException(status_code=405, detail="Nhóm dữ liệu này chỉ đọc")
    files: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng chưa có khóa chính để cập nhật")
        data = clean_write_data(resource, dict(payload.data), columns, primary)
        prepare_legacy_generic_write(resource, data, columns, creating=False)
        validate_upload_references(resource, data)
        if resource == "user" and record_id == 1:
            raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
        if resource == "pushonesignal" and "photo" in data:
            cur.execute(f"SELECT photo FROM `{table}` WHERE `{primary}`=%s LIMIT 1", (record_id,))
            old = cur.fetchone()
            if old and old.get("photo") and old["photo"] != data.get("photo"):
                files.append(("sync", str(old["photo"])))
        cur.execute(
            f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in data) + f" WHERE `{primary}`=%s",
            [*data.values(), record_id],
        )
        changed = cur.rowcount
        conn.commit()
    if not changed:
        raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu cần cập nhật")
    return {"id": record_id, "files_removed": remove_unreferenced_uploads(files), "success": True}


@app.delete("/api/resources/{resource}/{record_id}")
def delete_record(resource: str, record_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource in {"product", "news", "gallery", *TAXONOMY_DELETE_ACTIONS.keys()}:
        raise HTTPException(status_code=405, detail="Dùng API xóa nội dung có type để dọn SEO và gallery an toàn")
    table = table_name(generic_resource_name(resource))
    if resource in READ_ONLY_TABLES:
        raise HTTPException(status_code=405, detail="Nhóm dữ liệu này chỉ đọc")
    files: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng chưa có khóa chính để xóa")
        if resource == "user" and record_id == 1:
            raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
        if resource in {"photo", "tags", "static", "seopage", "pushonesignal"}:
            cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s LIMIT 1", (record_id,))
            row = cur.fetchone()
            if row:
                bucket = {"photo": "photo", "tags": "tags", "static": "news", "seopage": "seopage", "pushonesignal": "sync"}[resource]
                for field in ("photo", "photo1", "icon", "banner", "taptin"):
                    if field in columns and row.get(field):
                        field_bucket = "file" if field == "taptin" else "seopage" if field == "banner" and resource == "seopage" else bucket
                        files.append((field_bucket, str(row[field])))
        cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s", (record_id,))
        deleted = cur.rowcount
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu cần xóa")
    return {"id": record_id, "files_removed": remove_unreferenced_uploads(files), "success": True}


@app.delete("/api/resources/{resource}")
def bulk_delete_records(resource: str, payload: OrderDeletePayload, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource in {"product", "news", "gallery", *TAXONOMY_DELETE_ACTIONS.keys()}:
        raise HTTPException(status_code=405, detail="Dùng API xóa nội dung có type")
    table = table_name(generic_resource_name(resource))
    if resource in READ_ONLY_TABLES:
        raise HTTPException(status_code=405, detail="Nhóm dữ liệu này chỉ đọc")
    if len(payload.ids) > 200 or any(item < 1 for item in payload.ids):
        raise HTTPException(status_code=400, detail="Danh sách mã cần xóa không hợp lệ")
    ids = sorted(set(payload.ids))
    if not ids:
        raise HTTPException(status_code=400, detail="Cần chọn ít nhất một mục")
    files: list[tuple[str, str]] = []
    deleted = 0
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng chưa có khóa chính để xóa")
        for record_id in ids:
            if resource in {"photo", "tags", "static", "seopage", "pushonesignal"}:
                cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s LIMIT 1", (record_id,))
                row = cur.fetchone()
                if row:
                    bucket = {"photo": "photo", "tags": "tags", "static": "news", "seopage": "seopage", "pushonesignal": "sync"}[resource]
                    for field in ("photo", "photo1", "icon", "banner", "taptin"):
                        if field in columns and row.get(field):
                            field_bucket = "file" if field == "taptin" else "seopage" if field == "banner" and resource == "seopage" else bucket
                            files.append((field_bucket, str(row[field])))
            cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s", (record_id,))
            deleted += cur.rowcount
        conn.commit()
    return {"deleted": deleted, "files_removed": remove_unreferenced_uploads(files), "success": True}


class ToggleStatusRequest(BaseModel):
    resource: str
    id: int = Field(gt=0)
    field: str = "hienthi"
    type: str | None = Field(default=None, max_length=100)


def resolve_admin_inline_target(raw_resource: str, type_value: str | None) -> tuple[str, str, bool]:
    resource = raw_resource.removeprefix("table_")
    if (
        resource in DISABLED_RESOURCES
        or resource in READ_ONLY_TABLES
        or resource in (SCOPED_ONLY_RESOURCES - {"contact", "newsletter", "photo", "gallery"})
    ):
        raise HTTPException(status_code=404, detail="Tài nguyên không hỗ trợ cập nhật trực tiếp")
    if resource == "gallery":
        raise HTTPException(status_code=404, detail="Gallery chỉ được cập nhật qua /api/galleries có đầy đủ scope")
    if resource in ORDER_RESOURCES:
        raise HTTPException(status_code=404, detail="Đơn hàng chỉ được cập nhật qua API đơn hàng")
    if resource == "lang" and not env_bool("SOTA_LANGUAGE_TOOLS_ENABLED"):
        raise HTTPException(status_code=404, detail="Quản lý ngôn ngữ đang tắt trong cấu hình Sota")
    if resource == "excel" and not env_bool("SOTA_PRODUCT_IMPORT_ENABLED"):
        raise HTTPException(status_code=404, detail="Import sản phẩm đang tắt trong cấu hình Sota")
    table = account_table(resource) if resource in GENERIC_ACCOUNT_RESOURCES else table_name(resource)
    type_scoped = resource in {
        "product", "news", "photo", "contact", "newsletter", *TAXONOMY_DELETE_ACTIONS.keys()
    }
    if type_scoped:
        if not type_value:
            raise HTTPException(status_code=400, detail="type là bắt buộc cho nội dung, danh mục và hộp thư")
        if resource == "newsletter":
            require_active_newsletter_type(type_value)
    return resource, table, type_scoped


@app.post("/api/admin/status")
def toggle_status(payload: ToggleStatusRequest, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    current_user = _
    resource, table, type_scoped = resolve_admin_inline_target(payload.resource, payload.type)
    if resource in GENERIC_ACCOUNT_RESOURCES and payload.field != "hienthi":
        raise HTTPException(status_code=400, detail="Tài khoản chỉ hỗ trợ bật/tắt trạng thái")
    if resource == "user" and payload.id == 1:
        raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
    if payload.field not in {"hienthi", "noibat", "tinhtrang"}:
        raise HTTPException(status_code=400, detail="Trường trạng thái không được hỗ trợ")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if payload.field not in columns or not primary:
            raise HTTPException(status_code=409, detail="Bảng không có trường trạng thái tương ứng")
        if type_scoped and "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng không có trường type để giới hạn phạm vi")
        where = f"`{primary}`=%s" + (" AND type=%s" if type_scoped else "")
        if resource == "photo" and "act" in columns:
            where += " AND act<>'photo_static'"
        params = (payload.id, payload.type) if type_scoped else (payload.id,)
        cur.execute(f"SELECT `{payload.field}` AS current FROM `{table}` WHERE {where} LIMIT 1", params)
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu")
        new_value = 0 if int(row["current"] or 0) > 0 else 1
        if resource == "user" and payload.field == "hienthi" and new_value == 0:
            if payload.id == int(current_user["id"]):
                raise HTTPException(status_code=409, detail="Không thể tắt tài khoản đang đăng nhập")
            ensure_active_admin_remains(cur, [payload.id])
        update_params = (new_value, payload.id, payload.type) if type_scoped else (new_value, payload.id)
        cur.execute(f"UPDATE `{table}` SET `{payload.field}`=%s WHERE {where}", update_params)
        conn.commit()
    return {"id": payload.id, "field": payload.field, "value": new_value}


class UpdateSttRequest(BaseModel):
    resource: str = Field(min_length=1, max_length=40)
    id: int = Field(gt=0)
    value: int = Field(ge=0, le=2_147_483_647)
    type: str | None = Field(default=None, max_length=100)


@app.post("/api/admin/stt")
def update_stt(payload: UpdateSttRequest, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    resource, table, type_scoped = resolve_admin_inline_target(payload.resource, payload.type)
    if resource == "user" and payload.id == 1:
        raise HTTPException(status_code=403, detail="Tài khoản quản trị gốc được bảo vệ")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if "stt" not in columns or not primary:
            raise HTTPException(status_code=409, detail="Bảng không hỗ trợ sắp xếp")
        if type_scoped and "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng không có trường type để giới hạn phạm vi")
        where = f"`{primary}`=%s" + (" AND type=%s" if type_scoped else "")
        if resource == "photo" and "act" in columns:
            where += " AND act<>'photo_static'"
        params = (payload.id, payload.type) if type_scoped else (payload.id,)
        cur.execute(f"SELECT `{primary}` FROM `{table}` WHERE {where} LIMIT 1", params)
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ liệu cần sắp xếp")
        update_params = (payload.value, payload.id, payload.type) if type_scoped else (payload.value, payload.id)
        cur.execute(f"UPDATE `{table}` SET `stt`=%s WHERE {where}", update_params)
        conn.commit()
    return {"id": payload.id, "stt": payload.value, "success": True}


@app.get("/api/admin/categories")
def admin_categories(
    table: str = Query(..., min_length=1, max_length=40),
    level: int = Query(0, ge=0, le=2),
    parent_id: int = Query(0, ge=0),
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = table.removeprefix("table_")
    if resource not in {"product_cat", "product_item", "product_sub", "news_cat", "news_item", "news_sub"}:
        raise HTTPException(status_code=400, detail="Bảng danh mục không được hỗ trợ")
    parent_column = {0: "id_list", 1: "id_cat", 2: "id_item"}[level]
    if not parent_id:
        return {"items": []}
    db_table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, db_table)
        if parent_column not in columns:
            raise HTTPException(status_code=400, detail="Cấp danh mục không khớp với bảng")
        cur.execute(
            f"SELECT id,tenvi FROM `{db_table}` WHERE `{parent_column}`=%s AND type=%s ORDER BY stt,id DESC",
            (parent_id, type),
        )
        rows = cur.fetchall()
    return {"items": [{"id": row["id"], "label": row["tenvi"]} for row in rows]}


@app.get("/api/admin/places")
def admin_places(
    table: str = Query(..., min_length=1, max_length=40),
    level: int = Query(0, ge=0, le=2),
    parent_id: int = Query(0, ge=0),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = table.removeprefix("table_")
    if resource not in {"district", "wards", "street"}:
        raise HTTPException(status_code=400, detail="Bảng địa điểm không được hỗ trợ")
    expected_level = {"district": 0, "wards": 1, "street": 2}[resource]
    if level != expected_level:
        raise HTTPException(status_code=400, detail="Cấp địa điểm không khớp với bảng")
    parent_column = {"district": "id_city", "wards": "id_district", "street": "id_wards"}[resource]
    db_table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, db_table)
        if parent_column not in columns:
            raise HTTPException(status_code=400, detail="Cấp địa điểm không khớp với bảng")
        cur.execute(
            f"SELECT id,ten FROM `{db_table}` WHERE `{parent_column}`=%s ORDER BY id ASC",
            (parent_id,),
        )
        rows = cur.fetchall()
    return {"items": [{"id": row["id"], "label": row["ten"]} for row in rows]}


def _infer_slug_resource_from_referer(referer: str, allowed: tuple[str, ...]) -> str:
    if not referer:
        return ""
    try:
        parsed = urllib.parse.urlsplit(referer)
        qs = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    except ValueError:
        return ""
    com = str(qs.get("com", "")).strip().lower()
    act = str(qs.get("act", "")).strip().lower()
    if com not in {"product", "news"}:
        return ""
    for suffix in ("_list", "_cat", "_item", "_sub", "_brand"):
        if act.endswith(suffix):
            candidate = f"{com}{suffix}"
            return candidate if candidate in allowed else ""
    if act in {"edit", "save", "man", "add"}:
        return com if com in allowed else ""
    return ""


@app.get("/api/admin/slug-check")
def check_slug(
    request: Request,
    slug: str = Query(..., min_length=1, max_length=255),
    record_id: int = Query(0, ge=0),
    copy: bool = False,
    resource: str | None = Query(None, max_length=40),
    table: str | None = Query(None, max_length=40),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    resources_to_check = (
        "product_list", "product_cat", "product_item", "product_sub", "product_brand", "product",
        "news_list", "news_cat", "news_item", "news_sub", "news",
    )
    target_resource = (resource or table or "").strip().removeprefix("table_")
    if target_resource and target_resource not in resources_to_check:
        raise HTTPException(status_code=400, detail="Nhóm nội dung kiểm tra slug không hợp lệ")
    if not target_resource and record_id and not copy:
        target_resource = _infer_slug_resource_from_referer(request.headers.get("referer", ""), resources_to_check)
    found = False
    with connection() as conn, conn.cursor() as cur:
        for current_resource in resources_to_check:
            db_table = table_name(current_resource)
            try:
                columns, primary = table_columns(conn, db_table)
            except pymysql.MySQLError as exc:
                if exc.args and exc.args[0] == 1146:
                    continue
                raise
            if not primary:
                continue
            slug_columns = [name for name in ("tenkhongdauvi", "tenkhongdauen") if name in columns]
            if not slug_columns:
                continue
            clauses = [f"`{name}`=%s" for name in slug_columns]
            params: list[Any] = [slug] * len(slug_columns)
            sql = f"SELECT `{primary}` FROM `{db_table}` WHERE (" + " OR ".join(clauses) + ")"
            if record_id and not copy and target_resource == current_resource:
                sql += f" AND `{primary}`<>%s"
                params.append(record_id)
            sql += " LIMIT 1"
            cur.execute(sql, params)
            if cur.fetchone():
                found = True
                break
    return {"available": not found}


@app.get("/api/admin/notifications")
def notification_counts(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    newsletter_types = sorted(configured_newsletter_types())
    with connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM `" + table_name("contact") + "` WHERE hienthi=0 AND type='contact'")
        contact_count = int(cur.fetchone()["n"])
        cur.execute("SELECT COUNT(*) AS n FROM `" + table_name("contact") + "` WHERE hienthi=0 AND type='baogia'")
        quote_count = int(cur.fetchone()["n"])
        placeholders = ",".join(["%s"] * len(newsletter_types))
        cur.execute(
            f"SELECT type,COUNT(*) AS n FROM `{table_name('newsletter')}` "
            f"WHERE hienthi=0 AND type IN ({placeholders}) GROUP BY type",
            newsletter_types,
        )
        newsletter = {str(row["type"]): int(row["n"]) for row in cur.fetchall()}
        cur.execute(f"SELECT COUNT(*) AS n FROM `{table_name('order')}` WHERE tinhtrang=1")
        order_count = int(cur.fetchone()["n"])
    return {
        "total": contact_count + quote_count + sum(newsletter.values()) + order_count,
        "contact": contact_count,
        "quote": quote_count,
        "order": order_count,
        "newsletter": newsletter,
    }


ALLOWED_ADMIN_QR_TARGETS = frozenset({"phieu-dang-ky", "dang-ky-tap-huan"})
DASHBOARD_INBOX_SUMMARY_FIELDS = (
    "id",
    "ten",
    "dienthoai",
    "email",
    "chude",
    "tieude",
    "ngaytao",
    "tinhtrang",
    "hienthi",
)


def local_midnight_timestamp(target_date: date) -> int:
    return int(datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0).astimezone().timestamp())


def validate_qr_public_base_url() -> str:
    base_url = env("PUBLIC_BASE_URL").strip().rstrip("/")
    if not base_url or any(ch.isspace() for ch in base_url):
        raise HTTPException(status_code=503, detail="Cần cấu hình PUBLIC_BASE_URL hợp lệ để tạo mã QR")
    parsed = urllib.parse.urlparse(base_url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or not parsed.hostname
        or parsed.query
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
        or "@" in parsed.netloc
    ):
        raise HTTPException(status_code=503, detail="Cần cấu hình PUBLIC_BASE_URL hợp lệ để tạo mã QR")
    if env("APP_ENV").strip().lower() == "production" and parsed.scheme != "https":
        raise HTTPException(status_code=503, detail="Cần cấu hình PUBLIC_BASE_URL hợp lệ để tạo mã QR")
    return base_url


def fetch_dashboard_inbox_summary(
    conn: pymysql.Connection,
    cur: Any,
    resource: str,
    type_value: str,
    schema_cache: dict[str, tuple[list[str], str | None]],
) -> dict[str, Any]:
    table = table_name(resource)
    if table not in schema_cache:
        schema_cache[table] = table_columns(conn, table)
    columns, primary = schema_cache[table]
    if not primary or not IDENTIFIER.fullmatch(primary) or "type" not in columns:
        raise HTTPException(status_code=409, detail="Bảng hộp thư không có cấu trúc type/id")
    if "hienthi" in columns:
        cur.execute(
            f"SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN `hienthi`=0 THEN 1 ELSE 0 END), 0) AS unread "
            f"FROM `{table}` WHERE `type`=%s",
            (type_value,),
        )
    else:
        cur.execute(
            f"SELECT COUNT(*) AS total, 0 AS unread FROM `{table}` WHERE `type`=%s",
            (type_value,),
        )
    counts = cur.fetchone() or {}
    total = int(counts.get("total") or 0)
    unread = int(counts.get("unread") or 0)

    selected = [col for col in DASHBOARD_INBOX_SUMMARY_FIELDS if col in columns and IDENTIFIER.fullmatch(col)]
    if primary not in selected:
        selected.insert(0, primary)
    cur.execute(
        f"SELECT {','.join(f'`{col}`' for col in selected)} FROM `{table}` "
        f"WHERE `type`=%s ORDER BY `{primary}` DESC LIMIT 8",
        (type_value,),
    )
    latest = cur.fetchall()
    return {
        "unread": unread,
        "total": total,
        "latest": json_safe(latest),
    }


@app.get("/api/admin/dashboard")
def admin_dashboard(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    now_dt = datetime.now().astimezone()
    now_ts = int(now_dt.timestamp())
    today_date = now_dt.date()
    today_ts = local_midnight_timestamp(today_date)
    yesterday_ts = local_midnight_timestamp(today_date - timedelta(days=1))
    week_ts = local_midnight_timestamp(today_date - timedelta(days=today_date.weekday()))
    month_ts = local_midnight_timestamp(today_date.replace(day=1))

    online_table = table_name("user_online")
    counter_table = table_name("counter")
    order_table = table_name("order")
    schema_cache: dict[str, tuple[list[str], str | None]] = {}

    with connection() as conn, conn.cursor() as cur:
        online_columns, _ = table_columns(conn, online_table)
        if "time" in online_columns:
            cur.execute(f"SELECT COUNT(*) AS n FROM `{online_table}` WHERE `time` >= %s", (now_ts - 600,))
            online = int((cur.fetchone() or {}).get("n") or 0)
        else:
            online = 0

        counter_columns, counter_pk = table_columns(conn, counter_table)
        if not counter_pk or not IDENTIFIER.fullmatch(counter_pk) or "tm" not in counter_columns:
            raise HTTPException(status_code=409, detail="Bảng thống kê truy cập thiếu khóa chính hoặc trường tm")
        cur.execute(
            f"SELECT COALESCE(MAX(`{counter_pk}`), 0) AS max_id, "
            f"COUNT(*) AS row_count, "
            f"COALESCE(SUM(CASE WHEN `tm` >= %s THEN 1 ELSE 0 END), 0) AS today, "
            f"COALESCE(SUM(CASE WHEN `tm` >= %s AND `tm` < %s THEN 1 ELSE 0 END), 0) AS yesterday, "
            f"COALESCE(SUM(CASE WHEN `tm` >= %s THEN 1 ELSE 0 END), 0) AS week, "
            f"COALESCE(SUM(CASE WHEN `tm` >= %s THEN 1 ELSE 0 END), 0) AS month "
            f"FROM `{counter_table}`",
            (today_ts, yesterday_ts, today_ts, week_ts, month_ts),
        )
        counter_row = cur.fetchone() or {}
        visits = {
            "today": int(counter_row.get("today") or 0),
            "yesterday": int(counter_row.get("yesterday") or 0),
            "week": int(counter_row.get("week") or 0),
            "month": int(counter_row.get("month") or 0),
            "total": max(int(counter_row.get("max_id") or 0), int(counter_row.get("row_count") or 0)),
        }

        consultation = fetch_dashboard_inbox_summary(conn, cur, "newsletter", "dang-ky-tu-van", schema_cache)
        training = fetch_dashboard_inbox_summary(conn, cur, "newsletter", "dang-ky-tap-huan", schema_cache)
        contact_box = fetch_dashboard_inbox_summary(conn, cur, "contact", "contact", schema_cache)

        order_columns, order_pk = table_columns(conn, order_table)
        order_id_col = "id" if "id" in order_columns else order_pk
        if not order_id_col or not IDENTIFIER.fullmatch(order_id_col):
            raise HTTPException(status_code=409, detail="Bảng đơn hàng thiếu khóa chính")
        if "tinhtrang" in order_columns:
            cur.execute(
                f"SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN `tinhtrang`=1 THEN 1 ELSE 0 END), 0) AS pending "
                f"FROM `{order_table}` WHERE `{order_id_col}`<>0"
            )
        else:
            cur.execute(
                f"SELECT COUNT(*) AS total, 0 AS pending FROM `{order_table}` WHERE `{order_id_col}`<>0"
            )
        order_row = cur.fetchone() or {}
        orders_box = {
            "pending": int(order_row.get("pending") or 0),
            "total": int(order_row.get("total") or 0),
        }

    qr_links = {
        "phieu_dang_ky": {
            "preview_url": "/api/admin/qr/phieu-dang-ky.png?s=4",
            "download_url": "/api/admin/qr/phieu-dang-ky.png?s=16&download=1",
            "target_path": "/phieu-dang-ky",
        },
        "dang_ky_tap_huan": {
            "preview_url": "/api/admin/qr/dang-ky-tap-huan.png?s=4",
            "download_url": "/api/admin/qr/dang-ky-tap-huan.png?s=16&download=1",
            "target_path": "/dang-ky-tap-huan",
        },
    }
    return {
        "online": online,
        "visits": visits,
        "consultation": consultation,
        "training": training,
        "contact": contact_box,
        "orders": orders_box,
        "qr_links": qr_links,
    }


@app.get("/api/admin/statistics/visits")
def admin_visit_statistics(
    month: int | None = Query(None, ge=1, le=12),
    year: int | None = Query(None, ge=2000, le=2100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    now_dt = datetime.now().astimezone()
    target_year = now_dt.year if year is None else year
    target_month = now_dt.month if month is None else month
    days_in_month = calendar.monthrange(target_year, target_month)[1]

    start_date = date(target_year, target_month, 1)
    boundaries = [
        local_midnight_timestamp(start_date + timedelta(days=offset))
        for offset in range(days_in_month + 1)
    ]

    counter_table = table_name("counter")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, counter_table)
        if "tm" not in columns:
            raise HTTPException(status_code=409, detail="Bảng thống kê truy cập thiếu trường tm")
        case_exprs: list[str] = []
        params: list[int] = []
        for day_num in range(1, days_in_month + 1):
            case_exprs.append(
                f"COALESCE(SUM(CASE WHEN `tm` >= %s AND `tm` < %s THEN 1 ELSE 0 END), 0) AS `d_{day_num}`"
            )
            params.extend((boundaries[day_num - 1], boundaries[day_num]))
        params.extend((boundaries[0], boundaries[days_in_month]))
        cur.execute(
            f"SELECT {', '.join(case_exprs)} FROM `{counter_table}` WHERE `tm` >= %s AND `tm` < %s",
            params,
        )
        agg_row = cur.fetchone() or {}

    days: list[dict[str, Any]] = []
    month_total = 0
    for day_num in range(1, days_in_month + 1):
        count_d = int(agg_row.get(f"d_{day_num}") or 0)
        month_total += count_d
        days.append({
            "day": day_num,
            "date": f"{target_year:04d}-{target_month:02d}-{day_num:02d}",
            "visits": count_d,
        })
    return {
        "month": target_month,
        "year": target_year,
        "days_in_month": days_in_month,
        "total": month_total,
        "days": days,
    }


@app.get("/api/admin/qr/{target}.png")
def admin_qr_png(
    target: str,
    s: int = Query(8, ge=4, le=20),
    download: bool = Query(False),
    _: dict[str, Any] = Depends(get_current_user),
) -> Response:
    if target not in ALLOWED_ADMIN_QR_TARGETS:
        raise HTTPException(status_code=404, detail="Không tìm thấy mã QR yêu cầu")
    base_url = validate_qr_public_base_url()
    target_url = f"{base_url}/{target}"
    cache_dir = resolve_cache_dir()
    digest = hashlib.sha256(f"{target_url}|{s}".encode("utf-8")).hexdigest()[:16]
    cache_filename = f"qr_{target.replace('-', '')}_{digest}.png"
    cache_path = cache_dir / cache_filename
    if cache_path.is_symlink():
        raise HTTPException(status_code=409, detail="Tệp cache QR không hợp lệ")
    png_bytes: bytes | None = None
    try:
        descriptor = os.open(cache_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        descriptor = -1
    except OSError:
        raise HTTPException(status_code=409, detail="Tệp cache QR không hợp lệ")
    if descriptor >= 0:
        with os.fdopen(descriptor, "rb") as stream:
            png_bytes = stream.read()
    if not png_bytes:
        png_bytes = render_qr_png(target_url, scale=s, border=2)
        atomic_write_file(cache_path, png_bytes)
    disposition = "attachment" if download else "inline"
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'{disposition}; filename="qr-{target}-titkul.png"'},
    )


def compute_admin_runtime_flags() -> dict[str, bool]:
    try:
        ai_info = public_ai_settings()
        ai_configured = bool(ai_info.get("configured") or ai_info.get("has_api_key"))
    except Exception:
        ai_configured = False
    try:
        smtp_info = public_smtp_settings()
        smtp_configured = bool(smtp_info.get("configured"))
    except Exception:
        smtp_configured = False
    return {
        "product_import_enabled": env_bool("SOTA_PRODUCT_IMPORT_ENABLED"),
        "product_export_enabled": env_bool("SOTA_PRODUCT_EXPORT_ENABLED"),
        "site_settings_write_enabled": env_bool("SOTA_SITE_SETTINGS_WRITE_ENABLED"),
        "language_tools_enabled": env_bool("SOTA_LANGUAGE_TOOLS_ENABLED"),
        "language_compile_enabled": env_bool("SOTA_LANGUAGE_COMPILE_ENABLED"),
        "elfinder_enabled": env_bool("SOTA_ELFINDER_ENABLED"),
        "ai_configured": ai_configured,
        "smtp_configured": smtp_configured,
    }


@app.get("/api/admin/module-config")
def admin_module_config(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return build_admin_module_config(runtime_flags=compute_admin_runtime_flags())


def scoped_inbox_table(resource: str) -> str:
    if resource not in {"contact", "newsletter"}:
        raise HTTPException(status_code=404, detail="Không tìm thấy hộp thư")
    return table_name(resource)


MAX_EMAIL_ATTACHMENT_BYTES = 10 * 1024 * 1024
EMAIL_ATTACHMENT_MIME_TYPES: dict[str, tuple[str, str]] = {
    ".pdf": ("application", "pdf"),
    ".doc": ("application", "msword"),
    ".docx": ("application", "vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".xls": ("application", "vnd.ms-excel"),
    ".xlsx": ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".ppt": ("application", "vnd.ms-powerpoint"),
    ".pptx": ("application", "vnd.openxmlformats-officedocument.presentationml.presentation"),
    ".zip": ("application", "zip"),
    ".jpg": ("image", "jpeg"),
    ".jpeg": ("image", "jpeg"),
    ".png": ("image", "png"),
    ".gif": ("image", "gif"),
    ".webp": ("image", "webp"),
}
EMAIL_RECIPIENT_NAME_PLACEHOLDER_RE = re.compile(r"\{\{ten\}\}|\{ten\}")


def enforce_email_batch_rate_limit(user_id: int) -> None:
    now = time.monotonic()
    try:
        limit = max(1, int(env("EMAIL_BATCHES_PER_MINUTE", "5")))
    except ValueError:
        limit = 5
    with EMAIL_RATE_LOCK:
        _prune_rate_log(EMAIL_RATE_LOG, now, 60.0)
        recent = [stamp for stamp in EMAIL_RATE_LOG.get(user_id, []) if now - stamp < 60]
        if len(recent) >= limit:
            raise HTTPException(status_code=429, detail="Đã vượt giới hạn gửi email hàng loạt trong một phút")
        recent.append(now)
        EMAIL_RATE_LOG[user_id] = recent


def parse_newsletter_recipient_ids(raw_ids: Any) -> list[int]:
    if not isinstance(raw_ids, list):
        raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
    if not raw_ids:
        raise HTTPException(status_code=422, detail="Cần chọn ít nhất một người nhận")
    if len(raw_ids) > 50:
        raise HTTPException(status_code=422, detail="Mỗi lượt chỉ được gửi tối đa 50 người nhận")
    parsed: list[int] = []
    for item in raw_ids:
        if isinstance(item, bool):
            raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
        if isinstance(item, int):
            val = item
        elif isinstance(item, str) and re.fullmatch(r"[0-9]+", item.strip()):
            val = int(item.strip())
        else:
            raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
        if val < 1:
            raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
        parsed.append(val)
    deduped = list(dict.fromkeys(parsed))
    if not deduped:
        raise HTTPException(status_code=422, detail="Cần chọn ít nhất một người nhận")
    if len(deduped) > 50:
        raise HTTPException(status_code=422, detail="Mỗi lượt chỉ được gửi tối đa 50 người nhận")
    return deduped


def sanitize_email_attachment_filename(raw_filename: str) -> str:
    base = raw_filename.replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r'[\x00-\x1f\x7f"\\/;<>]+', "_", base).strip(" .")
    if not cleaned:
        return ""
    suffix = Path(cleaned).suffix.lower()
    if len(cleaned) > 150 and suffix:
        cleaned = cleaned[: 150 - len(suffix)] + suffix
    return cleaned


def html_to_email_plain_text(sanitized_html: str) -> str:
    with_breaks = re.sub(r"<\s*br\s*/?\s*>", "\n", sanitized_html, flags=re.IGNORECASE)
    with_breaks = re.sub(r"</\s*(?:p|h2|h3|li|blockquote|ul|ol)\s*>", "\n", with_breaks, flags=re.IGNORECASE)
    with_breaks = re.sub(r"<\s*li\b[^>]*>", "• ", with_breaks, flags=re.IGNORECASE)
    without_tags = re.sub(r"<[^>]+>", "", with_breaks)
    unescaped = html.unescape(without_tags)
    lines = [line.strip() for line in unescaped.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


@app.post("/api/inbox/newsletter/send-email")
async def send_newsletter_batch_email(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    media_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    upload_candidate: UploadFile | StarletteUploadFile | None = None
    attachment_tuple: tuple[str, bytes, str, str] | None = None

    try:
        if media_type == "application/json":
            try:
                body = await request.json()
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
                raise HTTPException(status_code=400, detail="Payload JSON không hợp lệ") from exc
            if not isinstance(body, dict):
                raise HTTPException(status_code=422, detail="Payload phải là object JSON")
            raw_type = body.get("type")
            raw_ids = body.get("ids")
            raw_subject = body.get("subject")
            raw_html = (
                body.get("html_body")
                if body.get("html_body") is not None
                else (body.get("content") if body.get("content") is not None else body.get("noidung"))
            )
        elif media_type == "multipart/form-data":
            form = await request.form()
            raw_type = form.get("type")
            raw_subject = form.get("subject")
            raw_html = (
                form.get("html_body")
                if form.get("html_body") is not None
                else (form.get("content") if form.get("content") is not None else form.get("noidung"))
            )
            if any(isinstance(v, (UploadFile, StarletteUploadFile)) for v in (raw_type, raw_subject, raw_html)):
                raise HTTPException(status_code=422, detail="Trường văn bản trong biểu mẫu không hợp lệ")

            raw_form_ids = form.getlist("ids") or form.getlist("ids[]")
            expanded_ids: list[Any] = []
            for entry in raw_form_ids:
                if isinstance(entry, (UploadFile, StarletteUploadFile)):
                    raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
                text_entry = str(entry).strip()
                if not text_entry:
                    raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
                if text_entry.startswith("["):
                    try:
                        decoded_list = json.loads(text_entry)
                    except json.JSONDecodeError as exc:
                        raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ") from exc
                    if not isinstance(decoded_list, list):
                        raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
                    expanded_ids.extend(decoded_list)
                elif "," in text_entry:
                    parts = [part.strip() for part in text_entry.split(",")]
                    if any(not part for part in parts):
                        raise HTTPException(status_code=422, detail="Danh sách người nhận không hợp lệ")
                    expanded_ids.extend(parts)
                else:
                    expanded_ids.append(text_entry)
            raw_ids = expanded_ids

            file_field = form.get("file") if form.get("file") is not None else form.get("attachment")
            if isinstance(file_field, (UploadFile, StarletteUploadFile)):
                upload_candidate = file_field
            elif file_field not in (None, ""):
                raise HTTPException(status_code=422, detail="Tệp đính kèm không hợp lệ")
        else:
            raise HTTPException(status_code=415, detail="Chỉ hỗ trợ application/json hoặc multipart/form-data")

        if not isinstance(raw_type, str) or not raw_type.strip() or any(ord(c) < 32 or ord(c) == 127 for c in raw_type):
            raise HTTPException(status_code=422, detail="Loại danh sách nhận tin không hợp lệ")
        type_value = raw_type.strip()
        require_active_newsletter_type(type_value)

        ids = parse_newsletter_recipient_ids(raw_ids)

        if not isinstance(raw_subject, str) or any(ord(c) < 32 or ord(c) == 127 for c in raw_subject):
            raise HTTPException(status_code=422, detail="Tiêu đề email không hợp lệ")
        subject = raw_subject.strip()
        if not (1 <= len(subject) <= 200):
            raise HTTPException(status_code=422, detail="Tiêu đề email phải từ 1 đến 200 ký tự")

        if not isinstance(raw_html, str):
            raise HTTPException(status_code=422, detail="Nội dung email không hợp lệ")
        stripped_html = raw_html.strip()
        if not (1 <= len(stripped_html) <= 200_000):
            raise HTTPException(status_code=422, detail="Nội dung email không hợp lệ")
        sanitized_html = sanitize_generated_html(stripped_html)
        base_plain = html_to_email_plain_text(sanitized_html)
        if not sanitized_html.strip() or not base_plain:
            raise HTTPException(status_code=422, detail="Nội dung email không hợp lệ")

        if upload_candidate is not None and (upload_candidate.filename or "").strip():
            safe_filename = sanitize_email_attachment_filename(upload_candidate.filename or "")
            suffix = Path(safe_filename).suffix.lower()
            if not safe_filename or suffix not in EMAIL_ATTACHMENT_MIME_TYPES:
                raise HTTPException(status_code=415, detail="Định dạng tệp đính kèm email không được hỗ trợ")
            att_bytes = await upload_candidate.read(MAX_EMAIL_ATTACHMENT_BYTES + 1)
            if len(att_bytes) > MAX_EMAIL_ATTACHMENT_BYTES:
                raise HTTPException(status_code=413, detail="Tệp đính kèm email vượt giới hạn 10 MB")
            if not att_bytes:
                raise HTTPException(status_code=415, detail="Tệp đính kèm email rỗng hoặc không hợp lệ")
            validate_media_bytes(safe_filename, att_bytes)
            maintype, subtype = EMAIL_ATTACHMENT_MIME_TYPES[suffix]
            attachment_tuple = (safe_filename, att_bytes, maintype, subtype)
    finally:
        if upload_candidate is not None:
            await upload_candidate.close()

    smtp_cfg = get_smtp_settings()
    if not str(smtp_cfg.get("host") or "").strip() or not str(smtp_cfg.get("from_email") or "").strip():
        raise HTTPException(status_code=503, detail="Chưa cấu hình máy chủ SMTP để gửi email")

    enforce_email_batch_rate_limit(int(user["id"]))

    def _run_batch_send() -> dict[str, Any]:
        table = table_name("newsletter")
        with connection() as conn, conn.cursor() as cur:
            columns, primary = table_columns(conn, table)
            if not primary or not IDENTIFIER.fullmatch(primary) or "email" not in columns:
                raise HTTPException(status_code=409, detail="Bảng đăng ký nhận tin thiếu khóa chính hoặc trường email")
            select_cols = [primary, "email"]
            if "ten" in columns:
                select_cols.insert(1, "ten")
            placeholders = ",".join(["%s"] * len(ids))
            cur.execute(
                f"SELECT {','.join(f'`{col}`' for col in select_cols)} FROM `{table}` "
                f"WHERE `type`=%s AND `{primary}` IN ({placeholders})",
                [type_value, *ids],
            )
            rows = cur.fetchall()

        rows_by_id = {int(row[primary]): row for row in rows if row.get(primary) is not None}
        matched_count = len(rows_by_id)
        not_found = 0
        skipped_no_email = 0
        valid_recipients: list[dict[str, Any]] = []

        for req_id in ids:
            row = rows_by_id.get(req_id)
            if row is None:
                not_found += 1
                continue
            recipient_email = str(row.get("email") or "").strip()
            if not is_valid_single_email(recipient_email):
                skipped_no_email += 1
                continue
            raw_name = str(row.get("ten") or "").strip()
            clean_name = "".join(ch for ch in raw_name if ord(ch) >= 32 and ord(ch) != 127).strip() or "Quý khách"
            escaped_name = html.escape(clean_name, quote=True)
            personalized_html = EMAIL_RECIPIENT_NAME_PLACEHOLDER_RE.sub(lambda _: escaped_name, sanitized_html)
            personalized_plain = EMAIL_RECIPIENT_NAME_PLACEHOLDER_RE.sub(lambda _: clean_name, base_plain)
            valid_recipients.append({
                "id": req_id,
                "email": recipient_email,
                "html_body": personalized_html,
                "plain_body": personalized_plain,
            })

        if not valid_recipients:
            return {
                "total_requested": len(ids),
                "matched": matched_count,
                "sent": 0,
                "skipped_no_email": skipped_no_email,
                "not_found": not_found,
                "failed": [],
                "success": True,
            }

        sent_count, failed_list = send_individual_emails(
            valid_recipients,
            subject=subject,
            attachment=attachment_tuple,
            settings=smtp_cfg,
        )
        return {
            "total_requested": len(ids),
            "matched": matched_count,
            "sent": sent_count,
            "skipped_no_email": skipped_no_email,
            "not_found": not_found,
            "failed": failed_list,
            "success": True,
        }

    return await run_in_heavy_pool(
        HEAVY_IO_SEMAPHORE,
        10.0,
        "Máy chủ đang xử lý tối đa tác vụ gửi email đồng thời, vui lòng thử lại",
        _run_batch_send,
    )


@app.get("/api/inbox/{resource}")
def list_inbox(
    resource: str,
    type: str = Query(..., min_length=1, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=200),
    unread_only: bool = False,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = scoped_inbox_table(resource)
    if resource == "newsletter":
        require_active_newsletter_type(type)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng hộp thư không có cấu trúc type/id")
        clauses = ["`type`=%s"]
        params: list[Any] = [type]
        if unread_only and "hienthi" in columns:
            clauses.append("`hienthi`=0")
        if search:
            searchable = [field for field in ("ten", "email", "dienthoai", "chude", "noidung") if field in columns]
            if searchable:
                clauses.append("(" + " OR ".join(f"`{field}` LIKE %s" for field in searchable) + ")")
                params.extend([f"%{search}%"] * len(searchable))
        where = " WHERE " + " AND ".join(clauses)
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}`{where}", params)
        total = int(cur.fetchone()["total"])
        order = "`stt`," if "stt" in columns else ""
        cur.execute(
            f"SELECT * FROM `{table}`{where} ORDER BY {order}`{primary}` DESC LIMIT %s OFFSET %s",
            [*params, page_size, (page - 1) * page_size],
        )
        rows = cur.fetchall()
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


@app.get("/api/inbox/{resource}/{record_id}")
def get_inbox_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = scoped_inbox_table(resource)
    if resource == "newsletter":
        require_active_newsletter_type(type)
    with connection() as conn, conn.cursor() as cur:
        _, primary = table_columns(conn, table)
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")
    return {"item": json_safe(row)}


@app.post("/api/inbox/{resource}", status_code=201)
def create_inbox_record(
    resource: str,
    payload: ScopedRecordPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if resource != "newsletter":
        raise HTTPException(status_code=405, detail="Không hỗ trợ tạo bản ghi mới trong hộp thư này")
    require_active_newsletter_type(type)
    table = scoped_inbox_table(resource)
    now = int(time.time())
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = prepare_data(dict(payload.data), columns, {primary, "type", *SENSITIVE_FIELDS})
        validate_upload_references(resource, data)
        data["type"] = type
        if "hienthi" in columns and "hienthi" not in data:
            data["hienthi"] = 1 if data.get("tinhtrang") else 0
        elif "hienthi" in columns:
            data["hienthi"] = 1 if data.get("hienthi") else 0
        if "ngaytao" in columns:
            data["ngaytao"] = now
        keys = list(data)
        cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [data[key] for key in keys])
        record_id = int(cur.lastrowid)
        conn.commit()
    return {"id": record_id, "success": True}


@app.post("/api/inbox/newsletter/{record_id}/acknowledge")
def acknowledge_newsletter(
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    require_active_newsletter_type(type)
    table = scoped_inbox_table("newsletter")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        select_cols = [f"`{primary}`"]
        if "tinhtrang" in columns:
            select_cols.append("`tinhtrang`")
        cur.execute(
            f"SELECT {','.join(select_cols)} FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1",
            (record_id, type),
        )
        existing = cur.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")
        values: dict[str, Any] = {}
        if "hienthi" in columns:
            values["hienthi"] = 1
        if "tinhtrang" in columns:
            try:
                current_status = int(existing.get("tinhtrang") or 0)
            except (TypeError, ValueError):
                current_status = 0
            if current_status == 0:
                values["tinhtrang"] = 1
        if "ngaysua" in columns:
            values["ngaysua"] = int(time.time())
        if not values:
            raise HTTPException(status_code=409, detail="Bảng đăng ký thiếu trường trạng thái")
        cur.execute(
            f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in values) + f" WHERE `{primary}`=%s AND type=%s",
            [*values.values(), record_id, type],
        )
        conn.commit()
    return {"id": record_id, "acknowledged": True}


@app.patch("/api/inbox/{resource}/{record_id}")
def update_inbox_record(
    resource: str,
    record_id: int,
    payload: ScopedRecordPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = scoped_inbox_table(resource)
    if resource == "newsletter":
        require_active_newsletter_type(type)
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = prepare_data(dict(payload.data), columns, {primary, "type", *SENSITIVE_FIELDS})
        validate_upload_references(resource, data)
        if resource == "contact" and "hienthi" in columns and "hienthi" not in data:
            data["hienthi"] = 1
        if resource == "newsletter" and "tinhtrang" in data and "hienthi" in columns and "hienthi" not in data:
            data["hienthi"] = 1
        if "ngaysua" in columns:
            data["ngaysua"] = int(time.time())
        select_cols = "`taptin`" if "taptin" in columns else "1"
        cur.execute(f"SELECT {select_cols} FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type))
        existing = cur.fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")
        if "taptin" in data and "taptin" in columns:
            old_taptin = str(existing.get("taptin") or "")
            new_taptin = str(data.get("taptin") or "")
            if old_taptin and new_taptin != old_taptin:
                files_to_remove.append(("file", old_taptin))
        write_update(cur, table, primary, record_id, data)
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"id": record_id, "success": True}


def delete_inbox_rows(resource: str, record_ids: list[int], type_value: str) -> tuple[int, int]:
    if resource == "newsletter":
        require_active_newsletter_type(type_value)
    table = scoped_inbox_table(resource)
    files: list[tuple[str, str]] = []
    deleted = 0
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if "taptin" in columns:
            for record_id in record_ids:
                cur.execute(f"SELECT taptin FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type_value))
                row = cur.fetchone()
                if row and row.get("taptin"):
                    files.append(("file", str(row["taptin"])))
        for record_id in record_ids:
            cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s AND type=%s", (record_id, type_value))
            deleted += int(cur.rowcount > 0)
        conn.commit()
    return deleted, remove_unreferenced_uploads(files)


@app.delete("/api/inbox/{resource}/{record_id}")
def delete_inbox_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_inbox_rows(resource, [record_id], type)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")
    return {"deleted": deleted, "files_removed": files_removed}


@app.delete("/api/inbox/{resource}")
def bulk_delete_inbox(
    resource: str,
    payload: ScopedBulkDeletePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_inbox_rows(resource, sorted(set(payload.ids)), payload.type)
    return {"deleted": deleted, "files_removed": files_removed}


@app.get("/api/exports/newsletter.xlsx")
def export_newsletter_page(
    type: str = Query(..., min_length=1, max_length=100),
    page: int | None = Query(None, ge=1),
    page_size: int = Query(10, ge=1, le=50000),
    keyword: str | None = Query(None, max_length=200),
    _: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    status_labels = {
        "dang-ky-tu-van": {1: "Đã xem", 2: "Đã liên hệ", 3: "Đã tư vấn"},
        "dang-ky-tap-huan": {1: "Đã xem", 2: "Đã liên hệ", 3: "Đã tập huấn"},
    }
    sheet_titles = {
        "dang-ky-tu-van": "Dang ky tu van",
        "dang-ky-tap-huan": "Dang ky tap huan",
    }
    require_active_newsletter_type(type)
    if type not in status_labels:
        raise HTTPException(status_code=404, detail="Xuất Excel đang tắt cho loại đăng ký này trong Sota")
    table = table_name("newsletter")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        searchable = [field for field in ("ten", "email", "dienthoai", "chude") if field in columns]
        clauses = ["type=%s"]
        params: list[Any] = [type]
        if keyword and searchable:
            clauses.append("(" + " OR ".join(f"`{field}` LIKE %s" for field in searchable) + ")")
            params.extend([f"%{keyword}%"] * len(searchable))
        where = " WHERE " + " AND ".join(clauses)
        order_sql = _build_stt_primary_order(columns, primary)
        if page is None:
            cur.execute(f"SELECT COUNT(*) AS n FROM `{table}`{where}", params)
            if int((cur.fetchone() or {}).get("n") or 0) > 50000:
                raise HTTPException(status_code=413, detail="Tệp xuất vượt 50.000 dòng; hãy dùng bộ lọc")
            cur.execute(f"SELECT * FROM `{table}`{where}{order_sql}", params)
        else:
            cur.execute(
                f"SELECT * FROM `{table}`{where}{order_sql} LIMIT %s OFFSET %s",
                [*params, page_size, (page - 1) * page_size],
            )
        rows = cur.fetchall()
    headers = ["STT", "Họ tên", "Điện thoại", "Email", "Đơn vị / Trường học", "Địa chỉ", "Nội dung cần tư vấn", "Ngày đăng ký", "Tình trạng"]
    start_index = ((page - 1) * page_size + 1) if page is not None else 1
    data: list[list[Any]] = []
    for index, row in enumerate(rows, start_index):
        created = row.get("ngaytao")
        created_text = datetime.fromtimestamp(int(created)).strftime("%d/%m/%Y %H:%M:%S") if created else ""
        try:
            status_value = int(row.get("tinhtrang") or 0)
        except (TypeError, ValueError):
            status_value = 0
        status_text = status_labels[type].get(status_value, "Chưa xử lý")
        data.append([index, row.get("ten", ""), row.get("dienthoai", ""), row.get("email", ""), row.get("chude", ""), row.get("diachi", ""), row.get("noidung", ""), created_text, status_text])
    content = xlsx_bytes(headers, iter(data), sheet_titles.get(type, "Dang ky"))
    filename = f"{type}-trang-{page}.xlsx" if page is not None else f"{type}.xlsx"
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


class ContentDeleteRequest(BaseModel):
    type: str = Field(min_length=1, max_length=100)
    ids: list[int] = Field(min_length=1, max_length=200)


class GalleryIDsPayload(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


class PhotoRecordPayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)


class ContentSavePayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)
    seo: dict[str, Any] = Field(default_factory=dict, max_length=50)
    gallery_hash: str | None = Field(default=None, max_length=128)
    rating_floor: int | None = Field(default=None, ge=2, le=5)


def normalize_public_sites(raw: Any) -> str:
    """Validate the websites a news / case study is published to.

    Accepts a list or comma string, keeps the canonical order, and requires at least one site.
    """
    if isinstance(raw, str):
        parts = [p.strip().lower() for p in raw.split(",")]
    elif isinstance(raw, (list, tuple)):
        parts = [str(p).strip().lower() for p in raw]
    else:
        raise HTTPException(status_code=400, detail="Danh sách website không hợp lệ")
    chosen = {p for p in parts if p}
    unknown = chosen - set(PUBLIC_SITE_CODES)
    if unknown:
        raise HTTPException(status_code=400, detail="Website không hợp lệ: " + ", ".join(sorted(unknown)))
    if not chosen:
        raise HTTPException(status_code=400, detail="Vui lòng chọn ít nhất một website để đăng")
    return ",".join(code for code in PUBLIC_SITE_CODES if code in chosen)


def prepare_data(data: dict[str, Any], columns: list[str], blocked: set[str] | frozenset[str] = frozenset()) -> dict[str, Any]:
    unknown = set(data) - set(columns)
    if unknown:
        raise HTTPException(status_code=400, detail="Có trường không tồn tại trong bảng")
    if set(data) & blocked:
        raise HTTPException(status_code=400, detail="Payload chứa trường không được phép chỉnh sửa")
    prepared: dict[str, Any] = {}
    for key, value in data.items():
        _assert_finite_json_value(value, field_name=key)
        prepared[key] = json.dumps(value, ensure_ascii=False, allow_nan=False) if isinstance(value, (dict, list)) else value
    return prepared


def write_update(cur: Any, table: str, primary: str, record_id: int, data: dict[str, Any]) -> int:
    if not data:
        raise HTTPException(status_code=400, detail="Không có trường dữ liệu để lưu")
    cur.execute(
        f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in data) + f" WHERE `{primary}`=%s",
        [*data.values(), record_id],
    )
    return int(cur.rowcount)


def safe_upload_path(bucket: str, filename: Any) -> Path | None:
    if not isinstance(filename, str) or not filename or filename in {".", ".."} or "/" in filename or "\\" in filename:
        return None
    bucket_dir = UPLOAD_ROOT / bucket
    if bucket_dir.is_symlink():
        return None
    path = UPLOAD_ROOT / bucket / filename
    if path.is_symlink():
        return None
    resolved = path.resolve()
    if resolved.is_relative_to(UPLOAD_ROOT.resolve()) and resolved.is_file():
        return resolved
    return None


def remove_unreferenced_uploads(candidates: list[tuple[str, str]]) -> int:
    removed = 0
    for bucket, filename in set(candidates):
        path = safe_upload_path(bucket, filename)
        if path and not media_is_referenced(filename):
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def atomic_write_file(target: Path, content: bytes, mode: int = 0o640) -> None:
    temporary = target.parent / f".{target.name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(temporary, flags, mode)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


class SingletonSavePayload(BaseModel):
    data: dict[str, Any] = Field(min_length=1, max_length=100)
    seo: dict[str, Any] = Field(default_factory=dict, max_length=50)


@app.get("/api/content/singleton/{resource}")
def get_singleton_content(
    resource: str,
    type: str = Query("", max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"setting", "static", "seopage"}:
        raise HTTPException(status_code=404, detail="Không hỗ trợ trang cấu hình này")
    table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if resource == "setting":
            cur.execute(f"SELECT * FROM `{table}` ORDER BY `{primary}` ASC LIMIT 1")
        elif "type" in columns:
            cur.execute(f"SELECT * FROM `{table}` WHERE type=%s LIMIT 1", (type,))
        else:
            raise HTTPException(status_code=409, detail="Bảng cấu hình thiếu trường type")
        row = cur.fetchone()
    return {"item": json_safe(scrub_row(resource, row))} if row else {"item": None}


@app.put("/api/content/singleton/{resource}")
def save_singleton_content(
    resource: str,
    payload: SingletonSavePayload,
    type: str = Query("", max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"setting", "static", "seopage"}:
        raise HTTPException(status_code=404, detail="Không hỗ trợ trang cấu hình này")
    if resource == "setting" and not env_bool("SOTA_SITE_SETTINGS_WRITE_ENABLED"):
        raise HTTPException(status_code=409, detail="Lưu cấu hình website đang khóa; hãy cấu hình DB thử riêng trước")
    table = table_name(resource)
    now = int(time.time())
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data = prepare_data(dict(payload.data), columns, {primary, "type", *SENSITIVE_FIELDS})
        if resource in {"static", "seopage"}:
            validate_upload_references(resource, data)
            normalize_cke_fields_for_write(resource, type, data)
        if resource in {"static", "seopage"}:
            if "type" not in columns or not type:
                raise HTTPException(status_code=400, detail="type là bắt buộc cho trang nội dung")
            cur.execute(f"SELECT * FROM `{table}` WHERE type=%s LIMIT 1", (type,))
            existing = cur.fetchone()
            data["type"] = type
            if "ngaysua" in columns:
                data["ngaysua"] = now
        else:
            cur.execute(f"SELECT * FROM `{table}` ORDER BY `{primary}` ASC LIMIT 1")
            existing = cur.fetchone()
        if existing:
            record_id = int(existing[primary])
            if resource in {"setting", "static"} and "options" in data:
                try:
                    old_options = existing.get("options") or {}
                    if isinstance(old_options, str):
                        old_options = json.loads(old_options) if old_options else {}
                    new_options = data["options"]
                    if isinstance(new_options, str):
                        new_options = json.loads(new_options) if new_options else {}
                    if isinstance(old_options, dict) and isinstance(new_options, dict):
                        old_options.update(new_options)
                        data["options"] = json.dumps(old_options, ensure_ascii=False)
                except (json.JSONDecodeError, TypeError):
                    raise HTTPException(status_code=400, detail="Cấu hình options không hợp lệ")
            if resource in {"static", "seopage"}:
                default_bucket = "news" if resource == "static" else "seopage"
                for field in ("photo", "photo1", "icon", "banner", "taptin"):
                    old_filename = str(existing.get(field) or "")
                    new_filename = str(data.get(field) or old_filename)
                    if old_filename and new_filename != old_filename:
                        bucket = "file" if field == "taptin" else default_bucket
                        files_to_remove.append((bucket, old_filename))
            write_update(cur, table, primary, record_id, data)
        else:
            keys = list(data)
            cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [data[key] for key in keys])
            record_id = int(cur.lastrowid)
        seo_table = table_name("seo")
        seo_columns, seo_primary = table_columns(conn, seo_table)
        if payload.seo:
            if not {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                raise HTTPException(status_code=409, detail="Bảng SEO thiếu các trường liên kết")
            seo = prepare_data(dict(payload.seo), seo_columns, {seo_primary, "idmuc", "com", "act", "type"})
            cur.execute(f"SELECT `{seo_primary}` FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act=%s AND type=%s LIMIT 1", (0 if resource in {"setting", "seopage"} else record_id, resource, "capnhat" if resource in {"setting", "seopage"} else "man", type if resource != "setting" else resource))
            seo_existing = cur.fetchone()
            seo.update({"idmuc": 0 if resource in {"setting", "seopage"} else record_id, "com": resource, "act": "capnhat" if resource in {"setting", "seopage"} else "man", "type": type if resource != "setting" else resource})
            if seo_existing:
                write_update(cur, seo_table, seo_primary, int(seo_existing[seo_primary]), seo)
            else:
                keys = list(seo)
                cur.execute(f"INSERT INTO `{seo_table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [seo[key] for key in keys])
        conn.commit()
    return {"id": record_id, "files_removed": remove_unreferenced_uploads(files_to_remove), "success": True}


CONTENT_SEARCH_COLUMNS = ("tenvi", "tenen", "masp", "tenkhongdauvi", "tenkhongdauen")


def _build_stt_primary_order(columns: list[str], primary: str | None) -> str:
    column_set = set(columns)
    pk = primary if (primary and IDENTIFIER.fullmatch(primary)) else ("id" if "id" in column_set else None)
    if "stt" in column_set and pk:
        return f" ORDER BY stt ASC, `{pk}` DESC"
    if "stt" in column_set:
        return " ORDER BY stt ASC"
    if pk:
        return f" ORDER BY `{pk}` DESC"
    return ""


def _safe_rating_value(value: Any) -> float:
    try:
        parsed = float(value or 0)
        return parsed if math.isfinite(parsed) else 0.0
    except (TypeError, ValueError):
        return 0.0


def _list_typed_records(
    *,
    resource: str,
    type_value: str,
    page: int,
    page_size: int,
    keyword: str | None,
    positive_filters: tuple[tuple[str, int | None], ...],
    flag_filters: tuple[tuple[str, int | None], ...],
    schema_error_detail: str,
    site: str | None = None,
) -> dict[str, Any]:
    table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        column_set = set(columns)
        if not primary or not IDENTIFIER.fullmatch(primary) or "type" not in column_set:
            raise HTTPException(status_code=409, detail=schema_error_detail)
        clauses: list[str] = ["type=%s"]
        params: list[Any] = [type_value]
        if site:
            if site not in PUBLIC_SITE_CODES or "sites" not in column_set:
                raise HTTPException(status_code=400, detail="Bộ lọc website không hợp lệ")
            clauses.append("FIND_IN_SET(%s, REPLACE(`sites`, ' ', ''))")
            params.append(site)
        for col, val in positive_filters:
            if val is not None and val > 0:
                if col not in column_set:
                    raise HTTPException(status_code=400, detail="Bộ lọc không được hỗ trợ cho nhóm nội dung này")
                clauses.append(f"`{col}`=%s")
                params.append(val)
        for col, val in flag_filters:
            if val is not None:
                if col not in column_set:
                    raise HTTPException(status_code=400, detail="Bộ lọc không được hỗ trợ cho nhóm nội dung này")
                clauses.append(f"`{col}`=%s")
                params.append(val)
        cleaned_keyword = keyword.strip() if keyword else ""
        if cleaned_keyword:
            searchable = [field for field in CONTENT_SEARCH_COLUMNS if field in column_set]
            if searchable:
                clauses.append("(" + " OR ".join(f"`{field}` LIKE %s" for field in searchable) + ")")
                params.extend([f"%{cleaned_keyword}%"] * len(searchable))
        where_sql = " WHERE " + " AND ".join(clauses)
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}`{where_sql}", params)
        count_row = cur.fetchone()
        total = int((count_row or {}).get("total") or 0)
        order_sql = f"stt ASC, `{primary}` DESC" if "stt" in column_set else f"`{primary}` DESC"
        cur.execute(
            f"SELECT * FROM `{table}`{where_sql} ORDER BY {order_sql} LIMIT %s OFFSET %s",
            [*params, page_size, (page - 1) * page_size],
        )
        rows = [scrub_row(resource, row) for row in cur.fetchall()]
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


class DedicatedContentDeleteRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=200)


# ============================================================================
# Dedicated Sota REST API for TITKUL Mầm non Case Studies (`case-study-mamnon`)
# Registered BEFORE `/api/content/{resource}` so static route takes precedence!
# ============================================================================
@app.get("/api/content/case-study-mamnon")
def list_mamnon_case_studies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = Query(None, max_length=200),
    hienthi: int | None = Query(None, ge=0, le=1),
    noibat: int | None = Query(None, ge=0, le=1),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return _list_typed_records(
        resource="news",
        type_value="case-study-mamnon",
        page=page,
        page_size=page_size,
        keyword=keyword,
        site=None,
        positive_filters=(),
        flag_filters=(("hienthi", hienthi), ("noibat", noibat)),
        schema_error_detail="Bảng nội dung thiếu trường khóa hoặc type",
    )


@app.get("/api/content/case-study-mamnon/{record_id}")
def get_mamnon_case_study(
    record_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return get_content_record("news", record_id, type="case-study-mamnon", _=user)


@app.post("/api/content/case-study-mamnon", status_code=201)
def create_mamnon_case_study(
    payload: ContentSavePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row("news", "case-study-mamnon", payload)


@app.patch("/api/content/case-study-mamnon/sort")
def sort_mamnon_case_studies(
    payload: GalleryIDsPayload,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return sort_content_records("news", payload, type="case-study-mamnon", _=user)


@app.patch("/api/content/case-study-mamnon/{record_id}")
def update_mamnon_case_study(
    record_id: int,
    payload: ContentSavePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row("news", "case-study-mamnon", payload, record_id)


@app.post("/api/content/case-study-mamnon/{record_id}/copy", status_code=201)
def copy_mamnon_case_study(
    record_id: int,
    copy_image: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return copy_content_record("news", record_id, type="case-study-mamnon", copy_image=copy_image, _=user)


@app.delete("/api/content/case-study-mamnon/{record_id}")
def delete_mamnon_case_study(
    record_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return delete_content_record("news", record_id, type="case-study-mamnon", _=user)


@app.delete("/api/content/case-study-mamnon")
def bulk_delete_mamnon_case_studies(
    payload: DedicatedContentDeleteRequest,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_content_rows("news", sorted(set(payload.ids)), "case-study-mamnon")
    return {"deleted": deleted, "files_removed": files_removed}


# ============================================================================
# Dedicated Sota REST API for TITKUL Phổ thông Case Studies (`case-study-phothong`)
# ============================================================================
@app.get("/api/content/case-study-phothong")
def list_phothong_case_studies(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = Query(None, max_length=200),
    hienthi: int | None = Query(None, ge=0, le=1),
    noibat: int | None = Query(None, ge=0, le=1),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return _list_typed_records(
        resource="news",
        type_value="case-study-phothong",
        page=page,
        page_size=page_size,
        keyword=keyword,
        site=None,
        positive_filters=(),
        flag_filters=(("hienthi", hienthi), ("noibat", noibat)),
        schema_error_detail="Bảng nội dung thiếu trường khóa hoặc type",
    )


@app.get("/api/content/case-study-phothong/{record_id}")
def get_phothong_case_study(
    record_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return get_content_record("news", record_id, type="case-study-phothong", _=user)


@app.post("/api/content/case-study-phothong", status_code=201)
def create_phothong_case_study(
    payload: ContentSavePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row("news", "case-study-phothong", payload)


@app.patch("/api/content/case-study-phothong/sort")
def sort_phothong_case_studies(
    payload: GalleryIDsPayload,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return sort_content_records("news", payload, type="case-study-phothong", _=user)


@app.patch("/api/content/case-study-phothong/{record_id}")
def update_phothong_case_study(
    record_id: int,
    payload: ContentSavePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row("news", "case-study-phothong", payload, record_id)


@app.post("/api/content/case-study-phothong/{record_id}/copy", status_code=201)
def copy_phothong_case_study(
    record_id: int,
    copy_image: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return copy_content_record("news", record_id, type="case-study-phothong", copy_image=copy_image, _=user)


@app.delete("/api/content/case-study-phothong/{record_id}")
def delete_phothong_case_study(
    record_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return delete_content_record("news", record_id, type="case-study-phothong", _=user)


@app.delete("/api/content/case-study-phothong")
def bulk_delete_phothong_case_studies(
    payload: DedicatedContentDeleteRequest,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_content_rows("news", sorted(set(payload.ids)), "case-study-phothong")
    return {"deleted": deleted, "files_removed": files_removed}


@app.get("/api/content/{resource}")
def list_content_records(
    resource: str,
    type: str = Query(..., min_length=1, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = Query(None, max_length=200),
    id_list: int | None = Query(None, ge=0),
    id_cat: int | None = Query(None, ge=0),
    id_item: int | None = Query(None, ge=0),
    id_sub: int | None = Query(None, ge=0),
    id_brand: int | None = Query(None, ge=0),
    hienthi: int | None = Query(None, ge=0, le=1),
    noibat: int | None = Query(None, ge=0, le=1),
    site: str | None = Query(None, max_length=20),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ xem sản phẩm hoặc tin tức")
    return _list_typed_records(
        resource=resource,
        type_value=type,
        page=page,
        page_size=page_size,
        keyword=keyword,
        site=(site or "").strip() or None,
        positive_filters=(
            ("id_list", id_list),
            ("id_cat", id_cat),
            ("id_item", id_item),
            ("id_sub", id_sub),
            ("id_brand", id_brand),
        ),
        flag_filters=(("hienthi", hienthi), ("noibat", noibat)),
        schema_error_detail="Bảng nội dung thiếu trường khóa hoặc type",
    )


@app.get("/api/content/{resource}/{record_id}")
def get_content_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ xem sản phẩm hoặc tin tức")
    table = table_name(resource)
    if record_id < 1:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not IDENTIFIER.fullmatch(primary) or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng nội dung thiếu trường khóa hoặc type")
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy nội dung")

        seo_row: dict[str, Any] | None = None
        seo_table = table_name("seo")
        seo_columns, _ = table_columns(conn, seo_table)
        if {"idmuc", "com", "act", "type"}.issubset(seo_columns):
            cur.execute(
                f"SELECT * FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act='man' AND type=%s LIMIT 1",
                (record_id, resource, type),
            )
            seo_row = cur.fetchone()

        galleries: list[dict[str, Any]] = []
        gallery_table = table_name("gallery")
        gallery_columns, gallery_primary = table_columns(conn, gallery_table)
        if {"id_photo", "com", "kind"}.issubset(gallery_columns):
            gallery_type_clause = " AND type=%s" if "type" in gallery_columns else ""
            gallery_params: tuple[Any, ...] = (record_id, resource, type) if gallery_type_clause else (record_id, resource)
            gallery_order = _build_stt_primary_order(gallery_columns, gallery_primary)
            cur.execute(
                f"SELECT * FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind='man'{gallery_type_clause}{gallery_order}",
                gallery_params,
            )
            galleries = [scrub_row("gallery", item) for item in cur.fetchall()]

        ratings: list[dict[str, Any]] = []
        if resource == "product":
            rating_table = table_name("danhgia")
            rating_columns, rating_primary = table_columns(conn, rating_table)
            if {"id_product", "rating"}.issubset(rating_columns):
                r_pk = rating_primary if (rating_primary and IDENTIFIER.fullmatch(rating_primary)) else ("id" if "id" in rating_columns else None)
                rating_order = f" ORDER BY `{r_pk}` ASC" if r_pk else ""
                cur.execute(
                    f"SELECT * FROM `{rating_table}` WHERE id_product=%s{rating_order}",
                    (record_id,),
                )
                ratings = [scrub_row("danhgia", item) for item in cur.fetchall()]

    rating_count = len(ratings)
    rating_average = round(sum(_safe_rating_value(r.get("rating")) for r in ratings) / rating_count, 2) if rating_count else 0.0
    rating_summary = {"count": rating_count, "average": rating_average}
    return {
        "item": json_safe(scrub_row(resource, row)),
        "seo": json_safe(scrub_row("seo", seo_row)) if seo_row else None,
        "galleries": json_safe(galleries),
        "ratings": json_safe(ratings),
        "rating_summary": rating_summary,
    }


@app.post("/api/content/{resource}/{record_id}/copy", status_code=201)
def copy_content_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    copy_image: bool = False,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ sao chép sản phẩm hoặc tin tức")
    table = table_name(resource)
    now = int(time.time())
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng nội dung thiếu trường khóa hoặc type")
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type))
        source = cur.fetchone()
        if not source:
            raise HTTPException(status_code=404, detail="Không tìm thấy nội dung cần sao chép")
        data = {key: value for key, value in source.items() if key != primary}
        if not copy_image:
            for field in ("photo", "photo1", "icon", "banner"):
                if field in data:
                    data[field] = ""
        if "old_id" in columns:
            data["old_id"] = record_id
        if "ngaytao" in columns:
            data["ngaytao"] = now
        if "ngaysua" in columns:
            data["ngaysua"] = now
        suffix = secrets.token_hex(3)
        for slug_column in ("tenkhongdauvi", "tenkhongdauen"):
            if slug_column in data and data[slug_column]:
                data[slug_column] = f"{str(data[slug_column])[:220]}-copy-{suffix}"
        keys = list(data)
        cur.execute(
            f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})",
            [data[key] for key in keys],
        )
        new_id = int(cur.lastrowid)
        copied_gallery = 0
        if copy_image:
            gallery_table = table_name("gallery")
            gallery_columns, gallery_primary = table_columns(conn, gallery_table)
            if gallery_primary and {"id_photo", "com", "type"}.issubset(gallery_columns):
                kind_clause = " AND kind='man'" if "kind" in gallery_columns else ""
                gallery_order = _build_stt_primary_order(gallery_columns, gallery_primary)
                cur.execute(
                    f"SELECT * FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND type=%s{kind_clause}{gallery_order}",
                    (record_id, resource, type),
                )
                gallery_rows = cur.fetchall()
                for gallery_row in gallery_rows:
                    gallery_data = {key: value for key, value in gallery_row.items() if key != gallery_primary}
                    gallery_data["id_photo"] = new_id
                    if "hash" in gallery_data:
                        gallery_data["hash"] = ""
                    gallery_keys = list(gallery_data)
                    cur.execute(
                        f"INSERT INTO `{gallery_table}` ({','.join(f'`{key}`' for key in gallery_keys)}) VALUES ({','.join(['%s'] * len(gallery_keys))})",
                        [gallery_data[key] for key in gallery_keys],
                    )
                    copied_gallery += 1
        seo_table = table_name("seo")
        seo_columns, seo_primary = table_columns(conn, seo_table)
        if {"idmuc", "com", "act", "type"}.issubset(seo_columns):
            cur.execute(
                f"SELECT * FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act='man' AND type=%s LIMIT 1",
                (record_id, resource, type),
            )
            seo_row = cur.fetchone()
            if seo_row:
                excluded_seo_pk = seo_primary or "id"
                seo_data = {key: value for key, value in seo_row.items() if key != excluded_seo_pk}
                seo_data["idmuc"] = new_id
                seo_keys = list(seo_data)
                cur.execute(
                    f"INSERT INTO `{seo_table}` ({','.join(f'`{key}`' for key in seo_keys)}) VALUES ({','.join(['%s'] * len(seo_keys))})",
                    [seo_data[key] for key in seo_keys],
                )
        conn.commit()
    return {"id": new_id, "copied_from": record_id, "gallery_copied": copied_gallery, "success": True}


def validate_site_guide_fields(type_value: str, data: dict[str, Any], columns: set[str] | list[str], *, creating: bool) -> None:
    """Validate a per-website HDSD row (`guide-main`, `guide-mamnon`, `guide-phothong`)."""
    meta = GUIDE_SITE_TYPES[type_value]
    if "diachi" in data or creating:
        product = str(data.get("diachi") or "").strip().lower()
        if product not in meta["products"]:
            raise HTTPException(status_code=400, detail="Vui lòng chọn sản phẩm hợp lệ cho tài liệu HDSD")
        data["diachi"] = product
    if "nghenghiep" in data or creating:
        audience = str(data.get("nghenghiep") or "").strip() or "Tài liệu chung"
        if audience not in GUIDE_AUDIENCES:
            raise HTTPException(status_code=400, detail="Đối tượng sử dụng không hợp lệ")
        data["nghenghiep"] = audience
    if "link" in data:
        link = str(data.get("link") or "").strip()
        if link and not re.match(r"^https?://", link, re.IGNORECASE):
            raise HTTPException(status_code=400, detail="Liên kết tài liệu phải bắt đầu bằng http:// hoặc https://")
        data["link"] = link[:500]
    if "video" in data:
        filename = str(data.get("video") or "").strip()
        if filename and (
            filename != Path(filename).name
            or filename.startswith(".")
            or Path(filename).suffix.lower() != ".pdf"
        ):
            raise HTTPException(status_code=400, detail="Tệp tải lên cho HDSD phải là file PDF")
        data["video"] = filename
    if creating and not (data.get("link") or data.get("video")):
        raise HTTPException(status_code=400, detail="Cần tải lên tệp PDF hoặc nhập liên kết tài liệu/video")
    if "sites" in columns:
        data["sites"] = meta["site"]


def save_content_row(
    resource: str,
    type_value: str,
    payload: ContentSavePayload,
    record_id: int | None = None,
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ lưu sản phẩm hoặc tin tức")
    normalized_gallery_hash: str | None = None
    if payload.gallery_hash:
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", payload.gallery_hash):
            raise HTTPException(status_code=400, detail="gallery_hash không hợp lệ")
        normalized_gallery_hash = normalize_gallery_draft_hash(payload.gallery_hash)
    table = table_name(resource)
    now = int(time.time())
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng nội dung thiếu trường khóa hoặc type")
        data = prepare_data(dict(payload.data), columns, {primary, "type", *SENSITIVE_FIELDS})
        validate_upload_references(resource, data)
        normalize_cke_fields_for_write(resource, type_value, data)
        dedicated_case_study_sites = {
            "case-study": "main",
            "case-study-mamnon": "mamnon",
            "case-study-phothong": "phothong",
        }
        if resource == "news" and type_value in dedicated_case_study_sites:
            pinned_site = dedicated_case_study_sites[type_value]
            if type_value == "case-study" and "sites" in data:
                norm_sites = normalize_public_sites(data["sites"])
                if any(s != "main" for s in norm_sites.split(",") if s):
                    raise HTTPException(
                        status_code=400,
                        detail="Case Study Mầm non và Phổ thông sử dụng API riêng (/api/content/case-study-mamnon, /api/content/case-study-phothong), không nhập chung với Case Study web chính",
                    )
            if "sites" in columns:
                data["sites"] = pinned_site
            else:
                data.pop("sites", None)
        elif "sites" in data:
            data["sites"] = normalize_public_sites(data["sites"])
        if resource == "news" and type_value in GUIDE_SITE_TYPES:
            validate_site_guide_fields(type_value, data, columns, creating=record_id is None)
        data["type"] = type_value
        if record_id is None:
            if "ngaytao" in columns:
                data["ngaytao"] = now
            keys = list(data)
            cur.execute(
                f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) "
                f"VALUES ({','.join(['%s'] * len(keys))})",
                [data[key] for key in keys],
            )
            saved_id = int(cur.lastrowid)
        else:
            media_fields = [f for f in ("photo", "photo1", "icon", "banner", "taptin") if f in columns]
            select_cols = ["1"] if not media_fields else [f"`{f}`" for f in media_fields]
            cur.execute(
                f"SELECT {','.join(select_cols)} FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1",
                (record_id, type_value),
            )
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Không tìm thấy nội dung cần cập nhật")
            for field in media_fields:
                if field in data:
                    old_val = str(existing.get(field) or "")
                    new_val = str(data.get(field) or "")
                    if old_val and new_val != old_val:
                        files_to_remove.append(("file" if field == "taptin" else resource, old_val))
            data.pop("ngaytao", None)
            if "ngaysua" in columns:
                data["ngaysua"] = now
            write_update(cur, table, primary, record_id, data)
            saved_id = record_id
            if payload.rating_floor is not None:
                rating_table = table_name("danhgia")
                try:
                    rating_columns, _ = table_columns(conn, rating_table)
                    if {"id_product", "rating"}.issubset(rating_columns):
                        cur.execute(
                            f"DELETE FROM `{rating_table}` WHERE id_product=%s AND rating<%s",
                            (record_id, payload.rating_floor),
                        )
                except pymysql.MySQLError as exc:
                    if not (exc.args and exc.args[0] == 1146):
                        raise

        if payload.seo:
            seo_table = table_name("seo")
            seo_columns, seo_primary = table_columns(conn, seo_table)
            if not seo_primary or not {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                raise HTTPException(status_code=409, detail="Bảng SEO thiếu các trường liên kết")
            seo = prepare_data(dict(payload.seo), seo_columns, {seo_primary, "idmuc", "com", "act", "type"})
            seo.update({"idmuc": saved_id, "com": resource, "act": "man", "type": type_value})
            cur.execute(
                f"SELECT `{seo_primary}` FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act='man' AND type=%s LIMIT 1",
                (saved_id, resource, type_value),
            )
            existing_seo = cur.fetchone()
            if existing_seo:
                write_update(cur, seo_table, seo_primary, int(existing_seo[seo_primary]), seo)
            else:
                keys = list(seo)
                cur.execute(
                    f"INSERT INTO `{seo_table}` ({','.join(f'`{key}`' for key in keys)}) "
                    f"VALUES ({','.join(['%s'] * len(keys))})",
                    [seo[key] for key in keys],
                )

        if normalized_gallery_hash:
            gallery_table = table_name("gallery")
            gallery_columns, _ = table_columns(conn, gallery_table)
            required = {"hash", "id_photo", "com", "type", "kind"}
            if not required.issubset(gallery_columns):
                raise HTTPException(status_code=409, detail="Bảng gallery thiếu trường gắn ảnh tạm")
            cur.execute(
                f"UPDATE `{gallery_table}` SET hash='',id_photo=%s "
                "WHERE id_photo=0 AND hash=%s AND com=%s AND type=%s AND kind='man'",
                (saved_id, normalized_gallery_hash, resource, type_value),
            )
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"id": saved_id, "success": True}


@app.post("/api/content/{resource}", status_code=201)
def create_content_record(
    resource: str,
    payload: ContentSavePayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row(resource, type, payload)


@app.patch("/api/content/{resource}/sort")
def sort_content_records(
    resource: str,
    payload: GalleryIDsPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ sắp xếp sản phẩm hoặc tin tức")
    ids = payload.ids
    if any(item < 1 for item in ids) or len(set(ids)) != len(ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ hoặc bị trùng")
    table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "stt" not in columns or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng nội dung chưa hỗ trợ sắp xếp theo type")
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(f"SELECT `{primary}` FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND type=%s", [*ids, type])
        scoped_ids = {int(row[primary]) for row in cur.fetchall()}
        if scoped_ids != set(ids):
            raise HTTPException(status_code=404, detail="Một hoặc nhiều bản ghi không thuộc type này")
        ordered_pairs = sorted(
            ((record_id, position) for position, record_id in enumerate(ids, 1)),
            key=lambda pair: pair[0],
        )
        for record_id, position in ordered_pairs:
            cur.execute(f"UPDATE `{table}` SET stt=%s WHERE `{primary}`=%s AND type=%s", (position, record_id, type))
        conn.commit()
    return {"updated": len(ids)}


@app.patch("/api/content/{resource}/{record_id}")
def update_content_record(
    resource: str,
    record_id: int,
    payload: ContentSavePayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_content_row(resource, type, payload, record_id)


def delete_content_rows(resource: str, ids: list[int], type_value: str) -> tuple[int, int]:
    resource = resource.removeprefix("table_")
    if resource not in {"product", "news"}:
        raise HTTPException(status_code=404, detail="Chỉ hỗ trợ xóa sản phẩm hoặc tin tức")
    table = table_name(resource)
    files: list[tuple[str, str]] = []
    deleted: list[int] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng nội dung thiếu trường khóa hoặc type")
        gallery_table = table_name("gallery")
        gallery_columns, _ = table_columns(conn, gallery_table)
        for record_id in ids:
            cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type_value))
            row = cur.fetchone()
            if not row:
                continue
            parent_bucket = "product" if resource == "product" else "news"
            for field in ("photo", "photo1", "icon", "banner", "taptin"):
                if row.get(field):
                    files.append(("file" if field == "taptin" else parent_bucket, str(row[field])))
            if {"id_photo", "com", "kind"}.issubset(gallery_columns):
                gallery_type_clause = " AND type=%s" if "type" in gallery_columns else ""
                gallery_params = (record_id, resource, type_value) if gallery_type_clause else (record_id, resource)
                cur.execute(
                    f"SELECT * FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind='man'{gallery_type_clause}",
                    gallery_params,
                )
                for gallery_row in cur.fetchall():
                    for field in ("photo", "taptin"):
                        if gallery_row.get(field):
                            files.append((parent_bucket if field == "photo" else "file", str(gallery_row[field])))
                cur.execute(
                    f"DELETE FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind='man'{gallery_type_clause}",
                    gallery_params,
                )
            if resource == "product":
                rating_table = table_name("danhgia")
                try:
                    rating_columns, _ = table_columns(conn, rating_table)
                    if "id_product" in rating_columns:
                        cur.execute(f"DELETE FROM `{rating_table}` WHERE id_product=%s", (record_id,))
                except pymysql.MySQLError as exc:
                    if not (exc.args and exc.args[0] == 1146):
                        raise
            seo_table = table_name("seo")
            seo_columns, _ = table_columns(conn, seo_table)
            if {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                cur.execute(
                    f"DELETE FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act='man' AND type=%s",
                    (record_id, resource, type_value),
                )
            cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s AND type=%s", (record_id, type_value))
            if cur.rowcount:
                deleted.append(record_id)
        conn.commit()
    return len(deleted), remove_unreferenced_uploads(files)


TAXONOMY_DELETE_ACTIONS = {
    "product_list": "man_list", "product_cat": "man_cat", "product_item": "man_item", "product_sub": "man_sub",
    "product_brand": "man_brand", "product_size": "", "product_doday": "", "product_mau": "",
    "news_list": "man_list", "news_cat": "man_cat", "news_item": "man_item", "news_sub": "man_sub",
}


def save_catalog_row(
    resource: str,
    type_value: str,
    payload: ContentSavePayload,
    record_id: int | None = None,
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in TAXONOMY_DELETE_ACTIONS:
        raise HTTPException(status_code=404, detail="Không hỗ trợ lưu danh mục này")
    action = TAXONOMY_DELETE_ACTIONS[resource]
    component = "product" if resource.startswith("product_") else "news"
    normalized_gallery_hash: str | None = None
    if payload.gallery_hash:
        if action != "man_list" or not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", payload.gallery_hash):
            raise HTTPException(status_code=400, detail="gallery_hash không hợp lệ cho danh mục này")
        normalized_gallery_hash = normalize_gallery_draft_hash(payload.gallery_hash)
    table = table_name(resource)
    default_bucket = "color" if resource == "product_mau" else component
    now = int(time.time())
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng danh mục thiếu khóa hoặc type")
        data = prepare_data(dict(payload.data), columns, {primary, "type", *SENSITIVE_FIELDS})
        validate_upload_references(resource, data, default_bucket)
        normalize_cke_fields_for_write(resource, type_value, data)
        data["type"] = type_value
        if record_id is None:
            if "ngaytao" in columns:
                data["ngaytao"] = now
            keys = list(data)
            cur.execute(
                f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) "
                f"VALUES ({','.join(['%s'] * len(keys))})",
                [data[key] for key in keys],
            )
            saved_id = int(cur.lastrowid)
        else:
            media_fields = [f for f in ("photo", "photo1", "icon", "banner", "taptin") if f in columns]
            select_cols = ["1"] if not media_fields else [f"`{f}`" for f in media_fields]
            cur.execute(
                f"SELECT {','.join(select_cols)} FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1",
                (record_id, type_value),
            )
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail="Không tìm thấy danh mục cần cập nhật")
            for field in media_fields:
                if field in data:
                    old_val = str(existing.get(field) or "")
                    new_val = str(data.get(field) or "")
                    if old_val and new_val != old_val:
                        files_to_remove.append(("file" if field == "taptin" else default_bucket, old_val))
            data.pop("ngaytao", None)
            if "ngaysua" in columns:
                data["ngaysua"] = now
            write_update(cur, table, primary, record_id, data)
            saved_id = record_id

        if payload.seo and action:
            seo_table = table_name("seo")
            seo_columns, seo_primary = table_columns(conn, seo_table)
            if not seo_primary or not {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                raise HTTPException(status_code=409, detail="Bảng SEO thiếu các trường liên kết")
            seo = prepare_data(dict(payload.seo), seo_columns, {seo_primary, "idmuc", "com", "act", "type"})
            seo.update({"idmuc": saved_id, "com": component, "act": action, "type": type_value})
            cur.execute(
                f"SELECT `{seo_primary}` FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act=%s AND type=%s LIMIT 1",
                (saved_id, component, action, type_value),
            )
            existing_seo = cur.fetchone()
            if existing_seo:
                write_update(cur, seo_table, seo_primary, int(existing_seo[seo_primary]), seo)
            else:
                keys = list(seo)
                cur.execute(
                    f"INSERT INTO `{seo_table}` ({','.join(f'`{key}`' for key in keys)}) "
                    f"VALUES ({','.join(['%s'] * len(keys))})",
                    [seo[key] for key in keys],
                )

        if normalized_gallery_hash:
            gallery_table = table_name("gallery")
            gallery_columns, _ = table_columns(conn, gallery_table)
            if not {"hash", "id_photo", "com", "type", "kind"}.issubset(gallery_columns):
                raise HTTPException(status_code=409, detail="Bảng gallery thiếu trường gắn ảnh tạm")
            cur.execute(
                f"UPDATE `{gallery_table}` SET hash='',id_photo=%s "
                "WHERE id_photo=0 AND hash=%s AND com=%s AND type=%s AND kind=%s",
                (saved_id, normalized_gallery_hash, component, type_value, action),
            )
        conn.commit()
    remove_unreferenced_uploads(files_to_remove)
    return {"id": saved_id, "success": True}


@app.get("/api/catalog/{resource}")
def list_catalog_records(
    resource: str,
    type: str = Query(..., min_length=1, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str | None = Query(None, max_length=200),
    id_list: int | None = Query(None, ge=0),
    id_cat: int | None = Query(None, ge=0),
    id_item: int | None = Query(None, ge=0),
    hienthi: int | None = Query(None, ge=0, le=1),
    noibat: int | None = Query(None, ge=0, le=1),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in TAXONOMY_DELETE_ACTIONS:
        raise HTTPException(status_code=404, detail="Không hỗ trợ xem danh mục này")
    return _list_typed_records(
        resource=resource,
        type_value=type,
        page=page,
        page_size=page_size,
        keyword=keyword,
        positive_filters=(
            ("id_list", id_list),
            ("id_cat", id_cat),
            ("id_item", id_item),
        ),
        flag_filters=(("hienthi", hienthi), ("noibat", noibat)),
        schema_error_detail="Bảng danh mục thiếu khóa hoặc type",
    )


@app.get("/api/catalog/{resource}/{record_id}")
def get_catalog_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in TAXONOMY_DELETE_ACTIONS:
        raise HTTPException(status_code=404, detail="Không hỗ trợ xem danh mục này")
    table = table_name(resource)
    if record_id < 1:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục danh mục")
    action = TAXONOMY_DELETE_ACTIONS[resource]
    component = "product" if resource.startswith("product_") else "news"
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not IDENTIFIER.fullmatch(primary) or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng danh mục thiếu khóa hoặc type")
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy mục danh mục")

        seo_row: dict[str, Any] | None = None
        if action:
            seo_table = table_name("seo")
            seo_columns, _ = table_columns(conn, seo_table)
            if {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                cur.execute(
                    f"SELECT * FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act=%s AND type=%s LIMIT 1",
                    (record_id, component, action, type),
                )
                seo_row = cur.fetchone()

        galleries: list[dict[str, Any]] = []
        if action == "man_list":
            gallery_table = table_name("gallery")
            gallery_columns, gallery_primary = table_columns(conn, gallery_table)
            if {"id_photo", "com", "kind"}.issubset(gallery_columns):
                gallery_type_clause = " AND type=%s" if "type" in gallery_columns else ""
                gallery_params: tuple[Any, ...] = (record_id, component, type) if gallery_type_clause else (record_id, component)
                gallery_order = _build_stt_primary_order(gallery_columns, gallery_primary)
                cur.execute(
                    f"SELECT * FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind='man_list'{gallery_type_clause}{gallery_order}",
                    gallery_params,
                )
                galleries = [scrub_row("gallery", item) for item in cur.fetchall()]

    return {
        "item": json_safe(scrub_row(resource, row)),
        "seo": json_safe(scrub_row("seo", seo_row)) if seo_row else None,
        "galleries": json_safe(galleries),
    }


@app.post("/api/catalog/{resource}", status_code=201)
def create_catalog_record(
    resource: str,
    payload: ContentSavePayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_catalog_row(resource, type, payload)


@app.patch("/api/catalog/{resource}/sort")
def sort_catalog_records(
    resource: str,
    payload: GalleryIDsPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    if resource not in TAXONOMY_DELETE_ACTIONS:
        raise HTTPException(status_code=404, detail="Không hỗ trợ sắp xếp danh mục này")
    ids = payload.ids
    if any(item < 1 for item in ids) or len(set(ids)) != len(ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ hoặc bị trùng")
    table = table_name(resource)
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or "stt" not in columns or "type" not in columns:
            raise HTTPException(status_code=409, detail="Bảng danh mục chưa hỗ trợ sắp xếp theo type")
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(f"SELECT `{primary}` FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND type=%s", [*ids, type])
        scoped_ids = {int(row[primary]) for row in cur.fetchall()}
        if scoped_ids != set(ids):
            raise HTTPException(status_code=404, detail="Một hoặc nhiều danh mục không thuộc type này")
        for position, record_id in enumerate(ids, 1):
            cur.execute(f"UPDATE `{table}` SET stt=%s WHERE `{primary}`=%s AND type=%s", (position, record_id, type))
        conn.commit()
    return {"updated": len(ids)}


@app.patch("/api/catalog/{resource}/{record_id}")
def update_catalog_record(
    resource: str,
    record_id: int,
    payload: ContentSavePayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_catalog_row(resource, type, payload, record_id)


def delete_taxonomy_rows(resource: str, ids: list[int], type_value: str) -> tuple[int, int]:
    if resource not in TAXONOMY_DELETE_ACTIONS:
        raise HTTPException(status_code=404, detail="Không hỗ trợ xóa danh mục này")
    component = "product" if resource.startswith("product_") else "news"
    action = TAXONOMY_DELETE_ACTIONS[resource]
    table = table_name(resource)
    files: list[tuple[str, str]] = []
    deleted = 0
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if "type" not in columns or not primary:
            raise HTTPException(status_code=409, detail="Bảng danh mục thiếu khóa hoặc type")
        for record_id in ids:
            cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s LIMIT 1", (record_id, type_value))
            row = cur.fetchone()
            if not row:
                continue
            default_bucket = "color" if resource == "product_mau" else component
            for field in ("photo", "photo1", "icon", "banner", "taptin"):
                if row.get(field):
                    files.append(("file" if field == "taptin" else default_bucket, str(row[field])))
            if action == "man_list":
                gallery_table = table_name("gallery")
                try:
                    gallery_columns, _ = table_columns(conn, gallery_table)
                except pymysql.MySQLError as exc:
                    if exc.args and exc.args[0] == 1146:
                        gallery_columns = []
                    else:
                        raise
                if {"id_photo", "com", "kind"}.issubset(gallery_columns):
                    gallery_type_clause = " AND type=%s" if "type" in gallery_columns else ""
                    gallery_params: tuple[Any, ...] = (
                        (record_id, component, action, type_value)
                        if gallery_type_clause
                        else (record_id, component, action)
                    )
                    media_cols = [c for c in ("photo", "taptin") if c in gallery_columns]
                    if media_cols:
                        cur.execute(
                            f"SELECT {','.join(f'`{c}`' for c in media_cols)} FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind=%s{gallery_type_clause}",
                            gallery_params,
                        )
                        for gallery_row in cur.fetchall():
                            if gallery_row.get("photo"):
                                files.append((component, str(gallery_row["photo"])))
                            if gallery_row.get("taptin"):
                                files.append(("file", str(gallery_row["taptin"])))
                    cur.execute(
                        f"DELETE FROM `{gallery_table}` WHERE id_photo=%s AND com=%s AND kind=%s{gallery_type_clause}",
                        gallery_params,
                    )
            seo_table = table_name("seo")
            seo_columns, _ = table_columns(conn, seo_table)
            if action and {"idmuc", "com", "act", "type"}.issubset(seo_columns):
                cur.execute(f"DELETE FROM `{seo_table}` WHERE idmuc=%s AND com=%s AND act=%s AND type=%s", (record_id, component, action, type_value))
            cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s AND type=%s", (record_id, type_value))
            deleted += int(cur.rowcount > 0)
        conn.commit()
    return deleted, remove_unreferenced_uploads(files)


@app.delete("/api/catalog/{resource}/{record_id}")
def delete_catalog_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    deleted, files_removed = delete_taxonomy_rows(resource, [record_id], type)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy mục danh mục")
    return {"deleted": deleted, "files_removed": files_removed}


@app.delete("/api/catalog/{resource}")
def bulk_delete_catalog_records(
    resource: str,
    payload: ContentDeleteRequest,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = resource.removeprefix("table_")
    deleted, files_removed = delete_taxonomy_rows(resource, sorted(set(payload.ids)), payload.type)
    return {"deleted": deleted, "files_removed": files_removed}


@app.delete("/api/content/{resource}/{record_id}")
def delete_content_record(
    resource: str,
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_content_rows(resource, [record_id], type)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy nội dung cần xóa")
    return {"deleted": deleted, "files_removed": files_removed}


@app.delete("/api/content/{resource}")
def bulk_delete_content(
    resource: str,
    payload: ContentDeleteRequest,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deleted, files_removed = delete_content_rows(resource, sorted(set(payload.ids)), payload.type)
    return {"deleted": deleted, "files_removed": files_removed}


GALLERY_HASH_COLUMN_MAX = 20


def normalize_gallery_draft_hash(draft_hash: str) -> str:
    """Ensure draft gallery hashes always fit `table_gallery.hash` (`varchar(20)`).

    Tokens <= 20 chars are preserved verbatim; longer tokens (21..128 chars, e.g. legacy
    30-char `draft_<24hex>` client tokens) are deterministically folded to 20 chars so
    upload, list, patch, delete, and `gallery_hash` commit all resolve to the same key.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", draft_hash):
        raise HTTPException(status_code=400, detail="hash ảnh tạm không hợp lệ")
    if len(draft_hash) <= GALLERY_HASH_COLUMN_MAX:
        return draft_hash
    digest = hashlib.sha256(draft_hash.encode("utf-8")).hexdigest()[: GALLERY_HASH_COLUMN_MAX - 2]
    return f"h_{digest}"


def gallery_scope(
    com: str,
    kind: str,
    type_value: str,
    val: str,
    parent_id: int | None,
    draft_hash: str | None = None,
) -> dict[str, Any]:
    if com not in {"product", "news", "photo", "static"}:
        raise HTTPException(status_code=400, detail="Nhóm gallery không được hỗ trợ")
    if kind not in {"man", "man_list", "photo_multi"}:
        raise HTTPException(status_code=400, detail="Loại gallery không được hỗ trợ")
    if draft_hash:
        if parent_id is not None:
            raise HTTPException(status_code=400, detail="hash ảnh tạm không hợp lệ")
        return {
            "id_photo": 0,
            "hash": normalize_gallery_draft_hash(draft_hash),
            "com": com,
            "type": type_value,
            "kind": kind,
            "val": val,
        }
    if parent_id is None or parent_id < 0:
        raise HTTPException(status_code=400, detail="Cần parent_id hợp lệ hoặc hash ảnh tạm")
    if parent_id == 0:
        return {"id_photo": 0, "hash": "", "com": com, "type": type_value, "kind": kind, "val": val}
    return {"id_photo": parent_id, "com": com, "type": type_value, "kind": kind, "val": val}


@app.post("/api/galleries/upload", status_code=201)
async def upload_gallery_image(
    file: UploadFile = File(...),
    com: str = Form(..., min_length=1, max_length=40),
    type: str = Form(..., min_length=1, max_length=100),
    kind: str = Form("man", min_length=1, max_length=30),
    val: str = Form("", max_length=100),
    parent_id: int | None = Form(None, ge=0),
    draft_hash: str | None = Form(None, min_length=10, max_length=128),
    title: str = Form("", max_length=255),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    bucket = {"product": "product", "news": "news", "photo": "photo", "static": "static"}[com]
    buffer = bytearray()
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        if len(buffer) + len(chunk) > MAX_MEDIA_BYTES:
            buffer.clear()
            raise HTTPException(status_code=413, detail="Ảnh vượt giới hạn 25 MB")
        buffer.extend(chunk)
    content = bytes(buffer)
    buffer.clear()
    raw_upload_name = file.filename or "upload"

    def _save_gallery_sync() -> tuple[int, str]:
        suffix = validate_media_bytes(raw_upload_name, content)
        if suffix not in MEDIA_BUCKET_EXTENSIONS[bucket]:
            raise HTTPException(status_code=415, detail="Định dạng ảnh không được phép trong thư mục này")
        bucket_path = UPLOAD_ROOT / bucket
        if bucket_path.is_symlink():
            raise HTTPException(status_code=400, detail="Thư mục upload không hợp lệ")
        bucket_path.mkdir(parents=True, exist_ok=True)
        target_dir = bucket_path.resolve()
        if not target_dir.is_relative_to(UPLOAD_ROOT.resolve()):
            raise HTTPException(status_code=400, detail="Đường dẫn upload không hợp lệ")
        filename = secrets.token_hex(16) + suffix
        target = target_dir / filename
        atomic_write_file(target, content)
        try:
            with connection() as conn, conn.cursor() as cur:
                table = table_name("gallery")
                columns, _ = table_columns(conn, table)
                if set(scope) - set(columns) or "photo" not in columns:
                    raise HTTPException(status_code=409, detail="Bảng gallery thiếu trường định danh ảnh")
                where = " AND ".join(f"`{key}`=%s" for key in scope)
                cur.execute(f"SELECT COALESCE(MAX(stt),0) AS max_stt FROM `{table}` WHERE {where}", list(scope.values()))
                next_stt = int(cur.fetchone()["max_stt"] or 0) + 1
                data: dict[str, Any] = {**scope, "photo": filename}
                if "stt" in columns:
                    data["stt"] = next_stt
                if "tenvi" in columns:
                    data["tenvi"] = title
                if "hienthi" in columns:
                    data["hienthi"] = 1
                if "ngaytao" in columns:
                    data["ngaytao"] = int(time.time())
                keys = list(data)
                cur.execute(
                    f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) "
                    f"VALUES ({','.join(['%s'] * len(keys))})",
                    [data[key] for key in keys],
                )
                saved_record_id = int(cur.lastrowid)
                conn.commit()
                return saved_record_id, filename
        except Exception:
            target.unlink(missing_ok=True)
            raise

    record_id, filename = await run_in_threadpool(_save_gallery_sync)
    return {"id": record_id, "bucket": bucket, "filename": filename, "success": True}


@app.post("/api/galleries/filer-upload", status_code=201)
async def upload_gallery_from_admin_filer(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    form = await request.form()
    params_text = str(form.get("params", ""))
    try:
        decoded = base64.b64decode(params_text, validate=True).decode("utf-8")
        legacy = dict(urllib.parse.parse_qsl(decoded, keep_blank_values=True))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Tham số upload gallery không hợp lệ")
    upload = next(
        (value for key, value in form.multi_items() if key == "file" or key == "files" or key.startswith("files[")),
        None,
    )
    if not isinstance(upload, UploadFile) and not (hasattr(upload, "read") and hasattr(upload, "filename")):
        raise HTTPException(status_code=400, detail="Không nhận được ảnh upload")
    com = str(legacy.get("com", ""))
    type_value = str(legacy.get("type", ""))
    if not com or not type_value:
        raise HTTPException(status_code=400, detail="Thiếu nhóm hoặc loại gallery")
    action = str(legacy.get("act", ""))
    legacy_kind = str(legacy.get("kind", ""))
    kind = legacy_kind if legacy_kind in {"man", "man_list", "photo_multi"} else ("man_list" if action.endswith("_list") else "man")
    try:
        parent_id = int(legacy.get("id") or legacy.get("idc") or "0")
    except ValueError:
        raise HTTPException(status_code=400, detail="ID nội dung không hợp lệ")
    draft_hash = str(form.get("hash", "")) if parent_id < 1 else None
    result = await upload_gallery_image(
        file=upload,
        com=com,
        type=type_value,
        kind=kind,
        val=str(legacy.get("val", type_value)),
        parent_id=parent_id if parent_id > 0 else None,
        draft_hash=draft_hash or None,
        title="",
        _=user,
    )
    return result


@app.get("/api/galleries")
def list_gallery(
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=1000),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    table = table_name("gallery")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or set(scope) - set(columns):
            raise HTTPException(status_code=409, detail="Bảng gallery thiếu trường định danh")
        where = " AND ".join(f"`{key}`=%s" for key in scope)
        values = list(scope.values())
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}` WHERE {where}", values)
        total = int(cur.fetchone()["total"])
        cur.execute(f"SELECT * FROM `{table}` WHERE {where} ORDER BY stt,id DESC LIMIT %s OFFSET %s", [*values, page_size, (page - 1) * page_size])
        rows = cur.fetchall()
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


@app.post("/api/galleries", status_code=201)
def create_gallery_records(
    payload: dict[str, Any],
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    records = payload.get("items")
    if not isinstance(records, list) or not records or len(records) > 100:
        raise HTTPException(status_code=400, detail="items phải có từ 1 đến 100 ảnh")
    table = table_name("gallery")
    ids: list[int] = []
    now = int(time.time())
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        if set(scope) - set(columns):
            raise HTTPException(status_code=409, detail="Bảng gallery thiếu trường định danh")
        next_stt = 1
        if "stt" in columns:
            where = " AND ".join(f"`{key}`=%s" for key in scope)
            cur.execute(f"SELECT COALESCE(MAX(stt),0) AS max_stt FROM `{table}` WHERE {where}", list(scope.values()))
            max_row = cur.fetchone() or {}
            next_stt = int(max_row.get("max_stt") or 0) + 1
        for item in records:
            if not isinstance(item, dict):
                raise HTTPException(status_code=400, detail="Mỗi ảnh phải là object")
            data = prepare_data(dict(item), columns, {"id", *scope.keys(), "password", "user_token"})
            validate_upload_references("gallery", data, "product" if com == "product" else "news" if com == "news" else "static" if com == "static" else "photo")
            data.update(scope)
            if "hienthi" in columns:
                data["hienthi"] = 1 if ("hienthi" not in item or item.get("hienthi")) else 0
            if "stt" in columns and "stt" not in item:
                data["stt"] = next_stt
                next_stt += 1
            if "ngaytao" in columns and "ngaytao" not in item:
                data["ngaytao"] = now
            keys = list(data)
            cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [data[key] for key in keys])
            ids.append(int(cur.lastrowid))
        conn.commit()
    return {"ids": ids, "created": len(ids)}


@app.patch("/api/galleries/sort")
def sort_gallery_records(
    payload: GalleryIDsPayload,
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ids = payload.ids
    if any(item < 1 for item in ids) or len(set(ids)) != len(ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ hoặc bị trùng")
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    table = table_name("gallery")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng gallery chưa có khóa chính")
        if "stt" not in columns or not primary:
            raise HTTPException(status_code=409, detail="Bảng gallery chưa hỗ trợ sắp xếp")
        scope_where = " AND ".join(f"`{key}`=%s" for key in scope)
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(
            f"SELECT `{primary}`,stt FROM `{table}` WHERE {scope_where} ORDER BY stt,`{primary}` DESC",
            list(scope.values()),
        )
        scoped_rows = cur.fetchall()
        scoped_ids = {int(row[primary]) for row in scoped_rows}
        if scoped_ids != set(ids):
            raise HTTPException(status_code=404, detail="Một hoặc nhiều ảnh không thuộc gallery này")
        ordered_numbers = [row["stt"] for row in scoped_rows]
        ordered_pairs = sorted(zip(ids, ordered_numbers), key=lambda pair: pair[0])
        for record_id, position in ordered_pairs:
            cur.execute(
                f"UPDATE `{table}` SET stt=%s WHERE `{primary}`=%s AND {scope_where}",
                [position, record_id, *scope.values()],
            )
        conn.commit()
    return {"updated": len(ids)}


@app.patch("/api/galleries/{record_id}")
def update_gallery_record(
    record_id: int,
    payload: ScopedRecordPayload,
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    table = table_name("gallery")
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng gallery chưa có khóa chính")
        data = prepare_data(dict(payload.data), columns, {primary, *scope.keys(), "id_photo", "com", "type", "kind", "val"})
        validate_upload_references("gallery", data, "product" if com == "product" else "news" if com == "news" else "static" if com == "static" else "photo")
        where = " AND ".join(f"`{key}`=%s" for key in scope)
        cur.execute(f"SELECT photo,taptin FROM `{table}` WHERE `{primary}`=%s AND {where} LIMIT 1", [record_id, *scope.values()])
        old_row = cur.fetchone()
        if not old_row:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong gallery này")
        bucket = {"product": "product", "news": "news", "photo": "photo", "static": "static"}[com]
        if "photo" in data and old_row.get("photo") and old_row["photo"] != data["photo"]:
            files_to_remove.append((bucket, str(old_row["photo"])))
        if "taptin" in data and old_row.get("taptin") and old_row["taptin"] != data["taptin"]:
            files_to_remove.append(("file", str(old_row["taptin"])))
        cur.execute(f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in data) + f" WHERE `{primary}`=%s AND {where}", [*data.values(), record_id, *scope.values()])
        conn.commit()
    return {"id": record_id, "files_removed": remove_unreferenced_uploads(files_to_remove), "success": True}


@app.delete("/api/galleries/{record_id}")
def delete_gallery_record(
    record_id: int,
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    table = table_name("gallery")
    files: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng gallery chưa có khóa chính")
        where = " AND ".join(f"`{key}`=%s" for key in scope)
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND {where} LIMIT 1", [record_id, *scope.values()])
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong gallery này")
        bucket = {"product": "product", "news": "news", "photo": "photo", "static": "static"}[com]
        if row.get("photo"):
            files.append((bucket, str(row["photo"])))
        if row.get("taptin"):
            files.append(("file", str(row["taptin"])))
        cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s AND {where}", [record_id, *scope.values()])
        conn.commit()
    return {"id": record_id, "files_removed": remove_unreferenced_uploads(files), "success": True}


@app.delete("/api/galleries")
def bulk_delete_gallery_records(
    payload: GalleryIDsPayload,
    com: str = Query(..., min_length=1, max_length=40),
    type: str = Query(..., min_length=1, max_length=100),
    kind: str = Query("man", min_length=1, max_length=30),
    val: str = Query("", max_length=100),
    parent_id: int | None = Query(None, ge=0),
    draft_hash: str | None = Query(None, min_length=10, max_length=128),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ids = sorted(set(payload.ids))
    if any(item < 1 for item in ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ")
    scope = gallery_scope(com, kind, type, val, parent_id, draft_hash)
    table = table_name("gallery")
    files: list[tuple[str, str]] = []
    bucket = {"product": "product", "news": "news", "photo": "photo", "static": "static"}[com]
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary:
            raise HTTPException(status_code=409, detail="Bảng gallery chưa có khóa chính")
        placeholders = ",".join(["%s"] * len(ids))
        where = " AND ".join(f"`{key}`=%s" for key in scope)
        cur.execute(f"SELECT * FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND {where}", [*ids, *scope.values()])
        rows = cur.fetchall()
        for row in rows:
            if row.get("photo"):
                files.append((bucket, str(row["photo"])))
            if row.get("taptin"):
                files.append(("file", str(row["taptin"])))
        cur.execute(f"DELETE FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND {where}", [*ids, *scope.values()])
        deleted = int(cur.rowcount)
        conn.commit()
    return {"deleted": deleted, "files_removed": remove_unreferenced_uploads(files)}


@app.get("/api/photos")
def list_photo_records(
    type: str = Query(..., min_length=1, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name("photo")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        cur.execute(f"SELECT COUNT(*) AS total FROM `{table}` WHERE type=%s AND act<>'photo_static'", (type,))
        total = int(cur.fetchone()["total"])
        order = "stt ASC," if "stt" in columns else ""
        cur.execute(
            f"SELECT * FROM `{table}` WHERE type=%s AND act<>'photo_static' ORDER BY {order}`{primary}` DESC LIMIT %s OFFSET %s",
            (type, page_size, (page - 1) * page_size),
        )
        rows = [scrub_row("photo", row) for row in cur.fetchall()]
    return {"items": json_safe(rows), "page": page, "page_size": page_size, "total": total}


STATIC_PHOTO_TYPE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")


class StaticPhotoSavePayload(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict, max_length=100)
    options: dict[str, Any] | None = Field(default=None, max_length=50)


def validate_static_photo_type(type_value: str) -> str:
    if not STATIC_PHOTO_TYPE_PATTERN.fullmatch(type_value):
        raise HTTPException(status_code=422, detail="Loại ảnh tĩnh không hợp lệ")
    return type_value


def parse_stored_static_photo_options(raw_options: Any) -> dict[str, Any]:
    if isinstance(raw_options, dict):
        return dict(raw_options)
    if isinstance(raw_options, str) and raw_options.strip():
        try:
            parsed = json.loads(raw_options)
        except (json.JSONDecodeError, TypeError, ValueError):
            return {}
        return dict(parsed) if isinstance(parsed, dict) else {}
    return {}


def parse_input_static_photo_options(raw_options: Any) -> dict[str, Any]:
    if isinstance(raw_options, dict):
        return dict(raw_options)
    if isinstance(raw_options, str):
        try:
            parsed = json.loads(raw_options)
        except (json.JSONDecodeError, TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Cấu hình options không hợp lệ")
        if isinstance(parsed, dict):
            return dict(parsed)
    raise HTTPException(status_code=400, detail="Cấu hình options không hợp lệ")


def merge_static_photo_options(base_options: dict[str, Any], incoming_options: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base_options)
    for key, value in incoming_options.items():
        existing_val = merged.get(key)
        if isinstance(existing_val, dict) and isinstance(value, dict):
            merged[key] = {**existing_val, **value}
        else:
            merged[key] = value
    return merged


def coerce_static_photo_hienthi(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    if isinstance(value, str) and value in ("0", "1"):
        return int(value)
    raise HTTPException(status_code=422, detail="Trạng thái hiển thị không hợp lệ")


@app.get("/api/photos/static/{type}")
def get_static_photo_record(
    type: str,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    validate_static_photo_type(type)
    table = table_name("photo")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not IDENTIFIER.fullmatch(primary) or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        cur.execute(
            f"SELECT * FROM `{table}` WHERE act='photo_static' AND type=%s ORDER BY `{primary}` ASC LIMIT 1",
            (type,),
        )
        row = cur.fetchone()
    if not row:
        return {"item": None, "options": {}}
    parsed_options = parse_stored_static_photo_options(row.get("options"))
    return {"item": json_safe(scrub_row("photo", row)), "options": json_safe(parsed_options)}


@app.put("/api/photos/static/{type}")
def save_static_photo_record(
    type: str,
    payload: StaticPhotoSavePayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    validate_static_photo_type(type)
    table = table_name("photo")
    files_to_remove: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not IDENTIFIER.fullmatch(primary) or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        raw_data = dict(payload.data)
        inline_options = raw_data.pop("options", None)
        parsed_inline_options = (
            parse_input_static_photo_options(inline_options) if inline_options is not None else None
        )
        data = prepare_data(raw_data, columns, {primary, "type", "act", *SENSITIVE_FIELDS})
        if "hienthi" in data:
            data["hienthi"] = coerce_static_photo_hienthi(data["hienthi"])
        validate_upload_references("photo", data)
        cur.execute(
            f"SELECT * FROM `{table}` WHERE act='photo_static' AND type=%s ORDER BY `{primary}` ASC LIMIT 1",
            (type,),
        )
        existing = cur.fetchone()
        if parsed_inline_options is not None or payload.options is not None:
            if "options" not in columns:
                raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường options")
            base_options = parse_stored_static_photo_options(existing.get("options") if existing else None)
            if parsed_inline_options is not None:
                base_options = merge_static_photo_options(base_options, parsed_inline_options)
            if payload.options is not None:
                base_options = merge_static_photo_options(base_options, payload.options)
            data["options"] = json.dumps(base_options, ensure_ascii=False)
        if not existing and not data:
            raise HTTPException(status_code=400, detail="Không có dữ liệu ảnh tĩnh để lưu")
        if existing and not data:
            raise HTTPException(status_code=400, detail="Không có trường dữ liệu để lưu")
        now = int(time.time())
        if existing:
            record_id = int(existing[primary])
            if "ngaysua" in columns:
                data["ngaysua"] = now
            if "photo" in data and existing.get("photo") and str(data["photo"] or "") != str(existing["photo"]):
                files_to_remove.append(("photo", str(existing["photo"])))
            if any(not IDENTIFIER.fullmatch(key) for key in data):
                raise HTTPException(status_code=400, detail="Tên trường dữ liệu không hợp lệ")
            write_update(cur, table, primary, record_id, data)
        else:
            data["type"] = type
            data["act"] = "photo_static"
            if "hienthi" in columns and "hienthi" not in data:
                data["hienthi"] = 1
            if "ngaytao" in columns:
                data["ngaytao"] = now
            if any(not IDENTIFIER.fullmatch(key) for key in data):
                raise HTTPException(status_code=400, detail="Tên trường dữ liệu không hợp lệ")
            keys = list(data)
            cur.execute(
                f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})",
                [data[key] for key in keys],
            )
            record_id = int(cur.lastrowid)
        conn.commit()
    if type.startswith("watermark"):
        clear_watermark_resolve_cache()
    removed_count = remove_unreferenced_uploads(files_to_remove) if files_to_remove else 0
    return {"id": record_id, "files_removed": removed_count, "success": True}


@app.get("/api/photos/{record_id}")
def get_photo_record(
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name("photo")
    if record_id < 1:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong loại này")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not IDENTIFIER.fullmatch(primary) or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        cur.execute(
            f"SELECT * FROM `{table}` WHERE `{primary}`=%s AND type=%s AND act<>'photo_static' LIMIT 1",
            (record_id, type),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong loại này")
    return {"item": json_safe(scrub_row("photo", row))}


@app.post("/api/photos", status_code=201)
def create_photo_record(
    payload: PhotoRecordPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name("photo")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        data = clean_write_data("photo", dict(payload.data), columns, primary)
        data["type"] = type
        data["act"] = "photo_multi"
        validate_upload_references("photo", data)
        keys = list(data)
        cur.execute(
            f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})",
            [data[key] for key in keys],
        )
        record_id = int(cur.lastrowid)
        conn.commit()
    return {"id": record_id, "success": True}


@app.patch("/api/photos/{record_id}")
def update_photo_record(
    record_id: int,
    payload: PhotoRecordPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name("photo")
    old_photo = ""
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        cur.execute(f"SELECT photo FROM `{table}` WHERE `{primary}`=%s AND type=%s AND act<>'photo_static' LIMIT 1", (record_id, type))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong loại này")
        old_photo = str(row.get("photo") or "")
        data = clean_write_data("photo", dict(payload.data), columns, primary)
        data["act"] = "photo_multi"
        validate_upload_references("photo", data)
        if "type" in data:
            data.pop("type")
        cur.execute(
            f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in data) + f" WHERE `{primary}`=%s AND type=%s AND act<>'photo_static'",
            [*data.values(), record_id, type],
        )
        conn.commit()
    new_photo = str(payload.data.get("photo") or old_photo)
    removed = remove_unreferenced_uploads([("photo", old_photo)]) if old_photo and new_photo != old_photo else 0
    return {"id": record_id, "files_removed": removed, "success": True}


@app.delete("/api/photos/{record_id}")
def delete_photo_record(
    record_id: int,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    table = table_name("photo")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        cur.execute(f"SELECT photo FROM `{table}` WHERE `{primary}`=%s AND type=%s AND act<>'photo_static' LIMIT 1", (record_id, type))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy ảnh trong loại này")
        photo = str(row.get("photo") or "")
        cur.execute(f"DELETE FROM `{table}` WHERE `{primary}`=%s AND type=%s AND act<>'photo_static'", (record_id, type))
        conn.commit()
    removed = remove_unreferenced_uploads([("photo", photo)]) if photo else 0
    return {"id": record_id, "files_removed": removed, "success": True}


@app.delete("/api/photos")
def bulk_delete_photo_records(
    payload: GalleryIDsPayload,
    type: str = Query(..., min_length=1, max_length=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ids = sorted(set(payload.ids))
    if any(item < 1 for item in ids):
        raise HTTPException(status_code=400, detail="ids không hợp lệ")
    table = table_name("photo")
    files: list[tuple[str, str]] = []
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        if not primary or not {"type", "act"}.issubset(columns):
            raise HTTPException(status_code=409, detail="Bảng ảnh thiếu trường type hoặc act")
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(
            f"SELECT photo FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND type=%s AND act<>'photo_static'",
            [*ids, type],
        )
        files = [("photo", str(row["photo"])) for row in cur.fetchall() if row.get("photo")]
        cur.execute(
            f"DELETE FROM `{table}` WHERE `{primary}` IN ({placeholders}) AND type=%s AND act<>'photo_static'",
            [*ids, type],
        )
        deleted = int(cur.rowcount)
        conn.commit()
    return {"deleted": deleted, "files_removed": remove_unreferenced_uploads(files)}


class AIRequest(BaseModel):
    operation: str = Field(min_length=1, max_length=40)
    keyword: str = Field(min_length=1, max_length=500)
    language: str = Field(default="vi", pattern=r"^(vi|en|zh)$")
    style: str = Field(default="thân thiện, rõ ràng", max_length=300)
    length: int = Field(default=800, ge=50, le=5000)
    section: str = Field(default="noidung", pattern=r"^(mota|noidung)$")
    outline: list[dict[str, Any]] = Field(default_factory=list, max_length=40)
    company_info: dict[str, str] = Field(default_factory=dict)


class AISettingsRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=200)
    image_model: str | None = Field(default=None, max_length=200)
    base_url: str = Field(default="", max_length=500)
    api_key: str | None = Field(default=None, max_length=4096)
    clear_api_key: bool = False


class OneSignalSettingsRequest(BaseModel):
    app_id: str = Field(default="", max_length=64)
    rest_api_key: str | None = Field(default=None, max_length=4096)
    clear_rest_api_key: bool = False


class SMTPSettingsRequest(BaseModel):
    host: str | None = Field(default=None, max_length=300)
    port: int | None = Field(default=None)
    security: str | None = Field(default=None, max_length=40)
    username: str | None = Field(default=None, max_length=300)
    password: str | None = Field(default=None, max_length=2048)
    clear_password: bool = False
    from_email: str | None = Field(default=None, max_length=300)
    from_name: str | None = Field(default=None, max_length=200)
    reply_to: str | None = Field(default=None, max_length=300)


class SafeGeneratedHTMLParser(HTMLParser):
    ALLOWED_TAGS = frozenset(
        {"article", "section", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "li", "strong", "em", "b", "i", "u", "br", "hr", "a", "blockquote"}
    )
    VOID_TAGS = frozenset({"br", "hr"})
    DROPPED_CONTENT_TAGS = frozenset({"script", "style", "iframe", "object", "embed", "svg", "math", "template"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.output: list[str] = []
        self.stack: list[str] = []
        self.dropped_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self.dropped_depth:
            if tag in self.DROPPED_CONTENT_TAGS:
                self.dropped_depth += 1
            return
        if tag in self.DROPPED_CONTENT_TAGS:
            self.dropped_depth = 1
            return
        if tag not in self.ALLOWED_TAGS:
            return
        safe_attrs = ""
        if tag == "a":
            href = next((value for name, value in attrs if name.lower() == "href" and value), None)
            if href:
                href = href.strip()
                parsed = urllib.parse.urlsplit(href)
                safe_relative = (href.startswith("/") and not href.startswith("//")) or href.startswith("#")
                safe_external = parsed.scheme.lower() == "https" and bool(parsed.hostname) and parsed.username is None and parsed.password is None
                safe_mailto = parsed.scheme.lower() == "mailto" and not any(ord(char) < 32 for char in href)
                if safe_relative or safe_external or safe_mailto:
                    safe_attrs = f' href="{html.escape(href, quote=True)}" rel="nofollow noopener noreferrer"'
        self.output.append(f"<{tag}{safe_attrs}>")
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() in self.stack:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.dropped_depth:
            if tag in self.DROPPED_CONTENT_TAGS:
                self.dropped_depth -= 1
            return
        if tag not in self.stack:
            return
        while self.stack:
            opened = self.stack.pop()
            self.output.append(f"</{opened}>")
            if opened == tag:
                break

    def handle_data(self, data: str) -> None:
        if not self.dropped_depth:
            self.output.append(html.escape(data, quote=False))

    def finish(self) -> str:
        while self.stack:
            self.output.append(f"</{self.stack.pop()}>")
        return "".join(self.output)


def sanitize_generated_html(value: str) -> str:
    parser = SafeGeneratedHTMLParser()
    parser.feed(value)
    parser.close()
    return normalize_cke_html(parser.finish())


def ai_prompt(payload: AIRequest) -> str:
    keyword = payload.keyword.strip()
    language = payload.language
    is_vi = language == "vi"
    is_zh = language == "zh"
    contact = "\n".join(
        f"{key}: {value[:300]}" for key, value in payload.company_info.items() if value
    )
    if payload.operation == "title":
        if is_vi:
            return f'Viết 1 tiêu đề chuẩn SEO về "{keyword}" theo văn phong {payload.style}, rõ ràng và tự nhiên. Chỉ trả về tiêu đề.'
        if is_zh:
            return f'为“{keyword}”写一个 SEO 标题，风格{payload.style}，简洁自然。只返回标题，不作解释。'
        return f'Write one SEO title about "{keyword}" in {payload.style}, 8-15 words. Return only the title.'
    if payload.operation == "description":
        if is_vi:
            return f'Viết mô tả khoảng 2 câu cho "{keyword}", nêu lợi ích chính. Chỉ văn bản thuần, không HTML.'
        if is_zh:
            return f'用两句话简要介绍“{keyword}”及其主要优势。只返回纯文本，不要 HTML。'
        return f'Write a concise two-sentence description of "{keyword}" and its main benefits. Plain text only.'
    if payload.operation == "outline":
        shape = '[{"h2":"...","h3":["...","..."]}]'
        if is_vi:
            return f'Tạo dàn ý SEO về "{keyword}" theo văn phong {payload.style}. Chỉ trả JSON hợp lệ dạng {shape}, không markdown.'
        if is_zh:
            return f'为“{keyword}”创建 SEO 大纲。只返回有效 JSON，格式为 {shape}，不要 Markdown。'
        return f'Create an SEO outline about "{keyword}". Return only valid JSON as {shape}, without markdown.'
    if payload.operation in {"article", "article_from_outline"}:
        headings = json.dumps(payload.outline, ensure_ascii=False) if payload.outline else ""
        if is_vi:
            return f'Viết bài SEO khoảng {payload.length} từ về "{keyword}" bằng tiếng Việt, văn phong {payload.style}. Dùng thẻ HTML h2, h3, p, ul, li; không markdown và không lời dẫn. Dàn ý: {headings}. Thông tin liên hệ nếu phù hợp:\n{contact}'
        if is_zh:
            return f'用中文围绕“{keyword}”写一篇约 {payload.length} 字的 SEO 文章。使用 h2、h3、p、ul、li 等 HTML 标签，不要 Markdown 或系统说明。大纲：{headings}。适用时加入联系信息：\n{contact}'
        return f'Write an English SEO article around {payload.length} words about "{keyword}". Use semantic HTML headings and lists, no markdown or system preface. Outline: {headings}. Contact details if relevant:\n{contact}'
    if payload.operation == "product":
        if is_vi:
            if payload.section == "mota":
                return f'Viết mô tả sản phẩm "{keyword}" khoảng 100 từ bằng tiếng Việt. Trả HTML gồm đoạn p và danh sách ul/li các lợi ích, không markdown.'
            return f'Viết nội dung SEO khoảng {payload.length} từ cho sản phẩm "{keyword}" bằng tiếng Việt. Nêu đặc điểm, lợi ích, đối tượng phù hợp; dùng h2/h3/p/ul/li, không markdown.'
        if is_zh:
            if payload.section == "mota":
                return f'用中文为产品“{keyword}”写约 100 字的描述。返回含 p 段落和 ul/li 优势列表的 HTML，不要 Markdown。'
            return f'用中文为产品“{keyword}”写约 {payload.length} 字的 SEO 内容。介绍特点、优势和适用人群，使用 h2/h3/p/ul/li，不要 Markdown。'
        if payload.section == "mota":
            return f'Write an approximately 100-word English product description for "{keyword}". Return HTML with a p paragraph and ul/li benefits, without Markdown.'
        return f'Write approximately {payload.length} words of English SEO content for product "{keyword}". Cover features, benefits, and suitable users with h2/h3/p/ul/li, without Markdown.'
    if payload.operation == "image_prompt":
        if is_vi:
            return f'Tạo prompt ảnh thực tế minh họa chủ đề "{keyword}". Chỉ trả một prompt ngắn, không tạo ảnh.'
        if is_zh:
            return f'为“{keyword}”创建一个简洁、写实的图片提示词。只返回提示词，不生成图片。'
        return f'Create one concise realistic image prompt illustrating "{keyword}". Return the prompt only; do not generate an image.'
    raise HTTPException(status_code=400, detail="Không hỗ trợ thao tác AI này")


def enforce_ai_rate_limit(user_id: int) -> None:
    now = time.monotonic()
    try:
        limit = max(1, int(env("AI_REQUESTS_PER_MINUTE", "10")))
    except ValueError:
        limit = 10
    with AI_RATE_LOCK:
        _prune_rate_log(AI_RATE_LOG, now, 60.0)
        recent = [stamp for stamp in AI_RATE_LOG.get(user_id, []) if now - stamp < 60]
        if len(recent) >= limit:
            raise HTTPException(status_code=429, detail="Đã vượt giới hạn yêu cầu AI trong một phút")
        recent.append(now)
        AI_RATE_LOG[user_id] = recent


@app.get("/api/admin/ai-settings")
def get_admin_ai_settings(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return public_ai_settings()


@app.put("/api/admin/ai-settings")
def put_admin_ai_settings(payload: AISettingsRequest, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return save_ai_settings(payload.model_dump())


@app.get("/api/ai/models")
def ai_models(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"models": list_models(), "provider": public_ai_settings().get("provider")}


@app.get("/api/admin/onesignal-settings")
def admin_onesignal_settings(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return get_onesignal_settings()


@app.put("/api/admin/onesignal-settings")
def put_admin_onesignal_settings(payload: OneSignalSettingsRequest, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return save_onesignal_settings(payload.model_dump())


@app.get("/api/admin/smtp-settings")
def get_admin_smtp_settings(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return public_smtp_settings()


@app.put("/api/admin/smtp-settings")
def put_admin_smtp_settings(payload: SMTPSettingsRequest, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return save_smtp_settings(payload.model_dump(exclude_unset=True))


@app.post("/api/ai/generate")
async def ai_generate(payload: AIRequest, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if len(payload.outline) > 40:
        raise HTTPException(status_code=422, detail="Dàn ý vượt quá giới hạn")
    prompt = ai_prompt(payload)
    if len(prompt) > 24000:
        raise HTTPException(status_code=413, detail="Prompt vượt quá giới hạn")
    enforce_ai_rate_limit(int(user["id"]))
    generated = await run_in_heavy_pool(
        HEAVY_AI_SEMAPHORE,
        2.0,
        "Hệ thống AI đang xử lý tối đa tác vụ đồng thời, vui lòng thử lại sau vài giây",
        generate_text,
        prompt,
    )
    if payload.operation == "outline":
        outline: Any = None
        try:
            outline = json.loads(generated)
        except json.JSONDecodeError:
            arr_start = generated.find("[")
            arr_end = generated.rfind("]")
            if arr_start != -1 and arr_end > arr_start:
                try:
                    outline = json.loads(generated[arr_start : arr_end + 1])
                except json.JSONDecodeError:
                    outline = None
        if not isinstance(outline, list):
            raise HTTPException(status_code=502, detail="Nhà cung cấp AI không trả dàn ý JSON hợp lệ")
        return {"operation": payload.operation, "outline": outline, "text": generated}
    if payload.operation in {"article", "article_from_outline", "product"}:
        generated = sanitize_generated_html(generated)
    return {"operation": payload.operation, "text": generated}


@app.post("/api/admin/onesignal/{record_id}/send")
def send_onesignal_notification(record_id: int, _: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    integration_settings = get_onesignal_credentials()
    app_id = integration_settings["onesignal_app_id"]
    rest_key = integration_settings["onesignal_rest_api_key"]
    if not app_id or not rest_key:
        raise HTTPException(status_code=503, detail="Cần cấu hình ONESIGNAL_APP_ID và ONESIGNAL_REST_API_KEY trong môi trường API")
    with connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT name,description,link,photo FROM `{table_name('pushonesignal')}` WHERE id=%s LIMIT 1", (record_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy thông báo cần gửi")
    public_base = env("PUBLIC_BASE_URL").strip().rstrip("/")
    target = str(row.get("link") or "").strip()
    if target.startswith("/") and public_base:
        target = public_base + target
    parsed = urllib.parse.urlsplit(target)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or any(ord(char) < 32 for char in target):
        raise HTTPException(status_code=422, detail="Link thông báo phải là địa chỉ HTTPS công khai")
    payload: dict[str, Any] = {
        "app_id": app_id,
        "included_segments": ["Subscribed Users"],
        "headings": {"en": str(row.get("name") or "")[:200]},
        "contents": {"en": str(row.get("description") or "")[:2000]},
        "url": target,
    }
    photo_name = str(row.get("photo") or "")
    if photo_name and public_base and safe_upload_path("sync", photo_name):
        payload["chrome_web_image"] = f"{public_base}/upload/sync/{urllib.parse.quote(photo_name)}"
    request = urllib.request.Request(
        "https://api.onesignal.com/notifications",
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json", "Authorization": "key " + rest_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read(1024 * 1024))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        raise HTTPException(status_code=502, detail="OneSignal không chấp nhận thông báo; kiểm tra app ID, REST API key và nội dung") from exc
    notification_id = result.get("id") if isinstance(result, dict) else None
    if not notification_id:
        raise HTTPException(status_code=502, detail="OneSignal không xác nhận đã nhận thông báo")
    return {"success": True, "notification_id": str(notification_id)}


MEDIA_BUCKETS = frozenset({"product", "color", "news", "photo", "gallery", "tags", "static", "seopage", "user", "sync", "file", "excel", "social"})
MEDIA_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".rar", ".zip", ".mp4", ".webm", ".mov"
}
MEDIA_BUCKET_EXTENSIONS = {
    "product": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "color": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "news": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "photo": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "gallery": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "tags": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "static": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "seopage": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "user": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "sync": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
    "social": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".webm", ".mov"},
    "file": {
        ".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".rar", ".zip", ".mp4", ".webm", ".mov"
    },
    "excel": {".xlsx"},
}
MAX_MEDIA_BYTES = 25 * 1024 * 1024


def _detect_raster_image_suffix(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp"
    return None


def validate_media_bytes(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".jfif", ".jpe"}:
        suffix = ".jpg"
    if suffix not in MEDIA_EXTENSIONS or not content:
        raise HTTPException(status_code=415, detail="Định dạng hoặc nội dung tệp không được hỗ trợ")
    valid = False
    if suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        detected = _detect_raster_image_suffix(content)
        if detected is not None:
            valid = True
            if not (suffix == ".jpeg" and detected == ".jpg"):
                suffix = detected
    elif suffix == ".pdf":
        valid = content.startswith(b"%PDF-")
    elif suffix == ".mp4":
        valid = len(content) > 12 and content[4:8] == b"ftyp"
    elif suffix in {".doc", ".xls", ".ppt"}:
        # Legacy Office documents use the OLE Compound File container.
        valid = content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    elif suffix == ".webm":
        # WebM is an EBML container whose DocType element is `webm`.
        valid = content.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in content[:4096]
    elif suffix == ".mov":
        # QuickTime files use the ISO Base Media File Format with a `qt  ` brand.
        valid = (
            len(content) >= 16
            and content[4:8] == b"ftyp"
            and b"qt  " in content[8:64]
        )
    elif suffix == ".rar":
        valid = content.startswith((b"Rar!\x1a\x07\x00", b"Rar!\x1a\x07\x01\x00"))
    elif suffix == ".zip":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                members = archive.infolist()
            valid = len(members) <= 2000 and sum(member.file_size for member in members) <= 100 * 1024 * 1024
        except (zipfile.BadZipFile, OSError):
            valid = False
    elif suffix in {".docx", ".xlsx", ".pptx"}:
        expected = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml"}[suffix]
        try:
            validate_office_archive(content, expected)
            valid = True
        except (zipfile.BadZipFile, OSError, HTTPException):
            valid = False
    if valid and suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        with image_process_guard(semaphore=_active_image_semaphore()):
            try:
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = 20_000_000
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(io.BytesIO(content)) as image:
                        image.verify()
            except HTTPException:
                raise
            except ImportError as exc:
                raise HTTPException(status_code=503, detail="Thiếu gói Pillow; cài requirements.txt") from exc
            except Exception as exc:
                raise HTTPException(status_code=415, detail="Ảnh tải lên bị lỗi hoặc vượt giới hạn điểm ảnh") from exc
    if not valid:
        raise HTTPException(status_code=415, detail="Nội dung tệp không khớp định dạng")
    return suffix


class VideoUploadStart(BaseModel):
    extension: str
    size: int
    sha256: str


@app.post("/api/media/video-multipart", status_code=201)
async def start_video_multipart(payload: VideoUploadStart, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    import video_multipart
    return await run_in_threadpool(video_multipart.start, UPLOAD_ROOT, int(user["id"]), payload.extension, payload.size, payload.sha256)


@app.get("/api/media/video-multipart/{session_id}")
async def video_multipart_status(session_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    import video_multipart
    return await run_in_threadpool(video_multipart.status, UPLOAD_ROOT, int(user["id"]), session_id)


@app.put("/api/media/video-multipart/{session_id}/parts/{part_number}")
async def video_multipart_part(session_id: str, part_number: int, request: Request, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    import video_multipart
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/octet-stream":
        raise HTTPException(415, detail="Phần video phải là application/octet-stream")
    content = await request.body()
    if len(content) > video_multipart.PART_SIZE:
        raise HTTPException(413, detail="Phần video vượt giới hạn 6 MiB")
    return await run_in_threadpool(video_multipart.put_part, UPLOAD_ROOT, int(user["id"]), session_id, part_number, content)


@app.post("/api/media/video-multipart/{session_id}/complete")
async def complete_video_multipart(session_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    import video_multipart
    return await run_in_threadpool(video_multipart.finish, UPLOAD_ROOT, int(user["id"]), session_id)


@app.delete("/api/media/video-multipart/{session_id}")
async def cancel_video_multipart(session_id: str, user: dict[str, Any] = Depends(get_current_user)) -> dict[str, bool]:
    import video_multipart
    return await run_in_threadpool(video_multipart.cancel, UPLOAD_ROOT, int(user["id"]), session_id)


def _sign_social_video_preview(filename: str, exp: int) -> str:
    secret = env("JWT_SECRET")
    msg = f"social_video_preview:{filename}:{exp}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


@app.get("/api/media/video-preview-url/{filename}")
def get_social_video_preview_url(
    filename: str,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    clean_name = filename.strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,120}", clean_name) or Path(clean_name).suffix.lower() not in {".mp4", ".mov", ".webm"}:
        raise HTTPException(status_code=400, detail="Tên tệp video không hợp lệ")
    resolved = safe_upload_path("social", clean_name)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp video")
    exp = int(time.time()) + 900
    sig = _sign_social_video_preview(clean_name, exp)
    return {"stream_url": f"/api/media/social-video/{clean_name}?exp={exp}&sig={sig}", "expires_at": exp}


@app.get("/api/media/social-video/{filename}")
def stream_admin_social_video_preview(
    filename: str,
    request: Request,
    exp: int = Query(...),
    sig: str = Query(..., min_length=32, max_length=128),
) -> Response:
    clean_name = filename.strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,120}", clean_name):
        raise HTTPException(status_code=400, detail="Tên tệp video không hợp lệ")
    suffix = Path(clean_name).suffix.lower()
    mime_map = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
    if suffix not in mime_map:
        raise HTTPException(status_code=400, detail="Định dạng video không hợp lệ")
    if exp < int(time.time()):
        raise HTTPException(status_code=403, detail="Liên kết xem trước video đã hết hạn")
    expected_sig = _sign_social_video_preview(clean_name, exp)
    if not hmac.compare_digest(expected_sig, sig):
        raise HTTPException(status_code=403, detail="Chữ ký xem trước video không hợp lệ")
    resolved = safe_upload_path("social", clean_name)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp video")
    st = lstat_regular_file(resolved, not_found_detail="Không tìm thấy tệp video")
    total_size = int(st.st_size)
    if total_size <= 0:
        raise HTTPException(status_code=404, detail="Tệp video rỗng")

    range_header = (request.headers.get("range") or "").strip()
    start = 0
    end = total_size - 1
    status_code = 200
    headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if range_header.startswith("bytes="):
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
        if m:
            g1, g2 = m.group(1), m.group(2)
            if g1 and g2:
                start, end = int(g1), min(total_size - 1, int(g2))
            elif g1:
                start, end = int(g1), total_size - 1
            elif g2:
                suffix_len = int(g2)
                start = max(0, total_size - suffix_len)
                end = total_size - 1
            if start > end or start >= total_size:
                return Response(status_code=416, headers={"Content-Range": f"bytes */{total_size}"})
            status_code = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{total_size}"

    content_len = end - start + 1
    headers["Content-Length"] = str(content_len)

    def _iter_chunks():
        remaining = content_len
        with resolved.open("rb") as fp:
            fp.seek(start)
            while remaining > 0:
                chunk = fp.read(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    from fastapi.responses import StreamingResponse
    return StreamingResponse(_iter_chunks(), status_code=status_code, media_type=mime_map[suffix], headers=headers)


@app.post("/api/media/upload", status_code=201)
async def upload_media(
    bucket: str = Form(..., min_length=1, max_length=20),
    file: UploadFile = File(...),
    platform: str = Form("", max_length=40),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if bucket not in MEDIA_BUCKETS:
        raise HTTPException(status_code=400, detail="Thư mục upload không được phép")
    upload_buffer = bytearray()
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        if len(upload_buffer) + len(chunk) > MAX_MEDIA_BYTES:
            upload_buffer.clear()
            raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 25 MB")
        upload_buffer.extend(chunk)
    raw_content = bytes(upload_buffer)
    upload_buffer.clear()
    raw_filename = file.filename or "upload"
    clean_platform = platform.strip().lower()

    def _store_media_sync() -> dict[str, Any]:
        content = raw_content
        suffix = validate_media_bytes(raw_filename, content)
        if suffix not in MEDIA_BUCKET_EXTENSIONS[bucket]:
            raise HTTPException(status_code=415, detail="Loại tệp không được phép trong thư mục này")
        reshaped_16x9 = False
        if bucket == "social" and clean_platform == "zalo_oa" and suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
            with image_process_guard(semaphore=_active_image_semaphore()):
                try:
                    reshaped_bytes, was_reshaped, _w, _h = ensure_16x9_image_bytes(content)
                except HTTPException:
                    raise
                except Exception as exc:
                    raise HTTPException(status_code=415, detail="Không xử lý được ảnh 16:9 cho Zalo OA") from exc
            if was_reshaped:
                content = reshaped_bytes
                suffix = ".jpg"
                reshaped_16x9 = True

        bucket_path = UPLOAD_ROOT / bucket
        if bucket_path.is_symlink():
            raise HTTPException(status_code=400, detail="Thư mục upload không được là symbolic link")
        target_dir = bucket_path.resolve()
        upload_root = UPLOAD_ROOT.resolve()
        if not target_dir.is_relative_to(upload_root):
            raise HTTPException(status_code=400, detail="Đường dẫn upload không hợp lệ")
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = secrets.token_hex(16) + suffix
        target = target_dir / safe_name
        atomic_write_file(target, content)
        storage = "local"
        public_url = ""
        if bucket == "social" and suffix not in {".mp4", ".mov", ".webm"}:
            mime_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
            try:
                mirrored = upload_media_to_r2(bucket, safe_name, content, mime_type)
            except R2StorageConfigurationError as exc:
                target.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=503,
                    detail="Cấu hình R2 chưa đầy đủ hoặc chưa hợp lệ. Kiểm tra Endpoint, bucket, khóa truy cập và domain media công khai.",
                ) from exc
            except R2StorageUploadError as exc:
                target.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=502,
                    detail="Sota không tải được tệp lên R2. Kiểm tra quyền Object Read & Write, bucket và kết nối R2.",
                ) from exc
            if mirrored:
                storage = "r2"
                r2_config = get_r2_storage_config()
                if r2_config is not None:
                    public_url = build_r2_public_media_url(bucket, safe_name, r2_config)
        return {
            "bucket": bucket,
            "filename": safe_name,
            "path": f"upload/{bucket}/{safe_name}",
            "size": len(content),
            "storage": storage,
            "public_url": public_url,
            "reshaped_16x9": reshaped_16x9,
        }

    return await run_in_heavy_pool(
        HEAVY_IO_SEMAPHORE,
        15.0,
        "Máy chủ đang xử lý nhiều tệp tải lên cùng lúc, vui lòng thử lại",
        _store_media_sync,
    )


@app.get("/api/media")
def list_media(
    bucket: str = Query(..., min_length=1, max_length=20),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if bucket not in MEDIA_BUCKETS:
        raise HTTPException(status_code=400, detail="Thư mục media không được phép")
    bucket_path = UPLOAD_ROOT / bucket
    if bucket_path.is_symlink():
        raise HTTPException(status_code=400, detail="Thư mục media không hợp lệ")
    target_dir = bucket_path.resolve()
    if not target_dir.is_relative_to(UPLOAD_ROOT.resolve()) or not target_dir.is_dir():
        return {"items": [], "page": page, "page_size": page_size, "total": 0}
    files = sorted(
        (p for p in target_dir.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in MEDIA_EXTENSIONS),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    start = (page - 1) * page_size
    items = [
        {"filename": p.name, "size": p.stat().st_size, "modified": int(p.stat().st_mtime)}
        for p in files[start : start + page_size]
    ]
    return {"items": items, "page": page, "page_size": page_size, "total": len(files)}


SOCIAL_INTERNAL_NON_MEDIA_RESOURCES = frozenset({
    "city",
    "counter",
    "danhgia",
    "district",
    "lang",
    "order",
    "order_detail",
    "social_accounts",
    "social_jobs",
    "social_oauth_states",
    "social_share_packages",
    "social_audit_logs",
    "status",
    "street",
    "user_limit",
    "user_log",
    "user_online",
    "wards",
})


def media_is_referenced(filename: str) -> bool:
    escaped_like = "%" + filename.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    with connection() as conn, conn.cursor() as cur:
        for resource in sorted(TABLES - DISABLED_RESOURCES):
            if resource in SOCIAL_INTERNAL_NON_MEDIA_RESOURCES:
                continue
            table = table_name(resource)
            try:
                if resource == "social_posts":
                    cur.execute(
                        f"SELECT 1 FROM `{table}` WHERE `deleted_at` IS NULL AND `media_json` LIKE %s ESCAPE '\\\\' LIMIT 1",
                        (escaped_like,),
                    )
                    if cur.fetchone():
                        return True
                    continue
                if resource == "social_post_targets":
                    posts_table = table_name("social_posts")
                    cur.execute(
                        f"SELECT 1 FROM `{table}` t "
                        f"INNER JOIN `{posts_table}` p ON p.`id` = t.`post_id` "
                        f"WHERE p.`deleted_at` IS NULL AND t.`state` != 'deleted' "
                        f"AND t.`platform_payload_json` LIKE %s ESCAPE '\\\\' LIMIT 1",
                        (escaped_like,),
                    )
                    if cur.fetchone():
                        return True
                    continue
                columns, primary = table_columns(conn, table)
                exact_columns: list[str] = []
                embedded_columns: list[str] = []
                for column in columns:
                    if not IDENTIFIER.fullmatch(column):
                        continue
                    lower_col = column.lower()
                    if column == primary or lower_col.startswith("id_") or lower_col.endswith("_id"):
                        continue
                    if re.search(r"photo|image|banner|logo|icon|avatar|taptin|file", column, re.IGNORECASE):
                        exact_columns.append(column)
                    elif lower_col.startswith(("noidung", "mota", "motangan")) or lower_col == "options":
                        embedded_columns.append(column)
                for column in exact_columns:
                    cur.execute(f"SELECT 1 FROM `{table}` WHERE `{column}`=%s LIMIT 1", (filename,))
                    if cur.fetchone():
                        return True
                for column in embedded_columns:
                    cur.execute(f"SELECT 1 FROM `{table}` WHERE `{column}` LIKE %s ESCAPE '\\\\' LIMIT 1", (escaped_like,))
                    if cur.fetchone():
                        return True
            except pymysql.MySQLError as exc:
                if exc.args and exc.args[0] == 1146:
                    continue
                raise
    return False


@app.delete("/api/media/{bucket}/{filename}")
def delete_media(
    bucket: str,
    filename: str,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    if bucket not in MEDIA_BUCKETS:
        raise HTTPException(status_code=400, detail="Đường dẫn media không hợp lệ")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}\.[a-z0-9]{2,5}", filename):
        raise HTTPException(status_code=400, detail="Tên tệp không hợp lệ")
    bucket_path = UPLOAD_ROOT / bucket
    if bucket_path.is_symlink():
        raise HTTPException(status_code=400, detail="Thư mục media không hợp lệ")
    candidate = bucket_path / filename
    target = candidate.resolve()
    if candidate.is_symlink() or not target.is_relative_to(UPLOAD_ROOT.resolve()) or not target.is_file():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp")
    if media_is_referenced(filename):
        raise HTTPException(status_code=409, detail="Tệp đang được dữ liệu Sota sử dụng")
    target.unlink()
    return {"success": True}


class WatermarkConfigPayload(BaseModel):
    type: str = Field(min_length=1, max_length=100)
    options: dict[str, Any] = Field(max_length=40)
    photo_filename: str | None = Field(default=None, max_length=200)


class WatermarkPreviewPayload(BaseModel):
    source_bucket: str = Field(min_length=1, max_length=20)
    source_filename: str = Field(min_length=1, max_length=200)
    type: str = Field(min_length=1, max_length=100)
    watermark_filename: str | None = Field(default=None, max_length=200)
    options: dict[str, Any] = Field(default_factory=dict, max_length=40)


def load_watermark_config(type_value: str) -> tuple[dict[str, Any], str | None]:
    with connection() as conn, conn.cursor() as cur:
        table = table_name("photo")
        cur.execute(f"SELECT options,photo FROM `{table}` WHERE act='photo_static' AND type=%s LIMIT 1", (type_value,))
        row = cur.fetchone()
    if not row:
        return {}, None
    try:
        options = json.loads(row.get("options") or "{}")
    except (json.JSONDecodeError, TypeError):
        options = {}
    return options if isinstance(options, dict) else {}, str(row["photo"]) if row.get("photo") else None


ALLOWED_WATERMARK_TYPES = frozenset({"watermark", "watermark-news"})


@app.put("/api/media/watermark/config")
def save_watermark_config(
    payload: WatermarkConfigPayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if payload.type not in ALLOWED_WATERMARK_TYPES:
        raise HTTPException(status_code=422, detail="Loại cấu hình watermark không hợp lệ")
    options = dict(payload.options)
    current, current_photo = load_watermark_config(payload.type)
    watermark = options.get("watermark", {})
    if not isinstance(watermark, dict):
        raise HTTPException(status_code=400, detail="options.watermark phải là object")
    try:
        position = int(watermark.get("position", 1))
        opacity = float(watermark.get("opacity", 70))
        per = float(watermark.get("per", 2))
        small_per = float(watermark.get("small_per", 3))
        max_width = int(watermark.get("max", 600))
        min_width = int(watermark.get("min", 100))
        if not (math.isfinite(opacity) and math.isfinite(per) and math.isfinite(small_per)):
            raise ValueError("non-finite watermark options")
    except (TypeError, ValueError, OverflowError):
        raise HTTPException(status_code=400, detail="Thông số watermark không hợp lệ")
    if not 1 <= position <= 9 or not 0 <= opacity <= 100 or not 1 <= per <= 20 or not 1 <= small_per <= 20 or not 1 <= min_width <= max_width <= 5000:
        raise HTTPException(status_code=400, detail="Thông số watermark nằm ngoài giới hạn")
    watermark.update({"position": position, "opacity": opacity, "per": per, "small_per": small_per, "max": max_width, "min": min_width})
    options["watermark"] = watermark
    photo_name = payload.photo_filename or current_photo
    if photo_name and safe_upload_path("photo", photo_name) is None:
        raise HTTPException(status_code=400, detail="Ảnh watermark phải được tải lên thư mục photo")
    table = table_name("photo")
    with connection() as conn, conn.cursor() as cur:
        columns, primary = table_columns(conn, table)
        data: dict[str, Any] = {"options": json.dumps(options, ensure_ascii=False)}
        if photo_name and "photo" in columns:
            data["photo"] = photo_name
        cur.execute(f"SELECT `{primary}` FROM `{table}` WHERE act='photo_static' AND type=%s LIMIT 1", (payload.type,))
        existing = cur.fetchone()
        if existing:
            write_update(cur, table, primary, int(existing[primary]), data)
        else:
            if not {"act", "type"}.issubset(columns):
                raise HTTPException(status_code=409, detail="Bảng photo thiếu trường act/type")
            data.update({"act": "photo_static", "type": payload.type})
            if "ngaytao" in columns:
                data["ngaytao"] = int(time.time())
            keys = list(data)
            cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [data[key] for key in keys])
        conn.commit()
    clear_watermark_resolve_cache()
    if current_photo and photo_name and photo_name != current_photo:
        remove_unreferenced_uploads([("photo", current_photo)])
    return {"success": True, "photo_filename": photo_name, "options": options}


def watermark_preview_bytes(source: bytes, watermark: bytes, options: dict[str, Any]) -> bytes:
    with image_process_guard(semaphore=_active_image_semaphore()):
        try:
            from PIL import Image, ImageOps
        except ImportError as exc:
            raise HTTPException(status_code=503, detail="Thiếu gói Pillow; cài requirements.txt") from exc
        try:
            Image.MAX_IMAGE_PIXELS = 20_000_000
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(source)) as source_image, Image.open(io.BytesIO(watermark)) as watermark_image:
                    canvas = ImageOps.exif_transpose(source_image).convert("RGBA")
                    overlay = ImageOps.exif_transpose(watermark_image).convert("RGBA")
                config = options.get("watermark", options)
                width, height = canvas.size
                try:
                    raw_opacity = float(config.get("opacity", 70))
                    per = float(config.get("small_per" if min(width, height) <= 300 else "per", 2))
                    if not (math.isfinite(raw_opacity) and math.isfinite(per)):
                        raise ValueError("non-finite watermark options")
                    opacity = min(100.0, max(0.0, raw_opacity))
                    max_size = max(1, int(config.get("max", 600)))
                    min_size = max(1, int(config.get("min", 100)))
                    position = int(config.get("position", 1))
                except (TypeError, ValueError, OverflowError):
                    raise HTTPException(status_code=400, detail="Thông số watermark không hợp lệ")
                target_long = min(max_size, max(min_size, round(max(width, height) / max(per, 1))))
                ratio = min(target_long / max(overlay.size), 1.0)
                overlay = overlay.resize((max(1, round(overlay.width * ratio)), max(1, round(overlay.height * ratio))), Image.Resampling.LANCZOS)
                alpha = overlay.getchannel("A").point(lambda value: round(value * opacity / 100))
                overlay.putalpha(alpha)
                margin = 5
                positions = {
                    1: (margin, margin),
                    2: ((width - overlay.width) // 2, margin),
                    3: (width - overlay.width - margin, margin),
                    4: (width - overlay.width - margin, (height - overlay.height) // 2),
                    5: (width - overlay.width - margin, height - overlay.height - margin),
                    6: ((width - overlay.width) // 2, height - overlay.height - margin),
                    7: (margin, height - overlay.height - margin),
                    8: (margin, (height - overlay.height) // 2),
                    9: ((width - overlay.width) // 2, (height - overlay.height) // 2),
                }
                canvas.alpha_composite(overlay, positions.get(position, positions[1]))
                canvas.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
                output = io.BytesIO()
                canvas.save(output, format="PNG", optimize=True)
                return output.getvalue()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=415, detail="Không đọc được ảnh watermark hoặc ảnh nguồn") from exc


@app.post("/api/media/watermark/preview")
def preview_watermark(
    payload: WatermarkPreviewPayload,
    _: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    if payload.type not in ALLOWED_WATERMARK_TYPES:
        raise HTTPException(status_code=422, detail="Loại cấu hình watermark không hợp lệ")
    if payload.source_bucket not in MEDIA_BUCKETS - {"file", "excel"}:
        raise HTTPException(status_code=400, detail="Thư mục ảnh nguồn không hợp lệ")
    source_path = safe_upload_path(payload.source_bucket, payload.source_filename)
    if not source_path:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh nguồn")
    saved_options, saved_wm = load_watermark_config(payload.type)
    watermark_name = payload.watermark_filename or saved_wm
    if payload.options:
        raw_override = payload.options.get("watermark", payload.options)
        if isinstance(saved_options.get("watermark"), dict) and isinstance(raw_override, dict):
            merged_wm: Any = {**saved_options["watermark"], **raw_override}
        else:
            merged_wm = raw_override
        options = {**saved_options, **payload.options, "watermark": merged_wm} if isinstance(merged_wm, dict) else payload.options
    else:
        options = saved_options
    watermark_path = safe_upload_path("photo", watermark_name) if watermark_name else None
    if not watermark_path:
        raise HTTPException(status_code=404, detail="Chưa có ảnh watermark")
    content = watermark_preview_bytes(source_path.read_bytes(), watermark_path.read_bytes(), options)
    return StreamingResponse(io.BytesIO(content), media_type="image/png", headers={"Content-Disposition": 'inline; filename="watermark-preview.png"'})


def require_authenticated_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None,
) -> dict[str, Any]:
    override = request.app.dependency_overrides.get(get_current_user)
    if override is not None:
        params = inspect.signature(override).parameters
        kwargs: dict[str, Any] = {}
        if "request" in params:
            kwargs["request"] = request
        if "credentials" in params:
            kwargs["credentials"] = credentials
        return override(**kwargs)
    return get_current_user(request, credentials)


WATERMARK_RESOLVE_TTL_SECONDS = 10.0
_WATERMARK_RESOLVE_LOCK = Lock()
_WATERMARK_RESOLVE_CACHE: dict[str, tuple[float, tuple[str, Path | None, dict[str, Any]]]] = {}
_WATERMARK_RESOLVE_KEY_LOCKS: dict[str, tuple[Lock, int]] = {}


def clear_watermark_resolve_cache() -> None:
    with _WATERMARK_RESOLVE_LOCK:
        _WATERMARK_RESOLVE_CACHE.clear()


@contextmanager
def _watermark_resolve_singleflight(wm_db_type: str) -> Iterator[None]:
    with _WATERMARK_RESOLVE_LOCK:
        existing = _WATERMARK_RESOLVE_KEY_LOCKS.get(wm_db_type)
        if existing is None:
            key_lock = Lock()
            _WATERMARK_RESOLVE_KEY_LOCKS[wm_db_type] = (key_lock, 1)
        else:
            key_lock, refcount = existing
            _WATERMARK_RESOLVE_KEY_LOCKS[wm_db_type] = (key_lock, refcount + 1)
    key_lock.acquire()
    try:
        yield
    finally:
        with _WATERMARK_RESOLVE_LOCK:
            try:
                current = _WATERMARK_RESOLVE_KEY_LOCKS.get(wm_db_type)
                if current is not None and current[0] is key_lock:
                    _, refcount = current
                    if refcount <= 1:
                        _WATERMARK_RESOLVE_KEY_LOCKS.pop(wm_db_type, None)
                    else:
                        _WATERMARK_RESOLVE_KEY_LOCKS[wm_db_type] = (key_lock, refcount - 1)
            finally:
                key_lock.release()


def _query_active_watermark_for_thumb(wm_db_type: str) -> tuple[str, Path | None, dict[str, Any]]:
    with connection() as conn, conn.cursor() as cur:
        table = table_name("photo")
        columns, _ = table_columns(conn, table)
        if not {"type", "act"}.issubset(columns) or "photo" not in columns:
            return f"inactive:{wm_db_type}", None, {}
        select_cols = [col for col in ("photo", "options", "hienthi") if col in columns]
        cur.execute(
            f"SELECT {','.join(f'`{col}`' for col in select_cols)} FROM `{table}` "
            f"WHERE act='photo_static' AND type=%s LIMIT 1",
            (wm_db_type,),
        )
        row = cur.fetchone()
    if not row:
        return f"inactive:{wm_db_type}", None, {}
    if "hienthi" in columns and "hienthi" in row and int(row.get("hienthi") or 0) <= 0:
        return f"inactive:{wm_db_type}", None, {}
    photo_name = str(row.get("photo") or "").strip()
    if not photo_name or safe_upload_path("photo", photo_name) is None:
        return f"inactive:{wm_db_type}", None, {}
    wm_candidate = UPLOAD_ROOT / "photo" / photo_name
    try:
        wm_stat = lstat_regular_file(wm_candidate)
    except HTTPException:
        return f"inactive:{wm_db_type}", None, {}

    parsed_options = parse_stored_static_photo_options(row.get("options"))
    canonical_options = json.dumps(parsed_options, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    fingerprint = f"active:{wm_db_type}:{photo_name}:{wm_stat.st_mtime_ns}:{wm_stat.st_size}:{canonical_options}"
    return fingerprint, wm_candidate, parsed_options


def resolve_active_watermark_for_thumb(wm_db_type: str) -> tuple[str, Path | None, dict[str, Any]]:
    now = time.monotonic()
    with _WATERMARK_RESOLVE_LOCK:
        cached = _WATERMARK_RESOLVE_CACHE.get(wm_db_type)
        if cached is not None and now < cached[0]:
            fp, wm_path, opts = cached[1]
            return fp, wm_path, copy.deepcopy(opts)

    with _watermark_resolve_singleflight(wm_db_type):
        now = time.monotonic()
        with _WATERMARK_RESOLVE_LOCK:
            cached = _WATERMARK_RESOLVE_CACHE.get(wm_db_type)
            if cached is not None and now < cached[0]:
                fp, wm_path, opts = cached[1]
                return fp, wm_path, copy.deepcopy(opts)

        resolved = _query_active_watermark_for_thumb(wm_db_type)
        expires_at = time.monotonic() + WATERMARK_RESOLVE_TTL_SECONDS
        with _WATERMARK_RESOLVE_LOCK:
            if len(_WATERMARK_RESOLVE_CACHE) > 64:
                _WATERMARK_RESOLVE_CACHE.clear()
            _WATERMARK_RESOLVE_CACHE[wm_db_type] = (
                expires_at,
                (resolved[0], resolved[1], copy.deepcopy(resolved[2])),
            )
        return resolved


@app.get("/api/media/thumb/{spec}/{bucket}/{filename:path}")
def get_media_thumbnail(
    spec: str,
    bucket: str,
    filename: str,
    request: Request,
    watermark: str | None = Query(None, max_length=30),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Response:
    width, height, zoom = parse_thumb_spec(spec)
    if bucket not in ALL_THUMB_BUCKETS:
        raise HTTPException(status_code=400, detail="Thư mục ảnh thumbnail không được hỗ trợ")
    is_private = bucket in PRIVATE_THUMB_BUCKETS
    if is_private:
        require_authenticated_user(request, credentials)

    wm_db_type = parse_watermark_query(watermark)

    if (
        not filename
        or filename in {".", ".."}
        or "/" in filename
        or "\\" in filename
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in filename)
    ):
        raise HTTPException(status_code=400, detail="Tên tệp ảnh không hợp lệ")

    source_suffix = Path(filename).suffix.lower()
    if source_suffix not in THUMB_IMAGE_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Định dạng tệp không hỗ trợ tạo thumbnail")

    if safe_upload_path(bucket, filename) is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh nguồn")
    source_candidate = UPLOAD_ROOT / bucket / filename
    src_stat = lstat_regular_file(source_candidate)

    if wm_db_type is not None:
        wm_fingerprint, wm_path, wm_options = resolve_active_watermark_for_thumb(wm_db_type)
    else:
        wm_fingerprint, wm_path, wm_options = "none", None, {}

    out_ext, _, media_type = THUMB_OUTPUT_FORMATS[source_suffix]
    cache_key = build_thumb_cache_key(
        bucket=bucket,
        filename=filename,
        src_mtime_ns=src_stat.st_mtime_ns,
        src_size=src_stat.st_size,
        width=width,
        height=height,
        zoom=zoom,
        out_ext=out_ext,
        watermark_fingerprint=wm_fingerprint,
    )

    headers: dict[str, str] = {
        "ETag": f'"{cache_key}"',
        "Cache-Control": "private, no-store" if is_private else "public, max-age=3600",
    }
    if not is_private:
        headers["Cross-Origin-Resource-Policy"] = "cross-origin"

    inm_header = request.headers.get("if-none-match")
    thumbs_dir = resolve_thumb_cache_dir(resolve_cache_dir())
    cache_path = thumbs_dir / f"{cache_key}{out_ext}"

    if if_none_match_matches(inm_header, cache_key):
        if (inm_header or "").strip() != "*" or (not cache_path.is_symlink() and cache_path.is_file()):
            return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)

    thumb_bytes = read_cached_thumb_bytes(cache_path)
    if thumb_bytes is None:
        with thumb_singleflight_lock(cache_key):
            thumb_bytes = read_cached_thumb_bytes(cache_path)
            if thumb_bytes is None:
                source_bytes = read_regular_file_nofollow(source_candidate)
                watermark_bytes = (
                    read_regular_file_nofollow(wm_path, not_found_detail="Không tìm thấy ảnh watermark")
                    if wm_path is not None
                    else None
                )
                thumb_bytes = render_thumbnail_bytes(
                    source_bytes=source_bytes,
                    source_suffix=source_suffix,
                    width=width,
                    height=height,
                    zoom=zoom,
                    watermark_bytes=watermark_bytes,
                    watermark_options=wm_options,
                    semaphore=_active_image_semaphore(),
                )
                write_cached_thumb_bytes(cache_path, thumb_bytes)
        if if_none_match_matches(inm_header, cache_key):
            return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)

    return Response(content=thumb_bytes, media_type=media_type, headers=headers)


def xlsx_bytes(headers: list[str], rows: Iterator[list[Any]], title: str = "Data") -> bytes:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Thiếu gói openpyxl; cài requirements.txt") from exc
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(title=title[:31] or "Data")
    sheet.append(headers)
    for values in rows:
        safe_values = []
        for value in values:
            if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
                safe_values.append("'" + value)
            else:
                safe_values.append(json_safe(value))
        sheet.append(safe_values)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def validate_xlsx_archive(content: bytes) -> None:
    validate_office_archive(content, "xl/workbook.xml")


def load_product_import_rows(content: bytes, suffix: str) -> tuple[Any, Iterator[tuple[Any, ...]]]:
    if suffix == ".xlsx":
        validate_xlsx_archive(content)
        try:
            from openpyxl import load_workbook
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except ImportError as exc:
            raise HTTPException(status_code=503, detail="Thiếu gói openpyxl; cài requirements.txt") from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Không đọc được tệp Excel") from exc
        return workbook, workbook.active.iter_rows(values_only=True)
    if suffix == ".xls":
        try:
            import xlrd
        except ImportError as exc:
            raise HTTPException(status_code=503, detail="Thiếu gói xlrd; cài requirements.txt") from exc
        try:
            workbook = xlrd.open_workbook(file_contents=content, on_demand=True)
            sheet = workbook.sheet_by_index(0)
            if sheet.nrows > 10002 or sheet.ncols > 256:
                workbook.release_resources()
                raise HTTPException(status_code=413, detail="Tệp Excel vượt giới hạn số hàng hoặc cột")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Không đọc được tệp Excel") from exc
        rows = (
            tuple(sheet.cell_value(row_index, column_index) for column_index in range(sheet.ncols))
            for row_index in range(sheet.nrows)
        )
        return workbook, rows
    raise HTTPException(status_code=415, detail="Chỉ nhận tệp .xls hoặc .xlsx")


def close_import_workbook(workbook: Any) -> None:
    close = getattr(workbook, "close", None)
    if callable(close):
        close()
        return
    release = getattr(workbook, "release_resources", None)
    if callable(release):
        release()


def validate_office_archive(content: bytes, expected: str | None = None) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if not members or len(members) > 2000:
                raise HTTPException(status_code=413, detail="Tệp Excel có quá nhiều thành phần")
            total_size = 0
            for member in members:
                normalized = Path(member.filename)
                if normalized.is_absolute() or ".." in normalized.parts:
                    raise HTTPException(status_code=400, detail="Tệp Excel chứa đường dẫn không hợp lệ")
                total_size += member.file_size
                if member.file_size > 50 * 1024 * 1024 or (member.compress_size and member.file_size / member.compress_size > 200):
                    raise HTTPException(status_code=413, detail="Tệp Excel có tỉ lệ nén không an toàn")
            if total_size > 100 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Tệp Excel sau giải nén vượt 100 MB")
            if expected and expected not in archive.namelist():
                raise HTTPException(status_code=415, detail="Tệp không đúng định dạng Office yêu cầu")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=415, detail="Tệp Excel không hợp lệ") from exc


def title_slug(value: str) -> str:
    value = value.strip().lower().replace("đ", "d")
    value = unicodedata.normalize("NFD", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")[:255]


@app.get("/api/exports/table/{resource}.xlsx")
def export_xlsx(
    resource: str,
    filters: str | None = Query(None, max_length=4000),
    _: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    resource = generic_resource_name(resource)
    require_configured_resource("SOTA_GENERIC_EXPORT_RESOURCES", resource)
    table = table_name(resource)
    resource = resource.removeprefix("table_")
    try:
        filter_values = json.loads(filters) if filters else {}
        if not isinstance(filter_values, dict):
            raise ValueError
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="filters phải là object JSON")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        unknown = set(filter_values) - set(columns)
        if unknown:
            raise HTTPException(status_code=400, detail="Bộ lọc có trường không hợp lệ")
        export_clauses: list[str] = []
        export_params: list[Any] = []
        for key, value in filter_values.items():
            if value is None:
                export_clauses.append(f"`{key}` IS NULL")
            elif isinstance(value, (dict, list)) or (isinstance(value, float) and not math.isfinite(value)):
                raise HTTPException(status_code=400, detail=f"Giá trị bộ lọc không hợp lệ: {key}")
            else:
                export_clauses.append(f"`{key}`=%s")
                export_params.append(value)
        where = " WHERE " + " AND ".join(export_clauses) if export_clauses else ""
        cur.execute(f"SELECT `{columns[0]}` FROM `{table}`{where} LIMIT 50001", export_params)
        first = cur.fetchall()
        if len(first) > 50000:
            raise HTTPException(status_code=413, detail="Tệp xuất vượt 50.000 dòng; hãy dùng bộ lọc")
        cur.execute(f"SELECT {','.join(f'`{column}`' for column in columns)} FROM `{table}`{where}", export_params)
        rows = cur.fetchall()
    content = xlsx_bytes(columns, ([row[column] for column in columns] for row in rows), resource)
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="sota_{resource}.xlsx"'},
    )


@app.get("/api/exports/orders.xlsx")
def export_orders_xlsx(
    status: int | None = Query(None, ge=0),
    payment: int | None = Query(None, ge=0),
    city: int | None = Query(None, ge=0),
    district: int | None = Query(None, ge=0),
    wards: int | None = Query(None, ge=0),
    date_from: int | None = Query(None, ge=0),
    date_to: int | None = Query(None, ge=0),
    price_from: float | None = Query(None, ge=0, allow_inf_nan=False),
    price_to: float | None = Query(None, ge=0, allow_inf_nan=False),
    keyword: str | None = Query(None, max_length=200),
    ids: str | None = Query(None, max_length=2000),
    _: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    selected_ids: list[int] = []
    if ids is not None and ids.strip() != "":
        raw_parts = [part.strip() for part in ids.split(",")]
        if any(not re.fullmatch(r"[1-9][0-9]*", part) for part in raw_parts) or len(raw_parts) > 500:
            raise HTTPException(status_code=400, detail="Danh sách mã đơn hàng không hợp lệ")
        selected_ids = list(dict.fromkeys(int(part) for part in raw_parts))

    table = table_name("order")
    clauses: list[str] = ["id<>0"]
    params: list[Any] = []
    if selected_ids:
        placeholders = ",".join(["%s"] * len(selected_ids))
        clauses.append(f"`id` IN ({placeholders})")
        params.extend(selected_ids)
    if status is not None:
        clauses.append("`tinhtrang`=%s")
        params.append(status)
    for field, value in (("httt", payment), ("city", city), ("district", district), ("wards", wards)):
        if value:
            clauses.append(f"`{field}`=%s")
            params.append(value)
    if date_from is not None:
        clauses.append("ngaytao>=%s")
        params.append(date_from)
    if date_to is not None:
        clauses.append("ngaytao<=%s")
        params.append(date_to)
    if price_from is not None:
        clauses.append("tonggia>=%s")
        params.append(price_from)
    if price_to is not None:
        clauses.append("tonggia<=%s")
        params.append(price_to)
    if keyword:
        clauses.append("(hoten LIKE %s OR email LIKE %s OR dienthoai LIKE %s OR madonhang LIKE %s)")
        params.extend([f"%{keyword}%"] * 4)
    where = " AND ".join(clauses)

    status_map: dict[int, str] = {
        1: "Mới đặt",
        2: "Đã xác nhận",
        3: "Đang giao hàng",
        4: "Đã giao",
        5: "Đã hủy",
    }
    with connection() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS n FROM `{table}` WHERE {where}", params)
        if int((cur.fetchone() or {}).get("n") or 0) > 50000:
            raise HTTPException(status_code=413, detail="Tệp xuất vượt 50.000 đơn hàng; hãy dùng bộ lọc")
        cur.execute(f"SELECT * FROM `{table}` WHERE {where} ORDER BY ngaytao DESC", params)
        rows = cur.fetchall()
        try:
            status_table = table_name("status")
            cur.execute(f"SELECT * FROM `{status_table}`")
            for srow in cur.fetchall() or []:
                if srow and srow.get("id") is not None:
                    label = str(srow.get("trangthai") or srow.get("tenvi") or "").strip()
                    if label:
                        status_map[int(srow["id"])] = label
        except (pymysql.MySQLError, ValueError, TypeError):
            pass

    headers = [
        "STT", "Mã đơn hàng", "Họ tên", "Điện thoại", "Email", "Địa chỉ",
        "Tạm tính", "Phí vận chuyển", "Tổng giá", "Tình trạng", "Ghi chú", "Ngày đặt",
    ]
    result_rows: list[list[Any]] = []
    for index, row in enumerate(rows, 1):
        created = row.get("ngaytao")
        created_text = datetime.fromtimestamp(int(created)).strftime("%d/%m/%Y %H:%M:%S") if created else ""
        try:
            status_val = int(row.get("tinhtrang") or 0)
        except (TypeError, ValueError):
            status_val = 0
        status_text = status_map.get(status_val, "Chưa xử lý" if status_val == 0 else str(status_val))
        note = row.get("ghichu") if row.get("ghichu") not in (None, "") else row.get("yeucaukhac", "")
        result_rows.append([
            index,
            row.get("madonhang", ""),
            row.get("hoten", ""),
            row.get("dienthoai", ""),
            row.get("email", ""),
            row.get("diachi", ""),
            row.get("tamtinh", 0),
            row.get("phiship", 0),
            row.get("tonggia", 0),
            status_text,
            note or "",
            created_text,
        ])
    content = xlsx_bytes(headers, iter(result_rows), "Orders")
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="orders.xlsx"'},
    )


@app.get("/api/exports/products.xlsx")
def export_products_xlsx(
    type: str = Query(..., min_length=1, max_length=100),
    id_list: int | None = Query(None, ge=1),
    id_cat: int | None = Query(None, ge=1),
    id_item: int | None = Query(None, ge=1),
    id_sub: int | None = Query(None, ge=1),
    id_brand: int | None = Query(None, ge=1),
    _: dict[str, Any] = Depends(get_current_user),
) -> StreamingResponse:
    if not env_bool("SOTA_PRODUCT_EXPORT_ENABLED"):
        raise HTTPException(status_code=404, detail="Xuất sản phẩm đang tắt trong cấu hình Sota")
    headers = ["STT", "Danh Mục Cấp 1", "Danh mục 2", "Mã sản phẩm", "Tên Sản phẩm", "Giá bán", "Giá mới", "Chiết khấu", "Mô tả", "Nội dung", "Hình đại diện"]
    fields = ["stt", "id_list", "id_cat", "masp", "tenvi", "gia", "giamoi", "giakm", "motavi", "noidungvi", "photo"]
    filters = {key: value for key, value in {"id_list": id_list, "id_cat": id_cat, "id_item": id_item, "id_sub": id_sub, "id_brand": id_brand}.items() if value is not None}
    table = table_name("product")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        selected = [field for field in fields if field in columns]
        where = ["type=%s"]
        params: list[Any] = [type]
        for key, value in filters.items():
            if key not in columns:
                raise HTTPException(status_code=400, detail=f"Bộ lọc {key} không được hỗ trợ")
            where.append(f"`{key}`=%s")
            params.append(value)
        cur.execute(f"SELECT COUNT(*) AS n FROM `{table}` WHERE " + " AND ".join(where), params)
        if int(cur.fetchone()["n"]) > 50000:
            raise HTTPException(status_code=413, detail="Tệp xuất vượt 50.000 sản phẩm; hãy lọc danh mục")
        cur.execute(f"SELECT {','.join(f'`{field}`' for field in selected)} FROM `{table}` WHERE " + " AND ".join(where) + " ORDER BY stt,id DESC", params)
        rows = cur.fetchall()
        category_names: dict[str, dict[int, str]] = {}
        for key, table_name_suffix in (("id_list", "product_list"), ("id_cat", "product_cat")):
            cat_table = table_name(table_name_suffix)
            cat_columns, cat_primary = table_columns(conn, cat_table)
            if "tenvi" not in cat_columns:
                continue
            cur.execute(f"SELECT `{cat_primary}`,tenvi FROM `{cat_table}`")
            category_names[key] = {int(row[cat_primary]): str(row["tenvi"] or "") for row in cur.fetchall()}
    result_rows: list[list[Any]] = []
    for row in rows:
        values = []
        for field in fields:
            value = row.get(field, "")
            if field in category_names and value:
                value = category_names[field].get(int(value), "")
            values.append(value)
        result_rows.append(values)
    content = xlsx_bytes(headers, iter(result_rows), "Products List")
    safe_type = title_slug(type) or "products"
    return StreamingResponse(io.BytesIO(content), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="products-{safe_type}.xlsx"'})


@app.post("/api/import/products.xlsx")
@app.post("/api/import/products")
async def import_products_xlsx(
    type: str = Query(..., min_length=1, max_length=100),
    dry_run: bool = Query(False),
    file: UploadFile = File(...),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not env_bool("SOTA_PRODUCT_IMPORT_ENABLED") and not dry_run:
        raise HTTPException(status_code=404, detail="Import sản phẩm đang tắt trong cấu hình Sota")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".xls", ".xlsx"}:
        raise HTTPException(status_code=415, detail="Chỉ nhận tệp .xls hoặc .xlsx")
    content = await file.read(15 * 1024 * 1024 + 1)
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 15 MB")

    def _run_import_products_sync() -> dict[str, Any]:
        workbook, iterator = load_product_import_rows(content, suffix)
        header = next(iterator, None)
        if not header or len(header) < 11:
            close_import_workbook(workbook)
            raise HTTPException(status_code=400, detail="Mẫu nhập sản phẩm cần đủ 11 cột theo mẫu Sota")
        categories: dict[str, dict[str, int]] = {}
        table = table_name("product")
        try:
            with connection() as conn, conn.cursor() as cur:
                product_columns, _ = table_columns(conn, table)
                for field, cat_suffix in (("id_list", "product_list"), ("id_cat", "product_cat")):
                    cat_table = table_name(cat_suffix)
                    cat_columns, cat_primary = table_columns(conn, cat_table)
                    slug_field = "tenkhongdauvi"
                    if not {slug_field, "type"}.issubset(cat_columns):
                        continue
                    cur.execute(f"SELECT `{cat_primary}`,tenvi,`{slug_field}` FROM `{cat_table}` WHERE type=%s", (type,))
                    mapping: dict[str, int] = {}
                    for row in cur.fetchall():
                        mapping[title_slug(str(row["tenvi"] or ""))] = int(row[cat_primary])
                        mapping[str(row[slug_field] or "")] = int(row[cat_primary])
                    categories[field] = mapping
                inserted = updated = image_skipped = count = 0
                now = int(time.time())
                for values in iterator:
                    if not values or all(value is None for value in values):
                        continue
                    count += 1
                    if count > 10000:
                        raise HTTPException(status_code=413, detail="Tệp import vượt 10.000 dòng")
                    values = list(values) + [None] * max(0, 11 - len(values))
                    code = str(values[3] or "").strip()[:200]
                    if not code:
                        continue
                    name = str(values[4] or "").strip()[:1000]
                    product_data: dict[str, Any] = {
                        "type": type,
                        "masp": code,
                        "tenvi": name,
                        "tenkhongdauvi": title_slug(name),
                        "hienthi": 1,
                        "motanganvi": "",
                        "motanganen": "",
                    }
                    for target_col, index in (("stt", 0), ("gia", 5), ("giamoi", 6), ("giakm", 7)):
                        try:
                            num_val = float(values[index] or 0)
                            if not math.isfinite(num_val):
                                raise ValueError("non-finite")
                            product_data[target_col] = int(num_val) if target_col == "stt" else num_val
                        except (TypeError, ValueError, OverflowError):
                            product_data[target_col] = 0
                    for target_col, index in (("motavi", 8), ("noidungvi", 9)):
                        product_data[target_col] = str(values[index] or "")[:100000]
                    for target_col, index in (("id_list", 1), ("id_cat", 2)):
                        category_name = str(values[index] or "").strip()
                        product_data[target_col] = categories.get(target_col, {}).get(title_slug(category_name), 0) if category_name else 0
                    image_name = str(values[10] or "").strip()
                    if image_name:
                        image_skipped += 1
                    clean = {key: value for key, value in product_data.items() if key in product_columns}
                    if "ngaysua" in product_columns:
                        clean["ngaysua"] = now
                    cur.execute(f"SELECT id FROM `{table}` WHERE type=%s AND masp=%s LIMIT 1", (type, code))
                    existing = cur.fetchone()
                    if existing:
                        update = {key: value for key, value in clean.items() if key not in {"type", "masp", "ngaytao"}}
                        if update and not dry_run:
                            write_update(cur, table, "id", int(existing["id"]), update)
                        updated += 1
                    else:
                        if "ngaytao" in product_columns:
                            clean["ngaytao"] = now
                        if not dry_run:
                            keys = list(clean)
                            cur.execute(f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in keys)}) VALUES ({','.join(['%s'] * len(keys))})", [clean[key] for key in keys])
                        inserted += 1
                if dry_run:
                    conn.rollback()
                else:
                    conn.commit()
        finally:
            close_import_workbook(workbook)
        return {"rows": count, "inserted": inserted, "updated": updated, "images_skipped": image_skipped, "dry_run": dry_run}

    return await run_in_heavy_pool(
        HEAVY_IO_SEMAPHORE,
        15.0,
        "Máy chủ đang xử lý nhiều tác vụ nhập dữ liệu cùng lúc, vui lòng thử lại",
        _run_import_products_sync,
    )


def resolve_cache_dir() -> Path:
    configured = Path(env("CACHE_DIR", "caches"))
    candidate = configured if configured.is_absolute() else ROOT / configured
    if candidate.is_symlink():
        raise HTTPException(status_code=400, detail="Thư mục cache không được là symbolic link")
    root = ROOT.resolve()
    target = candidate.resolve(strict=False)
    if target == root or not target.is_relative_to(root):
        raise HTTPException(status_code=409, detail="Thư mục cache không hợp lệ")
    candidate.mkdir(mode=0o750, parents=True, exist_ok=True)
    if candidate.is_symlink():
        raise HTTPException(status_code=400, detail="Thư mục cache không được là symbolic link")
    target = candidate.resolve()
    if target == root or not target.is_relative_to(root) or not target.is_dir():
        raise HTTPException(status_code=409, detail="Thư mục cache không hợp lệ")
    return target


def clear_cache_files(include_thumbs: bool = True) -> int:
    clear_watermark_resolve_cache()
    target = resolve_cache_dir()
    preserved = {".htaccess", "thumb.db", "index.html"}
    removed = 0
    for path in target.iterdir():
        if path.name.lower() in preserved or path.is_symlink() or not path.is_file():
            continue
        path.unlink(missing_ok=True)
        removed += 1
    if include_thumbs:
        thumbs_dir = target / "thumbs"
        if thumbs_dir.exists() and not thumbs_dir.is_symlink():
            resolved_thumbs = thumbs_dir.resolve()
            if resolved_thumbs.is_relative_to(target) and resolved_thumbs.is_dir():
                for thumb_file in resolved_thumbs.iterdir():
                    if thumb_file.name.lower() in preserved or thumb_file.is_symlink() or not thumb_file.is_file():
                        continue
                    thumb_file.unlink(missing_ok=True)
                    removed += 1
    return removed


@app.post("/api/admin/cache/clear")
def clear_cache(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    removed = clear_cache_files(include_thumbs=True)
    return {"removed": removed, "success": True}


def generate_sitemap_xml() -> bytes:
    base_url = env("PUBLIC_BASE_URL").strip().rstrip("/")
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.query or parsed.fragment:
        raise HTTPException(status_code=503, detail="Cần cấu hình PUBLIC_BASE_URL hợp lệ để tạo sitemap")
    if env("APP_ENV").lower() == "production" and parsed.scheme != "https":
        raise HTTPException(status_code=503, detail="PUBLIC_BASE_URL phải dùng HTTPS trên production")
    urls = {base_url + "/"}
    for page_slug in SEOPAGE_CONFIG.get("pages", {}):
        clean_page = str(page_slug).strip("/")
        if clean_page:
            urls.add(f"{base_url}/{clean_page}")
    sitemap_sources: tuple[tuple[str, set[str]], ...] = (
        ("product", {t for t, cfg in PRODUCT_CONFIG.items() if cfg.get("slug")}),
        ("news", {t for t, cfg in NEWS_CONFIG.items() if cfg.get("slug")}),
        ("product_list", {t for t, cfg in PRODUCT_CONFIG.items() if cfg.get("slug_list")}),
        ("news_list", {t for t, cfg in NEWS_CONFIG.items() if cfg.get("slug_list")}),
    )
    with connection() as conn, conn.cursor() as cur:
        for resource, allowed_types in sitemap_sources:
            if not allowed_types:
                continue
            try:
                table = table_name(resource)
                columns, primary = table_columns(conn, table)
            except HTTPException:
                continue
            except pymysql.MySQLError as exc:
                if exc.args and exc.args[0] == 1146:
                    continue
                raise
            if not primary or not {"tenkhongdauvi", "type"}.issubset(columns):
                continue
            select = ["tenkhongdauvi", "type"]
            if "hienthi" in columns:
                select.append("hienthi")
            if "ngaytao" in columns:
                select.append("ngaytao")
            placeholders = ",".join(["%s"] * len(allowed_types))
            try:
                cur.execute(
                    f"SELECT {','.join(f'`{column}`' for column in select)} FROM `{table}` "
                    f"WHERE `type` IN ({placeholders}) ORDER BY `{primary}` DESC LIMIT 50000",
                    sorted(allowed_types),
                )
                rows = cur.fetchall()
            except pymysql.MySQLError as exc:
                if exc.args and exc.args[0] == 1146:
                    continue
                raise
            for row in rows:
                if str(row.get("type") or "") not in allowed_types:
                    continue
                if "hienthi" in row and int(row["hienthi"] or 0) <= 0:
                    continue
                slug = str(row.get("tenkhongdauvi") or "").strip("/")
                if not slug or slug.startswith(("http:", "https:")) or ".." in slug.split("/"):
                    continue
                urls.add(base_url + "/" + slug)
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    now_text = datetime.now().astimezone().isoformat(timespec="seconds")
    for url in sorted(urls):
        parts.append(f"<url><loc>{html.escape(url, quote=True)}</loc><lastmod>{now_text}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>")
    parts.append("</urlset>")
    return "\n".join(parts).encode("utf-8")


@app.post("/api/admin/sitemap")
def update_sitemap(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    content = generate_sitemap_xml()
    target = ROOT / "sitemap.xml"
    atomic_write_file(target, content)
    return {"success": True, "path": "sitemap.xml", "bytes": len(content)}


@app.get("/api/admin/sitemap.xml")
def read_sitemap(_: dict[str, Any] = Depends(get_current_user)) -> Response:
    return Response(content=generate_sitemap_xml(), media_type="application/xml; charset=utf-8")


@app.post("/api/languages/compile")
def compile_language_files(_: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if not env_bool("SOTA_LANGUAGE_COMPILE_ENABLED"):
        raise HTTPException(status_code=404, detail="Quản lý ngôn ngữ đang tắt trong cấu hình Sota")
    table = table_name("lang")
    with connection() as conn, conn.cursor() as cur:
        columns, _ = table_columns(conn, table)
        if "giatri" not in columns:
            raise HTTPException(status_code=409, detail="Bảng lang thiếu trường giatri")
        language_columns = [column for column in columns if re.fullmatch(r"lang[a-zA-Z0-9_-]{1,12}", column)]
        if not language_columns:
            raise HTTPException(status_code=409, detail="Bảng lang không có cột ngôn ngữ")
        selected = ["giatri", *language_columns]
        cur.execute(f"SELECT {','.join(f'`{column}`' for column in selected)} FROM `{table}` ORDER BY id ASC")
        rows = cur.fetchall()
    libraries_dir = ROOT / "libraries"
    output_dir = libraries_dir / "lang"
    if libraries_dir.is_symlink() or output_dir.is_symlink():
        raise HTTPException(status_code=409, detail="Thư mục ngôn ngữ không được là symbolic link")
    libraries_dir_resolved = libraries_dir.resolve()
    if not libraries_dir_resolved.is_relative_to(ROOT.resolve()):
        raise HTTPException(status_code=409, detail="Thư mục libraries không hợp lệ")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_dir_resolved = output_dir.resolve()
    if not output_dir_resolved.is_relative_to(libraries_dir_resolved):
        raise HTTPException(status_code=409, detail="Thư mục ngôn ngữ không hợp lệ")
    generated: list[str] = []
    for column in language_columns:
        suffix = column[4:].lower()
        if not re.fullmatch(r"[a-z0-9_-]{1,12}", suffix):
            continue
        target = output_dir / f"lang{suffix}.php"
        if target.is_symlink():
            raise HTTPException(status_code=409, detail="Không ghi đè tệp ngôn ngữ dạng symbolic link")
        lines = ["<?php"]
        for row in rows:
            key = str(row.get("giatri") or "")
            if not key:
                continue
            key_b64 = base64.b64encode(key.encode("utf-8")).decode("ascii")
            value_b64 = base64.b64encode(str(row.get(column) or "").encode("utf-8")).decode("ascii")
            lines.append(f"define(base64_decode('{key_b64}'), base64_decode('{value_b64}'));" )
        content = ("\n".join(lines) + "\n").encode("utf-8")
        atomic_write_file(target, content)
        generated.append(target.name)
    return {"files": generated, "entries": len(rows)}


@app.post("/api/import/{resource}.xlsx")
async def import_xlsx(
    resource: str,
    file: UploadFile = File(...),
    _: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    resource = generic_resource_name(resource)
    require_configured_resource("SOTA_GENERIC_IMPORT_RESOURCES", resource)
    table = table_name(resource)
    if resource in READ_ONLY_TABLES or resource in {"user", "member"}:
        raise HTTPException(status_code=405, detail="Không hỗ trợ import trực tiếp vào nhóm dữ liệu này")
    if Path(file.filename or "").suffix.lower() != ".xlsx":
        raise HTTPException(status_code=415, detail="Chỉ nhận tệp .xlsx")
    content = await file.read(15 * 1024 * 1024 + 1)
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 15 MB")

    def _run_generic_import_sync() -> dict[str, Any]:
        validate_xlsx_archive(content)
        try:
            from openpyxl import load_workbook
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except ImportError as exc:
            raise HTTPException(status_code=503, detail="Thiếu gói openpyxl; cài requirements.txt") from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Không đọc được tệp Excel") from exc
        try:
            sheet = workbook.active
            iterator = sheet.iter_rows(values_only=True)
            header_row = next(iterator, None)
            if not header_row:
                raise HTTPException(status_code=400, detail="Tệp Excel chưa có dòng tiêu đề")
            headers = [str(value).strip() if value is not None else "" for value in header_row]
            if len(set(headers)) != len(headers) or any(not name for name in headers):
                raise HTTPException(status_code=400, detail="Dòng tiêu đề Excel bị trùng hoặc rỗng")
            row_count = 0
            inserted = 0
            updated = 0
            with connection() as conn, conn.cursor() as cur:
                columns, primary = table_columns(conn, table)
                unknown = set(headers) - set(columns)
                if unknown:
                    raise HTTPException(status_code=400, detail="Dòng tiêu đề chứa cột không có trong bảng")
                if set(headers) & SENSITIVE_FIELDS:
                    raise HTTPException(status_code=400, detail="Tệp import chứa trường nhạy cảm")
                for values in iterator:
                    if all(value is None for value in values):
                        continue
                    row_count += 1
                    if row_count > 10000:
                        raise HTTPException(status_code=413, detail="Tệp import vượt 10.000 dòng")
                    data = {headers[index]: value for index, value in enumerate(values[: len(headers)]) if headers[index]}
                    if not data:
                        continue
                    for col_name, cell_val in data.items():
                        if isinstance(cell_val, float) and not math.isfinite(cell_val):
                            raise HTTPException(status_code=400, detail=f"Tệp Excel chứa giá trị số không hợp lệ tại cột '{col_name}'")
                    row_id = data.get(primary) if primary else None
                    update = {key: value for key, value in data.items() if key != primary}
                    if row_id and primary:
                        if update:
                            cur.execute(
                                f"UPDATE `{table}` SET " + ",".join(f"`{key}`=%s" for key in update) + f" WHERE `{primary}`=%s",
                                [*update.values(), row_id],
                            )
                            updated += cur.rowcount > 0
                    elif data:
                        insert_keys = list(data)
                        cur.execute(
                            f"INSERT INTO `{table}` ({','.join(f'`{key}`' for key in insert_keys)}) VALUES ({','.join(['%s'] * len(insert_keys))})",
                            [data[key] for key in insert_keys],
                        )
                        inserted += 1
                conn.commit()
            return {"rows": row_count, "inserted": inserted, "updated": updated}
        finally:
            workbook.close()

    return await run_in_threadpool(_run_generic_import_sync)


SOTA_SPA_MIME_TYPES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".json": "application/json; charset=utf-8",
}


def _serve_sota_spa_asset(rel_path: str) -> Response:
    sota_dir = ROOT / "sota"
    if sota_dir.is_symlink() or not sota_dir.is_dir():
        raise HTTPException(status_code=404, detail="Chưa build giao diện quản trị Sota")
    sota_root = sota_dir.resolve()
    clean_rel = rel_path.strip("/")
    candidate = (sota_dir / clean_rel) if clean_rel else (sota_dir / "index.html")
    if clean_rel and not clean_rel.startswith("."):
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            resolved = sota_root / "index.html"
        if (
            not candidate.is_symlink()
            and resolved.is_relative_to(sota_root)
            and resolved.is_file()
            and not resolved.name.startswith(".")
        ):
            ext = resolved.suffix.lower()
            media_type = SOTA_SPA_MIME_TYPES.get(ext, "application/octet-stream")
            content = read_regular_file_nofollow(resolved)
            cache_ctrl = "public, max-age=31536000, immutable" if "/assets/" in f"/{clean_rel}" else "no-cache"
            return Response(content=content, media_type=media_type, headers={"Cache-Control": cache_ctrl})
        if "." in Path(clean_rel).name:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài nguyên giao diện")

    index_file = sota_dir / "index.html"
    if index_file.is_symlink() or not index_file.is_file():
        raise HTTPException(status_code=404, detail="Chưa build giao diện quản trị Sota")
    html_bytes = read_regular_file_nofollow(index_file)
    return Response(content=html_bytes, media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})


@app.get("/sota", include_in_schema=False)
def serve_sota_spa_root_redirect() -> Response:
    return Response(status_code=307, headers={"Location": "/sota/"})


@app.get("/sota/", include_in_schema=False)
def serve_sota_spa_index() -> Response:
    return _serve_sota_spa_asset("")


@app.get("/sota/{asset_path:path}", include_in_schema=False)
def serve_sota_spa_path(asset_path: str) -> Response:
    return _serve_sota_spa_asset(asset_path)
