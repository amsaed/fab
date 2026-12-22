"""Dependency-free image/video header parsing (PNG, JPEG, MP4)."""

from __future__ import annotations

import struct
from pathlib import Path

_PNG_SIG = b"\x89PNG\r\n\x1a\n"

# Start-of-frame markers that carry dimensions (JPEG)
_JPEG_SOF = {
    0xC0, 0xC1, 0xC2, 0xC3,
    0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB,
    0xCD, 0xCE, 0xCF,
}


def png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or not data.startswith(_PNG_SIG):
        return None
    if data[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", data[16:24])
    return w, h


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    n = len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF:  # fill bytes
            i += 1
            continue
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if i + 4 > n:
            break
        seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
        if marker in _JPEG_SOF:
            if i + 9 > n:
                break
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return w, h
        i += 2 + seg_len
    return None


def mp4_size(data: bytes) -> tuple[int, int] | None:
    """Best-effort dimensions from an MP4/MOV track header (tkhd box)."""
    best: tuple[int, int] | None = None
    start = 0
    while True:
        idx = data.find(b"tkhd", start)
        if idx < 0 or idx + 4 + 84 > len(data):
            return best
        start = idx + 4
        body = idx + 4
        version = data[body]
        # tkhd v0 payload = 84 bytes, v1 = 96; width/height are the last
        # 8 bytes of the payload as 16.16 fixed point.
        payload = 84 if version == 0 else 96
        end = body + payload
        if end > len(data):
            continue
        w_raw, h_raw = struct.unpack(">II", data[end - 8 : end])
        w, h = w_raw >> 16, h_raw >> 16
        if w > 0 and h > 0:
            if best is None or (w * h) > (best[0] * best[1]):
                best = (w, h)


def probe(path: Path) -> tuple[int, int] | None:
    """Return (width, height) for png/jpg/jpeg/mp4/mov, else None."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4 * 1024 * 1024) if path.suffix.lower() in {".mp4", ".mov", ".webm"} else fh.read(256 * 1024)
    except OSError:
        return None
    ext = path.suffix.lower()
    if ext == ".png":
        return png_size(head)
    if ext in {".jpg", ".jpeg"}:
        return jpeg_size(head)
    if ext in {".mp4", ".mov"}:
        return mp4_size(head)
    return None
