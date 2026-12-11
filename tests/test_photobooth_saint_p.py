"""Tests for the SAINT P Never Sleeps photobooth theme."""
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

from artifact.ai.caricature import CaricatureStyle
from artifact.ai.saint_p import build_prompt
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation
from artifact.graphics.fonts import load_font
from artifact.modes.club_theme_schedule import scheduled_theme
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY
from artifact.modes.photobooth_themes import THEMES
from artifact.utils.local_guest_portrait import render_guest_display_square, render_guest_portrait

ROOT = Path(__file__).resolve().parents[1]
MOSCOW = ZoneInfo("Europe/Moscow")


def test_saint_p_theme_registration_and_palette():
    theme = THEMES["saint-p"]
    assert theme.id == "saint-p"
    assert theme.event_name == "SAINT P"
    assert theme.theme_chrome == (255, 31, 143)
    assert theme.theme_red == (232, 200, 212)
    assert theme.theme_black == (8, 2, 6)
    assert theme.ticker_color == (255, 31, 143)
    assert theme.menu_color == (255, 31, 143)
    assert PHOTOBOOTH_MENU_REGISTRY["saint_p"] == "saint-p"
    assert PHOTOBOOTH_MENU_REGISTRY["saint-p"] == "saint-p"


def test_saint_p_ticker_labels_fit_48px():
    theme = THEMES["saint-p"]
    font = load_font("cyrillic")
    for label in (theme.ticker_idle, *theme.ticker_idle_cycle):
        w, _ = font.measure_text(label)
        assert w <= 48, f"Ticker label {label!r} measures {w}px (>48px)"


def test_saint_p_assets_and_manifest_integrity():
    theme = THEMES["saint-p"]
    manifest = json.loads((ROOT / "assets/idle/saint_p/manifest.json").read_text())
    assert manifest["theme"] == "saint-p"
    for rel, digest in manifest["files"].items():
        path = ROOT / rel
        assert path.is_file(), f"Missing asset: {rel}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    emblem = ROOT / "assets/images" / theme.logo_filename
    assert hashlib.sha256(emblem.read_bytes()).hexdigest() == theme.required_reference_sha256


def test_saint_p_ai_prompt_and_enums():
    prompt = build_prompt()
    assert "SAINT P Never Sleeps" in prompt
    assert "TOO GLAM TO GIVE A DAMN" in prompt
    assert "NO bright yellow" in prompt
    assert CaricatureStyle.PHOTOBOOTH_SAINT_P.value == "photobooth_saint_p"
    assert CaricatureStyle.PHOTOBOOTH_SAINT_P_SQUARE.value == "photobooth_saint_p_square"


def test_saint_p_local_guest_portrait_and_display_square():
    sample = Image.new("RGB", (640, 480), (90, 40, 110))
    buf = io.BytesIO()
    sample.save(buf, format="JPEG")
    photo_bytes = buf.getvalue()

    card_bytes = render_guest_portrait(photo_bytes, theme_id="saint-p")
    card = Image.open(io.BytesIO(card_bytes))
    assert card.size == (768, 1376)

    sq_bytes = render_guest_display_square(photo_bytes, theme_id="saint-p")
    sq = Image.open(io.BytesIO(sq_bytes))
    assert sq.size == (768, 768)


def test_saint_p_idle_animation_and_schedule(monkeypatch):
    monkeypatch.delenv("ARTIFACT_CLUB_THEME_SCHEDULE", raising=False)
    monkeypatch.setenv("PHOTOBOOTH_THEME", "saint-p")
    monkeypatch.setenv("PHOTOBOOTH_MENU_MODES", "saint_p")
    idle = RotatingIdleAnimation()
    assert idle.idle_variant == "saint_p"
    assert idle._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]
    assert idle.cringe_circle_video_path == ROOT / "assets/idle/saint_p/video/saint-p-fans.mp4"

    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", "saint-p-2026")
    assert scheduled_theme(datetime(2026, 12, 13, 6, 59, tzinfo=MOSCOW)) == "saint-p"
    assert scheduled_theme(datetime(2026, 12, 13, 7, 0, tzinfo=MOSCOW)) == "vse-svoi"
    assert scheduled_theme(datetime(2026, 12, 17, 0, 0, tzinfo=MOSCOW)) == "vse-svoi"
