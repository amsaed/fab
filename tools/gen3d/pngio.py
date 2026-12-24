"""Minimal dependency-free PNG encoder (RGB8 / RGBA8)."""

from __future__ import annotations

import struct
import zlib

import numpy as np


def encode_png(arr: np.ndarray) -> bytes:
    """arr: (H, W, 3) uint8 or (H, W, 4) uint8 → PNG bytes."""
    if arr.dtype != np.uint8:
        raise ValueError("encode_png expects uint8 array")
    h, w, ch = arr.shape
    if ch == 3:
        color_type = 2
    elif ch == 4:
        color_type = 6
    else:
        raise ValueError(f"unsupported channel count {ch}")

    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + ctype + payload
                + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))

    raw = bytearray()
    row_bytes = w * ch
    for y in range(h):
        raw.append(0)  # filter: none
        raw += arr[y].tobytes()
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def write_png(path, arr: np.ndarray) -> None:
    with open(path, "wb") as fh:
        fh.write(encode_png(arr))
