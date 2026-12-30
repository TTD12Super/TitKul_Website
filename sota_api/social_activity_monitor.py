from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
import json
import re
import threading
import time
from typing import Any, Callable

from fastapi import APIRouter, Depends, Query
from starlette.concurrency import run_in_threadpool

from social_security import SocialAPIError, format_utc_iso8601, redact_sensitive_text, utc_now

VN_TZ = timezone(timedelta(hours=7))
MONITORED_PLATFORMS: tuple[str, ...] = ("zalo_oa", "facebook_page", "tiktok")
REACTION_KEYS: tuple[str, ...] = ("like", "love", "haha", "wow", "sad", "angry")
MAX_DATE_RANGE_DAYS = 3660  # Up to 10 years (covers 2020 -> 2030+)

_TABLES_ENSURED_LOCK = threading.Lock()
_TABLES_ENSURED_SIGNATURES: set[str] = set()

_MONITOR_COLLECT_LOCK = threading.Lock()
_MONITOR_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_MONITOR_CACHE_TTL_SECONDS = 600.0


def _empty_reactions() -> dict[str, int]:
    return {k: 0 for k in REACTION_KEYS}


def _add_reactions(dst: dict[str, int], src: dict[str, Any] | None) -> None:
    if not isinstance(src, dict):
        return
    for k in REACTION_KEYS:
        try:
            dst[k] = dst.get(k, 0) + max(0, int(src.get(k) or 0))
        except (TypeError, ValueError):
            pass


def parse_filter_date(raw_val: str | None, *, field_name: str) -> date | None:
    """Parse either ISO YYYY-MM-DD or Vietnamese DD/MM/YYYY (or DD-MM-YYYY) into a calendar date."""
    if raw_val is None:
        return None
    text = str(raw_val).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            parsed = datetime.strptime(text, fmt).date()
            if parsed.year < 2000 or parsed.year > 2100:
                raise ValueError("year out of supported range")
            return parsed
        except ValueError:
            continue
    raise SocialAPIError(
        status_code=422,
        code="invalid_date_format",
        message=f"Trường {field_name} không đúng định dạng ngày hợp lệ (nhận dd/mm/yyyy hoặc yyyy-mm-dd).",
    )


def format_vn_date_dmy(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def parse_remote_post_datetime_utc(raw_val: Any) -> datetime | None:
    """Normalize Meta ISO-8601, Zalo ms/sec epoch or dd/mm/yyyy, and TikTok epoch into naive UTC datetime."""
    if raw_val is None or raw_val == "":
        return None
    if isinstance(raw_val, datetime):
        if raw_val.tzinfo is not None:
            return raw_val.astimezone(timezone.utc).replace(tzinfo=None)
        return raw_val

    if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
        ts = float(raw_val)
        if ts > 1e12:
            ts = ts / 1000.0
        if 946684800 <= ts <= 4102444800:
            return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)
        return None

    text = str(raw_val).strip()
    if not text:
        return None

    if re.fullmatch(r"\d{10,13}", text):
        ts_num = int(text)
        ts_num_f = ts_num / 1000.0 if ts_num > 10**11 else float(ts_num)
        if 946684800 <= ts_num_f <= 4102444800:
            return datetime.fromtimestamp(ts_num_f, tz=timezone.utc).replace(tzinfo=None)

    iso_cand = text
    if re.search(r"[+-]\d{4}$", iso_cand):
        iso_cand = iso_cand[:-2] + ":" + iso_cand[-2:]
    if iso_cand.endswith("Z"):
        iso_cand = iso_cand[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(iso_cand)
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        pass

    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            dt_vn = datetime.strptime(text, fmt).replace(tzinfo=VN_TZ)
            return dt_vn.astimezone(timezone.utc).replace(tzinfo=None)
        except ValueError:
            continue
    return None


def utc_naive_to_vn_date(dt_utc: datetime | None) -> date | None:
    if dt_utc is None:
        return None
    aware_utc = dt_utc.replace(tzinfo=timezone.utc) if dt_utc.tzinfo is None else dt_utc.astimezone(timezone.utc)
    return aware_utc.astimezone(VN_TZ).date()


def current_vn_date(now_utc: datetime | None = None) -> date:
    base = now_utc or utc_now()
    aware = base.replace(tzinfo=timezone.utc) if base.tzinfo is None else base.astimezone(timezone.utc)
    return aware.astimezone(VN_TZ).date()


def ensure_activity_monitor_tables(
    conn: Any,
    *,
    table_name_fn: Callable[[str], str],
) -> tuple[str, str]:
    t_acc_daily = table_name_fn("social_account_daily_metrics")
    t_post_daily = table_name_fn("social_post_daily_metrics")
    sig = f"{t_acc_daily}|{t_post_daily}"
    if sig in _TABLES_ENSURED_SIGNATURES:
        return t_acc_daily, t_post_daily

    with _TABLES_ENSURED_LOCK:
        if sig in _TABLES_ENSURED_SIGNATURES:
            return t_acc_daily, t_post_daily
        with conn.cursor() as cur:
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{t_acc_daily}` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                  `account_id` INT UNSIGNED NOT NULL,
                  `platform` VARCHAR(32) NOT NULL,
                  `snapshot_date` DATE NOT NULL,
                  `followers_count` INT UNSIGNED NOT NULL DEFAULT 0,
                  `likes_or_fans_count` INT UNSIGNED NOT NULL DEFAULT 0,
                  `talking_about_count` INT UNSIGNED NOT NULL DEFAULT 0,
                  `posts_fetched_count` INT UNSIGNED NOT NULL DEFAULT 0,
                  `cumulative_views` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `cumulative_reactions` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `cumulative_comments` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `cumulative_shares` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `reactions_breakdown_json` TEXT NULL DEFAULT NULL,
                  `updated_at` DATETIME NOT NULL,
                  PRIMARY KEY (`id`),
                  UNIQUE KEY `uq_social_acc_daily` (`account_id`, `snapshot_date`),
                  KEY `idx_social_acc_plat_day` (`platform`, `snapshot_date`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS `{t_post_daily}` (
                  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                  `account_id` INT UNSIGNED NOT NULL,
                  `platform` VARCHAR(32) NOT NULL,
                  `external_post_id` VARCHAR(191) NOT NULL,
                  `snapshot_date` DATE NOT NULL,
                  `post_created_at` DATETIME NULL DEFAULT NULL,
                  `post_type` VARCHAR(32) NOT NULL DEFAULT 'post',
                  `title` VARCHAR(300) NULL DEFAULT NULL,
                  `thumb_url` VARCHAR(600) NULL DEFAULT NULL,
                  `external_url` VARCHAR(600) NULL DEFAULT NULL,
                  `views_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `reactions_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `comments_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `shares_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_like` INT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_love` INT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_haha` INT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_wow` INT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_sad` INT UNSIGNED NOT NULL DEFAULT 0,
                  `rx_angry` INT UNSIGNED NOT NULL DEFAULT 0,
                  `updated_at` DATETIME NOT NULL,
                  PRIMARY KEY (`id`),
                  UNIQUE KEY `uq_social_post_daily` (`account_id`, `external_post_id`, `snapshot_date`),
                  KEY `idx_social_post_day` (`snapshot_date`),
                  KEY `idx_social_post_created` (`post_created_at`)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
        conn.commit()
        _TABLES_ENSURED_SIGNATURES.add(sig)
    return t_acc_daily, t_post_daily


def _persist_account_and_post_snapshot(
    conn: Any,
    *,
    t_acc_daily: str,
    t_post_daily: str,
    account_id: int,
    platform: str,
    snap_date: date,
    followers: int,
    fans_or_likes: int,
    talking_about: int,
    posts: list[dict[str, Any]],
    now_utc: datetime,
) -> None:
    cum_views = sum(max(0, int(p.get("views") or 0)) for p in posts)
    cum_rx = sum(max(0, int(p.get("reactions") or 0)) for p in posts)
    cum_cm = sum(max(0, int(p.get("comments") or 0)) for p in posts)
    cum_sh = sum(max(0, int(p.get("shares") or 0)) for p in posts)
    rx_sum = _empty_reactions()
    for p in posts:
        _add_reactions(rx_sum, p.get("reactions_breakdown"))

    with conn.cursor() as cur:
        cur.execute(
            f"""
            INSERT INTO `{t_acc_daily}`
              (`account_id`, `platform`, `snapshot_date`, `followers_count`, `likes_or_fans_count`,
               `talking_about_count`, `posts_fetched_count`, `cumulative_views`, `cumulative_reactions`,
               `cumulative_comments`, `cumulative_shares`, `reactions_breakdown_json`, `updated_at`)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
              `followers_count`=VALUES(`followers_count`),
              `likes_or_fans_count`=VALUES(`likes_or_fans_count`),
              `talking_about_count`=VALUES(`talking_about_count`),
              `posts_fetched_count`=VALUES(`posts_fetched_count`),
              `cumulative_views`=VALUES(`cumulative_views`),
              `cumulative_reactions`=VALUES(`cumulative_reactions`),
              `cumulative_comments`=VALUES(`cumulative_comments`),
              `cumulative_shares`=VALUES(`cumulative_shares`),
              `reactions_breakdown_json`=VALUES(`reactions_breakdown_json`),
              `updated_at`=VALUES(`updated_at`)
            """,
            (
                account_id,
                platform,
                snap_date,
                max(0, int(followers)),
                max(0, int(fans_or_likes)),
                max(0, int(talking_about)),
                len(posts),
                cum_views,
                cum_rx,
                cum_cm,
                cum_sh,
                json.dumps(rx_sum, separators=(",", ":")),
                now_utc,
            ),
        )
        post_rows_batch: list[tuple[Any, ...]] = []
        for p in posts:
            ext_id = str(p.get("external_post_id") or "").strip()[:191]
            if not ext_id:
                continue
            rxb = p.get("reactions_breakdown") if isinstance(p.get("reactions_breakdown"), dict) else {}
            post_rows_batch.append(
                (
                    account_id,
                    platform,
                    ext_id,
                    snap_date,
                    p.get("created_at_dt"),
                    str(p.get("post_type") or "post")[:32],
                    (str(p.get("title") or "").strip()[:300] or None),
                    (str(p.get("thumb_url") or "").strip()[:600] or None),
                    (str(p.get("external_url") or "").strip()[:600] or None),
                    max(0, int(p.get("views") or 0)),
                    max(0, int(p.get("reactions") or 0)),
                    max(0, int(p.get("comments") or 0)),
                    max(0, int(p.get("shares") or 0)),
                    max(0, int(rxb.get("like") or 0)),
                    max(0, int(rxb.get("love") or 0)),
                    max(0, int(rxb.get("haha") or 0)),
                    max(0, int(rxb.get("wow") or 0)),
                    max(0, int(rxb.get("sad") or 0)),
                    max(0, int(rxb.get("angry") or 0)),
                    now_utc,
                )
            )
        if post_rows_batch:
            cur.executemany(
                f"""
                INSERT INTO `{t_post_daily}`
                  (`account_id`, `platform`, `external_post_id`, `snapshot_date`, `post_created_at`,
                   `post_type`, `title`, `thumb_url`, `external_url`, `views_count`, `reactions_count`,
                   `comments_count`, `shares_count`, `rx_like`, `rx_love`, `rx_haha`, `rx_wow`, `rx_sad`, `rx_angry`, `updated_at`)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                  `post_created_at`=COALESCE(VALUES(`post_created_at`), `post_created_at`),
                  `post_type`=VALUES(`post_type`),
                  `title`=COALESCE(VALUES(`title`), `title`),
                  `thumb_url`=COALESCE(VALUES(`thumb_url`), `thumb_url`),
                  `external_url`=COALESCE(VALUES(`external_url`), `external_url`),
                  `views_count`=VALUES(`views_count`),
                  `reactions_count`=VALUES(`reactions_count`),
                  `comments_count`=VALUES(`comments_count`),
                  `shares_count`=VALUES(`shares_count`),
                  `rx_like`=VALUES(`rx_like`),
                  `rx_love`=VALUES(`rx_love`),
                  `rx_haha`=VALUES(`rx_haha`),
                  `rx_wow`=VALUES(`rx_wow`),
                  `rx_sad`=VALUES(`rx_sad`),
                  `rx_angry`=VALUES(`rx_angry`),
                  `updated_at`=VALUES(`updated_at`)
                """,
                post_rows_batch,
            )
    conn.commit()


_DEFAULT_PLATFORM_NOTES: dict[str, list[str]] = {
    "zalo_oa": [
        "Zalo OpenAPI v2.0 cung cấp số người quan tâm OA (num_follower), Lượt xem (total_view) và Lượt chia sẻ (total_share) cho từng bài viết & video; API bài viết không trả trường thả cảm xúc.",
    ],
    "facebook_page": [
        "Lấy trực tiếp 6 loại thả cảm xúc (Thích, Yêu thích, Haha, Wow, Buồn, Phẫn nộ), Bình luận và Chia sẻ trên từng bài đăng qua Graph API v21.0.",
    ],
    "tiktok": [
        "Lấy số liệu trực tiếp qua TikTok Display API v2.",
    ],
}


def _load_fresh_today_snapshot_for_account(
    conn: Any,
    *,
    t_acc_daily: str,
    t_post_daily: str,
    account_id: int,
    today_vn: date,
    now_utc: datetime,
    max_age_seconds: int = 4 * 3600,
) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT * FROM `{t_acc_daily}` WHERE account_id=%s AND snapshot_date=%s LIMIT 1",
            (account_id, today_vn),
        )
        acc_snap = cur.fetchone()
        if not acc_snap:
            return None
        upd = acc_snap.get("updated_at")
        if isinstance(upd, datetime):
            age_sec = (now_utc - upd).total_seconds()
            if age_sec > max_age_seconds:
                return None
        cur.execute(
            f"SELECT * FROM `{t_post_daily}` WHERE account_id=%s AND snapshot_date=%s ORDER BY id ASC",
            (account_id, today_vn),
        )
        p_rows = cur.fetchall()

    posts_out: list[dict[str, Any]] = []
    for pr in p_rows:
        posts_out.append(
            {
                "external_post_id": pr["external_post_id"],
                "post_type": pr.get("post_type") or "post",
                "status": "published",
                "title": pr.get("title") or f"Bài đăng #{pr['external_post_id']}",
                "thumb_url": pr.get("thumb_url"),
                "external_url": pr.get("external_url"),
                "raw_created_at": pr.get("post_created_at"),
                "views": int(pr.get("views_count") or 0),
                "reactions": int(pr.get("reactions_count") or 0),
                "comments": int(pr.get("comments_count") or 0),
                "shares": int(pr.get("shares_count") or 0),
                "reactions_breakdown": {
                    "like": int(pr.get("rx_like") or 0),
                    "love": int(pr.get("rx_love") or 0),
                    "haha": int(pr.get("rx_haha") or 0),
                    "wow": int(pr.get("rx_wow") or 0),
                    "sad": int(pr.get("rx_sad") or 0),
                    "angry": int(pr.get("rx_angry") or 0),
                },
            }
        )
    return {
        "followers_count": int(acc_snap.get("followers_count") or 0),
        "likes_or_fans_count": int(acc_snap.get("likes_or_fans_count") or 0),
        "talking_about_count": int(acc_snap.get("talking_about_count") or 0),
        "posts": posts_out,
        "notes": list(_DEFAULT_PLATFORM_NOTES.get(str(acc_snap.get("platform") or ""), [])),
        "_from_fresh_db_snapshot": True,
    }


def _load_fallback_snapshot_for_account(
    conn: Any,
    *,
    t_acc_daily: str,
    t_post_daily: str,
    account_id: int,
) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT * FROM `{t_acc_daily}` WHERE account_id=%s ORDER BY snapshot_date DESC LIMIT 1",
            (account_id,),
        )
        acc_snap = cur.fetchone()
        if not acc_snap:
            return None
        s_date = acc_snap["snapshot_date"]
        cur.execute(
            f"SELECT * FROM `{t_post_daily}` WHERE account_id=%s AND snapshot_date=%s ORDER BY id ASC",
            (account_id, s_date),
        )
        p_rows = cur.fetchall()
    posts_out: list[dict[str, Any]] = []
    for pr in p_rows:
        posts_out.append(
            {
                "external_post_id": pr["external_post_id"],
                "post_type": pr.get("post_type") or "post",
                "status": "published",
                "title": pr.get("title") or f"Bài đăng #{pr['external_post_id']}",
                "thumb_url": pr.get("thumb_url"),
                "external_url": pr.get("external_url"),
                "created_at_dt": pr.get("post_created_at"),
                "views": int(pr.get("views_count") or 0),
                "reactions": int(pr.get("reactions_count") or 0),
                "comments": int(pr.get("comments_count") or 0),
                "shares": int(pr.get("shares_count") or 0),
                "reactions_breakdown": {
                    "like": int(pr.get("rx_like") or 0),
                    "love": int(pr.get("rx_love") or 0),
                    "haha": int(pr.get("rx_haha") or 0),
                    "wow": int(pr.get("rx_wow") or 0),
                    "sad": int(pr.get("rx_sad") or 0),
                    "angry": int(pr.get("rx_angry") or 0),
                },
            }
        )
    return {
        "followers_count": int(acc_snap.get("followers_count") or 0),
        "likes_or_fans_count": int(acc_snap.get("likes_or_fans_count") or 0),
        "talking_about_count": int(acc_snap.get("talking_about_count") or 0),
        "posts": posts_out,
        "snapshot_fallback_date": str(s_date),
    }


def _parse_granted_scopes(raw_scopes: Any) -> list[str]:
    if isinstance(raw_scopes, list):
        return [str(s).strip() for s in raw_scopes if str(s).strip()]
    if isinstance(raw_scopes, str):
        txt = raw_scopes.strip()
        if not txt:
            return []
        if txt.startswith("["):
            try:
                parsed = json.loads(txt)
                if isinstance(parsed, list):
                    return [str(s).strip() for s in parsed if str(s).strip()]
            except Exception:
                pass
        return [part.strip() for part in txt.replace(",", " ").split() if part.strip()]
    return []


def _compute_missing_monitor_scopes(platform: str, granted_scopes: list[str]) -> list[str]:
    if platform != "tiktok":
        return []
    scope_set = set(granted_scopes)
    return [sc for sc in ("user.info.stats", "video.list") if sc not in scope_set]


def _ensure_tiktok_scope_notes(missing_scopes: list[str], notes: list[str]) -> list[str]:
    if not missing_scopes:
        return notes
    merged: list[str] = []
    if "user.info.stats" in missing_scopes:
        merged.append("Cấp thêm quyền user.info.stats trên TikTok Developer Portal để đọc số Follower và tổng Tim kênh.")
    if "video.list" in missing_scopes:
        merged.append("Cấp thêm quyền video.list trên TikTok Developer Portal để đọc Lượt xem, Tim, Bình luận và Chia sẻ từng video.")
    for item in notes:
        if item and item not in merged and item not in _DEFAULT_PLATFORM_NOTES.get("tiktok", ()):
            merged.append(item)
    return merged


def collect_raw_activity_snapshot(
    *,
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    execute_account_provider_call_fn: Callable[..., tuple[str, Any]],
    force_refresh: bool = False,
    now_utc: datetime | None = None,
    per_platform_limit: int = 200,
) -> dict[str, Any]:
    cache_key = table_name_fn("social_accounts")
    now_mono = time.monotonic()
    if not force_refresh:
        cached = _MONITOR_CACHE.get(cache_key)
        if cached is not None and (now_mono - cached[0]) < _MONITOR_CACHE_TTL_SECONDS:
            return cached[1]

    with _MONITOR_COLLECT_LOCK:
        now_mono = time.monotonic()
        if not force_refresh:
            cached = _MONITOR_CACHE.get(cache_key)
            if cached is not None and (now_mono - cached[0]) < _MONITOR_CACHE_TTL_SECONDS:
                return cached[1]

        ts_now = now_utc or utc_now()
        today_vn = current_vn_date(ts_now)
        t_accounts = table_name_fn("social_accounts")
        t_targets = table_name_fn("social_post_targets")

        with connection_factory() as conn:
            t_acc_daily, t_post_daily = ensure_activity_monitor_tables(conn, table_name_fn=table_name_fn)
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id, platform, external_account_id, display_name, status, granted_scopes, is_active "
                    f"FROM `{t_accounts}` WHERE is_active=1 AND platform IN ('zalo_oa', 'facebook_page', 'tiktok') "
                    f"ORDER BY id ASC"
                )
                active_accounts = cur.fetchall()

                cur.execute(
                    f"SELECT platform, external_post_id, published_at, created_at "
                    f"FROM `{t_targets}` WHERE external_post_id IS NOT NULL AND external_post_id != ''"
                )
                local_pub_dates: dict[tuple[str, str], datetime] = {}
                for lr in cur.fetchall():
                    dt_cand = lr.get("published_at") or lr.get("created_at")
                    if isinstance(dt_cand, datetime):
                        local_pub_dates[(str(lr["platform"]), str(lr["external_post_id"]).strip())] = dt_cand

            platform_accounts_data: dict[str, list[dict[str, Any]]] = {p: [] for p in MONITORED_PLATFORMS}
            all_posts: list[dict[str, Any]] = []

            for acc_row in active_accounts:
                acc_id = int(acc_row["id"])
                plat = str(acc_row["platform"])
                disp_name = str(acc_row.get("display_name") or f"{plat} #{acc_id}")
                acc_status = str(acc_row.get("status") or "connected")
                granted_scopes = _parse_granted_scopes(acc_row.get("granted_scopes"))
                missing_scopes = _compute_missing_monitor_scopes(plat, granted_scopes)

                if acc_status != "connected":
                    fb_snap = _load_fallback_snapshot_for_account(
                        conn,
                        t_acc_daily=t_acc_daily,
                        t_post_daily=t_post_daily,
                        account_id=acc_id,
                    )
                    platform_accounts_data[plat].append(
                        {
                            "account_id": acc_id,
                            "display_name": disp_name,
                            "status": acc_status,
                            "followers": (fb_snap or {}).get("followers_count", 0),
                            "fans_or_likes": (fb_snap or {}).get("likes_or_fans_count", 0),
                            "channel_video_count": 0,
                            "talking_about": (fb_snap or {}).get("talking_about_count", 0),
                            "granted_scopes": granted_scopes,
                            "missing_scopes": missing_scopes,
                            "posts": [],
                            "notes": _ensure_tiktok_scope_notes(missing_scopes, []) if plat == "tiktok" else [],
                            "error": "Tài khoản cần ủy quyền lại token OAuth để cập nhật số liệu mới nhất.",
                        }
                    )
                    continue

                raw_metrics: dict[str, Any] | None = None
                err_msg: str | None = None
                if not force_refresh:
                    raw_metrics = _load_fresh_today_snapshot_for_account(
                        conn,
                        t_acc_daily=t_acc_daily,
                        t_post_daily=t_post_daily,
                        account_id=acc_id,
                        today_vn=today_vn,
                        now_utc=ts_now,
                    )

                if raw_metrics is None:
                    try:
                        _, fetched = execute_account_provider_call_fn(
                            conn,
                            account_id=acc_id,
                            call_fn=lambda prov, acc: prov.get_activity_metrics(acc, limit=per_platform_limit),
                        )
                        raw_metrics = fetched if isinstance(fetched, dict) else {}
                    except SocialAPIError as exc:
                        err_msg = redact_sensitive_text(exc.message, 220)
                    except Exception as exc:
                        err_msg = redact_sensitive_text(str(exc) or "Lỗi kết nối API nền tảng.", 220)

                if raw_metrics is not None:
                    norm_posts: list[dict[str, Any]] = []
                    for rp in raw_metrics.get("posts") or []:
                        ext_id = str(rp.get("external_post_id") or "").strip()
                        if not ext_id:
                            continue
                        dt_created = parse_remote_post_datetime_utc(rp.get("raw_created_at"))
                        if dt_created is None:
                            dt_created = local_pub_dates.get((plat, ext_id))
                        rxb = _empty_reactions()
                        _add_reactions(rxb, rp.get("reactions_breakdown"))
                        rx_cnt = max(0, int(rp.get("reactions") or 0), sum(rxb.values()))
                        cm_cnt = max(0, int(rp.get("comments") or 0))
                        sh_cnt = max(0, int(rp.get("shares") or 0))
                        vw_cnt = max(0, int(rp.get("views") or 0))
                        p_item = {
                            "platform": plat,
                            "account_id": acc_id,
                            "account_name": disp_name,
                            "external_post_id": ext_id,
                            "post_type": str(rp.get("post_type") or "post"),
                            "status": str(rp.get("status") or "published"),
                            "title": str(rp.get("title") or f"Bài đăng #{ext_id}"),
                            "thumb_url": rp.get("thumb_url"),
                            "external_url": rp.get("external_url"),
                            "created_at_dt": dt_created,
                            "created_at": format_utc_iso8601(dt_created) if dt_created else None,
                            "publish_date": utc_naive_to_vn_date(dt_created).isoformat() if dt_created else None,
                            "views": vw_cnt,
                            "reactions": rx_cnt,
                            "comments": cm_cnt,
                            "shares": sh_cnt,
                            "engagements": rx_cnt + cm_cnt + sh_cnt,
                            "reactions_breakdown": rxb,
                        }
                        norm_posts.append(p_item)
                        all_posts.append(p_item)

                    followers_val = max(0, int(raw_metrics.get("followers_count") or 0))
                    fans_val = max(0, int(raw_metrics.get("likes_or_fans_count") or 0))
                    channel_video_cnt = max(0, int(raw_metrics.get("channel_video_count") or 0))
                    talking_val = max(0, int(raw_metrics.get("talking_about_count") or 0))

                    if not raw_metrics.get("_from_fresh_db_snapshot"):
                        _persist_account_and_post_snapshot(
                            conn,
                            t_acc_daily=t_acc_daily,
                            t_post_daily=t_post_daily,
                            account_id=acc_id,
                            platform=plat,
                            snap_date=today_vn,
                            followers=followers_val,
                            fans_or_likes=fans_val,
                            talking_about=talking_val,
                            posts=norm_posts,
                            now_utc=ts_now,
                        )
                    acc_notes = list(raw_metrics.get("notes") or [])
                    if plat == "tiktok":
                        acc_notes = _ensure_tiktok_scope_notes(missing_scopes, acc_notes)
                    platform_accounts_data[plat].append(
                        {
                            "account_id": acc_id,
                            "display_name": disp_name,
                            "status": "connected",
                            "followers": followers_val,
                            "fans_or_likes": fans_val,
                            "channel_video_count": channel_video_cnt,
                            "talking_about": talking_val,
                            "granted_scopes": granted_scopes,
                            "missing_scopes": missing_scopes,
                            "posts": norm_posts,
                            "notes": acc_notes,
                            "error": None,
                        }
                    )
                else:
                    fb_snap = _load_fallback_snapshot_for_account(
                        conn,
                        t_acc_daily=t_acc_daily,
                        t_post_daily=t_post_daily,
                        account_id=acc_id,
                    )
                    fallback_posts: list[dict[str, Any]] = []
                    if fb_snap:
                        for rp in fb_snap["posts"]:
                            dt_c = rp.get("created_at_dt")
                            rx_cnt = int(rp.get("reactions") or 0)
                            cm_cnt = int(rp.get("comments") or 0)
                            sh_cnt = int(rp.get("shares") or 0)
                            p_item = {
                                "platform": plat,
                                "account_id": acc_id,
                                "account_name": disp_name,
                                "external_post_id": rp["external_post_id"],
                                "post_type": rp["post_type"],
                                "status": "published",
                                "title": rp["title"],
                                "thumb_url": rp["thumb_url"],
                                "external_url": rp["external_url"],
                                "created_at_dt": dt_c,
                                "created_at": format_utc_iso8601(dt_c) if dt_c else None,
                                "publish_date": utc_naive_to_vn_date(dt_c).isoformat() if dt_c else None,
                                "views": int(rp.get("views") or 0),
                                "reactions": rx_cnt,
                                "comments": cm_cnt,
                                "shares": sh_cnt,
                                "engagements": rx_cnt + cm_cnt + sh_cnt,
                                "reactions_breakdown": rp["reactions_breakdown"],
                            }
                            fallback_posts.append(p_item)
                            all_posts.append(p_item)
                    platform_accounts_data[plat].append(
                        {
                            "account_id": acc_id,
                            "display_name": disp_name,
                            "status": "degraded" if fb_snap else "error",
                            "followers": (fb_snap or {}).get("followers_count", 0),
                            "fans_or_likes": (fb_snap or {}).get("likes_or_fans_count", 0),
                            "channel_video_count": 0,
                            "talking_about": (fb_snap or {}).get("talking_about_count", 0),
                            "granted_scopes": granted_scopes,
                            "missing_scopes": missing_scopes,
                            "posts": fallback_posts,
                            "notes": (
                                [f"Đang hiển thị bản chụp gần nhất ngày {fb_snap['snapshot_fallback_date']} do API tạm gián đoạn."]
                                if fb_snap
                                else []
                            ),
                            "error": err_msg,
                        }
                    )

        bundle = {
            "generated_at": format_utc_iso8601(ts_now),
            "today_vn": today_vn.isoformat(),
            "platform_accounts_data": platform_accounts_data,
            "all_posts": all_posts,
        }
        _MONITOR_CACHE[cache_key] = (time.monotonic(), bundle)
        return bundle


def _resolve_granularity(span_days: int, requested: str) -> str:
    req = str(requested or "auto").strip().lower()
    if req not in {"auto", "day", "week", "month"}:
        raise SocialAPIError(
            status_code=422,
            code="invalid_granularity",
            message="Đơn vị nhóm biểu đồ chỉ nhận auto, day, week hoặc month.",
        )
    if req == "auto":
        if span_days <= 92:
            return "day"
        if span_days <= 210:
            return "week"
        return "month"
    if req == "day":
        if span_days > 366:
            return "week" if span_days <= 730 else "month"
        return "day"
    if req == "week":
        if span_days > 1830:
            return "month"
        return "week"
    return "month"


def _build_time_buckets(start_vn: date, end_vn: date, granularity: str) -> list[dict[str, Any]]:
    cross_year = start_vn.year != end_vn.year
    buckets: list[dict[str, Any]] = []

    if granularity == "day":
        span = (end_vn - start_vn).days + 1
        for i in range(span):
            d = start_vn + timedelta(days=i)
            lbl = d.strftime("%d/%m/%y") if cross_year else d.strftime("%d/%m")
            buckets.append(
                {
                    "start": d,
                    "end": d,
                    "label": lbl,
                    "full_label": format_vn_date_dmy(d),
                }
            )
        return buckets

    if granularity == "week":
        cur = start_vn
        while cur <= end_vn:
            b_end = min(end_vn, cur + timedelta(days=6))
            lbl = cur.strftime("%d/%m/%y") if cross_year else cur.strftime("%d/%m")
            full_lbl = (
                format_vn_date_dmy(cur)
                if cur == b_end
                else f"{format_vn_date_dmy(cur)} – {format_vn_date_dmy(b_end)}"
            )
            buckets.append(
                {
                    "start": cur,
                    "end": b_end,
                    "label": lbl,
                    "full_label": full_lbl,
                }
            )
            cur = b_end + timedelta(days=1)
        return buckets

    # Monthly buckets
    cur_y, cur_m = start_vn.year, start_vn.month
    while (cur_y, cur_m) <= (end_vn.year, end_vn.month):
        last_dom = calendar.monthrange(cur_y, cur_m)[1]
        b_start = max(start_vn, date(cur_y, cur_m, 1))
        b_end = min(end_vn, date(cur_y, cur_m, last_dom))
        buckets.append(
            {
                "start": b_start,
                "end": b_end,
                "label": f"{cur_m:02d}/{cur_y}",
                "full_label": f"Tháng {cur_m:02d}/{cur_y} ({format_vn_date_dmy(b_start)} – {format_vn_date_dmy(b_end)})",
            }
        )
        if cur_m == 12:
            cur_y += 1
            cur_m = 1
        else:
            cur_m += 1
    return buckets


def _find_bucket_index_for_iso_date(iso_d: str, bucket_specs: list[dict[str, Any]]) -> int | None:
    try:
        target = date.fromisoformat(iso_d)
    except ValueError:
        return None
    for idx, spec in enumerate(bucket_specs):
        if spec["start"] <= target <= spec["end"]:
            return idx
    return None


def build_activity_monitor_response(
    *,
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    execute_account_provider_call_fn: Callable[..., tuple[str, Any]],
    days: int = 30,
    start_date: str | None = None,
    end_date: str | None = None,
    granularity: str = "auto",
    platform_filter: str = "all",
    force_refresh: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    clean_plat = str(platform_filter or "all").strip().lower()
    if clean_plat not in {"all", *MONITORED_PLATFORMS}:
        raise SocialAPIError(
            status_code=422,
            code="invalid_platform_filter",
            message="Bộ lọc nền tảng chỉ chấp nhận all, zalo_oa, facebook_page hoặc tiktok.",
        )

    parsed_start = parse_filter_date(start_date, field_name="start_date")
    parsed_end = parse_filter_date(end_date, field_name="end_date")

    bundle = collect_raw_activity_snapshot(
        connection_factory=connection_factory,
        table_name_fn=table_name_fn,
        execute_account_provider_call_fn=execute_account_provider_call_fn,
        force_refresh=force_refresh,
        now_utc=now_utc,
    )

    today_vn = date.fromisoformat(bundle["today_vn"])
    clean_days_fallback = max(1, min(MAX_DATE_RANGE_DAYS, int(days)))

    if parsed_start is not None and parsed_end is not None:
        start_vn, end_vn = parsed_start, parsed_end
    elif parsed_start is not None:
        start_vn = parsed_start
        end_vn = max(parsed_start, today_vn)
    elif parsed_end is not None:
        end_vn = parsed_end
        start_vn = end_vn - timedelta(days=clean_days_fallback - 1)
    else:
        end_vn = today_vn
        start_vn = today_vn - timedelta(days=clean_days_fallback - 1)

    if start_vn > end_vn:
        raise SocialAPIError(
            status_code=422,
            code="invalid_date_range",
            message=f"Ngày bắt đầu ({format_vn_date_dmy(start_vn)}) không được lớn hơn ngày kết thúc ({format_vn_date_dmy(end_vn)}).",
        )

    span_days = (end_vn - start_vn).days + 1
    if span_days > MAX_DATE_RANGE_DAYS:
        raise SocialAPIError(
            status_code=422,
            code="date_range_too_wide",
            message=f"Khoảng thời gian giám sát tối đa {MAX_DATE_RANGE_DAYS} ngày (~10 năm) mỗi lần xem.",
        )

    eff_granularity = _resolve_granularity(span_days, granularity)
    bucket_specs = _build_time_buckets(start_vn, end_vn, eff_granularity)

    start_iso = start_vn.isoformat()
    end_iso = end_vn.isoformat()

    def _is_post_in_range(post_obj: dict[str, Any]) -> bool:
        p_d = post_obj.get("publish_date")
        if not p_d:
            # Keep undated posts only when no custom start_date/end_date was requested and span >= 30d
            return parsed_start is None and parsed_end is None and span_days >= 30
        return start_iso <= str(p_d) <= end_iso

    # All posts matching platform_filter (across all time, to inform user of full history bounds)
    plat_all_time_posts = [
        p for p in bundle["all_posts"] if clean_plat == "all" or p["platform"] == clean_plat
    ]
    dated_values = sorted(str(p["publish_date"]) for p in plat_all_time_posts if p.get("publish_date"))
    earliest_post_date = dated_values[0] if dated_values else None
    latest_post_date = dated_values[-1] if dated_values else None

    platform_summaries: list[dict[str, Any]] = []
    all_account_summaries: list[dict[str, Any]] = []
    for plat in MONITORED_PLATFORMS:
        accs = bundle["platform_accounts_data"].get(plat) or []
        if not accs:
            platform_summaries.append(
                {
                    "platform": plat,
                    "connected": False,
                    "status": "not_connected",
                    "account_count": 0,
                    "display_name": None,
                    "followers": 0,
                    "fans_or_likes": 0,
                    "talking_about": 0,
                    "posts_count": 0,
                    "all_posts_count": 0,
                    "views": 0,
                    "engagements": 0,
                    "reactions": 0,
                    "comments": 0,
                    "shares": 0,
                    "reactions_breakdown": _empty_reactions(),
                    "missing_scopes": [],
                    "accounts": [],
                    "notes": ["Chưa kết nối tài khoản trên nền tảng này."],
                    "error": None,
                }
            )
            continue

        p_rx_bd = _empty_reactions()
        p_all_posts: list[dict[str, Any]] = []
        p_notes: list[str] = []
        p_errors: list[str] = []
        p_missing_scopes: list[str] = []
        plat_acc_items: list[dict[str, Any]] = []
        for a in accs:
            a_posts = a["posts"]
            a_range_posts = [pp for pp in a_posts if _is_post_in_range(pp)]
            p_all_posts.extend(a_posts)
            for n in a.get("notes") or []:
                if n not in p_notes:
                    p_notes.append(n)
            for ms in a.get("missing_scopes") or []:
                if ms not in p_missing_scopes:
                    p_missing_scopes.append(ms)
            if a.get("error"):
                p_errors.append(a["error"])
            acc_summary_item = {
                "account_id": a["account_id"],
                "platform": plat,
                "display_name": a["display_name"],
                "status": a["status"],
                "followers": a["followers"],
                "fans_or_likes": a["fans_or_likes"],
                "talking_about": a["talking_about"],
                "posts_count": len(a_range_posts),
                "all_posts_count": max(len(a_posts), int(a.get("channel_video_count") or 0)),
                "granted_scopes": list(a.get("granted_scopes") or []),
                "missing_scopes": list(a.get("missing_scopes") or []),
            }
            plat_acc_items.append(acc_summary_item)
            all_account_summaries.append(acc_summary_item)

        p_range_posts = [pp for pp in p_all_posts if _is_post_in_range(pp)]
        for pp in p_range_posts:
            _add_reactions(p_rx_bd, pp.get("reactions_breakdown"))

        p_views = sum(pp["views"] for pp in p_range_posts)
        p_rx = sum(pp["reactions"] for pp in p_range_posts)
        p_cm = sum(pp["comments"] for pp in p_range_posts)
        p_sh = sum(pp["shares"] for pp in p_range_posts)
        p_total_public_posts = max(
            len(p_all_posts),
            sum(int(a.get("channel_video_count") or 0) for a in accs),
        )
        platform_summaries.append(
            {
                "platform": plat,
                "connected": any(a["status"] in {"connected", "degraded"} for a in accs),
                "status": accs[0]["status"],
                "account_count": len(accs),
                "display_name": ", ".join(a["display_name"] for a in accs),
                "followers": sum(a["followers"] for a in accs),
                "fans_or_likes": sum(a["fans_or_likes"] for a in accs),
                "talking_about": sum(a["talking_about"] for a in accs),
                "posts_count": len(p_range_posts),
                "all_posts_count": p_total_public_posts,
                "views": p_views,
                "engagements": p_rx + p_cm + p_sh,
                "reactions": p_rx,
                "comments": p_cm,
                "shares": p_sh,
                "reactions_breakdown": p_rx_bd,
                "missing_scopes": p_missing_scopes,
                "accounts": plat_acc_items,
                "notes": p_notes,
                "error": " • ".join(p_errors) if p_errors else None,
            }
        )

    filtered_posts_in_range = [p for p in plat_all_time_posts if _is_post_in_range(p)]
    filtered_posts_sorted = sorted(
        filtered_posts_in_range,
        key=lambda x: (
            x["created_at"] or "",
            x["engagements"],
            x["views"],
        ),
        reverse=True,
    )
    serializable_posts = [
        {k: v for k, v in p.items() if k != "created_at_dt"}
        for p in filtered_posts_sorted
    ]

    relevant_plat_summaries = [
        ps for ps in platform_summaries if clean_plat == "all" or ps["platform"] == clean_plat
    ]
    tot_rx_bd = _empty_reactions()
    for ps in relevant_plat_summaries:
        _add_reactions(tot_rx_bd, ps["reactions_breakdown"])

    totals = {
        "followers": sum(ps["followers"] for ps in relevant_plat_summaries),
        "fans_or_likes": sum(ps["fans_or_likes"] for ps in relevant_plat_summaries),
        "talking_about": sum(ps["talking_about"] for ps in relevant_plat_summaries),
        "posts_count": len(serializable_posts),
        "all_posts_count": len(plat_all_time_posts),
        "views": sum(p["views"] for p in serializable_posts),
        "engagements": sum(p["engagements"] for p in serializable_posts),
        "reactions": sum(p["reactions"] for p in serializable_posts),
        "comments": sum(p["comments"] for p in serializable_posts),
        "shares": sum(p["shares"] for p in serializable_posts),
        "reactions_breakdown": tot_rx_bd,
    }

    # Mode 1: Grouped by Post Publish Date across bucket_specs (day / week / month)
    daily_by_publish_date: list[dict[str, Any]] = []
    for spec in bucket_specs:
        daily_by_publish_date.append(
            {
                "date": spec["start"].isoformat(),
                "end_date": spec["end"].isoformat(),
                "label": spec["label"],
                "full_label": spec["full_label"],
                "posts_count": 0,
                "views": 0,
                "engagements": 0,
                "reactions": 0,
                "comments": 0,
                "shares": 0,
                "reactions_breakdown": _empty_reactions(),
                "by_platform": {
                    mp: {"posts_count": 0, "views": 0, "engagements": 0, "reactions": 0}
                    for mp in MONITORED_PLATFORMS
                },
            }
        )

    for p in serializable_posts:
        p_date = p.get("publish_date")
        if not p_date:
            continue
        b_idx = _find_bucket_index_for_iso_date(str(p_date), bucket_specs)
        if b_idx is None:
            continue
        b = daily_by_publish_date[b_idx]
        b["posts_count"] += 1
        b["views"] += p["views"]
        b["engagements"] += p["engagements"]
        b["reactions"] += p["reactions"]
        b["comments"] += p["comments"]
        b["shares"] += p["shares"]
        _add_reactions(b["reactions_breakdown"], p.get("reactions_breakdown"))
        pb = b["by_platform"][p["platform"]]
        pb["posts_count"] += 1
        pb["views"] += p["views"]
        pb["engagements"] += p["engagements"]
        pb["reactions"] += p["reactions"]

    # Mode 2: Day-over-Day Growth from Daily Snapshot DB Table aggregated into bucket_specs
    query_start = start_vn - timedelta(days=1)
    with connection_factory() as conn:
        t_acc_daily, _ = ensure_activity_monitor_tables(conn, table_name_fn=table_name_fn)
        with conn.cursor() as cur:
            if clean_plat == "all":
                cur.execute(
                    f"SELECT account_id, platform, snapshot_date, followers_count, cumulative_views, "
                    f"cumulative_reactions, cumulative_comments, cumulative_shares, reactions_breakdown_json "
                    f"FROM `{t_acc_daily}` WHERE snapshot_date >= %s AND snapshot_date <= %s "
                    f"ORDER BY account_id ASC, snapshot_date ASC",
                    (query_start, end_vn),
                )
            else:
                cur.execute(
                    f"SELECT account_id, platform, snapshot_date, followers_count, cumulative_views, "
                    f"cumulative_reactions, cumulative_comments, cumulative_shares, reactions_breakdown_json "
                    f"FROM `{t_acc_daily}` WHERE platform=%s AND snapshot_date >= %s AND snapshot_date <= %s "
                    f"ORDER BY account_id ASC, snapshot_date ASC",
                    (clean_plat, query_start, end_vn),
                )
            snap_rows = cur.fetchall()

    snaps_by_acc: dict[int, dict[str, dict[str, Any]]] = {}
    recorded_dates_set: set[str] = set()
    for sr in snap_rows:
        aid = int(sr["account_id"])
        s_iso = sr["snapshot_date"].isoformat() if hasattr(sr["snapshot_date"], "isoformat") else str(sr["snapshot_date"])
        if start_iso <= s_iso <= end_iso:
            recorded_dates_set.add(s_iso)
        try:
            rx_bd_parsed = json.loads(sr.get("reactions_breakdown_json") or "{}")
        except Exception:
            rx_bd_parsed = {}
        snaps_by_acc.setdefault(aid, {})[s_iso] = {
            "platform": str(sr["platform"]),
            "followers": int(sr.get("followers_count") or 0),
            "views": int(sr.get("cumulative_views") or 0),
            "reactions": int(sr.get("cumulative_reactions") or 0),
            "comments": int(sr.get("cumulative_comments") or 0),
            "shares": int(sr.get("cumulative_shares") or 0),
            "rx_bd": rx_bd_parsed if isinstance(rx_bd_parsed, dict) else {},
        }

    daily_by_snapshot: list[dict[str, Any]] = []
    for spec in bucket_specs:
        daily_by_snapshot.append(
            {
                "date": spec["start"].isoformat(),
                "end_date": spec["end"].isoformat(),
                "label": spec["label"],
                "full_label": spec["full_label"],
                "has_snapshot": False,
                "views": 0,
                "reactions": 0,
                "comments": 0,
                "shares": 0,
                "engagements": 0,
                "followers_delta": 0,
                "cumulative_views": 0,
                "cumulative_reactions": 0,
                "cumulative_engagements": 0,
                "reactions_breakdown": _empty_reactions(),
            }
        )

    for iso_d in sorted(recorded_dates_set):
        b_idx = _find_bucket_index_for_iso_date(iso_d, bucket_specs)
        if b_idx is None:
            continue
        sb = daily_by_snapshot[b_idx]
        d_obj = date.fromisoformat(iso_d)
        prev_iso = (d_obj - timedelta(days=1)).isoformat()

        for _aid, date_map in snaps_by_acc.items():
            curr = date_map.get(iso_d)
            if curr is None:
                continue
            sb["has_snapshot"] = True
            sb["cumulative_views"] = max(sb["cumulative_views"], curr["views"])
            sb["cumulative_reactions"] = max(sb["cumulative_reactions"], curr["reactions"])
            sb["cumulative_engagements"] = max(
                sb["cumulative_engagements"],
                curr["reactions"] + curr["comments"] + curr["shares"],
            )

            prev = date_map.get(prev_iso)
            if prev is not None:
                v_g = max(0, curr["views"] - prev["views"])
                r_g = max(0, curr["reactions"] - prev["reactions"])
                c_g = max(0, curr["comments"] - prev["comments"])
                s_g = max(0, curr["shares"] - prev["shares"])
                f_g = max(0, curr["followers"] - prev["followers"])
                sb["views"] += v_g
                sb["reactions"] += r_g
                sb["comments"] += c_g
                sb["shares"] += s_g
                sb["engagements"] += r_g + c_g + s_g
                sb["followers_delta"] += f_g
                for rk in REACTION_KEYS:
                    c_v = max(0, int(curr["rx_bd"].get(rk) or 0))
                    p_v = max(0, int(prev["rx_bd"].get(rk) or 0))
                    sb["reactions_breakdown"][rk] += max(0, c_v - p_v)
            else:
                sb["views"] += curr["views"]
                sb["reactions"] += curr["reactions"]
                sb["comments"] += curr["comments"]
                sb["shares"] += curr["shares"]
                sb["engagements"] += curr["reactions"] + curr["comments"] + curr["shares"]
                _add_reactions(sb["reactions_breakdown"], curr["rx_bd"])

    return {
        "generated_at": bundle["generated_at"],
        "timezone": "Asia/Ho_Chi_Minh",
        "today_vn": today_vn.isoformat(),
        "start_date": start_iso,
        "end_date": end_iso,
        "start_date_vn": format_vn_date_dmy(start_vn),
        "end_date_vn": format_vn_date_dmy(end_vn),
        "days": span_days,
        "requested_granularity": str(granularity or "auto").strip().lower(),
        "effective_granularity": eff_granularity,
        "earliest_post_date": earliest_post_date,
        "latest_post_date": latest_post_date,
        "platform_filter": clean_plat,
        "snapshot_days_recorded": len(recorded_dates_set),
        "totals": totals,
        "platforms": platform_summaries,
        "accounts": all_account_summaries,
        "daily_by_publish_date": daily_by_publish_date,
        "daily_by_snapshot": daily_by_snapshot,
        "posts": serializable_posts,
    }


def create_social_activity_monitor_router(
    *,
    get_current_user: Callable[..., Any],
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    execute_account_provider_call_fn: Callable[..., tuple[str, Any]],
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/admin/social/activity-monitor")
    async def get_social_activity_monitor(
        days: int = Query(default=30, ge=1, le=MAX_DATE_RANGE_DAYS),
        start_date: str | None = Query(default=None, max_length=20),
        end_date: str | None = Query(default=None, max_length=20),
        granularity: str = Query(default="auto", max_length=16),
        platform: str = Query(default="all", max_length=32),
        refresh: bool = Query(default=False),
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        return await run_in_threadpool(
            lambda: build_activity_monitor_response(
                connection_factory=connection_factory,
                table_name_fn=table_name_fn,
                execute_account_provider_call_fn=execute_account_provider_call_fn,
                days=days,
                start_date=start_date,
                end_date=end_date,
                granularity=granularity,
                platform_filter=platform,
                force_refresh=bool(refresh),
            )
        )

    return router
