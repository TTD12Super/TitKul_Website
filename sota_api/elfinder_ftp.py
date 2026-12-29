from __future__ import annotations

import base64
import bz2
import ftplib
import gzip
import io
import ipaddress
import lzma
import mimetypes
import os
import posixpath
import re
import shutil
import socket
import ssl
import sys
import tarfile
import time
import uuid
import warnings
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from smtp_service import HOSTNAME_LABEL_RE, _is_public_ip


MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_TOTAL_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_FILES = 2000
MAX_EXPANDED_BYTES = 100 * 1024 * 1024
COMPOUND_TAR_SUFFIXES = (".tar.gz", ".tar.bz2", ".tar.xz")
ALLOWED_SUFFIXES = frozenset({
    ".bmp", ".gif", ".jpg", ".jpeg", ".png", ".ico", ".tif", ".tiff", ".txt",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp",
    ".gz", ".zip", ".rar", ".pdf", ".ps", ".rtf", ".mp4", ".webm", ".mov",
    ".tar", ".tgz", ".bz2", ".tbz2", ".xz", ".txz",
})
DANGEROUS_SUFFIXES = frozenset({
    ".php", ".php3", ".php4", ".php5", ".php7", ".php8", ".phps", ".phtml", ".phtm", ".pht", ".phar",
    ".cgi", ".pl", ".py", ".rb", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".html", ".htm",
    ".shtml", ".shtm", ".xhtml", ".svg", ".svgz", ".asp", ".aspx", ".jsp", ".jspx",
    ".ini", ".user.ini", ".htaccess", ".htpasswd", ".config", ".xml", ".xsl", ".xslt", ".rdf",
})
INLINE_SAFE_MIMES = frozenset({
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/x-icon",
    "application/pdf", "video/mp4", "video/webm", "video/quicktime",
})
ELFINDER_FILE_CSP = "sandbox; default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'"
_STDLIB_FTP = ftplib.FTP
_STDLIB_FTP_TLS = ftplib.FTP_TLS
MOUNTS: dict[str, "FTPMount"] = {}
MOUNT_TTL_SECONDS = 2 * 60 * 60


def _add_copy_budget(budget: dict[str, int], size: int = 0) -> None:
    budget["items"] += 1
    budget["bytes"] += max(0, size)
    if budget["items"] > MAX_FILES or budget["bytes"] > MAX_EXPANDED_BYTES:
        raise HTTPException(status_code=413, detail="Thao tác FTP vượt giới hạn 2.000 mục hoặc 100 MB")


def _retrieve_content(ftp: ftplib.FTP, path: str, remaining: int = MAX_EXPANDED_BYTES) -> bytes:
    try:
        known_size = ftp.size(path)
    except ftplib.Error:
        known_size = None
    if known_size is not None and known_size > remaining:
        raise HTTPException(status_code=413, detail="Tệp FTP vượt giới hạn tải hoặc sao chép")
    chunks: list[bytes] = []
    received = 0

    def append_chunk(chunk: bytes) -> None:
        nonlocal received
        received += len(chunk)
        if received > remaining:
            raise HTTPException(status_code=413, detail="Tệp FTP vượt giới hạn tải hoặc sao chép")
        chunks.append(chunk)

    ftp.retrbinary("RETR " + path, append_chunk, blocksize=1024 * 1024)
    return b"".join(chunks)


@dataclass
class FTPMount:
    volume: str
    owner_id: int
    host: str
    port: int
    username: str
    password: str
    root: str
    alias: str
    tls: bool
    created_at: float
    api_base_url: str = ""


def _hash(volume: str, relative: str) -> str:
    raw = relative.replace("\\", "/")
    if raw in {"", "."}:
        raw = "/"
    if not raw.startswith("/"):
        raw = "/" + raw
    token = base64.b64encode(raw.encode("utf-8")).decode("ascii").translate(str.maketrans("+/=", "-_.")).rstrip(".")
    return volume + token


def _decode_hash(value: str, volume: str) -> str:
    if not value.startswith(volume):
        raise HTTPException(status_code=400, detail="Hash FTP elFinder không hợp lệ")
    token = value[len(volume):].translate(str.maketrans("-_.", "+/="))
    token += "=" * ((4 - len(token) % 4) % 4)
    try:
        decoded = base64.b64decode(token, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Hash FTP elFinder không hợp lệ") from exc
    path = PurePosixPath(decoded)
    parts = path.parts[1:] if path.is_absolute() else path.parts
    if any(part in {"", ".", ".."} or part.startswith(".") for part in parts):
        raise HTTPException(status_code=400, detail="Đường dẫn FTP không hợp lệ")
    relative = "/".join(parts)
    if any(ord(char) < 32 or ord(char) == 127 for char in relative):
        raise HTTPException(status_code=400, detail="Đường dẫn FTP không hợp lệ")
    return relative


def _is_ftp_hash(value: str) -> bool:
    return bool(re.match(r"^f[0-9a-f]{8}_", value))


def _cleanup_expired_mounts() -> None:
    now = time.time()
    for volume, mount in list(MOUNTS.items()):
        if now - mount.created_at > MOUNT_TTL_SECONDS:
            MOUNTS.pop(volume, None)


def _find_mount(value: str, owner_id: int) -> FTPMount:
    _cleanup_expired_mounts()
    volume = value[:10] if _is_ftp_hash(value) else ""
    mount = MOUNTS.get(volume)
    if not mount or mount.owner_id != owner_id:
        raise HTTPException(status_code=404, detail="Kết nối FTP đã hết hạn; hãy kết nối lại")
    return mount


def _validate_host(host: str, port: int) -> list[str]:
    raw_host = str(host).strip()
    if raw_host.startswith("[") and raw_host.endswith("]"):
        raw_host = raw_host[1:-1]
    normalized = raw_host.lower().rstrip(".")
    allowed = {
        item.strip().lower().rstrip(".").strip("[]")
        for item in os.getenv("SOTA_FTP_ALLOWED_HOSTS", "").split(",")
        if item.strip()
    }
    if normalized in allowed:
        return []
    if (
        not normalized
        or len(normalized) > 253
        or "%" in normalized
        or any(ord(ch) < 33 or ord(ch) == 127 or ch in {"/", "\\", "@", "?", "#"} for ch in normalized)
    ):
        raise HTTPException(status_code=422, detail="Máy chủ FTP hoặc cổng không hợp lệ")

    try:
        ip_literal = ipaddress.ip_address(normalized)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if not _is_public_ip(ip_literal):
            raise HTTPException(status_code=403, detail="FTP tới mạng nội bộ chỉ dùng được với host trong SOTA_FTP_ALLOWED_HOSTS")
        return [str(ip_literal)]

    if normalized == "localhost" or normalized.endswith(".localhost"):
        raise HTTPException(status_code=403, detail="FTP tới mạng nội bộ chỉ dùng được với host trong SOTA_FTP_ALLOWED_HOSTS")
    labels = normalized.split(".")
    if any(not HOSTNAME_LABEL_RE.fullmatch(label) for label in labels):
        raise HTTPException(status_code=422, detail="Máy chủ FTP hoặc cổng không hợp lệ")
    if labels[-1].isdigit():
        raise HTTPException(status_code=403, detail="FTP tới mạng nội bộ chỉ dùng được với host trong SOTA_FTP_ALLOWED_HOSTS")

    try:
        addr_infos = socket.getaddrinfo(normalized, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise HTTPException(status_code=422, detail="Không phân giải được máy chủ FTP") from exc
    pinned_ips: list[str] = []
    for item in addr_infos:
        if item and len(item) > 4 and item[4]:
            raw_ip = str(item[4][0]).split("%", 1)[0]
            try:
                resolved_ip = ipaddress.ip_address(raw_ip)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="Địa chỉ máy chủ FTP không hợp lệ") from exc
            if not _is_public_ip(resolved_ip):
                raise HTTPException(status_code=403, detail="FTP tới mạng nội bộ chỉ dùng được với host trong SOTA_FTP_ALLOWED_HOSTS")
            ip_str = str(resolved_ip)
            if ip_str not in pinned_ips:
                pinned_ips.append(ip_str)
    if not pinned_ips:
        raise HTTPException(status_code=422, detail="Máy chủ FTP không có địa chỉ mạng")
    return pinned_ips


def _dial_pinned_ftp_socket(
    pinned_ips: tuple[str, ...],
    port: int,
    timeout: Any,
    source_address: Any,
) -> socket.socket:
    last_exc: OSError | None = None
    for ip_str in pinned_ips:
        ip_obj = ipaddress.ip_address(ip_str)
        if not _is_public_ip(ip_obj):
            raise HTTPException(status_code=403, detail="FTP tới mạng nội bộ chỉ dùng được với host trong SOTA_FTP_ALLOWED_HOSTS")
        try:
            return socket.create_connection((ip_str, port), timeout, source_address=source_address)
        except OSError as exc:
            last_exc = exc
    if last_exc is not None:
        raise last_exc
    raise OSError("Không có địa chỉ IP công khai hợp lệ cho máy chủ FTP")


class _PinnedFTPMixin:
    _pinned_ips: tuple[str, ...]

    def connect(self, host: str = "", port: int = 0, timeout: float = -999, source_address: Any = None) -> str:
        if host != "":
            self.host = host  # type: ignore[attr-defined]
        if port > 0:
            self.port = port  # type: ignore[attr-defined]
        if timeout != -999:
            self.timeout = timeout  # type: ignore[attr-defined]
        if self.timeout is not None and not self.timeout:  # type: ignore[attr-defined]
            raise ValueError("Non-blocking socket (timeout=0) is not supported")
        if source_address is not None:
            self.source_address = source_address  # type: ignore[attr-defined]
        self.trust_server_pasv_ipv4_address = False  # type: ignore[attr-defined]
        sys.audit("ftplib.connect", self, self.host, self.port)  # type: ignore[attr-defined]
        self.sock = _dial_pinned_ftp_socket(  # type: ignore[attr-defined]
            self._pinned_ips,
            self.port,  # type: ignore[attr-defined]
            self.timeout,  # type: ignore[attr-defined]
            self.source_address,  # type: ignore[attr-defined]
        )
        self.af = self.sock.family  # type: ignore[attr-defined]
        self.file = self.sock.makefile("r", encoding=self.encoding)  # type: ignore[attr-defined]
        self.welcome = self.getresp()  # type: ignore[attr-defined]
        return self.welcome  # type: ignore[attr-defined]

    def makepasv(self) -> tuple[str, int]:
        host, port = super().makepasv()  # type: ignore[misc]
        raw_ip = str(host).split("%", 1)[0]
        try:
            pasv_ip = ipaddress.ip_address(raw_ip)
        except ValueError as exc:
            raise HTTPException(status_code=403, detail="Địa chỉ kênh dữ liệu PASV FTP không hợp lệ") from exc
        if not _is_public_ip(pasv_ip):
            raise HTTPException(status_code=403, detail="FTP PASV không được trỏ vào mạng nội bộ")
        return str(pasv_ip), port


class _PinnedFTP(_PinnedFTPMixin, _STDLIB_FTP):
    def __init__(self, *, pinned_ips: list[str], timeout: float = 12) -> None:
        self._pinned_ips = tuple(pinned_ips)
        super().__init__(timeout=timeout)


class _PinnedFTP_TLS(_PinnedFTPMixin, _STDLIB_FTP_TLS):
    def __init__(self, *, pinned_ips: list[str], timeout: float = 12, context: ssl.SSLContext) -> None:
        self._pinned_ips = tuple(pinned_ips)
        super().__init__(timeout=timeout, context=context)


def _connect(mount: FTPMount) -> ftplib.FTP:
    pinned_ips = _validate_host(mount.host, mount.port)
    try:
        if mount.tls:
            tls_context = ssl.create_default_context()
            if pinned_ips and ftplib.FTP_TLS is _STDLIB_FTP_TLS:
                ftp: ftplib.FTP = _PinnedFTP_TLS(pinned_ips=pinned_ips, timeout=12, context=tls_context)
            else:
                ftp = ftplib.FTP_TLS(timeout=12, context=tls_context)
        else:
            if pinned_ips and ftplib.FTP is _STDLIB_FTP:
                ftp = _PinnedFTP(pinned_ips=pinned_ips, timeout=12)
            else:
                ftp = ftplib.FTP(timeout=12)
        ftp.connect(mount.host, mount.port)
        ftp.login(mount.username, mount.password)
        ftp.set_pasv(True)
        if mount.tls and isinstance(ftp, ftplib.FTP_TLS):
            ftp.prot_p()
        ftp.cwd(mount.root)
        return ftp
    except HTTPException:
        raise
    except (OSError, ftplib.Error, TimeoutError) as exc:
        raise HTTPException(status_code=502, detail="Không kết nối được FTP; kiểm tra máy chủ, cổng và thông tin đăng nhập") from exc


def _relative_hash(mount: FTPMount, relative: str) -> str:
    return _hash(mount.volume, relative)


def _remote_path(mount: FTPMount, value: str) -> tuple[str, str]:
    relative = _decode_hash(value, mount.volume)
    remote = posixpath.normpath(posixpath.join(mount.root, relative))
    root = posixpath.normpath(mount.root)
    if remote != root and not remote.startswith(root.rstrip("/") + "/"):
        raise HTTPException(status_code=403, detail="Đường dẫn FTP nằm ngoài thư mục được gắn")
    return remote, relative


def _local_path(value: str, local_root: Path) -> Path:
    volume = "l1_"
    if not value.startswith(volume):
        raise HTTPException(status_code=400, detail="Hash tệp elFinder không hợp lệ")
    token = value[len(volume):].translate(str.maketrans("-_.", "+/="))
    token += "=" * ((4 - len(token) % 4) % 4)
    try:
        decoded = base64.b64decode(token, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Hash tệp elFinder không hợp lệ") from exc
    parts = PurePosixPath(decoded).parts
    parts = parts[1:] if parts and parts[0] == "/" else parts
    if any(part in {"", ".", ".."} or part.startswith(".") for part in parts):
        raise HTTPException(status_code=403, detail="Không cho phép truy cập mục ẩn")
    candidate = local_root.joinpath(*parts)
    current = local_root
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise HTTPException(status_code=403, detail="Không cho phép truy cập symbolic link")
    if not candidate.exists() or not candidate.resolve().is_relative_to(local_root.resolve()):
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp nguồn")
    return candidate


def _hash_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    if isinstance(value, str):
        if value.startswith("["):
            import json
            try:
                decoded = json.loads(value)
                return [str(item) for item in decoded] if isinstance(decoded, list) else []
            except json.JSONDecodeError:
                return []
        return [part for part in value.split(",") if part]
    return []


def _validate_name(name: str, allow_suffix: bool = True, *, is_dir: bool = False) -> str:
    safe_name = str(name).strip()
    if (
        not safe_name
        or len(safe_name.encode("utf-8")) > 255
        or safe_name in {".", ".."}
        or safe_name.startswith(".")
        or safe_name.endswith(".")
        or "/" in safe_name
        or "\\" in safe_name
        or ":" in safe_name
        or any(ord(char) < 32 or ord(char) == 127 for char in safe_name)
    ):
        raise HTTPException(status_code=400, detail="Tên tệp FTP không hợp lệ")
    lower_name = safe_name.lower()
    for part in lower_name.split(".")[1:]:
        if f".{part}" in DANGEROUS_SUFFIXES:
            raise HTTPException(
                status_code=400 if is_dir else 415,
                detail="Định dạng tệp không được phép trong elFinder",
            )
    if not is_dir and allow_suffix:
        suffix = PurePosixPath(safe_name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES and not lower_name.endswith(COMPOUND_TAR_SUFFIXES):
            raise HTTPException(status_code=415, detail="Định dạng tệp không được phép trong elFinder")
    return safe_name


def _remote_exists(ftp: ftplib.FTP, path: str) -> bool:
    if _is_dir(ftp, path):
        return True
    try:
        ftp.size(path)
        return True
    except ftplib.Error:
        return False


def _remote_unused(ftp: ftplib.FTP, parent: str, name: str) -> str:
    stem, suffix = posixpath.splitext(name)
    candidate = posixpath.join(parent, name)
    if not _remote_exists(ftp, candidate):
        return candidate
    for index in range(1, 10000):
        candidate = posixpath.join(parent, f"{stem}_{index}{suffix}")
        if not _remote_exists(ftp, candidate):
            return candidate
    raise HTTPException(status_code=409, detail="Không thể tạo tên tệp FTP duy nhất")


def _copy_local_to_remote(ftp: ftplib.FTP, source: Path, destination: str) -> None:
    _copy_local_to_remote_budget(ftp, source, destination, {"items": 0, "bytes": 0})


def _copy_local_to_remote_budget(ftp: ftplib.FTP, source: Path, destination: str, budget: dict[str, int], depth: int = 0) -> None:
    if depth > 100:
        raise HTTPException(status_code=413, detail="Cây thư mục vượt quá 100 cấp")
    if source.is_symlink():
        raise HTTPException(status_code=403, detail="Không sao chép symbolic link qua FTP")
    _validate_name(source.name, is_dir=source.is_dir())
    if source.is_dir():
        _add_copy_budget(budget)
        ftp.mkd(destination)
        for child in source.iterdir():
            if child.name.startswith("."):
                continue
            _copy_local_to_remote_budget(ftp, child, posixpath.join(destination, child.name), budget, depth + 1)
    else:
        _add_copy_budget(budget, source.stat().st_size)
        with source.open("rb") as stream:
            ftp.storbinary("STOR " + destination, stream)


def _copy_remote_to_local(ftp: ftplib.FTP, source: str, destination: Path) -> None:
    _copy_remote_to_local_budget(ftp, source, destination, {"items": 0, "bytes": 0})


def _copy_remote_to_local_budget(ftp: ftplib.FTP, source: str, destination: Path, budget: dict[str, int]) -> None:
    if _is_dir(ftp, source):
        _validate_name(destination.name, is_dir=True)
        _add_copy_budget(budget)
        destination.mkdir(mode=0o755)
        for name, _ in _list(ftp, source):
            if name.startswith("."):
                continue
            _copy_remote_to_local_budget(ftp, posixpath.join(source, name), destination / name, budget)
    else:
        _validate_name(destination.name, is_dir=False)
        content = _retrieve_content(ftp, source, MAX_EXPANDED_BYTES - budget["bytes"])
        _validate_file_content(destination.name, content)
        _add_copy_budget(budget, len(content))
        destination.write_bytes(content)


def _copy_local_to_local(source: Path, destination: Path) -> None:
    _copy_local_to_local_budget(source, destination, {"items": 0, "bytes": 0})


def _copy_local_to_local_budget(source: Path, destination: Path, budget: dict[str, int], depth: int = 0) -> None:
    if depth > 100:
        raise HTTPException(status_code=413, detail="Cây thư mục vượt quá 100 cấp")
    if source.is_symlink():
        raise HTTPException(status_code=403, detail="Không sao chép symbolic link")
    _validate_name(source.name, is_dir=source.is_dir())
    if source.is_dir():
        _add_copy_budget(budget)
        destination.mkdir(mode=0o755)
        for child in source.iterdir():
            if not child.name.startswith("."):
                _copy_local_to_local_budget(child, destination / child.name, budget, depth + 1)
    else:
        _add_copy_budget(budget, source.stat().st_size)
        shutil.copy2(source, destination)


def _cleanup_local_copy(destination: Path) -> None:
    if destination.is_symlink():
        destination.unlink(missing_ok=True)
    elif destination.is_dir():
        shutil.rmtree(destination, ignore_errors=True)
    else:
        destination.unlink(missing_ok=True)


def _cleanup_remote_copy(ftp: ftplib.FTP, destination: str) -> None:
    try:
        if _is_dir(ftp, destination):
            _remove_remote_tree(ftp, destination)
        else:
            ftp.delete(destination)
    except ftplib.Error:
        pass


def _ensure_local_safe(source: Path, depth: int = 0, budget: dict[str, int] | None = None) -> None:
    if depth > 100:
        raise HTTPException(status_code=413, detail="Cây thư mục vượt quá 100 cấp")
    budget = budget if budget is not None else {"items": 0, "bytes": 0}
    if source.is_symlink():
        raise HTTPException(status_code=403, detail="Không chuyển symbolic link")
    _validate_name(source.name, is_dir=source.is_dir())
    if source.is_dir():
        _add_copy_budget(budget)
        for child in source.iterdir():
            if not child.name.startswith("."):
                _ensure_local_safe(child, depth + 1, budget)
    else:
        _add_copy_budget(budget, source.stat().st_size)


def _local_stat(path: Path, local_root: Path) -> dict[str, Any]:
    relative = path.relative_to(local_root).as_posix() if path != local_root else ""
    is_dir = path.is_dir()
    result: dict[str, Any] = {
        "name": path.name if relative else "/",
        "hash": _hash("l1_", relative),
        "mime": "directory" if is_dir else (mimetypes.guess_type(path.name)[0] or "application/octet-stream"),
        "ts": int(path.stat().st_mtime), "size": 0 if is_dir else int(path.stat().st_size),
        "read": 1, "write": 1, "locked": 0, "dirs": 0,
    }
    if relative:
        parent = path.parent.relative_to(local_root).as_posix() if path.parent != local_root else ""
        result["phash"] = _hash("l1_", parent)
    if not is_dir:
        result["url"] = "../../upload/elfinder/" + quote(relative, safe="/")
    return result


def _paste_ftp(args: dict[str, Any], owner_id: int, local_root: Path) -> dict[str, Any] | None:
    sources = _hash_list(args.get("targets", args.get("targets[]")))
    destination_hash = str(args.get("dst", args.get("target", "")))
    destination_is_ftp = _is_ftp_hash(destination_hash)
    source_is_ftp = any(_is_ftp_hash(item) for item in sources)
    if not destination_is_ftp and not source_is_ftp:
        return None
    if not sources:
        raise HTTPException(status_code=400, detail="Chưa chọn tệp để sao chép hoặc di chuyển")
    if len(sources) > MAX_FILES:
        raise HTTPException(status_code=413, detail="Chỉ xử lý tối đa 2.000 mục mỗi lần")
    cut = str(args.get("cut", "0")) == "1"
    copy_budget: dict[str, int] = {"items": 0, "bytes": 0}
    added: list[dict[str, Any]] = []
    removed: list[str] = []

    destination_mount = _find_mount(destination_hash, owner_id) if destination_is_ftp else None
    destination_remote = destination_relative = ""
    destination_local: Path | None = None
    if destination_mount:
        destination_remote, destination_relative = _remote_path(destination_mount, destination_hash)
        with _connect(destination_mount) as ftp:
            if not _is_dir(ftp, destination_remote):
                raise HTTPException(status_code=400, detail="Thư mục FTP đích không hợp lệ")
    else:
        if not destination_hash.startswith("l1_"):
            raise HTTPException(status_code=400, detail="Đích cục bộ phải nằm trong thư mục elFinder")
        destination_local = _local_path(destination_hash, local_root)
        if not destination_local.is_dir():
            raise HTTPException(status_code=400, detail="Thư mục đích không hợp lệ")

    for source_hash in sources:
        source_mount = _find_mount(source_hash, owner_id) if _is_ftp_hash(source_hash) else None
        source_remote = source_relative = ""
        source_local: Path | None = None
        if source_mount:
            source_remote, source_relative = _remote_path(source_mount, source_hash)
            if not source_relative:
                raise HTTPException(status_code=400, detail="Không thể sao chép gốc FTP")
            name = posixpath.basename(source_remote)
        else:
            source_local = _local_path(source_hash, local_root)
            if source_local == local_root:
                raise HTTPException(status_code=400, detail="Không thể sao chép gốc elFinder")
            name = source_local.name
        if destination_mount:
            with _connect(destination_mount) as ftp:
                dest_remote = _remote_unused(ftp, destination_remote, name)
            dest_relative = posixpath.join(destination_relative, posixpath.basename(dest_remote)) if destination_relative else posixpath.basename(dest_remote)
            if source_mount and source_mount.volume == destination_mount.volume:
                if dest_remote == source_remote or dest_remote.startswith(source_remote.rstrip("/") + "/"):
                    raise HTTPException(status_code=400, detail="Không thể sao chép thư mục vào chính nó")
                with _connect(destination_mount) as ftp:
                    if cut:
                        ftp.rename(source_remote, dest_remote)
                    else:
                        try:
                            _copy_remote_to_remote(ftp, source_remote, dest_remote, copy_budget)
                        except Exception:
                            _cleanup_remote_copy(ftp, dest_remote)
                            raise
                    added.append(_entry(ftp, destination_mount, dest_remote, dest_relative, posixpath.basename(dest_remote)))
            elif source_mount:
                if cut and source_mount.volume == destination_mount.volume:
                    raise HTTPException(status_code=400, detail="Không thể di chuyển tệp trong cùng ổ FTP theo cách này")
                with _connect(source_mount) as source_ftp, _connect(destination_mount) as destination_ftp:
                    try:
                        _copy_remote_to_remote_between(source_ftp, destination_ftp, source_remote, dest_remote, copy_budget)
                    except Exception:
                        _cleanup_remote_copy(destination_ftp, dest_remote)
                        raise
                    added.append(_entry(destination_ftp, destination_mount, dest_remote, dest_relative, posixpath.basename(dest_remote)))
                    if cut:
                        _remove_remote_tree(source_ftp, source_remote) if _is_dir(source_ftp, source_remote) else source_ftp.delete(source_remote)
            else:
                if source_local is None:
                    raise HTTPException(status_code=400, detail="Không tìm thấy tệp nguồn cục bộ")
                _ensure_local_safe(source_local)
                with _connect(destination_mount) as ftp:
                    try:
                        _copy_local_to_remote_budget(ftp, source_local, dest_remote, copy_budget)
                    except Exception:
                        _cleanup_remote_copy(ftp, dest_remote)
                        raise
                    added.append(_entry(ftp, destination_mount, dest_remote, dest_relative, posixpath.basename(dest_remote)))
                if cut:
                    shutil.rmtree(source_local) if source_local.is_dir() else source_local.unlink()
            if cut:
                removed.append(source_hash)
        else:
            if destination_local is None:
                raise HTTPException(status_code=400, detail="Không tìm thấy thư mục đích cục bộ")
            destination_path = destination_local / name
            if destination_path.exists():
                stem, suffix = destination_path.stem, destination_path.suffix
                for index in range(1, 10000):
                    candidate = destination_local / f"{stem}_{index}{suffix}"
                    if not candidate.exists():
                        destination_path = candidate
                        break
            if source_mount:
                with _connect(source_mount) as ftp:
                    try:
                        _copy_remote_to_local_budget(ftp, source_remote, destination_path, copy_budget)
                    except Exception:
                        _cleanup_local_copy(destination_path)
                        raise
                    if cut:
                        _remove_remote_tree(ftp, source_remote) if _is_dir(ftp, source_remote) else ftp.delete(source_remote)
            else:
                if source_local is None:
                    raise HTTPException(status_code=400, detail="Không tìm thấy tệp nguồn cục bộ")
                _ensure_local_safe(source_local)
                if source_local.is_dir() and destination_path.resolve().is_relative_to(source_local.resolve()):
                    raise HTTPException(status_code=400, detail="Không thể sao chép thư mục vào chính nó")
                if cut:
                    shutil.move(str(source_local), str(destination_path))
                else:
                    try:
                        _copy_local_to_local_budget(source_local, destination_path, copy_budget)
                    except Exception:
                        _cleanup_local_copy(destination_path)
                        raise
            added.append(_local_stat(destination_path, local_root))
            if cut:
                removed.append(source_hash)
    return {"added": added, "removed": removed}


def _copy_remote_to_remote(ftp: ftplib.FTP, source: str, destination: str, budget: dict[str, int] | None = None) -> None:
    budget = budget if budget is not None else {"items": 0, "bytes": 0}
    if _is_dir(ftp, source):
        _validate_name(posixpath.basename(source), is_dir=True)
        _add_copy_budget(budget)
        ftp.mkd(destination)
        for name, _ in _list(ftp, source):
            if not name.startswith("."):
                _copy_remote_to_remote(ftp, posixpath.join(source, name), posixpath.join(destination, name), budget)
    else:
        _validate_name(posixpath.basename(source), is_dir=False)
        content = _retrieve_content(ftp, source, MAX_EXPANDED_BYTES - budget["bytes"])
        _add_copy_budget(budget, len(content))
        ftp.storbinary("STOR " + destination, io.BytesIO(content))


def _copy_remote_to_remote_between(source_ftp: ftplib.FTP, destination_ftp: ftplib.FTP, source: str, destination: str, budget: dict[str, int] | None = None) -> None:
    budget = budget if budget is not None else {"items": 0, "bytes": 0}
    if _is_dir(source_ftp, source):
        _validate_name(posixpath.basename(source), is_dir=True)
        _add_copy_budget(budget)
        destination_ftp.mkd(destination)
        for name, _ in _list(source_ftp, source):
            if not name.startswith("."):
                _copy_remote_to_remote_between(source_ftp, destination_ftp, posixpath.join(source, name), posixpath.join(destination, name), budget)
    else:
        _validate_name(posixpath.basename(source), is_dir=False)
        content = _retrieve_content(source_ftp, source, MAX_EXPANDED_BYTES - budget["bytes"])
        _add_copy_budget(budget, len(content))
        destination_ftp.storbinary("STOR " + destination, io.BytesIO(content))


def _remote_archive_items(ftp: ftplib.FTP, remote: str, arcname: str, budget: dict[str, int], depth: int = 0):
    if depth > 100:
        raise HTTPException(status_code=413, detail="Cây thư mục FTP vượt quá 100 cấp")
    if _is_dir(ftp, remote):
        _validate_name(posixpath.basename(remote), is_dir=True)
        _add_copy_budget(budget)
        yield remote, arcname.rstrip("/") + "/", True
        for name, facts in _list(ftp, remote):
            if name.startswith("."):
                continue
            kind = facts.get("type", "").lower()
            if "slink" in kind or "link" in kind:
                raise HTTPException(status_code=415, detail="Không tạo archive từ symbolic link FTP")
            child_remote = posixpath.join(remote, name)
            child_arcname = posixpath.join(arcname, name)
            yield from _remote_archive_items(ftp, child_remote, child_arcname, budget, depth + 1)
    else:
        _validate_name(posixpath.basename(remote), is_dir=False)
        yield remote, arcname, False


def _safe_archive_member(name: str) -> tuple[str, bool]:
    if not name or "\\" in name or "\x00" in name or ":" in name or name.startswith("/"):
        raise HTTPException(status_code=400, detail="Archive FTP chứa đường dẫn hoặc loại tệp không an toàn")
    is_dir = name.endswith("/")
    trimmed = name.rstrip("/") if is_dir else name
    raw_parts = trimmed.split("/") if trimmed else []
    path = PurePosixPath(name)
    if (
        not raw_parts
        or path.is_absolute()
        or len(raw_parts) > 100
        or any(part in {"", ".", ".."} or part.startswith(".") for part in raw_parts)
        or any(part in {"", ".", ".."} or part.startswith(".") for part in path.parts)
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
    ):
        raise HTTPException(status_code=400, detail="Archive FTP chứa đường dẫn hoặc loại tệp không an toàn")
    for dir_part in (raw_parts if is_dir else raw_parts[:-1]):
        _validate_name(dir_part, is_dir=True)
    if not is_dir:
        _validate_name(raw_parts[-1], is_dir=False)
    return "/".join(raw_parts), is_dir


def _ensure_remote_directory(ftp: ftplib.FTP, path: str, created: set[str]) -> None:
    normalized = posixpath.normpath(path)
    if normalized in {"", ".", "/"} or normalized in created:
        return
    parent = posixpath.dirname(normalized)
    if parent not in {"", ".", "/"}:
        _ensure_remote_directory(ftp, parent, created)
    try:
        ftp.mkd(normalized)
    except ftplib.error_perm as exc:
        if not _is_dir(ftp, normalized):
            raise HTTPException(status_code=409, detail="Không tạo được thư mục giải nén FTP") from exc
    created.add(normalized)


def _ftp_archive(command: str, args: dict[str, Any], owner_id: int) -> dict[str, Any] | None:
    if command == "archive":
        targets = list(dict.fromkeys(_hash_list(args.get("targets", args.get("targets[]")))))
        if not targets:
            raise HTTPException(status_code=400, detail="Chưa chọn tệp FTP để nén")
        if len(targets) > MAX_FILES or any(not _is_ftp_hash(item) for item in targets):
            raise HTTPException(status_code=400, detail="Chỉ nén được tối đa 2.000 mục trên cùng ổ FTP")
        mounts = [_find_mount(item, owner_id) for item in targets]
        if any(mount.volume != mounts[0].volume for mount in mounts):
            raise HTTPException(status_code=400, detail="Archive cần nằm trên cùng một ổ FTP")
        archive_type = str(args.get("type", "application/zip"))
        suffix = {
            "application/zip": ".zip", "application/x-zip-compressed": ".zip",
            "application/x-tar": ".tar", "application/gzip": ".tar.gz", "application/x-gzip": ".tar.gz",
            "application/x-bzip2": ".tar.bz2", "application/x-xz": ".tar.xz",
        }.get(archive_type)
        if not suffix:
            raise HTTPException(status_code=415, detail="Định dạng archive FTP chưa được hỗ trợ")
        mount = mounts[0]
        selected: list[tuple[str, str]] = []
        for item in targets:
            remote, relative = _remote_path(mount, item)
            if not relative:
                raise HTTPException(status_code=400, detail="Không thể nén gốc FTP")
            selected.append((remote, posixpath.basename(remote)))
        common_root = posixpath.commonpath([posixpath.dirname(remote) for remote, _ in selected])
        requested_name = str(args.get("name", "")).strip() or (posixpath.basename(selected[0][0]).split(".")[0] + suffix)
        if not requested_name.lower().endswith(suffix):
            requested_name += suffix
        _validate_name(requested_name, is_dir=False)
        budget: dict[str, int] = {"items": 0, "bytes": 0}
        buffer = io.BytesIO()
        with _connect(mount) as ftp:
            destination = _remote_unused(ftp, posixpath.dirname(selected[0][0]), requested_name)
            if suffix == ".zip":
                with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    for remote, _ in selected:
                        arcname = posixpath.relpath(remote, common_root)
                        for member_remote, member_name, is_dir in _remote_archive_items(ftp, remote, arcname, budget):
                            if is_dir:
                                archive.writestr(member_name, b"")
                            else:
                                content = _retrieve_content(ftp, member_remote, MAX_EXPANDED_BYTES - budget["bytes"])
                                _add_copy_budget(budget, len(content))
                                archive.writestr(member_name, content)
            else:
                mode = {".tar": "w", ".tar.gz": "w:gz", ".tar.bz2": "w:bz2", ".tar.xz": "w:xz"}[suffix]
                with tarfile.open(fileobj=buffer, mode=mode) as archive:
                    for remote, _ in selected:
                        arcname = posixpath.relpath(remote, common_root)
                        for member_remote, member_name, is_dir in _remote_archive_items(ftp, remote, arcname, budget):
                            if is_dir:
                                info = tarfile.TarInfo(member_name)
                                info.type = tarfile.DIRTYPE
                                archive.addfile(info)
                            else:
                                content = _retrieve_content(ftp, member_remote, MAX_EXPANDED_BYTES - budget["bytes"])
                                _add_copy_budget(budget, len(content))
                                info = tarfile.TarInfo(member_name)
                                info.size = len(content)
                                archive.addfile(info, io.BytesIO(content))
            content = buffer.getvalue()
            if len(content) > MAX_EXPANDED_BYTES:
                raise HTTPException(status_code=413, detail="Archive FTP nén vượt giới hạn 100 MB")
            ftp.storbinary("STOR " + destination, io.BytesIO(content))
            relative = posixpath.relpath(destination, mount.root)
            name = posixpath.basename(destination)
            return {"added": [_entry(ftp, mount, destination, relative, name)]}

    if command != "extract":
        return None
    target = str(args.get("target", ""))
    if not _is_ftp_hash(target):
        return None
    mount = _find_mount(target, owner_id)
    archive_path, relative = _remote_path(mount, target)
    name_lower = posixpath.basename(archive_path).lower()
    suffix = next((item for item in (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".txz", ".tar", ".zip", ".gz", ".bz2", ".xz") if name_lower.endswith(item)), "")
    if not suffix:
        raise HTTPException(status_code=415, detail="Định dạng archive FTP chưa được hỗ trợ")
    default_name = posixpath.basename(archive_path)[:-len(suffix)] or "archive"
    requested_name = str(args.get("name", "")).strip() or default_name
    _validate_name(requested_name, is_dir=True)
    parent = posixpath.dirname(archive_path)
    budget: dict[str, int] = {"items": 0, "bytes": 0}
    with _connect(mount) as ftp:
        if _is_dir(ftp, archive_path):
            raise HTTPException(status_code=400, detail="Thư mục FTP không thể giải nén")
        content = _retrieve_content(ftp, archive_path, MAX_EXPANDED_BYTES)
        destination = _remote_unused(ftp, parent, requested_name)
        created: set[str] = set()
        try:
            if suffix == ".zip":
                with zipfile.ZipFile(io.BytesIO(content)) as archive:
                    members = archive.infolist()
                    if len(members) > MAX_FILES or sum(max(0, member.file_size) for member in members) > MAX_EXPANDED_BYTES:
                        raise HTTPException(status_code=413, detail="Archive FTP bung ra vượt giới hạn")
                    seen: set[str] = set()
                    validated_zip: list[tuple[zipfile.ZipInfo, str, bool]] = []
                    for member in members:
                        member_name, is_dir = _safe_archive_member(member.filename)
                        mode = member.external_attr >> 16
                        kind = mode & 0o170000
                        if kind == 0o120000 or (kind not in {0, 0o100000, 0o040000}):
                            raise HTTPException(status_code=400, detail="Archive FTP chứa symbolic link hoặc tệp đặc biệt")
                        if member_name in seen:
                            raise HTTPException(status_code=400, detail="Archive FTP có tên mục bị trùng")
                        seen.add(member_name)
                        validated_zip.append((member, member_name, is_dir or member.is_dir()))
                    ftp.mkd(destination)
                    created.add(destination)
                    for member, member_name, is_dir in validated_zip:
                        budget["items"] += 1
                        if budget["items"] > MAX_FILES:
                            raise HTTPException(status_code=413, detail="Archive FTP có quá nhiều mục")
                        output = posixpath.join(destination, member_name)
                        if is_dir:
                            _ensure_remote_directory(ftp, output, created)
                            continue
                        parent_dir = posixpath.dirname(output)
                        _ensure_remote_directory(ftp, parent_dir, created)
                        remaining = MAX_EXPANDED_BYTES - budget["bytes"]
                        with archive.open(member) as source:
                            file_content = source.read(remaining + 1)
                        if len(file_content) > remaining:
                            raise HTTPException(status_code=413, detail="Archive FTP bung ra vượt 100 MB")
                        _validate_file_content(posixpath.basename(output), file_content)
                        _add_copy_budget(budget, len(file_content))
                        ftp.storbinary("STOR " + output, io.BytesIO(file_content))
            elif suffix in {".tar", ".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".txz"}:
                with tarfile.open(fileobj=io.BytesIO(content), mode="r:*") as archive:
                    members = archive.getmembers()
                    if len(members) > MAX_FILES or sum(max(member.size, 0) for member in members) > MAX_EXPANDED_BYTES:
                        raise HTTPException(status_code=413, detail="Archive FTP bung ra vượt giới hạn")
                    seen = set()
                    validated_tar: list[tuple[tarfile.TarInfo, str, bool]] = []
                    for member in members:
                        if not (member.isdir() or member.isfile()):
                            raise HTTPException(status_code=400, detail="Archive FTP chứa loại tệp không an toàn hoặc tên trùng")
                        member_name, is_dir = _safe_archive_member(member.name + ("/" if member.isdir() and not member.name.endswith("/") else ""))
                        if member_name in seen:
                            raise HTTPException(status_code=400, detail="Archive FTP chứa loại tệp không an toàn hoặc tên trùng")
                        seen.add(member_name)
                        validated_tar.append((member, member_name, is_dir))
                    ftp.mkd(destination)
                    created.add(destination)
                    for member, member_name, is_dir in validated_tar:
                        budget["items"] += 1
                        if budget["items"] > MAX_FILES:
                            raise HTTPException(status_code=413, detail="Archive FTP có quá nhiều mục")
                        output = posixpath.join(destination, member_name)
                        if is_dir:
                            _ensure_remote_directory(ftp, output, created)
                            continue
                        source = archive.extractfile(member)
                        if source is None:
                            continue
                        _ensure_remote_directory(ftp, posixpath.dirname(output), created)
                        remaining = MAX_EXPANDED_BYTES - budget["bytes"]
                        file_content = source.read(remaining + 1)
                        source.close()
                        if len(file_content) > remaining:
                            raise HTTPException(status_code=413, detail="Archive FTP bung ra vượt 100 MB")
                        _validate_file_content(posixpath.basename(output), file_content)
                        _add_copy_budget(budget, len(file_content))
                        ftp.storbinary("STOR " + output, io.BytesIO(file_content))
            else:
                output_name = default_name
                _validate_name(output_name, is_dir=False)
                archive_stream = io.BytesIO(content)
                if suffix == ".gz":
                    opener = gzip.GzipFile(fileobj=archive_stream, mode="rb")
                elif suffix == ".bz2":
                    opener = bz2.BZ2File(archive_stream, mode="rb")
                else:
                    opener = lzma.LZMAFile(archive_stream, mode="rb")
                with opener as source:
                    file_content = source.read(MAX_EXPANDED_BYTES + 1)
                if len(file_content) > MAX_EXPANDED_BYTES:
                    raise HTTPException(status_code=413, detail="Tệp giải nén FTP vượt giới hạn 100 MB")
                _validate_file_content(output_name, file_content)
                ftp.mkd(destination)
                created.add(destination)
                ftp.storbinary("STOR " + posixpath.join(destination, output_name), io.BytesIO(file_content))
            result = _entry(ftp, mount, destination, relative, posixpath.basename(destination))
        except HTTPException:
            if destination in created:
                _cleanup_remote_copy(ftp, destination)
            raise
        except (zipfile.BadZipFile, tarfile.TarError, OSError, EOFError, lzma.LZMAError) as exc:
            if destination in created:
                _cleanup_remote_copy(ftp, destination)
            raise HTTPException(status_code=415, detail="Archive FTP không hợp lệ") from exc
        return {"added": [result]}


def _is_dir(ftp: ftplib.FTP, path: str) -> bool:
    current = ftp.pwd()
    try:
        ftp.cwd(path)
        ftp.cwd(current)
        return True
    except ftplib.Error:
        try:
            ftp.cwd(current)
        except ftplib.Error:
            pass
        return False


def _list(ftp: ftplib.FTP, path: str) -> list[tuple[str, dict[str, str]]]:
    try:
        result: list[tuple[str, dict[str, str]]] = []
        for name, facts in ftp.mlsd(path):
            result.append((name, {str(k).lower(): str(v) for k, v in facts.items()}))
            if len(result) > MAX_FILES:
                raise HTTPException(status_code=413, detail="Thư mục FTP vượt giới hạn 2.000 mục")
        return result
    except HTTPException:
        raise
    except (ftplib.Error, OSError, AttributeError):
        try:
            names = ftp.nlst(path)
        except ftplib.Error as exc:
            raise HTTPException(status_code=502, detail="FTP không liệt kê được thư mục") from exc
        if len(names) > MAX_FILES:
            raise HTTPException(status_code=413, detail="Thư mục FTP vượt giới hạn 2.000 mục")
        result = []
        for raw in names:
            name = posixpath.basename(raw.rstrip("/"))
            if name and name not in {".", ".."}:
                result.append((name, {}))
        return result


def _entry(ftp: ftplib.FTP, mount: FTPMount, remote: str, relative: str, name: str, facts: dict[str, str] | None = None) -> dict[str, Any]:
    facts = facts or {}
    is_dir = facts.get("type", "").lower() == "dir" or (not facts and _is_dir(ftp, remote))
    size = 0
    if not is_dir:
        try:
            size = max(0, int(facts.get("size", "0"))) if "size" in facts else max(0, int(ftp.size(remote) or 0))
        except (ftplib.Error, TypeError, ValueError):
            size = 0
    try:
        modified = facts.get("modify", "")
        timestamp = int(time.mktime(time.strptime(modified[:14], "%Y%m%d%H%M%S"))) if modified else int(time.time())
    except (ValueError, OverflowError):
        timestamp = int(time.time())
    result: dict[str, Any] = {
        "name": name,
        "hash": _relative_hash(mount, relative),
        "mime": "directory" if is_dir else (mimetypes.guess_type(name)[0] or "application/octet-stream"),
        "ts": timestamp,
        "size": 0 if is_dir else size,
        "read": 1,
        "write": 1,
        "locked": 0,
        "dirs": 0,
        "volumeid": mount.volume,
        "url": (mount.api_base_url or "") + "/api/elfinder/ftp-file/" + quote(_relative_hash(mount, relative), safe=""),
    }
    if not is_dir:
        result["tmb"] = "1" if str(result["mime"]).startswith("image/") else None
        result.pop("tmb", None) if result.get("tmb") is None else None
    if relative:
        result["phash"] = _relative_hash(mount, posixpath.dirname(relative))
    if name == mount.alias and not relative:
        result["isroot"] = True
        result["netkey"] = mount.volume
    return result


def _cwd(ftp: ftplib.FTP, mount: FTPMount, remote: str, relative: str, request: Any, tree: bool = False) -> dict[str, Any]:
    entries = []
    for name, facts in _list(ftp, remote):
        if name.startswith(".") or any(ord(char) < 32 for char in name):
            continue
        child_relative = posixpath.join(relative, name) if relative else name
        entries.append(_entry(ftp, mount, posixpath.join(remote, name), child_relative, name, facts))
    entries.sort(key=lambda item: (item["mime"] != "directory", str(item["name"]).casefold()))
    cwd = _entry(ftp, mount, remote, relative, mount.alias if not relative else posixpath.basename(remote))
    cwd["volumeid"] = mount.volume
    response: dict[str, Any] = {
        "api": "2.1", "cwd": cwd, "files": entries,
        "options": {
            "path": "/" if not relative else relative,
            "url": "/api/elfinder/file/", "separator": "/", "disabled": ["editor"],
            "archivers": {"create": ["application/zip", "application/x-tar", "application/gzip", "application/x-bzip2", "application/x-xz"],
                          "extract": ["application/zip", "application/x-tar", "application/gzip", "application/x-bzip2", "application/x-xz"]},
            "uploadMaxSize": "25M", "copyOverwrite": False, "sync": True,
        },
        "uplMaxSize": "25M",
        "netDrivers": ["ftp"],
    }
    if tree:
        response["tree"] = [item for item in entries if item["mime"] == "directory"]
    return response


def _single_remote(mount: FTPMount, value: str, command: str, args: dict[str, Any], form: Any, request: Any, owner_id: int) -> Any:
    if request is not None:
        mount.api_base_url = os.getenv("API_PUBLIC_BASE_URL", "").strip().rstrip("/") or str(request.base_url).rstrip("/")
    remote, relative = _remote_path(mount, value)
    with _connect(mount) as ftp:
        if command in {"open", "reload"}:
            return _cwd(ftp, mount, remote, relative, request, str(args.get("tree", "0")) == "1")
        if command == "tree":
            result = _cwd(ftp, mount, remote, relative, request)
            return {"tree": result["files"]}
        if command == "parents":
            items = [{"hash": _relative_hash(mount, ""), "name": mount.alias, "mime": "directory", "volumeid": mount.volume}]
            parts = relative.split("/") if relative else []
            for index in range(len(parts)):
                subrelative = "/".join(parts[:index + 1])
                subremote = posixpath.normpath(posixpath.join(mount.root, subrelative))
                items.append(_entry(ftp, mount, subremote, subrelative, parts[index]))
            return {"tree": items}
        if command == "ls":
            return {"list": {name: _entry(ftp, mount, posixpath.join(remote, name), posixpath.join(relative, name) if relative else name, name, facts)
                              for name, facts in _list(ftp, remote) if not name.startswith(".")}}
        if command == "info":
            return {"files": [_entry(ftp, mount, remote, relative, posixpath.basename(remote) or mount.alias)]}
        if command == "search":
            needle = str(args.get("q", "")).casefold()
            found: list[dict[str, Any]] = []
            pending = [(remote, relative)]
            visited = 0
            while pending:
                current_remote, current_relative = pending.pop()
                visited += 1
                if visited > MAX_FILES:
                    raise HTTPException(status_code=413, detail="Tìm kiếm FTP vượt giới hạn 2.000 thư mục")
                for name, facts in _list(ftp, current_remote):
                    if name.startswith("."):
                        continue
                    child_relative = posixpath.join(current_relative, name) if current_relative else name
                    child_remote = posixpath.join(current_remote, name)
                    item = _entry(ftp, mount, child_remote, child_relative, name, facts)
                    if needle in name.casefold():
                        found.append(item)
                        if len(found) > MAX_FILES:
                            raise HTTPException(status_code=413, detail="Kết quả tìm kiếm FTP vượt giới hạn 2.000 mục")
                    if item["mime"] == "directory":
                        pending.append((child_remote, child_relative))
            return {"files": found}
        if command == "size":
            count_files = count_dirs = total_size = 0
            pending = [(remote, relative)]
            visited = 0
            while pending:
                current_remote, current_relative = pending.pop()
                visited += 1
                if visited > MAX_FILES:
                    raise HTTPException(status_code=413, detail="Thư mục FTP vượt giới hạn tính dung lượng")
                for name, facts in _list(ftp, current_remote):
                    if name.startswith("."):
                        continue
                    child_remote = posixpath.join(current_remote, name)
                    child_relative = posixpath.join(current_relative, name) if current_relative else name
                    item = _entry(ftp, mount, child_remote, child_relative, name, facts)
                    if item["mime"] == "directory":
                        count_dirs += 1
                        pending.append((child_remote, child_relative))
                    else:
                        count_files += 1
                        total_size += item["size"]
            key = value
            return {"size": total_size, "fileCnt": count_files, "dirCnt": count_dirs,
                    "sizes": {key: {"size": total_size, "fileCnt": count_files, "dirCnt": count_dirs}}}
        if command == "subdirs":
            has_dirs = any(facts.get("type", "").lower() == "dir" for _, facts in _list(ftp, remote))
            return {"subdirs": {value: int(has_dirs)}}
        if command == "dim":
            content = _retrieve_content(ftp, remote, MAX_UPLOAD_BYTES)
            try:
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = 20_000_000
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(io.BytesIO(content)) as image:
                        if getattr(image, "n_frames", 1) > 1:
                            raise HTTPException(status_code=415, detail="Không hỗ trợ ảnh động trong FTP elFinder")
                        return {"dim": f"{int(image.width)}x{int(image.height)}"}
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(status_code=415, detail="Tệp FTP không phải ảnh hợp lệ hoặc vượt giới hạn điểm ảnh") from exc
        if command == "chmod":
            try:
                mode = int(str(args.get("mode", "")), 8)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail="Quyền tệp không hợp lệ") from exc
            if mode & ~0o777 or mode & 0o002:
                raise HTTPException(status_code=403, detail="Không cho phép quyền đặc biệt hoặc ghi công khai")
            if not _is_dir(ftp, remote) and mode & 0o111:
                raise HTTPException(status_code=403, detail="Không cho phép chạy tệp trong FTP")
            try:
                ftp.sendcmd(f"SITE CHMOD {mode:o} {remote}")
            except ftplib.Error as exc:
                raise HTTPException(status_code=501, detail="Máy chủ FTP không hỗ trợ đổi quyền") from exc
            return {"changed": [_entry(ftp, mount, remote, relative, posixpath.basename(remote) or mount.alias)]}
        if command in {"mkdir", "mkfile"}:
            name = str(args.get("name", "")).strip()
            is_dir = command == "mkdir"
            _validate_name(name, is_dir=is_dir)
            destination = _remote_unused(ftp, remote, name)
            if is_dir:
                ftp.mkd(destination)
            else:
                ftp.storbinary("STOR " + destination, io.BytesIO(b""))
            stored_name = posixpath.basename(destination)
            child_relative = posixpath.join(relative, stored_name) if relative else stored_name
            return {"added": [_entry(ftp, mount, destination, child_relative, stored_name)]}
        if command == "rename":
            if not relative:
                raise HTTPException(status_code=400, detail="Không thể đổi tên gốc FTP")
            name = str(args.get("name", "")).strip()
            remote_is_dir = _is_dir(ftp, remote)
            _validate_name(name, is_dir=remote_is_dir)
            if not remote_is_dir and PurePosixPath(name).suffix.lower() != PurePosixPath(remote).suffix.lower():
                existing_bytes = _retrieve_content(ftp, remote, MAX_UPLOAD_BYTES)
                _validate_file_content(name, existing_bytes)
            new_remote = _remote_unused(ftp, posixpath.dirname(remote), name)
            ftp.rename(remote, new_remote)
            new_name = posixpath.basename(new_remote)
            new_relative = posixpath.join(posixpath.dirname(relative), new_name) if relative else new_name
            return {"added": [_entry(ftp, mount, new_remote, new_relative, new_name)], "removed": [value]}
        if command == "put":
            if not relative or _is_dir(ftp, remote):
                raise HTTPException(status_code=400, detail="Không thể ghi thư mục FTP")
            name = posixpath.basename(remote)
            _validate_name(name, is_dir=False)
            raw_content = str(args.get("content", ""))
            if str(args.get("encoding", "")).lower() == "base64":
                try:
                    content = base64.b64decode(raw_content, validate=True)
                except ValueError as exc:
                    raise HTTPException(status_code=400, detail="Nội dung base64 không hợp lệ") from exc
            else:
                content = raw_content.encode("utf-8")
            if len(content) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 25 MB")
            _validate_file_content(name, content)
            ftp.storbinary("STOR " + remote, io.BytesIO(content))
            return {"changed": [_entry(ftp, mount, remote, relative, name)]}
        if command in {"get", "file"}:
            content = _retrieve_content(ftp, remote, MAX_EXPANDED_BYTES)
            filename = posixpath.basename(remote)
            mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            suffix = PurePosixPath(filename).suffix.lower()
            is_inline_safe = (
                mime in INLINE_SAFE_MIMES
                and suffix in ALLOWED_SUFFIXES
                and not any(f".{part}" in DANGEROUS_SUFFIXES for part in filename.lower().split(".")[1:])
                and str(args.get("download", "0")) != "1"
            )
            disposition = "inline" if is_inline_safe else "attachment"
            return Response(
                content,
                media_type=mime,
                headers={
                    "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(filename, safe='')}",
                    "X-Content-Type-Options": "nosniff",
                    "Content-Security-Policy": ELFINDER_FILE_CSP,
                },
            )
        if command in {"rm", "remove"}:
            if _is_dir(ftp, remote):
                _remove_remote_tree(ftp, remote)
            else:
                ftp.delete(remote)
            return {"removed": [value]}
        if command == "duplicate":
            stem, suffix = posixpath.splitext(posixpath.basename(remote))
            destination = _remote_unused(ftp, posixpath.dirname(remote), stem + "_copy" + suffix)
            try:
                _copy_remote_to_remote(ftp, remote, destination)
            except Exception:
                _cleanup_remote_copy(ftp, destination)
                raise
            name = posixpath.basename(destination)
            new_relative = posixpath.join(posixpath.dirname(relative), name) if relative else name
            return {"added": [_entry(ftp, mount, destination, new_relative, name)]}
    raise HTTPException(status_code=400, detail=f"Lệnh FTP elFinder chưa được hỗ trợ: {command}")


def _remove_remote_tree(ftp: ftplib.FTP, path: str) -> None:
    for name, facts in _list(ftp, path):
        if name in {".", ".."}:
            continue
        child = posixpath.join(path, name)
        if facts.get("type", "").lower() == "dir" or _is_dir(ftp, child):
            _remove_remote_tree(ftp, child)
        else:
            ftp.delete(child)
    ftp.rmd(path)


def _validate_upload(filename: str, content: bytes) -> None:
    _validate_name(filename, is_dir=False)
    suffix = PurePosixPath(filename).suffix.lower()
    if not content or not filename or filename.startswith(".") or suffix not in ALLOWED_SUFFIXES or suffix in DANGEROUS_SUFFIXES:
        raise HTTPException(status_code=415, detail="Định dạng tệp không được phép trong elFinder")
    valid = False
    if suffix in {".jpg", ".jpeg"}:
        valid = content.startswith(b"\xff\xd8\xff")
    elif suffix == ".png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif suffix == ".gif":
        valid = content.startswith((b"GIF87a", b"GIF89a"))
    elif suffix == ".bmp":
        valid = content.startswith(b"BM")
    elif suffix == ".ico":
        valid = content.startswith((b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"))
    elif suffix in {".tif", ".tiff"}:
        valid = content.startswith((b"II*\x00", b"MM\x00*"))
    elif suffix == ".pdf":
        valid = content.startswith(b"%PDF-")
    elif suffix in {".doc", ".xls", ".ppt"}:
        valid = content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    elif suffix in {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".zip"}:
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                members = archive.infolist()
                names = {item.filename for item in members}
            expected = {
                ".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml",
                ".odt": "content.xml", ".ods": "content.xml", ".odp": "content.xml",
            }.get(suffix)
            expanded_size = sum(max(0, item.file_size) for item in members)
            valid = len(members) <= MAX_FILES and expanded_size <= MAX_EXPANDED_BYTES and (expected in names if expected else True)
        except (zipfile.BadZipFile, OSError):
            valid = False
    elif suffix in {".gz", ".tgz"}:
        valid = content.startswith(b"\x1f\x8b")
    elif suffix in {".bz2", ".tbz2"}:
        valid = content.startswith(b"BZh")
    elif suffix in {".xz", ".txz"}:
        valid = content.startswith(b"\xfd7zXZ\x00")
    elif suffix == ".tar":
        try:
            with tarfile.open(fileobj=io.BytesIO(content), mode="r:"):
                valid = True
        except (tarfile.TarError, OSError):
            valid = False
    elif suffix == ".rar":
        valid = content.startswith((b"Rar!\x1a\x07\x00", b"Rar!\x1a\x07\x01\x00"))
    elif suffix == ".rtf":
        valid = content.lstrip().startswith(b"{\\rtf")
    elif suffix == ".ps":
        valid = content.startswith(b"%!PS")
    elif suffix in {".mp4", ".mov"}:
        valid = len(content) > 12 and content[4:8] == b"ftyp"
    elif suffix == ".webm":
        valid = content.startswith(b"\x1a\x45\xdf\xa3")
    elif suffix == ".txt":
        try:
            text = content.decode("utf-8")
            valid = "\x00" not in text and "<?" not in text
        except UnicodeDecodeError:
            valid = False
    if not valid:
        raise HTTPException(status_code=415, detail="Nội dung tệp không khớp định dạng")


def _validate_file_content(filename: str, content: bytes) -> None:
    _validate_name(filename, is_dir=False)
    if content == b"" and PurePosixPath(filename).suffix.lower() == ".txt":
        return
    _validate_upload(filename, content)


def mount_ftp(args: dict[str, Any], owner_id: int, request: Any = None) -> dict[str, Any]:
    _cleanup_expired_mounts()
    protocol = str(args.get("protocol", "ftp")).lower()
    if protocol != "ftp":
        raise HTTPException(status_code=415, detail="Chỉ hỗ trợ FTP và FTPS")
    raw_host = str(args.get("host", "")).strip()
    if raw_host.startswith("[") and raw_host.endswith("]"):
        raw_host = raw_host[1:-1]
    host = raw_host.lower().rstrip(".")
    tls = str(args.get("FTPS", args.get("ftps", "0"))).lower() in {"1", "true", "yes", "on"}
    try:
        port = int(args.get("port") or 21)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="Cổng FTP không hợp lệ") from exc
    username, password = str(args.get("user", "")), str(args.get("pass", ""))
    root = str(args.get("path", "/") or "/").strip()
    alias = str(args.get("alias", "FTP " + host)).strip() or "FTP " + host
    if not host or len(host) > 253 or not 1 <= port <= 65535 or any(ord(c) < 33 or ord(c) == 127 for c in host):
        raise HTTPException(status_code=422, detail="Máy chủ FTP hoặc cổng không hợp lệ")
    if len(username) > 255 or len(password) > 1024 or any(ord(char) < 32 for char in username + password):
        raise HTTPException(status_code=422, detail="Thông tin đăng nhập FTP không hợp lệ")
    if len(root) > 1024 or "\r" in root or "\n" in root:
        raise HTTPException(status_code=422, detail="Thư mục FTP không hợp lệ")
    _validate_host(host, port)
    root = posixpath.normpath("/" + root.lstrip("/"))
    volume = "f" + uuid.uuid4().hex[:8] + "_"
    if not tls and os.getenv("SOTA_FTP_ALLOW_INSECURE", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        allowed = {item.strip().lower().rstrip(".").strip("[]") for item in os.getenv("SOTA_FTP_ALLOWED_HOSTS", "").split(",") if item.strip()}
        if host not in allowed:
            raise HTTPException(status_code=403, detail="FTP thường không mã hóa mật khẩu; hãy bật FTPS hoặc cho phép host rõ ràng trong SOTA_FTP_ALLOWED_HOSTS")
    api_base_url = os.getenv("API_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not api_base_url and request is not None:
        api_base_url = str(request.base_url).rstrip("/")
    mount = FTPMount(volume, owner_id, host, port, username, password, root, alias[:100], tls, time.time(), api_base_url)
    with _connect(mount) as ftp:
        entry = _entry(ftp, mount, root, "", mount.alias)
    MOUNTS[volume] = mount
    return {"added": [entry], "api": "2.1"}


def unmount_ftp(value: str, owner_id: int) -> dict[str, Any]:
    mount = _find_mount(value, owner_id)
    MOUNTS.pop(mount.volume, None)
    return {"removed": [value]}


def handle_ftp_command(command: str, args: dict[str, Any], form: Any, request: Any, owner_id: int, local_root: Path) -> Any | None:
    if command == "netmount":
        if str(args.get("protocol", "")).lower() == "netunmount":
            target = str(args.get("user", ""))
            if not _is_ftp_hash(target):
                raise HTTPException(status_code=400, detail="Không tìm thấy ổ FTP cần ngắt")
            return unmount_ftp(target, owner_id)
        return mount_ftp(args, owner_id, request)
    if command == "paste":
        return _paste_ftp(args, owner_id, local_root)
    if command == "archive":
        archive_targets = _hash_list(args.get("targets", args.get("targets[]")))
        if not any(_is_ftp_hash(item) for item in archive_targets):
            return None
        return _ftp_archive(command, args, owner_id)
    if command == "extract" and _is_ftp_hash(str(args.get("target", ""))):
        return _ftp_archive(command, args, owner_id)
    target = str(args.get("target", ""))
    candidates = [target, str(args.get("dst", ""))]
    candidates.extend(args.get("targets", []) if isinstance(args.get("targets"), list) else [str(args.get("targets", ""))])
    ftp_hash = next((item for item in candidates if _is_ftp_hash(str(item))), "")
    if not ftp_hash:
        return None
    mount = _find_mount(ftp_hash, owner_id)
    remote_targets = [item for item in _hash_list(args.get("targets", args.get("targets[]"))) if _is_ftp_hash(item)]
    if command == "info" and remote_targets:
        files = []
        for item in remote_targets:
            item_mount = _find_mount(item, owner_id)
            result = _single_remote(item_mount, item, "info", args, form, request, owner_id)
            files.extend(result.get("files", []))
        return {"files": files}
    if command == "rm" and remote_targets:
        removed = []
        for item in remote_targets:
            item_mount = _find_mount(item, owner_id)
            result = _single_remote(item_mount, item, command, args, form, request, owner_id)
            removed.extend(result.get("removed", []))
        return {"removed": removed}
    if command == "subdirs" and remote_targets:
        subdirs = {}
        for item in remote_targets:
            item_mount = _find_mount(item, owner_id)
            result = _single_remote(item_mount, item, command, args, form, request, owner_id)
            subdirs.update(result.get("subdirs", {}))
        return {"subdirs": subdirs}
    if command == "size" and remote_targets:
        sizes: dict[str, dict[str, int]] = {}
        total_size = total_files = total_dirs = 0
        for item in remote_targets:
            item_mount = _find_mount(item, owner_id)
            result = _single_remote(item_mount, item, command, args, form, request, owner_id)
            sizes.update(result.get("sizes", {}))
            total_size += int(result.get("size", 0))
            total_files += int(result.get("fileCnt", 0))
            total_dirs += int(result.get("dirCnt", 0))
        return {"sizes": sizes, "size": total_size, "fileCnt": total_files, "dirCnt": total_dirs}
    if command in {"open", "reload", "tree", "parents", "ls", "info", "search", "size", "subdirs", "dim", "chmod", "mkdir", "mkfile", "rename", "put", "get", "file", "rm", "remove", "duplicate"}:
        return _single_remote(mount, ftp_hash, command, args, form, request, owner_id)
    raise HTTPException(status_code=400, detail=f"Lệnh FTP elFinder chưa được hỗ trợ: {command}")


def get_ftp_file(file_hash: str, owner_id: int) -> Any:
    if not _is_ftp_hash(file_hash):
        return None
    mount = _find_mount(file_hash, owner_id)
    return _single_remote(mount, file_hash, "get", {"target": file_hash}, None, None, owner_id)


async def handle_ftp_upload(command: str, args: dict[str, Any], form: Any, request: Any, owner_id: int) -> Any | None:
    if command != "upload":
        return None
    target = str(args.get("target", ""))
    if not _is_ftp_hash(target):
        return None
    mount = _find_mount(target, owner_id)
    remote, relative = _remote_path(mount, target)
    uploads = [(key, item) for key, item in (form.multi_items() if form is not None else []) if key in {"upload[]", "upload"} and hasattr(item, "read") and hasattr(item, "filename")]
    if not uploads:
        raise HTTPException(status_code=400, detail="Không có tệp tải lên")

    staged_uploads: list[tuple[str, bytes]] = []
    total_uploaded_bytes = 0
    for _, upload in uploads:
        name = posixpath.basename(upload.filename or "")
        content = await upload.read(MAX_UPLOAD_BYTES + 1)
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Tệp tải lên rỗng hoặc vượt giới hạn 25 MB")
        total_uploaded_bytes += len(content)
        if total_uploaded_bytes > MAX_TOTAL_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Tổng dung lượng các tệp tải lên vượt giới hạn 50 MB")
        staged_uploads.append((name, content))

    def _sync_ftp_store() -> dict[str, Any]:
        for name, content in staged_uploads:
            _validate_upload(name, content)
        added: list[dict[str, Any]] = []
        with _connect(mount) as ftp:
            for name, content in staged_uploads:
                destination = _remote_unused(ftp, remote, name)
                ftp.storbinary("STOR " + destination, io.BytesIO(content))
                stored_name = posixpath.basename(destination)
                child_relative = posixpath.join(relative, stored_name) if relative else stored_name
                added.append(_entry(ftp, mount, destination, child_relative, stored_name))
        return {"added": added}

    return await run_in_threadpool(_sync_ftp_store)
