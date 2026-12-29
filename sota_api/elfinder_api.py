from __future__ import annotations

import base64
import bz2
import gzip
import hashlib
import io
import lzma
import math
import mimetypes
import os
import re
import shutil
import tarfile
import tempfile
import zipfile
import time
import warnings
from pathlib import Path, PurePosixPath
from typing import Any, Callable
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from elfinder_ftp import get_ftp_file, handle_ftp_command, handle_ftp_upload
from thumb_service import image_process_guard


MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_ARCHIVE_FILES = 2000
MAX_ARCHIVE_EXPANDED_BYTES = 100 * 1024 * 1024
COMPOUND_TAR_SUFFIXES = (".tar.gz", ".tar.bz2", ".tar.xz")
ALLOWED_UPLOAD_SUFFIXES = frozenset({
    ".bmp", ".gif", ".jpg", ".jpeg", ".png", ".ico", ".tif", ".tiff",
    ".txt", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".odt", ".ods", ".odp", ".gz", ".zip", ".rar", ".pdf", ".ps",
    ".rtf", ".mp4", ".webm", ".mov", ".tar", ".tgz", ".bz2", ".tbz2", ".xz", ".txz",
})
DANGEROUS_SUFFIXES = frozenset({
    ".php", ".php3", ".php4", ".php5", ".php7", ".php8", ".phps", ".phtml", ".phtm", ".pht", ".phar",
    ".cgi", ".pl", ".py", ".rb", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".html", ".htm",
    ".shtml", ".shtm", ".xhtml", ".svg", ".svgz", ".asp", ".aspx", ".jsp", ".jspx",
    ".ini", ".user.ini", ".htaccess", ".htpasswd", ".config", ".xml", ".xsl", ".xslt", ".rdf",
})
READ_ONLY_COMMANDS = frozenset({
    "open", "reload", "tree", "parents", "ls", "info",
    "search", "size", "subdirs", "dim", "tmb", "get", "file",
})
INLINE_SAFE_MIMES = frozenset({
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/x-icon",
    "application/pdf", "video/mp4", "video/webm", "video/quicktime",
})
ELFINDER_FILE_CSP = "sandbox; default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'"


def _require_elfinder_enabled() -> None:
    if os.getenv("SOTA_ELFINDER_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        raise HTTPException(status_code=404, detail="Trình quản lý tệp elFinder đang tắt trong cấu hình Sota")


def validate_elfinder_name(name: str, *, is_dir: bool) -> str:
    safe_name = str(name).strip()
    if (
        not safe_name
        or safe_name in {".", ".."}
        or safe_name.startswith(".")
        or safe_name.endswith(".")
        or "/" in safe_name
        or "\\" in safe_name
        or ":" in safe_name
        or Path(safe_name).name != safe_name
        or len(safe_name.encode("utf-8")) > 255
        or any(ord(character) < 32 or ord(character) == 127 for character in safe_name)
    ):
        raise HTTPException(status_code=400, detail="Tên tệp không hợp lệ")
    lower_name = safe_name.lower()
    for part in lower_name.split(".")[1:]:
        if f".{part}" in DANGEROUS_SUFFIXES:
            raise HTTPException(
                status_code=400 if is_dir else 415,
                detail="Định dạng tệp không được phép trong elFinder",
            )
    if not is_dir:
        suffix = Path(safe_name).suffix.lower()
        if suffix not in ALLOWED_UPLOAD_SUFFIXES and not lower_name.endswith(COMPOUND_TAR_SUFFIXES):
            raise HTTPException(status_code=415, detail="Định dạng tệp không được phép trong elFinder")
    return safe_name


def _hash(volume: str, relative: str) -> str:
    raw = relative.replace("\\", "/")
    if raw in {"", "."}:
        raw = "/"
    if not raw.startswith("/"):
        raw = "/" + raw
    token = base64.b64encode(raw.encode("utf-8")).decode("ascii").translate(str.maketrans("+/=", "-_.")).rstrip(".")
    return volume + token


def _unhash(value: str, volume: str) -> str:
    if not value.startswith(volume):
        raise HTTPException(status_code=400, detail="Hash elFinder không hợp lệ")
    token = value[len(volume):].translate(str.maketrans("-_.", "+/="))
    token += "=" * ((4 - len(token) % 4) % 4)
    try:
        decoded = base64.b64decode(token, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Hash elFinder không hợp lệ")
    normalized = PurePosixPath(decoded)
    if normalized.is_absolute():
        parts = normalized.parts[1:]
    else:
        parts = normalized.parts
    if any(part in {"", ".", ".."} for part in parts):
        raise HTTPException(status_code=400, detail="Đường dẫn elFinder không hợp lệ")
    return "/".join(parts)


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def create_elfinder_router(
    user_dependency: Callable[..., Any],
    root_provider: Callable[[], Path],
) -> APIRouter:
    router = APIRouter()

    def roots() -> tuple[Path, Path]:
        root = root_provider()
        if root.is_symlink():
            raise HTTPException(status_code=400, detail="Thư mục elFinder không hợp lệ")
        root = root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        trash = root / ".trash"
        if trash.is_symlink():
            raise HTTPException(status_code=400, detail="Thùng rác elFinder không hợp lệ")
        trash.mkdir(exist_ok=True)
        thumbnails = root / ".tmb"
        if thumbnails.is_symlink():
            raise HTTPException(status_code=400, detail="Thư mục thumbnail elFinder không hợp lệ")
        thumbnails.mkdir(exist_ok=True)
        return root, trash.resolve()

    def resolve_hash(value: str, require_exists: bool = True) -> tuple[Path, str, Path]:
        root, trash = roots()
        volume = "t1_" if value.startswith("t1_") else "l1_"
        base = trash if volume == "t1_" else root
        relative = _unhash(value, volume)
        parts = PurePosixPath(relative).parts
        if any(part.startswith(".") for part in parts):
            raise HTTPException(status_code=403, detail="elFinder không cho phép truy cập mục ẩn")
        candidate = base / relative
        current = base
        for part in parts:
            current = current / part
            if current.is_symlink():
                raise HTTPException(status_code=403, detail="elFinder không cho phép symbolic link")
        if require_exists and not candidate.exists():
            raise HTTPException(status_code=404, detail="Không tìm thấy tệp hoặc thư mục")
        resolved = candidate.resolve(strict=False)
        if not resolved.is_relative_to(base):
            raise HTTPException(status_code=403, detail="Đường dẫn nằm ngoài thư mục elFinder")
        if require_exists and not resolved.exists():
            raise HTTPException(status_code=404, detail="Không tìm thấy tệp hoặc thư mục")
        return resolved, volume, base

    def make_hash(path: Path, volume: str, base: Path) -> str:
        relative = "" if path == base else path.relative_to(base).as_posix()
        return _hash(volume, relative)

    def visible_children(path: Path) -> list[Path]:
        if not path.is_dir():
            return []
        try:
            items = []
            for item in path.iterdir():
                if item.name.startswith(".") or item.is_symlink():
                    continue
                items.append(item)
                if len(items) > MAX_ARCHIVE_FILES:
                    raise HTTPException(status_code=413, detail="Thư mục vượt giới hạn 2.000 mục")
            return sorted(items, key=lambda item: (not item.is_dir(), item.name.casefold()))
        except HTTPException:
            raise
        except OSError:
            return []

    def file_stat(path: Path, volume: str, base: Path, request: Request) -> dict[str, Any]:
        is_dir = path.is_dir()
        info = path.stat()
        result: dict[str, Any] = {
            "name": path.name if path != base else "/",
            "hash": make_hash(path, volume, base),
            "mime": "directory" if is_dir else (mimetypes.guess_type(path.name)[0] or "application/octet-stream"),
            "ts": int(info.st_mtime),
            "size": 0 if is_dir else int(info.st_size),
            "read": 1,
            "write": 1 if os.access(path, os.W_OK) else 0,
            "locked": 0,
            "dirs": int(any(child.is_dir() for child in visible_children(path))) if is_dir else 0,
        }
        if not is_dir and result["mime"].startswith("image/"):
            result["tmb"] = "1"
        parent = path.parent
        if path != base and parent.is_relative_to(base):
            result["phash"] = make_hash(parent, volume, base)
        if not is_dir and volume == "l1_":
            relative_url = quote(path.relative_to(base).as_posix(), safe="/")
            # Keep CKEditor content on the Sota site's public upload path. The API host
            # can be local or separate, while legacy pages serve this directory directly.
            result["url"] = "../../upload/elfinder/" + relative_url
        return result

    def list_files(path: Path, volume: str, base: Path, request: Request) -> list[dict[str, Any]]:
        return [file_stat(child, volume, base, request) for child in visible_children(path)]

    def parse_args(request: Request, form: Any) -> dict[str, Any]:
        args = dict(request.query_params)
        query_targets = request.query_params.getlist("targets[]") or request.query_params.getlist("targets")
        if query_targets:
            args["targets"] = query_targets
        if form is not None:
            for key, value in form.multi_items():
                if key in {"targets[]", "targets"}:
                    current = args.get("targets", [])
                    current = current if isinstance(current, list) else [current]
                    current.append(value)
                    args["targets"] = current
                elif key not in args:
                    args[key] = value
                elif key.endswith("[]"):
                    current = args[key] if isinstance(args[key], list) else [args[key]]
                    current.append(value)
                    args[key] = current
        return args

    def validate_upload(filename: str, content: bytes) -> None:
        validate_elfinder_name(filename, is_dir=False)
        suffix = Path(filename).suffix.lower()
        if not content or suffix not in ALLOWED_UPLOAD_SUFFIXES:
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
                valid = len(members) <= MAX_ARCHIVE_FILES and expanded_size <= MAX_ARCHIVE_EXPANDED_BYTES and (expected in names if expected else True)
            except (zipfile.BadZipFile, OSError):
                valid = False
        elif suffix == ".gz":
            valid = content.startswith(b"\x1f\x8b")
        elif suffix in {".tgz"}:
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
            valid = content.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in content[:4096]
        elif suffix == ".txt":
            try:
                text = content.decode("utf-8")
                valid = "\x00" not in text and "<?" not in text
            except UnicodeDecodeError:
                valid = False
        if not valid:
            raise HTTPException(status_code=415, detail="Nội dung tệp không khớp định dạng")

    def validate_file_content(filename: str, content: bytes) -> None:
        validate_elfinder_name(filename, is_dir=False)
        if content == b"" and Path(filename).suffix.lower() == ".txt":
            return
        validate_upload(filename, content)

    def atomic_write(path: Path, content: bytes, mode: int = 0o640) -> None:
        fd, temporary_name = tempfile.mkstemp(prefix=".elfinder-", dir=path.parent)
        temporary = Path(temporary_name)
        try:
            os.fchmod(fd, mode)
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            temporary.unlink(missing_ok=True)
            raise

    def hash_list(value: Any) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value]
        if isinstance(value, str) and value.startswith("["):
            import json
            try:
                decoded = json.loads(value)
                return [str(item) for item in decoded] if isinstance(decoded, list) else []
            except json.JSONDecodeError:
                return []
        return [part for part in str(value).split(",") if part]

    def path_size(path: Path) -> tuple[int, int, int]:
        if path.is_file():
            size = path.stat().st_size
            if size > MAX_ARCHIVE_EXPANDED_BYTES:
                raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 100 MB")
            return size, 1, 0
        total_bytes, file_count, directory_count = 0, 0, 0
        for current, dirs, files in os.walk(path, followlinks=False):
            current_path = Path(current)
            dirs[:] = [name for name in dirs if not name.startswith(".") and not (current_path / name).is_symlink()]
            directory_count += len(dirs)
            if file_count + directory_count > MAX_ARCHIVE_FILES:
                raise HTTPException(status_code=413, detail="Thư mục vượt giới hạn 2.000 mục")
            for name in files:
                item = current_path / name
                if name.startswith(".") or item.is_symlink():
                    continue
                try:
                    total_bytes += item.stat().st_size
                    file_count += 1
                except OSError:
                    continue
                if file_count + directory_count > MAX_ARCHIVE_FILES or total_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
                    raise HTTPException(status_code=413, detail="Thư mục vượt giới hạn 2.000 mục hoặc 100 MB")
        return total_bytes, file_count, directory_count

    def image_dimensions(path: Path) -> tuple[int, int]:
        try:
            from PIL import Image
            Image.MAX_IMAGE_PIXELS = 20_000_000
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as source:
                    if getattr(source, "n_frames", 1) > 1:
                        raise HTTPException(status_code=415, detail="Không hỗ trợ ảnh động trong elFinder")
                    return int(source.width), int(source.height)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=415, detail="Tệp không phải ảnh hợp lệ hoặc vượt giới hạn điểm ảnh") from exc

    def thumbnail_name(path: Path, file_hash: str) -> str | None:
        mime = mimetypes.guess_type(path.name)[0] or ""
        if not mime.startswith("image/"):
            return None
        root, _ = roots()
        info = path.stat()
        key = hashlib.sha256(f"{file_hash}:{info.st_mtime_ns}:{info.st_size}".encode()).hexdigest() + ".png"
        destination = root / ".tmb" / key
        if destination.exists():
            return key
        try:
            from PIL import Image, ImageOps
            with image_process_guard():
                Image.MAX_IMAGE_PIXELS = 20_000_000
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(path) as source:
                        if getattr(source, "n_frames", 1) > 1:
                            source.seek(0)
                        image = ImageOps.exif_transpose(source).copy()
                has_alpha = "A" in image.getbands()
                image = image.convert("RGBA" if has_alpha else "RGB")
                image.thumbnail((96, 96), Image.Resampling.LANCZOS)
                output = io.BytesIO()
                image.save(output, format="PNG", optimize=True)
                atomic_write(destination, output.getvalue())
            return key
        except Exception:
            destination.unlink(missing_ok=True)
            return None

    def resize_image(path: Path, args: dict[str, Any], request: Request) -> dict[str, Any]:
        with image_process_guard():
            return _resize_image_guarded(path, args, request)

    def _resize_image_guarded(path: Path, args: dict[str, Any], request: Request) -> dict[str, Any]:
        try:
            from PIL import Image, ImageOps
            Image.MAX_IMAGE_PIXELS = 20_000_000
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path) as source:
                    if getattr(source, "n_frames", 1) > 1:
                        raise HTTPException(status_code=415, detail="Không hỗ trợ ảnh động trong elFinder")
                    image = ImageOps.exif_transpose(source).copy()
                    image_format = source.format or path.suffix.lstrip(".").upper()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=415, detail="Tệp không phải ảnh hợp lệ hoặc vượt giới hạn điểm ảnh") from exc
        def _parse_resize_int(raw_val: Any, default: int = 0) -> int:
            if raw_val in (None, ""):
                return default
            if isinstance(raw_val, bool):
                raise HTTPException(status_code=400, detail="Thông số chỉnh sửa ảnh không hợp lệ")
            try:
                fval = float(raw_val)
                if not math.isfinite(fval):
                    raise ValueError("non-finite")
                return int(round(fval))
            except (TypeError, ValueError, OverflowError) as exc:
                raise HTTPException(status_code=400, detail="Thông số chỉnh sửa ảnh không hợp lệ") from exc

        width = _parse_resize_int(args.get("width", 0), 0)
        height = _parse_resize_int(args.get("height", 0), 0)
        x = _parse_resize_int(args.get("x", 0), 0)
        y = _parse_resize_int(args.get("y", 0), 0)
        degree = _parse_resize_int(args.get("degree", 0), 0)
        quality = max(1, min(100, _parse_resize_int(args.get("quality", 85), 85)))
        mode = str(args.get("mode", "resize"))
        if mode != "rotate" and (width < 1 or height < 1 or width > 4096 or height > 4096):
            raise HTTPException(status_code=400, detail="Kích thước ảnh không hợp lệ")
        if mode == "propresize":
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
        elif mode == "crop":
            if x < 0 or y < 0 or x + width > image.width or y + height > image.height:
                raise HTTPException(status_code=400, detail="Vùng cắt ảnh nằm ngoài kích thước ảnh")
            image = image.crop((x, y, x + width, y + height))
        elif mode == "fitsquare":
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
            background = str(args.get("bg", "#ffffff"))
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", background):
                background = "#ffffff"
            fill = tuple(int(background[index:index + 2], 16) for index in (1, 3, 5))
            canvas = Image.new("RGB", (width, height), fill)
            if image.mode in {"RGBA", "LA"}:
                rgba = image.convert("RGBA")
                canvas.paste(rgba, ((width - image.width) // 2, (height - image.height) // 2), rgba)
            else:
                canvas.paste(image.convert("RGB"), ((width - image.width) // 2, (height - image.height) // 2))
            image = canvas
        elif mode == "rotate":
            if degree % 360 == 0:
                raise HTTPException(status_code=400, detail="Góc xoay không hợp lệ")
            background = str(args.get("bg", "#ffffff"))
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", background):
                background = "#ffffff"
            fill = tuple(int(background[index:index + 2], 16) for index in (1, 3, 5))
            if image.mode in {"RGBA", "LA"}:
                image = image.convert("RGBA")
                fill = (*fill, 255)
            elif image.mode not in {"RGB", "L"}:
                image = image.convert("RGB")
            image = image.rotate(-degree, expand=True, fillcolor=fill)
        elif mode == "resize":
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        else:
            raise HTTPException(status_code=400, detail="Chế độ chỉnh ảnh không được hỗ trợ")
        output = io.BytesIO()
        save_options: dict[str, Any] = {}
        if image_format in {"JPEG", "JPG"}:
            if image.mode not in {"RGB", "L"}:
                image = image.convert("RGB")
            image_format = "JPEG"
            save_options = {"quality": quality, "optimize": True}
        elif image_format == "PNG":
            save_options = {"optimize": True}
        elif image_format == "WEBP":
            save_options = {"quality": quality}
        try:
            image.save(output, format=image_format, **save_options)
        except Exception as exc:
            raise HTTPException(status_code=415, detail="Không thể lưu định dạng ảnh này") from exc
        content = output.getvalue()
        validate_upload(path.name, content)
        atomic_write(path, content, path.stat().st_mode & 0o777)
        return file_stat(path, "l1_", roots()[0], request)

    def unused_path(parent: Path, name: str, *, is_dir: bool = False) -> Path:
        safe_name = validate_elfinder_name(name, is_dir=is_dir)
        candidate = parent / safe_name
        if not candidate.exists():
            return candidate
        if is_dir:
            for index in range(1, 10000):
                alternate = parent / f"{safe_name}_{index}"
                if not alternate.exists():
                    return alternate
        else:
            lower_name = safe_name.lower()
            compound = next((ext for ext in COMPOUND_TAR_SUFFIXES if lower_name.endswith(ext)), "")
            if compound and len(safe_name) > len(compound):
                stem, suffix = safe_name[:-len(compound)], safe_name[-len(compound):]
            else:
                stem, suffix = candidate.stem, candidate.suffix
            for index in range(1, 10000):
                alternate = parent / f"{stem}_{index}{suffix}"
                if not alternate.exists():
                    return alternate
        raise HTTPException(status_code=409, detail="Không thể tạo tên tệp duy nhất")

    def trash_unused_path(trash_dir: Path, name: str) -> Path | None:
        safe_name = str(name).strip()
        if (
            not safe_name
            or safe_name in {".", ".."}
            or safe_name.startswith(".")
            or "/" in safe_name
            or "\\" in safe_name
            or ":" in safe_name
            or Path(safe_name).name != safe_name
            or len(safe_name.encode("utf-8")) > 255
            or any(ord(character) < 32 or ord(character) == 127 for character in safe_name)
        ):
            return None
        candidate = trash_dir / safe_name
        if not candidate.exists():
            return candidate
        stem, suffix = candidate.stem, candidate.suffix
        for index in range(1, 10000):
            alternate = trash_dir / f"{stem}_{index}{suffix}"
            if not alternate.exists():
                return alternate
        raise HTTPException(status_code=409, detail="Không thể tạo tên tệp duy nhất")

    def copy_without_links(source: Path, destination: Path, budget: dict[str, int] | None = None, depth: int = 0) -> None:
        if depth > 100:
            raise HTTPException(status_code=413, detail="Cây thư mục vượt quá 100 cấp")
        budget = budget if budget is not None else {"items": 0, "bytes": 0}
        if source.is_symlink():
            raise HTTPException(status_code=403, detail="elFinder không sao chép symbolic link")
        validate_elfinder_name(source.name, is_dir=source.is_dir())
        if source.is_dir():
            budget["items"] += 1
            if budget["items"] > MAX_ARCHIVE_FILES:
                raise HTTPException(status_code=413, detail="Sao chép vượt giới hạn 2.000 mục")
            destination.mkdir(mode=0o755)
            for child in source.iterdir():
                if not child.name.startswith(".") and not child.is_symlink():
                    copy_without_links(child, destination / child.name, budget, depth + 1)
        else:
            budget["items"] += 1
            budget["bytes"] += source.stat().st_size
            if budget["items"] > MAX_ARCHIVE_FILES or budget["bytes"] > MAX_ARCHIVE_EXPANDED_BYTES:
                raise HTTPException(status_code=413, detail="Sao chép vượt giới hạn 2.000 mục hoặc 100 MB")
            shutil.copy2(source, destination)

    def ensure_no_dangerous_files(path: Path) -> None:
        if path.is_symlink():
            raise HTTPException(status_code=403, detail="Thư mục chứa symbolic link")
        validate_elfinder_name(path.name, is_dir=path.is_dir())
        if path.is_dir():
            scanned = 0
            total_bytes = 0
            for current, dirs, files in os.walk(path, followlinks=False):
                current_path = Path(current)
                for dir_name in list(dirs):
                    dir_item = current_path / dir_name
                    if dir_item.is_symlink():
                        raise HTTPException(status_code=403, detail="Thư mục chứa symbolic link")
                    validate_elfinder_name(dir_name, is_dir=True)
                for name in files:
                    item = current_path / name
                    scanned += 1
                    if scanned > MAX_ARCHIVE_FILES:
                        raise HTTPException(status_code=413, detail="Thư mục vượt giới hạn 2.000 mục")
                    if item.is_symlink():
                        raise HTTPException(status_code=403, detail="Thư mục chứa symbolic link")
                    validate_elfinder_name(item.name, is_dir=False)
                    total_bytes += item.stat().st_size
                    if total_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
                        raise HTTPException(status_code=413, detail="Thư mục vượt giới hạn 100 MB")

    def zip_members(archive: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
        members = archive.infolist()
        if len(members) > MAX_ARCHIVE_FILES:
            raise HTTPException(status_code=413, detail="Archive có quá nhiều thành phần")
        expanded = sum(max(0, member.file_size) for member in members)
        if expanded > MAX_ARCHIVE_EXPANDED_BYTES:
            raise HTTPException(status_code=413, detail="Archive bung ra vượt 100 MB")
        for member in members:
            raw_name = member.filename
            is_dir = member.is_dir()
            mode = member.external_attr >> 16
            kind = mode & 0o170000
            if (
                not raw_name
                or raw_name.startswith("/")
                or "\\" in raw_name
                or "\x00" in raw_name
                or ":" in raw_name
                or (not is_dir and raw_name.endswith("/"))
                or kind == 0o120000
                or kind not in {0, 0o100000, 0o040000}
            ):
                raise HTTPException(status_code=400, detail="Archive chứa đường dẫn không an toàn")
            trimmed = raw_name.rstrip("/") if is_dir else raw_name
            raw_parts = trimmed.split("/") if trimmed else []
            member_path = PurePosixPath(raw_name)
            if (
                not raw_parts
                or member_path.is_absolute()
                or len(raw_parts) > 100
                or any(part in {"", ".", ".."} or part.startswith(".") for part in raw_parts)
                or any(part.startswith(".") for part in member_path.parts)
            ):
                raise HTTPException(status_code=400, detail="Archive chứa đường dẫn không an toàn")
            for dir_part in (raw_parts if is_dir else raw_parts[:-1]):
                validate_elfinder_name(dir_part, is_dir=True)
            if not is_dir:
                validate_elfinder_name(raw_parts[-1], is_dir=False)
        return members

    def cwd_response(target: str, request: Request, include_tree: bool) -> dict[str, Any]:
        path, volume, base = resolve_hash(target)
        if not path.is_dir():
            raise HTTPException(status_code=400, detail="Đích elFinder phải là thư mục")
        files = list_files(path, volume, base, request)
        result: dict[str, Any] = {
            "api": "2.1",
            "cwd": file_stat(path, volume, base, request),
            "files": files,
            "options": {
                "path": "/" if path == base else path.relative_to(base).as_posix(),
                "url": str(request.base_url).rstrip("/") + "/api/elfinder/file/",
                "tmbURL": "../../upload/elfinder/.tmb/",
                "separator": "/",
                "disabled": ["editor"],
                "archivers": {
                    "create": ["application/zip", "application/x-tar", "application/gzip", "application/x-bzip2", "application/x-xz"],
                    "extract": ["application/zip", "application/x-tar", "application/gzip", "application/x-bzip2", "application/x-xz"],
                },
                "uploadMaxSize": "25M",
                "copyOverwrite": False,
                "sync": True,
            },
            "uplMaxSize": "25M",
        }
        if include_tree:
            tree: list[dict[str, Any]] = []
            for child in visible_children(base):
                if child.is_dir():
                    tree.append(file_stat(child, volume, base, request))
            result["tree"] = tree
        result["netDrivers"] = ["ftp"]
        return result

    @router.get("/api/elfinder")
    @router.post("/api/elfinder")
    async def connector(request: Request, current_user: Any = Depends(user_dependency)) -> Any:
        _require_elfinder_enabled()
        form = await request.form() if request.method == "POST" else None
        try:
            args = parse_args(request, form)
            command = str(args.get("cmd", "open"))
            if request.method == "GET" and command not in READ_ONLY_COMMANDS:
                raise HTTPException(status_code=405, detail="Thao tác thay đổi tệp elFinder bắt buộc dùng POST")
            target = str(args.get("target", "l1_Lw"))
            ftp_result = await handle_ftp_upload(command, args, form, request, int(current_user["id"]))
            if ftp_result is not None:
                return ftp_result
            if command == "upload":
                destination, volume, base = resolve_hash(str(args.get("target", "l1_Lw")))
                if volume != "l1_" or not destination.is_dir():
                    raise HTTPException(status_code=400, detail="Thư mục upload không hợp lệ")
                uploaded = [value for key, value in (form.multi_items() if form is not None else []) if key in {"upload[]", "upload"}]
                staged_files: list[tuple[str, bytes]] = []
                for upload in uploaded:
                    if not hasattr(upload, "read") or not hasattr(upload, "filename"):
                        continue
                    raw_filename = (upload.filename or "").replace("\\", "/")
                    filename = Path(raw_filename).name
                    validate_elfinder_name(filename, is_dir=False)
                    content = await upload.read(MAX_UPLOAD_BYTES + 1)
                    if not content or len(content) > MAX_UPLOAD_BYTES:
                        raise HTTPException(status_code=413, detail="Tệp tải lên rỗng hoặc vượt giới hạn 25 MB")
                    staged_files.append((filename, content))
                if not staged_files:
                    raise HTTPException(status_code=400, detail="Không có tệp tải lên")

                def _save_elfinder_uploads() -> dict[str, Any]:
                    added: list[dict[str, Any]] = []
                    for fname, fbytes in staged_files:
                        validate_upload(fname, fbytes)
                        dest = unused_path(destination, fname, is_dir=False)
                        atomic_write(dest, fbytes)
                        added.append(file_stat(dest, volume, base, request))
                    return {"added": added}

                return await run_in_threadpool(_save_elfinder_uploads)

            return await run_in_threadpool(_execute_sync_elfinder_command, command, target, args, form, request, int(current_user["id"]))
        finally:
            if form is not None:
                await form.close()

    def _execute_sync_elfinder_command(command: str, target: str, args: dict[str, Any], form: Any, request: Request, user_id: int) -> Any:
        ftp_result = handle_ftp_command(command, args, form, request, user_id, roots()[0])
        if ftp_result is not None:
            return ftp_result
        if command in {"open", "reload"}:
            if args.get("init") == "1":
                target = "l1_Lw"
            response = cwd_response(target, request, args.get("tree") == "1")
            if target == "l1_Lw":
                response["cwd"]["volumeid"] = "l1_"
                response["options"]["trashHash"] = "t1_Lw"
                response["files"].append({
                    "name": "Thùng rác",
                    "hash": "t1_Lw",
                    "mime": "directory",
                    "ts": int(time.time()),
                    "size": 0,
                    "read": 1,
                    "write": 1,
                    "locked": 0,
                    "dirs": 0,
                    "volumeid": "t1_",
                    "isroot": True,
                })
            return JSONResponse(response)
        if command == "tree":
            root, trash = roots()
            start = str(args.get("target", "l1_Lw"))
            path, volume, base = resolve_hash(start)
            return {"tree": [file_stat(item, volume, base, request) for item in visible_children(path) if item.is_dir()]}
        if command == "parents":
            path, volume, base = resolve_hash(target)
            chain: list[dict[str, Any]] = []
            current = path
            while current != base:
                chain.insert(0, file_stat(current, volume, base, request))
                current = current.parent
            chain.insert(0, file_stat(base, volume, base, request))
            return {"tree": chain}
        if command == "ls":
            path, volume, base = resolve_hash(target)
            return {"list": {item.name: file_stat(item, volume, base, request) for item in visible_children(path)}}
        if command == "info":
            files = [file_stat(*resolve_hash(item), request) for item in hash_list(args.get("targets", args.get("targets[]", target)))]
            return {"files": files}
        if command == "search":
            path, volume, base = resolve_hash(str(args.get("target", "l1_Lw")))
            needle = str(args.get("q", "")).casefold()
            found: list[dict[str, Any]] = []
            if needle:
                visited = 0
                visited_items = 0
                for current, dirs, names in os.walk(path, followlinks=False):
                    visited += 1
                    if visited > MAX_ARCHIVE_FILES:
                        raise HTTPException(status_code=413, detail="Tìm kiếm vượt giới hạn 2.000 thư mục")
                    dirs[:] = [name for name in dirs if not name.startswith(".") and not (Path(current) / name).is_symlink()]
                    visited_items += len(dirs) + len(names)
                    if visited_items > MAX_ARCHIVE_FILES:
                        raise HTTPException(status_code=413, detail="Tìm kiếm vượt giới hạn 2.000 mục")
                    for name in names:
                        item = Path(current) / name
                        if not name.startswith(".") and not item.is_symlink() and needle in name.casefold():
                            found.append(file_stat(item, volume, base, request))
                            if len(found) > MAX_ARCHIVE_FILES:
                                raise HTTPException(status_code=413, detail="Kết quả tìm kiếm vượt giới hạn 2.000 mục")
            return {"files": found}
        if command == "size":
            sizes: dict[str, dict[str, int]] = {}
            total_size, total_files, total_dirs = 0, 0, 0
            for item_hash in hash_list(args.get("targets", target)):
                path, _, _ = resolve_hash(item_hash)
                size, file_count, directory_count = path_size(path)
                sizes[item_hash] = {"size": size, "fileCnt": file_count, "dirCnt": directory_count}
                total_size += size
                total_files += file_count
                total_dirs += directory_count
            return {"size": total_size, "fileCnt": total_files, "dirCnt": total_dirs, "sizes": sizes}
        if command == "subdirs":
            result: dict[str, int] = {}
            for item_hash in hash_list(args.get("targets", target)):
                path, _, _ = resolve_hash(item_hash)
                result[item_hash] = int(path.is_dir() and any(child.is_dir() for child in visible_children(path)))
            return {"subdirs": result}
        if command == "dim":
            path, _, _ = resolve_hash(target)
            if path.is_dir():
                return {}
            width, height = image_dimensions(path)
            return {"dim": f"{width}x{height}"}
        if command == "tmb":
            images: dict[str, str] = {}
            for item_hash in hash_list(args.get("targets", target)):
                path, volume, _ = resolve_hash(item_hash)
                if volume not in {"l1_", "t1_"} or path.is_dir():
                    continue
                name = thumbnail_name(path, item_hash)
                if name:
                    images[item_hash] = name
            return {"images": images}
        if command == "resize":
            path, volume, _ = resolve_hash(target)
            if volume != "l1_" or path.is_dir():
                raise HTTPException(status_code=400, detail="Không thể chỉnh kích thước mục này")
            return {"changed": [resize_image(path, args, request)]}
        if command == "chmod":
            try:
                mode = int(str(args.get("mode", "")), 8)
            except ValueError:
                raise HTTPException(status_code=400, detail="Quyền tệp không hợp lệ")
            if mode & ~0o777:
                raise HTTPException(status_code=400, detail="Không cho phép quyền đặc biệt")
            changed: list[dict[str, Any]] = []
            for item_hash in hash_list(args.get("targets", target)):
                path, volume, base = resolve_hash(item_hash)
                if volume != "l1_" or path == base or (path.is_file() and mode & 0o111):
                    raise HTTPException(status_code=403, detail="Quyền tệp không được phép")
                if mode & 0o002:
                    raise HTTPException(status_code=403, detail="Không cho phép quyền ghi công khai")
                os.chmod(path, mode)
                changed.append(file_stat(path, volume, base, request))
            return {"changed": changed}
        if command in {"mkdir", "mkfile"}:
            parent, volume, base = resolve_hash(target)
            if volume != "l1_" or not parent.is_dir():
                raise HTTPException(status_code=400, detail="Không thể tạo tệp tại vị trí này")
            name = str(args.get("name", "")).strip()
            is_dir = command == "mkdir"
            dest = unused_path(parent, name, is_dir=is_dir)
            if is_dir:
                dest.mkdir(mode=0o755)
            else:
                dest.touch(mode=0o644, exist_ok=False)
            return {"added": [file_stat(dest, volume, base, request)]}
        if command == "rename":
            path, volume, base = resolve_hash(target)
            if volume != "l1_" or path == base:
                raise HTTPException(status_code=400, detail="Không thể đổi tên mục này")
            name = str(args.get("name", "")).strip()
            is_dir = path.is_dir()
            dest = unused_path(path.parent, name, is_dir=is_dir)
            if not is_dir and dest.suffix.lower() != path.suffix.lower():
                if path.stat().st_size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 25 MB để đổi định dạng")
                validate_file_content(dest.name, path.read_bytes())
            path.rename(dest)
            return {"added": [file_stat(dest, volume, base, request)], "removed": [target]}
        if command == "put":
            path, volume, base = resolve_hash(target)
            if volume != "l1_" or path.is_dir():
                raise HTTPException(status_code=400, detail="Không thể ghi tệp này")
            validate_elfinder_name(path.name, is_dir=False)
            raw_content = str(args.get("content", ""))
            if str(args.get("encoding", "")).lower() == "base64":
                try:
                    content_bytes = base64.b64decode(raw_content, validate=True)
                except ValueError:
                    raise HTTPException(status_code=400, detail="Nội dung base64 không hợp lệ")
            else:
                content_bytes = raw_content.encode("utf-8")
            if len(content_bytes) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="Tệp vượt giới hạn 25 MB")
            validate_file_content(path.name, content_bytes)
            atomic_write(path, content_bytes, path.stat().st_mode & 0o777)
            return {"changed": [file_stat(path, volume, base, request)]}
        if command in {"rm", "remove"}:
            removed: list[str] = []
            root, trash = roots()
            for item_hash in hash_list(args.get("targets", args.get("targets[]", target))):
                path, volume, base = resolve_hash(item_hash)
                if path == base:
                    raise HTTPException(status_code=400, detail="Không thể xóa gốc elFinder")
                if volume == "t1_":
                    _remove_path(path)
                else:
                    dest = trash_unused_path(trash, path.name)
                    if dest is None:
                        _remove_path(path)
                    else:
                        path.rename(dest)
                removed.append(item_hash)
            return {"removed": removed}
        if command == "paste":
            destination_hash = str(args.get("dst", args.get("target", "l1_Lw")))
            destination, destination_volume, destination_base = resolve_hash(destination_hash)
            if not destination.is_dir():
                raise HTTPException(status_code=400, detail="Thư mục đích không hợp lệ")
            cut = str(args.get("cut", "0")) == "1"
            added: list[dict[str, Any]] = []
            removed: list[str] = []
            source_hashes = hash_list(args.get("targets", args.get("targets[]")))
            if len(source_hashes) > MAX_ARCHIVE_FILES:
                raise HTTPException(status_code=413, detail="Chỉ xử lý tối đa 2.000 mục mỗi lần")
            copy_budget: dict[str, int] = {"items": 0, "bytes": 0}
            for item_hash in source_hashes:
                source, source_volume, source_base = resolve_hash(item_hash)
                if source == source_base or source == destination or destination.is_relative_to(source):
                    raise HTTPException(status_code=400, detail="Không thể sao chép hoặc di chuyển vào chính mục đó")
                if cut and source_volume == "t1_" and destination_volume == "t1_":
                    raise HTTPException(status_code=400, detail="Không thể di chuyển mục trong thùng rác")
                if destination_volume == "l1_":
                    ensure_no_dangerous_files(source)
                dest = unused_path(destination, source.name, is_dir=source.is_dir())
                if cut:
                    shutil.move(str(source), str(dest))
                    removed.append(item_hash)
                else:
                    try:
                        copy_without_links(source, dest, copy_budget)
                    except Exception:
                        _remove_path(dest)
                        raise
                added.append(file_stat(dest, destination_volume, destination_base, request))
            return {"added": added, "removed": removed}
        if command in {"get", "file"}:
            path, volume, _ = resolve_hash(target)
            if path.is_dir():
                raise HTTPException(status_code=404, detail="Không tìm thấy tệp")
            return FileResponse(
                path,
                filename=path.name,
                headers={
                    "X-Content-Type-Options": "nosniff",
                    "Content-Security-Policy": ELFINDER_FILE_CSP,
                },
            )
        if command == "duplicate":
            path, volume, base = resolve_hash(target)
            if volume != "l1_" or path == base:
                raise HTTPException(status_code=400, detail="Không thể nhân bản thư mục gốc hoặc mục trong thùng rác")
            is_dir = path.is_dir()
            if is_dir:
                copy_name = f"{path.name}_copy"
            else:
                lower_name = path.name.lower()
                compound = next((ext for ext in COMPOUND_TAR_SUFFIXES if lower_name.endswith(ext)), "")
                if compound and len(path.name) > len(compound):
                    copy_name = f"{path.name[:-len(compound)]}_copy{path.name[-len(compound):]}"
                else:
                    copy_name = f"{path.stem}_copy{path.suffix}"
            dest = unused_path(path.parent, copy_name, is_dir=is_dir)
            try:
                copy_without_links(path, dest)
            except Exception:
                _remove_path(dest)
                raise
            return {"added": [file_stat(dest, volume, base, request)]}
        if command == "archive":
            items = hash_list(args.get("targets"))
            if not items:
                raise HTTPException(status_code=400, detail="Chưa chọn tệp để nén")
            if len(items) > MAX_ARCHIVE_FILES:
                raise HTTPException(status_code=413, detail="Chỉ nén tối đa 2.000 mục mỗi lần")
            archive_type = str(args.get("type", "application/zip"))
            archive_suffix = {
                "application/zip": ".zip", "application/x-zip-compressed": ".zip",
                "application/x-tar": ".tar", "application/gzip": ".tar.gz",
                "application/x-gzip": ".tar.gz", "application/x-bzip2": ".tar.bz2",
                "application/x-xz": ".tar.xz",
            }.get(archive_type)
            if not archive_suffix:
                raise HTTPException(status_code=415, detail="Định dạng archive tạo mới chưa được hỗ trợ")
            sources = [resolve_hash(item) for item in items]
            volume = sources[0][1]
            if volume != "l1_" or any(source[1] != volume for source in sources):
                raise HTTPException(status_code=400, detail="Không thể nén tệp trong thùng rác")
            for source, _, _ in sources:
                ensure_no_dangerous_files(source)
            parent, base = sources[0][0].parent, sources[0][2]
            common_root = Path(os.path.commonpath([str(source.parent) for source, _, _ in sources]))
            archive_name = str(args.get("name", "")).strip() or (sources[0][0].stem + archive_suffix)
            if not archive_name.lower().endswith(archive_suffix):
                archive_name += archive_suffix
            destination = unused_path(parent, archive_name, is_dir=False)

            def archive_items(source: Path):
                if source.is_file():
                    yield source
                    return
                yield source
                for current, dirs, files in os.walk(source, followlinks=False):
                    current_path = Path(current)
                    dirs[:] = [name for name in dirs if not name.startswith(".") and not (current_path / name).is_symlink()]
                    yield from (current_path / name for name in dirs)
                    yield from (current_path / name for name in files if not name.startswith("."))

            with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) if archive_suffix == ".zip" else tarfile.open(destination, "w" + {".tar.gz": ":gz", ".tar.bz2": ":bz2", ".tar.xz": ":xz"}.get(archive_suffix, "")) as output:
                file_count = 0
                total_size = 0
                for source, _, _ in sources:
                    for item in archive_items(source):
                        if item.is_symlink() or item.suffix.lower() in DANGEROUS_SUFFIXES:
                            continue
                        file_count += 1
                        total_size += item.stat().st_size if item.is_file() else 0
                        if file_count > MAX_ARCHIVE_FILES or total_size > MAX_ARCHIVE_EXPANDED_BYTES:
                            destination.unlink(missing_ok=True)
                            raise HTTPException(status_code=413, detail="Archive vượt giới hạn dung lượng hoặc số tệp")
                        arcname = item.relative_to(common_root).as_posix()
                        if archive_suffix == ".zip":
                            output.write(item, arcname)
                        else:
                            output.add(item, arcname=arcname, recursive=False)
            return {"added": [file_stat(destination, volume, base, request)]}
        if command == "extract":
            archive_path, volume, base = resolve_hash(target)
            if volume != "l1_" or archive_path.is_dir():
                raise HTTPException(status_code=415, detail="Chỉ hỗ trợ giải nén archive trong thư mục chính")
            suffix = archive_path.suffix.lower()
            is_zip = suffix == ".zip"
            tar_suffixes = {".tar", ".tgz", ".tbz2", ".txz"}
            is_tar = suffix in tar_suffixes or archive_path.name.lower().endswith(COMPOUND_TAR_SUFFIXES)
            compressed_only = suffix in {".gz", ".bz2", ".xz"} and not archive_path.name.lower().endswith(COMPOUND_TAR_SUFFIXES)
            if not (is_zip or is_tar or compressed_only):
                raise HTTPException(status_code=415, detail="Định dạng archive chưa được hỗ trợ")
            destination_name = str(args.get("name", "")).strip()
            if compressed_only:
                destination_name = destination_name or archive_path.stem
                destination = unused_path(archive_path.parent, destination_name, is_dir=False)
            else:
                default_name = archive_path.name
                for archive_suffix in (".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".tbz2", ".txz", ".tar", ".zip"):
                    if default_name.lower().endswith(archive_suffix):
                        default_name = default_name[:-len(archive_suffix)]
                        break
                destination = unused_path(archive_path.parent, destination_name or default_name, is_dir=True)
            try:
                if is_zip:
                    with zipfile.ZipFile(archive_path) as archive:
                        members = zip_members(archive)
                        destination.mkdir(mode=0o755)
                        written_bytes = 0
                        for member in members:
                            if member.is_dir():
                                (destination / member.filename.rstrip("/")).mkdir(parents=True, exist_ok=True)
                            else:
                                output_path = destination / member.filename
                                output_path.parent.mkdir(parents=True, exist_ok=True)
                                chunks: list[bytes] = []
                                with archive.open(member) as source:
                                    while chunk := source.read(1024 * 1024):
                                        written_bytes += len(chunk)
                                        if written_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
                                            raise HTTPException(status_code=413, detail="Archive bung ra vượt 100 MB")
                                        chunks.append(chunk)
                                file_bytes = b"".join(chunks)
                                validate_file_content(output_path.name, file_bytes)
                                atomic_write(output_path, file_bytes, 0o644)
                elif is_tar:
                    with tarfile.open(archive_path, "r:*") as archive:
                        members = archive.getmembers()
                        if len(members) > MAX_ARCHIVE_FILES or sum(max(member.size, 0) for member in members) > MAX_ARCHIVE_EXPANDED_BYTES:
                            raise HTTPException(status_code=413, detail="Archive bung ra vượt giới hạn")
                        safe_members: list[tuple[tarfile.TarInfo, tuple[str, ...]]] = []
                        for member in members:
                            raw_name = member.name
                            is_dir = member.isdir()
                            if (
                                not raw_name
                                or raw_name.startswith("/")
                                or "\\" in raw_name
                                or "\x00" in raw_name
                                or ":" in raw_name
                                or not (member.isfile() or is_dir)
                                or (not is_dir and raw_name.endswith("/"))
                            ):
                                raise HTTPException(status_code=400, detail="Archive chứa đường dẫn hoặc loại tệp không an toàn")
                            trimmed = raw_name.rstrip("/") if is_dir else raw_name
                            raw_parts = trimmed.split("/") if trimmed else []
                            member_path = PurePosixPath(raw_name)
                            if (
                                not raw_parts
                                or member_path.is_absolute()
                                or len(raw_parts) > 100
                                or any(part in {"", ".", ".."} or part.startswith(".") for part in raw_parts)
                                or any(part.startswith(".") for part in member_path.parts)
                            ):
                                raise HTTPException(status_code=400, detail="Archive chứa đường dẫn hoặc loại tệp không an toàn")
                            for dir_part in (raw_parts if is_dir else raw_parts[:-1]):
                                validate_elfinder_name(dir_part, is_dir=True)
                            if not is_dir:
                                validate_elfinder_name(raw_parts[-1], is_dir=False)
                            safe_members.append((member, tuple(raw_parts)))
                        destination.mkdir(mode=0o755)
                        written_bytes = 0
                        for member, parts in safe_members:
                            output_path = destination.joinpath(*parts)
                            if member.isdir():
                                output_path.mkdir(parents=True, exist_ok=True)
                                continue
                            output_path.parent.mkdir(parents=True, exist_ok=True)
                            source = archive.extractfile(member)
                            if source is None:
                                continue
                            chunks = []
                            with source:
                                while chunk := source.read(1024 * 1024):
                                    written_bytes += len(chunk)
                                    if written_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
                                        raise HTTPException(status_code=413, detail="Archive bung ra vượt 100 MB")
                                    chunks.append(chunk)
                            file_bytes = b"".join(chunks)
                            validate_file_content(output_path.name, file_bytes)
                            atomic_write(output_path, file_bytes, 0o644)
                else:
                    opener = gzip.open if suffix == ".gz" else bz2.open if suffix == ".bz2" else lzma.open
                    written_bytes = 0
                    chunks = []
                    with opener(archive_path, "rb") as source:
                        while chunk := source.read(1024 * 1024):
                            written_bytes += len(chunk)
                            if written_bytes > MAX_ARCHIVE_EXPANDED_BYTES:
                                raise HTTPException(status_code=413, detail="Archive bung ra vượt 100 MB")
                            chunks.append(chunk)
                    file_bytes = b"".join(chunks)
                    validate_file_content(destination.name, file_bytes)
                    atomic_write(destination, file_bytes, 0o644)
            except HTTPException:
                _remove_path(destination)
                raise
            except (zipfile.BadZipFile, tarfile.TarError, OSError, EOFError, lzma.LZMAError):
                _remove_path(destination)
                raise HTTPException(status_code=415, detail="Archive nén không hợp lệ")
            except Exception:
                if destination.exists():
                    _remove_path(destination)
                raise
            return {"added": [file_stat(destination, volume, base, request)]}
        raise HTTPException(status_code=400, detail=f"Lệnh elFinder chưa được hỗ trợ: {command}")

    @router.get("/api/elfinder/file/{file_hash}")
    def public_file(file_hash: str, _: Any = Depends(user_dependency)) -> FileResponse:
        _require_elfinder_enabled()
        path, volume, _ = resolve_hash(file_hash)
        if volume != "l1_" or path.is_dir():
            raise HTTPException(status_code=404, detail="Không tìm thấy tệp")
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        suffix = path.suffix.lower()
        is_inline_safe = (
            mime in INLINE_SAFE_MIMES
            and suffix in ALLOWED_UPLOAD_SUFFIXES
            and not any(f".{part}" in DANGEROUS_SUFFIXES for part in path.name.lower().split(".")[1:])
        )
        disposition = "inline" if is_inline_safe else "attachment"
        return FileResponse(
            path,
            media_type=mime,
            headers={
                "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(path.name, safe='')}",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": ELFINDER_FILE_CSP,
            },
        )

    @router.get("/api/elfinder/ftp-file/{file_hash}")
    def ftp_file(file_hash: str, current_user: Any = Depends(user_dependency)) -> Any:
        _require_elfinder_enabled()
        result = get_ftp_file(file_hash, int(current_user["id"]))
        if result is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tệp FTP")
        return result

    return router
