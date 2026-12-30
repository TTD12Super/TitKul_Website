"""Pure-Python O(1)-RAM video container, codec, duration, and resolution probe.

Validates MP4, MOV (ISO-BMFF), and WebM (EBML/Matroska) directly on disk using
bounded `seek()` / `read()` calls (<= 64 KiB peak memory even on multi-hundred-MB files)
without requiring external `ffprobe` / `ffmpeg` binaries.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import struct
from typing import BinaryIO

from social_security import SocialAPIError


SUPPORTED_ISO_VIDEO_CODECS: dict[bytes, str] = {
    b"avc1": "h264",
    b"avc3": "h264",
    b"hvc1": "hevc",
    b"hev1": "hevc",
    b"mp4v": "mpeg4",
    b"vp09": "vp9",
    b"av01": "av1",
}

SUPPORTED_WEBM_VIDEO_CODECS: dict[str, str] = {
    "V_VP8": "vp8",
    "V_VP9": "vp9",
    "V_AV1": "av1",
}

# Channel-specific limits enforced consistently across FE & BE
ZALO_OA_MAX_VIDEO_BYTES = 50 * 1024 * 1024       # 50 MiB official Zalo OA Article preparevideo limit
FACEBOOK_MAX_VIDEO_BYTES = 500 * 1024 * 1024     # 500 MiB safe server limit for regular Fanpage videos
ZALO_PERSONAL_MAX_VIDEO_BYTES = 200 * 1024 * 1024  # 200 MiB mobile QR preview/download limit
ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES = 500 * 1024 * 1024


@dataclass(frozen=True)
class VideoMetadata:
    container: str          # mp4 | mov | webm
    mime_type: str          # video/mp4 | video/quicktime | video/webm
    video_codec: str        # h264 | hevc | vp8 | vp9 | av1 | mpeg4
    size_bytes: int
    duration_sec: float
    width: int
    height: int

    def to_dict(self) -> dict[str, int | float | str]:
        return {
            "container": self.container,
            "mime_type": self.mime_type,
            "video_codec": self.video_codec,
            "size_bytes": self.size_bytes,
            "duration_sec": round(self.duration_sec, 2),
            "width": self.width,
            "height": self.height,
        }


def _read_exact(fp: BinaryIO, n: int) -> bytes:
    data = fp.read(n)
    return data if len(data) == n else b""


def _iter_iso_boxes(fp: BinaryIO, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        fp.seek(pos)
        hdr = _read_exact(fp, 8)
        if not hdr:
            break
        size32, box_type = struct.unpack(">I4s", hdr)
        hdr_len = 8
        if size32 == 1:
            ext = _read_exact(fp, 8)
            if not ext:
                break
            box_size = struct.unpack(">Q", ext)[0]
            hdr_len = 16
        elif size32 == 0:
            box_size = end - pos
        else:
            box_size = size32
        if box_size < hdr_len or pos + box_size > end:
            break
        yield box_type, pos + hdr_len, pos + box_size
        pos += box_size


def _matrix_swaps_dimensions(matrix_bytes: bytes) -> bool:
    """Detect 90° or 270° rotation in tkhd 3x3 fixed-point transformation matrix."""
    if len(matrix_bytes) < 36:
        return False
    vals = struct.unpack(">9i", matrix_bytes[:36])
    a, b, _u, c, d, _v, _x, _y, _w = vals
    # Standard 90°/270° rotation has a == 0, d == 0 and non-zero b, c.
    return a == 0 and d == 0 and b != 0 and c != 0


def _probe_iso_bmff(fp: BinaryIO, file_size: int, expected_suffix: str) -> VideoMetadata:
    ftyp_brands = b""
    moov_range: tuple[int, int] | None = None

    for box_type, payload_start, box_end in _iter_iso_boxes(fp, 0, file_size):
        if box_type == b"ftyp":
            fp.seek(payload_start)
            ftyp_brands = fp.read(min(64, box_end - payload_start))
        elif box_type == b"moov":
            moov_range = (payload_start, box_end)
        if ftyp_brands and moov_range is not None:
            break

    if not ftyp_brands:
        raise SocialAPIError(422, "invalid_video_container", "Tệp video thiếu header định dạng MP4/MOV (ftyp).")
    if expected_suffix == ".mov" and b"qt  " not in ftyp_brands:
        raise SocialAPIError(422, "invalid_video_container", "Tệp .mov không đúng định dạng QuickTime hợp lệ.")
    if moov_range is None:
        raise SocialAPIError(422, "corrupt_video_metadata", "Tệp video bị hỏng hoặc chưa hoàn tất ghi metadata (thiếu moov atom).")

    mvhd_duration = 0.0
    video_width = 0
    video_height = 0
    video_codec = ""
    video_track_duration = 0.0

    for box_type, p_start, p_end in _iter_iso_boxes(fp, moov_range[0], moov_range[1]):
        if box_type == b"mvhd":
            fp.seek(p_start)
            ver_flags = _read_exact(fp, 4)
            if not ver_flags:
                continue
            version = ver_flags[0]
            if version == 1:
                body = _read_exact(fp, 28)
                if len(body) == 28:
                    _ctime, _mtime, timescale, duration = struct.unpack(">QQIQ", body)
                    if timescale > 0 and duration < (1 << 62):
                        mvhd_duration = duration / float(timescale)
            else:
                body = _read_exact(fp, 16)
                if len(body) == 16:
                    _ctime, _mtime, timescale, duration = struct.unpack(">IIII", body)
                    if timescale > 0 and duration != 0xFFFFFFFF:
                        mvhd_duration = duration / float(timescale)

        elif box_type == b"trak":
            tk_w = 0
            tk_h = 0
            tk_rot_swap = False
            is_video_handler = False
            tk_codec = ""
            tk_dur = 0.0

            for t_type, tp_start, tp_end in _iter_iso_boxes(fp, p_start, p_end):
                if t_type == b"tkhd":
                    fp.seek(tp_start)
                    vf = _read_exact(fp, 4)
                    if not vf:
                        continue
                    ver = vf[0]
                    skip = 32 if ver == 1 else 20
                    fp.seek(tp_start + 4 + skip + 16)  # skip layer/alt/vol/reserved to 36-byte matrix
                    matrix = _read_exact(fp, 36)
                    wh = _read_exact(fp, 8)
                    if len(wh) == 8:
                        w_fixed, h_fixed = struct.unpack(">II", wh)
                        tk_w = int(round(w_fixed / 65536.0))
                        tk_h = int(round(h_fixed / 65536.0))
                        tk_rot_swap = _matrix_swaps_dimensions(matrix)

                elif t_type == b"mdia":
                    mdhd_ts = 0
                    mdhd_dur = 0
                    for m_type, mp_start, mp_end in _iter_iso_boxes(fp, tp_start, tp_end):
                        if m_type == b"mdhd":
                            fp.seek(mp_start)
                            vf = _read_exact(fp, 4)
                            if vf and vf[0] == 1:
                                b28 = _read_exact(fp, 28)
                                if len(b28) == 28:
                                    _, _, mdhd_ts, mdhd_dur = struct.unpack(">QQIQ", b28)
                            elif vf:
                                b16 = _read_exact(fp, 16)
                                if len(b16) == 16:
                                    _, _, mdhd_ts, mdhd_dur = struct.unpack(">IIII", b16)
                            if mdhd_ts > 0 and 0 < mdhd_dur < (1 << 62):
                                tk_dur = mdhd_dur / float(mdhd_ts)
                        elif m_type == b"hdlr":
                            fp.seek(mp_start + 8)
                            handler = _read_exact(fp, 4)
                            if handler == b"vide":
                                is_video_handler = True
                        elif m_type == b"minf":
                            for mi_type, mip_start, mip_end in _iter_iso_boxes(fp, mp_start, mp_end):
                                if mi_type == b"stbl":
                                    for s_type, sp_start, sp_end in _iter_iso_boxes(fp, mip_start, mip_end):
                                        if s_type == b"stsd" and sp_end - sp_start >= 16:
                                            fp.seek(sp_start + 8)
                                            entry_hdr = _read_exact(fp, 8)
                                            if len(entry_hdr) == 8:
                                                entry_size, fourcc = struct.unpack(">I4s", entry_hdr)
                                                tk_codec = SUPPORTED_ISO_VIDEO_CODECS.get(fourcc, fourcc.decode("latin1", errors="replace").strip())
                                                # Fallback width/height from VisualSampleEntry if tkhd was 0
                                                if entry_size >= 40 and sp_start + 8 + 36 <= sp_end:
                                                    fp.seek(sp_start + 8 + 32)
                                                    vwh = _read_exact(fp, 4)
                                                    if len(vwh) == 4:
                                                        vw, vh = struct.unpack(">HH", vwh)
                                                        if tk_w <= 0 and vw > 0:
                                                            tk_w = vw
                                                        if tk_h <= 0 and vh > 0:
                                                            tk_h = vh

            if is_video_handler and not video_codec:
                if tk_rot_swap and tk_w > 0 and tk_h > 0:
                    tk_w, tk_h = tk_h, tk_w
                video_width = tk_w
                video_height = tk_h
                video_codec = tk_codec
                video_track_duration = tk_dur

    if not video_codec:
        raise SocialAPIError(422, "video_track_missing", "Tệp không chứa luồng hình ảnh video hợp lệ (chỉ có âm thanh hoặc dữ liệu hỏng).")
    if video_codec not in SUPPORTED_ISO_VIDEO_CODECS.values():
        raise SocialAPIError(
            422,
            "unsupported_video_codec",
            f"Codec video '{video_codec}' không được các nền tảng mạng xã hội hỗ trợ (hãy dùng H.264/AVC hoặc HEVC).",
        )
    duration = mvhd_duration if mvhd_duration > 0 else video_track_duration
    if not math.isfinite(duration) or duration <= 0:
        raise SocialAPIError(422, "invalid_video_duration", "Không xác định được thời lượng hợp lệ của video.")
    if video_width <= 0 or video_height <= 0 or video_width > 7680 or video_height > 7680:
        raise SocialAPIError(422, "invalid_video_dimensions", "Độ phân giải video không hợp lệ.")

    is_mov = expected_suffix == ".mov"
    return VideoMetadata(
        container="mov" if is_mov else "mp4",
        mime_type="video/quicktime" if is_mov else "video/mp4",
        video_codec=video_codec,
        size_bytes=file_size,
        duration_sec=duration,
        width=video_width,
        height=video_height,
    )


def _read_ebml_vint(fp: BinaryIO, *, mask_length_bit: bool) -> tuple[int, int] | None:
    b0 = fp.read(1)
    if not b0:
        return None
    first = b0[0]
    if first == 0:
        return None
    length = 1
    mask = 0x80
    while length <= 8 and (first & mask) == 0:
        length += 1
        mask >>= 1
    if length > 8:
        return None
    val = (first & (mask - 1)) if mask_length_bit else first
    if length > 1:
        rest = _read_exact(fp, length - 1)
        if len(rest) != length - 1:
            return None
        for byte in rest:
            val = (val << 8) | byte
    return val, length


def _iter_ebml_elements(fp: BinaryIO, start: int, end: int):
    pos = start
    unknown_8 = (1 << 56) - 1
    while pos < end:
        fp.seek(pos)
        eid_res = _read_ebml_vint(fp, mask_length_bit=False)
        if eid_res is None:
            break
        elem_id, id_len = eid_res
        sz_res = _read_ebml_vint(fp, mask_length_bit=True)
        if sz_res is None:
            break
        data_size, sz_len = sz_res
        data_start = pos + id_len + sz_len
        if data_size == unknown_8 or data_start + data_size > end:
            data_end = end
        else:
            data_end = data_start + data_size
        if data_start > end:
            break
        yield elem_id, data_start, data_end
        if data_end <= pos:
            break
        pos = data_end


def _read_ebml_uint(fp: BinaryIO, start: int, end: int) -> int:
    n = end - start
    if n <= 0 or n > 8:
        return 0
    fp.seek(start)
    raw = _read_exact(fp, n)
    val = 0
    for b in raw:
        val = (val << 8) | b
    return val


def _read_ebml_float(fp: BinaryIO, start: int, end: int) -> float:
    n = end - start
    fp.seek(start)
    if n == 4:
        raw = _read_exact(fp, 4)
        return struct.unpack(">f", raw)[0] if len(raw) == 4 else 0.0
    if n == 8:
        raw = _read_exact(fp, 8)
        return struct.unpack(">d", raw)[0] if len(raw) == 8 else 0.0
    return 0.0


def _probe_webm(fp: BinaryIO, file_size: int) -> VideoMetadata:
    doc_type = ""
    segment_range: tuple[int, int] | None = None

    for eid, d_start, d_end in _iter_ebml_elements(fp, 0, file_size):
        if eid == 0x1A45DFA3:  # EBML Header
            for heid, hs, he in _iter_ebml_elements(fp, d_start, d_end):
                if heid == 0x4282 and he - hs <= 32:  # DocType
                    fp.seek(hs)
                    doc_type = fp.read(he - hs).decode("ascii", errors="ignore").strip("\x00 ")
        elif eid == 0x18538067:  # Segment
            segment_range = (d_start, d_end)
            break

    if doc_type != "webm" or segment_range is None:
        raise SocialAPIError(422, "invalid_video_container", "Tệp .webm không đúng cấu trúc EBML/WebM hợp lệ.")

    ts_scale = 1_000_000  # default 1ms in nanoseconds
    raw_duration = 0.0
    width = 0
    height = 0
    codec_id = ""

    # Only inspect metadata elements before the first Cluster (0x1F43B675) to stay O(1) fast!
    scan_limit = min(segment_range[1], segment_range[0] + 8 * 1024 * 1024)
    for seid, ss, se in _iter_ebml_elements(fp, segment_range[0], scan_limit):
        if seid == 0x1549A966:  # Info
            for ieid, is_, ie in _iter_ebml_elements(fp, ss, se):
                if ieid == 0x2AD7B1:
                    parsed_scale = _read_ebml_uint(fp, is_, ie)
                    if parsed_scale > 0:
                        ts_scale = parsed_scale
                elif ieid == 0x4489:
                    raw_duration = _read_ebml_float(fp, is_, ie)
        elif seid == 0x1654AE6B:  # Tracks
            for teid, ts_, te in _iter_ebml_elements(fp, ss, se):
                if teid == 0xAE:  # TrackEntry
                    t_type = 0
                    t_codec = ""
                    t_w = 0
                    t_h = 0
                    for feid, fs, fe in _iter_ebml_elements(fp, ts_, te):
                        if feid == 0x83:
                            t_type = _read_ebml_uint(fp, fs, fe)
                        elif feid == 0x86 and fe - fs <= 64:
                            fp.seek(fs)
                            t_codec = fp.read(fe - fs).decode("ascii", errors="ignore").strip("\x00 ")
                        elif feid == 0xE0:  # Video settings
                            for veid, vs, ve in _iter_ebml_elements(fp, fs, fe):
                                if veid == 0xB0:
                                    t_w = _read_ebml_uint(fp, vs, ve)
                                elif veid == 0xBA:
                                    t_h = _read_ebml_uint(fp, vs, ve)
                    if t_type == 1 and not codec_id:
                        codec_id = t_codec
                        width = t_w
                        height = t_h
        elif seid == 0x1F43B675:  # Cluster -> stop scanning media frames
            break

    mapped_codec = SUPPORTED_WEBM_VIDEO_CODECS.get(codec_id)
    if not mapped_codec:
        raise SocialAPIError(
            422,
            "unsupported_video_codec",
            f"Tệp WebM thiếu luồng video hợp lệ hoặc dùng codec không hỗ trợ ('{codec_id or 'unknown'}').",
        )
    duration_sec = (raw_duration * ts_scale) / 1_000_000_000.0 if raw_duration > 0 else 0.0
    if not math.isfinite(duration_sec) or duration_sec <= 0:
        raise SocialAPIError(422, "invalid_video_duration", "Không đọc được thời lượng hợp lệ từ tệp WebM.")
    if width <= 0 or height <= 0 or width > 7680 or height > 7680:
        raise SocialAPIError(422, "invalid_video_dimensions", "Độ phân giải tệp WebM không hợp lệ.")

    return VideoMetadata(
        container="webm",
        mime_type="video/webm",
        video_codec=mapped_codec,
        size_bytes=file_size,
        duration_sec=duration_sec,
        width=width,
        height=height,
    )


def probe_video_file(path: Path, *, suffix_override: str | None = None) -> VideoMetadata:
    """Inspect a video file on disk with O(1) memory and return validated metadata."""
    try:
        st = path.lstat()
    except OSError as exc:
        raise SocialAPIError(422, "media_file_not_found", "Không tìm thấy tệp video trên máy chủ.") from exc
    if st.st_size <= 0:
        raise SocialAPIError(422, "empty_video_file", "Tệp video rỗng (0 byte).")
    if st.st_size > ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES:
        raise SocialAPIError(
            422,
            "video_too_large",
            f"Dung lượng video vượt giới hạn tối đa {ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES // (1024 * 1024)} MB của hệ thống.",
        )

    suffix = (suffix_override or path.suffix).lower()
    if suffix not in {".mp4", ".mov", ".webm"}:
        raise SocialAPIError(422, "unsupported_video_format", "Chỉ hỗ trợ định dạng video .mp4, .mov hoặc .webm.")

    with path.open("rb") as fp:
        head = fp.read(16)
        if suffix in {".mp4", ".mov"}:
            if len(head) < 12 or head[4:8] != b"ftyp":
                raise SocialAPIError(422, "invalid_video_signature", "Chữ ký nội dung tệp không phải video MP4/MOV thật.")
            return _probe_iso_bmff(fp, int(st.st_size), suffix)
        if not head.startswith(b"\x1a\x45\xdf\xa3"):
            raise SocialAPIError(422, "invalid_video_signature", "Chữ ký nội dung tệp không phải video WebM thật.")
        return _probe_webm(fp, int(st.st_size))


def validate_video_for_platform(meta: VideoMetadata, platform: str) -> None:
    """Enforce per-channel container, codec, size, and duration rules."""
    if platform == "zalo_oa":
        if meta.container != "mp4" or meta.video_codec != "h264":
            raise SocialAPIError(
                422,
                "zalo_oa_video_format_invalid",
                "Zalo OA chỉ chấp nhận video định dạng MP4 (codec H.264/AVC).",
                platform="zalo_oa",
            )
        if meta.size_bytes > ZALO_OA_MAX_VIDEO_BYTES:
            raise SocialAPIError(
                422,
                "zalo_oa_video_too_large",
                "Video gửi lên Zalo OA không được vượt quá 50 MB theo giới hạn Zalo OpenAPI.",
                platform="zalo_oa",
            )
        if meta.duration_sec > 3600:
            raise SocialAPIError(
                422,
                "zalo_oa_video_too_long",
                "Thời lượng video Zalo OA vượt giới hạn cho phép (tối đa 60 phút).",
                platform="zalo_oa",
            )
    elif platform == "facebook_page":
        if meta.container not in {"mp4", "mov"}:
            raise SocialAPIError(
                422,
                "facebook_video_format_invalid",
                "Facebook Fanpage chỉ hỗ trợ đăng video thường định dạng MP4 hoặc MOV (không nhận WebM).",
                platform="facebook_page",
            )
        if meta.size_bytes > FACEBOOK_MAX_VIDEO_BYTES:
            raise SocialAPIError(
                422,
                "facebook_video_too_large",
                f"Video Facebook Fanpage vượt giới hạn cấu hình an toàn ({FACEBOOK_MAX_VIDEO_BYTES // (1024 * 1024)} MB).",
                platform="facebook_page",
            )
        if meta.duration_sec > 4 * 3600:
            raise SocialAPIError(
                422,
                "facebook_video_too_long",
                "Thời lượng video Facebook Fanpage vượt giới hạn 240 phút.",
                platform="facebook_page",
            )
    elif platform == "zalo_personal":
        if meta.size_bytes > ZALO_PERSONAL_MAX_VIDEO_BYTES:
            raise SocialAPIError(
                422,
                "zalo_personal_video_too_large",
                f"Video chia sẻ qua QR Zalo cá nhân tối đa {ZALO_PERSONAL_MAX_VIDEO_BYTES // (1024 * 1024)} MB để điện thoại tải mượt.",
                platform="zalo_personal",
            )
    elif platform == "tiktok":
        if meta.container not in {"mp4", "mov", "webm"}:
            raise SocialAPIError(
                422,
                "tiktok_video_format_invalid",
                "TikTok chỉ hỗ trợ định dạng video MP4, MOV hoặc WebM.",
                platform="tiktok",
            )
        if meta.size_bytes > ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES:
            raise SocialAPIError(
                422,
                "tiktok_video_too_large",
                f"Video TikTok vượt giới hạn tối đa ({ABSOLUTE_MAX_SOCIAL_VIDEO_BYTES // (1024 * 1024)} MB).",
                platform="tiktok",
            )
        if meta.duration_sec > 600:
            raise SocialAPIError(
                422,
                "tiktok_video_too_long",
                "Thời lượng video TikTok vượt giới hạn cho phép (tối đa 10 phút / 600 giây).",
                platform="tiktok",
            )
