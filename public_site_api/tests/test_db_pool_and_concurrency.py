from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import threading
import time
import unittest
from unittest.mock import patch

import anyio.to_thread
from fastapi import HTTPException
from fastapi.testclient import TestClient
import pymysql

import app as public_api


class FakePooledMySQLConnection(pymysql.connections.Connection):
    """In-memory pymysql Connection subclass that exercises real pool paths without sockets."""

    def __init__(self, conn_id: int) -> None:
        # Intentionally bypass super().__init__() so no network socket is opened.
        self.conn_id = conn_id
        self._sock = object()
        self._closed = False
        self.rollback_calls = 0
        self.ping_calls = 0
        self.close_calls = 0
        self.fail_ping = False
        self.fail_rollback = False

    def ping(self, reconnect: bool = True) -> None:
        self.ping_calls += 1
        if self.fail_ping:
            raise pymysql.OperationalError(2006, "MySQL server has gone away")

    def rollback(self) -> None:
        self.rollback_calls += 1
        if self.fail_rollback:
            raise pymysql.OperationalError(2013, "Lost connection during rollback")

    def close(self) -> None:
        self.close_calls += 1
        self._closed = True
        self._sock = None


class PlainNonPoolableConn:
    """Simulates legacy unit test doubles that do not subclass pymysql Connection."""

    def __init__(self) -> None:
        self.closed = 0

    def close(self) -> None:
        self.closed += 1


class PublicSiteDbPoolAndConcurrencyTests(unittest.TestCase):
    def setUp(self) -> None:
        public_api.reset_db_pool()

    def tearDown(self) -> None:
        public_api.reset_db_pool()

    def test_pool_reuses_lifo_connections_and_rolls_back_on_normal_and_http_exception(self) -> None:
        created: list[FakePooledMySQLConnection] = []

        def factory() -> FakePooledMySQLConnection:
            conn = FakePooledMySQLConnection(len(created) + 1)
            created.append(conn)
            return conn

        with patch.object(public_api, "db_connect", side_effect=factory):
            with public_api.connection() as c1:
                first_id = c1.conn_id
            self.assertEqual(len(created), 1)
            self.assertEqual(created[0].rollback_calls, 1)
            self.assertEqual(created[0].close_calls, 0)

            with self.assertRaises(HTTPException) as ctx:
                with public_api.connection() as c2:
                    self.assertIs(c2, c1)
                    raise HTTPException(status_code=404, detail="Not found")
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertEqual(len(created), 1)
            self.assertEqual(created[0].rollback_calls, 2)
            self.assertEqual(created[0].close_calls, 0)
            self.assertEqual(first_id, 1)

            # Verify LIFO ordering: last returned connection is checked out first.
            with public_api.connection() as a, public_api.connection() as b:
                self.assertEqual((a.conn_id, b.conn_id), (1, 2))
            # `b` was returned BEFORE `a` in nested `with` exit (inner `b` exits first, outer `a` exits second),
            # so `a` is on top of the LIFO stack.
            with public_api.connection() as top:
                self.assertIs(top, a)

    def test_pool_enforces_hard_cap_closes_overflow_and_times_out_with_503(self) -> None:
        created_lock = threading.Lock()
        created: list[FakePooledMySQLConnection] = []

        def factory() -> FakePooledMySQLConnection:
            with created_lock:
                conn = FakePooledMySQLConnection(len(created) + 1)
                created.append(conn)
                return conn

        env_overrides = {
            "PUBLIC_DB_POOL_SIZE": "2",
            "PUBLIC_DB_MAX_OVERFLOW": "1",
            "PUBLIC_DB_POOL_TIMEOUT": "0.12",
        }
        all_acquired = threading.Barrier(3)
        release_gate = threading.Event()

        def hold_connection() -> int:
            with public_api.connection() as conn:
                all_acquired.wait(timeout=2.0)
                release_gate.wait(timeout=2.0)
                return conn.conn_id

        with (
            patch.dict(os.environ, env_overrides, clear=False),
            patch.object(public_api, "db_connect", side_effect=factory),
        ):
            with ThreadPoolExecutor(max_workers=6) as pool:
                holders = [pool.submit(hold_connection) for _ in range(3)]
                # Wait until all 3 slots (2 core + 1 overflow) are checked out.
                deadline = time.monotonic() + 2.0
                while public_api._PUBLIC_DB_POOL.stats()["active"] < 3 and time.monotonic() < deadline:
                    time.sleep(0.005)
                self.assertEqual(public_api._PUBLIC_DB_POOL.stats()["active"], 3)

                # Additional concurrent callers must time out with HTTP 503 and never create a 4th connection.
                def attempt_extra() -> int:
                    try:
                        with public_api.connection():
                            return 200
                    except HTTPException as exc:
                        self.assertEqual(exc.detail, "Public website database is busy")
                        return exc.status_code

                extras = [pool.submit(attempt_extra) for _ in range(3)]
                for fut in extras:
                    self.assertEqual(fut.result(timeout=2.0), 503)

                self.assertEqual(len(created), 3)
                release_gate.set()
                held_ids = sorted(fut.result(timeout=2.0) for fut in holders)
                self.assertEqual(held_ids, [1, 2, 3])

            # After all 3 return, only pool_size=2 stay idle; 1 overflow connection is closed.
            stats = public_api._PUBLIC_DB_POOL.stats()
            self.assertEqual(stats["idle"], 2)
            self.assertEqual(stats["total"], 2)
            self.assertEqual(sum(c.close_calls for c in created), 1)

    def test_broken_connection_discarded_and_idle_ping_reconnects_or_replaces(self) -> None:
        created: list[FakePooledMySQLConnection] = []

        def factory() -> FakePooledMySQLConnection:
            conn = FakePooledMySQLConnection(len(created) + 1)
            created.append(conn)
            return conn

        with (
            patch.object(public_api, "db_connect", side_effect=factory),
            patch.object(public_api, "PUBLIC_DB_IDLE_PING_SECONDS", 0.02),
        ):
            # MySQLError during checkout discards & closes the connection.
            with self.assertRaises(pymysql.OperationalError):
                with public_api.connection() as c1:
                    self.assertEqual(c1.conn_id, 1)
                    raise pymysql.OperationalError(2013, "Lost connection to MySQL server")

            self.assertEqual(created[0].close_calls, 1)
            self.assertEqual(public_api._PUBLIC_DB_POOL.stats()["total"], 0)

            # Next checkout opens connection #2, then let it sit idle past threshold.
            with public_api.connection() as c2:
                self.assertEqual(c2.conn_id, 2)
            time.sleep(0.04)

            # Healthy idle ping keeps connection #2 alive.
            with public_api.connection() as c2_again:
                self.assertIs(c2_again, c2)
                self.assertEqual(c2.ping_calls, 1)

            # Now simulate dead idle connection failing ping -> discarded and replaced by connection #3.
            c2.fail_ping = True
            time.sleep(0.04)
            with public_api.connection() as c3:
                self.assertEqual(c3.conn_id, 3)
            self.assertEqual(c2.close_calls, 1)
            self.assertEqual(public_api._PUBLIC_DB_POOL.stats()["total"], 1)

    def test_plain_mock_connections_bypass_idle_pooling_and_lifespan_sets_threadpool_tokens(self) -> None:
        plain_instances: list[PlainNonPoolableConn] = []

        def plain_factory() -> PlainNonPoolableConn:
            inst = PlainNonPoolableConn()
            plain_instances.append(inst)
            return inst

        with patch.object(public_api, "db_connect", side_effect=plain_factory):
            with public_api.connection() as first:
                self.assertIsInstance(first, PlainNonPoolableConn)
            with public_api.connection() as second:
                self.assertIsNot(first, second)
            self.assertEqual(len(plain_instances), 2)
            self.assertEqual([c.closed for c in plain_instances], [1, 1])
            self.assertEqual(public_api._PUBLIC_DB_POOL.stats()["total"], 0)

        captured_tokens: list[float] = []

        @public_api.app.get("/api/_test_limiter_probe")
        async def _probe_limiter() -> dict[str, float]:
            tokens = anyio.to_thread.current_default_thread_limiter().total_tokens
            captured_tokens.append(tokens)
            return {"tokens": tokens}

        try:
            with patch.dict(os.environ, {"PUBLIC_THREADPOOL_TOKENS": "72"}, clear=False):
                with TestClient(public_api.app) as client:
                    res = client.get("/api/_test_limiter_probe")
                    self.assertEqual(res.status_code, 200)
                    self.assertEqual(res.json()["tokens"], 72)
            self.assertEqual(captured_tokens, [72])
        finally:
            public_api.app.router.routes = [
                r for r in public_api.app.router.routes if getattr(r, "path", "") != "/api/_test_limiter_probe"
            ]


if __name__ == "__main__":
    unittest.main()
