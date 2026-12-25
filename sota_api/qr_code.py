from __future__ import annotations

import io
from PIL import Image


# ISO/IEC 18004 Table 1, Table 9 & Annex E specifications for Error Correction Level M.
# Format: version -> (total_codewords, total_ec_codewords, remainder_bits, blocks_g1, blocks_g2, alignment_centers)
_VERSION_SPECS_M: dict[int, tuple[int, int, int, int, int, tuple[int, ...]]] = {
    1: (26, 10, 0, 1, 0, ()),
    2: (44, 16, 7, 1, 0, (6, 18)),
    3: (70, 26, 7, 1, 0, (6, 22)),
    4: (100, 36, 7, 2, 0, (6, 26)),
    5: (134, 48, 7, 2, 0, (6, 30)),
    6: (172, 64, 7, 4, 0, (6, 34)),
    7: (196, 72, 0, 4, 0, (6, 22, 38)),
    8: (242, 88, 0, 2, 2, (6, 24, 42)),
    9: (292, 110, 0, 3, 2, (6, 26, 46)),
    10: (346, 130, 0, 4, 1, (6, 28, 50)),
    11: (404, 150, 0, 1, 4, (6, 30, 54)),
    12: (466, 176, 0, 6, 2, (6, 32, 58)),
    13: (532, 198, 0, 8, 1, (6, 34, 62)),
    14: (581, 216, 3, 4, 5, (6, 26, 46, 66)),
    15: (655, 240, 3, 5, 5, (6, 26, 48, 70)),
}

# GF(256) lookup tables using ISO/IEC 18004 primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11D).
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf256() -> None:
    value = 1
    for index in range(255):
        _GF_EXP[index] = value
        _GF_LOG[value] = index
        value <<= 1
        if value & 0x100:
            value ^= 0x11D
    for index in range(255, 512):
        _GF_EXP[index] = _GF_EXP[index - 255]


_init_gf256()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(ec_len: int) -> list[int]:
    poly = [1]
    for index in range(ec_len):
        root = _GF_EXP[index]
        next_poly = [0] * (len(poly) + 1)
        for p_idx, coeff in enumerate(poly):
            next_poly[p_idx] ^= coeff
            next_poly[p_idx + 1] ^= _gf_mul(coeff, root)
        poly = next_poly
    return poly


def _rs_encode_block(data: list[int], ec_len: int) -> list[int]:
    generator = _rs_generator_poly(ec_len)
    remainder = [0] * ec_len
    for byte_val in data:
        factor = byte_val ^ remainder[0]
        remainder = remainder[1:] + [0]
        if factor != 0:
            for idx in range(ec_len):
                remainder[idx] ^= _gf_mul(generator[idx + 1], factor)
    return remainder


def _length_indicator_bits(version: int) -> int:
    return 8 if version <= 9 else 16


def _select_version(payload_len: int) -> int:
    for version in sorted(_VERSION_SPECS_M):
        total_words, ec_words, _, _, _, _ = _VERSION_SPECS_M[version]
        data_words = total_words - ec_words
        header_bits = 4 + _length_indicator_bits(version)
        max_bytes = (data_words * 8 - header_bits) // 8
        if payload_len <= max_bytes:
            return version
    raise ValueError("QR payload vượt quá dung lượng phiên bản hỗ trợ")


def _encode_data_codewords(payload: bytes, version: int) -> list[int]:
    total_words, ec_words, _, _, _, _ = _VERSION_SPECS_M[version]
    data_words = total_words - ec_words
    capacity_bits = data_words * 8
    count_bits = _length_indicator_bits(version)

    bits: list[int] = [0, 1, 0, 0]  # Byte mode indicator (0100)
    for shift in range(count_bits - 1, -1, -1):
        bits.append((len(payload) >> shift) & 1)
    for byte_val in payload:
        for shift in range(7, -1, -1):
            bits.append((byte_val >> shift) & 1)

    terminator = min(4, capacity_bits - len(bits))
    bits.extend([0] * terminator)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords: list[int] = []
    for offset in range(0, len(bits), 8):
        word = 0
        for bit in bits[offset : offset + 8]:
            word = (word << 1) | bit
        codewords.append(word)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(codewords) < data_words:
        codewords.append(pad_bytes[pad_idx & 1])
        pad_idx += 1
    return codewords


def _build_full_bitstream(payload: bytes, version: int) -> list[int]:
    total_words, ec_words, remainder_bits, b1, b2, _ = _VERSION_SPECS_M[version]
    data_words = total_words - ec_words
    total_blocks = b1 + b2
    ec_per_block = ec_words // total_blocks
    g1_data_len = data_words // total_blocks
    g2_data_len = g1_data_len + 1

    raw_data = _encode_data_codewords(payload, version)
    data_blocks: list[list[int]] = []
    ec_blocks: list[list[int]] = []
    cursor = 0
    for _ in range(b1):
        block = raw_data[cursor : cursor + g1_data_len]
        cursor += g1_data_len
        data_blocks.append(block)
        ec_blocks.append(_rs_encode_block(block, ec_per_block))
    for _ in range(b2):
        block = raw_data[cursor : cursor + g2_data_len]
        cursor += g2_data_len
        data_blocks.append(block)
        ec_blocks.append(_rs_encode_block(block, ec_per_block))

    max_data_len = g2_data_len if b2 > 0 else g1_data_len
    interleaved: list[int] = []
    for col in range(max_data_len):
        for block in data_blocks:
            if col < len(block):
                interleaved.append(block[col])
    for col in range(ec_per_block):
        for ec_block in ec_blocks:
            interleaved.append(ec_block[col])

    bitstream: list[int] = []
    for word in interleaved:
        for shift in range(7, -1, -1):
            bitstream.append((word >> shift) & 1)
    bitstream.extend([0] * remainder_bits)
    return bitstream


def _bch_format_info_m(mask: int) -> int:
    # ECC Level M indicator in Format Information is 00.
    data = (0b00 << 3) | (mask & 0b111)
    rem = data << 10
    for bit in range(14, 9, -1):
        if (rem >> bit) & 1:
            rem ^= 0x537 << (bit - 10)
    return ((data << 10) | rem) ^ 0x5412


def _bch_version_info(version: int) -> int:
    rem = version << 12
    for bit in range(17, 11, -1):
        if (rem >> bit) & 1:
            rem ^= 0x1F25 << (bit - 12)
    return (version << 12) | rem


def _init_function_patterns(version: int) -> tuple[list[list[int]], list[list[bool]]]:
    size = 17 + 4 * version
    matrix = [[0] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def set_function_module(row: int, col: int, dark: int) -> None:
        if 0 <= row < size and 0 <= col < size:
            matrix[row][col] = 1 if dark else 0
            reserved[row][col] = True

    def place_finder_with_separator(top: int, left: int) -> None:
        for dy in range(-1, 8):
            for dx in range(-1, 8):
                r, c = top + dy, left + dx
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dy <= 6 and 0 <= dx <= 6:
                    is_dark = (
                        dy in (0, 6)
                        or dx in (0, 6)
                        or (2 <= dy <= 4 and 2 <= dx <= 4)
                    )
                    set_function_module(r, c, 1 if is_dark else 0)
                else:
                    set_function_module(r, c, 0)

    place_finder_with_separator(0, 0)
    place_finder_with_separator(0, size - 7)
    place_finder_with_separator(size - 7, 0)

    # Timing patterns on row 6 and col 6
    for idx in range(8, size - 8):
        dark = 1 if (idx % 2 == 0) else 0
        set_function_module(6, idx, dark)
        set_function_module(idx, 6, dark)

    # Alignment patterns (v >= 2)
    centers = _VERSION_SPECS_M[version][5]
    if centers:
        first_c, last_c = centers[0], centers[-1]
        for cy in centers:
            for cx in centers:
                if (cy == first_c and cx == first_c) or (cy == first_c and cx == last_c) or (cy == last_c and cx == first_c):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        chebyshev = max(abs(dy), abs(dx))
                        set_function_module(cy + dy, cx + dx, 1 if chebyshev in (0, 2) else 0)

    # Reserve Format Information slots + Dark Module
    for idx in range(9):
        if idx != 6:
            reserved[8][idx] = True
            reserved[idx][8] = True
    for idx in range(8):
        reserved[8][size - 1 - idx] = True
        reserved[size - 1 - idx][8] = True
    set_function_module(4 * version + 9, 8, 1)

    # Version Information (v >= 7)
    if version >= 7:
        vinfo = _bch_version_info(version)
        for bit_idx in range(18):
            bit = (vinfo >> bit_idx) & 1
            a, b = bit_idx // 3, bit_idx % 3
            set_function_module(size - 11 + b, a, bit)
            set_function_module(a, size - 11 + b, bit)

    return matrix, reserved


def _place_data_bits(matrix: list[list[int]], reserved: list[list[bool]], bitstream: list[int]) -> None:
    size = len(matrix)
    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for dx in (0, 1):
                c = col - dx
                if not reserved[row][c]:
                    matrix[row][c] = bitstream[bit_idx] if bit_idx < len(bitstream) else 0
                    bit_idx += 1
        upward = not upward
        col -= 2


def _write_format_bits(matrix: list[list[int]], mask: int) -> None:
    size = len(matrix)
    fmt = _bch_format_info_m(mask)
    for idx in range(8):
        bit = (fmt >> idx) & 1
        matrix[8][size - 1 - idx] = bit
        row = idx if idx < 6 else idx + 1
        matrix[row][8] = bit
    for idx in range(7):
        bit = (fmt >> (8 + idx)) & 1
        matrix[size - 7 + idx][8] = bit
        col = 7 if idx == 0 else 6 - idx
        matrix[8][col] = bit


def _mask_condition(mask: int, row: int, col: int) -> bool:
    if mask == 0:
        return (row + col) % 2 == 0
    if mask == 1:
        return row % 2 == 0
    if mask == 2:
        return col % 3 == 0
    if mask == 3:
        return (row + col) % 3 == 0
    if mask == 4:
        return ((row // 2) + (col // 3)) % 2 == 0
    if mask == 5:
        return ((row * col) % 2) + ((row * col) % 3) == 0
    if mask == 6:
        return (((row * col) % 2) + ((row * col) % 3)) % 2 == 0
    if mask == 7:
        return (((row + col) % 2) + ((row * col) % 3)) % 2 == 0
    raise ValueError("Invalid QR mask pattern")


def _line_n1_n3_penalty(line: list[int]) -> int:
    penalty = 0
    # Alternating run lengths starting with light (0) run; -1 if line begins with dark (1).
    runs: list[int] = []
    if line[0] == 1:
        runs.append(-1)
    current = line[0]
    count = 1
    for val in line[1:]:
        if val == current:
            count += 1
        else:
            runs.append(count)
            current = val
            count = 1
    runs.append(count)

    num_runs = len(runs)
    for idx, run_len in enumerate(runs):
        if run_len >= 5:
            penalty += 3 + (run_len - 5)
        # Odd indices correspond to dark runs.
        if (idx & 1) == 1 and 3 <= idx < num_runs - 2 and run_len % 3 == 0:
            unit = run_len // 3
            if (
                runs[idx - 2] == unit
                and runs[idx - 1] == unit
                and runs[idx + 1] == unit
                and runs[idx + 2] == unit
            ):
                if runs[idx - 3] < 0 or runs[idx - 3] >= 4 * unit:
                    penalty += 40
                elif idx + 3 >= num_runs or runs[idx + 3] >= 4 * unit:
                    penalty += 40
    return penalty


def _compute_penalty(matrix: list[list[int]]) -> int:
    size = len(matrix)
    penalty = 0
    dark_count = 0

    for row_idx in range(size):
        row = matrix[row_idx]
        dark_count += sum(row)
        penalty += _line_n1_n3_penalty(row)
        if row_idx > 0:
            prev_row = matrix[row_idx - 1]
            for col_idx in range(1, size):
                cell = row[col_idx]
                if cell == row[col_idx - 1] == prev_row[col_idx] == prev_row[col_idx - 1]:
                    penalty += 3

    for col_idx in range(size):
        col_line = [matrix[row_idx][col_idx] for row_idx in range(size)]
        penalty += _line_n1_n3_penalty(col_line)

    total_modules = size * size
    deviation_steps = abs(dark_count * 20 - total_modules * 10) // total_modules
    penalty += deviation_steps * 10
    return penalty


def encode_qr_matrix(text: str) -> list[list[int]]:
    if not isinstance(text, str) or not text:
        raise ValueError("Nội dung QR không được để trống")
    payload = text.encode("utf-8")
    version = _select_version(len(payload))
    base_matrix, reserved = _init_function_patterns(version)
    bitstream = _build_full_bitstream(payload, version)
    _place_data_bits(base_matrix, reserved, bitstream)

    size = len(base_matrix)
    best_matrix: list[list[int]] | None = None
    best_penalty: int | None = None
    for mask in range(8):
        candidate = [row[:] for row in base_matrix]
        for r in range(size):
            for c in range(size):
                if not reserved[r][c] and _mask_condition(mask, r, c):
                    candidate[r][c] ^= 1
        _write_format_bits(candidate, mask)
        score = _compute_penalty(candidate)
        if best_penalty is None or score < best_penalty:
            best_penalty = score
            best_matrix = candidate

    assert best_matrix is not None
    return best_matrix


def render_qr_png(text: str, scale: int = 8, border: int = 2) -> bytes:
    if isinstance(scale, bool) or not isinstance(scale, int) or not (4 <= scale <= 20):
        raise ValueError("scale phải nằm trong khoảng 4..20")
    if isinstance(border, bool) or not isinstance(border, int) or not (0 <= border <= 10):
        raise ValueError("border phải nằm trong khoảng 0..10")

    matrix = encode_qr_matrix(text)
    module_count = len(matrix)
    total_modules = module_count + border * 2
    pixel_size = total_modules * scale

    row_buffer = bytearray([255] * (pixel_size * pixel_size))
    for r_idx, row in enumerate(matrix):
        y_start = (r_idx + border) * scale
        for c_idx, cell in enumerate(row):
            if cell:
                x_start = (c_idx + border) * scale
                for dy in range(scale):
                    offset = (y_start + dy) * pixel_size + x_start
                    row_buffer[offset : offset + scale] = b"\x00" * scale

    image = Image.frombytes("L", (pixel_size, pixel_size), bytes(row_buffer))
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
