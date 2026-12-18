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
MCDONALDS_TEMPLATE = ROOT / "assets/images/mcdonalds-local-frame.jpg"
SAINT_P_TEMPLATE = ROOT / "assets/images/saint-p-local-frame.jpg"
NIGHTMARE_TEMPLATE = ROOT / "assets/images/nightmare-local-frame.jpg"
MEAN_GIRLS_EMBLEM = ROOT / "assets/images/mean-girls-emblem.png"
MCDONALDS_EMBLEM = ROOT / "assets/images/mcdonalds-emblem.png"
SAINT_P_EMBLEM = ROOT / "assets/images/saint-p-emblem.png"
NIGHTMARE_EMBLEM = ROOT / "assets/images/nightmare-emblem.png"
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


def _grade_diner_warm_flash(rgb: np.ndarray) -> Image.Image:
    """Clean full-color 35mm direct-flash club rescue (preserves natural color, no sepia/B&W)."""
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    denoised = cv2.bilateralFilter(bgr, d=7, sigmaColor=40, sigmaSpace=40)

    lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB).astype(np.float32)
    l_ch, a_ch, b_ch = cv2.split(lab)

    # Gently pull back extreme magenta/orange club LED cast while keeping true colors intact
    a_ch = np.clip(a_ch - (np.mean(a_ch) - 128.0) * 0.55, 0, 255)
    b_ch = np.clip(b_ch - (np.mean(b_ch) - 128.0) * 0.45, 0, 255)

    # Lift dark club shadows + balanced CLAHE for crisp faces without washing out blacks
    l_lifted = np.power(l_ch / 255.0, 0.74) * 255.0
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_clahe = clahe.apply(np.clip(l_lifted, 0, 255).astype(np.uint8)).astype(np.float32)
    l_final = np.clip(l_lifted * 0.50 + l_clahe * 0.50, 0, 255)

    # Normalize luminance range gently so highlights pop cleanly
    lo, hi = np.percentile(l_final, [2.0, 98.5])
    l_final = np.clip((l_final - lo) / max(1.0, hi - lo) * 245.0 + 6.0, 0, 255).astype(np.float32)

    merged = cv2.merge([l_final, a_ch, b_ch]).astype(np.uint8)
    clean_rgb = cv2.cvtColor(merged, cv2.COLOR_LAB2RGB)

    # Gentle saturation polish (1.12x) + crisp editorial micro-sharpen
    hsv = cv2.cvtColor(clean_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.12, 0, 255)
    vivid_rgb = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)

    blur = cv2.GaussianBlur(vivid_rgb, (0, 0), 1.25)
    sharp = cv2.addWeighted(vivid_rgb, 1.32, blur, -0.32, 0)
    return Image.fromarray(np.clip(sharp, 0, 255).astype(np.uint8))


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
    """Render the VNVNC ВСЕ СВОИ stained-glass + cybersigilism zine poster card."""
    canvas = _load_template(str(VSE_SVOI_TEMPLATE)).copy()

    # Exact double-bordered risograph window in the template: x=86..682, y=716..1186 -> inset cleanly
    win_w, win_h = 584, 456
    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), win_w / win_h)
    graded = _grade_paparazzi_bw(cropped).resize((win_w, win_h), Image.Resampling.LANCZOS)

    x0 = (CANVAS_W - win_w) // 2
    y0 = 722
    canvas.paste(graded.convert("RGBA"), (x0, y0))

    # Crisp thin black inner editorial rule around the photo
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((x0, y0, x0 + win_w - 1, y0 + win_h - 1), outline=(18, 16, 18, 255), width=2)

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _render_mcdonalds_card(photo: Image.Image) -> bytes:
    """Render the ВИНОВНИЦА И ТОЧКА retro red-and-gold diner editorial card (no arches)."""
    canvas = _load_template(str(MCDONALDS_TEMPLATE)).copy()

    # Wide 6:5 group-safe window (572x476) positioned at center_y=836 so Ronald's head/sunglasses
    # peek cleanly above the top-left while fries, Big Macs, and striped cups frame the edges.
    win_w, win_h = 572, 476
    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), win_w / win_h)
    graded = _grade_diner_warm_flash(cropped).resize((win_w, win_h), Image.Resampling.LANCZOS)

    _mount_polaroid_card(
        canvas,
        graded,
        center_y=836,
        mat_color=(255, 253, 248, 255),
        border_color=(218, 41, 28, 255),
        shadow_color=(85, 16, 12, 95),
    )

    # Hero «ВИНОВНИЦА И ТОЧКА.» crimson-and-gold oval emblem centered cleanly in top header
    emblem_raw = _load_rgba_resized(str(MCDONALDS_EMBLEM), (520, 520))
    bbox = emblem_raw.getbbox()
    emblem = emblem_raw.crop(bbox) if bbox else emblem_raw.copy()
    emblem.thumbnail((480, 275), Image.Resampling.LANCZOS)
    emb_w, emb_h = emblem.size
    emb_shadow = Image.new("RGBA", (emb_w + 24, emb_h + 24), (0, 0, 0, 0))
    emb_shadow.paste(
        Image.new("RGBA", (emb_w, emb_h), (70, 10, 8, 90)),
        (12, 16),
        mask=emblem.getchannel("A"),
    )
    emb_shadow = emb_shadow.filter(ImageFilter.GaussianBlur(7))

    emb_x = max(12, (CANVAS_W - emb_w) // 2)
    emb_y = max(16, 56 + (260 - emb_h) // 2)
    canvas.alpha_composite(emb_shadow, (emb_x - 12, emb_y - 12))
    canvas.alpha_composite(emblem, (emb_x, emb_y))

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _render_saint_p_card(photo: Image.Image) -> bytes:
    """Render the SAINT P Never Sleeps 2000s luxury glam editorial card in full color."""
    canvas = _load_template(str(SAINT_P_TEMPLATE)).copy()

    # Wide 6:5 group-safe window (572x476) keeping 100% of group width in clean rescued full color
    win_w, win_h = 572, 476
    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), win_w / win_h)
    graded = _grade_diner_warm_flash(cropped).resize((win_w, win_h), Image.Resampling.LANCZOS)

    _mount_polaroid_card(
        canvas,
        graded,
        center_y=808,
        mat_color=(255, 250, 253, 255),
        border_color=(255, 31, 143, 255),
        shadow_color=(82, 12, 54, 105),
    )

    # Hero iced-out SAINT P Never Sleeps 4K emblem centered cleanly in top champagne-satin header
    emblem_raw = _load_rgba_resized(str(SAINT_P_EMBLEM), (580, 580))
    bbox = emblem_raw.getbbox()
    emblem = emblem_raw.crop(bbox) if bbox else emblem_raw.copy()
    emblem.thumbnail((560, 320), Image.Resampling.LANCZOS)
    emb_w, emb_h = emblem.size
    emb_shadow = Image.new("RGBA", (emb_w + 24, emb_h + 24), (0, 0, 0, 0))
    emb_shadow.paste(
        Image.new("RGBA", (emb_w, emb_h), (74, 10, 48, 105)),
        (12, 16),
        mask=emblem.getchannel("A"),
    )
    emb_shadow = emb_shadow.filter(ImageFilter.GaussianBlur(7))

    emb_x = max(12, (CANVAS_W - emb_w) // 2)
    emb_y = max(16, 142 + (330 - emb_h) // 2)
    canvas.alpha_composite(emb_shadow, (emb_x - 12, emb_y - 12))
    canvas.alpha_composite(emblem, (emb_x, emb_y))

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _render_nightmare_card(photo: Image.Image, *, already_styled: bool = False) -> bytes:
    """Render the КОШМАР ПЕРЕД РОЖДЕСТВОМ Tim Burton framed card (hybrid AI or local fallback)."""
    canvas = _load_template(str(NIGHTMARE_TEMPLATE)).copy()

    # Exact ornate wrought-iron inner window in nightmare-local-frame.jpg:
    # x=144..625 (482px), y=422..1161 (740px). Inset cleanly by 4px with a crisp ink rule.
    win_x0, win_y0, win_w, win_h = 148, 426, 474, 730
    if already_styled:
        # AI Tim Burton portrait (3:4) fits cleanly inside the ornate gothic window
        fitted = ImageOps.fit(
            photo.convert("RGB"),
            (win_w, win_h),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.42),
        )
        canvas.paste(fitted.convert("RGBA"), (win_x0, win_y0))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle(
            (win_x0, win_y0, win_x0 + win_w - 1, win_y0 + win_h - 1),
            outline=(20, 21, 26, 255),
            width=2,
        )
    else:
        # Offline fallback: group-safe rescued full-color portrait mounted cleanly inside the window
        fb_w, fb_h = 560, 466
        cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), fb_w / fb_h)
        graded = _grade_diner_warm_flash(cropped).resize((fb_w, fb_h), Image.Resampling.LANCZOS)
        _mount_polaroid_card(
            canvas,
            graded,
            center_y=790,
            mat_color=(247, 244, 236, 255),
            border_color=(28, 26, 32, 255),
            shadow_color=(18, 16, 24, 115),
        )

    # Hero official 4K Russian emblem «КОШМАР ПЕРЕД РОЖДЕСТВОМ» centered cleanly inside top parchment arch
    emblem_raw = _load_rgba_resized(str(NIGHTMARE_EMBLEM), (520, 520))
    bbox = emblem_raw.getbbox()
    emblem = emblem_raw.crop(bbox) if bbox else emblem_raw.copy()
    emblem.thumbnail((476, 255), Image.Resampling.LANCZOS)
    emb_w, emb_h = emblem.size
    emb_shadow = Image.new("RGBA", (emb_w + 20, emb_h + 20), (0, 0, 0, 0))
    emb_shadow.paste(
        Image.new("RGBA", (emb_w, emb_h), (24, 18, 22, 85)),
        (10, 14),
        mask=emblem.getchannel("A"),
    )
    emb_shadow = emb_shadow.filter(ImageFilter.GaussianBlur(5))

    emb_x = max(12, (CANVAS_W - emb_w) // 2)
    emb_y = max(16, 98 + (260 - emb_h) // 2)
    canvas.alpha_composite(emb_shadow, (emb_x - 10, emb_y - 10))
    canvas.alpha_composite(emblem, (emb_x, emb_y))

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def render_guest_display_square(
    photo_bytes: bytes, *, theme_id: str = "mean-girls", already_styled: bool = False
) -> bytes:
    """Render a dedicated 1:1 LED display preview keeping guests fully visible above the bottom bar."""
    theme_id = theme_id.replace("_", "-").lower()
    photo = ImageOps.exif_transpose(Image.open(io.BytesIO(photo_bytes))).convert("RGB")
    photo.thumbnail((900, 900), Image.Resampling.LANCZOS)

    # Photobooth result screen draws the bottom CTA bar at y=99..128 on the 128x128 LED wall.
    # Fit the rescued full-width guest portrait cleanly into the upper 768x594 (128x99) safe area.
    safe_w, safe_h = 768, 594
    if already_styled:
        # Contain the full AI portrait inside the upper safe area so heads & Spiral Hill never crop on LED
        contained = ImageOps.contain(photo, (safe_w, safe_h), method=Image.Resampling.LANCZOS)
        bg_col = (8, 6, 12) if theme_id == "nightmare" else (8, 8, 10)
        canvas = Image.new("RGB", (768, 768), bg_col)
        canvas.paste(contained, ((safe_w - contained.width) // 2, (safe_h - contained.height) // 2))
        if theme_id == "nightmare":
            draw = ImageDraw.Draw(canvas)
            draw.rectangle((0, safe_h - 4, safe_w, safe_h), fill=(232, 184, 76))
        out = io.BytesIO()
        canvas.save(out, format="PNG")
        return out.getvalue()

    cropped = _group_safe_vertical_crop(np.asarray(photo, dtype=np.uint8), safe_w / safe_h)
    if theme_id == "mean-girls":
        graded = _grade_y2k_rose_duotone(cropped)
        bg_col = (12, 4, 9)
    elif theme_id == "mcdonalds":
        graded = _grade_diner_warm_flash(cropped)
        bg_col = (18, 4, 2)
    elif theme_id == "saint-p":
        graded = _grade_diner_warm_flash(cropped)
        bg_col = (8, 2, 6)
    elif theme_id == "nightmare":
        graded = _grade_diner_warm_flash(cropped)
        bg_col = (8, 6, 12)
    else:
        graded = _grade_paparazzi_bw(cropped)
        bg_col = (8, 8, 10)

    canvas = Image.new("RGB", (768, 768), bg_col)
    canvas.paste(graded.resize((safe_w, safe_h), Image.Resampling.LANCZOS), (0, 0))
    if theme_id == "mcdonalds":
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, safe_h - 4, safe_w, safe_h), fill=(255, 199, 44))
    elif theme_id == "saint-p":
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, safe_h - 4, safe_w, safe_h), fill=(255, 31, 143))
    elif theme_id == "nightmare":
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, safe_h - 4, safe_w, safe_h), fill=(232, 184, 76))
    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()


def render_guest_portrait(
    photo_bytes: bytes, *, theme_id: str = "twilight", already_styled: bool = False
) -> bytes:
    """Render an editorial offline portrait with low-light rescue and full-width group safety."""
    theme_id = theme_id.replace("_", "-").lower()
    photo = ImageOps.exif_transpose(Image.open(io.BytesIO(photo_bytes))).convert("RGB")
    photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

    if theme_id == "mean-girls" and MEAN_GIRLS_TEMPLATE.is_file():
        return _render_mean_girls_card(photo)
    if theme_id == "vse-svoi" and VSE_SVOI_TEMPLATE.is_file():
        return _render_vse_svoi_card(photo)
    if theme_id == "mcdonalds" and MCDONALDS_TEMPLATE.is_file():
        return _render_mcdonalds_card(photo)
    if theme_id == "saint-p" and SAINT_P_TEMPLATE.is_file():
        return _render_saint_p_card(photo)
    if theme_id == "nightmare" and NIGHTMARE_TEMPLATE.is_file():
        return _render_nightmare_card(photo, already_styled=already_styled)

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
