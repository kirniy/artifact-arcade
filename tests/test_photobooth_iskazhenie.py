import asyncio
import base64
import hashlib
from pathlib import Path
from unittest.mock import patch

from artifact.ai.caricature import CaricatureService, CaricatureStyle
from artifact.ai.iskazhenie import build_prompt
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY, PhotoboothMode
from artifact.modes.photobooth_themes import THEMES
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+yF9kAAAAASUVORK5CYII=')
ROOT = Path(__file__).resolve().parents[1]


def test_theme_routes_and_reference():
    theme = THEMES['iskazhenie']
    assert PHOTOBOOTH_MENU_REGISTRY['iskazhenie'] == theme.id
    assert (ROOT / 'assets/images/iskazhenie-eye.png').is_file()
    mode = PhotoboothMode.__new__(PhotoboothMode)
    mode._theme = theme
    mode.ai_style_key_override = None
    assert mode._get_caricature_styles() == (CaricatureStyle.PHOTOBOOTH_ISKAZHENIE_SQUARE, CaricatureStyle.PHOTOBOOTH_ISKAZHENIE)
    idle = RotatingIdleAnimation.__new__(RotatingIdleAnimation)
    idle._theme = theme
    with patch.dict('os.environ', {'PHOTOBOOTH_THEME': 'iskazhenie'}):
        assert idle._detect_idle_variant() == 'iskazhenie'
    idle.idle_variant = 'iskazhenie'
    assert idle._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]


def test_generation_uses_source_eye_and_no_overlay():
    class Fake:
        is_available = True
        async def generate_image(self, **kwargs):
            self.kwargs = kwargs
            return PNG
    fake = Fake()
    with patch('artifact.ai.caricature.get_gemini_client', return_value=fake):
        result = asyncio.run(CaricatureService().generate_caricature(b'original', style=CaricatureStyle.PHOTOBOOTH_ISKAZHENIE, extra_reference_images=[(b'eye', 'image/png')]))
    assert result is not None
    assert fake.kwargs['reference_photo'] == b'original'
    assert fake.kwargs['extra_reference_images'] == [(b'eye', 'image/png')]
    assert fake.kwargs['aspect_ratio'] == '9:16'
    prompt = fake.kwargs['prompt'].lower()
    for phrase in ('pixel art', 'exact real people count', 'recognizable original venue', 'keep faces completely clear', 'glossy spherical', 'no extra panels'):
        assert phrase in prompt


def test_info_strip_preserves_photo_and_club_night_date():
    import io
    from datetime import datetime, timezone, timedelta
    from PIL import Image
    mode = PhotoboothMode.__new__(PhotoboothMode)
    mode._theme = THEMES['iskazhenie']
    photo = Image.new('RGB', (864, 1536), (43, 84, 130))
    source = io.BytesIO(); photo.save(source, format='PNG')
    image = Image.open(io.BytesIO(mode._append_iskazhenie_info(source.getvalue(), datetime(2026, 11, 14, 3, 12, tzinfo=timezone(timedelta(hours=3)))))).convert('RGB')
    assert image.size[0] == photo.width and image.size[1] > photo.height
    assert image.crop((0, 0, *photo.size)).tobytes() == photo.tobytes()
    assert len(image.crop((0, photo.height, image.width, image.height)).getcolors(image.width * image.height)) > 2
