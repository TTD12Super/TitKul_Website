"""TikTok image and video reshape/normalization engine.

- Non-destructively normalizes images (JPEG output, 360px..1080x1920, <= 20 MiB)
  and videos (H.264/AAC MP4, 360px..1920px or 9:16 vertical 720x1280 / 1080x1920)
  into immutable content-addressed files under `upload/social/` without modifying
  original uploads used by sibling channels.
- Bounds concurrent `ffmpeg` transcodes with `BoundedSemaphore(2)` and a 180s timeout.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import warnings

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from social_security import SocialAPIError, redact_sensitive_text
from social_video_probe import VideoMetadata, probe_video_file, validate_video_for_platform
from thumb_service import image_process_guard, lstat_regular_file, read_regular_file_nofollow


TIKTOK_IMAGE_RESHAPE_MODES = frozenset({
    "keep",
    "9:16_pad_blur",
    "9:16_pad_black",
    "9:16_crop",
    "3:4_pad_blur",
    "3:4_crop",
    "1:1_pad_blur",
})

TIKTOK_VIDEO_RESHAPE_MODES = frozenset({
    "keep",
    "9:16_pad_blur",
    "9:16_pad_black",
    "9:16_crop",
})

TIKTOK_SUPPORTED_VIDEO_CODECS = frozenset({"h264", "hevc", "vp8", "vp9"})
TIKTOK_MAX_PHOTO_BYTES = 20 * 1024 * 1024
TIKTOK_MIN_DIMENSION = 360
TIKTOK_MAX_PHOTO_WIDTH = 1080
TIKTOK_MAX_PHOTO_HEIGHT = 1920
TIKTOK_MAX_VIDEO_DIMENSION = 4096
MAX_IMAGE_PIXELS = 20_000_000

TIKTOK_VIDEO_RESHAPE_SEMAPHORE = threading.BoundedSemaphore(2)
TIKTOK_VIDEO_RESHAPE_TIMEOUT_SECONDS = 180.0


@dataclass(frozen=True)
class TikTokReshapedMedia:
    bucket: str
    filename: str
    path: Path
    media_kind: str        # "image" | "video"
    mime_type: str
    size_bytes: int
    sha256: str
    width: int
    height: int
    duration_sec: float | None = None
    video_codec: str | None = None
    reshaped: bool = False


def _mode_slug(mode: str) -> str:
    """Convert mode like '9:16_pad_blur' into filesystem/URL-safe '9x16_pad_blur'."""
    return re.sub(r"[^A-Za-z0-9_-]", "x", mode.strip())


def _resolve_safe_social_dir(upload_root: Path) -> Path:
    social_dir = upload_root / "social"
    if social_dir.is_symlink():
        raise SocialAPIError(
            status_code=422,
            code="invalid_upload_dir",
            message="Thư mục upload/social không hợp lệ.",
            retryable=False,
            platform="tiktok",
        )
    resolved_root = upload_root.resolve()
    resolved_dir = social_dir.resolve()
    if not resolved_dir.is_relative_to(resolved_root):
        raise SocialAPIError(
            status_code=422,
            code="invalid_upload_dir",
            message="Đường dẫn upload/social không hợp lệ.",
            retryable=False,
            platform="tiktok",
        )
    resolved_dir.mkdir(mode=0o750, parents=True, exist_ok=True)
    return resolved_dir


def _atomic_write_bytes(target: Path, content: bytes) -> None:
    temporary = target.parent / f".{target.name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(temporary, flags, 0o640)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def _sha256_file(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as fp:
        while True:
            chunk = fp.read(1024 * 1024)
            if not chunk:
                break
            sha.update(chunk)
    return sha.hexdigest()


def _render_padded_canvas(
    fg_rgba: Image.Image,
    flat_rgb: Image.Image,
    target_w: int,
    target_h: int,
    *,
    blur_bg: bool,
    fg_override_size: tuple[int, int] | None = None,
) -> Image.Image:
    src_w, src_h = fg_rgba.size
    if fg_override_size is not None:
        fg_w, fg_h = fg_override_size
    else:
        scale = min(target_w / src_w, target_h / src_h)
        fg_w = max(1, min(target_w, int(round(src_w * scale))))
        fg_h = max(1, min(target_h, int(round(src_h * scale))))

    fg_resized = (
        fg_rgba
        if (fg_w, fg_h) == (src_w, src_h)
        else fg_rgba.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    )

    if blur_bg:
        backdrop = ImageOps.fit(
            flat_rgb,
            (target_w, target_h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        backdrop = backdrop.filter(ImageFilter.GaussianBlur(radius=28))
        backdrop = ImageEnhance.Brightness(backdrop).enhance(0.78)
        canvas = backdrop.convert("RGBA")
    else:
        canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))

    offset_x = (target_w - fg_w) // 2
    offset_y = (target_h - fg_h) // 2
    canvas.alpha_composite(fg_resized, (offset_x, offset_y))
    return canvas.convert("RGB")


def reshape_image_for_tiktok(
    source_path: Path,
    *,
    upload_root: Path,
    bucket: str = "social",
    filename: str | None = None,
    mode: str = "keep",
    jpeg_quality: int = 90,
) -> TikTokReshapedMedia:
    """Reshape or protectively normalize an image for TikTok PHOTO without mutating source_path."""
    clean_mode = str(mode or "keep").strip()
    if clean_mode not in TIKTOK_IMAGE_RESHAPE_MODES:
        raise SocialAPIError(
            status_code=422,
            code="invalid_reshape_image_mode",
            message=f"Chế độ chuẩn hóa ảnh TikTok không hợp lệ: {redact_sensitive_text(clean_mode, 40)}.",
            retryable=False,
            platform="tiktok",
        )

    raw_bytes = read_regular_file_nofollow(source_path, not_found_detail="Không tìm thấy tệp ảnh")
    if not raw_bytes:
        raise SocialAPIError(422, "empty_media_file", "Tệp ảnh rỗng.", retryable=False, platform="tiktok")

    src_filename = filename or source_path.name
    suffix = Path(src_filename).suffix.lower()
    src_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        with image_process_guard():
            Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw_bytes)) as opened:
                    orig_fmt = (opened.format or "").upper()
                    has_exif_orientation = opened.getexif().get(0x0112, 1) not in (None, 1)
                    transposed = ImageOps.exif_transpose(opened)
                    src_w, src_h = transposed.size
                    if src_w <= 0 or src_h <= 0:
                        raise ValueError("Invalid image dimensions")

                    if (
                        clean_mode == "keep"
                        and suffix in {".jpg", ".jpeg", ".webp"}
                        and orig_fmt in {"JPEG", "WEBP"}
                        and not has_exif_orientation
                        and len(raw_bytes) <= TIKTOK_MAX_PHOTO_BYTES
                        and TIKTOK_MIN_DIMENSION <= src_w <= TIKTOK_MAX_PHOTO_WIDTH
                        and TIKTOK_MIN_DIMENSION <= src_h <= TIKTOK_MAX_PHOTO_HEIGHT
                    ):
                        mime = "image/webp" if orig_fmt == "WEBP" else "image/jpeg"
                        return TikTokReshapedMedia(
                            bucket=bucket,
                            filename=src_filename,
                            path=source_path,
                            media_kind="image",
                            mime_type=mime,
                            size_bytes=len(raw_bytes),
                            sha256=src_sha256,
                            width=src_w,
                            height=src_h,
                            duration_sec=None,
                            video_codec=None,
                            reshaped=False,
                        )

                    social_dir = _resolve_safe_social_dir(upload_root)
                    dest_name = f"ttimg_{_mode_slug(clean_mode)}_{src_sha256[:20]}.jpg"
                    dest_path = social_dir / dest_name

                    if dest_path.is_file() and not dest_path.is_symlink():
                        cached_bytes = read_regular_file_nofollow(dest_path)
                        with Image.open(io.BytesIO(cached_bytes)) as cached_img:
                            cw, ch = int(cached_img.width), int(cached_img.height)
                        return TikTokReshapedMedia(
                            bucket="social",
                            filename=dest_name,
                            path=dest_path,
                            media_kind="image",
                            mime_type="image/jpeg",
                            size_bytes=len(cached_bytes),
                            sha256=hashlib.sha256(cached_bytes).hexdigest(),
                            width=cw,
                            height=ch,
                            duration_sec=None,
                            video_codec=None,
                            reshaped=True,
                        )

                    fg_rgba = transposed.convert("RGBA")
                    ambient_rgb = Image.new("RGB", fg_rgba.size, (18, 22, 30))
                    ambient_rgb.paste(fg_rgba, mask=fg_rgba.getchannel("A"))

                    if clean_mode == "9:16_pad_blur":
                        out_rgb = _render_padded_canvas(fg_rgba, ambient_rgb, 1080, 1920, blur_bg=True)
                    elif clean_mode == "9:16_pad_black":
                        out_rgb = _render_padded_canvas(fg_rgba, ambient_rgb, 1080, 1920, blur_bg=False)
                    elif clean_mode == "9:16_crop":
                        white_rgb = Image.new("RGB", fg_rgba.size, (255, 255, 255))
                        white_rgb.paste(fg_rgba, mask=fg_rgba.getchannel("A"))
                        out_rgb = ImageOps.fit(
                            white_rgb,
                            (1080, 1920),
                            method=Image.Resampling.LANCZOS,
                            centering=(0.5, 0.5),
                        )
                    elif clean_mode == "3:4_pad_blur":
                        out_rgb = _render_padded_canvas(fg_rgba, ambient_rgb, 1080, 1440, blur_bg=True)
                    elif clean_mode == "3:4_crop":
                        white_rgb = Image.new("RGB", fg_rgba.size, (255, 255, 255))
                        white_rgb.paste(fg_rgba, mask=fg_rgba.getchannel("A"))
                        out_rgb = ImageOps.fit(
                            white_rgb,
                            (1080, 1440),
                            method=Image.Resampling.LANCZOS,
                            centering=(0.5, 0.5),
                        )
                    elif clean_mode == "1:1_pad_blur":
                        out_rgb = _render_padded_canvas(fg_rgba, ambient_rgb, 1080, 1080, blur_bg=True)
                    else:
                        # Protective "keep" mode: convert PNG/GIF -> JPG, fit into 1080x1920, pad < 360px with blurred bg
                        fg_w, fg_h = src_w, src_h
                        if fg_w > TIKTOK_MAX_PHOTO_WIDTH or fg_h > TIKTOK_MAX_PHOTO_HEIGHT:
                            scale = min(TIKTOK_MAX_PHOTO_WIDTH / fg_w, TIKTOK_MAX_PHOTO_HEIGHT / fg_h)
                            fg_w = max(1, min(TIKTOK_MAX_PHOTO_WIDTH, int(round(fg_w * scale))))
                            fg_h = max(1, min(TIKTOK_MAX_PHOTO_HEIGHT, int(round(fg_h * scale))))

                        if fg_w < TIKTOK_MIN_DIMENSION or fg_h < TIKTOK_MIN_DIMENSION:
                            target_w = max(TIKTOK_MIN_DIMENSION, fg_w)
                            target_h = max(TIKTOK_MIN_DIMENSION, fg_h)
                            out_rgb = _render_padded_canvas(
                                fg_rgba,
                                ambient_rgb,
                                target_w,
                                target_h,
                                blur_bg=True,
                                fg_override_size=(fg_w, fg_h),
                            )
                        else:
                            white_rgb = Image.new("RGB", fg_rgba.size, (255, 255, 255))
                            white_rgb.paste(fg_rgba, mask=fg_rgba.getchannel("A"))
                            out_rgb = (
                                white_rgb
                                if (fg_w, fg_h) == (src_w, src_h)
                                else white_rgb.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
                            )

                    out_w, out_h = out_rgb.size
                    q = max(70, min(95, int(jpeg_quality)))
                    out_buf = io.BytesIO()
                    out_rgb.save(out_buf, format="JPEG", quality=q, optimize=True)
                    jpg_bytes = out_buf.getvalue()
                    if len(jpg_bytes) > TIKTOK_MAX_PHOTO_BYTES:
                        out_buf = io.BytesIO()
                        out_rgb.save(out_buf, format="JPEG", quality=75, optimize=True)
                        jpg_bytes = out_buf.getvalue()
    except SocialAPIError:
        raise
    except Exception as exc:
        raise SocialAPIError(
            status_code=422,
            code="tiktok_image_reshape_failed",
            message="Không thể xử lý hoặc chuẩn hóa kích thước ảnh cho TikTok.",
            retryable=False,
            platform="tiktok",
        ) from exc

    if not dest_path.exists():
        _atomic_write_bytes(dest_path, jpg_bytes)
    else:
        jpg_bytes = read_regular_file_nofollow(dest_path)

    return TikTokReshapedMedia(
        bucket="social",
        filename=dest_name,
        path=dest_path,
        media_kind="image",
        mime_type="image/jpeg",
        size_bytes=len(jpg_bytes),
        sha256=hashlib.sha256(jpg_bytes).hexdigest(),
        width=out_w,
        height=out_h,
        duration_sec=None,
        video_codec=None,
        reshaped=True,
    )


def get_ffmpeg_binary() -> str:
    exe: str | None = None
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = None
    if not exe or not Path(exe).is_file():
        exe = shutil.which("ffmpeg")
    if not exe or not Path(exe).is_file():
        raise SocialAPIError(
            status_code=503,
            code="ffmpeg_unavailable",
            message="Máy chủ chưa có bộ mã hóa video ffmpeg (imageio-ffmpeg).",
            retryable=False,
            platform="tiktok",
        )
    return str(exe)


def video_needs_tiktok_protective_reshape(meta: VideoMetadata) -> bool:
    return not (
        meta.container in {"mp4", "mov", "webm"}
        and meta.video_codec in TIKTOK_SUPPORTED_VIDEO_CODECS
        and TIKTOK_MIN_DIMENSION <= meta.width <= TIKTOK_MAX_VIDEO_DIMENSION
        and TIKTOK_MIN_DIMENSION <= meta.height <= TIKTOK_MAX_VIDEO_DIMENSION
    )


def _compute_protective_video_geometry(src_w: int, src_h: int) -> tuple[int, int, int, int]:
    """Return even `(fg_w, fg_h, canvas_w, canvas_h)` guaranteed within `360..1920`."""
    w = float(max(1, src_w))
    h = float(max(1, src_h))

    if min(w, h) < TIKTOK_MIN_DIMENSION:
        up = float(TIKTOK_MIN_DIMENSION) / min(w, h)
        w *= up
        h *= up

    if max(w, h) > 1920.0:
        down = 1920.0 / max(w, h)
        w *= down
        h *= down

    fg_w = min(1920, max(2, int(round(w / 2.0)) * 2))
    fg_h = min(1920, max(2, int(round(h / 2.0)) * 2))
    if fg_w == 358:
        fg_w = 360
    if fg_h == 358:
        fg_h = 360

    canvas_w = max(TIKTOK_MIN_DIMENSION, fg_w)
    canvas_h = max(TIKTOK_MIN_DIMENSION, fg_h)
    return fg_w, fg_h, canvas_w, canvas_h


def reshape_video_for_tiktok(
    source_path: Path,
    *,
    upload_root: Path,
    bucket: str = "social",
    filename: str | None = None,
    mode: str = "keep",
    timeout_seconds: float = TIKTOK_VIDEO_RESHAPE_TIMEOUT_SECONDS,
) -> TikTokReshapedMedia:
    """Reshape or protectively normalize a video to H.264/AAC MP4 for TikTok without mutating source_path."""
    clean_mode = str(mode or "keep").strip()
    if clean_mode not in TIKTOK_VIDEO_RESHAPE_MODES:
        raise SocialAPIError(
            status_code=422,
            code="invalid_reshape_video_mode",
            message=f"Chế độ chuẩn hóa video TikTok không hợp lệ: {redact_sensitive_text(clean_mode, 40)}.",
            retryable=False,
            platform="tiktok",
        )

    lstat_regular_file(source_path, not_found_detail="Không tìm thấy tệp video")
    meta = probe_video_file(source_path)
    validate_video_for_platform(meta, "tiktok")
    src_filename = filename or source_path.name
    src_sha256 = _sha256_file(source_path)

    if clean_mode == "keep" and not video_needs_tiktok_protective_reshape(meta):
        return TikTokReshapedMedia(
            bucket=bucket,
            filename=src_filename,
            path=source_path,
            media_kind="video",
            mime_type=meta.mime_type,
            size_bytes=meta.size_bytes,
            sha256=src_sha256,
            width=meta.width,
            height=meta.height,
            duration_sec=meta.duration_sec,
            video_codec=meta.video_codec,
            reshaped=False,
        )

    social_dir = _resolve_safe_social_dir(upload_root)
    dest_name = f"ttvid_{_mode_slug(clean_mode)}_{src_sha256[:20]}.mp4"
    dest_path = social_dir / dest_name

    if dest_path.is_file() and not dest_path.is_symlink():
        try:
            cached_meta = probe_video_file(dest_path)
            return TikTokReshapedMedia(
                bucket="social",
                filename=dest_name,
                path=dest_path,
                media_kind="video",
                mime_type="video/mp4",
                size_bytes=cached_meta.size_bytes,
                sha256=_sha256_file(dest_path),
                width=cached_meta.width,
                height=cached_meta.height,
                duration_sec=cached_meta.duration_sec,
                video_codec=cached_meta.video_codec,
                reshaped=True,
            )
        except SocialAPIError:
            dest_path.unlink(missing_ok=True)

    if clean_mode == "9:16_pad_black":
        tw, th = (1080, 1920) if min(meta.width, meta.height) >= 1080 else (720, 1280)
        vf_expr = (
            f"scale={tw}:{th}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
        )
    elif clean_mode == "9:16_pad_blur":
        tw, th = (720, 1280)
        vf_expr = (
            f"split[bg][fg];"
            f"[bg]scale={tw}:{th}:force_original_aspect_ratio=increase:force_divisible_by=2,"
            f"crop={tw}:{th},gblur=sigma=24,eq=brightness=-0.08[bgblur];"
            f"[fg]scale={tw}:{th}:force_original_aspect_ratio=decrease:force_divisible_by=2[fgscaled];"
            f"[bgblur][fgscaled]overlay=(W-w)/2:(H-h)/2,setsar=1"
        )
    elif clean_mode == "9:16_crop":
        tw, th = (720, 1280)
        vf_expr = (
            f"scale={tw}:{th}:force_original_aspect_ratio=increase:force_divisible_by=2,"
            f"crop={tw}:{th},setsar=1"
        )
    else:
        fg_w, fg_h, canvas_w, canvas_h = _compute_protective_video_geometry(meta.width, meta.height)
        if (fg_w, fg_h) == (canvas_w, canvas_h):
            vf_expr = f"scale={fg_w}:{fg_h},setsar=1"
        else:
            vf_expr = f"scale={fg_w}:{fg_h},pad={canvas_w}:{canvas_h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"

    ffmpeg_exe = get_ffmpeg_binary()
    eff_timeout = max(5.0, float(timeout_seconds))

    if not TIKTOK_VIDEO_RESHAPE_SEMAPHORE.acquire(timeout=eff_timeout):
        raise SocialAPIError(
            status_code=503,
            code="tiktok_video_transcode_busy",
            message="Máy chủ đang xử lý tối đa 2 video TikTok đồng thời; vui lòng thử lại sau giây lát.",
            retryable=True,
            platform="tiktok",
        )

    tmp_path = social_dir / f".{dest_name}.{secrets.token_hex(8)}.tmp"
    try:
        if dest_path.is_file() and not dest_path.is_symlink():
            cached_meta = probe_video_file(dest_path)
            return TikTokReshapedMedia(
                bucket="social",
                filename=dest_name,
                path=dest_path,
                media_kind="video",
                mime_type="video/mp4",
                size_bytes=cached_meta.size_bytes,
                sha256=_sha256_file(dest_path),
                width=cached_meta.width,
                height=cached_meta.height,
                duration_sec=cached_meta.duration_sec,
                video_codec=cached_meta.video_codec,
                reshaped=True,
            )

        cmd = [
            ffmpeg_exe,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            vf_expr,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-f",
            "mp4",
            str(tmp_path),
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=eff_timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            tmp_path.unlink(missing_ok=True)
            raise SocialAPIError(
                status_code=504,
                code="tiktok_video_transcode_timeout",
                message="Quá thời gian xử lý chuẩn hóa video TikTok (tối đa 180 giây).",
                retryable=True,
                platform="tiktok",
            ) from exc

        if proc.returncode != 0 or not tmp_path.is_file():
            err_tail = redact_sensitive_text(
                (proc.stderr or b"").decode("utf-8", errors="replace").strip(),
                180,
            )
            tmp_path.unlink(missing_ok=True)
            raise SocialAPIError(
                status_code=422,
                code="tiktok_video_reshape_failed",
                message=f"Không thể chuẩn hóa video sang chuẩn TikTok MP4 ({err_tail or 'ffmpeg error'}).",
                retryable=False,
                platform="tiktok",
            )

        out_meta = probe_video_file(tmp_path, suffix_override=".mp4")
        validate_video_for_platform(out_meta, "tiktok")
        try:
            os.chmod(tmp_path, 0o640)
        except OSError:
            pass
        os.replace(tmp_path, dest_path)
        out_sha256 = _sha256_file(dest_path)
        return TikTokReshapedMedia(
            bucket="social",
            filename=dest_name,
            path=dest_path,
            media_kind="video",
            mime_type="video/mp4",
            size_bytes=out_meta.size_bytes,
            sha256=out_sha256,
            width=out_meta.width,
            height=out_meta.height,
            duration_sec=out_meta.duration_sec,
            video_codec=out_meta.video_codec,
            reshaped=True,
        )
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    finally:
        TIKTOK_VIDEO_RESHAPE_SEMAPHORE.release()
