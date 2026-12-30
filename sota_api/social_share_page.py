from __future__ import annotations

import html
import json
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Any, Callable

import pymysql
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from qr_code import render_qr_png
from social_security import (
    SocialAPIError,
    format_utc_iso8601,
    generate_one_time_token,
    hash_one_time_token,
    redact_sensitive_text,
    utc_now,
)
from thumb_service import lstat_regular_file, read_regular_file_nofollow


SHARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
SAFE_SHARE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}\.[A-Za-z0-9]{2,5}$")

CONFIRM_RATE_LOCK = Lock()
CONFIRM_RATE_LOG: dict[str, list[float]] = {}
CONFIRM_RATE_LIMIT_PER_MINUTE = 10
MAX_STORED_CONFIRMATIONS = 100


def _strip_control_chars(value: str) -> str:
    return "".join(" " if (ord(ch) < 32 or ord(ch) == 127) else ch for ch in value)


def _parse_db_datetime(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None, microsecond=0)
    if isinstance(raw, str):
        clean = raw.strip().replace("Z", "")
        if not clean:
            return None
        try:
            return datetime.fromisoformat(clean).replace(tzinfo=None, microsecond=0)
        except ValueError:
            return None
    return None


def _parse_json_list(raw: Any) -> list[Any]:
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def _parse_json_dict(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _resolve_share_base_url(request: Request) -> str:
    configured = (
        os.getenv("API_PUBLIC_BASE_URL", "").strip()
        or os.getenv("PUBLIC_BASE_URL", "").strip()
    ).rstrip("/")
    if configured:
        return configured
    return str(request.base_url).strip().rstrip("/")


def _json_for_inline_script(data: Any) -> str:
    """Serialize JSON safely for embedding inside a <script nonce=...> block without XSS breakout."""
    dumped = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return (
        dumped.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _request_prefers_json(request: Request, format_query: str | None = None) -> bool:
    if format_query and format_query.strip().lower() == "json":
        return True
    accept = (request.headers.get("accept") or "").lower()
    if "application/json" in accept:
        if "text/html" not in accept:
            return True
        return accept.find("application/json") < accept.find("text/html")
    return False


def _request_prefers_html(request: Request, format_query: str | None = None) -> bool:
    if format_query and format_query.strip().lower() == "json":
        return False
    accept = (request.headers.get("accept") or "").lower()
    return "text/html" in accept and not _request_prefers_json(request, format_query)


def _check_confirm_rate_limit(client_ip: str, token_hash: str) -> None:
    now_mono = time.monotonic()
    cutoff = now_mono - 60.0
    keys = (f"ip:{client_ip}:{token_hash[:16]}", f"tok:{token_hash[:24]}")
    with CONFIRM_RATE_LOCK:
        # Opportunistic cleanup when dictionary grows.
        if len(CONFIRM_RATE_LOG) > 2048:
            stale = [k for k, vals in CONFIRM_RATE_LOG.items() if not vals or vals[-1] < cutoff]
            for k in stale:
                CONFIRM_RATE_LOG.pop(k, None)

        for key in keys:
            history = [ts for ts in CONFIRM_RATE_LOG.get(key, []) if ts >= cutoff]
            if len(history) >= CONFIRM_RATE_LIMIT_PER_MINUTE:
                CONFIRM_RATE_LOG[key] = history
                raise SocialAPIError(
                    status_code=429,
                    code="rate_limit_exceeded",
                    message="Quá nhiều yêu cầu xác nhận liên tiếp; vui lòng thử lại sau ít phút.",
                    retryable=True,
                    platform="zalo_personal",
                )
        for key in keys:
            history = [ts for ts in CONFIRM_RATE_LOG.get(key, []) if ts >= cutoff]
            history.append(now_mono)
            CONFIRM_RATE_LOG[key] = history


def _public_share_security_headers(csp: str) -> dict[str, str]:
    return {
        "Cache-Control": "private, no-store",
        "Referrer-Policy": "no-referrer",
        "X-Robots-Tag": "noindex, nofollow, noarchive",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": csp,
    }


def _render_share_error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    title_vi: str,
    message_vi: str,
    force_html_unless_json: bool = False,
    format_query: str | None = None,
) -> HTMLResponse | JSONResponse:
    safe_msg = redact_sensitive_text(message_vi, 240)
    wants_json = _request_prefers_json(request, format_query)
    wants_html = (not wants_json) if force_html_unless_json else _request_prefers_html(request, format_query)

    if wants_html:
        esc_title = html.escape(title_vi)
        esc_msg = html.escape(safe_msg)
        esc_code = html.escape(code)
        body = (
            "<!doctype html><html lang='vi'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta name='robots' content='noindex,nofollow,noarchive'>"
            f"<title>{esc_title}</title>"
            "<style>"
            "body{margin:0;padding:24px 16px;background:#f4f6fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#1e293b}"
            ".card{max-width:440px;margin:40px auto;background:#fff;border-radius:16px;padding:24px;box-shadow:0 8px 24px rgba(15,23,42,.08);text-align:center}"
            ".badge{display:inline-block;padding:4px 10px;border-radius:999px;background:#fee2e2;color:#b91c1c;font-size:12px;font-weight:600;margin-bottom:12px}"
            "h1{font-size:20px;margin:0 0 10px}p{font-size:15px;line-height:1.55;color:#475569;margin:0}"
            "</style></head><body><div class='card'>"
            f"<div class='badge'>{esc_code}</div>"
            f"<h1>{esc_title}</h1>"
            f"<p>{esc_msg}</p>"
            "</div></body></html>"
        )
        return HTMLResponse(
            content=body,
            status_code=status_code,
            headers=_public_share_security_headers(
                "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
            ),
        )

    return JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": safe_msg,
            "detail": safe_msg,
            "retryable": False,
            "platform": "zalo_personal",
        },
        headers={
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _resolve_effective_caption(post_row: dict[str, Any], target_payload: dict[str, Any]) -> str:
    custom_caption = str(target_payload.get("caption") or "").strip()
    caption = custom_caption if custom_caption else str(post_row.get("body_text") or "").strip()

    share_link = str(target_payload.get("share_url") or "").strip()
    if share_link and share_link not in caption:
        caption = f"{caption}\n\n{share_link}".strip()

    hashtags = target_payload.get("hashtags")
    if isinstance(hashtags, list) and hashtags:
        formatted: list[str] = []
        for raw_tag in hashtags:
            tag = str(raw_tag or "").strip()
            if not tag:
                continue
            prefixed = tag if tag.startswith("#") else f"#{tag}"
            if prefixed not in caption and prefixed not in formatted:
                formatted.append(prefixed)
        if formatted:
            caption = f"{caption}\n\n{' '.join(formatted)}".strip()
    return caption


def _resolve_verified_package_media(
    post_row: dict[str, Any],
    target_payload: dict[str, Any],
    *,
    allowed_buckets: frozenset[str],
    media_types: dict[str, tuple[str, str]],
    safe_upload_path_fn: Callable[[str, Any], Path | None],
) -> list[dict[str, Any]]:
    if "media" in target_payload and isinstance(target_payload.get("media"), list):
        candidates = target_payload["media"]
    else:
        candidates = _parse_json_list(post_row.get("media_json"))

    has_any_video = any(
        isinstance(c, dict) and Path(str(c.get("filename") or "")).suffix.lower() in {".mp4", ".mov", ".webm"}
        for c in candidates
    )
    verified: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        if has_any_video and item.get("role") == "video_cover":
            continue
        bucket = str(item.get("bucket") or "").strip()
        filename = str(item.get("filename") or "").strip()
        if bucket not in allowed_buckets:
            continue
        if not filename or not SAFE_SHARE_FILENAME_RE.fullmatch(filename):
            continue
        suffix = Path(filename).suffix.lower()
        type_entry = media_types.get(suffix)
        if type_entry is None:
            continue
        resolved = safe_upload_path_fn(bucket, filename)
        if resolved is None:
            continue
        try:
            st = lstat_regular_file(resolved)
        except Exception:
            continue
        mime_type, media_kind = type_entry
        width = item.get("width") if isinstance(item.get("width"), int) else None
        height = item.get("height") if isinstance(item.get("height"), int) else None
        raw_cap = item.get("caption")
        item_caption = " ".join(raw_cap.split())[:300] if isinstance(raw_cap, str) and raw_cap.strip() else None
        verified.append(
            {
                "index": len(verified),
                "bucket": bucket,
                "filename": filename,
                "resolved_path": resolved,
                "mime": mime_type,
                "media_kind": media_kind,
                "width": width,
                "height": height,
                "size": int(st.st_size),
                "caption": item_caption,
            }
        )
    return verified


def reconcile_post_state_after_manual_share(
    conn: pymysql.Connection,
    *,
    table_name_fn: Callable[[str], str],
    post_id: int,
    now: datetime,
) -> str:
    from social_worker import reconcile_social_post_state

    return reconcile_social_post_state(conn, table_name_fn=table_name_fn, post_id=post_id, now=now)


def _render_mobile_share_html(
    *,
    csp_nonce: str,
    share_token: str,
    title: str | None,
    caption: str,
    public_media: list[dict[str, Any]],
    expires_at_iso: str | None,
    allow_mobile_confirm: bool,
    target_state: str,
) -> str:
    esc_title = html.escape(title) if title else ""
    esc_caption = html.escape(caption)
    esc_expires = html.escape(expires_at_iso or "")
    already_shared = target_state == "manually_shared"

    media_cards_html: list[str] = []
    for item in public_media:
        esc_url = html.escape(item["url"], quote=True)
        esc_dl = html.escape(item["download_url"], quote=True)
        esc_fname = html.escape(item["filename"])
        item_cap_html = (
            f"<div class='media-caption' style='padding:6px 10px 0;font-size:12px;color:#334155;'>{html.escape(item['caption'])}</div>"
            if item.get("caption")
            else ""
        )
        size_kb = max(1, round(int(item["size"]) / 1024))
        dim_label = f" • {item['width']}×{item['height']}" if item.get("width") and item.get("height") else ""
        if item.get("media_kind") == "video":
            preview_tag = f"<video src='{esc_url}' controls playsinline preload='metadata'></video>"
        else:
            preview_tag = f"<img src='{esc_url}' alt='{esc_fname}' loading='eager'>"
        media_cards_html.append(
            "<div class='media-item'>"
            f"<div class='media-frame'>{preview_tag}</div>"
            f"{item_cap_html}"
            "<div class='media-meta'>"
            f"<span>Tệp #{item['index'] + 1} ({size_kb} KB{html.escape(dim_label)})</span>"
            f"<a class='dl-link' href='{esc_dl}' download='{esc_fname}'>Tải tệp này</a>"
            "</div></div>"
        )

    media_section_html = ""
    if media_cards_html:
        media_section_html = (
            "<section class='section'>"
            f"<div class='label'>Hình ảnh / Video đính kèm ({len(public_media)})</div>"
            f"<div class='media-grid'>{''.join(media_cards_html)}</div>"
            "</section>"
        )

    confirm_section_html = ""
    if allow_mobile_confirm:
        status_pill = (
            "<span class='pill pill-ok' id='confirmBadge'>Đã ghi nhận chia sẻ</span>"
            if already_shared
            else "<span class='pill' id='confirmBadge'>Chưa xác nhận</span>"
        )
        confirm_section_html = (
            "<section class='card confirm-card'>"
            f"<div class='confirm-head'><h2>2. Báo cáo đã đăng lên Zalo</h2>{status_pill}</div>"
            "<p class='hint'>Sau khi đăng lên Nhật ký Zalo thành công, nhập tên của bạn để báo về hệ thống:</p>"
            "<div class='field'>"
            "<label for='sharerName'>Tên người đăng *</label>"
            "<input id='sharerName' type='text' maxlength='100' placeholder='Ví dụ: Minh - Kinh doanh' autocomplete='name'>"
            "</div>"
            "<div class='field'>"
            "<label for='sharerNote'>Ghi chú (tùy chọn)</label>"
            "<input id='sharerNote' type='text' maxlength='300' placeholder='Ví dụ: Đã đăng Nhật ký lúc 9h'>"
            "</div>"
            "<button type='button' id='btnConfirmShared' class='btn btn-confirm'>Xác nhận đã đăng</button>"
            "</section>"
        )

    client_config = _json_for_inline_script(
        {
            "title": title or "Chia sẻ bài viết TITKUL",
            "caption": caption,
            "media": [
                {
                    "index": m["index"],
                    "filename": m["filename"],
                    "mime": m["mime"],
                    "size": m["size"],
                    "url": m["url"],
                    "download_url": m["download_url"],
                }
                for m in public_media
            ],
            "confirmUrl": f"/api/social/share/{share_token}/confirm-shared" if allow_mobile_confirm else None,
        }
    )

    title_block = f"<h1 class='post-title'>{esc_title}</h1>" if esc_title else ""
    primary_btn_label = (
        f"⚡ 1 Chạm: Copy chữ & Gửi {len(public_media)} ảnh sang Zalo"
        if public_media
        else "⚡ 1 Chạm: Copy chữ & Mở thẳng Zalo"
    )
    download_open_btn_html = (
        "<button type='button' id='btnDownloadAndOpenZalo' class='btn btn-secondary'>📥 Tải ảnh + Copy + Mở Zalo</button>"
        if public_media
        else ""
    )

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=5">
<meta name="robots" content="noindex,nofollow,noarchive">
<title>{esc_title or "Gói chia sẻ Zalo cá nhân — TITKUL"}</title>
<style>
:root {{
  --bg: #f1f5f9;
  --card: #ffffff;
  --primary: #0068ff;
  --primary-dark: #0052cc;
  --ok: #15803d;
  --ok-bg: #dcfce7;
  --warn-bg: #fef3c7;
  --warn-fg: #92400e;
  --text: #0f172a;
  --muted: #475569;
  --border: #e2e8f0;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  padding: 14px 12px 36px;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.wrap {{ max-width: 500px; margin: 0 auto; }}
.header {{
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 12px; padding: 0 4px;
}}
.brand {{ font-weight: 700; font-size: 15px; color: var(--primary); letter-spacing: .02em; }}
.exp {{ font-size: 12px; color: var(--muted); }}
.banner {{
  display: none;
  background: var(--warn-bg);
  color: var(--warn-fg);
  border: 1px solid #fcd34d;
  border-radius: 12px;
  padding: 11px 13px;
  font-size: 13.5px;
  line-height: 1.45;
  margin-bottom: 12px;
}}
.banner.show {{ display: block; }}
.card {{
  background: var(--card);
  border-radius: 16px;
  padding: 16px;
  box-shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
  margin-bottom: 14px;
}}
.post-title {{ font-size: 18px; line-height: 1.35; margin: 0 0 12px; }}
.section {{ margin-bottom: 14px; }}
.label-row {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }}
.label {{ font-size: 12.5px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; margin-bottom: 6px; }}
.label-row .label {{ margin-bottom: 0; }}
.mini-copy {{
  border: 1px solid #cbd5e1; background: #fff; color: var(--primary);
  border-radius: 8px; padding: 3px 9px; font-size: 12px; font-weight: 700; cursor: pointer;
}}
.webview-btn {{
  display: inline-block; margin-top: 8px; width: 100%; border: 0; border-radius: 10px;
  background: #d97706; color: #fff; padding: 10px 12px; font-size: 13.5px; font-weight: 700;
  text-align: center; cursor: pointer;
}}
.caption-box {{
  background: #f8fafc;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px;
  max-height: 230px;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 15px;
  line-height: 1.55;
}}
.media-grid {{ display: grid; grid-template-columns: 1fr; gap: 10px; }}
.media-item {{ border: 1px solid var(--border); border-radius: 12px; overflow: hidden; background: #f8fafc; }}
.media-frame {{ display: flex; justify-content: center; align-items: center; background: #0f172a; max-height: 300px; overflow: hidden; }}
.media-frame img, .media-frame video {{ width: 100%; max-height: 300px; object-fit: contain; display: block; }}
.media-meta {{ display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; font-size: 12.5px; color: var(--muted); }}
.dl-link {{ color: var(--primary); font-weight: 600; text-decoration: none; }}
.btn {{
  display: block; width: 100%; border: 0; border-radius: 12px;
  padding: 14px 16px; font-size: 16px; font-weight: 700; cursor: pointer;
  text-align: center; transition: opacity .15s, transform .05s;
}}
.btn:active {{ transform: scale(0.99); }}
.btn:disabled {{ opacity: 0.6; cursor: wait; }}
.btn-primary {{ background: var(--primary); color: #fff; box-shadow: 0 6px 16px rgba(0, 104, 255, 0.28); }}
.btn-primary:hover {{ background: var(--primary-dark); }}
.fallback-row {{ display: flex; gap: 8px; margin-top: 10px; }}
.btn-secondary {{
  background: #eff6ff; color: #1d4ed8; font-size: 14px; font-weight: 600;
  padding: 11px 12px; border: 1px solid #bfdbfe;
}}
.steps {{ font-size: 13px; color: var(--muted); margin: 12px 0 0; padding-left: 18px; line-height: 1.5; }}
.toast {{
  display: none; margin-top: 12px; padding: 11px 13px; border-radius: 11px;
  font-size: 14px; font-weight: 600; line-height: 1.4;
}}
.toast.ok {{ display: block; background: var(--ok-bg); color: var(--ok); border: 1px solid #86efac; }}
.toast.err {{ display: block; background: #fee2e2; color: #b91c1c; border: 1px solid #fca5a5; }}
.confirm-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }}
.confirm-head h2 {{ font-size: 16px; margin: 0; }}
.pill {{ font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px; background: #e2e8f0; color: #334155; }}
.pill-ok {{ background: var(--ok-bg); color: var(--ok); }}
.hint {{ font-size: 13.5px; color: var(--muted); margin: 0 0 12px; line-height: 1.45; }}
.field {{ margin-bottom: 10px; }}
.field label {{ display: block; font-size: 13px; font-weight: 600; margin-bottom: 4px; }}
.field input {{
  width: 100%; padding: 10px 12px; border: 1px solid #cbd5e1; border-radius: 10px;
  font-size: 15px; outline: none;
}}
.field input:focus {{ border-color: var(--primary); }}
.btn-confirm {{ background: #0f172a; color: #fff; font-size: 15px; padding: 12px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <span class="brand">TITKUL • Chia sẻ Zalo</span>
    <span class="exp">Hết hạn: {esc_expires}</span>
  </div>

  <div id="webviewBanner" class="banner">
    <strong>Bạn đang mở trong trình duyệt nhúng Zalo:</strong> Trình nhúng này chặn bảng gửi nhiều ảnh trực tiếp của điện thoại. Bấm nút bên dưới để bung ra <strong>Chrome / Safari</strong> rồi chạm 1 nút là gửi thẳng cả bộ ảnh sang Zalo!
    <button type="button" id="btnOpenExternalBrowser" class="webview-btn">🌐 Mở trang này bằng Chrome / Safari (1 chạm)</button>
  </div>

  <main class="card">
    {title_block}
    <section class="section">
      <div class="label-row">
        <div class="label">Nội dung bài đăng</div>
        <button type="button" id="btnCopyOnly" class="mini-copy">Sao chép chữ</button>
      </div>
      <div class="caption-box" id="captionBox">{esc_caption}</div>
    </section>

    {media_section_html}

    <button type="button" id="btnPrimaryShare" class="btn btn-primary">{primary_btn_label}</button>
    <div id="toastBox" class="toast" role="status" aria-live="polite"></div>

    <div class="fallback-row">
      <button type="button" id="btnCopyAndOpenZalo" class="btn btn-secondary">📲 Copy chữ &amp; Mở Zalo</button>
      {download_open_btn_html}
    </div>

    <ol class="steps">
      <li>Bấm nút xanh: hệ thống tự <strong>Copy sẵn nội dung</strong> và bật bảng chia sẻ kèm toàn bộ ảnh → chọn <strong>Zalo → Đăng Nhật ký</strong> → chạm <strong>Dán</strong> → <strong>Đăng</strong>.</li>
      <li>Nếu máy đang ở HTTP nội bộ hoặc Zalo nhúng chưa cho gửi ảnh thẳng, bấm <strong>Tải ảnh + Copy + Mở Zalo</strong> để lưu hết ảnh và nhảy thẳng sang ứng dụng Zalo.</li>
    </ol>
  </main>

  {confirm_section_html}
</div>

<script nonce="{csp_nonce}">
(function() {{
  "use strict";
  const PKG = {client_config};
  const ua = navigator.userAgent || "";
  const isIOS = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const isAndroid = /Android/i.test(ua);
  const isEmbeddedWebView = /Zalo|FBAN|FBAV|Instagram|Line\\/|MicroMessenger|BytedanceWebview/i.test(ua);
  const bannerEl = document.getElementById("webviewBanner");
  if (isEmbeddedWebView && bannerEl) {{
    bannerEl.classList.add("show");
  }}

  const toastEl = document.getElementById("toastBox");
  function showToast(msg, isError) {{
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.className = isError ? "toast err" : "toast ok";
  }}

  function openZaloApp() {{
    try {{
      if (isAndroid && !isEmbeddedWebView) {{
        window.location.href = "intent://#Intent;scheme=zalo;package=com.zing.zalo;end";
      }} else {{
        window.location.href = "zalo://";
      }}
    }} catch (_) {{
      window.location.href = "zalo://";
    }}
  }}

  function triggerDownloadAllMedia() {{
    if (!PKG.media || !PKG.media.length) return 0;
    PKG.media.forEach(function(item, idx) {{
      setTimeout(function() {{
        const a = document.createElement("a");
        a.href = item.download_url;
        a.download = item.filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
      }}, idx * 260);
    }});
    return PKG.media.length;
  }}

  const btnExternal = document.getElementById("btnOpenExternalBrowser");
  if (btnExternal) {{
    btnExternal.addEventListener("click", function() {{
      const currentHref = window.location.href;
      const stripped = currentHref.replace(/^https?:\\/\\//i, "");
      const scheme = currentHref.toLowerCase().startsWith("https://") ? "https" : "http";
      if (isAndroid) {{
        window.location.href =
          "intent://" + stripped + "#Intent;scheme=" + scheme +
          ";package=com.android.chrome;S.browser_fallback_url=" + encodeURIComponent(currentHref) + ";end;";
        return;
      }}
      if (isIOS) {{
        window.location.href = "x-safari-" + currentHref;
        setTimeout(function() {{
          showToast("Nếu iPhone chưa tự mở Safari, hãy bấm biểu tượng ⋯ ở góc trên bên phải → chọn Mở bằng Safari.", false);
        }}, 700);
        return;
      }}
      window.open(currentHref, "_blank", "noopener");
    }});
  }}

  async function copyCaptionToClipboard(text) {{
    if (navigator.clipboard && window.isSecureContext) {{
      try {{
        await navigator.clipboard.writeText(text);
        return true;
      }} catch (_) {{}}
    }}
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "readonly");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    ta.setSelectionRange(0, text.length);
    let copied = false;
    try {{
      copied = document.execCommand("copy");
    }} catch (_) {{
      copied = false;
    }}
    document.body.removeChild(ta);
    return copied;
  }}

  async function loadShareFiles() {{
    if (!PKG.media || !PKG.media.length) return [];
    const files = [];
    let totalBytes = 0;
    const maxDirectShareBytes = 25 * 1024 * 1024;
    for (const item of PKG.media) {{
      const resp = await fetch(item.url, {{ credentials: "omit", cache: "no-store" }});
      if (!resp.ok) throw new Error("Không tải được tệp media #" + (item.index + 1));
      const blob = await resp.blob();
      totalBytes += blob.size;
      if (totalBytes > maxDirectShareBytes) throw new Error("Tổng dung lượng ảnh/video vượt giới hạn chia sẻ trực tiếp.");
      files.push(new File([blob], item.filename, {{ type: item.mime || blob.type || "application/octet-stream" }}));
    }}
    return files;
  }}

  const btnPrimary = document.getElementById("btnPrimaryShare");
  const primaryButtonLabel = btnPrimary ? btnPrimary.textContent : "";
  const hasPackageMedia = Boolean(PKG.media && PKG.media.length);
  const packageMediaBytes = hasPackageMedia
    ? PKG.media.reduce((total, item) => total + Math.max(0, Number(item.size) || 0), 0)
    : 0;
  const maxDirectShareBytes = 25 * 1024 * 1024;
  let preparedShareFiles = [];
  let mediaReady = !hasPackageMedia;
  let mediaPreparationFailed = false;

  if (btnPrimary && hasPackageMedia) {{
    if (packageMediaBytes > maxDirectShareBytes) {{
      mediaPreparationFailed = true;
      mediaReady = true;
    }} else if (typeof navigator.share !== "function") {{
      mediaPreparationFailed = true;
      mediaReady = true;
    }} else {{
      mediaReady = false;
      btnPrimary.disabled = true;
      btnPrimary.textContent = "Đang chuẩn bị ảnh...";
      loadShareFiles()
        .then(function(files) {{ preparedShareFiles = files; }})
        .catch(function() {{ mediaPreparationFailed = true; }})
        .finally(function() {{
          mediaReady = true;
          btnPrimary.disabled = false;
          btnPrimary.textContent = primaryButtonLabel;
        }});
    }}
  }}

  if (btnPrimary) {{
    btnPrimary.addEventListener("click", function() {{
      if (!mediaReady) {{
        showToast("Ảnh đang được chuẩn bị. Chờ xong rồi bấm lại.", false);
        return;
      }}

      // Text-only post: copy caption and jump straight into Zalo app in 1 tap!
      if (!hasPackageMedia) {{
        captionCopyPromise.then(function(copied) {{
          if (copied) {{
            showToast("Đã copy nội dung! Đang mở thẳng ứng dụng Zalo...", false);
            setTimeout(openZaloApp, 160);
          }} else {{
            showToast("Không tự copy được. Hãy chạm giữ khung nội dung để sao chép rồi mở Zalo.", true);
          }}
        }});
        return;
      }}

      // Determine optimal Web Share payload (on iOS Safari, passing text+files together
      // frequently drops images or fails; passing files-only while caption is in clipboard
      // reliably sends ALL images straight into Zalo's Share Sheet!)
      let shareData = null;
      if (typeof navigator.share === "function" && !mediaPreparationFailed && preparedShareFiles.length === PKG.media.length) {{
        const filesOnlyPayload = {{ files: preparedShareFiles }};
        const filesAndTextPayload = {{ files: preparedShareFiles, text: PKG.caption || "", title: PKG.title || "" }};
        try {{
          if (!isIOS && typeof navigator.canShare === "function" && navigator.canShare(filesAndTextPayload)) {{
            shareData = filesAndTextPayload;
          }} else if (typeof navigator.canShare !== "function" || navigator.canShare(filesOnlyPayload)) {{
            shareData = filesOnlyPayload;
          }}
        }} catch (_) {{
          try {{
            if (typeof navigator.canShare === "function" && navigator.canShare(filesOnlyPayload)) {{
              shareData = filesOnlyPayload;
            }}
          }} catch (_e) {{
            shareData = null;
          }}
        }}
      }}

      if (shareData) {{
        btnPrimary.disabled = true;
        let sharePromise;
        try {{
          // Call Web Share synchronously inside click gesture while user activation is valid.
          sharePromise = navigator.share(shareData);
        }} catch (err) {{
          sharePromise = Promise.reject(err);
        }}
        Promise.all([Promise.resolve(sharePromise), captionCopyPromise])
          .then(function(results) {{
            if (results[1]) {{
              showToast("Đã copy sẵn chữ & gửi bộ ảnh sang bảng Chia sẻ! Chọn Zalo → Đăng Nhật ký → chạm Dán → Đăng.", false);
            }} else {{
              showToast("Đã mở bảng Chia sẻ kèm bộ ảnh! Nếu thiếu chữ, bấm nút Sao chép chữ.", false);
            }}
          }})
          .catch(function(err) {{
            if (err && err.name === "AbortError") {{
              captionCopyPromise.then(function(copied) {{
                showToast(
                  copied
                    ? "Đã copy sẵn nội dung vào bộ nhớ tạm. Bấm lại để chọn Zalo hoặc bấm Mở Zalo bên dưới."
                    : "Bạn đã đóng bảng chia sẻ.",
                  false
                );
              }});
              return;
            }}
            if (bannerEl && isEmbeddedWebView) bannerEl.classList.add("show");
            captionCopyPromise.then(function(copied) {{
              triggerDownloadAllMedia();
              showToast(
                (copied ? "Đã copy chữ & đang tải ảnh về máy! " : "Đang tải ảnh về máy! ") +
                  "Đang chuyển sang ứng dụng Zalo để bạn dán bài và chọn ảnh...",
                false
              );
              setTimeout(openZaloApp, 900);
            }});
          }})
          .finally(function() {{ btnPrimary.disabled = false; }});
        return;
      }}

      // Automatic 1-click fallback when Web Share Level 2 is unavailable (e.g. Zalo WebView or HTTP LAN):
      // Copy text + Download all images + Jump straight to Zalo app!
      if (bannerEl && isEmbeddedWebView) bannerEl.classList.add("show");
      captionCopyPromise.then(function(copied) {{
        triggerDownloadAllMedia();
        if (!isEmbeddedWebView) {{
          showToast(
            (copied ? "Đã copy chữ & tải ảnh gốc về máy! " : "Đang tải ảnh gốc về máy! ") +
              "Đang mở thẳng ứng dụng Zalo...",
            false
          );
          setTimeout(openZaloApp, 950);
        }} else {{
          showToast(
            (copied ? "Đã copy sẵn nội dung & tải ảnh về máy! " : "Đã tải ảnh về máy! ") +
              "Bấm Mở bằng Chrome/Safari ở khung vàng phía trên nếu muốn gửi thẳng bộ ảnh 1 chạm, hoặc đóng khung này để vào Nhật ký Zalo dán đăng ngay.",
            false
          );
        }}
      }});
    }});
  }}

  const btnCopyOnly = document.getElementById("btnCopyOnly");
  if (btnCopyOnly) {{
    btnCopyOnly.addEventListener("click", async function() {{
      const ok = await copyCaptionToClipboard(PKG.caption || "");
      if (ok) {{
        showToast("Đã copy nội dung vào bộ nhớ tạm!", false);
      }} else {{
        showToast("Không tự copy được; hãy chạm giữ vào khung nội dung để sao chép.", true);
      }}
    }});
  }}

  const btnCopyAndOpen = document.getElementById("btnCopyAndOpenZalo");
  if (btnCopyAndOpen) {{
    btnCopyAndOpen.addEventListener("click", async function() {{
      const ok = await copyCaptionToClipboard(PKG.caption || "");
      if (ok) {{
        showToast("Đã copy nội dung! Đang chuyển sang ứng dụng Zalo...", false);
      }} else {{
        showToast("Đang mở ứng dụng Zalo (hãy kiểm tra lại nội dung đã copy)...", true);
      }}
      setTimeout(openZaloApp, 180);
    }});
  }}

  const btnDownloadAndOpen = document.getElementById("btnDownloadAndOpenZalo");
  if (btnDownloadAndOpen && PKG.media && PKG.media.length) {{
    btnDownloadAndOpen.addEventListener("click", async function() {{
      const ok = await copyCaptionToClipboard(PKG.caption || "");
      const count = triggerDownloadAllMedia();
      showToast(
        (ok ? "Đã copy chữ & đang tải " + count + " tệp về máy! " : "Đang tải " + count + " tệp về máy! ") +
          "Sẽ mở ứng dụng Zalo ngay sau đây...",
        false
      );
      setTimeout(openZaloApp, Math.min(2200, 450 + count * 280));
    }});
  }}

  const btnConfirm = document.getElementById("btnConfirmShared");
  if (btnConfirm && PKG.confirmUrl) {{
    btnConfirm.addEventListener("click", async function() {{
      const nameInput = document.getElementById("sharerName");
      const noteInput = document.getElementById("sharerNote");
      const sharerName = (nameInput ? nameInput.value : "").trim();
      const note = (noteInput ? noteInput.value : "").trim();
      if (!sharerName) {{
        showToast("Vui lòng nhập tên người đăng trước khi xác nhận.", true);
        if (nameInput) nameInput.focus();
        return;
      }}
      btnConfirm.disabled = true;
      try {{
        const resp = await fetch(PKG.confirmUrl, {{
          method: "POST",
          headers: {{ "Content-Type": "application/json", "Accept": "application/json" }},
          body: JSON.stringify({{ sharer_name: sharerName, note: note }})
        }});
        const data = await resp.json().catch(function() {{ return {{}}; }});
        if (!resp.ok) {{
          showToast(data.message || "Không gửi được xác nhận.", true);
          return;
        }}
        const badge = document.getElementById("confirmBadge");
        if (badge) {{
          badge.textContent = "Đã ghi nhận chia sẻ";
          badge.className = "pill pill-ok";
        }}
        showToast("Đã ghi nhận báo cáo đăng Zalo thành công. Cảm ơn bạn!", false);
      }} catch (_) {{
        showToast("Lỗi kết nối mạng khi gửi xác nhận; vui lòng thử lại.", true);
      }} finally {{
        btnConfirm.disabled = false;
      }}
    }});
  }}
}})();
</script>
</body>
</html>"""


class SharePackageCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ttl_hours: int = Field(default=72, ge=1, le=720)
    ttl_minutes: int | None = Field(default=None, ge=5, le=43200)
    allow_mobile_confirm: bool = True
    revoke_previous: bool = True

    @model_validator(mode="after")
    def _normalize_ttl(self) -> "SharePackageCreateRequest":
        if self.ttl_minutes is not None:
            self.ttl_hours = max(1, min(720, (self.ttl_minutes + 59) // 60))
        return self

    @model_validator(mode="before")
    @classmethod
    def _reject_credentials(cls, data: Any) -> Any:
        from social_publishing import _assert_no_forbidden_credentials

        _assert_no_forbidden_credentials(data)
        return data


class MarkManuallySharedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = False
    sharer_label: str = Field(default="", max_length=191)
    note: str = Field(default="", max_length=300)

    @model_validator(mode="before")
    @classmethod
    def _reject_credentials(cls, data: Any) -> Any:
        from social_publishing import _assert_no_forbidden_credentials

        _assert_no_forbidden_credentials(data)
        return data


class MobileConfirmSharedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sharer_name: str = Field(..., min_length=1, max_length=100)
    note: str = Field(default="", max_length=300)

    @model_validator(mode="before")
    @classmethod
    def _reject_credentials(cls, data: Any) -> Any:
        from social_publishing import _assert_no_forbidden_credentials

        _assert_no_forbidden_credentials(data)
        return data


def create_social_share_router(
    *,
    get_current_user: Callable[..., Any],
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    safe_upload_path_fn: Callable[[str, Any], Path | None],
    allowed_media_buckets: frozenset[str],
    media_types: dict[str, tuple[str, str]],
    verify_media_magic_fn: Callable[[str, bytes], None],
    audit_log_fn: Callable[..., None],
    serialize_target_fn: Callable[[dict[str, Any]], dict[str, Any]],
) -> APIRouter:
    router = APIRouter(tags=["social-share-packages"])

    def _load_target_and_active_post(conn: pymysql.Connection, target_id: int) -> tuple[dict[str, Any], dict[str, Any]]:
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{t_targets}` WHERE id=%s LIMIT 1", (target_id,))
            target_row = cur.fetchone()
            if not target_row:
                raise SocialAPIError(404, "target_not_found", "Không tìm thấy kênh đích mạng xã hội.")
            post_id = int(target_row["post_id"])
            cur.execute(
                f"SELECT * FROM `{t_posts}` WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                (post_id,),
            )
            post_row = cur.fetchone()
            if not post_row:
                raise SocialAPIError(
                    status_code=404,
                    code="post_not_found",
                    message="Không tìm thấy bài viết gốc hoặc bài viết đã bị xóa.",
                )
        return target_row, post_row

    def _load_public_share_bundle(
        conn: pymysql.Connection,
        share_token: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """
        Look up share package + target + post by SHA-256 hash of `share_token`.
        Returns `(bundle_dict, None)` on active package, or `(None, reason)` where reason is
        `'not_found'`, `'revoked'`, `'expired'`, or `'post_deleted'`.
        """
        clean_tok = (share_token or "").strip()
        if not SHARE_TOKEN_RE.fullmatch(clean_tok):
            return None, "not_found"

        token_hash = hash_one_time_token(clean_tok)
        t_packages = table_name_fn("social_share_packages")
        t_targets = table_name_fn("social_post_targets")
        t_posts = table_name_fn("social_posts")

        with conn.cursor() as cur:
            cur.execute(
                f"SELECT pkg.*, "
                f"tgt.platform AS target_platform, tgt.state AS target_state, "
                f"tgt.platform_payload_json AS target_payload_json, "
                f"pst.title AS post_title, pst.body_text AS post_body_text, "
                f"pst.media_json AS post_media_json, pst.state AS post_state, "
                f"pst.deleted_at AS post_deleted_at "
                f"FROM `{t_packages}` pkg "
                f"LEFT JOIN `{t_targets}` tgt ON tgt.id = pkg.target_id "
                f"LEFT JOIN `{t_posts}` pst ON pst.id = pkg.post_id "
                f"WHERE pkg.token_hash=%s LIMIT 1",
                (token_hash,),
            )
            row = cur.fetchone()

        if not row:
            return None, "not_found"
        if row.get("revoked_at") is not None:
            return None, "revoked"
        if (
            row.get("post_deleted_at") is not None
            or not row.get("target_platform")
            or str(row.get("target_platform")) != "zalo_personal"
            or str(row.get("target_state")) == "deleted"
            or str(row.get("post_state")) == "cancelled"
        ):
            return None, "post_deleted"

        expires_dt = _parse_db_datetime(row.get("expires_at"))
        if expires_dt is None or expires_dt <= utc_now():
            return None, "expired"

        row["token_hash_verified"] = token_hash
        return row, None

    def _public_bundle_error_response(
        request: Request,
        reason: str,
        *,
        force_html_unless_json: bool = False,
        format_query: str | None = None,
    ) -> HTMLResponse | JSONResponse:
        if reason == "not_found":
            return _render_share_error_response(
                request,
                status_code=404,
                code="share_package_not_found",
                title_vi="Không tìm thấy liên kết chia sẻ",
                message_vi="Liên kết hoặc mã QR này không hợp lệ hoặc không tồn tại.",
                force_html_unless_json=force_html_unless_json,
                format_query=format_query,
            )
        if reason == "revoked":
            return _render_share_error_response(
                request,
                status_code=410,
                code="share_package_revoked",
                title_vi="Liên kết chia sẻ đã bị thu hồi",
                message_vi="Quản trị viên đã thu hồi mã QR này. Vui lòng yêu cầu mã chia sẻ mới.",
                force_html_unless_json=force_html_unless_json,
                format_query=format_query,
            )
        if reason == "expired":
            return _render_share_error_response(
                request,
                status_code=410,
                code="share_package_expired",
                title_vi="Liên kết chia sẻ đã hết hạn",
                message_vi="Thời hạn sử dụng của gói chia sẻ này đã kết thúc. Vui lòng tạo gói mới trên trang quản trị.",
                force_html_unless_json=force_html_unless_json,
                format_query=format_query,
            )
        return _render_share_error_response(
            request,
            status_code=410,
            code="share_package_gone",
            title_vi="Bài viết không còn khả dụng",
            message_vi="Bài viết gốc của gói chia sẻ này đã bị xóa hoặc hủy.",
            force_html_unless_json=force_html_unless_json,
            format_query=format_query,
        )

    @router.post("/api/admin/social/targets/{target_id}/share-package", status_code=201)
    def create_target_share_package(
        target_id: int,
        request: Request,
        payload: SharePackageCreateRequest | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        req = payload if payload is not None else SharePackageCreateRequest()
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_packages = table_name_fn("social_share_packages")

        with connection_factory() as conn:
            target_row, post_row = _load_target_and_active_post(conn, target_id)
            plat = str(target_row["platform"])
            if plat != "zalo_personal":
                raise SocialAPIError(
                    status_code=409,
                    code="share_package_unsupported_platform",
                    message="Gói chia sẻ QR/Mobile chỉ hỗ trợ kênh Zalo cá nhân (zalo_personal).",
                    platform=plat,
                )
            if str(post_row.get("state")) == "cancelled" or str(target_row.get("state")) == "deleted":
                raise SocialAPIError(
                    status_code=409,
                    code="target_inactive",
                    message="Không thể tạo gói chia sẻ cho bài viết đã hủy hoặc kênh đã xóa.",
                    platform="zalo_personal",
                )

            post_id = int(post_row["id"])
            target_payload = _parse_json_dict(target_row.get("platform_payload_json"))
            caption = _resolve_effective_caption(post_row, target_payload)
            verified_media = _resolve_verified_package_media(
                post_row,
                target_payload,
                allowed_buckets=allowed_media_buckets,
                media_types=media_types,
                safe_upload_path_fn=safe_upload_path_fn,
            )
            if len(verified_media) > 10:
                raise SocialAPIError(
                    status_code=422,
                    code="invalid_media",
                    message="Kênh Zalo cá nhân chỉ hỗ trợ tối đa 10 tệp đính kèm mỗi bài.",
                    platform="zalo_personal",
                )

            raw_token, token_hash = generate_one_time_token(32)
            now = utc_now()
            expires_at = now + timedelta(hours=int(req.ttl_hours))
            revoked_prev = 0

            with conn.cursor() as cur:
                if req.revoke_previous:
                    cur.execute(
                        f"UPDATE `{t_packages}` SET `revoked_at`=%s "
                        "WHERE `target_id`=%s AND `revoked_at` IS NULL",
                        (now, target_id),
                    )
                    revoked_prev = int(cur.rowcount or 0)

                cur.execute(
                    f"INSERT INTO `{t_packages}` "
                    "(`target_id`, `post_id`, `token_hash`, `created_by_admin_id`, `allow_mobile_confirm`, "
                    "`expires_at`, `revoked_at`, `open_count`, `last_opened_at`, `confirmations_json`, `created_at`) "
                    "VALUES (%s, %s, %s, %s, %s, %s, NULL, 0, NULL, %s, %s)",
                    (
                        target_id,
                        post_id,
                        token_hash,
                        admin_id,
                        1 if req.allow_mobile_confirm else 0,
                        expires_at,
                        "[]",
                        now,
                    ),
                )
                package_id = int(cur.lastrowid)

                audit_log_fn(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_label,
                    action="share_package_created",
                    object_type="social_share_package",
                    object_id=package_id,
                    platform="zalo_personal",
                    result_code="created",
                    details={
                        "target_id": target_id,
                        "post_id": post_id,
                        "ttl_hours": int(req.ttl_hours),
                        "allow_mobile_confirm": bool(req.allow_mobile_confirm),
                        "revoked_previous": revoked_prev,
                        "media_count": len(verified_media),
                    },
                )
            conn.commit()

        base = _resolve_share_base_url(request)
        share_url = f"{base}/api/social/share/{raw_token}"
        qr_png_url = f"{base}/api/social/share/{raw_token}/qr.png"
        qr_download_url = f"{base}/api/social/share/{raw_token}/qr.png?download=1"
        preview = (caption[:157].rstrip() + "...") if len(caption) > 160 else caption

        return {
            "package_id": package_id,
            "target_id": target_id,
            "post_id": post_id,
            "share_url": share_url,
            "qr_png_url": qr_png_url,
            "qr_download_url": qr_download_url,
            "expires_at": format_utc_iso8601(expires_at),
            "allow_mobile_confirm": bool(req.allow_mobile_confirm),
            "media_count": len(verified_media),
            "caption_preview": preview,
        }

    @router.get("/api/admin/social/targets/{target_id}/share-packages")
    def list_target_share_packages(
        target_id: int,
        _: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        t_packages = table_name_fn("social_share_packages")
        now = utc_now()
        with connection_factory() as conn:
            _load_target_and_active_post(conn, target_id)
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT id, target_id, post_id, created_by_admin_id, allow_mobile_confirm, "
                    f"expires_at, revoked_at, open_count, last_opened_at, confirmations_json, created_at "
                    f"FROM `{t_packages}` WHERE target_id=%s ORDER BY id DESC",
                    (target_id,),
                )
                rows = cur.fetchall()

        items: list[dict[str, Any]] = []
        for r in rows:
            exp_dt = _parse_db_datetime(r.get("expires_at"))
            is_active = r.get("revoked_at") is None and exp_dt is not None and exp_dt > now
            items.append(
                {
                    "id": int(r["id"]),
                    "target_id": int(r["target_id"]),
                    "post_id": int(r["post_id"]),
                    "created_by_admin_id": int(r.get("created_by_admin_id") or 0),
                    "expires_at": format_utc_iso8601(r.get("expires_at")),
                    "revoked_at": format_utc_iso8601(r.get("revoked_at")),
                    "is_active": bool(is_active),
                    "open_count": int(r.get("open_count") or 0),
                    "last_opened_at": format_utc_iso8601(r.get("last_opened_at")),
                    "allow_mobile_confirm": bool(int(r.get("allow_mobile_confirm") or 0)),
                    "confirmations": _parse_json_list(r.get("confirmations_json")),
                    "created_at": format_utc_iso8601(r.get("created_at")),
                }
            )
        return {"items": items}

    def _revoke_package_impl(package_id: int, current_user: dict[str, Any]) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")
        t_packages = table_name_fn("social_share_packages")
        now = utc_now()

        with connection_factory() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT id, target_id, post_id, revoked_at FROM `{t_packages}` WHERE id=%s LIMIT 1",
                (package_id,),
            )
            row = cur.fetchone()
            if not row:
                raise SocialAPIError(404, "share_package_not_found", "Không tìm thấy gói chia sẻ cần thu hồi.")

            revoked_ts = _parse_db_datetime(row.get("revoked_at")) or now
            if row.get("revoked_at") is None:
                cur.execute(
                    f"UPDATE `{t_packages}` SET `revoked_at`=%s WHERE id=%s AND `revoked_at` IS NULL",
                    (now, package_id),
                )
            audit_log_fn(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="share_package_revoked",
                object_type="social_share_package",
                object_id=package_id,
                platform="zalo_personal",
                result_code="revoked",
                details={"target_id": int(row["target_id"]), "post_id": int(row["post_id"])},
            )
            conn.commit()

        return {
            "package_id": package_id,
            "revoked": True,
            "revoked_at": format_utc_iso8601(revoked_ts),
            "is_active": False,
        }

    @router.delete("/api/admin/social/share-packages/{package_id}")
    def delete_share_package(
        package_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        return _revoke_package_impl(package_id, current_user)

    @router.post("/api/admin/social/share-packages/{package_id}/revoke")
    def post_revoke_share_package(
        package_id: int,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        return _revoke_package_impl(package_id, current_user)

    @router.post("/api/admin/social/targets/{target_id}/mark-manually-shared")
    def mark_target_manually_shared(
        target_id: int,
        payload: MarkManuallySharedRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if payload.confirmed is not True:
            raise SocialAPIError(
                status_code=422,
                code="confirmation_required",
                message="Phải xác nhận rõ ràng (confirmed=true) khi đánh dấu đã chia sẻ thủ công.",
                platform="zalo_personal",
            )

        admin_id = int(current_user["id"])
        admin_username = str(current_user.get("username") or f"admin:{admin_id}")
        clean_label = _strip_control_chars(payload.sharer_label).strip()
        effective_actor = redact_sensitive_text(clean_label or admin_username, 180)
        clean_note = redact_sensitive_text(_strip_control_chars(payload.note).strip(), 280)

        t_targets = table_name_fn("social_post_targets")
        t_accounts = table_name_fn("social_accounts")

        with connection_factory() as conn:
            target_row, post_row = _load_target_and_active_post(conn, target_id)
            plat = str(target_row["platform"])
            curr_state = str(target_row.get("state") or "")
            if plat != "zalo_personal" and curr_state not in {"manual_share_required", "manually_shared"}:
                raise SocialAPIError(
                    status_code=409,
                    code="manual_share_not_applicable",
                    message="Chỉ đánh dấu chia sẻ thủ công cho kênh Zalo cá nhân hoặc kênh ở trạng thái chia sẻ thủ công.",
                    platform=plat,
                )
            if curr_state == "deleted" or str(post_row.get("state")) == "cancelled":
                raise SocialAPIError(
                    status_code=409,
                    code="target_inactive",
                    message="Không thể đánh dấu chia sẻ trên bài viết đã hủy hoặc kênh đã xóa.",
                    platform=plat,
                )

            now = utc_now()
            post_id = int(post_row["id"])
            with conn.cursor() as cur:
                # Explicitly keep external_post_id = NULL so manual confirmation is NEVER confused with API publication!
                cur.execute(
                    f"UPDATE `{t_targets}` SET "
                    "`state`='manually_shared', `manually_shared_at`=%s, `manually_shared_by`=%s, "
                    "`external_post_id`=NULL, `updated_at`=%s WHERE id=%s",
                    (now, effective_actor, now, target_id),
                )
                next_post_state = reconcile_post_state_after_manual_share(
                    conn,
                    table_name_fn=table_name_fn,
                    post_id=post_id,
                    now=now,
                )
                audit_log_fn(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=admin_id,
                    actor_label=admin_username,
                    action="target_marked_manually_shared",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform=plat,
                    result_code="manually_shared",
                    details={
                        "post_id": post_id,
                        "manually_shared_by": effective_actor,
                        "note": clean_note or None,
                        "post_state": next_post_state,
                    },
                )
                cur.execute(
                    f"SELECT t.*, a.display_name AS account_display_name, "
                    f"a.external_account_id AS account_external_id, a.status AS account_status "
                    f"FROM `{t_targets}` t "
                    f"LEFT JOIN `{t_accounts}` a ON t.social_account_id > 0 AND a.id = t.social_account_id "
                    f"WHERE t.id=%s LIMIT 1",
                    (target_id,),
                )
                updated_row = cur.fetchone()
            conn.commit()

        result = serialize_target_fn(updated_row)
        result["post_state"] = next_post_state
        return result

    # =========================================================================
    # PUBLIC TOKEN-SCOPED ENDPOINTS (Zero Admin Cookie/JWT Required)
    # =========================================================================

    @router.get("/api/social/share/{share_token}")
    def open_public_share_package(
        share_token: str,
        request: Request,
        format: str | None = Query(default=None, max_length=16),
    ) -> Response:
        t_packages = table_name_fn("social_share_packages")
        now = utc_now()

        with connection_factory() as conn:
            bundle, err_reason = _load_public_share_bundle(conn, share_token)
            if bundle is None:
                return _public_bundle_error_response(
                    request,
                    err_reason or "not_found",
                    force_html_unless_json=True,
                    format_query=format,
                )

            pkg_id = int(bundle["id"])
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_packages}` SET `open_count` = `open_count` + 1, `last_opened_at`=%s WHERE id=%s",
                    (now, pkg_id),
                )
            conn.commit()

        post_stub = {
            "title": bundle.get("post_title"),
            "body_text": bundle.get("post_body_text"),
            "media_json": bundle.get("post_media_json"),
        }
        target_payload = _parse_json_dict(bundle.get("target_payload_json"))
        title = str(bundle["post_title"]).strip() if bundle.get("post_title") else None
        caption = _resolve_effective_caption(post_stub, target_payload)
        verified_media = _resolve_verified_package_media(
            post_stub,
            target_payload,
            allowed_buckets=allowed_media_buckets,
            media_types=media_types,
            safe_upload_path_fn=safe_upload_path_fn,
        )

        clean_tok = share_token.strip()
        public_media = [
            {
                "index": m["index"],
                "filename": m["filename"],
                "mime": m["mime"],
                "media_kind": m["media_kind"],
                "width": m["width"],
                "height": m["height"],
                "size": m["size"],
                "caption": m.get("caption"),
                "url": f"/api/social/share/{clean_tok}/media/{m['index']}",
                "download_url": f"/api/social/share/{clean_tok}/media/{m['index']}?download=1",
            }
            for m in verified_media
        ]

        expires_iso = format_utc_iso8601(bundle.get("expires_at"))
        allow_confirm = bool(int(bundle.get("allow_mobile_confirm") or 0))
        target_state = str(bundle.get("target_state") or "manual_share_required")

        if _request_prefers_json(request, format):
            return JSONResponse(
                status_code=200,
                content={
                    "title": title,
                    "caption": caption,
                    "media": public_media,
                    "expires_at": expires_iso,
                    "allow_mobile_confirm": allow_confirm,
                    "state": target_state,
                },
                headers={
                    "Cache-Control": "private, no-store",
                    "Referrer-Policy": "no-referrer",
                    "X-Robots-Tag": "noindex, nofollow, noarchive",
                    "X-Content-Type-Options": "nosniff",
                },
            )

        csp_nonce = secrets.token_urlsafe(24)
        csp_header = (
            f"default-src 'none'; "
            f"script-src 'nonce-{csp_nonce}'; "
            f"style-src 'unsafe-inline'; "
            f"img-src 'self' data: blob:; "
            f"media-src 'self' blob:; "
            f"connect-src 'self'; "
            f"frame-ancestors 'none'; "
            f"base-uri 'none'; "
            f"form-action 'none'"
        )
        html_doc = _render_mobile_share_html(
            csp_nonce=csp_nonce,
            share_token=clean_tok,
            title=title,
            caption=caption,
            public_media=public_media,
            expires_at_iso=expires_iso,
            allow_mobile_confirm=allow_confirm,
            target_state=target_state,
        )
        return HTMLResponse(
            content=html_doc,
            status_code=200,
            headers=_public_share_security_headers(csp_header),
        )

    @router.get("/api/social/share/{share_token}/media/{media_index}")
    def stream_public_share_media(
        share_token: str,
        media_index: int,
        request: Request,
        download: bool = Query(default=False),
    ) -> Response:
        with connection_factory() as conn:
            bundle, err_reason = _load_public_share_bundle(conn, share_token)
            if bundle is None:
                return _public_bundle_error_response(request, err_reason or "not_found")

        post_stub = {
            "body_text": bundle.get("post_body_text"),
            "media_json": bundle.get("post_media_json"),
        }
        target_payload = _parse_json_dict(bundle.get("target_payload_json"))
        verified_media = _resolve_verified_package_media(
            post_stub,
            target_payload,
            allowed_buckets=allowed_media_buckets,
            media_types=media_types,
            safe_upload_path_fn=safe_upload_path_fn,
        )

        if media_index < 0 or media_index >= len(verified_media):
            return _render_share_error_response(
                request,
                status_code=404,
                code="share_media_not_found",
                title_vi="Không tìm thấy tệp media",
                message_vi="Chỉ mục tệp media không tồn tại trong gói chia sẻ này.",
            )

        item = verified_media[media_index]
        if item["bucket"] not in allowed_media_buckets:
            return _render_share_error_response(
                request,
                status_code=404,
                code="share_media_not_found",
                title_vi="Không tìm thấy tệp media",
                message_vi="Kho tệp media không được phép chia sẻ.",
            )

        resolved_path = safe_upload_path_fn(item["bucket"], item["filename"])
        if resolved_path is None:
            return _render_share_error_response(
                request,
                status_code=404,
                code="share_media_not_found",
                title_vi="Không tìm thấy tệp media",
                message_vi="Tệp media nguồn không còn tồn tại.",
            )

        try:
            st = lstat_regular_file(resolved_path, not_found_detail="Không tìm thấy tệp media")
        except Exception:
            return _render_share_error_response(
                request,
                status_code=404,
                code="share_media_not_found",
                title_vi="Không tìm thấy tệp media",
                message_vi="Tệp media nguồn không còn tồn tại.",
            )
        total_size = int(st.st_size)
        with resolved_path.open("rb") as hfp:
            header_sample = hfp.read(4096)
        verify_media_magic_fn(Path(item["filename"]).suffix.lower(), header_sample)

        disposition_type = "attachment" if download else "inline"
        safe_disp_name = re.sub(r"[^A-Za-z0-9._-]", "_", item["filename"])
        headers: dict[str, str] = {
            "Accept-Ranges": "bytes",
            "Content-Disposition": f'{disposition_type}; filename="{safe_disp_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; media-src 'self'",
        }

        range_header = (request.headers.get("range") or "").strip()
        start = 0
        end = max(0, total_size - 1)
        status_code = 200
        if not download and total_size > 0 and range_header.startswith("bytes="):
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
            if m:
                g1, g2 = m.group(1), m.group(2)
                if g1 and g2:
                    start, end = int(g1), min(total_size - 1, int(g2))
                elif g1:
                    start, end = int(g1), total_size - 1
                elif g2:
                    start = max(0, total_size - int(g2))
                    end = total_size - 1
                if start > end or start >= total_size:
                    return Response(status_code=416, headers={"Content-Range": f"bytes */{total_size}"})
                status_code = 206
                headers["Content-Range"] = f"bytes {start}-{end}/{total_size}"

        content_len = (end - start + 1) if total_size > 0 else 0
        headers["Content-Length"] = str(content_len)

        def _stream_share_file():
            remaining = content_len
            with resolved_path.open("rb") as fp:
                fp.seek(start)
                while remaining > 0:
                    chunk = fp.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        from fastapi.responses import StreamingResponse
        return StreamingResponse(_stream_share_file(), status_code=status_code, media_type=item["mime"], headers=headers)

    @router.get("/api/social/share/{share_token}/qr.png")
    def render_public_share_qr_png(
        share_token: str,
        request: Request,
        s: int = Query(default=8),
        download: bool = Query(default=False),
    ) -> Response:
        if isinstance(s, bool) or not (4 <= int(s) <= 20):
            raise SocialAPIError(
                status_code=422,
                code="invalid_qr_scale",
                message="Tham số kích thước QR (s) phải nằm trong khoảng từ 4 đến 20.",
                platform="zalo_personal",
            )

        with connection_factory() as conn:
            bundle, err_reason = _load_public_share_bundle(conn, share_token)
            if bundle is None:
                return _public_bundle_error_response(request, err_reason or "not_found")

        clean_tok = share_token.strip()
        share_url = f"{_resolve_share_base_url(request)}/api/social/share/{clean_tok}"
        try:
            png_bytes = render_qr_png(share_url, scale=int(s), border=2)
        except ValueError as exc:
            raise SocialAPIError(
                status_code=422,
                code="qr_generation_failed",
                message=str(exc),
                platform="zalo_personal",
            ) from exc

        disposition_type = "attachment" if download else "inline"
        pkg_id = int(bundle["id"])
        headers = {
            "Content-Disposition": f'{disposition_type}; filename="zalo-share-{pkg_id}.png"',
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "X-Content-Type-Options": "nosniff",
        }
        return Response(content=png_bytes, media_type="image/png", headers=headers)

    @router.post("/api/social/share/{share_token}/confirm-shared")
    def confirm_mobile_share_completed(
        share_token: str,
        payload: MobileConfirmSharedRequest,
        request: Request,
    ) -> Response:
        clean_tok = (share_token or "").strip()
        if not SHARE_TOKEN_RE.fullmatch(clean_tok):
            return _public_bundle_error_response(request, "not_found")

        token_hash = hash_one_time_token(clean_tok)
        client_ip = (request.client.host if request.client and request.client.host else "unknown")
        _check_confirm_rate_limit(client_ip, token_hash)

        clean_name = redact_sensitive_text(_strip_control_chars(payload.sharer_name).strip(), 100)
        if not clean_name:
            raise SocialAPIError(
                status_code=422,
                code="invalid_sharer_name",
                message="Vui lòng nhập tên người đăng hợp lệ (1..100 ký tự).",
                platform="zalo_personal",
            )
        clean_note = redact_sensitive_text(_strip_control_chars(payload.note).strip(), 300)

        t_packages = table_name_fn("social_share_packages")
        t_targets = table_name_fn("social_post_targets")

        with connection_factory() as conn:
            bundle, err_reason = _load_public_share_bundle(conn, clean_tok)
            if bundle is None:
                return _public_bundle_error_response(request, err_reason or "not_found")

            if int(bundle.get("allow_mobile_confirm") or 0) != 1:
                raise SocialAPIError(
                    status_code=403,
                    code="mobile_confirm_disabled",
                    message="Gói chia sẻ này không cho phép gửi xác nhận từ trang di động.",
                    platform="zalo_personal",
                )

            now = utc_now()
            pkg_id = int(bundle["id"])
            target_id = int(bundle["target_id"])
            post_id = int(bundle["post_id"])

            confirmations = _parse_json_list(bundle.get("confirmations_json"))
            confirmations.append(
                {
                    "sharer_name": clean_name,
                    "note": clean_note,
                    "confirmed_at": format_utc_iso8601(now),
                }
            )
            if len(confirmations) > MAX_STORED_CONFIRMATIONS:
                confirmations = confirmations[-MAX_STORED_CONFIRMATIONS:]
            conf_json = json.dumps(confirmations, ensure_ascii=False, separators=(",", ":"))

            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE `{t_packages}` SET `confirmations_json`=%s WHERE id=%s",
                    (conf_json, pkg_id),
                )
                cur.execute(
                    f"UPDATE `{t_targets}` SET "
                    "`state`='manually_shared', `manually_shared_at`=%s, `manually_shared_by`=%s, "
                    "`external_post_id`=NULL, `updated_at`=%s WHERE id=%s",
                    (now, clean_name, now, target_id),
                )
                reconcile_post_state_after_manual_share(
                    conn,
                    table_name_fn=table_name_fn,
                    post_id=post_id,
                    now=now,
                )
                audit_log_fn(
                    conn,
                    table_name_fn=table_name_fn,
                    actor_admin_id=None,
                    actor_label=clean_name,
                    action="mobile_share_confirmed",
                    object_type="social_post_target",
                    object_id=target_id,
                    platform="zalo_personal",
                    result_code="manually_shared",
                    details={
                        "package_id": pkg_id,
                        "post_id": post_id,
                        "has_note": bool(clean_note),
                    },
                )
            conn.commit()

        return JSONResponse(
            status_code=200,
            content={
                "confirmed": True,
                "target_id": target_id,
                "state": "manually_shared",
                "manually_shared_by": clean_name,
                "manually_shared_at": format_utc_iso8601(now),
                "confirmation_count": len(confirmations),
            },
            headers={
                "Cache-Control": "private, no-store",
                "Referrer-Policy": "no-referrer",
                "X-Robots-Tag": "noindex, nofollow, noarchive",
                "X-Content-Type-Options": "nosniff",
            },
        )

    return router
