"""Offline editorial guest portraits with low-light club rescue and themed luxury frames."""
from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[3]
CANVAS_W, CANVAS_H = 768, 1376

MEAN_GIRLS_TEMPLATE = ROOT / "assets/images/mean-girls-local-frame.jpg"
VSE_SVOI_TEMPLATE = ROOT / "assets/images/vse-svoi-local-frame.jpg"
MEAN_GIRLS_EMBLEM = ROOT / "assets/images/mean-girls-emblem.png"
VNVNC_CLASSIC_LOGO = ROOT / "assets/images/vnvnc-logo.png"
MEAN_GIRLS_FONT = ROOT / "assets/fonts/mean-girls/Unbounded.ttf"


@lru_cache(maxsize=4)
def _load_template(path_str: str) -> Image.Image:
    with Image.open(path_str) as img:
        return img.convert("RGBA").resize((CANVAS_W, CANVAS_H), Image.Resampling.LANCZOS)


@lru_cache(maxsize=4)
def _load_rgba_resized(path_str: str, size: Tuple[int, int]) -> Image.Image:
    with Image.open(path_str) as img:
        rgba = img.convert("RGBA")
        rgba.thumbnail(size, Image.Resampling.LANCZOS)
        return rgba


def _group_safe_vertical_crop(rgb: np.ndarray, target_aspect: float) -> np.ndarray:
    """Keep 100% of horizontal width (never cut off group members) while trimming empty ceiling."""
    h, w = rgb.shape[:2]
    if h <= 0 or w <= 0:
        return rgb

    desired_h = int(round(w / target_aspect))
    if desired_h >= h:
        # Photo is already wider/shorter than window: center-crop horizontally only if extreme
        desired_w = min(w, int(round(h * target_aspect)))
        ox = (w - desired_w) // 2
        return rgb[:, ox : ox + desired_w]

    # Photo is taller than window (e.g. 4:3 -> slightly wider window):
    # trim mostly from the empty dark ceiling at top, keep people grounded at bottom.
    excess = h - desired_h
    top_trim = int(round(excess * 0.78))
    y1 = max(0, min(h - desired_h, top_trim))
    return rgb[y1 : y1 + desired_h, :]


def _rescue_low_light_luma(rgb: np.ndarray) -> np.ndarray:
    """Denoise, lift club shadows, and compute a balanced flash luminance map in [0, 1]."""
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    denoised = cv2.bilateralFilter(bgr, d=7, sigmaColor=42, sigmaSpace=42)

    lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB).astype(np.float32)
    l_ch, a_ch, b_ch = cv2.split(lab)

    # Neutralize extreme magenta/orange club LED cast before luminance extraction
    a_ch = np.clip(a_ch - (np.mean(a_ch) - 128.0) * 0.68, 0, 255)
    b_ch = np.clip(b_ch - (np.mean(b_ch) - 128.0) * 0.62, 0, 255)

    # Shadow lift + adaptive CLAHE so dark faces and black jackets stay crisp
    l_lifted = np.power(l_ch / 255.0, 0.72) * 255.0
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    l_clahe = clahe.apply(np.clip(l_lifted, 0, 255).astype(np.uint8)).astype(np.float32)
    l_final = np.clip(l_lifted * 0.45 + l_clahe * 0.55, 0, 255)

    merged = cv2.merge([l_final, a_ch, b_ch]).astype(np.uint8)
    clean_rgb = cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)

    # Crisp editorial micro-sharpen
    blur = cv2.GaussianBlur(clean_rgb, (0, 0), 1.35)
    sharp = cv2.addWeighted(clean_rgb, 1.36, blur, -0.36, 0).astype(np.float32)

    # Green-weighted luma avoids magenta/red LED highlight clipping on skin
    luma = 0.25 * sharp[:, :, 0] + 0.55 * sharp[:, :, 1] + 0.20 * sharp[:, :, 2]
    lo, hi = np.percentile(luma, [2.5, 98.5])
    luma = np.clip((luma - lo) / max(1.0, hi - lo), 0.0, 1.0)
    luma = np.power(luma, 0.86)
    return np.clip((luma - 0.5) * 1.15 + 0.51, 0.0, 1.0)


def _grade_y2k_rose_duotone(rgb: np.ndarray) -> Image.Image:
    """Luxury Y2K blush-rose editorial monochrome (immune to harsh club LED casts)."""
    luma = _rescue_low_light_luma(rgb)
    r = np.clip(28.0 + luma * 227.0, 0, 255)
    g = np.clip(14.0 + np.power(luma, 1.08) * 218.0, 0, 255)
    b = np.clip(24.0 + np.power(luma, 1.04) * 224.0, 0, 255)
    return Image.fromarray(np.stack([r, g, b], axis=2).astype(np.uint8))


def _grade_paparazzi_bw(rgb: np.ndarray) -> Image.Image:
    """High-contrast 35mm direct-flash B&W editorial portrait with subtle film grain."""
    luma = _rescue_low_light_luma(rgb)
    bw = np.clip(luma * 255.0, 0, 255).astype(np.float32)
    rng = np.random.default_rng(42)
    bw = np.clip(bw + rng.normal(0.0, 3.2, bw.shape), 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([bw, bw, bw], axis=2))


def _mount_polaroid_card(
    canvas: Image.Image,
    graded: Image.Image,
    center_y: int,
    *,
    mat_color: Tuple[int, int, int, int],
    border_color: Tuple[int, int, int, int],
    shadow_color: Tuple[int, int, int, int],
) -> None:
    """Mount a crisp glossy Polaroid-style photo card with soft drop shadow."""
    win_w, win_h = graded.size
    mat_pad = 14
    mat_bot = 22
    card_w = win_w + mat_pad * 2
    card_h = win_h + mat_pad + mat_bot

    card = Image.new("RGBA", (card_w, card_h), mat_color)
    cdraw = ImageDraw.Draw(card)
    cdraw.rectangle((0, 0, card_w - 1, card_h - 1), outline=border_color, width=2)
    card.paste(graded.convert("RGBA"), (mat_pad, mat_pad))
    cdraw.rectangle(
        (mat_pad - 1, mat_pad - 1, mat_pad + win_w, mat_pad + win_h),
        outline=border_color,
        width=2,
    )

    shadow_pad = 24
    shadow = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle(
        (shadow_pad, shadow_pad + 6, shadow_pad + card_w, shadow_pad + card_h + 6),
        radius=4,
        fill=shadow_color,
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))

    card_x = (CANVAS_W - card_w) // 2
    card_y = center_y - card_h // 2
    canvas.alpha_composite(shadow, (card_x - shadow_pad, card_y - shadow_pad))
    canvas.alpha_composite(card, (card_x, card_y))


def _render_mean_girls_card(photo: Image.Image) -> bytes:
    """Render the luxury Mean Girls quilted satin + pearl + rose editorial card."""
    canvas = _load_template(str(MEAN_GIRLS_TEMPLATE)).copy()

    # Wide 6:5 group-safe window (612x510) keeps 100% of full photo width so groups never clip!
    win_w, win_h = 612, 510
    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), win_w / win_h)
    graded = _grade_y2k_rose_duotone(cropped).resize((win_w, win_h), Image.Resampling.LANCZOS)

    _mount_polaroid_card(
        canvas,
        graded,
        center_y=790,
        mat_color=(255, 250, 252, 255),
        border_color=(220, 162, 188, 255),
        shadow_color=(95, 20, 55, 95),
    )

    # Hero official MEAN GIRLS emblem over the satin valance
    emblem = _load_rgba_resized(str(MEAN_GIRLS_EMBLEM), (446, 446))
    emb_w, emb_h = emblem.size
    emb_shadow = Image.new("RGBA", (emb_w + 24, emb_h + 24), (0, 0, 0, 0))
    emb_shadow.paste(Image.new("RGBA", (emb_w, emb_h), (90, 12, 52, 110)), (12, 16), mask=emblem.getchannel("A"))
    emb_shadow = emb_shadow.filter(ImageFilter.GaussianBlur(7))

    emb_x = (CANVAS_W - emb_w) // 2
    emb_y = 32
    canvas.alpha_composite(emb_shadow, (emb_x - 12, emb_y - 12))
    canvas.alpha_composite(emblem, (emb_x, emb_y))

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _render_vse_svoi_card(photo: Image.Image) -> bytes:
    """Render the VNVNC ВСЕ СВОИ backlit stained-glass angel editorial card."""
    canvas = _load_template(str(VSE_SVOI_TEMPLATE)).copy()

    # Clean header lockup inside the top of the frosted window (below the stained-glass angel)
    draw = ImageDraw.Draw(canvas)
    try:
        title_font = ImageFont.truetype(str(MEAN_GIRLS_FONT), 36)
    except OSError:
        title_font = ImageFont.load_default()

    header_y = 588
    if VNVNC_CLASSIC_LOGO.is_file():
        logo = _load_rgba_resized(str(VNVNC_CLASSIC_LOGO), (64, 64))
        lw, lh = logo.size
        text_bbox = draw.textbbox((0, 0), "ВСЕ СВОИ", font=title_font)
        tw = text_bbox[2] - text_bbox[0]
        gap = 18
        total_w = lw + gap + tw
        start_x = (CANVAS_W - total_w) // 2
        canvas.alpha_composite(logo, (start_x, header_y - lh // 2))
        draw.text(
            (start_x + lw + gap, header_y),
            "ВСЕ СВОИ",
            fill=(24, 16, 20, 255),
            font=title_font,
            anchor="lm",
        )
    else:
        draw.text((CANVAS_W // 2, header_y), "ВСЕ СВОИ", fill=(24, 16, 20, 255), font=title_font, anchor="mm")

    # Wide group-safe window (544x486) cleanly framed inside the stained-glass side borders
    win_w, win_h = 544, 486
    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), win_w / win_h)
    graded = _grade_paparazzi_bw(cropped).resize((win_w, win_h), Image.Resampling.LANCZOS)

    _mount_polaroid_card(
        canvas,
        graded,
        center_y=912,
        mat_color=(254, 252, 248, 255),
        border_color=(158, 24, 34, 255),
        shadow_color=(20, 10, 14, 95),
    )

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def render_guest_portrait(photo_bytes: bytes, *, theme_id: str = "twilight") -> bytes:
    """Render an editorial offline portrait with low-light rescue and full-width group safety."""
    theme_id = theme_id.replace("_", "-").lower()
    photo = ImageOps.exif_transpose(Image.open(io.BytesIO(photo_bytes))).convert("RGB")
    photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

    if theme_id == "mean-girls" and MEAN_GIRLS_TEMPLATE.is_file():
        return _render_mean_girls_card(photo)
    if theme_id == "vse-svoi" and VSE_SVOI_TEMPLATE.is_file():
        return _render_vse_svoi_card(photo)

    # Legacy compact mount fallback for older themes (twilight, etc.)
    photo = photo.point([round(255 * (x / 255) ** 0.45) for x in range(256)] * 3)
    photo = ImageOps.contain(photo, (680, 960), Image.Resampling.LANCZOS)
    photo_w, photo_h = photo.size
    header_h, footer_h = (320 if theme_id == "mean-girls" else 228), 160
    height = header_h + photo_h + 32 + footer_h
    canvas = Image.new("RGB", (720, height), "white")
    draw = ImageDraw.Draw(canvas)
    ink = (134, 23, 65) if theme_id == "mean-girls" else (30, 57, 58)
    if theme_id in {"twilight", "mean-girls"}:
        filename = "mean-girls-emblem.png" if theme_id == "mean-girls" else "twilight-emblem.png"
        with Image.open(ROOT / "assets/images" / filename) as source:
            rgba = source.convert("RGBA")
            emblem = Image.new("RGB", rgba.size, "white")
            emblem.paste(rgba, mask=rgba.getchannel("A"))
        emblem.thumbnail((600, 300) if theme_id == "mean-girls" else (540, 210), Image.Resampling.LANCZOS)
        canvas.paste(emblem, ((720 - emblem.width) // 2, (header_h - emblem.height) // 2))
    photo_y = header_h
    draw.rectangle((16, photo_y - 4, 703, photo_y + photo_h + 3), outline=ink, width=2)
    canvas.paste(photo, ((720 - photo_w) // 2, photo_y))
    draw.line((20, photo_y + photo_h + 18, 700, photo_y + photo_h + 18), fill=(193, 206, 203))
    output = io.BytesIO()
    canvas.save(output, format="PNG")
    return output.getvalue()
