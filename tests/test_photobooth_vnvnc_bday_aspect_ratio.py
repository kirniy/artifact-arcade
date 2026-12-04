import asyncio
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from artifact.ai.caricature import (
    CaricatureService,
    CaricatureStyle,
    VNVNC_BDAY_SQUARE_VARIATIONS,
    VNVNC_BDAY_VARIATIONS,
)
from artifact.animation.idle_scenes import IdleScene, RotatingIdleAnimation
from artifact.modes.photobooth_themes import THEMES


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+yF9kAAAAASUVORK5CYII="
)


class FakeGeminiClient:
    def __init__(self) -> None:
        self.is_available = True
        self.calls = []

    async def generate_image(self, **kwargs):
        self.calls.append(kwargs)
        return PNG_1X1


def test_vnvnc_bday_label_style_requests_vertical_9_16(monkeypatch) -> None:
    fake_client = FakeGeminiClient()
    monkeypatch.setattr("artifact.ai.caricature.get_gemini_client", lambda: fake_client)

    service = CaricatureService()
    asyncio.run(
        service.generate_caricature(
            reference_photo=b"fake-jpeg",
            style=CaricatureStyle.PHOTOBOOTH_VNVNC_BDAY,
            personality_context="TEST WEEKDAY TEST TIME",
        )
    )

    assert fake_client.calls[0]["aspect_ratio"] == "9:16"


def test_vnvnc_bday_display_style_requests_square_1_1(monkeypatch) -> None:
    fake_client = FakeGeminiClient()
    monkeypatch.setattr("artifact.ai.caricature.get_gemini_client", lambda: fake_client)

    service = CaricatureService()
    asyncio.run(
        service.generate_caricature(
            reference_photo=b"fake-jpeg",
            style=CaricatureStyle.PHOTOBOOTH_VNVNC_BDAY_SQUARE,
            personality_context="TEST WEEKDAY TEST TIME",
        )
    )

    assert fake_client.calls[0]["aspect_ratio"] == "1:1"


def test_vnvnc_bday_has_only_the_two_approved_light_variations() -> None:
    assert len(VNVNC_BDAY_VARIATIONS) == 2
    assert len(VNVNC_BDAY_SQUARE_VARIATIONS) == 2
    prompts = "\n".join(VNVNC_BDAY_VARIATIONS + VNVNC_BDAY_SQUARE_VARIATIONS)
    assert "RAP GOD" not in prompts
    assert "Pure black void only" not in prompts


def test_vnvnc_bday_idle_uses_supplied_theme_video(monkeypatch) -> None:
    monkeypatch.setenv("PHOTOBOOTH_THEME", "vnvnc-bday")
    manager = RotatingIdleAnimation.__new__(RotatingIdleAnimation)
    manager._theme = THEMES["vnvnc-bday"]
    manager.idle_variant = "vnvnc_bday"
    manager.idle_title = "VNVNC B'DAY"
    manager.idle_lcd_prefix = "B'DAY"
    manager.state = type(
        "State",
        (),
        {"current_scene": IdleScene.CRINGE_CIRCLE_VIDEO, "scene_time": 0},
    )()

    assert manager._detect_idle_variant() == "vnvnc_bday"
    assert manager._build_idle_scene_playlist() == [IdleScene.CRINGE_CIRCLE_VIDEO]
    assert manager._build_variant_scene_titles()[IdleScene.CRINGE_CIRCLE_VIDEO] == "VNVNC B'DAY"
    assert "RAP GOD" not in " ".join(manager._build_variant_scene_titles().values())

    manager._cv2_available = True
    manager.cringe_circle_video_path = None
    manager._load_cringe_circle_video()
    assert manager.cringe_circle_video_path is not None
    assert manager.cringe_circle_video_path.name == "vnvnc-bday-fans.mp4"
    assert manager.cringe_circle_video_path.exists()
