"""Authenticated, resumable local-disk chunked video upload (NO Cloudflare R2).

Streams 6 MiB chunks directly into pre-allocated / part-staged temporary files under
`upload/social/.video_parts/<session_id>/`, verifies SHA-256 + real container/codec/duration/dimensions
via `social_video_probe.probe_video_file` in O(1) RAM, atomically moves the final video into
`upload/social/<filename>`, and cleans up temporary files on cancel, error, or expiry.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import threading
import time
from typing import Any, Iterator

from fastapi import HTTPException
from social_security import SocialAPIError
from social_video_probe import ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES, probe_video_file

PART_SIZE = 6 * 1024 * 1024
MAX_SIZE = ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES  # 500 MiB safe server limit
SESSION_TTL = 2 * 3600
ACTIVE_CONCURRENCY_WINDOW_SEC = 10 * 60
MAX_ACTIVE_SESSIONS_PER_USER = 5
VIDEO_STAGE_SEMAPHORE = threading.BoundedSemaphore(3)
_LOCK = threading.RLock()


@contextmanager
def _database(root: Path) -> Iterator[sqlite3.Connection]:
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / ".video_multipart.sqlite3", timeout=30)
    try:
        db.row_factory = sqlite3.Row
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS sessions ("
                "id TEXT PRIMARY KEY, owner INTEGER NOT NULL, filename TEXT NOT NULL, "
                "size INTEGER NOT NULL, digest TEXT NOT NULL, upload_id TEXT NOT NULL, "
                "parts TEXT NOT NULL, state TEXT NOT NULL, created REAL NOT NULL)"
            )
        with db:
            yield db
    finally:
        db.close()


def _staging_dir(root: Path, session_id: str) -> Path:
    safe_id = "".join(c for c in session_id if c in "0123456789abcdef")
    if not safe_id or safe_id != session_id:
        raise HTTPException(400, "Mã phiên tải video không hợp lệ")
    base = (root / "social" / ".video_parts").resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = (base / safe_id).resolve()
    if not target.is_relative_to(base):
        raise HTTPException(400, "Đường dẫn tạm không hợp lệ")
    return target


def _remove_staging_dir(root: Path, session_id: str) -> None:
    try:
        stage = _staging_dir(root, session_id)
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
    except Exception:
        pass


def _session(db: sqlite3.Connection, session_id: str, owner: int) -> sqlite3.Row:
    row = db.execute("SELECT * FROM sessions WHERE id=? AND owner=?", (session_id, owner)).fetchone()
    if row is None:
        raise HTTPException(404, "Không tìm thấy phiên tải video")
    if time.time() - row["created"] > SESSION_TTL and row["state"] == "uploading":
        raise HTTPException(410, "Phiên tải video đã hết hạn")
    return row


def cleanup_expired(root: Path) -> int:
    """Clean up expired temporary part directories when a new session begins."""
    cleaned = 0
    cutoff = time.time() - SESSION_TTL
    with _LOCK, _database(root) as db:
        rows = db.execute(
            "SELECT id FROM sessions WHERE state='uploading' AND created<?",
            (cutoff,),
        ).fetchall()
        for row in rows:
            _remove_staging_dir(root, str(row["id"]))
            db.execute("UPDATE sessions SET state='expired' WHERE id=?", (row["id"],))
            cleaned += 1
    return cleaned


def start(root: Path, owner: int, suffix: str, size: int, digest: str) -> dict[str, Any]:
    suffix = suffix.lower()
    if (
        suffix not in {".mp4", ".mov", ".webm"}
        or size < 1
        or size > MAX_SIZE
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest.lower())
    ):
        raise HTTPException(
            422,
            f"Định dạng video phải là MP4, MOV hoặc WebM và không vượt quá {MAX_SIZE // (1024 * 1024)} MB.",
        )
    digest = digest.lower()
    cleanup_expired(root)
    with _LOCK, _database(root) as db:
        active = db.execute(
            "SELECT COUNT(*) FROM sessions WHERE owner=? AND state='uploading' AND created>?",
            (owner, time.time() - ACTIVE_CONCURRENCY_WINDOW_SEC),
        ).fetchone()[0]
        if active >= MAX_ACTIVE_SESSIONS_PER_USER:
            raise HTTPException(
                429,
                "Tối đa 5 phiên tải video đồng thời. Hãy hoàn tất hoặc hủy phiên đang chạy.",
            )
        session_id = secrets.token_hex(24)
        filename = secrets.token_hex(16) + suffix
        stage = _staging_dir(root, session_id)
        stage.mkdir(parents=True, exist_ok=True)
        db.execute(
            "INSERT INTO sessions VALUES (?,?,?,?,?,?,?,?,?)",
            (session_id, owner, filename, size, digest, "local", "{}", "uploading", time.time()),
        )
    part_count = (size + PART_SIZE - 1) // PART_SIZE
    return {
        "session_id": session_id,
        "chunk_size": PART_SIZE,
        "part_count": part_count,
        "filename": filename,
        "storage": "local",
    }


def status(root: Path, owner: int, session_id: str) -> dict[str, Any]:
    with _database(root) as db:
        row = _session(db, session_id, owner)
        return {
            "state": row["state"],
            "filename": row["filename"],
            "size": row["size"],
            "storage": "local",
            "uploaded_parts": sorted(int(n) for n in json.loads(row["parts"])),
        }


def put_part(root: Path, owner: int, session_id: str, number: int, content: bytes) -> dict[str, Any]:
    if not VIDEO_STAGE_SEMAPHORE.acquire(timeout=30.0):
        raise HTTPException(503, "Máy chủ đang bận xử lý nhiều luồng tải video, vui lòng thử lại sau giây lát.")
    try:
        with _LOCK:
            with _database(root) as db:
                row = _session(db, session_id, owner)
                if row["state"] != "uploading":
                    raise HTTPException(409, "Phiên tải video không còn hoạt động")
                count = (row["size"] + PART_SIZE - 1) // PART_SIZE
                expected = PART_SIZE if number < count else row["size"] - PART_SIZE * (count - 1)
                if number < 1 or number > count or len(content) != expected:
                    raise HTTPException(422, "Kích thước hoặc số thứ tự phần video không hợp lệ")
                stage = _staging_dir(root, session_id)
                stage.mkdir(parents=True, exist_ok=True)
                part_path = stage / f"part_{number:06d}.bin"
                tmp_part = stage / f".part_{number:06d}.{secrets.token_hex(4)}.tmp"
                try:
                    with open(tmp_part, "xb") as out:
                        out.write(content)
                        out.flush()
                        os.fsync(out.fileno())
                    os.replace(tmp_part, part_path)
                finally:
                    tmp_part.unlink(missing_ok=True)
                etag = hashlib.sha256(content).hexdigest()[:16]
                parts = json.loads(row["parts"])
                parts[str(number)] = etag
                db.execute("UPDATE sessions SET parts=? WHERE id=?", (json.dumps(parts), session_id))
                return {"part_number": number, "uploaded_parts": len(parts), "part_count": count}
    finally:
        VIDEO_STAGE_SEMAPHORE.release()


def finish(root: Path, owner: int, session_id: str) -> dict[str, Any]:
    if not VIDEO_STAGE_SEMAPHORE.acquire(timeout=30.0):
        raise HTTPException(503, "Máy chủ đang bận hoàn tất video khác, vui lòng thử lại sau giây lát.")
    try:
        with _LOCK, _database(root) as db:
            row = _session(db, session_id, owner)
            target_dir = (root / "social").resolve()
            target_dir.mkdir(parents=True, exist_ok=True)
            if (root / "social").is_symlink():
                raise HTTPException(400, "Thư mục lưu trữ không an toàn")
            final_path = target_dir / row["filename"]

            if row["state"] == "completed" and final_path.is_file():
                meta = probe_video_file(final_path)
                return {
                    "bucket": "social",
                    "filename": row["filename"],
                    "size": row["size"],
                    "storage": "local",
                    **meta.to_dict(),
                }
            if row["state"] != "uploading":
                raise HTTPException(409, "Phiên tải video không còn hoạt động")

            parts = json.loads(row["parts"])
            count = (row["size"] + PART_SIZE - 1) // PART_SIZE
            if set(parts) != {str(i) for i in range(1, count + 1)}:
                raise HTTPException(409, "Chưa tải đủ các phần của tệp video")

            stage = _staging_dir(root, session_id)
            temporary = target_dir / f".{row['filename']}.{secrets.token_hex(8)}.tmp"
            sha = hashlib.sha256()
            total = 0
            try:
                with open(temporary, "xb") as output:
                    for idx in range(1, count + 1):
                        part_file = stage / f"part_{idx:06d}.bin"
                        if not part_file.is_file():
                            raise HTTPException(409, f"Thiếu dữ liệu phần video #{idx}")
                        with open(part_file, "rb") as p_in:
                            while True:
                                chunk = p_in.read(1024 * 1024)
                                if not chunk:
                                    break
                                total += len(chunk)
                                if total > row["size"]:
                                    raise ValueError("size_overflow")
                                sha.update(chunk)
                                output.write(chunk)
                    output.flush()
                    os.fsync(output.fileno())

                if total != row["size"] or sha.hexdigest() != row["digest"]:
                    raise HTTPException(422, "Mã kiểm tra toàn vẹn SHA-256 của video không khớp; tệp bị lỗi khi truyền.")

                try:
                    meta = probe_video_file(temporary, suffix_override=Path(row["filename"]).suffix.lower())
                except SocialAPIError as exc:
                    raise HTTPException(exc.status_code, exc.message) from exc

                os.replace(temporary, final_path)
                db.execute("UPDATE sessions SET state='completed' WHERE id=?", (session_id,))
                return {
                    "bucket": "social",
                    "filename": row["filename"],
                    "size": row["size"],
                    "storage": "local",
                    **meta.to_dict(),
                }
            except HTTPException:
                db.execute("UPDATE sessions SET state='failed' WHERE id=?", (session_id,))
                raise
            except Exception as exc:
                db.execute("UPDATE sessions SET state='failed' WHERE id=?", (session_id,))
                raise HTTPException(422, "Tệp video tải lên bị hỏng hoặc không đúng định dạng.") from exc
            finally:
                temporary.unlink(missing_ok=True)
                _remove_staging_dir(root, session_id)
    finally:
        VIDEO_STAGE_SEMAPHORE.release()


def cancel(root: Path, owner: int, session_id: str) -> dict[str, bool]:
    with _LOCK, _database(root) as db:
        row = _session(db, session_id, owner)
        if row["state"] == "completed":
            raise HTTPException(409, "Video đã hoàn tất tải lên")
        _remove_staging_dir(root, session_id)
        if row["state"] != "cancelled":
            db.execute("UPDATE sessions SET state='cancelled' WHERE id=?", (session_id,))
        return {"cancelled": True}
