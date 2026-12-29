from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

import anyio.to_thread
from fastapi import HTTPException
from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pymysql

import app as sota_app
import elfinder_ftp
import thumb_service


class FakePooledSotaConnection(pymysql.connections.Connection):
    """In-memory pymysql Connection subclass exercising real pool paths without network sockets."""

    def __init__(self, conn_id: int, cursor_handler: Any = None) -> None:
        self.conn_id = conn_id
        self._sock = object()
        self._closed = False
        self.rollback_calls = 0
        self.commit_calls = 0
        self.ping_calls = 0
        self.close_calls = 0
        self.fail_ping = False
        self._cursor_handler = cursor_handler

    def ping(self, reconnect: bool = True) -> None:
        self.ping_calls += 1
        if self.fail_ping:
            raise pymysql.OperationalError(2006, "MySQL server has gone away")

    def rollback(self) -> None:
        self.rollback_calls += 1

    def commit(self) -> None:
        self.commit_calls += 1

    def close(self) -> None:
        self.close_calls += 1
        self._closed = True
        self._sock = None

    def cursor(self) -> Any:
        if self._cursor_handler is not None:
            return self._cursor_handler(self)
        raise AssertionError("Unexpected cursor() call without handler")


class _FakeAsyncUpload:
    def __init__(self, filename: str, payload: bytes) -> None:
        self.filename = filename
        self._payload = payload
        self._offset = 0

    async def read(self, size: int = -1) -> bytes:
        await asyncio.sleep(0)
        if size < 0:
            chunk = self._payload[self._offset :]
            self._offset = len(self._payload)
            return chunk
        chunk = self._payload[self._offset : self._offset + size]
        self._offset += len(chunk)
        return chunk


class _FakeMultiForm:
    def __init__(self, items: list[tuple[str, Any]]) -> None:
        self._items = items

    def multi_items(self) -> list[tuple[str, Any]]:
        return list(self._items)


class SotaConcurrencyHardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        sota_app.reset_db_pool()
        sota_app.clear_watermark_resolve_cache()
        sota_app.AI_RATE_LOG.clear()
        sota_app.LOGIN_BURST_LOG.clear()

    def tearDown(self) -> None:
        sota_app.reset_db_pool()
        sota_app.clear_watermark_resolve_cache()
        sota_app.AI_RATE_LOG.clear()
        sota_app.LOGIN_BURST_LOG.clear()
        sota_app.app.dependency_overrides.clear()

    def test_db_pool_cap_overflow_timeout_rollback_and_broken_discard(self) -> None:
        lock = threading.Lock()
        created: list[FakePooledSotaConnection] = []

        def factory() -> FakePooledSotaConnection:
            with lock:
                conn = FakePooledSotaConnection(len(created) + 1)
                created.append(conn)
                return conn

        env_vars = {
            "DB_POOL_SIZE": "2",
            "DB_MAX_OVERFLOW": "1",
            "DB_POOL_TIMEOUT": "0.12",
        }
        barrier = threading.Barrier(3)
        release = threading.Event()

        def hold() -> int:
            with sota_app.connection() as conn:
                barrier.wait(timeout=2.0)
                release.wait(timeout=2.0)
                return conn.conn_id

        with (
            patch.dict(os.environ, env_vars, clear=False),
            patch.object(sota_app, "db_connect", side_effect=factory),
        ):
            with ThreadPoolExecutor(max_workers=6) as pool:
                holders = [pool.submit(hold) for _ in range(3)]
                deadline = time.monotonic() + 2.0
                while sota_app._SOTA_DB_POOL.stats()["active"] < 3 and time.monotonic() < deadline:
                    time.sleep(0.005)

                with self.assertRaises(HTTPException) as ctx:
                    with sota_app.connection():
                        pass
                self.assertEqual(ctx.exception.status_code, 503)
                self.assertEqual(ctx.exception.detail, "Máy chủ CSDL đang bận, vui lòng thử lại")
                self.assertEqual(len(created), 3)

                release.set()
                self.assertEqual(sorted(f.result(timeout=2.0) for f in holders), [1, 2, 3])

            stats = sota_app._SOTA_DB_POOL.stats()
            self.assertEqual(stats["idle"], 2)
            self.assertEqual(stats["total"], 2)
            self.assertEqual(sum(c.close_calls for c in created), 1)
            self.assertTrue(all(c.rollback_calls >= 1 for c in created))

            # Broken socket / MySQLError discards connection immediately.
            with self.assertRaises(pymysql.OperationalError):
                with sota_app.connection():
                    raise pymysql.OperationalError(2013, "Lost connection")
            self.assertEqual(sota_app._SOTA_DB_POOL.stats()["total"], 1)

    def test_watermark_resolve_10s_ttl_cache_deduplicates_50_concurrent_db_queries(self) -> None:
        query_count = 0
        query_lock = threading.Lock()

        def fake_query(wm_db_type: str) -> tuple[str, Path | None, dict[str, Any]]:
            nonlocal query_count
            time.sleep(0.05)
            with query_lock:
                query_count += 1
            return f"active:{wm_db_type}:wm.png:1:100:{{}}", None, {"watermark": {"opacity": 75}}

        with patch.object(sota_app, "_query_active_watermark_for_thumb", side_effect=fake_query):
            with ThreadPoolExecutor(max_workers=25) as pool:
                results = list(
                    pool.map(lambda _: sota_app.resolve_active_watermark_for_thumb("watermark"), range(50))
                )
            self.assertEqual(query_count, 1)
            self.assertTrue(all(r[0].startswith("active:watermark:") for r in results))

            # Cache invalidation via clear_watermark_resolve_cache forces a fresh DB read.
            sota_app.clear_watermark_resolve_cache()
            sota_app.resolve_active_watermark_for_thumb("watermark")
            self.assertEqual(query_count, 2)

    def test_heavy_ai_pool_never_starves_lightweight_routes_under_small_default_threadpool(self) -> None:
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {
            "id": 1,
            "username": "admin",
            "role": 3,
        }
        active_ai = 0
        peak_ai = 0
        ai_threads: list[str] = []
        metrics_lock = threading.Lock()
        two_ai_running = threading.Event()

        def slow_generate_text(_prompt: str) -> str:
            nonlocal active_ai, peak_ai
            with metrics_lock:
                active_ai += 1
                peak_ai = max(peak_ai, active_ai)
                ai_threads.append(threading.current_thread().name)
                if active_ai >= 2:
                    two_ai_running.set()
            try:
                time.sleep(0.35)
                return "<p>Bài viết AI thử nghiệm</p>"
            finally:
                with metrics_lock:
                    active_ai -= 1

        async def _scenario() -> None:
            # Constrain the default threadpool to just 3 tokens to prove 10 concurrent slow AI calls
            # never occupy the default threadpool or starve synchronous `GET /api/health`.
            anyio.to_thread.current_default_thread_limiter().total_tokens = 3
            transport = httpx.ASGITransport(app=sota_app.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                ai_tasks = [
                    asyncio.create_task(
                        client.post(
                            "/api/ai/generate",
                            json={
                                "operation": "article",
                                "keyword": f"Tiêu đề {idx}",
                            },
                        )
                    )
                    for idx in range(10)
                ]
                # Wait briefly until both AI heavy slots are busy.
                for _ in range(40):
                    if two_ai_running.is_set():
                        break
                    await asyncio.sleep(0.01)
                self.assertTrue(two_ai_running.is_set())

                # Fire 8 synchronous `def health()` requests concurrently while AI pool is saturated.
                t0 = time.monotonic()
                health_responses = await asyncio.gather(*(client.get("/api/health") for _ in range(8)))
                health_elapsed = time.monotonic() - t0
                self.assertTrue(all(r.status_code == 200 for r in health_responses))
                self.assertLess(
                    health_elapsed,
                    0.20,
                    f"Lightweight sync routes were starved ({health_elapsed:.3f}s) during AI load!",
                )

                ai_responses = await asyncio.gather(*ai_tasks)
                status_codes = [r.status_code for r in ai_responses]
                self.assertIn(200, status_codes)
                self.assertIn(503, status_codes)
                busy_Bodies = [r.json()["detail"] for r in ai_responses if r.status_code == 503]
                self.assertTrue(
                    all("Hệ thống AI đang xử lý tối đa tác vụ đồng thời" in msg for msg in busy_Bodies)
                )

        orig_ai_sem = sota_app.HEAVY_AI_SEMAPHORE
        orig_run_heavy = sota_app.run_in_heavy_pool

        async def fast_timeout_heavy_pool(sem, timeout_sec, busy_detail, fn, *args, **kwargs):
            effective_timeout = 0.08 if sem is sota_app.HEAVY_AI_SEMAPHORE else timeout_sec
            return await orig_run_heavy(sem, effective_timeout, busy_detail, fn, *args, **kwargs)

        with (
            patch.object(sota_app, "HEAVY_AI_SEMAPHORE", threading.BoundedSemaphore(2)),
            patch.object(sota_app, "generate_text", side_effect=slow_generate_text),
            patch.object(sota_app, "enforce_ai_rate_limit", lambda _uid: None),
            patch.object(sota_app, "run_in_heavy_pool", side_effect=fast_timeout_heavy_pool),
        ):
            asyncio.run(_scenario())

        self.assertLessEqual(peak_ai, 2)
        self.assertTrue(all(name.startswith("sota-heavy") for name in ai_threads))
        self.assertIsNotNone(orig_ai_sem)

    def test_newsletter_recipient_limit_is_strictly_50(self) -> None:
        self.assertEqual(sota_app.parse_newsletter_recipient_ids([1, 2, 2, 3]), [1, 2, 3])
        with self.assertRaises(HTTPException) as ctx:
            sota_app.parse_newsletter_recipient_ids(list(range(1, 52)))
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.detail, "Mỗi lượt chỉ được gửi tối đa 50 người nhận")

    def test_upload_media_runs_on_heavy_pool_and_lifespan_sets_sota_threadpool_tokens(self) -> None:
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: {
            "id": 1,
            "username": "admin",
            "role": 3,
        }
        observed_threads: list[str] = []
        real_validate = sota_app.validate_media_bytes

        def spy_validate(filename: str, content: bytes) -> str:
            observed_threads.append(threading.current_thread().name)
            return real_validate(filename, content)

        img_buf = io.BytesIO()
        Image.new("RGB", (64, 64), (10, 180, 90)).save(img_buf, format="PNG")
        png_bytes = img_buf.getvalue()

        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            upload_root = root / "upload"
            upload_root.mkdir(parents=True)
            (root / "caches").mkdir(parents=True)

            with (
                patch.object(sota_app, "ROOT", root),
                patch.object(sota_app, "UPLOAD_ROOT", upload_root),
                patch.object(sota_app, "validate_media_bytes", side_effect=spy_validate),
                patch.dict(os.environ, {"SOTA_THREADPOOL_TOKENS": "68", "CACHE_DIR": "caches"}, clear=False),
            ):
                with TestClient(sota_app.app) as client:
                    res = client.post(
                        "/api/media/upload",
                        data={"bucket": "product"},
                        files={"file": ("sample.png", png_bytes, "image/png")},
                    )
                    self.assertEqual(res.status_code, 201)
                    body = res.json()
                    self.assertEqual(body["bucket"], "product")
                    self.assertEqual(body["size"], len(png_bytes))

        self.assertEqual(len(observed_threads), 1)
        self.assertTrue(observed_threads[0].startswith("sota-heavy"))

    def test_ftp_upload_offloads_blocking_storbinary_without_blocking_event_loop_and_caps_total_bytes(self) -> None:
        volume = "f12345678_"
        mount = elfinder_ftp.FTPMount(
            volume=volume,
            owner_id=7,
            host="ftp.example.com",
            port=21,
            username="u",
            password="p",
            root="/",
            alias="FTP",
            tls=False,
            created_at=time.time(),
        )
        target_hash = elfinder_ftp._hash(volume, "/")
        stor_threads: list[str] = []

        class SlowFakeFTP:
            def __enter__(self) -> "SlowFakeFTP":
                return self

            def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
                return False

            def storbinary(self, cmd: str, fp: io.BytesIO) -> str:
                stor_threads.append(threading.current_thread().name)
                _ = fp.read()
                time.sleep(0.28)
                return "226 Transfer complete"

        async def _run_ftp_and_ticker() -> tuple[dict[str, Any], float, int]:
            form = _FakeMultiForm([("upload[]", _FakeAsyncUpload("report.txt", b"hello ftp world"))])
            max_gap = 0.0
            ticks = 0
            done = False

            async def ticker() -> None:
                nonlocal max_gap, ticks
                last = time.monotonic()
                while not done:
                    await asyncio.sleep(0.015)
                    now = time.monotonic()
                    max_gap = max(max_gap, now - last)
                    last = now
                    ticks += 1

            tick_task = asyncio.create_task(ticker())
            try:
                res = await elfinder_ftp.handle_ftp_upload(
                    "upload", {"target": target_hash}, form, None, owner_id=7
                )
            finally:
                done = True
                await tick_task
            return res, max_gap, ticks

        elfinder_ftp.MOUNTS[volume] = mount
        try:
            with (
                patch.object(elfinder_ftp, "_connect", return_value=SlowFakeFTP()),
                patch.object(elfinder_ftp, "_remote_unused", lambda _ftp, _remote, name: f"/{name}"),
                patch.object(
                    elfinder_ftp,
                    "_entry",
                    lambda _ftp, _m, dest, _rel, name: {"name": name, "dest": dest},
                ),
            ):
                main_thread_name = threading.current_thread().name
                result, max_tick_gap, tick_count = asyncio.run(_run_ftp_and_ticker())

            self.assertEqual(result, {"added": [{"name": "report.txt", "dest": "/report.txt"}]})
            self.assertGreaterEqual(tick_count, 8)
            self.assertLess(
                max_tick_gap,
                0.12,
                f"Event loop was blocked for {max_tick_gap:.3f}s during FTP storbinary!",
            )
            self.assertEqual(len(stor_threads), 1)
            self.assertNotEqual(stor_threads[0], main_thread_name)

            # Verify multi-file total upload cap (3 x 20 MB = 60 MB > 50 MB cap -> HTTP 413 before _connect).
            chunk_20mb = b"a" * (20 * 1024 * 1024)
            oversized_form = _FakeMultiForm(
                [
                    ("upload[]", _FakeAsyncUpload("a.txt", chunk_20mb)),
                    ("upload[]", _FakeAsyncUpload("b.txt", chunk_20mb)),
                    ("upload[]", _FakeAsyncUpload("c.txt", chunk_20mb)),
                ]
            )
            with patch.object(elfinder_ftp, "_connect") as connect_mock:
                with self.assertRaises(HTTPException) as ctx:
                    asyncio.run(
                        elfinder_ftp.handle_ftp_upload(
                            "upload", {"target": target_hash}, oversized_form, None, owner_id=7
                        )
                    )
                self.assertEqual(ctx.exception.status_code, 413)
                connect_mock.assert_not_called()
        finally:
            elfinder_ftp.MOUNTS.pop(volume, None)

    def test_thumbnail_singleflight_renders_once_across_30_concurrent_callers_and_cleans_up_locks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            upload_root = root / "upload"
            product_dir = upload_root / "product"
            product_dir.mkdir(parents=True)
            cache_dir = root / "caches"
            cache_dir.mkdir(parents=True)

            img_buf = io.BytesIO()
            Image.new("RGB", (640, 480), (40, 120, 200)).save(img_buf, format="PNG")
            (product_dir / "banner.png").write_bytes(img_buf.getvalue())

            render_calls = 0
            render_lock = threading.Lock()
            real_render = thumb_service.render_thumbnail_bytes

            def spy_render(**kwargs: Any) -> bytes:
                nonlocal render_calls
                with render_lock:
                    render_calls += 1
                time.sleep(0.08)
                return real_render(**kwargs)

            barrier = threading.Barrier(30)

            def fetch_thumb(_idx: int) -> tuple[int, bytes]:
                req = sota_app.Request(
                    {
                        "type": "http",
                        "http_version": "1.1",
                        "method": "GET",
                        "scheme": "http",
                        "path": "/api/media/thumb/160x120x1/product/banner.png",
                        "raw_path": b"/api/media/thumb/160x120x1/product/banner.png",
                        "query_string": b"",
                        "headers": [],
                        "client": ("127.0.0.1", 50000),
                        "server": ("127.0.0.1", 8101),
                    }
                )
                barrier.wait(timeout=3.0)
                resp = sota_app.get_media_thumbnail(
                    spec="160x120x1",
                    bucket="product",
                    filename="banner.png",
                    request=req,
                    watermark=None,
                    credentials=None,
                )
                return resp.status_code, bytes(resp.body)

            with (
                patch.object(sota_app, "ROOT", root),
                patch.object(sota_app, "UPLOAD_ROOT", upload_root),
                patch.dict(os.environ, {"CACHE_DIR": "caches"}, clear=False),
                patch.object(sota_app, "render_thumbnail_bytes", side_effect=spy_render),
            ):
                with ThreadPoolExecutor(max_workers=30) as pool:
                    outcomes = list(pool.map(fetch_thumb, range(30)))

            self.assertEqual(render_calls, 1)
            self.assertTrue(all(code == 200 for code, _ in outcomes))
            first_payload = outcomes[0][1]
            self.assertGreater(len(first_payload), 50)
            self.assertTrue(all(body == first_payload for _, body in outcomes))
            self.assertEqual(thumb_service.thumb_singleflight_inflight_keys(), 0)

    def test_pillow_image_process_semaphore_caps_concurrency_and_returns_503_on_timeout(self) -> None:
        buf = io.BytesIO()
        Image.new("RGB", (200, 200), (90, 40, 150)).save(buf, format="JPEG")
        src_bytes = buf.getvalue()

        active = 0
        peak = 0
        lock = threading.Lock()
        real_open = thumb_service._open_safe_rgba_image

        def slow_open(raw_bytes: bytes) -> Image.Image:
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            try:
                time.sleep(0.22)
                return real_open(raw_bytes)
            finally:
                with lock:
                    active -= 1

        test_sem = threading.BoundedSemaphore(2)
        with (
            patch.object(thumb_service, "IMAGE_PROCESS_SEMAPHORE", test_sem),
            patch.object(thumb_service, "IMAGE_PROCESS_TIMEOUT_SECONDS", 0.06),
            patch.object(thumb_service, "_open_safe_rgba_image", side_effect=slow_open),
        ):
            def run_one(_i: int) -> int:
                try:
                    out = thumb_service.render_thumbnail_bytes(
                        source_bytes=src_bytes,
                        source_suffix=".jpg",
                        width=80,
                        height=80,
                        zoom=1,
                    )
                    return 200 if out else 500
                except HTTPException as exc:
                    self.assertEqual(
                        exc.detail,
                        "Máy chủ đang xử lý nhiều hình ảnh cùng lúc, vui lòng thử lại",
                    )
                    return exc.status_code

            with ThreadPoolExecutor(max_workers=6) as pool:
                codes = list(pool.map(run_one, range(6)))

        self.assertLessEqual(peak, 2)
        self.assertIn(200, codes)
        self.assertIn(503, codes)

    def test_login_ip_burst_guard_and_crypto_concurrency_cap_without_starving_health(self) -> None:
        # 1. Per-IP burst guard rejects excess requests with HTTP 429 BEFORE touching DB or PBKDF2.
        with (
            patch.dict(
                os.environ,
                {
                    "JWT_SECRET": "unit-test-jwt-secret-with-at-least-32-chars",
                    "SOTA_LOGIN_BURST_PER_MINUTE": "3",
                },
                clear=False,
            ),
            patch.object(sota_app, "db_connect") as db_mock,
        ):
            # Make db_connect fail with 401 path or verify 4th call from same IP gets 429 before db_connect.
            def fake_login_cursor(conn: FakePooledSotaConnection) -> Any:
                class _Cur:
                    def __enter__(self) -> "_Cur":
                        return self

                    def __exit__(self, *args: Any) -> bool:
                        return False

                    def execute(self, sql: str, params: Any = ()) -> None:
                        self._sql = sql

                    def fetchall(self) -> list[dict[str, Any]]:
                        return [
                            {"Field": "id", "Key": "PRI"},
                            {"Field": "username", "Key": ""},
                            {"Field": "password", "Key": ""},
                            {"Field": "password_hash_v2", "Key": ""},
                            {"Field": "role", "Key": ""},
                            {"Field": "quyen", "Key": ""},
                            {"Field": "hienthi", "Key": ""},
                        ]

                    def fetchone(self) -> dict[str, Any] | None:
                        return None

                return _Cur()

            db_mock.side_effect = lambda: FakePooledSotaConnection(1, cursor_handler=fake_login_cursor)
            with TestClient(sota_app.app) as client:
                statuses = [
                    client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code
                    for _ in range(4)
                ]
            self.assertEqual(statuses[:3], [401, 401, 401])
            self.assertEqual(statuses[3], 429)

        # 2. Direct & endpoint LOGIN_CRYPTO_SEMAPHORE concurrency cap (max 2 concurrent PBKDF2 executions)
        # while lightweight routes remain fast and unstarved.
        sota_app.LOGIN_BURST_LOG.clear()
        stored_hash = "pbkdf2_sha256$100000$" + ("11" * 16) + "$" + ("22" * 32)
        active_crypto = 0
        peak_crypto = 0
        crypto_lock = threading.Lock()
        two_logins_active = threading.Event()

        def slow_pbkdf2(alg: str, pwd: bytes, salt: bytes, iters: int, dklen: int = 32) -> bytes:
            nonlocal active_crypto, peak_crypto
            with crypto_lock:
                active_crypto += 1
                peak_crypto = max(peak_crypto, active_crypto)
                if active_crypto >= 2:
                    two_logins_active.set()
            try:
                time.sleep(0.28)
                return b"\x00" * dklen
            finally:
                with crypto_lock:
                    active_crypto -= 1

        def user_found_cursor(_conn: FakePooledSotaConnection) -> Any:
            class _Cur:
                def __init__(self) -> None:
                    self._last_sql = ""

                def __enter__(self) -> "_Cur":
                    return self

                def __exit__(self, *args: Any) -> bool:
                    return False

                def execute(self, sql: str, params: Any = ()) -> None:
                    self._last_sql = sql

                def fetchall(self) -> list[dict[str, Any]]:
                    return [
                        {"Field": "id", "Key": "PRI"},
                        {"Field": "username", "Key": ""},
                        {"Field": "password", "Key": ""},
                        {"Field": "password_hash_v2", "Key": ""},
                        {"Field": "role", "Key": ""},
                        {"Field": "quyen", "Key": ""},
                        {"Field": "hienthi", "Key": ""},
                    ]

                def fetchone(self) -> dict[str, Any] | None:
                    if "FROM `table_user` WHERE username=" in self._last_sql:
                        return {
                            "id": 1,
                            "username": "admin",
                            "password": "",
                            "password_hash_v2": stored_hash,
                            "role": 3,
                            "quyen": "",
                            "hienthi": 1,
                        }
                    return None

            return _Cur()

        async def _login_flood_scenario() -> None:
            anyio.to_thread.current_default_thread_limiter().total_tokens = 3
            login_tasks = []
            clients = [
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=sota_app.app, client=(f"198.51.100.{idx + 1}", 40000 + idx)),
                    base_url="http://testserver",
                )
                for idx in range(10)
            ]
            try:
                for idx, cli in enumerate(clients):
                    login_tasks.append(
                        asyncio.create_task(
                            cli.post("/api/auth/login", json={"username": "admin", "password": f"attempt-{idx}"})
                        )
                    )
                for _ in range(40):
                    if two_logins_active.is_set():
                        break
                    await asyncio.sleep(0.01)
                self.assertTrue(two_logins_active.is_set())

                t0 = time.monotonic()
                health_res = await asyncio.gather(*(clients[0].get("/api/health") for _ in range(6)))
                health_dt = time.monotonic() - t0
                self.assertTrue(all(r.status_code == 200 for r in health_res))
                self.assertLess(health_dt, 0.20)

                login_res = await asyncio.gather(*login_tasks)
                codes = [r.status_code for r in login_res]
                self.assertIn(401, codes)
                self.assertIn(503, codes)
                for r in login_res:
                    if r.status_code == 503:
                        self.assertEqual(
                            r.json()["detail"],
                            "Máy chủ đang xử lý nhiều yêu cầu đăng nhập, vui lòng thử lại sau",
                        )
            finally:
                await asyncio.gather(*(cli.aclose() for cli in clients))

        with (
            patch.dict(
                os.environ,
                {
                    "JWT_SECRET": "unit-test-jwt-secret-with-at-least-32-chars",
                    "SOTA_LOGIN_CRYPTO_TIMEOUT": "0.08",
                    "SOTA_LOGIN_BURST_PER_MINUTE": "20",
                },
                clear=False,
            ),
            patch.object(sota_app, "LOGIN_CRYPTO_SEMAPHORE", threading.BoundedSemaphore(2)),
            patch.object(
                sota_app,
                "db_connect",
                side_effect=lambda: FakePooledSotaConnection(1, cursor_handler=user_found_cursor),
            ),
            patch.object(sota_app.hashlib, "pbkdf2_hmac", side_effect=slow_pbkdf2),
        ):
            asyncio.run(_login_flood_scenario())

        self.assertLessEqual(peak_crypto, 2)


if __name__ == "__main__":
    unittest.main()
