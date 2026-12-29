from __future__ import annotations

import hashlib
import io
import os
import re
import threading
import urllib.parse
import warnings
from dataclasses import dataclass, field
from typing import Any, Callable

from social_config_store import social_cfg


class R2StorageConfigurationError(RuntimeError):
    """R2 settings are incomplete or do not describe a public R2 media setup."""


class R2StorageUploadError(RuntimeError):
    """The S3-compatible R2 request failed. The original error is not exposed."""


_LOCAL_TUNNEL_HOST_SUFFIXES = (
    ".ngrok-free.dev",
    ".ngrok-free.app",
    ".ngrok.io",
    ".ngrok.app",
    ".trycloudflare.com",
    ".loca.lt",
)


def is_non_r2_tunnel_url(url: str) -> bool:
    clean = str(url or "").strip()
    if not clean:
        return False
    try:
        host = (urllib.parse.urlsplit(clean).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    return bool(host and host.endswith(_LOCAL_TUNNEL_HOST_SUFFIXES))


@dataclass(frozen=True)
class R2StorageConfig:
    endpoint_url: str
    bucket_name: str
    access_key_id: str = field(repr=False)
    secret_access_key: str = field(repr=False)
    public_base_url: str = ""


def get_r2_storage_config() -> R2StorageConfig | None:
    endpoint_url = social_cfg("R2_ENDPOINT_URL")
    bucket_name = social_cfg("R2_BUCKET_NAME")
    access_key_id = social_cfg("R2_ACCESS_KEY_ID")
    secret_access_key = social_cfg("R2_SECRET_ACCESS_KEY")
    raw_public_base_url = social_cfg("SOCIAL_MEDIA_PUBLIC_BASE_URL")
    public_base_url = "" if is_non_r2_tunnel_url(raw_public_base_url) else raw_public_base_url

    if not access_key_id and not secret_access_key:
        return None
    if not all((endpoint_url, bucket_name, access_key_id, secret_access_key)):
        raise R2StorageConfigurationError("R2 credentials are incomplete")

    try:
        parsed_endpoint = urllib.parse.urlsplit(endpoint_url)
        endpoint_host = (parsed_endpoint.hostname or "").lower()
        valid_endpoint = (
            parsed_endpoint.scheme == "https"
            and bool(re.fullmatch(r"[a-z0-9-]+\.r2\.cloudflarestorage\.com", endpoint_host))
            and parsed_endpoint.username is None
            and parsed_endpoint.password is None
            and parsed_endpoint.port is None
            and parsed_endpoint.path in {"", "/"}
            and not parsed_endpoint.query
            and not parsed_endpoint.fragment
        )
    except ValueError:
        valid_endpoint = False
    if not valid_endpoint:
        raise R2StorageConfigurationError("R2 endpoint is invalid")
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])", bucket_name):
        raise R2StorageConfigurationError("R2 bucket name is invalid")

    if public_base_url:
        try:
            parsed_public = urllib.parse.urlsplit(public_base_url)
            public_host = (parsed_public.hostname or "").lower()
            public_valid = (
                parsed_public.scheme == "https"
                and bool(public_host)
                and parsed_public.username is None
                and parsed_public.password is None
                and not parsed_public.query
                and not parsed_public.fragment
                and not public_host.endswith(".r2.cloudflarestorage.com")
            )
        except ValueError:
            public_valid = False
        if not public_valid:
            raise R2StorageConfigurationError("A valid public HTTPS R2 media domain is required")

    return R2StorageConfig(
        endpoint_url=endpoint_url.rstrip("/"),
        bucket_name=bucket_name,
        access_key_id=access_key_id,
        secret_access_key=secret_access_key,
        public_base_url=public_base_url.rstrip("/"),
    )


def build_r2_public_media_url(
    bucket: str,
    filename: str,
    config: R2StorageConfig,
    *,
    expires_seconds: int = 604800,
    client_factory: Callable[[R2StorageConfig], Any] | None = None,
) -> str:
    clean_bucket = str(bucket or "").strip("/")
    clean_filename = str(filename or "").strip("/")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,20}", clean_bucket):
        raise R2StorageConfigurationError("Media bucket is invalid")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}", clean_filename) or ".." in clean_filename:
        raise R2StorageConfigurationError("Media filename is invalid")
    if config.public_base_url:
        safe_bucket = urllib.parse.quote(clean_bucket, safe="")
        safe_filename = urllib.parse.quote(clean_filename, safe="._-")
        return f"{config.public_base_url}/upload/{safe_bucket}/{safe_filename}"

    factory = client_factory if client_factory is not None else _build_s3_client
    client = factory(config)
    ttl = max(300, min(604800, int(expires_seconds)))
    presigned = client.generate_presigned_url(
        "get_object",
        Params={"Bucket": config.bucket_name, "Key": f"upload/{clean_bucket}/{clean_filename}"},
        ExpiresIn=ttl,
    )
    if not isinstance(presigned, str) or not presigned.startswith("https://"):
        raise R2StorageUploadError("Could not build presigned R2 media URL")
    return presigned


_S3_CLIENT_CACHE_LOCK = threading.Lock()
_S3_CLIENT_CACHE: dict[tuple[str, str, str], Any] = {}

_R2_CONCURRENCY_DEFAULT = max(1, int(os.getenv("SOTA_R2_CONCURRENCY", "6") or "6"))
R2_UPLOAD_SEMAPHORE = threading.BoundedSemaphore(_R2_CONCURRENCY_DEFAULT)
R2_UPLOAD_ACQUIRE_TIMEOUT_SECONDS = 10.0


def _s3_client_cache_key(config: R2StorageConfig) -> tuple[str, str, str]:
    secret_hash = hashlib.sha256(config.secret_access_key.encode("utf-8")).hexdigest()[:16]
    return (config.endpoint_url, config.access_key_id, secret_hash)


def clear_s3_client_cache() -> None:
    """Clear pooled S3 clients (primarily used by unit tests)."""
    with _S3_CLIENT_CACHE_LOCK:
        _S3_CLIENT_CACHE.clear()


def _create_s3_client(config: R2StorageConfig) -> Any:
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise R2StorageUploadError("The R2 storage SDK is unavailable") from exc

    return boto3.client(
        "s3",
        endpoint_url=config.endpoint_url,
        aws_access_key_id=config.access_key_id,
        aws_secret_access_key=config.secret_access_key,
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            max_pool_connections=16,
            connect_timeout=4,
            read_timeout=15,
            retries={"max_attempts": 2, "mode": "standard"},
        ),
    )


def _build_s3_client(config: R2StorageConfig) -> Any:
    cache_key = _s3_client_cache_key(config)
    with _S3_CLIENT_CACHE_LOCK:
        cached = _S3_CLIENT_CACHE.get(cache_key)
        if cached is not None:
            return cached
        created = _create_s3_client(config)
        _S3_CLIENT_CACHE[cache_key] = created
        return created


def upload_media_to_r2(
    bucket: str,
    filename: str,
    content: bytes,
    content_type: str,
    *,
    config: R2StorageConfig | None = None,
    client_factory: Callable[[R2StorageConfig], Any] = _build_s3_client,
) -> bool:
    """Mirror validated local media to the configured public R2 bucket.

    Returns False when R2 is not configured. The object key intentionally matches
    Sota's public media path so `build_public_media_url` remains deterministic.
    """
    active_config = config if config is not None else get_r2_storage_config()
    if active_config is None:
        return False
    # Validate key/path format before any network operation.
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,20}", str(bucket or "").strip("/")):
        raise R2StorageConfigurationError("Media bucket is invalid")
    clean_fn = str(filename or "").strip("/")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,254}", clean_fn) or ".." in clean_fn:
        raise R2StorageConfigurationError("Media filename is invalid")
    key = f"upload/{bucket}/{filename}"

    acquired = R2_UPLOAD_SEMAPHORE.acquire(timeout=R2_UPLOAD_ACQUIRE_TIMEOUT_SECONDS)
    if not acquired:
        raise R2StorageUploadError("R2 upload queue busy")

    try:
        client = client_factory(active_config)
        try:
            client.head_object(Bucket=active_config.bucket_name, Key=key)
            return True
        except Exception as head_error:
            error_response = getattr(head_error, "response", {})
            error_code = str(
                (error_response.get("Error") or {}).get("Code")
                if isinstance(error_response, dict)
                else ""
            )
            status_code = str(
                ((error_response.get("ResponseMetadata") or {}).get("HTTPStatusCode"))
                if isinstance(error_response, dict)
                else ""
            )
            if error_code not in {"404", "NoSuchKey", "NotFound"} and status_code != "404":
                raise
        client.put_object(
            Bucket=active_config.bucket_name,
            Key=key,
            Body=content,
            ContentType=content_type,
            CacheControl="public, max-age=31536000, immutable",
        )
    except R2StorageUploadError:
        raise
    except Exception:
        raise R2StorageUploadError("R2 object upload failed") from None
    finally:
        R2_UPLOAD_SEMAPHORE.release()
    return True


_ZALO_OA_TARGET_RATIO = 16.0 / 9.0


def is_16x9_aspect(width: int, height: int, *, tolerance: float = 0.015) -> bool:
    """Return True when width:height is already within `tolerance` of 16:9."""
    if width <= 0 or height <= 0:
        return False
    return abs((width / height) - _ZALO_OA_TARGET_RATIO) <= tolerance


def ensure_16x9_image_bytes(
    raw_bytes: bytes,
    *,
    tolerance: float = 0.015,
    jpeg_quality: int = 92,
) -> tuple[bytes, bool, int, int]:
    """Ensure an image is 16:9 before uploading to R2 for Zalo OA.

    - If the EXIF-transposed image is already 16:9 (within `tolerance`), returns
      `(raw_bytes, False, width, height)` untouched without re-encoding.
    - Otherwise, non-destructively letterboxes/pillarboxes the full uncropped
      original image centered over a soft blurred 16:9 ambient backdrop of
      itself and returns `(jpeg_bytes, True, target_width, target_height)`.
    """
    if not raw_bytes:
        raise ValueError("Empty image bytes")
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
    from thumb_service import image_process_guard

    with image_process_guard():
        Image.MAX_IMAGE_PIXELS = 20_000_000
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw_bytes)) as opened:
                transposed = ImageOps.exif_transpose(opened)
                src_w, src_h = transposed.size
                if src_w <= 0 or src_h <= 0:
                    raise ValueError("Invalid image dimensions")
                has_exif_orientation = opened.getexif().get(0x0112, 1) not in (None, 1)
                if is_16x9_aspect(src_w, src_h, tolerance=tolerance) and not has_exif_orientation:
                    return raw_bytes, False, src_w, src_h

                if (src_w / src_h) < _ZALO_OA_TARGET_RATIO:
                    target_h = min(1080, max(720, src_h))
                    target_w = int(round(target_h * _ZALO_OA_TARGET_RATIO))
                else:
                    target_w = min(1920, max(1280, src_w))
                    target_h = int(round(target_w / _ZALO_OA_TARGET_RATIO))

                # Normalize to even pixel dimensions keeping exact 16:9 ratio
                target_h = max(360, (target_h // 2) * 2)
                target_w = max(640, int(round(target_h * _ZALO_OA_TARGET_RATIO / 2.0)) * 2)

                fg_rgba = transposed.convert("RGBA")
                # Build ambient 16:9 backdrop from flattened RGB copy
                flat_rgb = Image.new("RGB", fg_rgba.size, (18, 28, 45))
                flat_rgb.paste(fg_rgba, mask=fg_rgba.getchannel("A"))
                backdrop = ImageOps.fit(
                    flat_rgb,
                    (target_w, target_h),
                    method=Image.Resampling.LANCZOS,
                )
                backdrop = backdrop.filter(ImageFilter.GaussianBlur(radius=28))
                backdrop = ImageEnhance.Brightness(backdrop).enhance(0.78)

                scale = min(target_w / src_w, target_h / src_h)
                fg_w = max(1, min(target_w, int(round(src_w * scale))))
                fg_h = max(1, min(target_h, int(round(src_h * scale))))
                fg_resized = (
                    fg_rgba
                    if (fg_w, fg_h) == (src_w, src_h)
                    else fg_rgba.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
                )

                canvas = backdrop.convert("RGBA")
                offset_x = (target_w - fg_w) // 2
                offset_y = (target_h - fg_h) // 2
                canvas.alpha_composite(fg_resized, (offset_x, offset_y))

                out_buf = io.BytesIO()
                canvas.convert("RGB").save(
                    out_buf,
                    format="JPEG",
                    quality=max(75, min(98, int(jpeg_quality))),
                    optimize=True,
                )
                return out_buf.getvalue(), True, target_w, target_h

