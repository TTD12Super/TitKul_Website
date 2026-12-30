"""SSRF-safe Open Graph Link Preview scraper, image proxy, and local Titkul slug resolver.

Supports BOTH `http://` (port 80, e.g. Vietnamese government/portal sites like
`http://istar.doimoisangtao.vn/...`) and `https://` (port 443) with strict DNS IP-pinning
against private/loopback/link-local/metadata addresses, plus an authenticated image proxy
so Sota can display external `http://` or hotlink-protected `og:image` thumbnails cleanly.
"""
from __future__ import annotations

from collections import OrderedDict
import gzip
import html
from html.parser import HTMLParser
import http.client
import ipaddress
import re
import socket
import threading
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request
import zlib

from social_providers.base import (
    _NoRedirect,
    _PinnedHTTPSHandler,
    _is_public_ip,
    is_public_https_url,
    is_public_web_url,
)
from social_security import SocialAPIError

MAX_PREVIEW_HTML_BYTES = 262_144  # 256 KiB covers <head> + early <article> body
MAX_PREVIEW_IMAGE_BYTES = 6 * 1024 * 1024  # 6 MiB max for proxied og:image
PREVIEW_TIMEOUT_SECONDS = 6.0
MAX_REDIRECTS = 3
CACHE_TTL_SECONDS = 600.0
CACHE_MAX_ITEMS = 128
IMG_CACHE_MAX_ITEMS = 48

_URL_IN_TEXT_RE = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
_TRAILING_PUNCT = ".,;:!?)]}»”’'"
_SKIP_IMG_SUBSTRINGS = (
    "logo",
    "icon",
    "avatar",
    "favicon",
    "sprite",
    "spacer",
    "pixel",
    "tracking",
    ".svg",
)

_PREVIEW_CACHE: "OrderedDict[str, tuple[float, dict[str, Any]]]" = OrderedDict()
_PREVIEW_CACHE_LOCK = threading.Lock()

_IMAGE_CACHE: "OrderedDict[str, tuple[float, bytes, str]]" = OrderedDict()
_IMAGE_CACHE_LOCK = threading.Lock()


def extract_first_url_from_text(text: str | None) -> str | None:
    """Extract the first HTTP/HTTPS URL from post body text, trimming trailing punctuation."""
    if not text:
        return None
    match = _URL_IN_TEXT_RE.search(text)
    if not match:
        return None
    candidate = match.group(0).rstrip(_TRAILING_PUNCT)
    return candidate or None


def extract_first_public_web_url(text: str | None) -> str | None:
    """Extract the first valid public HTTP/HTTPS URL from post body text."""
    if not text:
        return None
    for match in _URL_IN_TEXT_RE.finditer(text):
        candidate = match.group(0).rstrip(_TRAILING_PUNCT)
        if is_public_web_url(candidate, allow_http=True):
            return candidate
    return None


def extract_first_public_https_url(text: str | None) -> str | None:
    """Extract the first valid public HTTPS URL from post body text."""
    if not text:
        return None
    for match in _URL_IN_TEXT_RE.finditer(text):
        candidate = match.group(0).rstrip(_TRAILING_PUNCT)
        if candidate.lower().startswith("https://") and is_public_https_url(candidate):
            return candidate
    return None


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(
        self,
        host: str,
        port: int | None = None,
        *,
        pinned_ips: tuple[str, ...],
        timeout: float | None = PREVIEW_TIMEOUT_SECONDS,
        **kwargs: Any,
    ) -> None:
        super().__init__(host, port=port, timeout=timeout, **kwargs)
        self._pinned_ips = pinned_ips

    def connect(self) -> None:
        last_exc: Exception | None = None
        target_port = self.port or 80
        for ip_str in self._pinned_ips:
            sock: socket.socket | None = None
            try:
                ip_obj = ipaddress.ip_address(ip_str)
                family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET
                sock = socket.socket(family, socket.SOCK_STREAM)
                if self.timeout is not None:
                    sock.settimeout(self.timeout)
                sock.connect((ip_str, target_port))
                self.sock = sock
                return
            except OSError as exc:
                last_exc = exc
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
                self.sock = None
        if last_exc is not None:
            raise last_exc
        raise OSError("No pinned public IP available for HTTP connection")


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, pinned_ips: list[str]) -> None:
        super().__init__()
        self._pinned_ips = tuple(pinned_ips)

    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(self._make_connection, req)

    def _make_connection(self, host: str, **kwargs: Any) -> _PinnedHTTPConnection:
        return _PinnedHTTPConnection(host, pinned_ips=self._pinned_ips, **kwargs)


def _resolve_pinned_web_ips(url: str) -> tuple[str, str, list[str]]:
    """Validate public HTTP/HTTPS URL and resolve + verify all DNS IPs are global public IPs."""
    if not is_public_web_url(url, allow_http=True):
        raise SocialAPIError(
            status_code=422,
            code="unsafe_preview_url",
            message="URL xem trước không hợp lệ hoặc trỏ vào mạng nội bộ.",
            retryable=False,
        )
    parsed = urllib.parse.urlsplit(url)
    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port or (443 if scheme == "https" else 80)

    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise SocialAPIError(
            status_code=502,
            code="preview_dns_error",
            message="Không phân giải được tên miền liên kết.",
            retryable=True,
        ) from exc

    ipv4_list: list[str] = []
    ipv6_list: list[str] = []
    for info in addr_infos:
        if info and len(info) > 4 and info[4]:
            raw_ip = str(info[4][0]).split("%", 1)[0]
            resolved = ipaddress.ip_address(raw_ip)
            if not _is_public_ip(resolved):
                raise SocialAPIError(
                    status_code=422,
                    code="ssrf_blocked",
                    message="Từ chối kết nối tới địa chỉ IP nội bộ.",
                    retryable=False,
                )
            ip_text = str(resolved)
            if resolved.version == 4:
                if ip_text not in ipv4_list:
                    ipv4_list.append(ip_text)
            else:
                if ip_text not in ipv6_list:
                    ipv6_list.append(ip_text)

    pinned_ips = ipv4_list + ipv6_list
    if not pinned_ips:
        raise SocialAPIError(
            status_code=502,
            code="preview_dns_empty",
            message="Tên miền không có địa chỉ IP công khai.",
            retryable=False,
        )
    return scheme, hostname, pinned_ips


def _open_pinned_web_url(
    start_url: str,
    *,
    accept: str,
    max_bytes: int,
) -> tuple[str, str, str, bytes]:
    """Follow up to `MAX_REDIRECTS` across HTTP/HTTPS with pinned public IP check on every hop."""
    current_url = start_url
    final_domain = ""
    for _ in range(MAX_REDIRECTS + 1):
        scheme, hostname, pinned_ips = _resolve_pinned_web_ips(current_url)
        final_domain = re.sub(r"^www\.", "", hostname, flags=re.IGNORECASE).upper()
        handler: urllib.request.BaseHandler = (
            _PinnedHTTPSHandler(pinned_ips, sni_hostname=hostname)
            if scheme == "https"
            else _PinnedHTTPHandler(pinned_ips)
        )
        opener = urllib.request.build_opener(_NoRedirect, handler)
        req = urllib.request.Request(
            current_url,
            method="GET",
            headers={
                "User-Agent": (
                    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php) "
                    "Mozilla/5.0 (compatible; TitkulSotaPreview/1.0)"
                ),
                "Accept": accept,
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        try:
            with opener.open(req, timeout=PREVIEW_TIMEOUT_SECONDS) as resp:
                status = resp.status
                headers = resp.headers
                if status in {301, 302, 303, 307, 308}:
                    loc = (headers.get("Location") or "").strip()
                    if not loc:
                        break
                    joined = urllib.parse.urljoin(current_url, loc)
                    np = urllib.parse.urlsplit(joined)
                    current_url = urllib.parse.urlunsplit((np.scheme, np.netloc, np.path, np.query, ""))
                    continue
                ctype = (headers.get("Content-Type") or "").strip()
                cenc = (headers.get("Content-Encoding") or "").strip()
                raw_chunk = resp.read(max_bytes + 1)
                if len(raw_chunk) > max_bytes:
                    raw_chunk = raw_chunk[:max_bytes]
                return current_url, final_domain, f"{ctype}||{cenc}", raw_chunk
        except urllib.error.HTTPError as http_exc:
            if http_exc.code in {301, 302, 303, 307, 308}:
                loc = ((http_exc.headers.get("Location") if http_exc.headers else "") or "").strip()
                if loc:
                    joined = urllib.parse.urljoin(current_url, loc)
                    np = urllib.parse.urlsplit(joined)
                    current_url = urllib.parse.urlunsplit((np.scheme, np.netloc, np.path, np.query, ""))
                    continue
            raise
    raise SocialAPIError(status_code=502, code="too_many_redirects", message="Quá nhiều lần chuyển hướng URL.")


def _strip_html_tags_to_excerpt(raw: str | None, max_len: int = 200) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(str(raw))
    if "&lt;" in unescaped and "<" not in unescaped:
        unescaped = html.unescape(unescaped)
    plain = re.sub(r"<[^>]+>", " ", unescaped)
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= max_len:
        return plain
    return plain[: max_len - 1].rstrip() + "…"


class _OpenGraphPageParser(HTMLParser):
    _SKIP_TEXT_PARENTS = frozenset({"script", "style", "nav", "header", "footer", "aside", "noscript", "form"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self._in_title = False
        self._title_parts: list[str] = []
        self._in_h1 = False
        self._h1_parts: list[str] = []
        self._skip_depth = 0
        self._in_p = False
        self._cur_p: list[str] = []
        self.paragraphs: list[str] = []
        self.fallback_images: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ltag = tag.lower()
        if ltag in self._SKIP_TEXT_PARENTS:
            self._skip_depth += 1
            return
        if ltag == "title":
            self._in_title = True
            return
        if ltag == "h1" and not self._h1_parts:
            self._in_h1 = True
            return
        if ltag == "p" and self._skip_depth == 0 and len(self.paragraphs) < 6:
            self._in_p = True
            self._cur_p = []
            return
        if ltag == "img" and self._skip_depth == 0 and len(self.fallback_images) < 8:
            amap = {k.lower(): (v or "").strip() for k, v in attrs if k}
            src = amap.get("src") or amap.get("data-src") or ""
            low_src = src.lower()
            if src and not low_src.startswith("data:") and not any(s in low_src for s in _SKIP_IMG_SUBSTRINGS):
                self.fallback_images.append(src)
            return
        if ltag != "meta":
            return
        attr_map = {k.lower(): (v or "").strip() for k, v in attrs if k}
        content = attr_map.get("content", "")
        if not content:
            return
        for key_attr in ("property", "name", "itemprop"):
            kval = attr_map.get(key_attr, "").lower()
            if kval and kval not in self.meta:
                self.meta[kval] = content

    def handle_endtag(self, tag: str) -> None:
        ltag = tag.lower()
        if ltag in self._SKIP_TEXT_PARENTS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif ltag == "title":
            self._in_title = False
        elif ltag == "h1":
            self._in_h1 = False
        elif ltag == "p" and self._in_p:
            self._in_p = False
            txt = re.sub(r"\s+", " ", "".join(self._cur_p)).strip()
            if len(txt) >= 45:
                self.paragraphs.append(txt)

    def handle_data(self, data: str) -> None:
        if not data:
            return
        if self._in_title:
            self._title_parts.append(data)
        elif self._in_h1:
            self._h1_parts.append(data)
        elif self._in_p and self._skip_depth == 0:
            self._cur_p.append(data)

    @property
    def html_title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self._title_parts)).strip()

    @property
    def first_h1(self) -> str:
        return re.sub(r"\s+", " ", "".join(self._h1_parts)).strip()


# Backwards-compatible alias for unit tests
_OpenGraphHeadParser = _OpenGraphPageParser


def _try_resolve_local_titkul_article(
    parsed: urllib.parse.SplitResult,
    raw_url: str,
    *,
    connection_factory: Callable[[], Any] | None,
    table_name_fn: Callable[[str], str] | None,
) -> dict[str, Any] | None:
    if connection_factory is None or table_name_fn is None:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    is_titkul_or_local = (
        host in {"localhost", "127.0.0.1", "titkul.vn", "www.titkul.vn"}
        or host.endswith(".titkul.vn")
    )
    if not is_titkul_or_local:
        return None

    segments = [urllib.parse.unquote(seg).strip() for seg in parsed.path.split("/") if seg.strip()]
    if not segments:
        return None
    slug = segments[-1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,180}", slug):
        return None

    domain_label = "TITKUL.VN" if "titkul" in host or host in {"localhost", "127.0.0.1"} else host.upper()
    try:
        with connection_factory() as conn, conn.cursor() as cur:
            for res_name, bucket in (("news", "news"), ("product", "product")):
                tbl = table_name_fn(res_name)
                cur.execute(
                    f"SELECT tenvi, motavi, noidungvi, photo FROM `{tbl}` "
                    "WHERE tenkhongdauvi=%s AND hienthi>0 ORDER BY id DESC LIMIT 1",
                    (slug,),
                )
                row = cur.fetchone()
                if row and row.get("tenvi"):
                    desc = _strip_html_tags_to_excerpt(row.get("motavi") or row.get("noidungvi"), 200)
                    photo = str(row.get("photo") or "").strip()
                    return {
                        "available": True,
                        "url": raw_url,
                        "domain": domain_label,
                        "site_name": "TITKUL",
                        "title": str(row["tenvi"]).strip()[:240],
                        "description": desc,
                        "image_url": None,
                        "local_bucket": bucket if photo else None,
                        "local_filename": photo or None,
                    }
    except Exception:
        return None
    return None


def _decompress_bytes(raw_bytes: bytes, content_encoding: str) -> bytes:
    enc = (content_encoding or "").lower().strip()
    try:
        if enc in {"gzip", "x-gzip"}:
            return gzip.decompress(raw_bytes)
        if enc == "deflate":
            try:
                return zlib.decompress(raw_bytes)
            except zlib.error:
                return zlib.decompress(raw_bytes, -zlib.MAX_WBITS)
    except Exception:
        return raw_bytes
    return raw_bytes


def _decode_response_bytes(raw_bytes: bytes, content_encoding: str, content_type: str) -> str:
    data = _decompress_bytes(raw_bytes, content_encoding)
    charset = "utf-8"
    m = re.search(r"charset=([A-Za-z0-9._-]+)", content_type or "", re.IGNORECASE)
    if m:
        charset = m.group(1).strip()
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def fetch_social_link_preview(
    raw_url: str,
    *,
    connection_factory: Callable[[], Any] | None = None,
    table_name_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """
    Fetch Open Graph preview metadata (`title`, `description`, `image_url`, `domain`)
    supporting BOTH `http://` and `https://` public websites with pinned-IP SSRF protection.
    """
    clean_url = str(raw_url or "").strip()
    if not clean_url or len(clean_url) > 2048:
        return {"available": False, "url": clean_url, "domain": "", "reason": "empty_url"}

    try:
        parsed = urllib.parse.urlsplit(clean_url)
    except ValueError:
        return {"available": False, "url": clean_url, "domain": "", "reason": "invalid_url"}

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or parsed.scheme.lower() not in {"http", "https"}:
        return {"available": False, "url": clean_url, "domain": "", "reason": "unsupported_scheme"}

    domain_label = re.sub(r"^www\.", "", host, flags=re.IGNORECASE).upper()

    # 1) Local DB lookup for Titkul's own articles/products
    local_hit = _try_resolve_local_titkul_article(
        parsed,
        clean_url,
        connection_factory=connection_factory,
        table_name_fn=table_name_fn,
    )
    if local_hit is not None:
        return local_hit

    if host in {"localhost", "127.0.0.1"}:
        return {
            "available": False,
            "url": clean_url,
            "domain": domain_label,
            "reason": "local_slug_not_found",
        }

    fetch_url = urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path, parsed.query, ""))

    now = time.monotonic()
    with _PREVIEW_CACHE_LOCK:
        cached = _PREVIEW_CACHE.get(fetch_url)
        if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
            _PREVIEW_CACHE.move_to_end(fetch_url)
            return dict(cached[1])

    try:
        final_url, final_domain, ctype_and_enc, raw_chunk = _open_pinned_web_url(
            fetch_url,
            accept="text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
            max_bytes=MAX_PREVIEW_HTML_BYTES,
        )
    except Exception:
        return {
            "available": False,
            "url": clean_url,
            "domain": domain_label,
            "reason": "unreachable_or_blocked",
        }

    ctype, cenc = (ctype_and_enc.split("||", 1) + [""])[:2]
    low_ctype = ctype.lower()
    if low_ctype and "text/html" not in low_ctype and "application/xhtml" not in low_ctype:
        return {
            "available": False,
            "url": clean_url,
            "domain": final_domain or domain_label,
            "reason": "non_html_resource",
        }

    html_text = _decode_response_bytes(raw_chunk, cenc, ctype)
    if not html_text:
        return {"available": False, "url": clean_url, "domain": final_domain or domain_label, "reason": "empty_html"}

    parser = _OpenGraphPageParser()
    try:
        parser.feed(html_text)
        parser.close()
    except Exception:
        pass

    meta = parser.meta
    title = (
        meta.get("og:title")
        or meta.get("twitter:title")
        or parser.first_h1
        or parser.html_title
    ).strip()
    description = (
        meta.get("og:description")
        or meta.get("twitter:description")
        or meta.get("description")
        or (parser.paragraphs[0] if parser.paragraphs else "")
    ).strip()
    site_name = (meta.get("og:site_name") or final_domain or domain_label).strip()

    raw_img = (
        meta.get("og:image:secure_url")
        or meta.get("og:image")
        or meta.get("og:image:url")
        or meta.get("twitter:image")
        or meta.get("twitter:image:src")
        or (parser.fallback_images[0] if parser.fallback_images else "")
    ).strip()

    safe_img_url: str | None = None
    if raw_img:
        joined_img = urllib.parse.urljoin(final_url, html.unescape(raw_img))
        iparsed = urllib.parse.urlsplit(joined_img)
        joined_img = urllib.parse.urlunsplit(
            (iparsed.scheme.lower(), iparsed.netloc, iparsed.path, iparsed.query, "")
        )
        if is_public_web_url(joined_img, allow_http=True):
            safe_img_url = joined_img

    title_clean = re.sub(r"\s+", " ", html.unescape(title)).strip()[:240]
    desc_clean = re.sub(r"\s+", " ", html.unescape(description)).strip()[:240]
    if len(desc_clean) == 240:
        desc_clean = desc_clean[:239].rstrip() + "…"

    result = {
        "available": bool(title_clean or safe_img_url),
        "url": clean_url,
        "domain": final_domain or domain_label,
        "site_name": site_name[:80],
        "title": title_clean or None,
        "description": desc_clean or None,
        "image_url": safe_img_url,
        "local_bucket": None,
        "local_filename": None,
    }

    with _PREVIEW_CACHE_LOCK:
        _PREVIEW_CACHE[fetch_url] = (time.monotonic(), result)
        while len(_PREVIEW_CACHE) > CACHE_MAX_ITEMS:
            _PREVIEW_CACHE.popitem(last=False)

    return dict(result)


def _sniff_image_mime(data: bytes) -> str | None:
    if len(data) < 12:
        return None
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def fetch_social_link_preview_image(raw_img_url: str) -> tuple[bytes, str]:
    """
    SSRF-safe proxy fetcher for `og:image` thumbnails (both `http://` and `https://`).
    Validates magic bytes so only genuine raster images (JPEG/PNG/GIF/WebP) are returned.
    """
    clean_url = str(raw_img_url or "").strip()
    if not is_public_web_url(clean_url, allow_http=True):
        raise SocialAPIError(
            status_code=422,
            code="invalid_preview_image_url",
            message="URL ảnh xem trước không hợp lệ.",
            retryable=False,
        )

    now = time.monotonic()
    with _IMAGE_CACHE_LOCK:
        cached = _IMAGE_CACHE.get(clean_url)
        if cached and (now - cached[0]) < CACHE_TTL_SECONDS:
            _IMAGE_CACHE.move_to_end(clean_url)
            return cached[1], cached[2]

    try:
        _, _, ctype_and_enc, raw_chunk = _open_pinned_web_url(
            clean_url,
            accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            max_bytes=MAX_PREVIEW_IMAGE_BYTES,
        )
    except SocialAPIError:
        raise
    except Exception as exc:
        raise SocialAPIError(
            status_code=502,
            code="preview_image_unreachable",
            message="Không tải được ảnh đại diện từ trang liên kết.",
            retryable=True,
        ) from exc

    _, cenc = (ctype_and_enc.split("||", 1) + [""])[:2]
    img_bytes = _decompress_bytes(raw_chunk, cenc)
    mime = _sniff_image_mime(img_bytes)
    if not mime:
        raise SocialAPIError(
            status_code=422,
            code="preview_image_invalid_format",
            message="Tệp ảnh đại diện của liên kết không phải định dạng ảnh hợp lệ.",
            retryable=False,
        )

    with _IMAGE_CACHE_LOCK:
        _IMAGE_CACHE[clean_url] = (time.monotonic(), img_bytes, mime)
        while len(_IMAGE_CACHE) > IMG_CACHE_MAX_ITEMS:
            _IMAGE_CACHE.popitem(last=False)

    return img_bytes, mime
