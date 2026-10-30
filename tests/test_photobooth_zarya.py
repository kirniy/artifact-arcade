import asyncio
import io
from pathlib import Path
from PIL import Image
from artifact.ai.caricature import CaricatureService, CaricatureStyle
from artifact.modes.photobooth import PhotoboothMode, get_configured_photobooth_modes
from artifact.modes.photobooth_themes import THEMES
from artifact.animation.idle_scenes import RotatingIdleAnimation, IdleScene


def test_zarya_is_separate_and_routes_assets(monkeypatch):
    monkeypatch.setenv('PHOTOBOOTH_THEME', 'zarya')
    monkeypatch.setenv('PHOTOBOOTH_MENU_MODES', 'zarya')
    monkeypatch.setenv('ARTIFACT_CLUB_THEME_SCHEDULE', 'off')
    assert THEMES['slavic_tales'].logo_filename == 'slaviccore-emblem.png'
    assert [m.theme_id_override for m in get_configured_photobooth_modes()] == ['zarya']
    mode = PhotoboothMode.__new__(PhotoboothMode); mode._theme = THEMES['zarya']; mode.ai_style_key_override = None
    mode._load_logo()
    assert len(mode._theme_reference_images) == 1
    assert mode._get_caricature_styles() == (CaricatureStyle.PHOTOBOOTH_ZARYA_SQUARE, CaricatureStyle.PHOTOBOOTH_ZARYA)
    idle = RotatingIdleAnimation.__new__(RotatingIdleAnimation); idle._theme = mode._theme; idle.idle_variant = idle._detect_idle_variant()
    assert idle.idle_variant == 'zarya'
    assert idle._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]
    idle._cv2_available = True; idle._load_cringe_circle_video()
    assert idle.cringe_circle_video_path.name == 'zarya-fans.mp4'



def test_zarya_prompt_and_photo_reach_client():
    out = io.BytesIO(); Image.new('RGB', (8, 16), 'white').save(out, 'PNG')
    class Client:
        is_available = True
        async def generate_image(self, **kwargs): self.kw = kwargs; return out.getvalue()
    client = Client(); service = CaricatureService.__new__(CaricatureService); service._client = client
    refs = [(b'emblem', 'image/png')]
    assert asyncio.run(service.generate_caricature(b'guest', style=CaricatureStyle.PHOTOBOOTH_ZARYA, extra_reference_images=refs))
    assert client.kw['reference_photo'] == b'guest' and client.kw['extra_reference_images'] == refs
    assert 'Render the exact ZARYA emblem from image 2 once' in client.kw['prompt']
    assert 'Preserve the exact original clothing' in client.kw['prompt']
    assert 'do not replace, beautify' in client.kw['prompt'].lower() and client.kw['aspect_ratio'] == '9:16'
