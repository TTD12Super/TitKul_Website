from __future__ import annotations

import asyncio
import base64
import functools
import hashlib
import http.client
import io
import json
import os
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Any, Callable

import pymysql
from fastapi import APIRouter, Depends, HTTPException
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai_provider import generate_text, get_ai_settings, list_models
from social_media_storage import (
    R2StorageConfigurationError,
    R2StorageUploadError,
    ensure_16x9_image_bytes,
    upload_media_to_r2,
)
from social_providers import ALL_SOCIAL_PLATFORMS, env_bool
from social_providers.base import _NoRedirect, _PinnedHTTPSHandler, _resolve_pinned_public_ips
from social_security import SocialAPIError, redact_sensitive_text, utc_now


SUPPORTED_COPY_LANGUAGES = frozenset({"vi", "en", "zh"})
SUPPORTED_IMAGE_PROVIDERS = frozenset({"google", "openai"})
SUPPORTED_ASPECT_RATIOS = frozenset({"1:1", "16:9", "9:16", "4:3", "3:4"})
IMAGE_API_ALLOWED_HOSTS = frozenset({"generativelanguage.googleapis.com", "api.openai.com"})
MAX_IMAGE_API_RESPONSE_BYTES = 25 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
SCRIPT_STYLE_RE = re.compile(r"(?is)<(?:script|style)\b[^>]*>.*?</(?:script|style)>")
HTML_TAG_RE = re.compile(r"(?s)<[^>]{1,400}>")

_SOCIAL_AI_DEFAULT_CONCURRENCY = max(1, int((os.getenv("SOTA_SOCIAL_AI_CONCURRENCY") or "4").strip() or "4"))
SOCIAL_AI_EXECUTOR = ThreadPoolExecutor(max_workers=_SOCIAL_AI_DEFAULT_CONCURRENCY, thread_name_prefix="social-ai")
SOCIAL_AI_SEMAPHORE = threading.BoundedSemaphore(_SOCIAL_AI_DEFAULT_CONCURRENCY)
SOCIAL_AI_ACQUIRE_TIMEOUT_SECONDS = 2.0


def _clean_multiline_text(raw: Any, *, max_len: int) -> str:
    if raw is None:
        return ""
    text = str(raw)
    text = SCRIPT_STYLE_RE.sub("", text)
    text = HTML_TAG_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned_chars: list[str] = []
    for ch in text:
        code = ord(ch)
        if ch == "\n":
            cleaned_chars.append("\n")
        elif code < 32 or code == 127:
            cleaned_chars.append(" ")
        else:
            cleaned_chars.append(ch)
    normalized = "".join(cleaned_chars)
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{4,}", "\n\n\n", normalized).strip()
    return normalized[:max_len]


def _clean_hashtags(raw_tags: Any, *, max_items: int = 12) -> list[str]:
    if not isinstance(raw_tags, list):
        return []
    out: list[str] = []
    for raw in raw_tags:
        if not isinstance(raw, str):
            continue
        tag = _clean_multiline_text(raw, max_len=60).replace("\n", "").strip()
        tag = re.sub(r"\s+", "", tag)
        if not tag:
            continue
        if not tag.startswith("#"):
            tag = "#" + tag
        if len(tag) > 1 and tag not in out:
            out.append(tag)
        if len(out) >= max_items:
            break
    return out


_IMAGE_MODEL_CACHE_LOCK = Lock()
_IMAGE_MODEL_CACHE: dict[str, tuple[float, list[str]]] = {}
_IMAGE_MODEL_CACHE_TTL_SECONDS = 600.0
_DATED_MODEL_SUFFIX_RE = re.compile(r"-\d{4}-\d{2}-\d{2}$")


def _is_image_capable_model_name(provider: str, model_name: str) -> bool:
    clean = str(model_name or "").strip().lower()
    if not clean or not MODEL_NAME_RE.fullmatch(model_name):
        return False
    if provider == "openai":
        return (
            clean.startswith(("gpt-image-", "dall-e-"))
            and "audio" not in clean
            and "realtime" not in clean
        )
    if provider == "google":
        return clean.startswith("imagen-") or (clean.startswith("gemini-") and "image" in clean)
    return False


def _rank_image_models(provider: str, candidates: list[str]) -> list[str]:
    unique = [m for m in dict.fromkeys(candidates) if _is_image_capable_model_name(provider, m)]
    if provider == "openai":
        preferred_exact = [
            "gpt-image-2",
            "gpt-image-2.6-flare",
            "gpt-image-2.6-sunburst",
            "gpt-image-2.5-flare",
            "gpt-image-2.5-sunburst",
            "gpt-image-1.5",
            "gpt-image-1",
            "dall-e-3",
            "dall-e-2",
        ]

        def _openai_key(name: str) -> tuple[int, int, str]:
            if name in preferred_exact:
                return (0, preferred_exact.index(name), name)
            is_dated = 1 if _DATED_MODEL_SUFFIX_RE.search(name) else 0
            is_dalle = 1 if name.startswith("dall-e") else 0
            return (1 + is_dalle, is_dated, name)

        return sorted(unique, key=_openai_key)

    if provider == "google":
        preferred_google = [
            "imagen-3.0-generate-002",
            "imagen-3.0-generate-001",
            "gemini-2.5-flash-image",
            "gemini-2.0-flash-preview-image-generation",
        ]

        def _google_key(name: str) -> tuple[int, int, str]:
            if name in preferred_google:
                return (0, preferred_google.index(name), name)
            is_gemini = 0 if name.startswith("imagen-") else 1
            return (1, is_gemini, name)

        return sorted(unique, key=_google_key)

    return unique


def _discover_available_image_models(provider: str, *, force_refresh: bool = False) -> list[str]:
    if provider not in SUPPORTED_IMAGE_PROVIDERS:
        return []
    now = time.monotonic()
    if not force_refresh:
        with _IMAGE_MODEL_CACHE_LOCK:
            cached = _IMAGE_MODEL_CACHE.get(provider)
            if cached is not None and (now - cached[0]) < _IMAGE_MODEL_CACHE_TTL_SECONDS:
                return list(cached[1])
    try:
        all_models = list_models()
    except Exception:
        return []
    ranked = _rank_image_models(provider, all_models)
    with _IMAGE_MODEL_CACHE_LOCK:
        _IMAGE_MODEL_CACHE[provider] = (now, ranked)
    return list(ranked)


def _resolve_image_ai_credentials(*, discover_online: bool = True) -> tuple[str, str, str]:
    """
    Resolve (provider, model, api_key) for real image generation.
    Priority:
      1. Explicit SOCIAL_IMAGE_MODEL / SOCIAL_AI_IMAGE_MODEL env override
      2. Explicit `image_model` saved in Admin AI Settings
      3. `model` in Admin AI Settings IF it is itself an image-capable model
      4. Auto-discovered best available image model on the account (e.g. `gpt-image-2`)
      5. Static provider default (`gpt-image-2` / `imagen-3.0-generate-002`)
    """
    base_ai = get_ai_settings()
    base_provider = str(base_ai.get("provider") or "openai").strip().lower()
    base_key = str(base_ai.get("api_key") or "").strip()

    env_provider = os.getenv("SOCIAL_IMAGE_PROVIDER", "").strip().lower()
    provider = env_provider if env_provider else base_provider

    env_key = os.getenv("SOCIAL_IMAGE_API_KEY", "").strip()
    if env_key:
        api_key = env_key
    elif not env_provider or env_provider == base_provider:
        api_key = base_key
    else:
        api_key = ""

    configured_image_model = str(base_ai.get("image_model") or "").strip()
    configured_text_model = str(base_ai.get("model") or "").strip()
    raw_model = (
        os.getenv("SOCIAL_IMAGE_MODEL", "").strip()
        or os.getenv("SOCIAL_AI_IMAGE_MODEL", "").strip()
        or configured_image_model
    )
    if raw_model:
        model = raw_model
    elif _is_image_capable_model_name(provider, configured_text_model):
        model = configured_text_model
    else:
        discovered = _discover_available_image_models(provider) if (discover_online and api_key) else []
        if discovered:
            model = discovered[0]
        elif provider == "google":
            model = "imagen-3.0-generate-002"
        elif provider == "openai":
            model = "gpt-image-2"
        else:
            model = ""

    return provider, model, api_key


def get_social_image_ai_status() -> dict[str, Any]:
    provider, model, api_key = _resolve_image_ai_credentials(discover_online=False)
    provider_supported = provider in SUPPORTED_IMAGE_PROVIDERS
    model_supported = False
    if provider == "google":
        model_supported = bool(
            model
            and MODEL_NAME_RE.fullmatch(model)
            and (model.startswith("imagen-") or (model.startswith("gemini-") and "image" in model.lower()))
        )
    elif provider == "openai":
        model_supported = bool(model and MODEL_NAME_RE.fullmatch(model))

    return {
        "configured": bool(provider_supported and model_supported and api_key),
        "supported": bool(provider_supported and model_supported),
        "provider": provider,
        "model": model,
    }


def _request_image_api_json(
    url: str,
    *,
    headers: dict[str, str],
    body: dict[str, Any],
    provider: str,
    timeout: float = 90.0,
) -> dict[str, Any]:
    sni_hostname, pinned_ips = _resolve_pinned_public_ips(
        url,
        allowed_hosts=IMAGE_API_ALLOWED_HOSTS,
        platform=provider,
    )
    encoded_body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req_headers = {
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "TITKUL-SotaSocialAI/1.0",
        **headers,
    }
    request = urllib.request.Request(url, data=encoded_body, headers=req_headers, method="POST")
    opener = urllib.request.build_opener(_NoRedirect, _PinnedHTTPSHandler(pinned_ips, sni_hostname))

    try:
        with opener.open(request, timeout=timeout) as response:
            raw_bytes = response.read(MAX_IMAGE_API_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        status_code = int(exc.code)
        if 300 <= status_code < 400:
            raise SocialAPIError(
                status_code=502,
                code="ai_image_redirect_blocked",
                message="Từ chối chuyển hướng HTTP từ máy chủ AI tạo ảnh.",
                retryable=False,
            ) from None
        err_detail = ""
        try:
            err_raw = exc.read(32768).decode("utf-8", errors="replace")
            err_json = json.loads(err_raw)
            if isinstance(err_json, dict) and isinstance(err_json.get("error"), dict):
                err_detail = str(err_json["error"].get("message") or "")
        except Exception:
            err_detail = ""
        safe_hint = redact_sensitive_text(err_detail, 180)
        suffix_msg = f" ({safe_hint})" if safe_hint else ""
        raise SocialAPIError(
            status_code=429 if status_code == 429 else 502,
            code="ai_image_rate_limited" if status_code == 429 else "ai_image_provider_error",
            message=f"Nhà cung cấp AI tạo ảnh từ chối yêu cầu [HTTP {status_code}]{suffix_msg}.",
            retryable=status_code in {429, 500, 502, 503, 504},
        ) from None
    except (TimeoutError, socket.timeout) as exc:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_timeout",
            message="Quá thời gian chờ nhà cung cấp AI sinh ảnh.",
            retryable=True,
        ) from exc
    except (urllib.error.URLError, ssl.SSLError, OSError, http.client.HTTPException) as exc:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_network_error",
            message=f"Lỗi kết nối tới nhà cung cấp AI sinh ảnh: {redact_sensitive_text(str(exc), 140)}",
            retryable=True,
        ) from None

    if len(raw_bytes) > MAX_IMAGE_API_RESPONSE_BYTES:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_response_too_large",
            message="Dữ liệu ảnh trả về từ nhà cung cấp AI vượt giới hạn 25 MB.",
            retryable=False,
        )

    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_invalid_json",
            message="Nhà cung cấp AI tạo ảnh trả về JSON không hợp lệ.",
            retryable=False,
        ) from exc

    if not isinstance(parsed, dict):
        raise SocialAPIError(
            status_code=502,
            code="ai_image_invalid_json",
            message="Phản hồi từ nhà cung cấp AI tạo ảnh không đúng cấu trúc.",
            retryable=False,
        )
    return parsed


def _generate_real_image_bytes(
    *,
    provider: str,
    model: str,
    api_key: str,
    prompt: str,
    aspect_ratio: str,
) -> bytes:
    if not MODEL_NAME_RE.fullmatch(model):
        raise SocialAPIError(422, "invalid_image_model", "Tên mô hình AI tạo ảnh không hợp lệ.")

    b64_payload = ""
    if provider == "google":
        quoted_model = urllib.parse.quote(model, safe="._-")
        headers = {"x-goog-api-key": api_key}
        if model.startswith("imagen-"):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{quoted_model}:predict"
            resp_data = _request_image_api_json(
                url,
                headers=headers,
                body={
                    "instances": [{"prompt": prompt}],
                    "parameters": {"sampleCount": 1, "aspectRatio": aspect_ratio},
                },
                provider="google",
            )
            preds = resp_data.get("predictions")
            if isinstance(preds, list) and preds and isinstance(preds[0], dict):
                b64_payload = str(preds[0].get("bytesBase64Encoded") or "").strip()
        elif model.startswith("gemini-") and "image" in model.lower():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{quoted_model}:generateContent"
            resp_data = _request_image_api_json(
                url,
                headers=headers,
                body={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]},
                },
                provider="google",
            )
            candidates = resp_data.get("candidates")
            if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict):
                content = candidates[0].get("content")
                parts = content.get("parts") if isinstance(content, dict) else None
                if isinstance(parts, list):
                    for part in parts:
                        if not isinstance(part, dict):
                            continue
                        inline = part.get("inlineData") or part.get("inline_data")
                        if isinstance(inline, dict) and inline.get("data"):
                            b64_payload = str(inline["data"]).strip()
                            break
        else:
            raise SocialAPIError(
                status_code=422,
                code="image_generation_unavailable",
                message="Mô hình Google hiện tại không hỗ trợ sinh ảnh thật (hãy chọn imagen-3.0-generate-002 hoặc gemini-*-image).",
                retryable=False,
            )
    elif provider == "openai":
        if model == "dall-e-2":
            size = "1024x1024"
        elif model == "dall-e-3":
            size = "1792x1024" if aspect_ratio in {"16:9", "4:3"} else "1024x1792" if aspect_ratio in {"9:16", "3:4"} else "1024x1024"
        else:
            size = "1536x1024" if aspect_ratio in {"16:9", "4:3"} else "1024x1536" if aspect_ratio in {"9:16", "3:4"} else "1024x1024"

        req_body: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "n": 1,
            "size": size,
        }
        if model.startswith("dall-e"):
            req_body["response_format"] = "b64_json"

        resp_data = _request_image_api_json(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}"},
            body=req_body,
            provider="openai",
        )
        items = resp_data.get("data")
        if isinstance(items, list) and items and isinstance(items[0], dict):
            b64_payload = str(items[0].get("b64_json") or "").strip()
    else:
        raise SocialAPIError(
            status_code=422,
            code="image_generation_unavailable",
            message="Nhà cung cấp AI hiện tại không hỗ trợ tạo ảnh thật (hỗ trợ Google Imagen/Gemini Image hoặc OpenAI Images).",
            retryable=False,
        )

    if not b64_payload:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_empty_output",
            message="Nhà cung cấp AI không trả về dữ liệu tệp ảnh nhị phân (base64).",
            retryable=False,
        )

    try:
        raw_image = base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_decode_failed",
            message="Không giải mã được dữ liệu ảnh base64 từ nhà cung cấp AI.",
            retryable=False,
        ) from exc

    if not raw_image or len(raw_image) > MAX_IMAGE_API_RESPONSE_BYTES:
        raise SocialAPIError(
            status_code=502,
            code="ai_image_invalid_size",
            message="Kích thước tệp ảnh do AI sinh ra không hợp lệ hoặc vượt 25 MB.",
            retryable=False,
        )
    return raw_image


def _detect_generated_image_format(content: bytes) -> tuple[str, str]:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    raise SocialAPIError(
        status_code=502,
        code="ai_image_unsupported_format",
        message="Tệp do AI trả về không phải ảnh PNG, JPEG hoặc WEBP hợp lệ.",
        retryable=False,
    )


def _build_copy_generation_prompt(
    *,
    topic: str,
    language: str,
    tone: str,
    goal: str,
    audience: str,
    source_body: str,
    platforms: list[str],
) -> str:
    lang_label = {"vi": "Tiếng Việt", "en": "English", "zh": "中文"}[language]
    spec_lines: list[str] = []
    if "zalo_personal" in platforms:
        spec_lines.append(
            '- "zalo_personal": {"caption": "bài chia sẻ Nhật ký Zalo cá nhân tự nhiên, chia đoạn thoáng có xuống dòng và emoji phù hợp", "hashtags": ["#tag1", "#tag2"]}'
        )
    if "zalo_oa" in platforms:
        spec_lines.append(
            '- "zalo_oa": {"title": "tiêu đề bài viết OA tối đa 150 ký tự", "caption": "nội dung chi tiết bài viết OA", "hashtags": []}'
        )
    if "facebook_page" in platforms:
        spec_lines.append(
            '- "facebook_page": {"caption": "bài đăng Fanpage hấp dẫn, rõ lời kêu gọi hành động", "hashtags": ["#tag1", "#tag2", "#tag3"]}'
        )
    if "tiktok" in platforms:
        spec_lines.append(
            '- "tiktok": {"title": "tiêu đề ngắn tối đa 90 ký tự", "caption": "mô tả/caption TikTok bắt xu hướng tối đa 2200 ký tự", "hashtags": ["#tag1", "#tag2", "#tag3"]}'
        )

    context_parts = [
        f"Ngôn ngữ bắt buộc: {lang_label} ({language}).",
        f"Giọng văn (tone): {tone}.",
        f"Chủ đề trọng tâm: {topic}",
    ]
    if audience:
        context_parts.append(f"Đối tượng độc giả: {audience}")
    if goal:
        context_parts.append(f"Mục tiêu bài đăng: {goal}")
    if source_body:
        context_parts.append(f"Tư liệu/nội dung tham khảo:\n{source_body}")

    return (
        "Bạn là chuyên gia nội dung mạng xã hội. Hãy soạn bản nháp gợi ý riêng cho từng nền tảng được yêu cầu.\n"
        + "\n".join(context_parts)
        + "\n\nYÊU CẦU ĐỊNH DẠNG ĐẦU RA:\n"
        "Chỉ trả về DUY NHẤT một đối tượng JSON hợp lệ (không bọc Markdown, không thêm giải thích, không dùng thẻ HTML) "
        'có cấu trúc {"platforms": { ... }} gồm đúng các khóa sau:\n'
        + "\n".join(spec_lines)
    )


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    raise SocialAPIError(
        status_code=502,
        code="ai_invalid_json_output",
        message="Mô hình AI không trả về dữ liệu gợi ý đúng định dạng JSON; vui lòng thử lại.",
        retryable=True,
    )


class GenerateCopyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(default="", max_length=1000)
    language: str = Field(default="vi", max_length=10)
    tone: str = Field(default="chuyên nghiệp, gần gũi", max_length=200)
    goal: str = Field(default="", max_length=400)
    audience: str = Field(default="", max_length=400)
    source_body: str = Field(default="", max_length=8000)
    platforms: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="before")
    @classmethod
    def _reject_credentials(cls, data: Any) -> Any:
        from social_publishing import _assert_no_forbidden_credentials

        _assert_no_forbidden_credentials(data)
        return data


class GenerateImageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(..., min_length=3, max_length=2000)
    aspect_ratio: str = Field(default="1:1", max_length=16)
    attach_to_post: bool = False
    alt_text: str | None = Field(default=None, max_length=300)

    @model_validator(mode="before")
    @classmethod
    def _reject_credentials(cls, data: Any) -> Any:
        from social_publishing import _assert_no_forbidden_credentials

        _assert_no_forbidden_credentials(data)
        return data


def create_social_ai_router(
    *,
    get_current_user: Callable[..., Any],
    connection_factory: Callable[[], Any],
    table_name_fn: Callable[[str], str],
    upload_root_fn: Callable[[], Path],
    validate_media_bytes_fn: Callable[[str, bytes], str],
    atomic_write_file_fn: Callable[[Path, bytes], None],
    enforce_ai_rate_limit_fn: Callable[[int], None],
    audit_log_fn: Callable[..., None],
    max_media_items_per_post: int = 10,
    ai_executor_getter: Callable[[], ThreadPoolExecutor] | None = None,
    ai_semaphore_getter: Callable[[], threading.BoundedSemaphore] | None = None,
    ai_acquire_timeout_getter: Callable[[], float] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["social-ai"])
    _get_executor = ai_executor_getter or (lambda: SOCIAL_AI_EXECUTOR)
    _get_semaphore = ai_semaphore_getter or (lambda: SOCIAL_AI_SEMAPHORE)
    _get_acquire_timeout = ai_acquire_timeout_getter or (lambda: SOCIAL_AI_ACQUIRE_TIMEOUT_SECONDS)

    async def _run_isolated_social_ai(
        sync_fn: Callable[..., dict[str, Any]],
        *args: Any,
    ) -> dict[str, Any]:
        """
        Execute blocking AI / R2 operations on the dedicated `social-ai` ThreadPoolExecutor
        guarded by a bounded semaphore without ever occupying or starving FastAPI's main threadpool.
        """
        sem = _get_semaphore()
        executor = _get_executor()
        timeout = max(0.0, float(_get_acquire_timeout()))

        acquired = sem.acquire(blocking=False)
        if not acquired and timeout > 0.0:
            deadline = time.monotonic() + timeout
            while not acquired:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    break
                await asyncio.sleep(min(0.025, remaining))
                acquired = sem.acquire(blocking=False)

        if not acquired:
            raise SocialAPIError(
                status_code=429,
                code="ai_concurrency_limit",
                message="Hệ thống AI đang xử lý tối đa yêu cầu đồng thời, vui lòng thử lại sau giây lát.",
                retryable=True,
            )

        def _worker() -> dict[str, Any]:
            try:
                return sync_fn(*args)
            finally:
                sem.release()

        try:
            fut = executor.submit(_worker)
        except BaseException:
            sem.release()
            raise
        return await asyncio.wrap_future(fut)

    def _run_rate_limit(admin_id: int) -> None:
        try:
            enforce_ai_rate_limit_fn(admin_id)
        except HTTPException as exc:
            raise SocialAPIError(
                status_code=int(exc.status_code),
                code="ai_rate_limit_exceeded",
                message=str(exc.detail or "Đã vượt giới hạn yêu cầu AI trong một phút."),
                retryable=True,
            ) from exc

    def _load_active_post_with_targets(conn: pymysql.Connection, post_id: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        t_posts = table_name_fn("social_posts")
        t_targets = table_name_fn("social_post_targets")
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM `{t_posts}` WHERE id=%s AND deleted_at IS NULL LIMIT 1",
                (post_id,),
            )
            post_row = cur.fetchone()
            if not post_row:
                raise SocialAPIError(
                    status_code=404,
                    code="post_not_found",
                    message="Không tìm thấy bài viết mạng xã hội hoặc bài viết đã bị xóa.",
                )
            cur.execute(
                f"SELECT id, platform, state FROM `{t_targets}` WHERE post_id=%s ORDER BY id ASC",
                (post_id,),
            )
            targets = cur.fetchall()
        return post_row, targets

    def _generate_social_post_copy_sync(
        post_id: int,
        req: GenerateCopyRequest,
        lang: str,
        admin_id: int,
        admin_label: str,
    ) -> dict[str, Any]:
        with connection_factory() as conn:
            post_row, target_rows = _load_active_post_with_targets(conn, post_id)

        if req.platforms:
            platforms: list[str] = []
            for raw_p in req.platforms:
                clean_p = str(raw_p or "").strip().lower()
                if clean_p not in ALL_SOCIAL_PLATFORMS:
                    raise SocialAPIError(
                        status_code=422,
                        code="unsupported_platform",
                        message=f"Nền tảng '{redact_sensitive_text(clean_p, 32)}' không được hỗ trợ.",
                    )
                if clean_p not in platforms:
                    platforms.append(clean_p)
        else:
            platforms = []
            for tr in target_rows:
                p_name = str(tr.get("platform") or "").strip().lower()
                if p_name in ALL_SOCIAL_PLATFORMS and p_name not in platforms:
                    platforms.append(p_name)
            if not platforms:
                platforms = ["zalo_personal", "facebook_page", "zalo_oa", "tiktok"]

        topic = _clean_multiline_text(req.topic, max_len=1000)
        if not topic:
            topic = _clean_multiline_text(post_row.get("title"), max_len=300) or _clean_multiline_text(
                post_row.get("body_text"), max_len=500
            )
        if not topic:
            raise SocialAPIError(
                status_code=422,
                code="topic_required",
                message="Vui lòng nhập chủ đề (topic) hoặc nội dung bài gốc trước khi tạo gợi ý AI.",
            )

        source_body = _clean_multiline_text(req.source_body or post_row.get("body_text"), max_len=6000)
        tone = _clean_multiline_text(req.tone, max_len=200) or "chuyên nghiệp, gần gũi"
        goal = _clean_multiline_text(req.goal, max_len=400)
        audience = _clean_multiline_text(req.audience, max_len=400)

        ai_cfg = get_ai_settings()
        if not ai_cfg.get("api_key") or not ai_cfg.get("model"):
            raise SocialAPIError(
                status_code=503,
                code="ai_not_configured",
                message="Chưa cấu hình nhà cung cấp AI và API key trong mục Cấu hình AI.",
                retryable=False,
            )

        _run_rate_limit(admin_id)

        prompt = _build_copy_generation_prompt(
            topic=topic,
            language=lang,
            tone=tone,
            goal=goal,
            audience=audience,
            source_body=source_body,
            platforms=platforms,
        )
        try:
            raw_ai_text = generate_text(prompt)
        except HTTPException as exc:
            raise SocialAPIError(
                status_code=int(exc.status_code),
                code="ai_provider_error",
                message=redact_sensitive_text(exc.detail or "Không gọi được nhà cung cấp AI sinh nội dung.", 220),
                retryable=int(exc.status_code) >= 500,
            ) from exc

        parsed_root = _extract_json_dict(raw_ai_text)
        raw_platforms = parsed_root.get("platforms") if isinstance(parsed_root.get("platforms"), dict) else parsed_root

        tiktok_audited = env_bool("TIKTOK_APP_AUDIT_APPROVED", False)
        suggestions: dict[str, dict[str, Any]] = {}
        for plat in platforms:
            entry = raw_platforms.get(plat) if isinstance(raw_platforms, dict) else None
            if not isinstance(entry, dict):
                entry = {}

            raw_title = _clean_multiline_text(entry.get("title"), max_len=400).replace("\n", " ").strip()
            caption = _clean_multiline_text(entry.get("caption") or entry.get("body_text") or source_body or topic, max_len=10000)
            hashtags = _clean_hashtags(entry.get("hashtags"))
            warnings_list: list[str] = []

            out_title: str | None = None
            out_desc: str | None = None

            if plat == "zalo_personal":
                warnings_list.append(
                    "Zalo cá nhân chỉ chia sẻ thủ công qua mã QR/trang di động; không tự động đăng qua API."
                )
                if len(caption) > 5000:
                    warnings_list.append("Nội dung vượt 5.000 ký tự; đã cắt gọn theo giới hạn gói chia sẻ.")
                    caption = caption[:5000].rstrip()
            elif plat == "zalo_oa":
                out_title = raw_title or _clean_multiline_text(post_row.get("title") or topic, max_len=200)
                # F4 invariant: never auto-generate or auto-fill summary via AI or caption fallback.
                out_desc = None
                if len(out_title) > 150:
                    warnings_list.append("Tiêu đề Zalo OA vượt 150 ký tự; cần rút gọn trước khi đăng.")
                warnings_list.append("Bài viết Zalo OA cần đính kèm ảnh bìa HTTPS khi xuất bản.")
            elif plat == "facebook_page":
                if len(caption) > 63206:
                    warnings_list.append("Nội dung vượt giới hạn ký tự của Facebook Page.")
                    caption = caption[:63206]
            elif plat == "tiktok":
                out_title = raw_title or None
                if out_title and len(out_title) > 90:
                    warnings_list.append("Tiêu đề TikTok vượt 90 ký tự; cần rút gọn trước khi lưu.")
                if len(caption) > 2200:
                    warnings_list.append("Caption TikTok vượt 2.200 ký tự; cần rút gọn trước khi đăng.")
                if not tiktok_audited:
                    warnings_list.append(
                        "Ứng dụng TikTok chưa qua audit: chỉ đăng trực tiếp chế độ riêng tư (SELF_ONLY) hoặc gửi bản nháp."
                    )

            suggestions[plat] = {
                "title": out_title,
                "description": out_desc,
                "caption": caption,
                "hashtags": hashtags,
                "warnings": warnings_list,
            }

        with connection_factory() as conn:
            audit_log_fn(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="ai_copy_generated",
                object_type="social_post",
                object_id=post_id,
                platform=None,
                result_code="generated",
                details={
                    "provider": ai_cfg["provider"],
                    "model": ai_cfg["model"],
                    "language": lang,
                    "platforms": platforms,
                    "auto_saved": False,
                },
            )
            conn.commit()

        return {
            "post_id": post_id,
            "provider": str(ai_cfg["provider"]),
            "model": str(ai_cfg["model"]),
            "language": lang,
            "auto_saved": False,
            "suggestions": suggestions,
        }

    @router.post("/api/admin/social/posts/{post_id}/generate-copy")
    async def generate_social_post_copy(
        post_id: int,
        payload: GenerateCopyRequest | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        req = payload if payload is not None else GenerateCopyRequest()
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")

        lang = req.language.strip().lower()
        if lang not in SUPPORTED_COPY_LANGUAGES:
            raise SocialAPIError(
                status_code=422,
                code="invalid_language",
                message="Ngôn ngữ gợi ý chỉ hỗ trợ vi, en hoặc zh.",
            )

        return await _run_isolated_social_ai(
            _generate_social_post_copy_sync,
            post_id,
            req,
            lang,
            admin_id,
            admin_label,
        )

    def _generate_social_post_image_sync(
        post_id: int,
        payload: GenerateImageRequest,
        aspect: str,
        clean_prompt: str,
        alt_clean: str | None,
        admin_id: int,
        admin_label: str,
    ) -> dict[str, Any]:
        with connection_factory() as conn:
            post_row, target_rows = _load_active_post_with_targets(conn, post_id)

        if payload.attach_to_post:
            locked_post_states = {"scheduled", "publishing", "cancelled"}
            locked_remote_states = {"publishing", "published", "queued_in_inbox", "delete_queued"}
            has_remote_locked = any(
                str(tr.get("platform") or "") != "zalo_personal"
                and str(tr.get("state") or "") in locked_remote_states
                for tr in target_rows
            )
            if str(post_row.get("state")) in locked_post_states or has_remote_locked:
                raise SocialAPIError(
                    status_code=409,
                    code="post_not_editable",
                    message="Chỉ có thể đính kèm ảnh tự động vào bài nháp (draft/ready) chưa hẹn giờ hoặc xuất bản.",
                )
            existing_media_raw = post_row.get("media_json")
            try:
                existing_media_list = json.loads(existing_media_raw) if isinstance(existing_media_raw, str) and existing_media_raw else []
            except json.JSONDecodeError:
                existing_media_list = []
            if isinstance(existing_media_list, list) and len(existing_media_list) >= max_media_items_per_post:
                raise SocialAPIError(
                    status_code=422,
                    code="too_many_media_items",
                    message=f"Bài viết đã đạt tối đa {max_media_items_per_post} tệp media.",
                )

        provider, model, api_key = _resolve_image_ai_credentials()
        if not api_key:
            raise SocialAPIError(
                status_code=503,
                code="image_generation_unavailable",
                message="Chưa cấu hình API key cho nhà cung cấp AI tạo ảnh (Google Imagen/Gemini Image hoặc OpenAI Images).",
                retryable=False,
            )
        if provider not in SUPPORTED_IMAGE_PROVIDERS or not model:
            raise SocialAPIError(
                status_code=422,
                code="image_generation_unavailable",
                message="Nhà cung cấp AI hiện tại không hỗ trợ tạo ảnh thật (chỉ hỗ trợ Google Imagen/Gemini Image hoặc OpenAI Images).",
                retryable=False,
            )

        _run_rate_limit(admin_id)

        try:
            raw_bytes = _generate_real_image_bytes(
                provider=provider,
                model=model,
                api_key=api_key,
                prompt=clean_prompt,
                aspect_ratio=aspect,
            )
        except SocialAPIError as first_exc:
            msg_low = (first_exc.message or "").lower()
            is_missing_model = any(
                phrase in msg_low
                for phrase in ("does not exist", "not found", "model_not_found", "do not have access", "invalid model")
            )
            if not is_missing_model:
                raise
            fallback_candidates = [
                m for m in _discover_available_image_models(provider, force_refresh=True) if m != model
            ]
            if not fallback_candidates:
                raise
            model = fallback_candidates[0]
            raw_bytes = _generate_real_image_bytes(
                provider=provider,
                model=model,
                api_key=api_key,
                prompt=clean_prompt,
                aspect_ratio=aspect,
            )

        if aspect == "16:9":
            try:
                reshaped_bytes, was_reshaped, _rw, _rh = ensure_16x9_image_bytes(raw_bytes)
                if was_reshaped:
                    raw_bytes = reshaped_bytes
            except Exception:
                pass
        ext, mime_type = _detect_generated_image_format(raw_bytes)

        try:
            validate_media_bytes_fn(f"ai_generated{ext}", raw_bytes)
            Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(raw_bytes)) as img:
                    img.verify()
                with Image.open(io.BytesIO(raw_bytes)) as img2:
                    width, height = int(img2.width), int(img2.height)
        except HTTPException as exc:
            raise SocialAPIError(
                status_code=502,
                code="ai_image_validation_failed",
                message=str(exc.detail or "Ảnh sinh ra không vượt qua kiểm tra an toàn định dạng."),
                retryable=False,
            ) from exc
        except Exception as exc:
            raise SocialAPIError(
                status_code=502,
                code="ai_image_validation_failed",
                message="Ảnh sinh ra bị hỏng hoặc vượt giới hạn điểm ảnh an toàn.",
                retryable=False,
            ) from exc

        upload_root = upload_root_fn()
        bucket_dir = upload_root / "social"
        if bucket_dir.is_symlink():
            raise SocialAPIError(400, "invalid_upload_dir", "Thư mục lưu media social không hợp lệ (symbolic link).")
        resolved_dir = bucket_dir.resolve()
        if not resolved_dir.is_relative_to(upload_root.resolve()):
            raise SocialAPIError(400, "invalid_upload_dir", "Đường dẫn lưu media social không hợp lệ.")
        resolved_dir.mkdir(mode=0o750, parents=True, exist_ok=True)

        safe_filename = f"{secrets.token_hex(16)}{ext}"
        target_path = resolved_dir / safe_filename
        atomic_write_file_fn(target_path, raw_bytes)
        try:
            upload_media_to_r2("social", safe_filename, raw_bytes, mime_type)
        except (R2StorageConfigurationError, R2StorageUploadError):
            pass

        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        size_bytes = len(raw_bytes)

        stored_media_entry = {
            "media_id": f"social/{safe_filename}",
            "bucket": "social",
            "filename": safe_filename,
            "path": f"upload/social/{safe_filename}",
            "media_kind": "image",
            "mime_type": mime_type,
            "size_bytes": size_bytes,
            "sha256": sha256_hex,
            "width": width,
            "height": height,
            "alt_text": alt_clean,
        }

        attached = False
        now = utc_now()
        t_posts = table_name_fn("social_posts")
        with connection_factory() as conn:
            if payload.attach_to_post:
                fresh_post, fresh_targets = _load_active_post_with_targets(conn, post_id)
                if str(fresh_post.get("state")) in {"draft", "ready"} and not any(
                    str(tr.get("state")) in {"publishing", "published", "queued_in_inbox", "delete_queued", "manually_shared"}
                    for tr in fresh_targets
                ):
                    try:
                        curr_media = json.loads(fresh_post.get("media_json") or "[]")
                        if not isinstance(curr_media, list):
                            curr_media = []
                    except json.JSONDecodeError:
                        curr_media = []
                    if len(curr_media) < max_media_items_per_post:
                        curr_media.append(stored_media_entry)
                        with conn.cursor() as cur:
                            cur.execute(
                                f"UPDATE `{t_posts}` SET `media_json`=%s, `updated_by_admin_id`=%s, `updated_at`=%s "
                                "WHERE id=%s AND deleted_at IS NULL",
                                (
                                    json.dumps(curr_media, ensure_ascii=False, separators=(",", ":")),
                                    admin_id,
                                    now,
                                    post_id,
                                ),
                            )
                        attached = True

            audit_log_fn(
                conn,
                table_name_fn=table_name_fn,
                actor_admin_id=admin_id,
                actor_label=admin_label,
                action="ai_image_generated",
                object_type="social_post",
                object_id=post_id,
                platform=None,
                result_code="attached" if attached else "generated",
                details={
                    "provider": provider,
                    "model": model,
                    "filename": safe_filename,
                    "mime": mime_type,
                    "width": width,
                    "height": height,
                    "size": size_bytes,
                    "attached": attached,
                },
            )
            conn.commit()

        return {
            "post_id": post_id,
            "provider": provider,
            "model": model,
            "attached": attached,
            "media": {
                "media_id": f"social/{safe_filename}",
                "bucket": "social",
                "filename": safe_filename,
                "path": f"upload/social/{safe_filename}",
                "thumb_url": f"/api/media/thumb/300x300x1/social/{safe_filename}",
                "mime": mime_type,
                "mime_type": mime_type,
                "media_kind": "image",
                "width": width,
                "height": height,
                "size": size_bytes,
                "size_bytes": size_bytes,
                "sha256": sha256_hex,
                "alt_text": alt_clean,
            },
        }

    @router.post("/api/admin/social/posts/{post_id}/generate-image")
    async def generate_social_post_image(
        post_id: int,
        payload: GenerateImageRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        admin_id = int(current_user["id"])
        admin_label = str(current_user.get("username") or f"admin:{admin_id}")

        aspect = payload.aspect_ratio.strip()
        if aspect not in SUPPORTED_ASPECT_RATIOS:
            raise SocialAPIError(
                status_code=422,
                code="invalid_aspect_ratio",
                message="Tỷ lệ khung hình (aspect_ratio) chỉ hỗ trợ 1:1, 16:9, 9:16, 4:3 hoặc 3:4.",
            )

        clean_prompt = _clean_multiline_text(payload.prompt, max_len=2000)
        if len(clean_prompt) < 3:
            raise SocialAPIError(
                status_code=422,
                code="invalid_image_prompt",
                message="Mô tả tạo ảnh (prompt) phải dài ít nhất 3 ký tự hợp lệ.",
            )

        alt_clean = (
            _clean_multiline_text(payload.alt_text, max_len=300).replace("\n", " ").strip()
            if payload.alt_text
            else None
        )

        return await _run_isolated_social_ai(
            _generate_social_post_image_sync,
            post_id,
            payload,
            aspect,
            clean_prompt,
            alt_clean,
            admin_id,
            admin_label,
        )

    return router
