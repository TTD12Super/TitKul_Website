from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from fastapi import FastAPI
import httpx

import app as sota_app
from social_activity_monitor import build_activity_monitor_response, ensure_activity_monitor_tables
from social_providers.base import SecretStr, SocialHTTPResponse, TokenResult
from social_publishing import create_social_publishing_router, write_social_audit_log
from social_security import (
    SocialAPIError,
    encrypt_social_secret,
    ensure_social_encryption_key,
    register_social_exception_handlers,
    utc_now,
)
from social_worker import SocialWorker


@contextlib.contextmanager
def _mariadb_monitor_shadow_tables(tag_prefix: str):
    resources = (
        "social_posts",
        "social_post_targets",
        "social_jobs",
        "social_accounts",
        "social_audit_logs",
        "social_oauth_states",
        "social_share_packages",
        "social_account_daily_metrics",
        "social_post_daily_metrics",
    )
    tag = f"__mon_{tag_prefix}_{secrets.token_hex(3)}"
    mapping: dict[str, str] = {}
    created: list[str] = []

    with sota_app.connection() as conn:
        ensure_activity_monitor_tables(conn, table_name_fn=sota_app.table_name)
        with conn.cursor() as cur:
            for res in resources:
                real_tbl = sota_app.table_name(res)
                shadow_tbl = f"{sota_app.db_prefix()}{tag}_{res}"
                mapping[res] = shadow_tbl
                cur.execute(f"DROP TABLE IF EXISTS `{shadow_tbl}`")
                cur.execute(f"CREATE TABLE `{shadow_tbl}` LIKE `{real_tbl}`")
                created.append(shadow_tbl)
        conn.commit()

    def _shadow_table_name(resource: str) -> str:
        clean = resource.removeprefix("table_")
        if clean in mapping:
            return mapping[clean]
        return sota_app.table_name(resource)

    try:
        yield _shadow_table_name, mapping
    finally:
        with sota_app.connection() as conn, conn.cursor() as cur:
            for tbl in created:
                cur.execute(f"DROP TABLE IF EXISTS `{tbl}`")
            conn.commit()


def _build_monitor_test_app(*, table_name_fn: Any, upload_root: Path) -> FastAPI:
    test_app = FastAPI()
    register_social_exception_handlers(test_app)

    def _fake_admin() -> dict[str, Any]:
        return {"id": 1, "username": "admin_monitor", "role": 3}

    def _safe_upload_path(bucket: str, filename: Any) -> Path | None:
        if not isinstance(filename, str) or "/" in filename or "\\" in filename or ".." in filename:
            return None
        candidate = (upload_root / str(bucket) / str(filename)).resolve()
        if not candidate.is_relative_to(upload_root.resolve()):
            return None
        return candidate if candidate.is_file() else None

    router = create_social_publishing_router(
        get_current_user=_fake_admin,
        connection_factory=sota_app.connection,
        table_name_fn=table_name_fn,
        safe_upload_path_fn=_safe_upload_path,
        upload_root_fn=lambda: upload_root,
        validate_media_bytes_fn=sota_app.validate_media_bytes,
    )
    test_app.include_router(router)
    return test_app


async def _req(app: FastAPI, method: str, url: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, url)


class SocialActivityMonitorTests(unittest.TestCase):
    def setUp(self) -> None:
        ensure_social_encryption_key()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "social").mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _seed_account(
        self,
        shadow_map: dict[str, str],
        *,
        platform: str,
        external_id: str,
        display_name: str,
        scopes: list[str],
        access_token: str = "tok_valid",
    ) -> int:
        now = utc_now()
        at_ct, kv = encrypt_social_secret(
            access_token,
            aad_context=f"social_account:{platform}:{external_id}:access_token",
        )
        rt_ct, _ = encrypt_social_secret(
            f"ref_{platform}_{external_id}",
            aad_context=f"social_account:{platform}:{external_id}:refresh_token",
        )
        with sota_app.connection() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO `{shadow_map['social_accounts']}` "
                "(`platform`, `external_account_id`, `display_name`, `status`, `granted_scopes`, "
                "`access_token_ciphertext`, `refresh_token_ciphertext`, `access_token_expires_at`, "
                "`refresh_token_expires_at`, `token_key_version`, `capabilities_json`, "
                "`connected_by_admin_id`, `created_at`, `updated_at`, `is_active`) "
                "VALUES (%s, %s, %s, 'connected', %s, %s, %s, %s, %s, %s, %s, 1, %s, %s, 1)",
                (
                    platform,
                    external_id,
                    display_name,
                    json.dumps(scopes),
                    at_ct,
                    rt_ct,
                    now + timedelta(days=2),
                    now + timedelta(days=30),
                    kv,
                    json.dumps({}),
                    now,
                    now,
                ),
            )
            acc_id = int(cur.lastrowid)
            conn.commit()
        return acc_id

    def test_multi_platform_metrics_6_emotions_and_zalo_pagination(self) -> None:
        """Verify Zalo OA (10-item getslice pagination), Facebook 6-emotion breakdown, and TikTok video metrics."""
        with _mariadb_monitor_shadow_tables("multi") as (t_fn, shadow_map):
            self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="zoa_1",
                display_name="TITKUL Zalo OA",
                scopes=["oa"],
            )
            self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="fb_99",
                display_name="TITKUL Fanpage",
                scopes=["pages_show_list", "pages_read_engagement", "pages_manage_posts"],
            )
            self._seed_account(
                shadow_map,
                platform="tiktok",
                external_id="tt_77",
                display_name="TITKUL TikTok",
                scopes=["user.info.basic", "user.info.stats", "video.list"],
            )
            test_app = _build_monitor_test_app(table_name_fn=t_fn, upload_root=self.root)

            now_ms = int(datetime.now(tz=timezone.utc).timestamp() * 1000)
            now_sec = now_ms // 1000
            now_iso = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")

            def _resp(payload: dict[str, Any], status: int = 200) -> SocialHTTPResponse:
                return SocialHTTPResponse(status_code=status, headers={}, data=payload)

            def _fake_zalo_http(url: str, **_kwargs: Any) -> SocialHTTPResponse:
                if "/oa/getoa" in url:
                    return _resp({"error": 0, "data": {"num_follower": 1388, "is_verified": True}})
                if "type=normal" in url and "offset=0" in url:
                    assert "limit=10" in url, f"Zalo getslice must clamp limit<=10, got {url}"
                    items = [
                        {
                            "id": f"zoa_art_{i}",
                            "title": f"Bài Zalo #{i}",
                            "status": "show",
                            "create_date": now_ms,
                            "total_view": 10 + i,
                            "total_share": 1 if i == 0 else 0,
                        }
                        for i in range(10)
                    ]
                    return _resp({"error": 0, "data": {"total": 12, "medias": items}})
                if "type=normal" in url and "offset=10" in url:
                    items = [
                        {
                            "id": f"zoa_art_{i}",
                            "title": f"Bài Zalo #{i}",
                            "status": "show",
                            "create_date": now_ms,
                            "total_view": 5,
                            "total_share": 0,
                        }
                        for i in range(10, 12)
                    ]
                    return _resp({"error": 0, "data": {"total": 12, "medias": items}})
                return _resp({"error": 0, "data": {"total": 0, "medias": []}})

            def _fake_fb_http(url: str, **_kwargs: Any) -> SocialHTTPResponse:
                if "/published_posts" in url:
                    return _resp(
                        {
                            "data": [
                                {
                                    "id": "fb_99_post1",
                                    "message": "Ra mắt bảng tương tác TITKUL",
                                    "created_time": now_iso,
                                    "permalink_url": "https://facebook.com/fb_99_post1",
                                    "shares": {"count": 4},
                                    "comments": {"summary": {"total_count": 3}},
                                    "reactions": {"summary": {"total_count": 21}},
                                    "rx_like": {"summary": {"total_count": 12}},
                                    "rx_love": {"summary": {"total_count": 5}},
                                    "rx_haha": {"summary": {"total_count": 2}},
                                    "rx_wow": {"summary": {"total_count": 1}},
                                    "rx_sad": {"summary": {"total_count": 1}},
                                    "rx_angry": {"summary": {"total_count": 0}},
                                }
                            ]
                        }
                    )
                if "/videos" in url:
                    return _resp({"data": []})
                return _resp(
                    {"id": "fb_99", "followers_count": 623, "fan_count": 620, "talking_about_count": 42}
                )

            def _fake_tt_http(url: str, **_kwargs: Any) -> SocialHTTPResponse:
                if "/v2/user/info/" in url:
                    return _resp(
                        {"data": {"user": {"follower_count": 500, "likes_count": 2400}}, "error": {"code": "ok"}}
                    )
                if "/v2/video/list/" in url:
                    return _resp(
                        {
                            "data": {
                                "videos": [
                                    {
                                        "id": "tt_vid_1",
                                        "title": "Demo Bảng tương tác TikTok",
                                        "create_time": now_sec,
                                        "view_count": 1200,
                                        "like_count": 80,
                                        "comment_count": 7,
                                        "share_count": 5,
                                    }
                                ]
                            },
                            "error": {"code": "ok"},
                        }
                    )
                return _resp({"data": {}, "error": {"code": "ok"}})

            with (
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=_fake_zalo_http),
                patch("social_providers.facebook_page.safe_provider_json_request", side_effect=_fake_fb_http),
                patch("social_providers.tiktok.safe_provider_json_request", side_effect=_fake_tt_http),
            ):
                resp = asyncio.run(_req(test_app, "GET", "/api/admin/social/activity-monitor?days=14&platform=all&refresh=true"))
                self.assertEqual(resp.status_code, 200)
                body = resp.json()

                self.assertEqual(body["totals"]["followers"], 1388 + 623 + 500)
                self.assertEqual(body["totals"]["posts_count"], 12 + 1 + 1)
                self.assertEqual(body["totals"]["reactions"], 21 + 80)
                self.assertEqual(
                    body["totals"]["reactions_breakdown"],
                    {"like": 12 + 80, "love": 5, "haha": 2, "wow": 1, "sad": 1, "angry": 0},
                )
                self.assertEqual(body["totals"]["comments"], 3 + 7)
                self.assertEqual(body["totals"]["shares"], 1 + 4 + 5)

                # Filter to Facebook only
                fb_only = asyncio.run(_req(test_app, "GET", "/api/admin/social/activity-monitor?days=14&platform=facebook_page"))
                self.assertEqual(fb_only.status_code, 200)
                fb_body = fb_only.json()
                self.assertEqual(fb_body["totals"]["posts_count"], 1)
                self.assertEqual(fb_body["totals"]["reactions_breakdown"]["love"], 5)

                # Filter to TikTok only -> verify channel overview & accounts metadata
                tt_only = asyncio.run(_req(test_app, "GET", "/api/admin/social/activity-monitor?days=14&platform=tiktok"))
                self.assertEqual(tt_only.status_code, 200)
                tt_body = tt_only.json()
                self.assertEqual(tt_body["totals"]["views"], 1200)
                self.assertEqual(tt_body["totals"]["reactions"], 80)
                self.assertEqual(tt_body["totals"]["engagements"], 92)
                tt_acc = [a for a in tt_body["accounts"] if a["platform"] == "tiktok"][0]
                self.assertEqual(tt_acc["followers"], 500)
                self.assertEqual(tt_acc["fans_or_likes"], 2400)
                self.assertEqual(tt_acc["all_posts_count"], 1)
                self.assertEqual(tt_acc["missing_scopes"], [])

                # Invalid platform filter returns 422
                bad_plat = asyncio.run(_req(test_app, "GET", "/api/admin/social/activity-monitor?platform=myspace"))
                self.assertEqual(bad_plat.status_code, 422)

    def test_zalo_error_minus_220_reactive_refresh_and_snapshot_fallback_and_deltas(self) -> None:
        """Verify Zalo -220 triggers reactive token rotation, multi-day snapshot deltas, and degraded fallback on 503."""
        with _mariadb_monitor_shadow_tables("delta") as (t_fn, shadow_map):
            self._seed_account(
                shadow_map,
                platform="zalo_oa",
                external_id="zoa_rot",
                display_name="OA Rotate",
                scopes=["oa"],
                access_token="expired_zalo_tok",
            )

            worker = SocialWorker(
                connection_factory=sota_app.connection,
                table_name_fn=t_fn,
                safe_upload_path_fn=lambda _b, _f: None,
                upload_root_fn=lambda: self.root,
                audit_log_fn=write_social_audit_log,
                allowed_media_buckets=frozenset({"social"}),
                worker_id="mon-test-worker",
            )

            day1_utc = datetime(2026, 12, 28, 8, 0, 0)
            day2_utc = datetime(2026, 12, 29, 8, 0, 0)
            view_counter = {"views": 40, "followers": 1000}

            def _zalo_day_http(url: str, *, headers: dict[str, str] | None = None, **_kwargs: Any) -> SocialHTTPResponse:
                tok = (headers or {}).get("access_token", "")
                if tok == "expired_zalo_tok" and "/article/getslice" in url:
                    return SocialHTTPResponse(200, {}, {"error": -220, "message": "access_token is expired or removed"})
                if "/oa/getoa" in url:
                    return SocialHTTPResponse(200, {}, {"error": 0, "data": {"num_follower": view_counter["followers"]}})
                if "type=normal" in url:
                    return SocialHTTPResponse(
                        200,
                        {},
                        {
                            "error": 0,
                            "data": {
                                "total": 1,
                                "medias": [
                                    {
                                        "id": "art_delta_1",
                                        "title": "Bài kiểm tra tăng trưởng",
                                        "status": "show",
                                        "create_date": int(day1_utc.replace(tzinfo=timezone.utc).timestamp() * 1000),
                                        "total_view": view_counter["views"],
                                        "total_share": 2,
                                    }
                                ],
                            },
                        },
                    )
                return SocialHTTPResponse(200, {}, {"error": 0, "data": {"total": 0, "medias": []}})

            with (
                patch("social_providers.zalo_oa.safe_provider_json_request", side_effect=_zalo_day_http),
                patch(
                    "social_providers.zalo_oa.ZaloOAProvider.refresh_token",
                    return_value=TokenResult(
                        access_token=SecretStr("fresh_zalo_tok"),
                        refresh_token=SecretStr("fresh_zalo_ref"),
                        access_token_expires_at=day2_utc + timedelta(hours=25),
                    ),
                ) as mock_refresh,
            ):
                # Day 1 capture rotates expired token on -220 and stores baseline views=40, followers=1000
                worker.capture_daily_activity_snapshots(now=day1_utc)
                self.assertEqual(mock_refresh.call_count, 1)

                # Day 2 capture stores views=95 (+55 delta), followers=1012 (+12 delta)
                view_counter["views"] = 95
                view_counter["followers"] = 1012
                worker.capture_daily_activity_snapshots(now=day2_utc)

                res = build_activity_monitor_response(
                    connection_factory=sota_app.connection,
                    table_name_fn=t_fn,
                    execute_account_provider_call_fn=lambda *_a, **_kw: ("zalo_oa", {}),
                    days=7,
                    platform_filter="zalo_oa",
                    force_refresh=False,
                    now_utc=day2_utc,
                )
                self.assertEqual(res["snapshot_days_recorded"], 2)
                snap_day2 = [d for d in res["daily_by_snapshot"] if d["date"] == "2026-12-29"][0]
                self.assertEqual(snap_day2["views"], 55)
                self.assertEqual(snap_day2["followers_delta"], 12)

            # Now simulate Zalo API 503 outage on force_refresh=True -> must degrade gracefully to Day 2 snapshot!
            test_app = _build_monitor_test_app(table_name_fn=t_fn, upload_root=self.root)
            with patch(
                "social_providers.zalo_oa.safe_provider_json_request",
                side_effect=SocialAPIError(503, "provider_unavailable", "Zalo OA đang bảo trì tạm thời.", retryable=True),
            ):
                degraded_resp = asyncio.run(
                    _req(test_app, "GET", "/api/admin/social/activity-monitor?days=7&platform=zalo_oa&refresh=true")
                )
                self.assertEqual(degraded_resp.status_code, 200)
                d_body = degraded_resp.json()
                zoa_summary = [p for p in d_body["platforms"] if p["platform"] == "zalo_oa"][0]
                self.assertEqual(zoa_summary["status"], "degraded")
                self.assertEqual(zoa_summary["followers"], 1012)
                self.assertEqual(zoa_summary["views"], 95)

    def test_monitor_tables_locked_out_of_generic_crud(self) -> None:
        """Ensure social_account_daily_metrics and social_post_daily_metrics are blocked in generic_resource_name."""
        for res_name in ("social_account_daily_metrics", "social_post_daily_metrics"):
            with self.assertRaises(sota_app.HTTPException) as ctx:
                sota_app.generic_resource_name(res_name)
            self.assertEqual(ctx.exception.status_code, 404)

    def test_custom_dmy_date_range_filtering_and_granularity_modes(self) -> None:
        """Verify dd/mm/yyyy X -> Y date range filtering, day/week/month granularity, and 422 validation."""
        with _mariadb_monitor_shadow_tables("dmy_range") as (t_fn, shadow_map):
            self._seed_account(
                shadow_map,
                platform="facebook_page",
                external_id="fb_range_1",
                display_name="TITKUL Range Page",
                scopes=["pages_show_list", "pages_read_engagement"],
            )
            test_app = _build_monitor_test_app(table_name_fn=t_fn, upload_root=self.root)

            def _fake_fb_range(url: str, **_kwargs: Any) -> SocialHTTPResponse:
                if "/published_posts" in url:
                    return SocialHTTPResponse(
                        200,
                        {},
                        {
                            "data": [
                                {
                                    "id": "fb_1_dec",
                                    "message": "Bài tháng 12",
                                    "created_time": "2026-12-25T04:00:00+0000",
                                    "reactions": {"summary": {"total_count": 10}},
                                    "rx_like": {"summary": {"total_count": 10}},
                                    "comments": {"summary": {"total_count": 1}},
                                    "shares": {"count": 1},
                                },
                                {
                                    "id": "fb_1_oct",
                                    "message": "Bài tháng 10",
                                    "created_time": "2026-10-20T04:00:00+0000",
                                    "reactions": {"summary": {"total_count": 25}},
                                    "rx_like": {"summary": {"total_count": 20}},
                                    "rx_love": {"summary": {"total_count": 5}},
                                    "comments": {"summary": {"total_count": 2}},
                                    "shares": {"count": 3},
                                },
                                {
                                    "id": "fb_1_2024",
                                    "message": "Bài năm 2024",
                                    "created_time": "2024-07-15T04:00:00+0000",
                                    "reactions": {"summary": {"total_count": 40}},
                                    "rx_like": {"summary": {"total_count": 40}},
                                    "comments": {"summary": {"total_count": 0}},
                                    "shares": {"count": 0},
                                },
                            ]
                        },
                    )
                if "/videos" in url:
                    return SocialHTTPResponse(200, {}, {"data": []})
                return SocialHTTPResponse(200, {}, {"id": "fb_range_1", "followers_count": 623})

            with patch("social_providers.facebook_page.safe_provider_json_request", side_effect=_fake_fb_range):
                # 1. Exact dd/mm/yyyy range for October 2026 -> only October post included!
                r_oct = asyncio.run(
                    _req(
                        test_app,
                        "GET",
                        "/api/admin/social/activity-monitor?start_date=01/10/2026&end_date=31/10/2026&refresh=true",
                    )
                )
                self.assertEqual(r_oct.status_code, 200)
                b_oct = r_oct.json()
                self.assertEqual(b_oct["start_date_vn"], "01/10/2026")
                self.assertEqual(b_oct["end_date_vn"], "31/10/2026")
                self.assertEqual(b_oct["effective_granularity"], "day")
                self.assertEqual(b_oct["days"], 31)
                self.assertEqual(b_oct["totals"]["posts_count"], 1)
                self.assertEqual(b_oct["totals"]["all_posts_count"], 3)
                self.assertEqual(b_oct["totals"]["engagements"], 30)
                self.assertEqual(b_oct["earliest_post_date"], "2024-07-15")

                # 2. Multi-year range 01/07/2024 -> 29/12/2026 -> auto-buckets by month & includes all 3 posts
                r_multi = asyncio.run(
                    _req(
                        test_app,
                        "GET",
                        "/api/admin/social/activity-monitor?start_date=01/07/2024&end_date=29/12/2026",
                    )
                )
                self.assertEqual(r_multi.status_code, 200)
                b_multi = r_multi.json()
                self.assertEqual(b_multi["effective_granularity"], "month")
                self.assertEqual(b_multi["totals"]["posts_count"], 3)
                self.assertEqual(len(b_multi["daily_by_publish_date"]), 30)

                # 3. Invalid reversed range or impossible calendar date -> 422
                r_rev = asyncio.run(
                    _req(
                        test_app,
                        "GET",
                        "/api/admin/social/activity-monitor?start_date=29/12/2026&end_date=01/10/2026",
                    )
                )
                self.assertEqual(r_rev.status_code, 422)
                r_bad = asyncio.run(
                    _req(
                        test_app,
                        "GET",
                        "/api/admin/social/activity-monitor?start_date=31/02/2026&end_date=29/12/2026",
                    )
                )
                self.assertEqual(r_bad.status_code, 422)


if __name__ == "__main__":
    unittest.main()
