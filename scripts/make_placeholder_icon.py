#!/usr/bin/env python3
"""
Generate a deterministic 32x32 solid blurple placeholder icon.

Emits an RGBA 8-bit PNG with no patterns, no text, and no auxiliary metadata chunks.
Default color is #191a28 (theme blurple).
100% original, zero third-party content.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

# Configurable color variable (theme blurple: #191a28)
DEFAULT_HEX_COLOR: str = "#191a28"
DEFAULT_ALPHA: int = 255
ICON_WIDTH: int = 32
ICON_HEIGHT: int = 32

_REPO_ROOT: Path = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH: Path = _REPO_ROOT / "assets" / "images" / "lyra" / "lyra-icon-32.png"


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    """Build a standard PNG chunk with 4-byte length, tag, data, and 4-byte CRC32."""
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def generate_solid_png(
    width: int = ICON_WIDTH,
    height: int = ICON_HEIGHT,
    hex_color: str = DEFAULT_HEX_COLOR,
    alpha: int = DEFAULT_ALPHA,
) -> bytes:
    """
    Generate deterministic RGBA 8-bit PNG bytes with no auxiliary metadata chunks.

    Structure:
    - 8-byte PNG header: \\x89PNG\\r\\n\\x1a\\n
    - IHDR chunk: width, height, 8-bit depth, color type 6 (RGBA), deflate, default filter, non-interlaced
    - IDAT chunk: deflate-compressed scanlines (filter type 0 None + RGBA bytes per row)
    - IEND chunk: empty end marker
    """
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-character hex color (e.g. '#191a28'), got '{hex_color}'")

    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    a = int(alpha) & 0xFF

    # Scanline: 1 filter byte (0 = None) followed by width * 4 RGBA bytes
    row = bytes([0]) + bytes([r, g, b, a]) * width
    raw_data = row * height

    # Deterministic compression (level 9 maximum compression)
    compressed = zlib.compress(raw_data, level=9)

    out = bytearray(b"\x89PNG\r\n\x1a\n")
    # IHDR: width (4B), height (4B), bit depth 8 (1B), color type 6 RGBA (1B), compression 0 (1B), filter 0 (1B), interlace 0 (1B)
    out.extend(_png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)))
    out.extend(_png_chunk(b"IDAT", compressed))
    out.extend(_png_chunk(b"IEND", b""))

    return bytes(out)


def main(output_path: Path = DEFAULT_OUTPUT_PATH) -> None:
    """Generate and write the placeholder PNG icon to output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    png_bytes = generate_solid_png()
    output_path.write_bytes(png_bytes)
    print(f"Generated {ICON_WIDTH}x{ICON_HEIGHT} placeholder icon: {output_path} ({len(png_bytes)} bytes)")


if __name__ == "__main__":
    main()
