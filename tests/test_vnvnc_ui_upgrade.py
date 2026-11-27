"""Regression tests for the 128x128 VNVNC Classic pixel UI upgrade and Mean Girls boot hook."""

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation
from artifact.graphics.vnvnc_ui import (
    draw_chasing_border,
    draw_neon_plasma_bg,
    draw_radial_ring,
    draw_vnvnc_classic_logo,
    load_vnvnc_classic_sprite,
)
from artifact.modes.manager import ModeInfo, ModeManager
from artifact.modes.photobooth import PhotoboothMode, PhotoboothState
from artifact.modes.photobooth_themes import THEMES
from artifact.utils.s3_upload import generate_qr_image

ROOT = Path(__file__).resolve().parents[1]


def test_vnvnc_classic_sprite_loads_with_crimson_border():
    sprite = load_vnvnc_classic_sprite(44)
    assert sprite is not None
    assert sprite.shape == (44, 44, 3)
    assert sprite.dtype == np.uint8
    # Top border must be vivid crimson red
    assert int(sprite[0, 22, 0]) > 200
    assert int(sprite[0, 22, 1]) < 60
    # Interior must contain crisp white VNVNC strokes
    assert np.count_nonzero((sprite[:, :, 0] > 220) & (sprite[:, :, 1] > 220) & (sprite[:, :, 2] > 220)) > 200


def test_upgraded_photobooth_screens_and_qr_decode():
    theme = THEMES["mean-girls"]
    pb = PhotoboothMode.__new__(PhotoboothMode)
    pb._theme = theme
    pb.THEME_CHROME = theme.theme_chrome
    pb.THEME_RED = theme.theme_red
    pb.THEME_BLACK = theme.theme_black
    pb.TICKER_COLOR = theme.ticker_color or theme.theme_chrome
    pb._state = PhotoboothState()
    pb._time_in_phase = 5200.0

    buf = np.zeros((128, 128, 3), dtype=np.uint8)

    pb._render_ready(buf)
    assert buf.max() > 200

    pb._state.countdown = 2
    pb._state.countdown_timer = 0.85
    pb._render_countdown(buf)
    cd_start = buf.copy()
    buf[:] = 0
    pb._state.countdown_timer = 0.25
    pb._render_countdown(buf)
    assert not np.array_equal(cd_start, buf), "Countdown ring must visibly animate in seconds"

    pb._render_waiting_screen(buf)
    assert buf.max() > 200

    pb._state.waiting_finish_timer = 0.4
    pb._state.waiting_finish_from_seconds = 80
    pb._render_waiting_screen(buf)
    assert buf.max() > 200

    # Photo result view
    pb._state.result_view = "photo"
    pb._state.ai_display_frame = np.full((128, 128, 3), 60, dtype=np.uint8)
    pb._render_result(buf)
    assert buf.max() > 200

    # QR result view must decode 100% of production short URLs at native 128x128
    detector = cv2.QRCodeDetector()
    test_urls = [
        "https://vnvnc.ru/gallery/photobooth",
        *(f"https://vnvnc.ru/p/mg{idx:02d}x9a{idx % 7}" for idx in range(32)),
    ]
    for qr_url in test_urls:
        pb._state.result_view = "qr"
        pb._state.qr_url = qr_url
        pb._state.qr_image = generate_qr_image(qr_url)  # default 60x60 inverted
        pb._render_result(buf)
        decoded, _, _ = detector.detectAndDecode(buf)
        assert decoded == qr_url, f"Failed to decode {qr_url!r} at native 128x128"


def test_mean_girls_idle_and_manager_screens_render():
    theme = THEMES["mean-girls"]
    idle = RotatingIdleAnimation.__new__(RotatingIdleAnimation)
    idle._theme = theme
    idle.idle_variant = "mean_girls"
    idle.state = SimpleNamespace(scene_time=1500.0, time=1500.0)
    buf = np.zeros((128, 128, 3), dtype=np.uint8)
    idle._draw_cringe_overlay(buf, IdleScene.CRINGE_CIRCLE_VIDEO)
    assert buf.max() > 200

    mgr = ModeManager.__new__(ModeManager)
    mgr._time_in_state = 2500.0
    mgr._selector_frame = None
    mgr._mode_order = ["photobooth"]
    mgr._selected_index = 0
    mgr._registered_modes = {
        "photobooth": ModeInfo(
            cls=PhotoboothMode,
            name="photobooth",
            display_name="MEAN GIRLS",
            icon="camera",
            style="arcade",
            description="ФОТОБУДКА",
            enabled=True,
        )
    }
    mgr._get_mode_color = lambda m: theme.theme_chrome
    mgr._render_fallback_gradient = lambda b, t: b.__setitem__(slice(None), (14, 4, 18))
    mgr._render_mode_select(buf)
    assert buf.max() > 200

    mgr._time_in_state = 3000.0
    mgr._render_printing(buf)
    assert buf.max() > 200

    mgr._time_in_state = 9500.0
    mgr._render_printing(buf)
    assert buf.max() > 200


def test_autopull_has_mean_girls_boot_activation():
    text = (ROOT / "scripts/autopull.sh").read_text()
    assert "ensure_mean_girls_activation" in text
    assert "activate-mean-girls-photobooth.sh" in text
    assert "activate-vse-svoi-photobooth.sh" in text
    assert "202611280700" in text


def test_mean_girls_cutoff_schedule_switches_to_vse_svoi_saturday_7am_msk(monkeypatch):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    from artifact.modes.club_theme_schedule import scheduled_theme

    msk = ZoneInfo("Europe/Moscow")
    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", "mean-girls-2026")
    assert scheduled_theme(datetime(2026, 11, 27, 23, 59, tzinfo=msk)) == "mean-girls"
    assert scheduled_theme(datetime(2026, 11, 28, 6, 59, 59, tzinfo=msk)) == "mean-girls"
    assert scheduled_theme(datetime(2026, 11, 28, 7, 0, 0, tzinfo=msk)) == "vse-svoi"
    assert scheduled_theme(datetime(2026, 11, 28, 4, 0, 0, tzinfo=timezone.utc)) == "vse-svoi"
    assert scheduled_theme(datetime(2026, 11, 28, 23, 0, 0, tzinfo=msk)) == "vse-svoi"


def test_luxury_local_guest_portraits_for_mean_girls_and_vse_svoi():
    import io
    from PIL import Image
    from artifact.utils.local_guest_portrait import render_guest_portrait

    raw = io.BytesIO()
    Image.new("RGB", (800, 600), (160, 40, 120)).save(raw, format="JPEG")
    for theme_id in ("mean-girls", "vse-svoi"):
        out = render_guest_portrait(raw.getvalue(), theme_id=theme_id)
        img = Image.open(io.BytesIO(out))
        assert img.size == (768, 1376), theme_id
        assert img.mode == "RGB"
