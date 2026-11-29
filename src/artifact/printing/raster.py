"""Fast, bit-exact 1-bit raster bit-packing for thermal printers (TSPL & ESC/POS)."""

from __future__ import annotations

import numpy as np
from PIL import Image

# Lookup table for bitwise inversion (0x00 <-> 0xFF) in a single C pass.
_INVERT_TABLE = bytes(range(255, -1, -1))


def pack_1bit_raster(
    img: Image.Image,
    *,
    tspl_polarity: bool = False,
    center_pad: bool = False,
) -> tuple[bytes, int, int]:
    """Pack a PIL image into MSB-first 1-bit raster bytes for thermal printers.

    Matches the legacy pixel-by-pixel ``getpixel((x, y)) == 0`` loops bit-for-bit:
    - Widths not divisible by 8 are padded to the next multiple of 8 with white (1).
      When ``center_pad`` is True, padding is split left/right identically to
      ``(new_width - width) // 2``.
    - ``tspl_polarity=False`` (ESC/POS): bit=1 means black (print), bit=0 means white.
    - ``tspl_polarity=True`` (TSPL): bit=0 means black (print), bit=1 means white.

    Returns:
        ``(raster_bytes, bytes_per_line, height)``
    """
    width, height = img.size
    rem = width % 8
    if rem != 0:
        new_width = width + (8 - rem)
        padded = Image.new("1", (new_width, height), 1)
        offset = (new_width - width) // 2 if center_pad else 0
        padded.paste(img, (offset, 0))
        img = padded
        width = new_width

    bytes_per_line = width // 8
    if bytes_per_line == 0 or height == 0:
        return b"", bytes_per_line, height

    if img.mode == "1":
        # PIL mode '1' stores rows MSB-first with 1=white, 0=black (already TSPL polarity).
        raw = img.tobytes()
        data = raw if tspl_polarity else raw.translate(_INVERT_TABLE)
        return data, bytes_per_line, height

    # Fallback for non-'1' modes (e.g. 'L'): match `img.getpixel((x, y)) == 0`.
    arr = np.asarray(img)
    if arr.ndim == 2:
        is_black = arr == 0
    else:
        is_black = np.zeros((height, width), dtype=bool)
    packed = np.packbits(is_black, axis=1, bitorder="big")
    if tspl_polarity:
        packed ^= np.uint8(0xFF)
    return packed.tobytes(), bytes_per_line, height
