from __future__ import annotations

import http.client
import ipaddress
import json
import os
import re
import secrets
import socket
import ssl
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv
from fastapi import HTTPException

from smtp_service import HOSTNAME_LABEL_RE, _is_public_ip

load_dotenv(Path(__file__).with_name(".env"))


AI_CONFIG_PATH = Path(__file__).resolve().parent / ".runtime" / "ai-provider.enc"
INTEGRATION_CONFIG_PATH = Path(__file__).resolve().parent / ".runtime" / "integrations.enc"
PROVIDERS = frozenset({"openai", "google", "anthropic", "openai_compatible"})
PROVIDER_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "anthropic": "https://api.anthropic.com/v1",
}
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
_SETTINGS_CACHE_LOCK = threading.Lock()
_AI_ENCRYPTED_CACHE: dict[str, Any] = {"sig": None, "data": None}
_INTEGRATION_ENCRYPTED_CACHE: dict[str, Any] = {"sig": None, "data": None}


def _encryption_key() -> bytes:
    configured = os.getenv("AI_SETTINGS_SECRET", "").strip() or os.getenv("JWT_SECRET", "").strip()
    if len(configured) < 32:
        raise HTTPException(status_code=503, detail="Cần cấu hình AI_SETTINGS_SECRET hoặc JWT_SECRET đủ mạnh")
    import hashlib

    return hashlib.sha256(b"sota-ai-provider-settings-v1\0" + configured.encode()).digest()


def _default_settings() -> dict[str, str]:
    legacy_key = os.getenv("GEMINI_API_KEY", "").strip()
    provider = os.getenv("AI_PROVIDER", "google" if legacy_key else "openai").strip().lower()
    default_model = os.getenv("AI_MODEL", "").strip()
    if not default_model:
        default_model = (os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash") if provider == "google" else "gpt-4o-mini"
    return {
        "provider": provider,
        "model": default_model,
        "image_model": os.getenv("SOCIAL_IMAGE_MODEL", "").strip(),
        "base_url": os.getenv("AI_BASE_URL", "").strip().rstrip("/"),
        "api_key": os.getenv("AI_API_KEY", legacy_key).strip(),
    }


def _read_encrypted() -> dict[str, str] | None:
    try:
        st = AI_CONFIG_PATH.stat()
    except FileNotFoundError:
        with _SETTINGS_CACHE_LOCK:
            _AI_ENCRYPTED_CACHE["sig"] = None
            _AI_ENCRYPTED_CACHE["data"] = None
        return None
    key = _encryption_key()
    sig = (str(AI_CONFIG_PATH), st.st_mtime_ns, st.st_size, key)
    with _SETTINGS_CACHE_LOCK:
        if _AI_ENCRYPTED_CACHE["sig"] == sig and isinstance(_AI_ENCRYPTED_CACHE["data"], dict):
            return dict(_AI_ENCRYPTED_CACHE["data"])
    try:
        raw = AI_CONFIG_PATH.read_bytes()
        if len(raw) < 13 or raw[:4] != b"SAI1":
            raise ValueError("invalid settings file")
        plain = AESGCM(key).decrypt(raw[4:16], raw[16:], b"sota-ai-provider-settings-v1")
        value = json.loads(plain)
        if not isinstance(value, dict):
            raise ValueError("invalid settings value")
        parsed = {field: str(value.get(field, "")) for field in ("provider", "model", "image_model", "base_url", "api_key")}
        with _SETTINGS_CACHE_LOCK:
            _AI_ENCRYPTED_CACHE["sig"] = sig
            _AI_ENCRYPTED_CACHE["data"] = dict(parsed)
        return parsed
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không đọc được cấu hình AI đã mã hóa; hãy kiểm tra khóa mã hóa") from exc


def get_ai_settings() -> dict[str, str]:
    stored = _read_encrypted()
    settings = stored if stored is not None else _default_settings()
    provider = settings.get("provider", "openai").lower()
    if provider not in PROVIDERS:
        provider = "openai"
    return {
        "provider": provider,
        "model": settings.get("model", "").strip(),
        "image_model": settings.get("image_model", "").strip(),
        "base_url": settings.get("base_url", "").strip().rstrip("/"),
        "api_key": settings.get("api_key", "").strip(),
    }


def public_ai_settings(settings: dict[str, str] | None = None) -> dict[str, Any]:
    settings = settings or get_ai_settings()
    key = settings.get("api_key", "")
    return {
        "provider": settings.get("provider", "openai"),
        "model": settings.get("model", ""),
        "image_model": settings.get("image_model", ""),
        "base_url": settings.get("base_url", ""),
        "has_api_key": bool(key),
        "api_key_hint": ("••••" + key[-4:]) if key else "",
    }


def save_ai_settings(payload: dict[str, Any]) -> dict[str, Any]:
    current = get_ai_settings()
    provider = str(payload.get("provider", current["provider"])).strip().lower()
    model = str(payload.get("model", current["model"])).strip()
    raw_image_model = payload.get("image_model")
    if raw_image_model is None:
        image_model = "" if provider != current["provider"] else current.get("image_model", "")
    else:
        image_model = str(raw_image_model).strip()
    base_url = str(payload.get("base_url", current["base_url"])).strip().rstrip("/")
    new_key = payload.get("api_key")
    clear_key = bool(payload.get("clear_api_key", False))

    if provider not in PROVIDERS:
        raise HTTPException(status_code=422, detail="Nhà cung cấp AI không được hỗ trợ")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", model):
        raise HTTPException(status_code=422, detail="Tên mô hình không hợp lệ")
    if image_model and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", image_model):
        raise HTTPException(status_code=422, detail="Tên mô hình tạo ảnh không hợp lệ")
    if provider == "openai_compatible":
        if not base_url:
            raise HTTPException(status_code=422, detail="Nhập địa chỉ API tương thích OpenAI")
        validate_provider_url(base_url + "/models", allow_custom=True)
    else:
        base_url = PROVIDER_BASE_URLS[provider]
    if clear_key:
        api_key = ""
    elif new_key is None or str(new_key) == "":
        api_key = "" if provider != current["provider"] else current["api_key"]
    else:
        api_key = str(new_key).strip()
        if len(api_key) < 8 or len(api_key) > 4096 or any(ord(char) < 33 for char in api_key):
            raise HTTPException(status_code=422, detail="API key không hợp lệ")

    value = {"provider": provider, "model": model, "image_model": image_model, "base_url": base_url, "api_key": api_key}
    plain = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    nonce = secrets.token_bytes(12)
    encrypted = b"SAI1" + nonce + AESGCM(_encryption_key()).encrypt(nonce, plain, b"sota-ai-provider-settings-v1")
    AI_CONFIG_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(AI_CONFIG_PATH.parent, 0o700)
    fd, temporary_name = tempfile.mkstemp(prefix=".ai-provider-", dir=AI_CONFIG_PATH.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(encrypted)
        os.replace(temporary, AI_CONFIG_PATH)
        os.chmod(AI_CONFIG_PATH, 0o600)
        with _SETTINGS_CACHE_LOCK:
            _AI_ENCRYPTED_CACHE["sig"] = None
            _AI_ENCRYPTED_CACHE["data"] = None
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return public_ai_settings(value)


def _read_integration_settings() -> dict[str, str]:
    try:
        st = INTEGRATION_CONFIG_PATH.stat()
    except FileNotFoundError:
        with _SETTINGS_CACHE_LOCK:
            _INTEGRATION_ENCRYPTED_CACHE["sig"] = None
            _INTEGRATION_ENCRYPTED_CACHE["data"] = None
        return {
            "onesignal_app_id": os.getenv("ONESIGNAL_APP_ID", "").strip(),
            "onesignal_rest_api_key": os.getenv("ONESIGNAL_REST_API_KEY", "").strip(),
        }
    key = _encryption_key()
    sig = (str(INTEGRATION_CONFIG_PATH), st.st_mtime_ns, st.st_size, key)
    with _SETTINGS_CACHE_LOCK:
        if _INTEGRATION_ENCRYPTED_CACHE["sig"] == sig and isinstance(_INTEGRATION_ENCRYPTED_CACHE["data"], dict):
            return dict(_INTEGRATION_ENCRYPTED_CACHE["data"])
    try:
        raw = INTEGRATION_CONFIG_PATH.read_bytes()
        if len(raw) < 32 or raw[:4] != b"SAI1":
            raise ValueError("invalid integration settings file")
        plain = AESGCM(key).decrypt(raw[4:16], raw[16:], b"sota-integration-settings-v1")
        value = json.loads(plain)
        if not isinstance(value, dict):
            raise ValueError("invalid settings value")
        parsed = {
            "onesignal_app_id": str(value.get("onesignal_app_id", "")),
            "onesignal_rest_api_key": str(value.get("onesignal_rest_api_key", "")),
        }
        with _SETTINGS_CACHE_LOCK:
            _INTEGRATION_ENCRYPTED_CACHE["sig"] = sig
            _INTEGRATION_ENCRYPTED_CACHE["data"] = dict(parsed)
        return parsed
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không đọc được cấu hình OneSignal đã mã hóa; hãy kiểm tra khóa mã hóa") from exc


def get_onesignal_credentials() -> dict[str, str]:
    return _read_integration_settings()


def get_onesignal_settings() -> dict[str, Any]:
    settings = get_onesignal_credentials()
    key = settings["onesignal_rest_api_key"]
    return {
        "app_id": settings["onesignal_app_id"],
        "has_rest_api_key": bool(key),
        "api_key_hint": ("••••" + key[-4:]) if key else "",
    }


def save_onesignal_settings(payload: dict[str, Any]) -> dict[str, Any]:
    current = _read_integration_settings()
    app_id = str(payload.get("app_id", current["onesignal_app_id"])).strip()
    submitted_key = payload.get("rest_api_key")
    clear_key = bool(payload.get("clear_rest_api_key", False))
    if app_id and not re.fullmatch(r"[0-9a-fA-F-]{36}", app_id):
        raise HTTPException(status_code=422, detail="OneSignal App ID không hợp lệ")
    if clear_key:
        rest_key = ""
    elif submitted_key is None or str(submitted_key) == "":
        rest_key = current["onesignal_rest_api_key"]
    else:
        rest_key = str(submitted_key).strip()
        if len(rest_key) < 16 or len(rest_key) > 4096 or any(ord(char) < 33 for char in rest_key):
            raise HTTPException(status_code=422, detail="OneSignal REST API key không hợp lệ")
    value = {"onesignal_app_id": app_id, "onesignal_rest_api_key": rest_key}
    plain = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    nonce = secrets.token_bytes(12)
    encrypted = b"SAI1" + nonce + AESGCM(_encryption_key()).encrypt(nonce, plain, b"sota-integration-settings-v1")
    INTEGRATION_CONFIG_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(INTEGRATION_CONFIG_PATH.parent, 0o700)
    fd, temporary_name = tempfile.mkstemp(prefix=".integration-settings-", dir=INTEGRATION_CONFIG_PATH.parent)
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(encrypted)
        os.replace(temporary, INTEGRATION_CONFIG_PATH)
        os.chmod(INTEGRATION_CONFIG_PATH, 0o600)
        with _SETTINGS_CACHE_LOCK:
            _INTEGRATION_ENCRYPTED_CACHE["sig"] = None
            _INTEGRATION_ENCRYPTED_CACHE["data"] = None
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return get_onesignal_settings()


def validate_provider_url(url: str, allow_custom: bool) -> tuple[urllib.parse.SplitResult, list[str]]:
    try:
        parsed = urllib.parse.urlsplit(url)
        raw_hostname = parsed.hostname or ""
        hostname = raw_hostname.lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Địa chỉ nhà cung cấp AI không hợp lệ") from exc
    if (
        parsed.scheme != "https"
        or not hostname
        or "%" in raw_hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or (port not in (None, 443) and allow_custom)
        or any(ord(char) < 32 or ord(char) == 127 for char in url)
    ):
        raise HTTPException(status_code=422, detail="API tùy chỉnh phải dùng HTTPS, không kèm thông tin đăng nhập hoặc cổng lạ")
    pinned_ips: list[str] = []
    if allow_custom:
        try:
            ip_literal = ipaddress.ip_address(raw_hostname)
        except ValueError:
            ip_literal = None

        if ip_literal is not None:
            if not _is_public_ip(ip_literal):
                raise HTTPException(status_code=422, detail="API tùy chỉnh không được trỏ vào mạng nội bộ hoặc địa chỉ riêng")
            return parsed, [str(ip_literal)]

        if hostname == "localhost" or hostname.endswith(".localhost"):
            raise HTTPException(status_code=422, detail="API tùy chỉnh không được trỏ vào mạng nội bộ hoặc địa chỉ riêng")
        labels = hostname.split(".")
        if len(hostname) > 253 or any(not HOSTNAME_LABEL_RE.fullmatch(label) for label in labels) or labels[-1].isdigit():
            raise HTTPException(status_code=422, detail="API tùy chỉnh không được trỏ vào mạng nội bộ hoặc địa chỉ riêng")

        try:
            addr_infos = socket.getaddrinfo(hostname, port or 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise HTTPException(status_code=422, detail="Không phân giải được máy chủ API tùy chỉnh") from exc
        for item in addr_infos:
            if item and len(item) > 4 and item[4]:
                raw_ip = str(item[4][0]).split("%", 1)[0]
                try:
                    resolved_ip = ipaddress.ip_address(raw_ip)
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="Địa chỉ máy chủ API tùy chỉnh không hợp lệ") from exc
                if not _is_public_ip(resolved_ip):
                    raise HTTPException(status_code=422, detail="API tùy chỉnh không được trỏ vào mạng nội bộ hoặc địa chỉ riêng")
                ip_str = str(resolved_ip)
                if ip_str not in pinned_ips:
                    pinned_ips.append(ip_str)
        if not pinned_ips:
            raise HTTPException(status_code=422, detail="Máy chủ API tùy chỉnh không có địa chỉ mạng")
    return parsed, pinned_ips


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(
        self,
        host: str,
        port: int | None = None,
        *,
        pinned_ips: tuple[str, ...],
        sni_hostname: str,
        context: ssl.SSLContext,
        timeout: float | None = 60,
        **kwargs: Any,
    ) -> None:
        super().__init__(host, port=port, context=context, timeout=timeout, **kwargs)
        self._pinned_ips = pinned_ips
        self._sni_hostname = sni_hostname

    def connect(self) -> None:
        last_exc: OSError | None = None
        raw_sock: socket.socket | None = None
        target_port = self.port or 443
        for ip_str in self._pinned_ips:
            ip_obj = ipaddress.ip_address(ip_str)
            if not _is_public_ip(ip_obj):
                raise OSError("Pinned IP is not public")
            try:
                raw_sock = socket.create_connection((ip_str, target_port), self.timeout, self.source_address)
                break
            except OSError as exc:
                last_exc = exc
        if raw_sock is None:
            if last_exc is not None:
                raise last_exc
            raise OSError("No pinned public IP available")
        try:
            if self._tunnel_host:
                self.sock = raw_sock
                self._tunnel()
            self.sock = self._context.wrap_socket(raw_sock, server_hostname=self._sni_hostname)
        except Exception:
            raw_sock.close()
            raise


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pinned_ips: list[str], sni_hostname: str, context: ssl.SSLContext | None = None) -> None:
        self._tls_context = context or ssl.create_default_context()
        super().__init__(context=self._tls_context)
        self._pinned_ips = tuple(pinned_ips)
        self._sni_hostname = sni_hostname

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(self._make_connection, req, context=self._tls_context)

    def _make_connection(self, host: str, **kwargs: Any) -> _PinnedHTTPSConnection:
        kwargs.pop("context", None)
        return _PinnedHTTPSConnection(
            host,
            pinned_ips=self._pinned_ips,
            sni_hostname=self._sni_hostname,
            context=self._tls_context,
            **kwargs,
        )


def _sanitize_upstream_ai_error(raw_body: bytes, status_code: int) -> str:
    msg = ""
    if raw_body:
        try:
            parsed = json.loads(raw_body.decode("utf-8", errors="replace"))
            if isinstance(parsed, dict):
                err = parsed.get("error")
                if isinstance(err, dict) and isinstance(err.get("message"), str):
                    msg = err["message"].strip()
                elif isinstance(parsed.get("message"), str):
                    msg = parsed["message"].strip()
        except Exception:
            msg = ""
    if msg:
        msg = re.sub(r"(sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{12,}|Bearer\s+\S+)", "[REDACTED]", msg)
        msg = " ".join(msg.split())[:200]
    if status_code in {401, 403}:
        return "API key AI không hợp lệ hoặc không có quyền truy cập mô hình đã chọn."
    if status_code == 429:
        return "Nhà cung cấp AI đang giới hạn tốc độ hoặc hết hạn mức quota (HTTP 429)."
    if status_code == 404:
        return f"Không tìm thấy mô hình AI hoặc đường dẫn API (HTTP 404){f': {msg}' if msg else ''}."
    if status_code == 400 and msg:
        return f"Yêu cầu AI bị từ chối (HTTP 400): {msg}"
    return "Nhà cung cấp AI không trả lời được; kiểm tra API key, mô hình và địa chỉ API"


class _AIUpstreamHTTPError(HTTPException):
    def __init__(self, *, status_code: int, upstream_status: int, detail: str) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.upstream_status = upstream_status


def _request_json(url: str, method: str, headers: dict[str, str], body: dict[str, Any] | None = None, allow_custom: bool = False) -> dict[str, Any]:
    parsed, pinned_ips = validate_provider_url(url, allow_custom)
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode() if body is not None else None,
        headers=headers,
        method=method,
    )
    handlers: list[Any] = [_NoRedirect]
    if allow_custom and pinned_ips:
        sni_hostname = (parsed.hostname or "").rstrip(".")
        handlers.append(_PinnedHTTPSHandler(pinned_ips, sni_hostname))
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(request, timeout=60) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        err_body = b""
        try:
            err_body = exc.read(16 * 1024)
        except Exception:
            err_body = b""
        mapped_status = 429 if exc.code == 429 else 502
        raise _AIUpstreamHTTPError(
            status_code=mapped_status,
            upstream_status=int(exc.code),
            detail=_sanitize_upstream_ai_error(err_body, int(exc.code)),
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail="Nhà cung cấp AI không trả lời được; kiểm tra API key, mô hình và địa chỉ API") from exc
    if len(raw) > MAX_RESPONSE_BYTES:
        raise HTTPException(status_code=502, detail="Phản hồi từ nhà cung cấp AI vượt giới hạn")
    try:
        result = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=502, detail="Nhà cung cấp AI trả về JSON không hợp lệ") from exc
    if not isinstance(result, dict):
        raise HTTPException(status_code=502, detail="Nhà cung cấp AI trả về cấu trúc không hợp lệ")
    return result


def _headers(settings: dict[str, str]) -> dict[str, str]:
    provider = settings["provider"]
    if provider == "google":
        return {"Content-Type": "application/json", "x-goog-api-key": settings["api_key"]}
    if provider == "anthropic":
        return {
            "Content-Type": "application/json",
            "x-api-key": settings["api_key"],
            "anthropic-version": "2023-06-01",
        }
    return {"Content-Type": "application/json", "Authorization": "Bearer " + settings["api_key"]}


def list_models() -> list[str]:
    settings = get_ai_settings()
    if not settings["api_key"]:
        raise HTTPException(status_code=503, detail="Hãy lưu API key trước khi tải danh sách mô hình")
    provider = settings["provider"]
    base = settings["base_url"] or PROVIDER_BASE_URLS.get(provider, "")
    if provider == "google":
        result = _request_json(base + "/models", "GET", _headers(settings))
        models = [
            str(item.get("name", "")).removeprefix("models/")
            for item in result.get("models", [])
            if isinstance(item, dict) and "generateContent" in item.get("supportedGenerationMethods", [])
        ]
    elif provider == "anthropic":
        result = _request_json(base + "/models?limit=1000", "GET", _headers(settings))
        models = [str(item.get("id", "")) for item in result.get("data", []) if isinstance(item, dict)]
    else:
        result = _request_json(base + "/models", "GET", _headers(settings), allow_custom=provider == "openai_compatible")
        models = [str(item.get("id", "")) for item in result.get("data", []) if isinstance(item, dict)]
    return sorted({model for model in models if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", model)}, key=str.casefold)


def generate_text(prompt: str) -> str:
    settings = get_ai_settings()
    provider = settings["provider"]
    model = settings["model"]
    if not settings["api_key"]:
        raise HTTPException(status_code=503, detail="Hãy cấu hình nhà cung cấp AI và API key trong mục Cấu hình")
    if not model:
        raise HTTPException(status_code=503, detail="Hãy chọn mô hình AI trong mục Cấu hình")
    base = settings["base_url"] or PROVIDER_BASE_URLS.get(provider, "")
    if provider == "google":
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", model):
            raise HTTPException(status_code=503, detail="Tên mô hình Google không hợp lệ")
        result = _request_json(
            f"{base}/models/{urllib.parse.quote(model, safe='._-')}:generateContent",
            "POST",
            _headers(settings),
            {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 4096}},
        )
        try:
            value = "".join(str(part.get("text", "")) for part in result["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError):
            raise HTTPException(status_code=502, detail="Google AI trả về cấu trúc nội dung không hợp lệ")
    elif provider == "anthropic":
        result = _request_json(
            base + "/messages",
            "POST",
            _headers(settings),
            {"model": model, "max_tokens": 4096, "messages": [{"role": "user", "content": prompt}]},
        )
        try:
            value = "".join(str(part.get("text", "")) for part in result["content"] if part.get("type") == "text")
        except (KeyError, TypeError):
            raise HTTPException(status_code=502, detail="Anthropic trả về cấu trúc nội dung không hợp lệ")
    elif provider == "openai":
        value = ""
        try:
            result = _request_json(
                base + "/responses",
                "POST",
                _headers(settings),
                {"model": model, "input": prompt, "max_output_tokens": 4096, "store": False},
            )
            raw_out = result.get("output_text")
            value = raw_out if isinstance(raw_out, str) else ""
            if not value:
                value = "".join(
                    str(part.get("text") or "")
                    for item in result.get("output", []) if isinstance(item, dict)
                    for part in item.get("content", [])
                    if isinstance(part, dict) and part.get("type") in {"output_text", "text"}
                )
        except _AIUpstreamHTTPError as exc:
            if exc.upstream_status not in {400, 404}:
                raise
        if not value:
            chat_res = _request_json(
                base + "/chat/completions",
                "POST",
                _headers(settings),
                {"model": model, "messages": [{"role": "user", "content": prompt}], "max_completion_tokens": 4096},
            )
            try:
                message = chat_res["choices"][0]["message"]["content"]
                value = message if isinstance(message, str) else "".join(str(part.get("text", "")) for part in message if isinstance(part, dict))
            except (KeyError, IndexError, TypeError):
                raise HTTPException(status_code=502, detail="OpenAI trả về cấu trúc nội dung không hợp lệ")
    else:
        result = _request_json(
            base + "/chat/completions",
            "POST",
            _headers(settings),
            {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 4096},
            allow_custom=provider == "openai_compatible",
        )
        try:
            message = result["choices"][0]["message"]["content"]
            value = message if isinstance(message, str) else "".join(str(part.get("text", "")) for part in message if isinstance(part, dict))
        except (KeyError, IndexError, TypeError):
            raise HTTPException(status_code=502, detail="OpenAI-compatible API trả về cấu trúc nội dung không hợp lệ")
    return re.sub(r"^```(?:html|json)?\s*|\s*```$", "", value.strip(), flags=re.IGNORECASE)
