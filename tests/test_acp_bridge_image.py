"""Tests for the Tailscale/local Gemini ACP bridge image provider."""

import asyncio
import base64
import io
import json
from unittest.mock import patch

from PIL import Image

from artifact.ai import acp_bridge_image
from artifact.ai.client import GeminiClient


def _sample_png(color=(245, 5, 246)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


def test_acp_bridge_config_and_url_validation(monkeypatch, tmp_path):
    token_file = tmp_path / "bridge.token"
    token_file.write_text("secret-test-token\n", encoding="utf-8")
    monkeypatch.delenv("GEMINI_ACP_BRIDGE_TOKEN", raising=False)
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_TOKEN_FILE", str(token_file))
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_URL", "http://100.87.144.4:18791")
    monkeypatch.setenv("ARTIFACT_IMAGE_PROVIDER", "acp_bridge")

    assert acp_bridge_image.is_configured() is True
    client = GeminiClient.__new__(GeminiClient)
    client._image_generation_provider = "acp_bridge"
    assert client.is_available is True
    assert client.image_generation_model == "gemini-nano-banana-2.1"

    # Non-tailnet plaintext HTTP must be rejected
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_URL", "http://example.com:18791")
    assert acp_bridge_image.is_configured() is False


def test_acp_bridge_parses_real_steps_content_response(monkeypatch):
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_URL", "http://100.87.144.4:18791")
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_TOKEN", "tok-123")
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_TIMEOUT", "not-a-number")  # must not crash

    out_png = _sample_png((10, 200, 100))
    body_bytes = json.dumps(
        {
            "id": "int_test",
            "status": "completed",
            "steps": [
                {
                    "type": "model_output",
                    "content": [
                        {
                            "type": "image",
                            "data": base64.b64encode(out_png).decode("ascii"),
                            "mime_type": "image/png",
                        }
                    ],
                }
            ],
        }
    ).encode("utf-8")
    captured = {}

    class FakeContent:
        async def iter_chunked(self, _n):
            yield body_bytes

    class FakeResp:
        status = 200
        content = FakeContent()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class FakeSession:
        def __init__(self, **kwargs):
            captured["session_kwargs"] = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def post(self, url, headers=None, json=None, allow_redirects=True):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            captured["allow_redirects"] = allow_redirects
            return FakeResp()

    with patch("artifact.ai.acp_bridge_image.aiohttp.ClientSession", FakeSession):
        result = asyncio.run(
            acp_bridge_image.generate_image(
                prompt="Mean Girls portrait",
                reference_photo=_sample_png((200, 50, 50)),
                photo_mime_type="image/jpeg",
                aspect_ratio="9:16",
                image_size="1K",
                extra_reference_images=[(_sample_png((255, 0, 255)), "image/png")],
            )
        )

    assert result == out_png
    assert captured["url"] == "http://100.87.144.4:18791/v1beta/interactions"
    assert captured["headers"] == {"Authorization": "Bearer tok-123"}
    assert captured["allow_redirects"] is False
    assert captured["session_kwargs"]["trust_env"] is False
    assert captured["json"]["store"] is False


def test_acp_bridge_corrupt_reference_returns_none(monkeypatch):
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_URL", "http://100.87.144.4:18791")
    monkeypatch.setenv("GEMINI_ACP_BRIDGE_TOKEN", "tok-123")
    res = asyncio.run(acp_bridge_image.generate_image("test", reference_photo=b"not-an-image"))
    assert res is None
