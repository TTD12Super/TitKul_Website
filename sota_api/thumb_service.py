from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import secrets
import stat
import threading
import warnings
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import HTTPException
from PIL import Image, ImageOps


PUBLIC_THUMB_BUCKETS = frozenset({
    "product",
    "color",
    "news",
    "photo",
    "gallery",
    "tags",
    "static",
    "seopage",
    "sync",
    "social",
})
PRIVATE_THUMB_BUCKETS = frozenset({"user"})
ALL_THUMB_BUCKETS = PUBLIC_THUMB_BUCKETS | PRIVATE_THUMB_BUCKETS

THUMB_IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".gif", ".webp"})
THUMB_OUTPUT_FORMATS: dict[str, tuple[str, str, str]] = {
    ".jpg": (".jpg", "JPEG", "image/jpeg"),
    ".jpeg": (".jpg", "JPEG", "image/jpeg"),
    ".png": (".png", "PNG", "image/png"),
    ".webp": (".webp", "WEBP", "image/webp"),
    ".gif": (".png", "PNG", "image/png"),
}

WATERMARK_QUERY_MAP: dict[str, str] = {
    "product": "watermark",
    "news": "watermark-news",
}

THUMB_SPEC_RE = re.compile(r"^([0-9]{1,4})x([0-9]{1,4})x([123])$")
MAX_IMAGE_PIXELS_LIMIT = 20_000_000
MAX_AUTO_DIMENSION = 4096

def _parse_positive_float_env(name: str, default: float) -> float:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        parsed = float(raw)
        return parsed if math.isfinite(parsed) and parsed > 0 else default
    except ValueError:
        return default


def _parse_positive_int_env(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
        return parsed if parsed >= 1 else default
    except ValueError:
        return default


IMAGE_PROCESS_TIMEOUT_SECONDS = _parse_positive_float_env("SOTA_IMAGE_PROCESS_TIMEOUT", 15.0)
IMAGE_PROCESS_BUSY_DETAIL = "Máy chủ đang xử lý nhiều hình ảnh cùng lúc, vui lòng thử lại"
IMAGE_PROCESS_SEMAPHORE = threading.BoundedSemaphore(_parse_positive_int_env("SOTA_IMAGE_CONCURRENCY", 4))
_IMAGE_GUARD_LOCAL = threading.local()

_THUMB_SINGLEFLIGHT_MASTER_LOCK = threading.Lock()
_THUMB_SINGLEFLIGHT_LOCKS: dict[str, tuple[threading.Lock, int]] = {}


@contextmanager
def image_process_guard(
    timeout_sec: float | None = None,
    semaphore: threading.BoundedSemaphore | None = None,
) -> Iterator[None]:
    sem = semaphore if semaphore is not None else IMAGE_PROCESS_SEMAPHORE
    held: set[int] | None = getattr(_IMAGE_GUARD_LOCAL, "held", None)
    if held is None:
        held = set()
        _IMAGE_GUARD_LOCAL.held = held
    sem_id = id(sem)
    if sem_id in held:
        yield
        return
    wait_timeout = IMAGE_PROCESS_TIMEOUT_SECONDS if timeout_sec is None else timeout_sec
    if not sem.acquire(timeout=wait_timeout):
        raise HTTPException(status_code=503, detail=IMAGE_PROCESS_BUSY_DETAIL)
    held.add(sem_id)
    try:
        yield
    finally:
        held.discard(sem_id)
        sem.release()


@contextmanager
def thumb_singleflight_lock(cache_key: str) -> Iterator[None]:
    with _THUMB_SINGLEFLIGHT_MASTER_LOCK:
        existing = _THUMB_SINGLEFLIGHT_LOCKS.get(cache_key)
        if existing is None:
            key_lock = threading.Lock()
            _THUMB_SINGLEFLIGHT_LOCKS[cache_key] = (key_lock, 1)
        else:
            key_lock, refcount = existing
            _THUMB_SINGLEFLIGHT_LOCKS[cache_key] = (key_lock, refcount + 1)
    key_lock.acquire()
    try:
        yield
    finally:
        with _THUMB_SINGLEFLIGHT_MASTER_LOCK:
            try:
                current = _THUMB_SINGLEFLIGHT_LOCKS.get(cache_key)
                if current is not None and current[0] is key_lock:
                    _, refcount = current
                    if refcount <= 1:
                        _THUMB_SINGLEFLIGHT_LOCKS.pop(cache_key, None)
                    else:
                        _THUMB_SINGLEFLIGHT_LOCKS[cache_key] = (key_lock, refcount - 1)
            finally:
                key_lock.release()


def thumb_singleflight_inflight_keys() -> int:
    with _THUMB_SINGLEFLIGHT_MASTER_LOCK:
        return len(_THUMB_SINGLEFLIGHT_LOCKS)


def parse_thumb_spec(spec: str) -> tuple[int, int, int]:
    match = THUMB_SPEC_RE.fullmatch(spec)
    if not match:
        raise HTTPException(status_code=422, detail="Thông số kích thước thumbnail không hợp lệ")
    width = int(match.group(1))
    height = int(match.group(2))
    zoom = int(match.group(3))
    if width > 2000 or height > 2000:
        raise HTTPException(status_code=422, detail="Kích thước thumbnail tối đa là 2000px")
    if (width != 0 and width < 10) or (height != 0 and height < 10) or (width == 0 and height == 0):
        raise HTTPException(
            status_code=422,
            detail="Chiều rộng và chiều cao thumbnail phải từ 10..2000 (hoặc 0 để tự tính theo tỷ lệ)",
        )
    if zoom not in (1, 2, 3):
        raise HTTPException(status_code=422, detail="Chế độ cắt/thu phóng thumbnail không hợp lệ")
    return width, height, zoom


def parse_watermark_query(watermark: str | None) -> str | None:
    if watermark is None or watermark == "":
        return None
    mapped = WATERMARK_QUERY_MAP.get(watermark)
    if mapped is None:
        raise HTTPException(status_code=422, detail="Tham số watermark chỉ hỗ trợ product hoặc news")
    return mapped


def lstat_regular_file(path: Path, not_found_detail: str = "Không tìm thấy ảnh nguồn") -> os.stat_result:
    try:
        st = os.lstat(path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=not_found_detail) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail="Không truy cập được tệp ảnh") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise HTTPException(status_code=404, detail=not_found_detail)
    return st


def read_regular_file_nofollow(path: Path, not_found_detail: str = "Không tìm thấy ảnh nguồn") -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=not_found_detail) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail="Tệp ảnh không hợp lệ hoặc là symbolic link") from exc
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise HTTPException(status_code=404, detail=not_found_detail)
        return stream.read()


def resolve_thumb_cache_dir(base_cache_dir: Path) -> Path:
    thumbs_candidate = base_cache_dir / "thumbs"
    if thumbs_candidate.is_symlink():
        raise HTTPException(status_code=409, detail="Thư mục cache thumbnail không được là symbolic link")
    thumbs_candidate.mkdir(mode=0o750, exist_ok=True)
    if thumbs_candidate.is_symlink():
        raise HTTPException(status_code=409, detail="Thư mục cache thumbnail không được là symbolic link")
    resolved = thumbs_candidate.resolve()
    if not resolved.is_relative_to(base_cache_dir) or not resolved.is_dir():
        raise HTTPException(status_code=409, detail="Thư mục cache thumbnail không hợp lệ")
    return resolved


def build_thumb_cache_key(
    *,
    bucket: str,
    filename: str,
    src_mtime_ns: int,
    src_size: int,
    width: int,
    height: int,
    zoom: int,
    out_ext: str,
    watermark_fingerprint: str,
) -> str:
    material = json.dumps(
        [
            "sota-thumb-v1",
            bucket,
            filename,
            src_mtime_ns,
            src_size,
            width,
            height,
            zoom,
            out_ext,
            watermark_fingerprint,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def if_none_match_matches(header_value: str | None, cache_key: str) -> bool:
    if not header_value:
        return False
    raw = header_value.strip()
    if raw == "*":
        return True
    expected = f'"{cache_key}"'
    for token in raw.split(","):
        candidate = token.strip()
        if candidate.startswith(("W/", "w/")):
            candidate = candidate[2:].strip()
        if candidate == expected:
            return True
    return False


def read_cached_thumb_bytes(cache_path: Path) -> bytes | None:
    if cache_path.is_symlink():
        raise HTTPException(status_code=409, detail="Tệp cache thumbnail không hợp lệ")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(cache_path, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HTTPException(status_code=409, detail="Tệp cache thumbnail không hợp lệ") from exc
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise HTTPException(status_code=409, detail="Tệp cache thumbnail không hợp lệ")
        data = stream.read()
    return data if data else None


def write_cached_thumb_bytes(cache_path: Path, content: bytes) -> None:
    if cache_path.is_symlink():
        raise HTTPException(status_code=409, detail="Tệp cache thumbnail không hợp lệ")
    temporary = cache_path.parent / f".{cache_path.name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(temporary, flags, 0o640)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
        if cache_path.is_symlink():
            raise HTTPException(status_code=409, detail="Tệp cache thumbnail không hợp lệ")
        os.replace(temporary, cache_path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _open_safe_rgba_image(raw_bytes: bytes) -> Image.Image:
    if not raw_bytes:
        raise HTTPException(status_code=415, detail="Tệp ảnh rỗng hoặc bị hỏng")
    try:
        Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS_LIMIT
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                if getattr(opened, "is_animated", False):
                    opened.seek(0)
                transposed = ImageOps.exif_transpose(opened)
                rgba = transposed.convert("RGBA")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=415, detail="Không đọc được ảnh nguồn hoặc ảnh vượt giới hạn điểm ảnh") from exc
    if rgba.width < 1 or rgba.height < 1:
        raise HTTPException(status_code=415, detail="Kích thước ảnh nguồn không hợp lệ")
    return rgba


def _apply_watermark_overlay(canvas: Image.Image, watermark_bytes: bytes, options: dict[str, Any]) -> Image.Image:
    overlay = _open_safe_rgba_image(watermark_bytes)
    config = options.get("watermark", options) if isinstance(options, dict) else {}
    if not isinstance(config, dict):
        config = {}

    width, height = canvas.size
    try:
        raw_opacity = float(config.get("opacity", 70))
        raw_per = float(config.get("small_per" if min(width, height) <= 300 else "per", 2))
        if not (math.isfinite(raw_opacity) and math.isfinite(raw_per)):
            raise ValueError("non-finite watermark options")
        opacity = min(100.0, max(0.0, raw_opacity))
        per = max(1.0, raw_per)
        max_size = max(1, int(float(config.get("max", 600))))
        min_size = max(1, int(float(config.get("min", 100))))
        position = int(float(config.get("position", 1)))
    except (TypeError, ValueError, OverflowError):
        opacity, per, max_size, min_size, position = 70.0, 2.0, 600, 100, 1

    if min_size > max_size:
        min_size = max_size

    margin = 5 if min(width, height) >= 24 else 1
    target_long = min(max_size, max(min_size, round(max(width, height) / max(per, 1.0))))
    avail_w = max(1, width - 2 * margin)
    avail_h = max(1, height - 2 * margin)
    ratio = min(
        target_long / max(overlay.size),
        avail_w / overlay.width,
        avail_h / overlay.height,
        1.0,
    )
    new_w = max(1, round(overlay.width * ratio))
    new_h = max(1, round(overlay.height * ratio))
    overlay = overlay.resize((new_w, new_h), Image.Resampling.LANCZOS)

    if opacity < 100.0:
        alpha = overlay.getchannel("A").point(lambda value: round(value * opacity / 100.0))
        overlay.putalpha(alpha)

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
    dest_x, dest_y = positions.get(position, positions[1])
    dest_x = max(0, dest_x)
    dest_y = max(0, dest_y)

    result = canvas.copy()
    result.alpha_composite(overlay, (dest_x, dest_y))
    return result


def render_thumbnail_bytes(
    *,
    source_bytes: bytes,
    source_suffix: str,
    width: int,
    height: int,
    zoom: int,
    watermark_bytes: bytes | None = None,
    watermark_options: dict[str, Any] | None = None,
    semaphore: threading.BoundedSemaphore | None = None,
) -> bytes:
    with image_process_guard(semaphore=semaphore):
        src_rgba = _open_safe_rgba_image(source_bytes)
        src_w, src_h = src_rgba.size

        if width == 0:
            target_h = height
            target_w = max(1, min(MAX_AUTO_DIMENSION, round(src_w * height / src_h)))
        elif height == 0:
            target_w = width
            target_h = max(1, min(MAX_AUTO_DIMENSION, round(src_h * width / src_w)))
        else:
            target_w = width
            target_h = height

        if zoom == 1:
            canvas = ImageOps.fit(
                src_rgba,
                (target_w, target_h),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
        elif zoom == 2:
            scale = min(target_w / src_w, target_h / src_h)
            fit_w = max(1, min(target_w, round(src_w * scale)))
            fit_h = max(1, min(target_h, round(src_h * scale)))
            resized = src_rgba.resize((fit_w, fit_h), Image.Resampling.LANCZOS)
            bg_color = (255, 255, 255, 255) if source_suffix in {".jpg", ".jpeg"} else (255, 255, 255, 0)
            canvas = Image.new("RGBA", (target_w, target_h), bg_color)
            offset = ((target_w - fit_w) // 2, (target_h - fit_h) // 2)
            canvas.alpha_composite(resized, offset)
        elif zoom == 3:
            scale = min(target_w / src_w, target_h / src_h)
            fit_w = max(1, round(src_w * scale))
            fit_h = max(1, round(src_h * scale))
            canvas = src_rgba.resize((fit_w, fit_h), Image.Resampling.LANCZOS)
        else:
            raise HTTPException(status_code=422, detail="Chế độ cắt/thu phóng thumbnail không hợp lệ")

        if watermark_bytes is not None:
            canvas = _apply_watermark_overlay(canvas, watermark_bytes, watermark_options or {})

        _, pil_format, _ = THUMB_OUTPUT_FORMATS[source_suffix]
        output = io.BytesIO()
        if pil_format == "JPEG":
            rgb_bg = Image.new("RGB", canvas.size, (255, 255, 255))
            rgb_bg.paste(canvas, mask=canvas.getchannel("A"))
            rgb_bg.save(output, format="JPEG", quality=85, optimize=True)
        elif pil_format == "WEBP":
            canvas.save(output, format="WEBP", quality=85)
        else:
            canvas.save(output, format="PNG", optimize=True)
        return output.getvalue()
