import asyncio
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from artifact.ai.black_friday import build_prompt, generate_black_friday
from artifact.modes.club_theme_schedule import scheduled_theme
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY, PhotoboothMode, get_configured_photobooth_modes
from artifact.modes.photobooth_themes import THEMES
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation

ROOT = Path(__file__).resolve().parents[1]
MOSCOW = ZoneInfo('Europe/Moscow')


def test_weekend_boundary_and_timezones(monkeypatch):
    monkeypatch.setenv('ARTIFACT_CLUB_THEME_SCHEDULE', 'black-friday-2026')
    assert scheduled_theme(datetime(2026, 11, 21, 23, 59, tzinfo=MOSCOW)) == 'black-friday'
    assert scheduled_theme(datetime(2026, 11, 22, 6, 59, 59, tzinfo=MOSCOW)) == 'black-friday'
    assert scheduled_theme(datetime(2026, 11, 22, 7, tzinfo=MOSCOW)) == 'vse-svoi'
    assert scheduled_theme(datetime(2026, 11, 22, 4, tzinfo=timezone.utc)) == 'vse-svoi'
    assert scheduled_theme(datetime(2026, 11, 22, 23, tzinfo=MOSCOW)) == 'vse-svoi'


def test_theme_reference_routing_and_idle(monkeypatch):
    theme=THEMES['black-friday']
    assert hashlib.sha256((ROOT/'assets/images/black-friday-wordmark.png').read_bytes()).hexdigest()==theme.required_reference_sha256
    assert PHOTOBOOTH_MENU_REGISTRY['black_friday']==theme.id
    monkeypatch.setenv('ARTIFACT_CLUB_THEME_SCHEDULE', '')
    monkeypatch.setenv('PHOTOBOOTH_THEME', 'black-friday')
    monkeypatch.setenv('PHOTOBOOTH_MENU_MODES', 'black_friday')
    modes=get_configured_photobooth_modes()
    assert len(modes)==1 and modes[0].theme_id_override=='black-friday'
    mode=PhotoboothMode.__new__(PhotoboothMode);mode._theme=theme;mode.ai_style_key_override=None
    assert [s.value for s in mode._get_caricature_styles()] == ['photobooth_black_friday_square','photobooth_black_friday']
    mode._load_logo();assert len(mode._theme_reference_images)==1
    idle=RotatingIdleAnimation.__new__(RotatingIdleAnimation);idle._theme=theme;idle.idle_variant=idle._detect_idle_variant()
    assert idle.idle_variant=='black_friday' and idle._build_idle_scene_playlist()==[IdleScene.CRINGE_CIRCLE_VIDEO]
    assert (ROOT/'assets/idle/black_friday/video'/theme.idle_video_filename).is_file()


def test_generation_uses_photo_and_brand():
    class Fake:
        async def generate_image(self, **kwargs): self.kwargs=kwargs; return b'result'
    f=Fake(); assert asyncio.run(generate_black_friday(f,b'guest',[(b'logo','image/png')]))==b'result'
    assert f.kwargs['reference_photo']==b'guest' and f.kwargs['extra_reference_images']==[(b'logo','image/png')]
    assert '2D' in f.kwargs['prompt'] and 'faces' in f.kwargs['prompt'] and 'venue' in f.kwargs['prompt']
