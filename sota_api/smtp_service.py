from __future__ import annotations

import email.utils
import hashlib
import ipaddress
import json
import os
import re
import secrets
import smtplib
import socket
import ssl
import tempfile
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Iterator

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException


SMTP_CONFIG_PATH = Path(__file__).resolve().parent / ".runtime" / "smtp.enc"
SMTP_MAGIC = b"SSM1"
SMTP_AAD = b"sota-smtp-settings-v1"
SMTP_KEY_DOMAIN = b"sota-smtp-settings-v1\0"
SMTP_SECURITIES = frozenset({"starttls", "ssl", "none"})
STRICT_EMAIL_RE = re.compile(r"^[^\s@<>\"',;]+@[^\s@<>\"',;]+\.[^\s@<>\"',;]+$")
HOSTNAME_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_STDLIB_SMTP = smtplib.SMTP
_STDLIB_SMTP_SSL = smtplib.SMTP_SSL


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


def _encryption_key() -> bytes:
    configured = os.getenv("AI_SETTINGS_SECRET", "").strip() or os.getenv("JWT_SECRET", "").strip()
    if len(configured) < 32:
        raise HTTPException(status_code=503, detail="Cần cấu hình AI_SETTINGS_SECRET hoặc JWT_SECRET đủ mạnh")
    return hashlib.sha256(SMTP_KEY_DOMAIN + configured.encode("utf-8")).digest()


def _parse_default_port(raw_port: str) -> int:
    try:
        parsed = int(raw_port.strip())
    except (TypeError, ValueError, AttributeError):
        return 587
    return parsed if 1 <= parsed <= 65535 else 587


def _default_settings() -> dict[str, Any]:
    raw_security = os.getenv("SMTP_SECURITY", "starttls").strip().lower()
    security = raw_security if raw_security in SMTP_SECURITIES else "starttls"
    return {
        "host": os.getenv("SMTP_HOST", "").strip(),
        "port": _parse_default_port(os.getenv("SMTP_PORT", "587")),
        "security": security,
        "username": os.getenv("SMTP_USER", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "from_email": os.getenv("SMTP_FROM", "").strip(),
        "from_name": os.getenv("SMTP_FROM_NAME", "TITKUL").strip(),
        "reply_to": os.getenv("SMTP_REPLY_TO", "").strip(),
    }


def _read_encrypted() -> dict[str, Any] | None:
    runtime_dir = SMTP_CONFIG_PATH.parent
    if runtime_dir.is_symlink() or SMTP_CONFIG_PATH.is_symlink():
        raise HTTPException(status_code=503, detail="Đường dẫn cấu hình SMTP không hợp lệ (symbolic link bị từ chối)")
    if not SMTP_CONFIG_PATH.exists():
        return None
    try:
        fd = os.open(SMTP_CONFIG_PATH, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as stream:
            raw = stream.read()
        if len(raw) < 32 or raw[:4] != SMTP_MAGIC:
            raise ValueError("invalid smtp settings header")
        plain = AESGCM(_encryption_key()).decrypt(raw[4:16], raw[16:], SMTP_AAD)
        value = json.loads(plain)
        if not isinstance(value, dict):
            raise ValueError("invalid smtp settings payload")
        raw_port = value.get("port", 587)
        port = _parse_default_port(str(raw_port))
        raw_sec = str(value.get("security", "starttls")).strip().lower()
        security = raw_sec if raw_sec in SMTP_SECURITIES else "starttls"
        return {
            "host": str(value.get("host", "")).strip(),
            "port": port,
            "security": security,
            "username": str(value.get("username", "")).strip(),
            "password": str(value.get("password", "")),
            "from_email": str(value.get("from_email", "")).strip(),
            "from_name": str(value.get("from_name", "")).strip(),
            "reply_to": str(value.get("reply_to", "")).strip(),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Không đọc được cấu hình SMTP đã mã hóa; hãy kiểm tra khóa mã hóa") from exc


def get_smtp_settings() -> dict[str, Any]:
    stored = _read_encrypted()
    return stored if stored is not None else _default_settings()


def public_smtp_settings(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = settings if settings is not None else get_smtp_settings()
    host = str(cfg.get("host", "")).strip()
    from_email = str(cfg.get("from_email", "")).strip()
    pw = str(cfg.get("password", ""))
    if len(pw) >= 4:
        password_hint = "••••" + pw[-4:]
    elif pw:
        password_hint = "••••"
    else:
        password_hint = ""
    return {
        "host": host,
        "port": int(cfg.get("port", 587)),
        "security": str(cfg.get("security", "starttls")),
        "username": str(cfg.get("username", "")),
        "from_email": from_email,
        "from_name": str(cfg.get("from_name", "")),
        "reply_to": str(cfg.get("reply_to", "")),
        "has_password": bool(pw),
        "password_hint": password_hint,
        "configured": bool(host and from_email),
    }


def _is_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    target = mapped if mapped is not None else ip_obj
    return bool(
        target.is_global
        and not target.is_private
        and not target.is_loopback
        and not target.is_link_local
        and not target.is_multicast
        and not target.is_reserved
        and not target.is_unspecified
    )


def _validate_smtp_host(host: str, port: int) -> list[str]:
    if not host:
        return []
    if (
        len(host) > 253
        or _has_control_chars(host)
        or any(ch.isspace() or ch in {"/", "\\", ":", "@", "?", "#"} for ch in host)
    ):
        raise HTTPException(status_code=422, detail="Tên máy chủ SMTP không hợp lệ")

    allow_private = _env_flag("SOTA_SMTP_ALLOW_PRIVATE")
    try:
        ip_literal = ipaddress.ip_address(host)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if not allow_private and not _is_public_ip(ip_literal):
            raise HTTPException(status_code=422, detail="Máy chủ SMTP không được trỏ vào localhost hoặc mạng nội bộ")
        return [str(ip_literal)]

    clean_host = host[:-1] if host.endswith(".") else host
    lower_host = clean_host.lower()
    if not allow_private and (lower_host == "localhost" or lower_host.endswith(".localhost")):
        raise HTTPException(status_code=422, detail="Máy chủ SMTP không được trỏ vào localhost hoặc mạng nội bộ")

    labels = clean_host.split(".")
    if not clean_host or any(not HOSTNAME_LABEL_RE.fullmatch(label) for label in labels) or labels[-1].isdigit():
        raise HTTPException(status_code=422, detail="Tên máy chủ SMTP không hợp lệ")

    if not allow_private:
        try:
            addr_infos = socket.getaddrinfo(clean_host, port, type=socket.SOCK_STREAM)
            ordered_addrs: list[str] = []
            for item in addr_infos:
                if item and item[4]:
                    addr = item[4][0]
                    if addr not in ordered_addrs:
                        ordered_addrs.append(addr)
        except OSError as exc:
            raise HTTPException(status_code=422, detail="Không phân giải được tên máy chủ SMTP") from exc
        if not ordered_addrs:
            raise HTTPException(status_code=422, detail="Không phân giải được tên máy chủ SMTP")
        validated_ips: list[str] = []
        for address in ordered_addrs:
            raw_ip = address.split("%", 1)[0]
            try:
                resolved_ip = ipaddress.ip_address(raw_ip)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="Địa chỉ mạng máy chủ SMTP không hợp lệ") from exc
            if not _is_public_ip(resolved_ip):
                raise HTTPException(status_code=422, detail="Máy chủ SMTP không được trỏ vào localhost hoặc mạng nội bộ")
            validated_ips.append(str(resolved_ip))
        return validated_ips
    return []


def is_valid_single_email(value: str) -> bool:
    return bool(value and len(value) <= 254 and not _has_control_chars(value) and STRICT_EMAIL_RE.fullmatch(value))


def save_smtp_settings(payload: dict[str, Any]) -> dict[str, Any]:
    current = get_smtp_settings()

    for str_field in ("host", "security", "username", "from_email", "from_name", "reply_to"):
        if str_field in payload and payload[str_field] is not None:
            if not isinstance(payload[str_field], str):
                raise HTTPException(status_code=422, detail=f"Trường {str_field} không hợp lệ")
            if _has_control_chars(payload[str_field]):
                raise HTTPException(status_code=422, detail="Cấu hình SMTP chứa ký tự điều khiển không hợp lệ")

    raw_port = payload["port"] if "port" in payload and payload["port"] is not None else current["port"]
    if isinstance(raw_port, bool):
        raise HTTPException(status_code=422, detail="Cổng SMTP không hợp lệ")
    try:
        port = int(raw_port)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Cổng SMTP không hợp lệ") from exc
    if not (1 <= port <= 65535):
        raise HTTPException(status_code=422, detail="Cổng SMTP phải nằm trong khoảng 1..65535")

    raw_security = payload["security"] if "security" in payload and payload["security"] is not None else current["security"]
    security = str(raw_security).strip().lower()
    if security not in SMTP_SECURITIES:
        raise HTTPException(status_code=422, detail="Chế độ bảo mật SMTP không hợp lệ")
    if (
        os.getenv("APP_ENV", "").strip().lower() == "production"
        and security == "none"
        and not _env_flag("SOTA_SMTP_ALLOW_INSECURE")
    ):
        raise HTTPException(status_code=422, detail="Production yêu cầu SMTP dùng STARTTLS hoặc SSL")

    raw_host = payload["host"] if "host" in payload and payload["host"] is not None else current["host"]
    host = str(raw_host).strip()
    _validate_smtp_host(host, port)

    raw_from_email = payload["from_email"] if "from_email" in payload and payload["from_email"] is not None else current["from_email"]
    from_email = str(raw_from_email).strip()
    if host and not from_email:
        raise HTTPException(status_code=422, detail="Cần nhập địa chỉ email gửi đi (from_email)")
    if from_email and not is_valid_single_email(from_email):
        raise HTTPException(status_code=422, detail="Địa chỉ email gửi đi (from_email) không hợp lệ")

    raw_reply_to = payload["reply_to"] if "reply_to" in payload and payload["reply_to"] is not None else current["reply_to"]
    reply_to = str(raw_reply_to).strip()
    if reply_to and not is_valid_single_email(reply_to):
        raise HTTPException(status_code=422, detail="Địa chỉ email phản hồi (reply_to) không hợp lệ")

    raw_from_name = payload["from_name"] if "from_name" in payload and payload["from_name"] is not None else current["from_name"]
    from_name = str(raw_from_name).strip()
    if len(from_name) > 120 or _has_control_chars(from_name):
        raise HTTPException(status_code=422, detail="Tên người gửi (from_name) không hợp lệ")

    raw_username = payload["username"] if "username" in payload and payload["username"] is not None else current["username"]
    username = str(raw_username).strip()
    if len(username) > 254 or _has_control_chars(username):
        raise HTTPException(status_code=422, detail="Tài khoản SMTP không hợp lệ")

    clear_password = bool(payload.get("clear_password", False))
    new_password = payload.get("password")
    if clear_password:
        password = ""
    elif new_password is None or new_password == "":
        password = str(current.get("password", ""))
    else:
        if not isinstance(new_password, str):
            raise HTTPException(status_code=422, detail="Mật khẩu SMTP không hợp lệ")
        if len(new_password) > 1024 or any(ord(ch) < 32 or ord(ch) == 127 for ch in new_password):
            raise HTTPException(status_code=422, detail="Mật khẩu SMTP không hợp lệ")
        password = new_password

    value: dict[str, Any] = {
        "host": host,
        "port": port,
        "security": security,
        "username": username,
        "password": password,
        "from_email": from_email,
        "from_name": from_name,
        "reply_to": reply_to,
    }

    key = _encryption_key()
    plain = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    nonce = secrets.token_bytes(12)
    encrypted = SMTP_MAGIC + nonce + AESGCM(key).encrypt(nonce, plain, SMTP_AAD)

    runtime_dir = SMTP_CONFIG_PATH.parent
    if runtime_dir.is_symlink() or SMTP_CONFIG_PATH.is_symlink():
        raise HTTPException(status_code=503, detail="Đường dẫn cấu hình SMTP không được là symbolic link")
    runtime_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if runtime_dir.is_symlink():
        raise HTTPException(status_code=503, detail="Đường dẫn cấu hình SMTP không được là symbolic link")
    os.chmod(runtime_dir, 0o700)

    fd, temporary_name = tempfile.mkstemp(prefix=".smtp-", dir=runtime_dir)
    temporary = Path(temporary_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(encrypted)
        if SMTP_CONFIG_PATH.is_symlink():
            raise HTTPException(status_code=503, detail="Đường dẫn cấu hình SMTP không được là symbolic link")
        os.replace(temporary, SMTP_CONFIG_PATH)
        os.chmod(SMTP_CONFIG_PATH, 0o600)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    return public_smtp_settings(value)


def _dial_pinned_socket(
    pinned_ips: tuple[str, ...],
    port: int,
    timeout: Any,
    source_address: Any,
) -> socket.socket:
    last_exc: OSError | None = None
    for ip_str in pinned_ips:
        ip_obj = ipaddress.ip_address(ip_str)
        if not _is_public_ip(ip_obj):
            raise HTTPException(status_code=422, detail="Máy chủ SMTP không được trỏ vào localhost hoặc mạng nội bộ")
        try:
            return socket.create_connection((ip_str, port), timeout, source_address)
        except OSError as exc:
            last_exc = exc
    if last_exc is not None:
        raise last_exc
    raise OSError("Không có địa chỉ IP công khai hợp lệ cho máy chủ SMTP")


class _PinnedSMTP(_STDLIB_SMTP):
    def __init__(self, host: str, port: int, *, timeout: float, pinned_ips: list[str]) -> None:
        self._pinned_ips = tuple(pinned_ips)
        super().__init__(host, port, timeout=timeout)

    def _get_socket(self, host: str, port: int, timeout: float) -> socket.socket:
        return _dial_pinned_socket(self._pinned_ips, port, timeout, self.source_address)


class _PinnedSMTP_SSL(_STDLIB_SMTP_SSL):
    def __init__(
        self,
        host: str,
        port: int,
        *,
        timeout: float,
        context: ssl.SSLContext,
        pinned_ips: list[str],
    ) -> None:
        self._pinned_ips = tuple(pinned_ips)
        super().__init__(host, port, timeout=timeout, context=context)

    def _get_socket(self, host: str, port: int, timeout: float) -> socket.socket:
        raw_sock = _dial_pinned_socket(self._pinned_ips, port, timeout, self.source_address)
        try:
            return self.context.wrap_socket(raw_sock, server_hostname=self._host)
        except Exception:
            raw_sock.close()
            raise


@contextmanager
def open_smtp_client(settings: dict[str, Any] | None = None, timeout: int = 20) -> Iterator[smtplib.SMTP]:
    cfg = settings if settings is not None else get_smtp_settings()
    host = str(cfg.get("host", "")).strip()
    from_email = str(cfg.get("from_email", "")).strip()
    if not host or not from_email:
        raise HTTPException(status_code=503, detail="Chưa cấu hình máy chủ SMTP để gửi email")
    raw_port = cfg.get("port", 587)
    if isinstance(raw_port, bool):
        raise HTTPException(status_code=422, detail="Cổng SMTP không hợp lệ")
    try:
        port = int(raw_port)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Cổng SMTP không hợp lệ") from exc
    if not (1 <= port <= 65535):
        raise HTTPException(status_code=422, detail="Cổng SMTP phải nằm trong khoảng 1..65535")

    security = str(cfg.get("security", "starttls")).strip().lower()
    if security not in SMTP_SECURITIES:
        raise HTTPException(status_code=422, detail="Chế độ bảo mật SMTP không hợp lệ")
    if (
        os.getenv("APP_ENV", "").strip().lower() == "production"
        and security == "none"
        and not _env_flag("SOTA_SMTP_ALLOW_INSECURE")
    ):
        raise HTTPException(status_code=503, detail="Production yêu cầu SMTP dùng STARTTLS hoặc SSL")

    pinned_ips = _validate_smtp_host(host, port)
    allow_private = _env_flag("SOTA_SMTP_ALLOW_PRIVATE")
    username = str(cfg.get("username", "")).strip()
    password = str(cfg.get("password", ""))

    client: smtplib.SMTP | None = None
    try:
        if security == "ssl":
            tls_context = ssl.create_default_context()
            if smtplib.SMTP_SSL is _STDLIB_SMTP_SSL and not allow_private and pinned_ips:
                client = _PinnedSMTP_SSL(host, port, timeout=timeout, context=tls_context, pinned_ips=pinned_ips)
            else:
                client = smtplib.SMTP_SSL(host, port, timeout=timeout, context=tls_context)
            client.ehlo()
        else:
            if smtplib.SMTP is _STDLIB_SMTP and not allow_private and pinned_ips:
                client = _PinnedSMTP(host, port, timeout=timeout, pinned_ips=pinned_ips)
            else:
                client = smtplib.SMTP(host, port, timeout=timeout)
            client.ehlo()
            if security == "starttls":
                tls_context = ssl.create_default_context()
                client.starttls(context=tls_context)
                client.ehlo()
        if username:
            client.login(username, password)
    except HTTPException:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
        raise
    except (smtplib.SMTPAuthenticationError, smtplib.SMTPException, ssl.SSLError, OSError) as exc:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
        raise HTTPException(status_code=502, detail="Không kết nối hoặc xác thực được máy chủ SMTP") from exc

    try:
        yield client
    finally:
        try:
            client.quit()
        except Exception:
            try:
                client.close()
            except Exception:
                pass


def send_individual_emails(
    recipients: list[dict[str, Any]],
    subject: str,
    attachment: tuple[str, bytes, str, str] | None = None,
    settings: dict[str, Any] | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    if not recipients:
        return 0, []
    cfg = settings if settings is not None else get_smtp_settings()
    from_email = str(cfg.get("from_email", "")).strip()
    from_name = str(cfg.get("from_name", "")).strip()
    reply_to = str(cfg.get("reply_to", "")).strip()
    if _has_control_chars(subject) or _has_control_chars(from_email) or _has_control_chars(from_name) or _has_control_chars(reply_to):
        raise HTTPException(status_code=422, detail="Header email chứa ký tự điều khiển không hợp lệ")
    if not is_valid_single_email(from_email):
        raise HTTPException(status_code=503, detail="Địa chỉ email gửi đi (from_email) trong cấu hình SMTP không hợp lệ")
    if reply_to and not is_valid_single_email(reply_to):
        raise HTTPException(status_code=503, detail="Địa chỉ email phản hồi (reply_to) trong cấu hình SMTP không hợp lệ")

    formatted_from = email.utils.formataddr((from_name, from_email)) if from_name else from_email
    sent_count = 0
    failed: list[dict[str, Any]] = []

    with open_smtp_client(cfg) as client:
        for item in recipients:
            recipient_id = int(item["id"])
            to_email = str(item["email"]).strip()
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = formatted_from
            msg["To"] = to_email
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(str(item["plain_body"]))
            msg.add_alternative(str(item["html_body"]), subtype="html")
            if attachment is not None:
                att_filename, att_bytes, maintype, subtype = attachment
                msg.add_attachment(att_bytes, maintype=maintype, subtype=subtype, filename=att_filename)
            try:
                refused = client.send_message(msg)
                if refused:
                    failed.append({"id": recipient_id, "error": "Địa chỉ email bị máy chủ từ chối"})
                else:
                    sent_count += 1
            except (smtplib.SMTPRecipientsRefused, smtplib.SMTPDataError):
                try:
                    client.rset()
                except Exception:
                    pass
                failed.append({"id": recipient_id, "error": "Địa chỉ email bị máy chủ từ chối"})
            except (smtplib.SMTPAuthenticationError, smtplib.SMTPException, ssl.SSLError, OSError) as exc:
                raise HTTPException(status_code=502, detail="Không kết nối hoặc xác thực được máy chủ SMTP") from exc

    return sent_count, failed
