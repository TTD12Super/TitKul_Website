from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import contextlib
from datetime import datetime, timedelta
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
from typing import Any, Callable
import unittest
from unittest.mock import MagicMock, patch

import anyio.to_thread
from fastapi import FastAPI
import httpx
from PIL import Image
import pymysql

import ai_provider
import app as sota_app
import elfinder_ftp
import social_ai
import social_media_storage
from social_media_storage import (
    R2StorageConfig,
    R2StorageUploadError,
    clear_s3_client_cache,
    upload_media_to_r2,
)
from social_providers import PublishResult, SecretStr, SocialAccount, TokenResult
import social_publishing
from social_publishing import create_social_publishing_router, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    has_encryption_key_configured,
    register_social_exception_handlers,
    utc_now,
)
from social_worker import (
    SocialWorker,
    reconcile_social_post_state,
    write_worker_heartbeat,
)
import thumb_service


SIMULATION_METRICS: dict[str, dict[str, Any]] = {}
_METRICS_LOCK = threading.Lock()


def _record_metric(scenario: str, payload: dict[str, Any]) -> None:
    with _METRICS_LOCK:
        SIMULATION_METRICS[scenario] = payload


def _percentile_ms(samples_sec: list[float], pct: float) -> float:
    if not samples_sec:
        return 0.0
    ordered = sorted(samples_sec)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx] * 1000.0, 2)


def _make_valid_png_bytes(width: int = 320, height: int = 240, color: tuple[int, int, int] = (24, 118, 210)) -> bytes:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _load_public_site_app_module() -> Any:
    public_app_path = Path(__file__).resolve().parents[2] / "public_site_api" / "app.py"
    mod_name = "_public_site_api_app_adversarial"
    existing = sys.modules.get(mod_name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(mod_name, public_app_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load public_site_api from {public_app_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def _mariadb_social_shadow_tables(prefix_tag: str):
    """
    Create real MariaDB InnoDB shadow tables cloned from `table_social_*` so multi-threaded
    row-lock (`SELECT ... FOR UPDATE`), lease-steal, and deadlock tests run against real MariaDB 3307
    without ever touching production-clone rows or interfering with the live `social_worker` daemon.
    All shadow tables are dropped unconditionally in `finally:`.
    """
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
    )
    tag = f"__adv_{prefix_tag}_{secrets.token_hex(3)}"
    mapping: dict[str, str] = {}
    created_tables: list[str] = []

    with sota_app.connection() as conn, conn.cursor() as cur:
        for res in resources:
            real_tbl = sota_app.table_name(res)
            shadow_tbl = f"{sota_app.db_prefix()}{tag}_{res}"
            mapping[res] = shadow_tbl
            cur.execute(f"DROP TABLE IF EXISTS `{shadow_tbl}`")
            cur.execute(f"CREATE TABLE `{shadow_tbl}` LIKE `{real_tbl}`")
            created_tables.append(shadow_tbl)
        conn.commit()

    def _shadow_table_name(resource: str) -> str:
        clean = resource.removeprefix("table_")
        if clean in mapping:
            return mapping[clean]
        return sota_app.table_name(clean)

    try:
        yield _shadow_table_name, mapping
    finally:
        with sota_app.connection() as conn, conn.cursor() as cur:
            for tbl in reversed(created_tables):
                try:
                    cur.execute(f"DROP TABLE IF EXISTS `{tbl}`")
                except Exception:
                    pass
            conn.commit()


class AdversarialStressAndChaosSimulations(unittest.TestCase):
    """
    10-Scenario Live Multi-Threaded & Async Chaos/Load Simulation Suite.
    Mocks all external paid/social HTTP/FTP/S3 transports while exercising real FastAPI ASGI
    pipelines, threadpools, semaphores, singleflight locks, PBKDF2 crypto, and real MariaDB 3307 InnoDB locks.
    """

    @classmethod
    def setUpClass(cls) -> None:
        if not has_encryption_key_configured():
            ensure_social_encryption_key()

    def setUp(self) -> None:
        sota_app.AI_RATE_LOG.clear()
        sota_app.LOGIN_BURST_LOG.clear()
        sota_app.clear_watermark_resolve_cache()

    def tearDown(self) -> None:
        sota_app.app.dependency_overrides.clear()
        sota_app.AI_RATE_LOG.clear()
        sota_app.LOGIN_BURST_LOG.clear()

    @classmethod
    def tearDownClass(cls) -> None:
        if os.getenv("SOTA_PRINT_ADVERSARIAL_METRICS", "").strip() in {"1", "true", "yes"}:
            print("\n=== ADVERSARIAL STRESS SIMULATION METRICS ===")
            print(json.dumps(SIMULATION_METRICS, indent=2, ensure_ascii=False))

    # =========================================================================
    # SCENARIO 1: 80 Concurrent Slow Requests vs Lightweight Dashboard/Health (#1 & #8)
    # =========================================================================
    def test_01_eighty_concurrent_slow_ai_upload_vs_lightweight_endpoints(self) -> None:
        png_bytes = _make_valid_png_bytes(200, 200)
        fake_admin = {"id": 900001, "username": "sim_admin", "role": 3}
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: fake_admin

        with (
            tempfile.TemporaryDirectory() as tmp_upload_dir,
            _mariadb_social_shadow_tables("s1") as (shadow_table_fn, shadow_map),
        ):
            tmp_upload_root = Path(tmp_upload_dir)
            now = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_posts']}` "
                    "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                    "`state`, `created_at`, `updated_at`) VALUES (%s, %s, '[]', %s, %s, 'draft', %s, %s)",
                    ("Bài test tải cao", "Nội dung gốc mô phỏng", 900001, 900001, now, now),
                )
                sim_post_id = int(cur.lastrowid)
                conn.commit()

            def _slow_ai_text(_prompt: str) -> str:
                time.sleep(1.6)
                return json.dumps(
                    {
                        "platforms": {
                            "facebook_page": {"caption": "Nội dung gợi ý", "hashtags": ["#titkul"]},
                        }
                    },
                    ensure_ascii=False,
                )

            def _slow_r2_mirror(*_args: Any, **_kwargs: Any) -> bool:
                time.sleep(1.5)
                return False

            # Build an ASGI sub-app mounting main sota_app routes + isolated social_ai router on shadow tables
            isolated_social_ai_router = social_ai.create_social_ai_router(
                get_current_user=lambda: fake_admin,
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                upload_root_fn=lambda: tmp_upload_root,
                validate_media_bytes_fn=sota_app.validate_media_bytes,
                atomic_write_file_fn=sota_app.atomic_write_file,
                enforce_ai_rate_limit_fn=lambda _uid: None,
                audit_log_fn=write_social_audit_log,
                ai_executor_getter=lambda: social_publishing.SOCIAL_AI_EXECUTOR,
                ai_semaphore_getter=lambda: social_publishing.SOCIAL_AI_SEMAPHORE,
                ai_acquire_timeout_getter=lambda: 0.35,
            )

            async def _run_scenario() -> dict[str, Any]:
                anyio.to_thread.current_default_thread_limiter().total_tokens = 64
                transport_main = httpx.ASGITransport(app=sota_app.app)

                social_test_app = FastAPI()
                register_social_exception_handlers(social_test_app)
                social_test_app.include_router(isolated_social_ai_router)
                transport_social = httpx.ASGITransport(app=social_test_app)

                async with (
                    httpx.AsyncClient(transport=transport_main, base_url="http://sota.local") as client_main,
                    httpx.AsyncClient(transport=transport_social, base_url="http://sota.local") as client_social,
                ):
                    async def _fire_slow_ai(idx: int) -> tuple[str, int, float]:
                        t0 = time.perf_counter()
                        resp = await client_main.post(
                            "/api/ai/generate",
                            json={"operation": "title", "keyword": f"Titkul EdTech {idx}", "language": "vi"},
                        )
                        return ("slow_ai", resp.status_code, time.perf_counter() - t0)

                    async def _fire_slow_social_ai(idx: int) -> tuple[str, int, float]:
                        t0 = time.perf_counter()
                        resp = await client_social.post(
                            f"/api/admin/social/posts/{sim_post_id}/generate-copy",
                            json={"topic": f"Chuyển đổi số trường học {idx}", "platforms": ["facebook_page"]},
                        )
                        return ("slow_social_ai", resp.status_code, time.perf_counter() - t0)

                    async def _fire_slow_upload(idx: int) -> tuple[str, int, float]:
                        t0 = time.perf_counter()
                        resp = await client_main.post(
                            "/api/media/upload",
                            data={"bucket": "social"},
                            files={"file": (f"sim_{idx}.png", png_bytes, "image/png")},
                        )
                        return ("slow_upload", resp.status_code, time.perf_counter() - t0)

                    async def _fire_lightweight(idx: int) -> tuple[str, int, float]:
                        # Give slow requests 60ms head-start so heavy pools/semaphores are fully saturated!
                        await asyncio.sleep(0.06)
                        t0 = time.perf_counter()
                        if idx % 2 == 0:
                            resp = await client_main.get("/api/health")
                            kind = "light_health"
                        else:
                            resp = await client_main.get("/api/admin/dashboard")
                            kind = "light_dashboard"
                        return (kind, resp.status_code, time.perf_counter() - t0)

                    tasks = []
                    # 40 slow requests (16 main AI + 16 social AI + 8 heavy media uploads)
                    for i in range(16):
                        tasks.append(_fire_slow_ai(i))
                    for i in range(16):
                        tasks.append(_fire_slow_social_ai(i))
                    for i in range(8):
                        tasks.append(_fire_slow_upload(i))
                    # 40 concurrent lightweight requests (20 /api/health + 20 /api/admin/dashboard)
                    for i in range(40):
                        tasks.append(_fire_lightweight(i))

                    wall_t0 = time.perf_counter()
                    outcomes = await asyncio.gather(*tasks)
                    wall_sec = time.perf_counter() - wall_t0

                light_latencies = [dt for (k, _st, dt) in outcomes if k.startswith("light_")]
                light_statuses = [st for (k, st, _dt) in outcomes if k.startswith("light_")]
                health_lat = [dt for (k, _st, dt) in outcomes if k == "light_health"]
                dash_lat = [dt for (k, _st, dt) in outcomes if k == "light_dashboard"]
                ai_statuses = [st for (k, st, _dt) in outcomes if k in {"slow_ai", "slow_social_ai"}]
                upload_statuses = [st for (k, st, _dt) in outcomes if k == "slow_upload"]

                return {
                    "total_requests": len(outcomes),
                    "wall_seconds": round(wall_sec, 3),
                    "lightweight_count": len(light_latencies),
                    "lightweight_all_200": all(code == 200 for code in light_statuses),
                    "lightweight_p50_ms": _percentile_ms(light_latencies, 50),
                    "lightweight_p95_ms": _percentile_ms(light_latencies, 95),
                    "lightweight_max_ms": _percentile_ms(light_latencies, 100),
                    "health_p95_ms": _percentile_ms(health_lat, 95),
                    "dashboard_p95_ms": _percentile_ms(dash_lat, 95),
                    "ai_200_count": sum(1 for c in ai_statuses if c == 200),
                    "ai_429_503_rejected_count": sum(1 for c in ai_statuses if c in {429, 503}),
                    "upload_201_count": sum(1 for c in upload_statuses if c == 201),
                    "upload_503_count": sum(1 for c in upload_statuses if c == 503),
                }

            fake_ai_cfg = {
                "provider": "openai",
                "model": "gpt-4o-mini",
                "image_model": "gpt-image-2",
                "base_url": "https://api.openai.com/v1",
                "api_key": "sk-simulated-key-not-real",
            }
            with (
                patch.dict(os.environ, {"AI_REQUESTS_PER_MINUTE": "1000"}, clear=False),
                patch.object(sota_app, "UPLOAD_ROOT", tmp_upload_root),
                patch.object(sota_app, "generate_text", side_effect=_slow_ai_text),
                patch.object(social_ai, "generate_text", side_effect=_slow_ai_text),
                patch.object(social_ai, "get_ai_settings", return_value=fake_ai_cfg),
                patch.object(ai_provider, "get_ai_settings", return_value=fake_ai_cfg),
                patch.object(sota_app, "upload_media_to_r2", side_effect=_slow_r2_mirror),
                patch.object(sota_app, "clear_cache_files", return_value=0),
            ):
                metrics = asyncio.run(_run_scenario())

        _record_metric("scenario_01_80_concurrent_isolation", metrics)
        self.assertEqual(metrics["total_requests"], 80)
        self.assertTrue(metrics["lightweight_all_200"])
        self.assertLess(metrics["lightweight_p95_ms"], 500.0)
        self.assertGreater(metrics["ai_429_503_rejected_count"], 0)
        self.assertEqual(
            metrics["ai_200_count"] + metrics["ai_429_503_rejected_count"],
            32,
        )

    # =========================================================================
    # SCENARIO 2: Real MariaDB Connection Pool Stress (60 + 60 = 120 Threads) (#2)
    # =========================================================================
    def test_02_real_mariadb_connection_pool_stress_120_threads(self) -> None:
        public_app = _load_public_site_app_module()
        sota_app.reset_db_pool()
        public_app.reset_db_pool()

        env_overrides = {
            "DB_POOL_SIZE": "8",
            "DB_MAX_OVERFLOW": "4",
            "DB_POOL_TIMEOUT": "10.0",
            "PUBLIC_DB_POOL_SIZE": "8",
            "PUBLIC_DB_MAX_OVERFLOW": "4",
            "PUBLIC_DB_POOL_TIMEOUT": "10.0",
        }
        sota_max_allowed = 12
        public_max_allowed = 12

        sample_lock = threading.Lock()
        peak_sota_active = 0
        peak_sota_total = 0
        peak_public_active = 0
        peak_public_total = 0
        peak_mariadb_threads_connected = 0
        errors: list[str] = []
        start_barrier = threading.Barrier(120)

        def _sota_worker(idx: int) -> float:
            nonlocal peak_sota_active, peak_sota_total, peak_mariadb_threads_connected
            start_barrier.wait(timeout=10.0)
            t0 = time.perf_counter()
            try:
                with sota_app.connection() as conn:
                    st = sota_app._SOTA_DB_POOL.stats()
                    with conn.cursor() as cur:
                        cur.execute("SELECT %s AS worker_idx", (idx,))
                        cur.fetchone()
                        cur.execute("SHOW STATUS LIKE 'Threads_connected'")
                        tc_row = cur.fetchone() or {}
                        tc_val = int(tc_row.get("Value") or 0)
                    with sample_lock:
                        peak_sota_active = max(peak_sota_active, st["active"])
                        peak_sota_total = max(peak_sota_total, st["total"])
                        peak_mariadb_threads_connected = max(peak_mariadb_threads_connected, tc_val)
                    time.sleep(0.015)
            except Exception as exc:
                with sample_lock:
                    errors.append(f"sota:{type(exc).__name__}:{exc}")
            return time.perf_counter() - t0

        def _public_worker(idx: int) -> float:
            nonlocal peak_public_active, peak_public_total, peak_mariadb_threads_connected
            start_barrier.wait(timeout=10.0)
            t0 = time.perf_counter()
            try:
                with public_app.connection() as conn:
                    st = public_app._PUBLIC_DB_POOL.stats()
                    with conn.cursor() as cur:
                        cur.execute("SELECT %s AS worker_idx", (idx,))
                        cur.fetchone()
                        cur.execute("SHOW STATUS LIKE 'Threads_connected'")
                        tc_row = cur.fetchone() or {}
                        tc_val = int(tc_row.get("Value") or 0)
                    with sample_lock:
                        peak_public_active = max(peak_public_active, st["active"])
                        peak_public_total = max(peak_public_total, st["total"])
                        peak_mariadb_threads_connected = max(peak_mariadb_threads_connected, tc_val)
                    time.sleep(0.015)
            except Exception as exc:
                with sample_lock:
                    errors.append(f"public:{type(exc).__name__}:{exc}")
            return time.perf_counter() - t0

        try:
            with patch.dict(os.environ, env_overrides, clear=False):
                sota_app.reset_db_pool()
                public_app.reset_db_pool()
                wall_t0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=120) as executor:
                    futures = [executor.submit(_sota_worker, i) for i in range(60)] + [
                        executor.submit(_public_worker, i) for i in range(60)
                    ]
                    latencies = [f.result(timeout=20.0) for f in futures]
                wall_sec = time.perf_counter() - wall_t0

                settled_sota = sota_app._SOTA_DB_POOL.stats()
                settled_public = public_app._PUBLIC_DB_POOL.stats()
        finally:
            sota_app.reset_db_pool()
            public_app.reset_db_pool()

        metrics = {
            "concurrent_threads": 120,
            "sota_threads": 60,
            "public_threads": 60,
            "wall_seconds": round(wall_sec, 3),
            "checkout_p95_ms": _percentile_ms(latencies, 95),
            "errors_count": len(errors),
            "peak_sota_active": peak_sota_active,
            "peak_sota_total": peak_sota_total,
            "sota_cap": sota_max_allowed,
            "peak_public_active": peak_public_active,
            "peak_public_total": peak_public_total,
            "public_cap": public_max_allowed,
            "peak_mariadb_threads_connected": peak_mariadb_threads_connected,
            "settled_sota": settled_sota,
            "settled_public": settled_public,
        }
        _record_metric("scenario_02_mariadb_pool_120_threads", metrics)

        self.assertEqual(errors, [])
        self.assertLessEqual(peak_sota_active, sota_max_allowed)
        self.assertLessEqual(peak_sota_total, sota_max_allowed)
        self.assertLessEqual(peak_public_active, public_max_allowed)
        self.assertLessEqual(peak_public_total, public_max_allowed)
        self.assertEqual(settled_sota["active"], 0)
        self.assertLessEqual(settled_sota["idle"], 8)
        self.assertLessEqual(settled_sota["total"], 8)
        self.assertEqual(settled_public["active"], 0)
        self.assertLessEqual(settled_public["idle"], 8)
        self.assertLessEqual(settled_public["total"], 8)

    # =========================================================================
    # SCENARIO 3: 2 Concurrent Workers Lease Expiry & Steal Simulation (#3)
    # =========================================================================
    def test_03_two_concurrent_workers_lease_heartbeat_and_forced_steal(self) -> None:
        png_bytes = _make_valid_png_bytes(640, 360)  # 16:9 image

        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_social_shadow_tables("s3") as (shadow_table_fn, shadow_map),
        ):
            upload_root = Path(tmp_dir)
            (upload_root / "social").mkdir(parents=True, exist_ok=True)
            media_name = "sim_cover_16x9.png"
            (upload_root / "social" / media_name).write_bytes(png_bytes)

            def _safe_path(bucket: str, filename: Any) -> Path | None:
                p = (upload_root / bucket / str(filename)).resolve()
                return p if p.is_file() else None

            acc_ct, key_ver = encrypt_social_secret(
                "sim_fb_page_token",
                aad_context="social_account:facebook_page:page_sim_1:access_token",
            )
            now_a = utc_now()
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_accounts']}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, "
                    "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                    "VALUES ('facebook_page', 'page_sim_1', 'Sim Page', 'connected', %s, %s, %s, '{}', 1, %s, %s, 1)",
                    (json.dumps(["pages_manage_posts"]), acc_ct, key_ver, now_a, now_a),
                )
                acc_id = int(cur.lastrowid)
                conn.commit()

            def _seed_publish_job(idem_suffix: str) -> tuple[int, int, int]:
                ts = utc_now()
                media_json = json.dumps([{"bucket": "social", "filename": media_name, "media_kind": "image", "mime_type": "image/png"}])
                with sota_app.connection() as conn, conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO `{shadow_map['social_posts']}` "
                        "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                        "`state`, `created_at`, `updated_at`) VALUES ('Sim', 'Body', %s, 1, 1, 'publishing', %s, %s)",
                        (media_json, ts, ts),
                    )
                    pid = int(cur.lastrowid)
                    cur.execute(
                        f"INSERT INTO `{shadow_map['social_post_targets']}` "
                        "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, `attempt_count`, `created_at`, `updated_at`) "
                        "VALUES (%s, 'facebook_page', %s, %s, 'queued', 0, %s, %s)",
                        (pid, acc_id, json.dumps({"message": "Hello"}), ts, ts),
                    )
                    tid = int(cur.lastrowid)
                    cur.execute(
                        f"INSERT INTO `{shadow_map['social_jobs']}` "
                        "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                        "`max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                        "VALUES (%s, %s, 'publish', 'queued', %s, 0, 4, %s, %s, %s)",
                        (tid, acc_id, ts - timedelta(seconds=2), f"sim_pub_{idem_suffix}", ts, ts),
                    )
                    jid = int(cur.lastrowid)
                    conn.commit()
                return pid, tid, jid

            # -----------------------------------------------------------------
            # TEST A: 1.5s upload with 1s lease & active 0.2s heartbeat
            # -----------------------------------------------------------------
            _, _, job_a_id = _seed_publish_job("test_a")
            w1_a = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=_safe_path,
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-worker-1A",
                lease_seconds=15,
                lease_heartbeat_interval=0.2,
                enable_lease_heartbeat=True,
            )
            # Override post-init to exercise genuine 1-second DB lease expiry window
            w1_a.lease_seconds = 1

            w2_a = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=_safe_path,
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-worker-2A",
                lease_seconds=15,
            )

            publish_calls_a = 0
            pub_lock = threading.Lock()
            upload_started_a = threading.Event()

            mock_provider_a = MagicMock()

            def _publish_a(*_args: Any, **_kwargs: Any) -> PublishResult:
                nonlocal publish_calls_a
                with pub_lock:
                    publish_calls_a += 1
                return PublishResult(
                    status="published",
                    external_post_id="fb_post_a_1",
                    external_url="https://facebook.com/fb_post_a_1",
                )

            mock_provider_a.publish.side_effect = _publish_a

            def _slow_r2_a(*_args: Any, **_kwargs: Any) -> bool:
                upload_started_a.set()
                time.sleep(1.55)
                return True

            w2_steal_attempts = 0
            w2_stolen_jobs = 0

            def _run_w2_poller_a() -> None:
                nonlocal w2_steal_attempts, w2_stolen_jobs
                upload_started_a.wait(timeout=3.0)
                deadline = time.monotonic() + 1.45
                while time.monotonic() < deadline:
                    w2_steal_attempts += 1
                    claimed = w2_a.claim_next_job()
                    if claimed is not None:
                        w2_stolen_jobs += 1
                        w2_a.process_claimed_job(claimed)
                        return
                    time.sleep(0.15)

            with (
                patch("social_worker.upload_media_to_r2", side_effect=_slow_r2_a),
                patch("social_worker.build_public_media_url", return_value="https://media.titkul.vn/upload/social/a.png"),
                patch("social_worker.get_social_provider", return_value=mock_provider_a),
            ):
                claimed_a = w1_a.claim_next_job()
                self.assertIsNotNone(claimed_a)
                t_poller = threading.Thread(target=_run_w2_poller_a)
                t_poller.start()
                outcome_w1_a = w1_a.process_claimed_job(claimed_a)
                t_poller.join(timeout=5.0)

            # -----------------------------------------------------------------
            # TEST B: Forced DB lease steal to Worker 2 right before Worker 1 finishes upload
            # -----------------------------------------------------------------
            _, _, job_b_id = _seed_publish_job("test_b")
            w1_b = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=_safe_path,
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-worker-1B",
                lease_seconds=15,
                enable_lease_heartbeat=False,  # Simulate stalled worker whose lease expires mid-upload
            )
            w2_b = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=_safe_path,
                upload_root_fn=lambda: upload_root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-worker-2B",
                lease_seconds=30,
            )

            publish_calls_b = 0
            publish_callers_b: list[str] = []
            w1_in_upload_b = threading.Event()
            w2_finished_steal_b = threading.Event()

            mock_provider_b = MagicMock()

            def _publish_b(*_args: Any, **_kwargs: Any) -> PublishResult:
                nonlocal publish_calls_b
                with pub_lock:
                    publish_calls_b += 1
                    publish_callers_b.append(threading.current_thread().name)
                return PublishResult(
                    status="published",
                    external_post_id="fb_post_b_1",
                    external_url="https://facebook.com/fb_post_b_1",
                )

            mock_provider_b.publish.side_effect = _publish_b

            def _r2_upload_b(*_args: Any, **_kwargs: Any) -> bool:
                if threading.current_thread().name == "w1-thread-B":
                    w1_in_upload_b.set()
                    # Wait until Worker 2 steals the expired lease and finishes publishing!
                    w2_finished_steal_b.wait(timeout=5.0)
                return True

            outcome_w1_b: dict[str, Any] = {}
            outcome_w2_b: dict[str, Any] = {}

            with (
                patch("social_worker.upload_media_to_r2", side_effect=_r2_upload_b),
                patch("social_worker.build_public_media_url", return_value="https://media.titkul.vn/upload/social/b.png"),
                patch("social_worker.get_social_provider", return_value=mock_provider_b),
            ):
                claimed_b1 = w1_b.claim_next_job()
                self.assertIsNotNone(claimed_b1)

                def _run_w1_b() -> None:
                    nonlocal outcome_w1_b
                    outcome_w1_b = w1_b.process_claimed_job(claimed_b1)

                t_w1 = threading.Thread(target=_run_w1_b, name="w1-thread-B")
                t_w1.start()
                self.assertTrue(w1_in_upload_b.wait(timeout=3.0))

                # Force lease expiry in MariaDB so Worker 2 legitimately steals job_b_id
                expired_ts = utc_now() - timedelta(seconds=10)
                with sota_app.connection() as conn, conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE `{shadow_map['social_jobs']}` SET `lease_until`=%s WHERE id=%s",
                        (expired_ts, job_b_id),
                    )
                    conn.commit()

                claimed_b2 = w2_b.claim_next_job()
                self.assertIsNotNone(claimed_b2)
                self.assertEqual(int(claimed_b2["id"]), job_b_id)
                outcome_w2_b = w2_b.process_claimed_job(claimed_b2)
                w2_finished_steal_b.set()
                t_w1.join(timeout=5.0)

        metrics = {
            "test_a_heartbeat_active": {
                "lease_seconds": 1,
                "upload_duration_seconds": 1.55,
                "w2_steal_poll_attempts": w2_steal_attempts,
                "w2_stolen_jobs": w2_stolen_jobs,
                "w1_outcome": outcome_w1_a.get("state"),
                "provider_publish_calls": publish_calls_a,
            },
            "test_b_forced_lease_steal": {
                "w1_outcome": outcome_w1_b.get("state"),
                "w2_outcome": outcome_w2_b.get("state"),
                "total_provider_publish_calls": publish_calls_b,
                "publish_caller_threads": publish_callers_b,
            },
        }
        _record_metric("scenario_03_worker_lease_and_steal", metrics)

        self.assertEqual(w2_stolen_jobs, 0)
        self.assertGreaterEqual(w2_steal_attempts, 4)
        self.assertEqual(outcome_w1_a.get("state"), "succeeded")
        self.assertEqual(publish_calls_a, 1)

        self.assertEqual(outcome_w2_b.get("state"), "succeeded")
        self.assertEqual(outcome_w1_b.get("state"), "lease_lost_aborted")
        self.assertEqual(publish_calls_b, 1)

    # =========================================================================
    # SCENARIO 4: 10 Concurrent Zalo OA Single-Use Refresh Token Race (#4)
    # =========================================================================
    def test_04_ten_concurrent_zalo_oa_single_use_refresh_token_race(self) -> None:
        with _mariadb_social_shadow_tables("s4") as (shadow_table_fn, shadow_map):
            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=lambda _b, _f: None,
                upload_root_fn=lambda: Path("."),
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-zalo-refresh-worker",
            )

            def _seed_expired_zalo_account(ext_id: str, initial_rt: str) -> dict[str, Any]:
                ts = utc_now()
                at_ct, kv = encrypt_social_secret(
                    "expired_zalo_at_0",
                    aad_context=f"social_account:zalo_oa:{ext_id}:access_token",
                )
                rt_ct, _ = encrypt_social_secret(
                    initial_rt,
                    aad_context=f"social_account:zalo_oa:{ext_id}:refresh_token",
                )
                with sota_app.connection() as conn, conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO `{shadow_map['social_accounts']}` "
                        "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                        "`access_token_ciphertext`, `refresh_token_ciphertext`, `access_token_expires_at`, "
                        "`refresh_token_expires_at`, `token_key_version`, `capabilities_json`, "
                        "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                        "VALUES ('zalo_oa', %s, 'Zalo OA Sim', 'connected', '[]', %s, %s, %s, %s, %s, '{}', 1, %s, %s, 1)",
                        (
                            ext_id,
                            at_ct,
                            rt_ct,
                            ts - timedelta(minutes=10),
                            ts + timedelta(days=30),
                            kv,
                            ts,
                            ts,
                        ),
                    )
                    aid = int(cur.lastrowid)
                    cur.execute(f"SELECT * FROM `{shadow_map['social_accounts']}` WHERE id=%s", (aid,))
                    row = cur.fetchone()
                    conn.commit()
                return row

            # -----------------------------------------------------------------
            # PART 4A: 10 concurrent threads under normal lock wait timeout (18s)
            # -----------------------------------------------------------------
            stale_row_a = _seed_expired_zalo_account("zoa_race_a", "single_use_rt_A0")
            oauth_lock = threading.Lock()
            used_refresh_tokens_a: set[str] = set()
            refresh_calls_a = 0
            double_redeem_a = 0

            mock_zalo_a = MagicMock()

            def _strict_single_use_refresh_a(account: SocialAccount) -> TokenResult:
                nonlocal refresh_calls_a, double_redeem_a
                presented = account.refresh_token.get_secret_value() if account.refresh_token else ""
                with oauth_lock:
                    refresh_calls_a += 1
                    if presented in used_refresh_tokens_a:
                        double_redeem_a += 1
                        raise SocialAPIError(
                            status_code=401,
                            code="reauthorization_required",
                            message="Single-use Zalo refresh token already burned!",
                            retryable=False,
                            platform="zalo_oa",
                        )
                    used_refresh_tokens_a.add(presented)
                time.sleep(0.25)
                return TokenResult(
                    access_token=SecretStr("fresh_zalo_at_A1"),
                    refresh_token=SecretStr("single_use_rt_A1"),
                    access_token_expires_at=utc_now() + timedelta(hours=1),
                    refresh_token_expires_at=utc_now() + timedelta(days=90),
                )

            mock_zalo_a.refresh_token.side_effect = _strict_single_use_refresh_a

            barrier_a = threading.Barrier(10)

            def _thread_refresh_a() -> str:
                barrier_a.wait(timeout=5.0)
                with sota_app.connection() as conn:
                    # Every thread starts with the same stale pre-rotation snapshot!
                    acc = worker._prepare_account_with_valid_token(conn, dict(stale_row_a), now=utc_now())
                    return acc.access_token.get_secret_value()

            with patch("social_worker.get_social_provider", return_value=mock_zalo_a):
                with ThreadPoolExecutor(max_workers=10) as ex:
                    futs_a = [ex.submit(_thread_refresh_a) for _ in range(10)]
                    tokens_a = [f.result(timeout=15.0) for f in futs_a]

            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"SELECT status FROM `{shadow_map['social_accounts']}` WHERE id=%s",
                    (stale_row_a["id"],),
                )
                final_status_a = str(cur.fetchone()["status"])

            # -----------------------------------------------------------------
            # PART 4B: Lock wait timeout (1205) under 1s timeout + 1.5s OAuth call
            # -----------------------------------------------------------------
            stale_row_b = _seed_expired_zalo_account("zoa_race_b", "single_use_rt_B0")
            used_refresh_tokens_b: set[str] = set()
            refresh_calls_b = 0
            double_redeem_b = 0

            mock_zalo_b = MagicMock()

            def _slow_single_use_refresh_b(account: SocialAccount) -> TokenResult:
                nonlocal refresh_calls_b, double_redeem_b
                presented = account.refresh_token.get_secret_value() if account.refresh_token else ""
                with oauth_lock:
                    refresh_calls_b += 1
                    if presented in used_refresh_tokens_b:
                        double_redeem_b += 1
                        raise SocialAPIError(
                            status_code=401,
                            code="reauthorization_required",
                            message="Single-use Zalo refresh token already burned!",
                            retryable=False,
                            platform="zalo_oa",
                        )
                    used_refresh_tokens_b.add(presented)
                time.sleep(1.55)
                return TokenResult(
                    access_token=SecretStr("fresh_zalo_at_B1"),
                    refresh_token=SecretStr("single_use_rt_B1"),
                    access_token_expires_at=utc_now() + timedelta(hours=1),
                    refresh_token_expires_at=utc_now() + timedelta(days=90),
                )

            mock_zalo_b.refresh_token.side_effect = _slow_single_use_refresh_b

            @contextlib.contextmanager
            def _short_lock_timeout_conn():
                with sota_app.connection() as real_conn:
                    orig_cursor = real_conn.cursor

                    def _wrapped_cursor(*args: Any, **kwargs: Any):
                        raw_cur = orig_cursor(*args, **kwargs)
                        orig_exec = raw_cur.execute

                        def _intercept_exec(sql: str, params: Any = None):
                            if "innodb_lock_wait_timeout" in sql:
                                return orig_exec("SET SESSION innodb_lock_wait_timeout = 1")
                            return orig_exec(sql, params) if params is not None else orig_exec(sql)

                        raw_cur.execute = _intercept_exec  # type: ignore[method-assign]
                        return raw_cur

                    real_conn.cursor = _wrapped_cursor  # type: ignore[method-assign]
                    try:
                        yield real_conn
                    finally:
                        real_conn.cursor = orig_cursor  # type: ignore[method-assign]

            barrier_b = threading.Barrier(6)

            def _thread_refresh_b() -> tuple[str, str]:
                barrier_b.wait(timeout=5.0)
                try:
                    with _short_lock_timeout_conn() as conn:
                        acc = worker._prepare_account_with_valid_token(conn, dict(stale_row_b), now=utc_now())
                        return ("ok", acc.access_token.get_secret_value())
                except SocialAPIError as exc:
                    return (f"err:{exc.code}:retryable={exc.retryable}", "")

            with patch("social_worker.get_social_provider", return_value=mock_zalo_b):
                with ThreadPoolExecutor(max_workers=6) as ex:
                    futs_b = [ex.submit(_thread_refresh_b) for _ in range(6)]
                    outcomes_b = [f.result(timeout=15.0) for f in futs_b]

            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"SELECT status FROM `{shadow_map['social_accounts']}` WHERE id=%s",
                    (stale_row_b["id"],),
                )
                final_status_b = str(cur.fetchone()["status"])

        ok_b = sum(1 for (tag, tok) in outcomes_b if tag == "ok" and tok == "fresh_zalo_at_B1")
        in_prog_b = sum(1 for (tag, _) in outcomes_b if tag == "err:token_refresh_in_progress:retryable=True")

        metrics = {
            "part_a_10_threads_normal_lock": {
                "threads": 10,
                "oauth_refresh_calls": refresh_calls_a,
                "double_redeem_errors": double_redeem_a,
                "all_threads_received_rotated_token": all(t == "fresh_zalo_at_A1" for t in tokens_a),
                "account_status": final_status_a,
            },
            "part_b_6_threads_lock_timeout_1205": {
                "threads": 6,
                "oauth_refresh_calls": refresh_calls_b,
                "double_redeem_errors": double_redeem_b,
                "succeeded_count": ok_b,
                "clean_in_progress_retryable_count": in_prog_b,
                "account_status": final_status_b,
            },
        }
        _record_metric("scenario_04_zalo_single_use_refresh_race", metrics)

        self.assertEqual(refresh_calls_a, 1)
        self.assertEqual(double_redeem_a, 0)
        self.assertTrue(all(t == "fresh_zalo_at_A1" for t in tokens_a))
        self.assertEqual(final_status_a, "connected")

        self.assertEqual(refresh_calls_b, 1)
        self.assertEqual(double_redeem_b, 0)
        self.assertGreaterEqual(ok_b, 1)
        self.assertGreaterEqual(in_prog_b, 1)
        self.assertEqual(ok_b + in_prog_b, 6)
        self.assertEqual(final_status_b, "connected")

    # =========================================================================
    # SCENARIO 5: Deadlock 1213 Injection & Worker + Webhook + Admin Contention (#5)
    # =========================================================================
    def test_05_deadlock_1213_injection_and_concurrent_hierarchy_contention(self) -> None:
        with _mariadb_social_shadow_tables("s5") as (shadow_table_fn, shadow_map):
            ts = utc_now()
            acc_ct, kv = encrypt_social_secret(
                "sim_tt_token",
                aad_context="social_account:tiktok:tt_open_1:access_token",
            )
            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_accounts']}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, "
                    "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                    "VALUES ('tiktok', 'tt_open_1', 'TikTok Sim 1', 'connected', %s, %s, %s, '{}', 1, %s, %s, 1)",
                    (json.dumps(["video.publish", "video.upload"]), acc_ct, kv, ts, ts),
                )
                acc_id_1 = int(cur.lastrowid)
                acc_ct_2, _ = encrypt_social_secret(
                    "sim_tt_token_2",
                    aad_context="social_account:tiktok:tt_open_2:access_token",
                )
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_accounts']}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, "
                    "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                    "VALUES ('tiktok', 'tt_open_2', 'TikTok Sim 2', 'connected', %s, %s, %s, '{}', 1, %s, %s, 1)",
                    (json.dumps(["video.publish", "video.upload"]), acc_ct_2, kv, ts, ts),
                )
                acc_id_2 = int(cur.lastrowid)
                acc_ct_3, _ = encrypt_social_secret(
                    "sim_tt_token_3",
                    aad_context="social_account:tiktok:tt_open_3:access_token",
                )
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_accounts']}` "
                    "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                    "`access_token_ciphertext`, `token_key_version`, `capabilities_json`, "
                    "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                    "VALUES ('tiktok', 'tt_open_3', 'TikTok Sim 3', 'connected', %s, %s, %s, '{}', 1, %s, %s, 1)",
                    (json.dumps(["video.publish", "video.upload"]), acc_ct_3, kv, ts, ts),
                )
                acc_id_3 = int(cur.lastrowid)

                cur.execute(
                    f"INSERT INTO `{shadow_map['social_posts']}` "
                    "(`title`, `body_text`, `media_json`, `created_by_admin_id`, `updated_by_admin_id`, "
                    "`state`, `created_at`, `updated_at`) VALUES ('Contention', 'Body', '[]', 1, 1, 'publishing', %s, %s)",
                    (ts, ts),
                )
                post_id = int(cur.lastrowid)

                # Target 1: worker publish with 2 injected 1213 deadlocks
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_post_targets']}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, `attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, 'tiktok', %s, '{}', 'queued', 0, %s, %s)",
                    (post_id, acc_id_1, ts, ts),
                )
                t1_id = int(cur.lastrowid)
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, `max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'publish', 'queued', %s, 0, 4, 's5_pub_1', %s, %s)",
                    (t1_id, acc_id_1, ts - timedelta(seconds=1), ts, ts),
                )

                # Target 2: TikTok webhook update with 2 injected 1213 deadlocks
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_post_targets']}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, `provider_publish_id`, `attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, 'tiktok', %s, '{}', 'publishing', 'pub_webhook_1213', 1, %s, %s)",
                    (post_id, acc_id_2, ts, ts),
                )
                t2_id = int(cur.lastrowid)

                # Target 3: Worker failure path with 2 injected 1213 deadlocks
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_post_targets']}` "
                    "(`post_id`, `platform`, `social_account_id`, `platform_payload_json`, `state`, `attempt_count`, `created_at`, `updated_at`) "
                    "VALUES (%s, 'tiktok', %s, '{}', 'queued', 0, %s, %s)",
                    (post_id, acc_id_3, ts, ts),
                )
                t3_id = int(cur.lastrowid)
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, `max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (%s, %s, 'publish', 'queued', %s, 0, 4, 's5_fail_3', %s, %s)",
                    (t3_id, acc_id_3, ts - timedelta(seconds=1), ts, ts),
                )
                conn.commit()

            def _deadlock_injecting_factory(budget_box: list[int], match_sql_substr: str):
                @contextlib.contextmanager
                def _factory():
                    with sota_app.connection() as real_conn:
                        orig_cursor = real_conn.cursor

                        def _wrapped_cursor(*args: Any, **kwargs: Any):
                            raw_cur = orig_cursor(*args, **kwargs)
                            orig_exec = raw_cur.execute

                            def _exec(sql: str, params: Any = None):
                                res = orig_exec(sql, params) if params is not None else orig_exec(sql)
                                if match_sql_substr in sql and budget_box[0] > 0:
                                    budget_box[0] -= 1
                                    raise pymysql.err.OperationalError(
                                        1213,
                                        "Deadlock found when trying to get lock; try restarting transaction",
                                    )
                                return res

                            raw_cur.execute = _exec  # type: ignore[method-assign]
                            return raw_cur

                        real_conn.cursor = _wrapped_cursor  # type: ignore[method-assign]
                        try:
                            yield real_conn
                        finally:
                            real_conn.cursor = orig_cursor  # type: ignore[method-assign]

                return _factory

            # 1) Worker publish + Worker failure with 2 injected 1213 deadlocks each
            pub_deadlock_budget = [2]
            fail_deadlock_budget = [2]
            webhook_deadlock_budget = [2]

            worker_pub = SocialWorker(
                connection_factory=_deadlock_injecting_factory(
                    pub_deadlock_budget, f"UPDATE `{shadow_map['social_jobs']}` SET `state`='succeeded'"
                ),
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=lambda _b, _f: None,
                upload_root_fn=lambda: Path("."),
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-dl-worker-pub",
            )
            worker_fail = SocialWorker(
                connection_factory=_deadlock_injecting_factory(
                    fail_deadlock_budget, f"UPDATE `{shadow_map['social_post_targets']}` SET `state`=%s"
                ),
                table_name_fn=shadow_table_fn,
                safe_upload_path_fn=lambda _b, _f: None,
                upload_root_fn=lambda: Path("."),
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="sim-dl-worker-fail",
            )

            mock_prov_ok = MagicMock()
            mock_prov_ok.publish.return_value = PublishResult(
                status="published",
                external_post_id="tt_post_ok_1",
                external_url="https://tiktok.com/@sim/video/1",
            )
            mock_prov_fail = MagicMock()
            mock_prov_fail.publish.return_value = PublishResult(
                status="failed",
                error_code="tiktok_invalid_media",
                error_message="Media rejected",
                retryable=False,
            )

            with patch("social_worker.get_social_provider", return_value=mock_prov_ok):
                c1 = worker_pub.claim_next_job()
                self.assertIsNotNone(c1)
                res_pub = worker_pub.process_claimed_job(c1)

            with patch("social_worker.get_social_provider", return_value=mock_prov_fail):
                c3 = worker_fail.claim_next_job()
                self.assertIsNotNone(c3)
                res_fail = worker_fail.process_claimed_job(c3)

            # 2) TikTok Webhook with 2 injected 1213 deadlocks
            webhook_app = FastAPI()
            register_social_exception_handlers(webhook_app)
            webhook_app.include_router(
                create_social_publishing_router(
                    get_current_user=lambda: {"id": 1, "username": "admin", "role": 3},
                    connection_factory=_deadlock_injecting_factory(
                        webhook_deadlock_budget,
                        f"UPDATE `{shadow_map['social_post_targets']}` SET `state`='published'",
                    ),
                    table_name_fn=shadow_table_fn,
                    safe_upload_path_fn=lambda _b, _f: None,
                )
            )

            async def _call_webhook() -> httpx.Response:
                transport = httpx.ASGITransport(app=webhook_app)
                async with httpx.AsyncClient(transport=transport, base_url="http://sota.local") as cl:
                    return await cl.post(
                        "/api/social/webhooks/tiktok",
                        headers={"TikTok-Signature": "t=1700000000,s=valid"},
                        json={
                            "event": "post.publish.publicly_available",
                            "user_openid": "tt_open_2",
                            "content": {
                                "publish_id": "pub_webhook_1213",
                                "publicaly_available_post_id": ["tt_webhook_post_2"],
                            },
                        },
                    )

            with (
                patch("social_publishing.verify_tiktok_webhook_signature", return_value=None),
                patch("social_publishing.social_cfg", return_value=""),
            ):
                wh_resp = asyncio.run(_call_webhook())

            # 3) Multi-threaded concurrent contention on real MariaDB rows (12 threads updating/reconciling same post hierarchy)
            contention_errors: list[str] = []
            contention_barrier = threading.Barrier(12)

            def _contend_hierarchy(idx: int) -> None:
                contention_barrier.wait(timeout=5.0)
                target_to_touch = (t1_id, t2_id, t3_id)[idx % 3]
                for _ in range(4):
                    try:
                        with sota_app.connection() as conn:
                            def _tx() -> None:
                                from social_worker import lock_social_post_hierarchy_root

                                lock_social_post_hierarchy_root(conn, table_name_fn=shadow_table_fn, post_id=post_id)
                                with conn.cursor() as cur:
                                    cur.execute(
                                        f"UPDATE `{shadow_map['social_post_targets']}` SET `updated_at`=%s WHERE id=%s",
                                        (utc_now(), target_to_touch),
                                    )
                                reconcile_social_post_state(conn, table_name_fn=shadow_table_fn, post_id=post_id)
                                conn.commit()

                            social_publishing.run_db_tx_with_deadlock_retry(_tx, max_attempts=4, conn=conn)
                    except Exception as exc:
                        contention_errors.append(f"{type(exc).__name__}:{exc}")

            with ThreadPoolExecutor(max_workers=12) as ex:
                for fut in [ex.submit(_contend_hierarchy, i) for i in range(12)]:
                    fut.result(timeout=15.0)

            with sota_app.connection() as conn, conn.cursor() as cur:
                cur.execute(f"SELECT state FROM `{shadow_map['social_posts']}` WHERE id=%s", (post_id,))
                reconciled_post_state = str(cur.fetchone()["state"])

        metrics = {
            "worker_publish_deadlocks_recovered": 2 - pub_deadlock_budget[0],
            "worker_publish_final_state": res_pub.get("state"),
            "worker_fail_deadlocks_recovered": 2 - fail_deadlock_budget[0],
            "worker_fail_final_state": res_fail.get("state"),
            "webhook_deadlocks_recovered": 2 - webhook_deadlock_budget[0],
            "webhook_http_status": wh_resp.status_code,
            "concurrent_hierarchy_threads": 12,
            "concurrent_hierarchy_tx_total": 48,
            "contention_errors": len(contention_errors),
            "reconciled_parent_post_state": reconciled_post_state,
        }
        _record_metric("scenario_05_deadlock_1213_and_contention", metrics)

        self.assertEqual(pub_deadlock_budget[0], 0)
        self.assertEqual(fail_deadlock_budget[0], 0)
        self.assertEqual(webhook_deadlock_budget[0], 0)
        self.assertEqual(res_pub.get("state"), "succeeded")
        self.assertEqual(res_fail.get("state"), "failed")
        self.assertEqual(wh_resp.status_code, 200)
        self.assertEqual(contention_errors, [])
        # Targets 1 & 2 are 'published' and Target 3 is 'failed' -> parent post truthfully reconciles to 'partial'!
        self.assertEqual(reconciled_post_state, "partial")

    # =========================================================================
    # SCENARIO 6: Slow 1.5s FTP Upload vs Event Loop Responsiveness (#6)
    # =========================================================================
    def test_06_slow_ftp_upload_does_not_block_asyncio_event_loop(self) -> None:
        png_bytes = _make_valid_png_bytes(160, 120)
        fake_admin = {"id": 900006, "username": "ftp_admin", "role": 3}
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: fake_admin

        vol_id = "f99887766_"
        mount = elfinder_ftp.FTPMount(
            volume=vol_id,
            owner_id=900006,
            host="ftp.example.com",
            port=21,
            username="sim",
            password="sim",
            root="/",
            alias="SimFTP",
            tls=True,
            created_at=time.time(),
            api_base_url="http://sota.local",
        )
        root_hash = elfinder_ftp._hash(vol_id, "/")
        ftp_entered = threading.Event()
        ftp_finished = threading.Event()

        class _SlowBlockingFTP:
            def __enter__(self):
                return self

            def __exit__(self, *_args: Any) -> None:
                return None

            def pwd(self) -> str:
                return "/"

            def cwd(self, path: str) -> None:
                if path not in {"", "/"}:
                    raise elfinder_ftp.ftplib.error_perm("550 Not a directory")

            def size(self, _path: str) -> int | None:
                raise elfinder_ftp.ftplib.error_perm("550 File does not exist")

            def storbinary(self, _cmd: str, stream: Any) -> str:
                stream.read()
                ftp_entered.set()
                # Genuine OS thread sleep simulating slow 1.5s TCP socket upload!
                time.sleep(1.5)
                ftp_finished.set()
                return "226 Transfer complete"

        async def _run_ftp_vs_health() -> dict[str, Any]:
            transport = httpx.ASGITransport(app=sota_app.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://sota.local") as client:
                ftp_task = asyncio.create_task(
                    client.post(
                        "/api/elfinder",
                        data={"cmd": "upload", "target": root_hash},
                        files=[("upload[]", ("banner.png", png_bytes, "image/png"))],
                    )
                )

                # Wait until _sync_ftp_store has actually entered blocking `ftp.storbinary`
                while not ftp_entered.is_set():
                    await asyncio.sleep(0.01)

                async def _probe_health() -> tuple[int, float, bool]:
                    t0 = time.perf_counter()
                    resp = await client.get("/api/health")
                    dt = time.perf_counter() - t0
                    completed_while_ftp_inflight = not ftp_finished.is_set()
                    return (resp.status_code, dt, completed_while_ftp_inflight)

                health_results = await asyncio.gather(*[_probe_health() for _ in range(20)])
                ftp_resp = await ftp_task

            latencies = [dt for (_st, dt, _in_flight) in health_results]
            return {
                "ftp_status": ftp_resp.status_code,
                "ftp_added_count": len(ftp_resp.json().get("added", [])) if ftp_resp.status_code == 200 else 0,
                "health_count": len(health_results),
                "health_all_200": all(st == 200 for (st, _dt, _inf) in health_results),
                "health_completed_while_ftp_inflight": sum(1 for (_st, _dt, inf) in health_results if inf),
                "health_p50_ms": _percentile_ms(latencies, 50),
                "health_p95_ms": _percentile_ms(latencies, 95),
                "health_max_ms": _percentile_ms(latencies, 100),
            }

        elfinder_ftp.MOUNTS[vol_id] = mount
        try:
            with (
                patch.dict(os.environ, {"SOTA_ELFINDER_ENABLED": "true"}, clear=False),
                patch.object(elfinder_ftp, "_connect", side_effect=lambda _m: _SlowBlockingFTP()),
                patch.object(sota_app, "clear_cache_files", return_value=0),
            ):
                metrics = asyncio.run(_run_ftp_vs_health())
        finally:
            elfinder_ftp.MOUNTS.pop(vol_id, None)

        _record_metric("scenario_06_slow_ftp_vs_event_loop", metrics)
        self.assertEqual(metrics["ftp_status"], 200)
        self.assertEqual(metrics["ftp_added_count"], 1)
        self.assertTrue(metrics["health_all_200"])
        self.assertEqual(metrics["health_completed_while_ftp_inflight"], 20)
        self.assertLess(metrics["health_max_ms"], 100.0)

    # =========================================================================
    # SCENARIO 7: 50 Uncached Thumbnail Singleflight & 25 Concurrent Pillow Cap (#7 & #10)
    # =========================================================================
    def test_07_fifty_thumbnail_singleflight_and_twenty_five_pillow_memory_cap(self) -> None:
        src_png = _make_valid_png_bytes(800, 600, (16, 140, 90))
        fake_admin = {"id": 900007, "username": "media_admin", "role": 3}
        sota_app.app.dependency_overrides[sota_app.get_current_user] = lambda: fake_admin

        with tempfile.TemporaryDirectory(dir=sota_app.ROOT) as tmp_root_str:
            tmp_root = Path(tmp_root_str)
            tmp_upload = tmp_root / "upload"
            tmp_cache = tmp_root / "caches"
            (tmp_upload / "news").mkdir(parents=True, exist_ok=True)
            (tmp_upload / "product").mkdir(parents=True, exist_ok=True)
            tmp_cache.mkdir(parents=True, exist_ok=True)

            single_name = "uncached_hero.png"
            (tmp_upload / "news" / single_name).write_bytes(src_png)

            orig_render = thumb_service.render_thumbnail_bytes
            render_calls_singleflight = 0
            render_lock = threading.Lock()

            def _instrumented_singleflight_render(**kwargs: Any) -> bytes:
                nonlocal render_calls_singleflight
                with render_lock:
                    render_calls_singleflight += 1
                time.sleep(0.15)
                return orig_render(**kwargs)

            async def _fire_50_same_thumb() -> list[httpx.Response]:
                anyio.to_thread.current_default_thread_limiter().total_tokens = 64
                transport = httpx.ASGITransport(app=sota_app.app)
                async with httpx.AsyncClient(transport=transport, base_url="http://sota.local") as client:
                    return await asyncio.gather(
                        *[client.get(f"/api/media/thumb/173x173x1/news/{single_name}") for _ in range(50)]
                    )

            rel_cache = tmp_cache.relative_to(sota_app.ROOT).as_posix()
            with (
                patch.dict(os.environ, {"CACHE_DIR": rel_cache}, clear=False),
                patch.object(sota_app, "UPLOAD_ROOT", tmp_upload),
                patch.object(sota_app, "render_thumbnail_bytes", side_effect=_instrumented_singleflight_render),
            ):
                t0_sf = time.perf_counter()
                sf_responses = asyncio.run(_fire_50_same_thumb())
                sf_wall_sec = time.perf_counter() - t0_sf
                inflight_keys_after = thumb_service.thumb_singleflight_inflight_keys()

            # Part 7B: 25 concurrent distinct image decode/render operations capped by IMAGE_PROCESS_SEMAPHORE (4)
            distinct_pngs = [_make_valid_png_bytes(500 + i, 400, (40, 80, (i * 9) % 255)) for i in range(25)]
            active_pillow = 0
            peak_pillow = 0
            total_decodes = 0
            orig_open_rgba = thumb_service._open_safe_rgba_image

            def _tracked_open_rgba(raw_bytes: bytes) -> Image.Image:
                nonlocal active_pillow, peak_pillow, total_decodes
                with render_lock:
                    active_pillow += 1
                    total_decodes += 1
                    peak_pillow = max(peak_pillow, active_pillow)
                try:
                    time.sleep(0.06)
                    return orig_open_rgba(raw_bytes)
                finally:
                    with render_lock:
                        active_pillow -= 1

            sem_4 = threading.BoundedSemaphore(4)
            barrier_25 = threading.Barrier(25)

            def _decode_worker(idx: int) -> int:
                barrier_25.wait(timeout=5.0)
                out = thumb_service.render_thumbnail_bytes(
                    source_bytes=distinct_pngs[idx],
                    source_suffix=".png",
                    width=160,
                    height=160,
                    zoom=1,
                    semaphore=sem_4,
                )
                return len(out)

            with patch.object(thumb_service, "_open_safe_rgba_image", side_effect=_tracked_open_rgba):
                t0_cap = time.perf_counter()
                with ThreadPoolExecutor(max_workers=25) as ex:
                    sizes = [f.result(timeout=15.0) for f in [ex.submit(_decode_worker, i) for i in range(25)]]
                cap_wall_sec = time.perf_counter() - t0_cap

            # Verify all 4 permits of sem_4 were cleanly released
            reacquired = sum(1 for _ in range(4) if sem_4.acquire(blocking=False))
            for _ in range(reacquired):
                sem_4.release()

        first_body = sf_responses[0].content if sf_responses else b""
        metrics = {
            "singleflight_50_requests": {
                "requests": len(sf_responses),
                "all_200": all(r.status_code == 200 for r in sf_responses),
                "all_valid_png_identical": bool(first_body.startswith(b"\x89PNG\r\n\x1a\n"))
                and all(r.content == first_body for r in sf_responses),
                "render_thumbnail_calls": render_calls_singleflight,
                "inflight_locks_remaining": inflight_keys_after,
                "wall_seconds": round(sf_wall_sec, 3),
            },
            "pillow_25_concurrent_cap": {
                "concurrent_operations": 25,
                "completed_decodes": total_decodes,
                "peak_simultaneous_pillow_decodes": peak_pillow,
                "semaphore_limit": 4,
                "permits_recovered_after": reacquired,
                "wall_seconds": round(cap_wall_sec, 3),
            },
        }
        _record_metric("scenario_07_singleflight_and_pillow_cap", metrics)

        self.assertEqual(render_calls_singleflight, 1)
        self.assertTrue(metrics["singleflight_50_requests"]["all_200"])
        self.assertTrue(metrics["singleflight_50_requests"]["all_valid_png_identical"])
        self.assertEqual(inflight_keys_after, 0)

        self.assertEqual(len(sizes), 25)
        self.assertTrue(all(sz > 100 for sz in sizes))
        self.assertLessEqual(peak_pillow, 4)
        self.assertEqual(reacquired, 4)

    # =========================================================================
    # SCENARIO 8: 12 Concurrent R2 Uploads During Simulated Cloudflare 503/Timeout (#9)
    # =========================================================================
    def test_08_twelve_concurrent_r2_uploads_s3_client_pooling_and_503_faults(self) -> None:
        clear_s3_client_cache()
        r2_cfg = R2StorageConfig(
            endpoint_url="https://simaccount.r2.cloudflarestorage.com",
            bucket_name="titkul-sim-bucket",
            access_key_id="SIM_ACCESS_KEY_NOT_REAL",
            secret_access_key="SIM_SECRET_KEY_NOT_REAL",
            public_base_url="https://media.titkul.vn",
        )

        lock = threading.Lock()
        cold_client_creations = 0
        warm_client_creations = 0
        used_client_ids: set[int] = set()
        active_r2_calls = 0
        peak_r2_calls = 0

        class _SimulatedCloudflareS3Client:
            def head_object(self, **_kwargs: Any) -> dict[str, Any]:
                with lock:
                    used_client_ids.add(id(self))
                err = Exception("NotFound")
                err.response = {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}}  # type: ignore[attr-defined]
                raise err

            def put_object(self, **kwargs: Any) -> dict[str, Any]:
                nonlocal active_r2_calls, peak_r2_calls
                with lock:
                    used_client_ids.add(id(self))
                    active_r2_calls += 1
                    peak_r2_calls = max(peak_r2_calls, active_r2_calls)
                try:
                    time.sleep(0.22)
                    key = str(kwargs.get("Key") or "")
                    idx = int(key.rsplit("_", 1)[-1].split(".")[0])
                    if idx % 2 == 1:
                        err = Exception("ServiceUnavailable: Cloudflare R2 503 SlowDown / ReadTimeout")
                        err.response = {"Error": {"Code": "503"}, "ResponseMetadata": {"HTTPStatusCode": 503}}  # type: ignore[attr-defined]
                        raise err
                    return {"ETag": '"sim"'}
                finally:
                    with lock:
                        active_r2_calls -= 1

        phase = "cold"

        def _fake_create_s3(_cfg: R2StorageConfig) -> Any:
            nonlocal cold_client_creations, warm_client_creations
            with lock:
                if phase == "cold":
                    cold_client_creations += 1
                else:
                    warm_client_creations += 1
            return _SimulatedCloudflareS3Client()

        barrier_12 = threading.Barrier(12)

        def _r2_worker(idx: int, use_barrier: bool = True) -> str:
            if use_barrier:
                barrier_12.wait(timeout=5.0)
            try:
                ok = upload_media_to_r2(
                    "social",
                    f"asset_{idx}.jpg",
                    b"\xff\xd8\xff\xe0simulated_jpeg",
                    "image/jpeg",
                    config=r2_cfg,
                )
                return "ok" if ok else "disabled"
            except R2StorageUploadError as exc:
                return f"r2_err:{exc}"

        try:
            with patch.object(social_media_storage, "_create_s3_client", side_effect=_fake_create_s3):
                # Prime 1 client or measure cold burst + warm burst of 12 concurrent uploads
                t0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=12) as ex:
                    outcomes = [f.result(timeout=15.0) for f in [ex.submit(_r2_worker, i, True) for i in range(12)]]
                wall_sec = time.perf_counter() - t0

                # Warm burst of 12 more concurrent uploads must create 0 new S3 clients and reuse the exact 1 cached client
                phase = "warm"
                used_client_ids.clear()
                with ThreadPoolExecutor(max_workers=12) as ex:
                    warm_outcomes = [f.result(timeout=15.0) for f in [ex.submit(_r2_worker, i, False) for i in range(12)]]

            # Verify R2_UPLOAD_SEMAPHORE leaked 0 permits!
            sem = social_media_storage.R2_UPLOAD_SEMAPHORE
            expected_cap = social_media_storage._R2_CONCURRENCY_DEFAULT
            recovered = sum(1 for _ in range(expected_cap) if sem.acquire(blocking=False))
            for _ in range(recovered):
                sem.release()
        finally:
            clear_s3_client_cache()

        ok_count = sum(1 for o in outcomes if o == "ok")
        err_count = sum(1 for o in outcomes if o.startswith("r2_err:"))

        metrics = {
            "concurrent_r2_threads": 12,
            "cold_burst_create_calls": cold_client_creations,
            "warm_burst_create_calls": warm_client_creations,
            "warm_unique_s3_clients_used": len(used_client_ids),
            "peak_active_r2_uploads": peak_r2_calls,
            "r2_semaphore_cap": expected_cap,
            "succeeded_uploads": ok_count,
            "clean_503_errors": err_count,
            "semaphore_permits_recovered": recovered,
            "wall_seconds": round(wall_sec, 3),
        }
        _record_metric("scenario_08_r2_pooling_and_503_faults", metrics)

        self.assertEqual(warm_client_creations, 0)
        self.assertEqual(len(used_client_ids), 1)
        self.assertEqual(len(warm_outcomes), 12)
        self.assertLessEqual(peak_r2_calls, expected_cap)
        self.assertEqual(ok_count, 6)
        self.assertEqual(err_count, 6)
        self.assertEqual(recovered, expected_cap)

    # =========================================================================
    # SCENARIO 9: 50 Concurrent Login Flood (30 Single-IP + 30 Distinct-IP PBKDF2) (#14)
    # =========================================================================
    def test_09_login_burst_rate_limit_and_pbkdf2_concurrency_with_cookies(self) -> None:
        # Prepare a real 600,000-iteration PBKDF2 hash once
        valid_pw = "SimAdminStrongPass!2026"
        real_pbkdf2_hash = sota_app.hash_password_v2(valid_pw)

        class _InMemoryLoginCursor:
            def __init__(self) -> None:
                self._rows: list[dict[str, Any]] = []
                self.lastrowid = 1

            def __enter__(self):
                return self

            def __exit__(self, *_args: Any) -> None:
                return None

            def execute(self, sql: str, params: Any = None) -> int:
                sql_u = sql.strip().upper()
                if sql_u.startswith("SHOW COLUMNS"):
                    self._rows = [
                        {"Field": f, "Key": "PRI" if f == "id" else ""}
                        for f in ("id", "username", "password", "password_hash_v2", "role", "quyen", "hienthi", "login_session", "lastlogin", "user_token")
                    ]
                elif "FROM `" in sql_u and "USER_LIMIT" in sql_u and sql_u.startswith("SELECT"):
                    self._rows = []
                elif sql_u.startswith("SELECT") and "WHERE USERNAME=" in sql_u:
                    uname = params[0] if params else ""
                    if uname == "sim_admin_login":
                        self._rows = [
                            {
                                "id": 777,
                                "username": "sim_admin_login",
                                "password": "",
                                "password_hash_v2": real_pbkdf2_hash,
                                "role": 3,
                                "quyen": "",
                                "hienthi": 1,
                            }
                        ]
                    else:
                        self._rows = []
                else:
                    self._rows = []
                return 1

            def fetchone(self) -> dict[str, Any] | None:
                return self._rows[0] if self._rows else None

            def fetchall(self) -> list[dict[str, Any]]:
                return list(self._rows)

        class _InMemoryLoginConn:
            def cursor(self) -> _InMemoryLoginCursor:
                return _InMemoryLoginCursor()

            def commit(self) -> None:
                return None

            def rollback(self) -> None:
                return None

        @contextlib.contextmanager
        def _fake_login_connection():
            yield _InMemoryLoginConn()

        # ---------------------------------------------------------------------
        # PART 9A: Single IP sending 30 rapid login requests -> 21..30 get 429 before PBKDF2!
        # ---------------------------------------------------------------------
        sota_app.LOGIN_BURST_LOG.clear()
        pbkdf2_calls_single_ip = 0
        crypto_lock = threading.Lock()
        orig_verify_v2 = sota_app.verify_password_v2

        def _spy_verify_single_ip(pw: str, stored: str) -> bool:
            nonlocal pbkdf2_calls_single_ip
            with crypto_lock:
                pbkdf2_calls_single_ip += 1
            return True

        async def _run_single_ip_30() -> list[int]:
            transport = httpx.ASGITransport(app=sota_app.app, client=("198.51.100.88", 54321))
            async with httpx.AsyncClient(transport=transport, base_url="http://sota.local") as cl:
                codes: list[int] = []
                for _ in range(30):
                    r = await cl.post(
                        "/api/auth/login",
                        json={"username": "sim_admin_login", "password": valid_pw, "remember": True},
                    )
                    codes.append(r.status_code)
                return codes

        with (
            patch.dict(os.environ, {"SOTA_LOGIN_BURST_PER_MINUTE": "20"}, clear=False),
            patch.object(sota_app, "connection", side_effect=_fake_login_connection),
            patch.object(sota_app, "verify_password_v2", side_effect=_spy_verify_single_ip),
        ):
            single_ip_codes = asyncio.run(_run_single_ip_30())

        # ---------------------------------------------------------------------
        # PART 9B: 30 distinct IPs running real 600,000-iteration PBKDF2 + 20 concurrent /api/health
        # ---------------------------------------------------------------------
        sota_app.LOGIN_BURST_LOG.clear()
        active_pbkdf2 = 0
        peak_pbkdf2 = 0

        def _tracked_real_verify(pw: str, stored: str) -> bool:
            nonlocal active_pbkdf2, peak_pbkdf2
            with crypto_lock:
                active_pbkdf2 += 1
                peak_pbkdf2 = max(peak_pbkdf2, active_pbkdf2)
            try:
                return orig_verify_v2(pw, stored)
            finally:
                with crypto_lock:
                    active_pbkdf2 -= 1

        async def _run_30_distinct_ips_plus_health() -> dict[str, Any]:
            async def _login_from_ip(idx: int) -> tuple[int, bool, bool]:
                is_valid = idx % 2 == 0
                pw = valid_pw if is_valid else f"WrongPassword_{idx}"
                tr = httpx.ASGITransport(app=sota_app.app, client=(f"203.0.113.{idx + 1}", 50000 + idx))
                async with httpx.AsyncClient(transport=tr, base_url="http://sota.local") as cl:
                    resp = await cl.post(
                        "/api/auth/login",
                        json={"username": "sim_admin_login", "password": pw, "remember": True},
                    )
                    set_cookies = resp.headers.get_list("set-cookie")
                    has_admin_cookie = any("login_admin=777" in c for c in set_cookies)
                    has_sess_cookie = any("login_session=" in c for c in set_cookies)
                    return (resp.status_code, has_admin_cookie, has_sess_cookie)

            async def _health_during_flood(idx: int) -> tuple[int, float]:
                await asyncio.sleep(0.02 + (idx % 5) * 0.015)
                tr = httpx.ASGITransport(app=sota_app.app, client=("192.0.2.10", 60000 + idx))
                async with httpx.AsyncClient(transport=tr, base_url="http://sota.local") as cl:
                    t0 = time.perf_counter()
                    r = await cl.get("/api/health")
                    return (r.status_code, time.perf_counter() - t0)

            login_tasks = [_login_from_ip(i) for i in range(30)]
            health_tasks = [_health_during_flood(i) for i in range(20)]
            t0 = time.perf_counter()
            all_res = await asyncio.gather(*login_tasks, *health_tasks)
            wall_sec = time.perf_counter() - t0

            login_res = all_res[:30]
            health_res = all_res[30:]
            h_lats = [dt for (_st, dt) in health_res]
            valid_200 = [r for r in login_res if r[0] == 200]
            invalid_401 = [r for r in login_res if r[0] == 401]
            busy_503 = [r for r in login_res if r[0] == 503]

            return {
                "distinct_ip_logins": 30,
                "valid_200_count": len(valid_200),
                "all_200_have_both_cookies": bool(valid_200) and all( r[1] and r[2] for r in valid_200 ),
                "invalid_401_count": len(invalid_401),
                "busy_503_count": len(busy_503),
                "peak_concurrent_pbkdf2": peak_pbkdf2,
                "health_during_flood_count": len(health_res),
                "health_all_200": all(st == 200 for (st, _dt) in health_res),
                "health_p95_ms": _percentile_ms(h_lats, 95),
                "wall_seconds": round(wall_sec, 3),
            }

        with (
            patch.dict(os.environ, {"SOTA_LOGIN_CRYPTO_TIMEOUT": "10.0"}, clear=False),
            patch.object(sota_app, "connection", side_effect=_fake_login_connection),
            patch.object(sota_app, "verify_password_v2", side_effect=_tracked_real_verify),
        ):
            distinct_metrics = asyncio.run(_run_30_distinct_ips_plus_health())

        metrics = {
            "part_a_single_ip_30_burst": {
                "total_requests": 30,
                "accepted_200_count": sum(1 for c in single_ip_codes if c == 200),
                "throttled_429_count": sum(1 for c in single_ip_codes if c == 429),
                "verify_password_v2_calls": pbkdf2_calls_single_ip,
            },
            "part_b_30_distinct_ips_pbkdf2_plus_20_health": distinct_metrics,
        }
        _record_metric("scenario_09_login_flood_50_requests", metrics)

        self.assertEqual(single_ip_codes[:20], [200] * 20)
        self.assertEqual(single_ip_codes[20:], [429] * 10)
        self.assertEqual(pbkdf2_calls_single_ip, 20)

        self.assertEqual(distinct_metrics["valid_200_count"], 15)
        self.assertEqual(distinct_metrics["invalid_401_count"], 15)
        self.assertTrue(distinct_metrics["all_200_have_both_cookies"])
        self.assertLessEqual(distinct_metrics["peak_concurrent_pbkdf2"], 4)
        self.assertTrue(distinct_metrics["health_all_200"])
        self.assertLess(distinct_metrics["health_p95_ms"], 250.0)

    # =========================================================================
    # SCENARIO 10: Live Monitoring & Alerting Verification (#16)
    # =========================================================================
    def test_10_live_social_worker_health_and_offline_alert_generation(self) -> None:
        # Part 10A: Authenticate against live 127.0.0.1:8101 /api/admin/social/health
        # (Mints an in-memory short-lived Bearer token from an active fresh admin session without
        # printing secrets or mutating table_user; falls back to ASGITransport if 8101 is offline in CI)
        live_mode = "asgi_fallback"
        live_payload: dict[str, Any] = {}

        fresh_admin_row: dict[str, Any] | None = None
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, username, role, user_token, hienthi, lastlogin "
                f"FROM `{sota_app.table_name('user')}` "
                "WHERE role=3 AND hienthi>0 AND user_token IS NOT NULL AND user_token != '' "
                "ORDER BY lastlogin DESC LIMIT 5"
            )
            for candidate in cur.fetchall():
                if sota_app.session_is_fresh(candidate):
                    fresh_admin_row = candidate
                    break

        if fresh_admin_row is not None:
            in_memory_jwt = sota_app.encode_token(
                int(fresh_admin_row["id"]),
                str(fresh_admin_row["username"]),
                int(fresh_admin_row["role"]),
                str(fresh_admin_row["user_token"]),
            )
            try:
                live_resp = httpx.get(
                    "http://127.0.0.1:8101/api/admin/social/health",
                    headers={"Authorization": f"Bearer {in_memory_jwt}"},
                    timeout=4.0,
                )
                if live_resp.status_code == 200:
                    live_mode = "live_http_8101"
                    live_payload = live_resp.json()
            except httpx.HTTPError:
                live_mode = "asgi_fallback"
            finally:
                del in_memory_jwt

        if not live_payload:
            sota_app.app.dependency_overrides[sota_app.get_current_user] = (
                lambda: {"id": 1, "username": "sim_admin", "role": 3}
            )

            async def _fetch_asgi_health() -> dict[str, Any]:
                tr = httpx.ASGITransport(app=sota_app.app)
                async with httpx.AsyncClient(transport=tr, base_url="http://sota.local") as cl:
                    r = await cl.get("/api/admin/social/health")
                    self.assertEqual(r.status_code, 200)
                    return r.json()

            live_payload = asyncio.run(_fetch_asgi_health())

        # Part 10B: Simulated "offline" worker + overdue queued job + dead-letter job alerts
        with (
            tempfile.TemporaryDirectory() as tmp_dir,
            _mariadb_social_shadow_tables("s10") as (shadow_table_fn, shadow_map),
        ):
            hb_file = Path(tmp_dir) / "offline-worker-hb.json"
            now = utc_now()
            write_worker_heartbeat(
                status="stopped",
                worker_id="sim-offline-worker",
                started_at=now - timedelta(hours=1),
                interval_seconds=4.0,
                lease_seconds=90,
                jobs_processed_total=12,
                jobs_failed_total=1,
                now=now - timedelta(minutes=3),
                heartbeat_path=hb_file,
            )

            with sota_app.connection() as conn, conn.cursor() as cur:
                # 1 overdue queued job (available 5 minutes ago > 90s threshold)
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `created_at`, `updated_at`) "
                    "VALUES (1, 1, 'publish', 'queued', %s, 0, 4, 's10_overdue_1', %s, %s)",
                    (now - timedelta(minutes=5), now - timedelta(minutes=5), now - timedelta(minutes=5)),
                )
                # 1 dead_letter job
                cur.execute(
                    f"INSERT INTO `{shadow_map['social_jobs']}` "
                    "(`target_id`, `account_id`, `job_type`, `state`, `available_at`, `attempt_count`, "
                    "`max_attempts`, `idempotency_key`, `last_error_code`, `created_at`, `updated_at`) "
                    "VALUES (2, 1, 'publish', 'dead_letter', %s, 4, 4, 's10_dlq_1', 'r2_timeout', %s, %s)",
                    (now - timedelta(minutes=10), now - timedelta(minutes=10), now - timedelta(minutes=2)),
                )
                conn.commit()

            alert_app = FastAPI()
            register_social_exception_handlers(alert_app)
            alert_app.include_router(
                create_social_publishing_router(
                    get_current_user=lambda: {"id": 1, "username": "admin", "role": 3},
                    connection_factory=sota_app.connection,
                    table_name_fn=shadow_table_fn,
                    safe_upload_path_fn=lambda _b, _f: None,
                )
            )

            async def _fetch_simulated_alert_health() -> dict[str, Any]:
                tr = httpx.ASGITransport(app=alert_app)
                async with httpx.AsyncClient(transport=tr, base_url="http://sota.local") as cl:
                    r = await cl.get("/api/admin/social/health")
                    self.assertEqual(r.status_code, 200)
                    return r.json()

            with patch.dict(os.environ, {"SOCIAL_WORKER_HEARTBEAT_PATH": str(hb_file)}, clear=False):
                sim_health = asyncio.run(_fetch_simulated_alert_health())

        alert_codes = [a.get("code") for a in sim_health.get("alerts", [])]
        metrics = {
            "live_daemon_check": {
                "mode": live_mode,
                "overall_status": live_payload.get("status"),
                "db_connected": (live_payload.get("db") or {}).get("connected"),
                "db_latency_ms": (live_payload.get("db") or {}).get("latency_ms"),
                "worker_status": (live_payload.get("worker") or {}).get("status"),
                "worker_age_seconds": (live_payload.get("worker") or {}).get("age_seconds"),
            },
            "simulated_fault_alert_check": {
                "overall_status": sim_health.get("status"),
                "worker_status": (sim_health.get("worker") or {}).get("status"),
                "queued_overdue": (sim_health.get("queue") or {}).get("queued_overdue"),
                "dead_letter_total": (sim_health.get("queue") or {}).get("dead_letter_total"),
                "alert_codes": alert_codes,
            },
        }
        _record_metric("scenario_10_live_monitoring_and_alerts", metrics)

        self.assertTrue((live_payload.get("db") or {}).get("connected"))
        self.assertEqual((live_payload.get("worker") or {}).get("status"), "online")

        self.assertEqual(sim_health.get("status"), "critical")
        self.assertEqual((sim_health.get("worker") or {}).get("status"), "offline")
        self.assertEqual((sim_health.get("queue") or {}).get("queued_overdue"), 1)
        self.assertEqual((sim_health.get("queue") or {}).get("dead_letter_total"), 1)
        self.assertIn("worker_offline_with_queued_jobs", alert_codes)
        self.assertIn("queue_overdue_jobs", alert_codes)
        self.assertIn("dead_letter_jobs", alert_codes)


if __name__ == "__main__":
    os.environ.setdefault("SOTA_PRINT_ADVERSARIAL_METRICS", "1")
    unittest.main(verbosity=2)
