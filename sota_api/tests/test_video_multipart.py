from __future__ import annotations

import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
import video_multipart as vm


def build_valid_test_mp4(
    *,
    width: int = 1280,
    height: int = 720,
    duration_sec: int = 5,
    codec: bytes = b"avc1",
    brand: bytes = b"isom",
    mdat_size: int = 1024,
    moov_at_end: bool = False,
    rotate_90: bool = False,
) -> bytes:
    def box(btype: bytes, payload: bytes) -> bytes:
        return struct.pack(">I4s", 8 + len(payload), btype) + payload

    ftyp = box(b"ftyp", brand + struct.pack(">I", 512) + brand + b"mp42")
    timescale = 1000
    dur_units = duration_sec * timescale
    mvhd_payload = (
        b"\x00\x00\x00\x00"
        + struct.pack(">IIII", 0, 0, timescale, dur_units)
        + b"\x00\x01\x00\x00"
        + b"\x01\x00"
        + (b"\x00" * 10)
        + (b"\x00" * 36)
        + (b"\x00" * 24)
        + struct.pack(">I", 2)
    )
    mvhd = box(b"mvhd", mvhd_payload)

    if rotate_90:
        matrix = struct.pack(">9i", 0, 65536, 0, -65536, 0, 0, 0, 0, 1073741824)
    else:
        matrix = struct.pack(">9i", 65536, 0, 0, 0, 65536, 0, 0, 0, 1073741824)

    tkhd_payload = (
        b"\x00\x00\x00\x07"
        + struct.pack(">IIIII", 0, 0, 1, 0, dur_units)
        + (b"\x00" * 8)
        + struct.pack(">HHHH", 0, 0, 0, 0)
        + matrix
        + struct.pack(">II", width * 65536, height * 65536)
    )
    tkhd = box(b"tkhd", tkhd_payload)

    mdhd = box(b"mdhd", b"\x00\x00\x00\x00" + struct.pack(">IIII", 0, 0, timescale, dur_units) + b"\x55\xc4\x00\x00")
    hdlr = box(b"hdlr", b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" + b"vide" + (b"\x00" * 12) + b"VideoHandler\x00")
    sample_entry = box(
        codec,
        (b"\x00" * 6)
        + struct.pack(">H", 1)
        + (b"\x00" * 16)
        + struct.pack(">HH", width, height)
        + (b"\x00" * 50),
    )
    stsd = box(b"stsd", b"\x00\x00\x00\x00" + struct.pack(">I", 1) + sample_entry)
    stbl = box(b"stbl", stsd)
    minf = box(b"minf", stbl)
    mdia = box(b"mdia", mdhd + hdlr + minf)
    trak = box(b"trak", tkhd + mdia)
    moov = box(b"moov", mvhd + trak)
    mdat = box(b"mdat", b"\x11" * max(16, mdat_size))

    return (ftyp + mdat + moov) if moov_at_end else (ftyp + moov + mdat)


class VideoMultipartLocalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_resume_complete_owner_isolation_and_zero_r2_dependency(self) -> None:
        data = build_valid_test_mp4(width=1920, height=1080, duration_sec=12, mdat_size=vm.PART_SIZE + 2048, moov_at_end=True)
        with patch("social_media_storage.upload_media_to_r2", side_effect=AssertionError("Video MUST NOT touch R2!")):
            session = vm.start(self.root, 1, ".mp4", len(data), hashlib.sha256(data).hexdigest())
            self.assertEqual(session["storage"], "local")
            sid = session["session_id"]
            with self.assertRaises(HTTPException):
                vm.status(self.root, 2, sid)
            with self.assertRaises(HTTPException):
                vm.finish(self.root, 1, sid)
            vm.put_part(self.root, 1, sid, 1, data[: vm.PART_SIZE])
            self.assertEqual(vm.status(self.root, 1, sid)["uploaded_parts"], [1])
            vm.put_part(self.root, 1, sid, 2, data[vm.PART_SIZE :])
            result = vm.finish(self.root, 1, sid)

            self.assertEqual(result["storage"], "local")
            self.assertEqual(result["width"], 1920)
            self.assertEqual(result["height"], 1080)
            self.assertEqual(result["duration_sec"], 12.0)
            self.assertEqual(result["video_codec"], "h264")
            self.assertEqual((self.root / "social" / result["filename"]).read_bytes(), data)
            # Temporary staging parts directory must be cleaned up after completion!
            self.assertFalse((self.root / "social" / ".video_parts" / sid).exists())
            # Idempotent re-finish returns same metadata
            self.assertEqual(vm.finish(self.root, 1, sid)["filename"], result["filename"])

    def test_wrong_size_cancel_bad_hash_and_fake_video_cleanup(self) -> None:
        valid_data = build_valid_test_mp4(mdat_size=512)
        session = vm.start(self.root, 1, ".mp4", len(valid_data), "0" * 64)
        sid = session["session_id"]
        with self.assertRaises(HTTPException):
            vm.put_part(self.root, 1, sid, 1, valid_data[:-1])
        vm.put_part(self.root, 1, sid, 1, valid_data)
        with self.assertRaises(HTTPException):
            vm.finish(self.root, 1, sid)
        self.assertFalse((self.root / "social" / ".video_parts" / sid).exists())

        # Fake MP4 lacking moov/video track is rejected and leaves 0 orphan files
        fake_mp4 = b"\x00\x00\x00\x18ftypisom" + b"not_a_real_moov_atom" * 10
        s_fake = vm.start(self.root, 1, ".mp4", len(fake_mp4), hashlib.sha256(fake_mp4).hexdigest())
        vm.put_part(self.root, 1, s_fake["session_id"], 1, fake_mp4)
        with self.assertRaises(HTTPException) as ctx:
            vm.finish(self.root, 1, s_fake["session_id"])
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertFalse((self.root / "social" / s_fake["filename"]).exists())
        self.assertFalse((self.root / "social" / ".video_parts" / s_fake["session_id"]).exists())

        # Explicit cancel deletes staged part files immediately
        s_cancel = vm.start(self.root, 1, ".mp4", len(valid_data), hashlib.sha256(valid_data).hexdigest())
        vm.put_part(self.root, 1, s_cancel["session_id"], 1, valid_data)
        self.assertTrue((self.root / "social" / ".video_parts" / s_cancel["session_id"]).exists())
        self.assertTrue(vm.cancel(self.root, 1, s_cancel["session_id"])["cancelled"])
        self.assertFalse((self.root / "social" / ".video_parts" / s_cancel["session_id"]).exists())
        with self.assertRaises(HTTPException):
            vm.put_part(self.root, 1, s_cancel["session_id"], 1, valid_data)
