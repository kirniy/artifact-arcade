"""Tests for the КОШМАР ПЕРЕД РОЖДЕСТВОМ (Nightmare Before Christmas) hybrid AI photobooth theme."""
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from artifact.ai.caricature import CaricatureStyle
from artifact.ai.client import VALID_IMAGE_GENERATION_MODELS
from artifact.ai.nightmare import build_prompt
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation
from artifact.graphics.fonts import load_font
from artifact.modes.club_theme_schedule import scheduled_theme
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY
from artifact.modes.photobooth_themes import THEMES
from artifact.utils.local_guest_portrait import render_guest_display_square, render_guest_portrait

ROOT = Path(__file__).resolve().parents[1]
MOSCOW = ZoneInfo("Europe/Moscow")


def test_nightmare_theme_registration_and_palette():
    theme = THEMES["nightmare"]
    assert theme.id == "nightmare"
    assert theme.event_name == "КОШМАР"
    assert theme.theme_chrome == (232, 184, 76)
    assert theme.theme_red == (214, 38, 42)
    assert theme.theme_black == (8, 6, 12)
    assert theme.ticker_color == (232, 184, 76)
    assert theme.menu_color == (232, 184, 76)
    assert PHOTOBOOTH_MENU_REGISTRY["nightmare"] == "nightmare"


def test_nightmare_vertex_models_supported():
    assert "gemini-3.1-flash-lite-image" in VALID_IMAGE_GENERATION_MODELS
    assert "gemini-nano-banana-3" in VALID_IMAGE_GENERATION_MODELS
    assert "gemini-3.1-flash-image" in VALID_IMAGE_GENERATION_MODELS
    assert "gemini-3-pro-image" in VALID_IMAGE_GENERATION_MODELS


def test_nightmare_ticker_labels_fit_48px():
    theme = THEMES["nightmare"]
    font = load_font("cyrillic")
    for label in (theme.ticker_idle, *theme.ticker_idle_cycle):
        w, _ = font.measure_text(label)
        assert w <= 48, f"Ticker label {label!r} measures {w}px (>48px)"


def test_nightmare_assets_and_manifest_integrity():
    theme = THEMES["nightmare"]
    manifest = json.loads((ROOT / "assets/idle/nightmare/manifest.json").read_text())
    assert manifest["theme"] == "nightmare"
    for rel, digest in manifest["files"].items():
        path = ROOT / rel
        assert path.is_file(), f"Missing asset: {rel}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    emblem = ROOT / "assets/images" / theme.logo_filename
    assert hashlib.sha256(emblem.read_bytes()).hexdigest() == theme.required_reference_sha256


def test_nightmare_ai_prompt_and_enums():
    prompt = build_prompt()
    assert "Tim Burton" in prompt
    assert "Nightmare Before Christmas" in prompt
    assert "STRICTLY NO text" in prompt
    assert CaricatureStyle.PHOTOBOOTH_NIGHTMARE.value == "photobooth_nightmare"
    assert CaricatureStyle.PHOTOBOOTH_NIGHTMARE_SQUARE.value == "photobooth_nightmare_square"


def test_nightmare_hybrid_framed_and_fallback_cards():
    sample = Image.new("RGB", (640, 854), (40, 48, 72))
    buf = io.BytesIO()
    sample.save(buf, format="JPEG")
    photo_bytes = buf.getvalue()

    ai_card = Image.open(io.BytesIO(render_guest_portrait(photo_bytes, theme_id="nightmare", already_styled=True)))
    assert ai_card.size == (768, 1376)

    fb_card = Image.open(io.BytesIO(render_guest_portrait(photo_bytes, theme_id="nightmare", already_styled=False)))
    assert fb_card.size == (768, 1376)

    sq = Image.open(io.BytesIO(render_guest_display_square(photo_bytes, theme_id="nightmare", already_styled=True)))
    assert sq.size == (768, 768)


def test_nightmare_idle_animation_and_schedule(monkeypatch):
    monkeypatch.delenv("ARTIFACT_CLUB_THEME_SCHEDULE", raising=False)
    monkeypatch.setenv("PHOTOBOOTH_THEME", "nightmare")
    monkeypatch.setenv("PHOTOBOOTH_MENU_MODES", "nightmare")
    idle = RotatingIdleAnimation()
    assert idle.idle_variant == "nightmare"
    assert idle._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]
    assert idle.cringe_circle_video_path == ROOT / "assets/idle/nightmare/video/nightmare-fans.mp4"

    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", "nightmare-2026")
    assert scheduled_theme(datetime(2026, 12, 20, 6, 59, tzinfo=MOSCOW)) == "nightmare"
    assert scheduled_theme(datetime(2026, 12, 20, 7, 0, tzinfo=MOSCOW)) == "vse-svoi"
    assert scheduled_theme(datetime(2026, 12, 24, 0, 0, tzinfo=MOSCOW)) == "vse-svoi"
