"""Keyless Gemini image generation via the local/Tailscale ACP bridge."""

from __future__ import annotations

import asyncio
import base64
import io
import ipaddress
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

import aiohttp
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

MODEL = "gemini-nano-banana-2.1"
DEFAULT_BRIDGE_URL = "http://100.87.144.4:18791"
DEFAULT_TOKEN_FILE = Path(__file__).resolve().parents[3] / "data/private/gemini-acp-bridge.token"
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_RESPONSE_JSON_BYTES = 36 * 1024 * 1024
TAILSCALE_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def _load_bridge_token() -> str:
    env_token = os.getenv("GEMINI_ACP_BRIDGE_TOKEN", "").strip()
    if env_token:
        return env_token
    token_path = Path(os.getenv("GEMINI_ACP_BRIDGE_TOKEN_FILE", str(DEFAULT_TOKEN_FILE)))
    try:
        if token_path.is_file():
            return token_path.read_text(encoding="utf-8").strip()
    except OSError:
        pass
    return ""


def _validate_bridge_url(raw_url: str) -> Optional[str]:
    url = raw_url.strip().rstrip("/")
    if not url:
        return None
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        return None
    if parsed.scheme == "http":
        host = parsed.hostname
        if host != "localhost":
            try:
                ip = ipaddress.ip_address(host)
            except ValueError:
                return None
            if not (ip.is_loopback or ip in TAILSCALE_CGNAT):
                return None
    return url


def is_configured() -> bool:
    """Return True when the ACP bridge URL and bearer token are available."""
    url = _validate_bridge_url(os.getenv("GEMINI_ACP_BRIDGE_URL", DEFAULT_BRIDGE_URL))
    return bool(url and _load_bridge_token())


def active_model() -> str:
    return os.getenv("GEMINI_ACP_BRIDGE_MODEL", MODEL).strip() or MODEL


def _parse_timeout(raw: str, default: float = 95.0) -> float:
    try:
        val = float(raw)
        if val != val:  # NaN
            return default
        return max(15.0, min(300.0, val))
    except (TypeError, ValueError):
        return default


def _encode_reference(raw: bytes, mime_hint: str, is_subject: bool) -> tuple[str, str]:
    """Bound reference image dimensions for fast uplink over Tailscale without altering framing."""
    with Image.open(io.BytesIO(raw)) as source:
        transposed = ImageOps.exif_transpose(source)
        limit = 1024 if is_subject else 768
        transposed.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        has_alpha = transposed.mode in ("RGBA", "LA") or (
            transposed.mode == "P" and "transparency" in transposed.info
        )
        if not is_subject and has_alpha and "png" in (mime_hint or "").lower():
            transposed.convert("RGBA").save(out, format="PNG", optimize=True)
            mime = "image/png"
        else:
            transposed.convert("RGB").save(out, format="JPEG", quality=86)
            mime = "image/jpeg"
    return base64.b64encode(out.getvalue()).decode("ascii"), mime


def _extract_image_b64(data: Any) -> Optional[str]:
    """Extract base64 image data from either `outputs[]` or `steps[].content[]`."""
    if not isinstance(data, dict):
        return None

    # 1. Direct `outputs` list (Interactions API spec)
    outputs = data.get("outputs")
    if isinstance(outputs, list):
        for item in outputs:
            if isinstance(item, dict) and item.get("type") == "image" and isinstance(item.get("data"), str):
                return item["data"]

    # 2. Local bridge `make_interaction_response` format: `steps[].content[]`
    steps = data.get("steps")
    if isinstance(steps, list):
        for step in reversed(steps):
            if not isinstance(step, dict):
                continue
            content = step.get("content")
            if not isinstance(content, list):
                continue
            for item in content:
                if isinstance(item, dict) and item.get("type") == "image" and isinstance(item.get("data"), str):
                    return item["data"]
    return None


def _decode_and_verify_image(b64_data: str) -> Optional[bytes]:
    raw_img = base64.b64decode(b64_data)
    if len(raw_img) > MAX_IMAGE_BYTES:
        logger.error("ACP bridge image exceeds size cap (%d bytes)", len(raw_img))
        return None
    with Image.open(io.BytesIO(raw_img)) as img:
        img.verify()
    return raw_img


async def generate_image(
    prompt: str,
    reference_photo: Optional[bytes] = None,
    photo_mime_type: str = "image/jpeg",
    aspect_ratio: str = "1:1",
    image_size: str = "1K",
    style: Optional[str] = None,
    extra_reference_images: Optional[list[tuple[bytes, str]]] = None,
) -> Optional[bytes]:
    """Generate an image via the Tailscale/local Gemini ACP bridge."""
    base_url = _validate_bridge_url(os.getenv("GEMINI_ACP_BRIDGE_URL", DEFAULT_BRIDGE_URL))
    token = _load_bridge_token()
    if not base_url or not token:
        logger.error("ACP bridge image provider not configured (invalid URL or missing token)")
        return None

    model = active_model()
    full_prompt = f"{style}. {prompt}" if style else prompt
    total_timeout = _parse_timeout(os.getenv("GEMINI_ACP_BRIDGE_TIMEOUT", "120"))

    def _build_payload() -> dict[str, Any]:
        input_items: list[dict[str, str]] = [{"type": "text", "text": full_prompt}]
        refs: list[tuple[bytes, str, bool]] = []
        if reference_photo:
            refs.append((reference_photo, photo_mime_type, True))
        for img_bytes, mime_hint in extra_reference_images or []:
            if img_bytes:
                refs.append((img_bytes, mime_hint, False))
        for raw, mime_hint, is_subject in refs:
            b64_data, final_mime = _encode_reference(raw, mime_hint, is_subject)
            input_items.append({"type": "image", "data": b64_data, "mime_type": final_mime})
        return {
            "model": model,
            "store": False,
            "response_format": {
                "type": "image",
                "aspect_ratio": aspect_ratio,
                "image_size": image_size or "1K",
                "mime_type": "image/jpeg",
            },
            "input": input_items,
        }

    try:
        payload = await asyncio.to_thread(_build_payload)
    except Exception as exc:
        logger.error("ACP bridge reference encoding failed (%s)", type(exc).__name__)
        return None

    endpoint = f"{base_url}/v1beta/interactions"
    timeout = aiohttp.ClientTimeout(total=total_timeout, connect=5.0)
    t0 = time.monotonic()

    try:
        async with aiohttp.ClientSession(trust_env=False, timeout=timeout) as session:
            async with session.post(
                endpoint,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
                allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    logger.error("ACP bridge image HTTP %s", resp.status)
                    return None
                chunks: list[bytes] = []
                total_bytes = 0
                async for chunk in resp.content.iter_chunked(65536):
                    total_bytes += len(chunk)
                    if total_bytes > MAX_RESPONSE_JSON_BYTES:
                        logger.error("ACP bridge response exceeded size cap")
                        return None
                    chunks.append(chunk)
                data = json.loads(b"".join(chunks).decode("utf-8"))
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.error("ACP bridge image request failed (%s)", type(exc).__name__)
        return None

    b64_data = _extract_image_b64(data)
    if not b64_data:
        logger.error("ACP bridge response contained no image output")
        return None

    try:
        raw_img = await asyncio.to_thread(_decode_and_verify_image, b64_data)
    except Exception as exc:
        logger.error("ACP bridge image decode failed (%s)", type(exc).__name__)
        return None

    if raw_img is not None:
        logger.info(
            "ACP bridge image generated (%s, %d bytes) in %.2fs",
            model,
            len(raw_img),
            time.monotonic() - t0,
        )
    return raw_img
