import json
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from fastapi import Request

import app as public_api


class FakeVisitDB:
    def __init__(self, next_counter_id: int = 53493) -> None:
        self.counter_rows: list[dict[str, object]] = []
        self.online_rows: dict[str, dict[str, object]] = {}
        self.next_counter_id = next_counter_id
        self.deleted_counter_below: list[int] = []
        self.committed = 0

    @contextmanager
    def connection(self):
        db = self

        class FakeCursor:
            def __init__(self) -> None:
                self._one: dict[str, object] | None = None
                self.lastrowid: int = 0

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def execute(self, sql: str, params: tuple[object, ...] = ()) -> None:
                normalized = " ".join(sql.split())
                if normalized.startswith("SELECT 1 AS hit FROM `table_counter`"):
                    ip_val, min_tm = str(params[0]), int(params[1])
                    found = any(
                        row["ip"] == ip_val and int(row["tm"]) > min_tm
                        for row in db.counter_rows
                    )
                    self._one = {"hit": 1} if found else None
                elif normalized.startswith("INSERT INTO `table_counter`"):
                    tm_val, ip_val = int(params[0]), str(params[1])
                    row_id = db.next_counter_id
                    db.next_counter_id += 1
                    db.counter_rows.append({"id": row_id, "tm": tm_val, "ip": ip_val})
                    self.lastrowid = row_id
                    self._one = None
                elif normalized.startswith("DELETE FROM `table_counter` WHERE `id` <"):
                    cutoff = int(params[0])
                    db.deleted_counter_below.append(cutoff)
                    db.counter_rows = [row for row in db.counter_rows if int(row["id"]) >= cutoff]
                    self._one = None
                elif normalized.startswith("SELECT 1 AS hit FROM `table_user_online`"):
                    sid = str(params[0])
                    self._one = {"hit": 1} if sid in db.online_rows else None
                elif normalized.startswith("INSERT INTO `table_user_online`"):
                    sid, tm_val, ip_val = str(params[0]), int(params[1]), str(params[2])
                    db.online_rows[sid] = {"session": sid, "time": tm_val, "ip": ip_val}
                    self._one = None
                elif normalized.startswith("UPDATE `table_user_online`"):
                    tm_val, ip_val, sid = int(params[0]), str(params[1]), str(params[2])
                    if sid in db.online_rows:
                        db.online_rows[sid]["time"] = tm_val
                        db.online_rows[sid]["ip"] = ip_val
                    self._one = None
                elif normalized.startswith("DELETE FROM `table_user_online` WHERE `time` <"):
                    cutoff_tm = int(params[0])
                    db.online_rows = {
                        sid: row
                        for sid, row in db.online_rows.items()
                        if int(row["time"]) >= cutoff_tm
                    }
                    self._one = None
                else:
                    raise AssertionError(f"Unexpected SQL: {normalized}")

            def fetchone(self):
                return self._one

        class FakeConn:
            def cursor(self):
                return FakeCursor()

            def commit(self) -> None:
                db.committed += 1

        yield FakeConn()


class PublicVisitTrackingTests(unittest.TestCase):
    def setUp(self) -> None:
        public_api._visit_attempts.clear()

    def make_request(
        self,
        *,
        client_host: str = "127.0.0.1",
        headers: list[tuple[bytes, bytes]] | None = None,
        scheme: str = "http",
    ) -> Request:
        return Request({
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": scheme,
            "path": "/api/public/visit",
            "raw_path": b"/api/public/visit",
            "query_string": b"",
            "headers": headers or [],
            "client": (client_host, 54321),
            "server": ("127.0.0.1", 8102),
        })

    def test_counter_locks_same_ip_for_15_minutes_and_refreshes_online_session(self) -> None:
        fake_db = FakeVisitDB(next_counter_id=53500)
        fake_db.online_rows["expired0000000000000000000000000"] = {
            "session": "expired0000000000000000000000000",
            "time": 1_000_000 - 601,
            "ip": "1.2.3.4",
        }
        sid = "a1b2c3d4e5f60718293a4b5c6d7e8f90"

        with patch.object(public_api, "connection", fake_db.connection):
            first = public_api.record_public_visit("203.113.148.20", sid, now_ts=1_000_000)
            within_15m = public_api.record_public_visit("203.113.148.20", sid, now_ts=1_000_000 + 899)
            after_15m = public_api.record_public_visit("203.113.148.20", sid, now_ts=1_000_000 + 900)

        self.assertTrue(first["counted_visit"])
        self.assertFalse(within_15m["counted_visit"])
        self.assertTrue(after_15m["counted_visit"])
        self.assertEqual(len(fake_db.counter_rows), 2)
        self.assertEqual(fake_db.counter_rows[0], {"id": 53500, "tm": 1_000_000, "ip": "203.113.148.20"})
        self.assertEqual(fake_db.counter_rows[1], {"id": 53501, "tm": 1_000_900, "ip": "203.113.148.20"})
        self.assertEqual(list(fake_db.online_rows.keys()), [sid])
        self.assertEqual(fake_db.online_rows[sid]["time"], 1_000_900)

    def test_counter_retains_rolling_100k_rows_and_compacts_ipv6_for_varchar16(self) -> None:
        fake_db = FakeVisitDB(next_counter_id=100_005)
        ipv6 = "2402:800:61ae:1111:2222:3333:4444:5555"
        sid = "0123456789abcdef0123456789abcdef"

        with patch.object(public_api, "connection", fake_db.connection):
            result = public_api.record_public_visit(ipv6, sid, now_ts=2_000_000)

        self.assertTrue(result["counted_visit"])
        stored_counter_ip = str(fake_db.counter_rows[0]["ip"])
        self.assertEqual(len(stored_counter_ip), 16)
        self.assertTrue(stored_counter_ip.startswith("v6:"))
        self.assertEqual(fake_db.online_rows[sid]["ip"], ipv6)
        self.assertEqual(fake_db.deleted_counter_below, [6])

    def test_trusted_proxy_forwards_real_ip_while_untrusted_peer_cannot_spoof(self) -> None:
        proxied_req = self.make_request(
            client_host="127.0.0.1",
            headers=[(b"x-forwarded-for", b"118.69.77.12, 127.0.0.1")],
        )
        direct_spoof_req = self.make_request(
            client_host="45.77.12.99",
            headers=[(b"x-forwarded-for", b"1.1.1.1")],
        )

        self.assertEqual(public_api.resolve_client_ip(proxied_req), "118.69.77.12")
        self.assertEqual(public_api.resolve_client_ip(direct_spoof_req), "45.77.12.99")

    def test_bots_and_prefetches_are_skipped_without_db_writes(self) -> None:
        bot_req = self.make_request(headers=[(b"user-agent", b"Mozilla/5.0 (compatible; Googlebot/2.1)")])
        prefetch_req = self.make_request(headers=[(b"purpose", b"prefetch")])

        with patch.object(public_api, "record_public_visit") as record_mock:
            bot_res = public_api.track_public_visit(bot_req)
            prefetch_res = public_api.track_public_visit(prefetch_req)

        record_mock.assert_not_called()
        self.assertEqual(json.loads(bot_res.body), {"success": True, "tracked": False})
        self.assertEqual(json.loads(prefetch_res.body), {"success": True, "tracked": False})

    def test_endpoint_issues_httponly_cookie_and_reuses_valid_cookie(self) -> None:
        fake_db = FakeVisitDB(next_counter_id=60_000)
        req1 = self.make_request(
            client_host="127.0.0.1",
            headers=[
                (b"x-forwarded-for", b"14.161.22.88"),
                (b"x-forwarded-proto", b"https"),
                (b"user-agent", b"Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36"),
            ],
        )

        with patch.object(public_api, "connection", fake_db.connection):
            res1 = public_api.track_public_visit(req1, public_api.VisitTrackRequest(path="/trang-chu"))
            body1 = json.loads(res1.body)
            sid = body1["session_id"]
            set_cookie = res1.headers.get("set-cookie", "")

            req2 = self.make_request(
                client_host="127.0.0.1",
                headers=[
                    (b"x-forwarded-for", b"14.161.22.88"),
                    (b"cookie", f"titkul_sid={sid}".encode()),
                    (b"user-agent", b"Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36"),
                ],
            )
            res2 = public_api.track_public_visit(req2, public_api.VisitTrackRequest(path="/san-pham"))
            body2 = json.loads(res2.body)

        self.assertTrue(body1["tracked"])
        self.assertTrue(body1["counted_visit"])
        self.assertIn(f"titkul_sid={sid}", set_cookie)
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("Secure", set_cookie)
        self.assertTrue(body2["tracked"])
        self.assertFalse(body2["counted_visit"])
        self.assertEqual(body2["session_id"], sid)
        self.assertEqual(len(fake_db.online_rows), 1)


if __name__ == "__main__":
    unittest.main()
