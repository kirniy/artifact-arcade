"""High-contrast 128x128 pixel-art UI primitives, VNVNC Classic branding, and kinetic animations.

Designed specifically for the ARTIFACT 128x128 P3 LED matrix (3mm pitch) in dark
nightclub environments where the top 48x8 ticker may be unavailable and small
scale=1 text is hard to read from a distance.
"""

from __future__ import annotations

import logging
import math
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
from numpy.typing import NDArray
from PIL import Image

from artifact.graphics.fonts import load_font, draw_text_bitmap
from artifact.graphics.primitives import draw_circle, draw_rect

logger = logging.getLogger(__name__)

Color = Tuple[int, int, int]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
VNVNC_CLASSIC_LOGO_PATH = PROJECT_ROOT / "assets" / "images" / "vnvnc-logo.png"
VNVNC_CRIMSON: Color = (228, 34, 42)

# Precomputed 128x128 coordinate grids for fast vectorized shaders (~1-2ms on Pi 4).
_GRID_Y, _GRID_X = np.mgrid[0:128, 0:128].astype(np.float32)
_NORM_X = (_GRID_X - 63.5) / 64.0
_NORM_Y = (_GRID_Y - 63.5) / 64.0
_DIST_CENTER = np.sqrt(_NORM_X * _NORM_X + _NORM_Y * _NORM_Y)
_ANGLE_CENTER = np.arctan2(_NORM_Y, _NORM_X)  # -pi..pi
# Angle clockwise from 12 o'clock normalized to [0, 1).
_CLOCK_FRAC = ((np.arctan2(_NORM_X, -_NORM_Y) + 2.0 * np.pi) % (2.0 * np.pi)) / (2.0 * np.pi)


def clamp_color(color: Tuple[float, float, float]) -> Color:
    """Clamp an RGB tuple to valid uint8 bounds."""
    return (
        max(0, min(255, int(round(color[0])))),
        max(0, min(255, int(round(color[1])))),
        max(0, min(255, int(round(color[2])))),
    )


def lerp_color(c1: Color, c2: Color, t: float) -> Color:
    """Linearly interpolate between two RGB colors."""
    t = max(0.0, min(1.0, float(t)))
    return clamp_color(
        (
            c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t,
        )
    )


def scale_color(color: Color, factor: float) -> Color:
    """Scale an RGB color by a brightness factor."""
    return clamp_color((color[0] * factor, color[1] * factor, color[2] * factor))


@lru_cache(maxsize=16)
def load_vnvnc_classic_sprite(size: int) -> Optional[NDArray[np.uint8]]:
    """Load and sharpen the VNVNC Classic square logo (white letters + red border on black).

    Returns an RGB uint8 array of shape (size, size, 3) tuned for crisp LED playback.
    """
    if size <= 4:
        return None
    try:
        if not VNVNC_CLASSIC_LOGO_PATH.exists():
            return None
        img = Image.open(VNVNC_CLASSIC_LOGO_PATH).convert("RGB")
        arr = np.asarray(img, dtype=np.uint8)

        # Crop tightly around non-black content (the red square border).
        non_black = np.any(arr > 25, axis=2)
        ys, xs = np.where(non_black)
        if len(ys) > 0 and len(xs) > 0:
            y0, y1 = int(ys.min()), int(ys.max()) + 1
            x0, x1 = int(xs.min()), int(xs.max()) + 1
            img = img.crop((x0, y0, x1, y1))

        resized = img.resize((size, size), Image.Resampling.LANCZOS)
        out = np.asarray(resized, dtype=np.uint8).copy()

        # LED crispness pass: keep pure black interior, pure crisp white letters,
        # and vivid crimson border so the logo never looks muddy on P3 LEDs.
        r = out[:, :, 0].astype(np.int16)
        g = out[:, :, 1].astype(np.int16)
        b = out[:, :, 2].astype(np.int16)

        # Boost white letter strokes (high luminance, low saturation).
        is_white = (r > 95) & (g > 95) & (b > 95) & (np.abs(r - g) < 40)
        white_boost = np.clip((out.astype(np.float32) - 55.0) * 1.45, 0, 255).astype(np.uint8)
        out[is_white] = white_boost[is_white]

        # Boost crimson red frame pixels.
        is_red = (r > 85) & (r - g > 45) & (r - b > 45)
        out[is_red, 0] = np.clip(r[is_red] * 1.25 + 25, 0, 255).astype(np.uint8)
        out[is_red, 1] = np.clip(g[is_red] * 0.65, 0, 255).astype(np.uint8)
        out[is_red, 2] = np.clip(b[is_red] * 0.65, 0, 255).astype(np.uint8)

        # Crush near-black noise to pure black.
        near_black = (out[:, :, 0] < 24) & (out[:, :, 1] < 24) & (out[:, :, 2] < 24)
        out[near_black] = (0, 0, 0)

        # Guarantee a crisp 1px (or 2px for larger sizes) crimson outer border.
        border_w = 2 if size >= 40 else 1
        out[:border_w, :] = VNVNC_CRIMSON
        out[-border_w:, :] = VNVNC_CRIMSON
        out[:, :border_w] = VNVNC_CRIMSON
        out[:, -border_w:] = VNVNC_CRIMSON
        return out
    except Exception as exc:
        logger.warning("Failed to load VNVNC Classic logo sprite: %s", exc)
        return None


def draw_vnvnc_classic_logo(
    buffer: NDArray[np.uint8],
    cx: int,
    cy: int,
    size: int = 44,
    time_ms: float = 0.0,
    glow_color: Optional[Color] = None,
    sweep: bool = True,
    pulse_border: bool = True,
    transparent_black: bool = False,
) -> None:
    """Draw the iconic VNVNC Classic square logo centered at (cx, cy) with LED polish."""
    h, w = buffer.shape[:2]
    sprite = load_vnvnc_classic_sprite(size)
    x0 = cx - size // 2
    y0 = cy - size // 2
    t = time_ms / 1000.0

    # Soft outer neon glow behind the square logo.
    if glow_color is not None:
        glow_pulse = 0.65 + 0.35 * math.sin(t * 3.0)
        for pad, weight in ((3, 0.20), (2, 0.34), (1, 0.52)):
            gx1 = max(0, x0 - pad)
            gy1 = max(0, y0 - pad)
            gx2 = min(w, x0 + size + pad)
            gy2 = min(h, y0 + size + pad)
            if gx2 <= gx1 or gy2 <= gy1:
                continue
            add = np.array(
                [int(c * weight * glow_pulse) for c in glow_color], dtype=np.uint16
            )
            region = buffer[gy1:gy2, gx1:gx2]
            # Only glow on perimeter band, not inside the logo.
            region[:1, :] = np.minimum(region[:1, :].astype(np.uint16) + add, 255).astype(np.uint8)
            region[-1:, :] = np.minimum(region[-1:, :].astype(np.uint16) + add, 255).astype(np.uint8)
            region[:, :1] = np.minimum(region[:, :1].astype(np.uint16) + add, 255).astype(np.uint8)
            region[:, -1:] = np.minimum(region[:, -1:].astype(np.uint16) + add, 255).astype(np.uint8)

    if sprite is None:
        # Clean fallback badge if asset is missing.
        draw_rect(buffer, x0, y0, size, size, (0, 0, 0))
        draw_rect(buffer, x0, y0, size, size, VNVNC_CRIMSON, filled=False, thickness=2 if size >= 36 else 1)
        font = load_font("cyrillic")
        scale = 2 if size >= 44 else 1
        tw, th = font.measure_text("VNVNC")
        tx = cx - (tw * scale) // 2
        ty = cy - (th * scale) // 2
        draw_text_bitmap(buffer, "VNVNC", tx, ty, (255, 255, 255), font, scale=scale)
        return

    frame = sprite.copy()

    # Breathing crimson border pulse.
    if pulse_border:
        border_w = 2 if size >= 40 else 1
        p = 0.78 + 0.22 * math.sin(t * 3.4)
        border_col = clamp_color((245 * p, 28 * p, 42 * p))
        frame[:border_w, :] = border_col
        frame[-border_w:, :] = border_col
        frame[:, :border_w] = border_col
        frame[:, -border_w:] = border_col

    # Animated diagonal specular sheen gliding across the white VNVNC letters.
    if sweep and size >= 18:
        cycle = (t * 0.75) % 2.4
        if cycle < 1.1:
            sweep_pos = -0.35 + (cycle / 1.1) * 1.7
            yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
            diag = (xx / size) * 0.75 + (yy / size) * 0.25
            band = np.exp(-((diag - sweep_pos) ** 2) / 0.012)
            is_letter = (frame[:, :, 0] > 140) & (frame[:, :, 1] > 140) & (frame[:, :, 2] > 140)
            tint = glow_color if glow_color is not None else (255, 190, 220)
            for ch in range(3):
                boost = (band * (0.45 * tint[ch] + 110.0)).astype(np.uint16)
                ch_arr = frame[:, :, ch].astype(np.uint16)
                ch_arr[is_letter] = np.minimum(255, ch_arr[is_letter] + boost[is_letter])
                frame[:, :, ch] = ch_arr.astype(np.uint8)

    # Clip and blit into buffer.
    sx0 = max(0, -x0)
    sy0 = max(0, -y0)
    dx0 = max(0, x0)
    dy0 = max(0, y0)
    cw = min(size - sx0, w - dx0)
    ch = min(size - sy0, h - dy0)
    if cw <= 0 or ch <= 0:
        return

    src = frame[sy0 : sy0 + ch, sx0 : sx0 + cw]
    dst = buffer[dy0 : dy0 + ch, dx0 : dx0 + cw]
    if transparent_black:
        mask = np.any(src > 18, axis=2)
        dst[mask] = src[mask]
    else:
        dst[:] = src


def draw_neon_plasma_bg(
    buffer: NDArray[np.uint8],
    time_ms: float,
    primary: Color,
    secondary: Color,
    bg_dark: Color = (10, 4, 12),
    intensity: float = 0.55,
    show_grid: bool = True,
) -> None:
    """Render a fast, smooth 128x128 nightclub neon plasma + bokeh + perspective grid."""
    t = time_ms / 1000.0

    # Smooth interference plasma field (fully vectorized).
    w1 = np.sin(_NORM_X * 3.2 + t * 1.4)
    w2 = np.cos(_NORM_Y * 2.8 - t * 1.1)
    w3 = np.sin((_NORM_X + _NORM_Y) * 2.4 + t * 0.9)
    w4 = np.cos(_DIST_CENTER * 4.5 - t * 1.8)
    field = (w1 + w2 + w3 + w4) * 0.125 + 0.5  # [0, 1]

    # Radial spotlight vignette so edges stay rich and center pops.
    vignette = np.clip(1.15 - _DIST_CENTER * 0.65, 0.25, 1.0)
    p_mix = np.clip(field * intensity * vignette, 0.0, 1.0)
    s_mix = np.clip((1.0 - field) * (intensity * 0.42) * vignette, 0.0, 1.0)

    out = np.empty((128, 128, 3), dtype=np.float32)
    for c in range(3):
        out[:, :, c] = bg_dark[c] + primary[c] * p_mix + secondary[c] * s_mix

    # Subtle synthwave horizon scan-grid in lower third.
    if show_grid:
        horizon_y = 84
        for i in range(6):
            frac = ((i / 6.0) + (t * 0.35)) % 1.0
            y = horizon_y + int((frac * frac) * (127 - horizon_y))
            if horizon_y <= y < 128:
                glow = 0.18 + 0.22 * frac
                out[y, :, 0] += primary[0] * glow
                out[y, :, 1] += primary[1] * glow
                out[y, :, 2] += primary[2] * glow

        # Converging perspective verticals below horizon.
        for col in (-3, -2, -1, 0, 1, 2, 3):
            x_top = 64 + col * 10
            x_bot = 64 + col * 28
            steps = 128 - horizon_y
            ys = np.arange(horizon_y, 128)
            xs = np.round(np.linspace(x_top, x_bot, steps)).astype(np.int32)
            valid = (xs >= 0) & (xs < 128)
            ys_v = ys[valid]
            xs_v = xs[valid]
            out[ys_v, xs_v, 0] += primary[0] * 0.16
            out[ys_v, xs_v, 1] += primary[1] * 0.16
            out[ys_v, xs_v, 2] += primary[2] * 0.16

    np.clip(out, 0, 255, out=out)
    buffer[:] = out.astype(np.uint8)

    # Drifting neon bokeh sparkles.
    for idx in range(10):
        ang = t * (0.45 + 0.08 * (idx % 4)) + idx * 1.17
        rad = 22.0 + 34.0 * (0.5 + 0.5 * math.sin(t * 0.6 + idx * 0.9))
        px = int(64 + math.cos(ang) * rad)
        py = int(60 + math.sin(ang * 1.15) * (rad * 0.85))
        if 3 <= px < 125 and 3 <= py < 125:
            twinkle = 0.5 + 0.5 * math.sin(t * 5.0 + idx * 1.9)
            dot_col = lerp_color(primary, (255, 255, 255), 0.55 + 0.45 * twinkle)
            r = 2 if (idx % 3 == 0 and twinkle > 0.72) else 1
            draw_circle(buffer, px, py, r, dot_col)


def draw_scrim_band(
    buffer: NDArray[np.uint8],
    y1: int,
    y2: int,
    bg_color: Color = (8, 3, 10),
    alpha: float = 0.76,
    top_line_color: Optional[Color] = None,
    bottom_line_color: Optional[Color] = None,
) -> None:
    """Apply a dark high-contrast glass scrim across rows [y1:y2]."""
    h = buffer.shape[0]
    y1 = max(0, min(h, y1))
    y2 = max(y1, min(h, y2))
    if y2 <= y1:
        return
    inv = 1.0 - alpha
    band = buffer[y1:y2].astype(np.float32)
    bg = np.asarray(bg_color, dtype=np.float32)
    buffer[y1:y2] = np.clip(band * inv + bg * alpha, 0, 255).astype(np.uint8)
    if top_line_color is not None and y1 < h:
        buffer[y1 : min(h, y1 + 2), :] = top_line_color
    if bottom_line_color is not None and y2 > 0:
        buffer[max(0, y2 - 2) : y2, :] = bottom_line_color


def draw_corner_brackets(
    buffer: NDArray[np.uint8],
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    length: int = 12,
    thickness: int = 2,
    color: Color = (245, 5, 246),
    tip_color: Optional[Color] = (255, 255, 255),
) -> None:
    """Draw crisp arcade viewfinder corner brackets."""
    # Top-left
    draw_rect(buffer, x1, y1, length, thickness, color)
    draw_rect(buffer, x1, y1, thickness, length, color)
    # Top-right
    draw_rect(buffer, x2 - length, y1, length, thickness, color)
    draw_rect(buffer, x2 - thickness, y1, thickness, length, color)
    # Bottom-left
    draw_rect(buffer, x1, y2 - thickness, length, thickness, color)
    draw_rect(buffer, x1, y2 - length, thickness, length, color)
    # Bottom-right
    draw_rect(buffer, x2 - length, y2 - thickness, length, thickness, color)
    draw_rect(buffer, x2 - thickness, y2 - length, thickness, length, color)

    if tip_color is not None:
        for tx, ty in (
            (x1, y1),
            (x2 - thickness, y1),
            (x1, y2 - thickness),
            (x2 - thickness, y2 - thickness),
        ):
            draw_rect(buffer, tx, ty, thickness, thickness, tip_color)


def draw_chasing_border(
    buffer: NDArray[np.uint8],
    time_ms: float,
    primary: Color,
    secondary: Optional[Color] = None,
    thickness: int = 2,
    runner_len: int = 26,
) -> None:
    """Draw a neon perimeter frame with dual synchronized light-runners."""
    h, w = buffer.shape[:2]
    t = time_ms / 1000.0
    base_pulse = 0.42 + 0.18 * math.sin(t * 2.5)
    base_col = scale_color(primary, base_pulse)
    draw_rect(buffer, 0, 0, w, h, base_col, filled=False, thickness=thickness)

    perim = 2 * (w + h)
    head1 = int((t * 110.0) % perim)
    head2 = (head1 + perim // 2) % perim
    hot = (255, 255, 255)
    trail_col = secondary if secondary is not None else lerp_color(primary, hot, 0.55)

    for head in (head1, head2):
        for step in range(runner_len):
            pos = (head - step) % perim
            fade = 1.0 - (step / runner_len)
            col = lerp_color(trail_col, hot, fade * fade) if step < 6 else lerp_color(base_col, primary, fade)
            if pos < w:
                x, y = pos, 0
                draw_rect(buffer, x, y, 1, thickness, col)
            elif pos < w + h:
                x, y = w - thickness, pos - w
                draw_rect(buffer, x, y, thickness, 1, col)
            elif pos < 2 * w + h:
                x, y = w - 1 - (pos - w - h), h - thickness
                draw_rect(buffer, x, y, 1, thickness, col)
            else:
                x, y = 0, h - 1 - (pos - 2 * w - h)
                draw_rect(buffer, x, y, thickness, 1, col)


def draw_radial_ring(
    buffer: NDArray[np.uint8],
    cx: int,
    cy: int,
    radius: int,
    thickness: int,
    progress: float,
    color: Color,
    bg_color: Optional[Color] = None,
    spark: bool = True,
) -> None:
    """Draw a clockwise circular progress ring starting at 12 o'clock."""
    progress = max(0.0, min(1.0, float(progress)))
    dx = _GRID_X - float(cx)
    dy = _GRID_Y - float(cy)
    dist = np.sqrt(dx * dx + dy * dy)
    r_in = float(radius - thickness)
    r_out = float(radius)
    in_ring = (dist >= r_in) & (dist <= r_out)

    if bg_color is not None:
        buffer[in_ring] = bg_color

    if progress > 0.0:
        if cx == 64 and cy == 64:
            frac = _CLOCK_FRAC
        else:
            frac = ((np.arctan2(dx, -dy) + 2.0 * np.pi) % (2.0 * np.pi)) / (2.0 * np.pi)
        active = in_ring & (frac <= progress)
        buffer[active] = color

        if spark and progress < 0.995:
            ang = progress * 2.0 * math.pi - math.pi / 2.0
            mid_r = radius - thickness * 0.5
            sx = int(round(cx + math.cos(ang) * mid_r))
            sy = int(round(cy + math.sin(ang) * mid_r))
            draw_circle(buffer, sx, sy, max(2, thickness // 2 + 1), (255, 255, 255))


def draw_shimmer_progress_bar(
    buffer: NDArray[np.uint8],
    x: int,
    y: int,
    w: int,
    h: int,
    progress: float,
    color: Color,
    bg_color: Color = (32, 20, 38),
    time_ms: float = 0.0,
) -> None:
    """Draw a chunky neon progress bar with vectorized diagonal shimmer + bright head."""
    progress = max(0.0, min(1.0, float(progress)))
    draw_rect(buffer, x - 1, y - 1, w + 2, h + 2, scale_color(color, 0.55), filled=False, thickness=1)
    draw_rect(buffer, x, y, w, h, bg_color)

    fill_w = max(0, int(round(w * progress)))
    if fill_w <= 0:
        return

    buf_h, buf_w = buffer.shape[:2]
    x1 = max(0, x)
    y1 = max(0, y)
    x2 = min(buf_w, x + fill_w)
    y2 = min(buf_h, y + h)
    if x2 <= x1 or y2 <= y1:
        return

    shift = int((time_ms / 45.0) % 12)
    hi = lerp_color(color, (255, 255, 255), 0.45)
    ys = np.arange(y1 - y, y2 - y, dtype=np.int32)[:, None]
    xs = np.arange(x1 - x, x2 - x, dtype=np.int32)[None, :]
    stripe_mask = ((xs + ys - shift) % 12) < 4
    region = buffer[y1:y2, x1:x2]
    region[:] = color
    region[stripe_mask] = hi

    head_x = min(x + w - 2, x + fill_w - 2)
    if fill_w >= 3:
        draw_rect(buffer, head_x, y, 2, h, (255, 255, 255))


def draw_down_chevron(
    buffer: NDArray[np.uint8],
    cx: int,
    y: int,
    color: Color,
    size: int = 5,
    outline: bool = True,
) -> None:
    """Draw a bold downward-pointing pixel chevron."""
    for row in range(size):
        half_w = size - 1 - row
        py = y + row
        if outline:
            draw_rect(buffer, cx - half_w - 1, py, half_w * 2 + 3, 1, (0, 0, 0))
        draw_rect(buffer, cx - half_w, py, half_w * 2 + 1, 1, color)


@lru_cache(maxsize=128)
def _cached_text_masks(
    text: str,
    scale: int,
    outline_px: int,
) -> Tuple[NDArray[np.bool_], NDArray[np.bool_], int, int]:
    """Pre-rasterize a text glyph mask and its dilated outline mask for fast blitting."""
    font = load_font("cyrillic")
    tw, th = font.measure_text(text)
    pad = max(1, outline_px + 2)
    w = max(1, tw * scale + pad * 2)
    h = max(1, th * scale + pad * 2)
    scratch = np.zeros((h, w, 3), dtype=np.uint8)
    draw_text_bitmap(scratch, text, pad, pad, (255, 255, 255), font, scale=scale)
    fg = scratch[:, :, 0] > 0

    outline = np.zeros_like(fg)
    if outline_px > 0:
        for oy in range(-outline_px, outline_px + 1):
            for ox in range(-outline_px, outline_px + 1):
                if ox == 0 and oy == 0:
                    continue
                src_y0 = max(0, -oy)
                src_y1 = h - max(0, oy)
                dst_y0 = max(0, oy)
                dst_y1 = h - max(0, -oy)
                src_x0 = max(0, -ox)
                src_x1 = w - max(0, ox)
                dst_x0 = max(0, ox)
                dst_x1 = w - max(0, -ox)
                outline[dst_y0:dst_y1, dst_x0:dst_x1] |= fg[src_y0:src_y1, src_x0:src_x1]
        outline &= ~fg
    return fg, outline, pad, tw * scale


def draw_outlined_centered_text(
    buffer: NDArray[np.uint8],
    text: str,
    y: int,
    color: Color,
    scale: int = 2,
    outline_color: Color = (0, 0, 0),
    outline_px: int = 1,
    glow_color: Optional[Color] = None,
) -> None:
    """Draw bold centered bitmap text using cached glyph/outline masks."""
    fg, outline, pad, text_w = _cached_text_masks(text, scale, outline_px)
    mh, mw = fg.shape
    buf_h, buf_w = buffer.shape[:2]
    x0 = (buf_w - text_w) // 2 - pad
    y0 = y - pad

    def _blit(mask: NDArray[np.bool_], col: Color, dy: int = 0) -> None:
        by = y0 + dy
        sx0 = max(0, -x0)
        sy0 = max(0, -by)
        dx0 = max(0, x0)
        dy0 = max(0, by)
        cw = min(mw - sx0, buf_w - dx0)
        ch = min(mh - sy0, buf_h - dy0)
        if cw <= 0 or ch <= 0:
            return
        sub_mask = mask[sy0 : sy0 + ch, sx0 : sx0 + cw]
        buffer[dy0 : dy0 + ch, dx0 : dx0 + cw][sub_mask] = col

    if glow_color is not None:
        _blit(fg, scale_color(glow_color, 0.55), dy=outline_px + 1)
    if outline_px > 0:
        _blit(outline, outline_color)
    _blit(fg, color)


@lru_cache(maxsize=16)
def render_crisp_qr_matrix(url: str, max_size: int = 104) -> Optional[NDArray[np.uint8]]:
    """Render an integer-pixel-per-module black-on-white QR code directly from its module matrix."""
    if not url:
        return None
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=1,
            border=0,
        )
        qr.add_data(url)
        qr.make(fit=True)
        matrix = np.asarray(qr.get_matrix(), dtype=np.bool_)
        modules = matrix.shape[0]
        if modules <= 0:
            return None
        px_per_mod = max(1, max_size // modules)
        scaled = np.repeat(np.repeat(matrix, px_per_mod, axis=0), px_per_mod, axis=1)
        rgb = np.full((scaled.shape[0], scaled.shape[1], 3), 255, dtype=np.uint8)
        rgb[scaled] = (0, 0, 0)
        return rgb
    except Exception as exc:
        logger.warning("Failed to render crisp QR matrix: %s", exc)
        return None


def draw_pixel_receipt_animation(
    buffer: NDArray[np.uint8],
    cx: int,
    cy: int,
    time_ms: float,
    accent: Color,
) -> None:
    """Draw an animated pixel-art thermal receipt sliding out of a glowing slot."""
    t = time_ms / 1000.0
    slot_w = 50
    slot_x = cx - slot_w // 2
    slot_y = cy - 18

    # Printer slot lip
    draw_rect(buffer, slot_x - 3, slot_y - 4, slot_w + 6, 8, (28, 24, 34))
    draw_rect(buffer, slot_x - 3, slot_y - 4, slot_w + 6, 8, accent, filled=False, thickness=1)
    draw_rect(buffer, slot_x, slot_y, slot_w, 3, (4, 4, 6))

    # Receipt emerging smoothly (loops every 2.2s)
    cycle = (t % 2.2) / 2.2
    eased = 1.0 - (1.0 - min(1.0, cycle * 1.25)) ** 2
    paper_h = max(8, int(34 * eased))
    paper_w = 38
    paper_x = cx - paper_w // 2
    paper_y = slot_y + 2

    draw_rect(buffer, paper_x, paper_y, paper_w, paper_h, (245, 245, 250))
    # Zigzag tear teeth at bottom
    for tx in range(paper_x, paper_x + paper_w, 4):
        draw_rect(buffer, tx, paper_y + paper_h, 2, 2, (245, 245, 250))

    # Red VNVNC mini-frame + photo placeholder lines on the receipt
    if paper_h >= 16:
        draw_rect(buffer, paper_x + 5, paper_y + 4, paper_w - 10, 10, VNVNC_CRIMSON, filled=False, thickness=1)
        draw_rect(buffer, paper_x + 8, paper_y + 7, paper_w - 16, 4, (24, 24, 30))
    if paper_h >= 26:
        draw_rect(buffer, paper_x + 6, paper_y + 18, paper_w - 12, 3, accent)
        draw_rect(buffer, paper_x + 9, paper_y + 23, paper_w - 18, 2, (120, 120, 135))
    if paper_h >= 32:
        draw_rect(buffer, paper_x + 12, paper_y + 28, paper_w - 24, 3, (30, 30, 36))
