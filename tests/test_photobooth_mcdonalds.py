"""Tests for the ВИНОВНИЦА И ТОЧКА (McDonald's) photobooth theme."""
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from artifact.ai.caricature import CaricatureStyle
from artifact.ai.mcdonalds import build_prompt
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation
from artifact.graphics.fonts import load_font
from artifact.modes.club_theme_schedule import scheduled_theme
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY, PhotoboothMode
from artifact.modes.photobooth_themes import THEMES
from artifact.utils.local_guest_portrait import render_guest_display_square, render_guest_portrait

ROOT = Path(__file__).resolve().parents[1]
MOSCOW = ZoneInfo("Europe/Moscow")


def test_mcdonalds_theme_registration_and_palette():
    theme = THEMES["mcdonalds"]
    assert theme.id == "mcdonalds"
    assert theme.event_name == "ВИНОВНИЦА И ТОЧКА"
    assert theme.theme_chrome == (255, 199, 44)
    assert theme.theme_red == (218, 41, 28)
    assert theme.theme_black == (18, 4, 2)
    assert theme.ticker_color == (255, 199, 44)
    assert theme.menu_color == (255, 199, 44)
    assert PHOTOBOOTH_MENU_REGISTRY["mcdonalds"] == "mcdonalds"


def test_mcdonalds_ticker_labels_fit_48px():
    theme = THEMES["mcdonalds"]
    font = load_font("cyrillic")
    for label in (theme.ticker_idle, *theme.ticker_idle_cycle):
        w, _ = font.measure_text(label)
        assert w <= 48, f"Ticker label {label!r} measures {w}px (>48px)"


def test_mcdonalds_assets_and_manifest_integrity():
    theme = THEMES["mcdonalds"]
    manifest = json.loads((ROOT / "assets/idle/mcdonalds/manifest.json").read_text())
    assert manifest["theme"] == "mcdonalds"
    for rel, digest in manifest["files"].items():
        path = ROOT / rel
        assert path.is_file(), f"Missing asset: {rel}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    emblem = ROOT / "assets/images" / theme.logo_filename
    assert hashlib.sha256(emblem.read_bytes()).hexdigest() == theme.required_reference_sha256


def test_mcdonalds_ai_prompt_forbids_arches_and_uses_emblem():
    prompt = build_prompt()
    assert "ВИНОВНИЦА И ТОЧКА" in prompt
    assert "Golden Arches" in prompt
    assert "NEVER" in prompt
    assert CaricatureStyle.PHOTOBOOTH_MCDONALDS.value == "photobooth_mcdonalds"
    assert CaricatureStyle.PHOTOBOOTH_MCDONALDS_SQUARE.value == "photobooth_mcdonalds_square"


def test_mcdonalds_local_guest_portrait_and_display_square():
    sample = Image.new("RGB", (640, 480), (90, 40, 70))
    buf = io.BytesIO()
    sample.save(buf, format="JPEG")
    photo_bytes = buf.getvalue()

    card_bytes = render_guest_portrait(photo_bytes, theme_id="mcdonalds")
    card = Image.open(io.BytesIO(card_bytes))
    assert card.size == (768, 1376)

    sq_bytes = render_guest_display_square(photo_bytes, theme_id="mcdonalds")
    sq = Image.open(io.BytesIO(sq_bytes))
    assert sq.size == (768, 768)


def test_mcdonalds_idle_animation_and_schedule(monkeypatch):
    monkeypatch.setenv("PHOTOBOOTH_THEME", "mcdonalds")
    monkeypatch.setenv("PHOTOBOOTH_MENU_MODES", "mcdonalds")
    idle = RotatingIdleAnimation()
    assert idle.idle_variant == "mcdonalds"
    assert idle._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]
    assert idle.cringe_circle_video_path == ROOT / "assets/idle/mcdonalds/video/mcdonalds-fans.mp4"

    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", "mcdonalds-2026")
    assert scheduled_theme(datetime(2026, 12, 5, 23, 0, tzinfo=MOSCOW)) == "mcdonalds"
    assert scheduled_theme(datetime(2026, 12, 7, 7, 0, tzinfo=MOSCOW)) == "vse-svoi"
    assert scheduled_theme(datetime(2026, 12, 10, 0, 0, tzinfo=MOSCOW)) is None
