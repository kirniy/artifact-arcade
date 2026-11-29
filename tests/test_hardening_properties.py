"""Property-based hardening tests (Hypothesis) covering bit-exact raster packing,
vectorized idle scene rendering, clock-skew/schedule invariants, upload spool
atomicity & retry fairness, offline receipt sequencing, and PrintManager idempotency.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import random
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st
from PIL import Image

from artifact.animation.idle_scenes import (
    RotatingIdleAnimation,
    SceneState,
    _resize_crop_fill_128,
    _resize_stretch_128,
)
from artifact.core.events import Event, EventBus, EventType
from artifact.graphics.fonts.pixel_font import draw_text_bitmap, load_font
from artifact.hardware.printer.ip802 import IP802Printer
from artifact.hardware.printer.rp80 import MockRP80ReceiptPrinter
from artifact.modes import club_theme_schedule, ticketscloud_theme_schedule
from artifact.printing.label_layout import LabelLayoutEngine
from artifact.printing.layout import Alignment, LayoutEngine
from artifact.printing.manager import PrintManager
from artifact.printing.photobooth_roll import PhotoboothRollReceiptGenerator
from artifact.printing.raster import pack_1bit_raster
from artifact.printing.wheel_prize_roll import WheelPrizeRollReceiptGenerator
from artifact.utils import party_exam_offline, s3_upload

MOSCOW = ZoneInfo("Europe/Moscow")
REPO_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Reference implementations (exact legacy loops) for bit/pixel-exact checks
# ---------------------------------------------------------------------------


def _legacy_pack_bitmap(
    img: Image.Image, *, tspl_polarity: bool = False, center_pad: bool = False
) -> tuple[bytes, int, int]:
    width, height = img.size
    if width % 8 != 0:
        new_width = (width // 8 + 1) * 8
        new_img = Image.new("1", (new_width, height), 1)
        offset = (new_width - width) // 2 if center_pad else 0
        new_img.paste(img, (offset, 0))
        img = new_img
        width = new_width
    bytes_per_line = width // 8
    out = bytearray()
    for y in range(height):
        for xb in range(bytes_per_line):
            byte_val = 0
            for bit in range(8):
                x = xb * 8 + bit
                if x < img.width and img.getpixel((x, y)) == 0:
                    byte_val |= 0x80 >> bit
            out.append(byte_val ^ 0xFF if tspl_polarity else byte_val)
    return bytes(out), bytes_per_line, height


def _legacy_resize_stretch(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    if h == 128 and w == 128:
        return frame
    resized = np.zeros((128, 128, 3), dtype=np.uint8)
    for y in range(128):
        for x in range(128):
            sy = min(int(y * h / 128), h - 1)
            sx = min(int(x * w / 128), w - 1)
            resized[y, x] = frame[sy, sx]
    return resized


def _legacy_resize_crop_fill(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    if h == 128 and w == 128:
        return frame
    scale = max(128 / w, 128 / h)
    new_w = int(w * scale)
    new_h = int(h * scale)
    crop_x = (new_w - 128) // 2
    crop_y = (new_h - 128) // 2
    out = np.zeros((128, 128, 3), dtype=np.uint8)
    for y in range(128):
        for x in range(128):
            sx = max(0, min(int((x + crop_x) / scale), w - 1))
            sy = max(0, min(int((y + crop_y) / scale), h - 1))
            out[y, x] = frame[sy, sx]
    return out


def _legacy_draw_text_bitmap(buffer, text, x, y, color, font, scale=1):
    if not text:
        return (0, 0)
    h, w = buffer.shape[:2]
    cursor_x = x
    for char in text:
        if char == " ":
            cursor_x += font.char_width * scale + font.spacing * scale
            continue
        glyph = font.get_glyph(char)
        if glyph is None:
            glyph = font.get_glyph(char.upper())
        if glyph is None:
            glyph = font.get_glyph("?")
        if glyph is None:
            cursor_x += font.char_width * scale + font.spacing * scale
            continue
        for row_idx, row in enumerate(glyph):
            for col_idx, pixel in enumerate(row):
                if pixel:
                    for sy in range(scale):
                        for sx in range(scale):
                            px = cursor_x + col_idx * scale + sx
                            py = y + row_idx * scale + sy
                            if 0 <= px < w and 0 <= py < h:
                                buffer[py, px] = color
        char_width = len(glyph[0]) if glyph else font.char_width
        cursor_x += char_width * scale + font.spacing * scale
    return (cursor_x - x - font.spacing * scale, font.char_height * scale)


# ---------------------------------------------------------------------------
# (a) Thermal bitmap packing: bit-exactness & dimension safety
# ---------------------------------------------------------------------------


@settings(max_examples=80, deadline=None)
@given(
    width=st.integers(min_value=0, max_value=67),
    height=st.integers(min_value=0, max_value=24),
    seed=st.integers(min_value=0, max_value=2**31 - 1),
    mode=st.sampled_from(["1", "L"]),
    tspl_polarity=st.booleans(),
    center_pad=st.booleans(),
)
def test_pack_1bit_raster_bit_exact_arbitrary_dims(
    width: int, height: int, seed: int, mode: str, tspl_polarity: bool, center_pad: bool
) -> None:
    if width == 0 or height == 0:
        img = Image.new(mode, (width, height), 1 if mode == "1" else 255)
    else:
        rng = np.random.default_rng(seed)
        if mode == "1":
            arr = (rng.integers(0, 2, size=(height, width)) * 255).astype(np.uint8)
            img = Image.fromarray(arr, mode="L").convert("1", dither=Image.Dither.NONE)
        else:
            arr = rng.integers(0, 256, size=(height, width), dtype=np.uint8)
            img = Image.fromarray(arr, mode="L")

    got = pack_1bit_raster(img, tspl_polarity=tspl_polarity, center_pad=center_pad)
    exp = _legacy_pack_bitmap(img, tspl_polarity=tspl_polarity, center_pad=center_pad)
    assert got == exp
    raw, bpl, h_out = got
    expected_bpl = (width + 7) // 8 if width > 0 else 0
    assert bpl == expected_bpl
    assert h_out == height
    assert len(raw) == expected_bpl * height


@pytest.mark.parametrize("pattern", ["all_black", "all_white", "checkerboard"])
@pytest.mark.parametrize("width", [1, 7, 8, 9, 15, 16, 33, 464, 576])
def test_label_renderer_and_printers_bit_exact_patterns(pattern: str, width: int) -> None:
    height = 17
    if pattern == "all_black":
        arr = np.zeros((height, width), dtype=np.uint8)
    elif pattern == "all_white":
        arr = np.full((height, width), 255, dtype=np.uint8)
    else:
        yy, xx = np.mgrid[0:height, 0:width]
        arr = (((xx + yy) % 2) * 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="L").convert("1", dither=Image.Dither.NONE)

    lr = LabelLayoutEngine()
    tspl = lr._image_to_tspl_commands(img)
    esc = lr._image_to_escpos_raster(img)
    ref_tspl_bytes, bpl, h = _legacy_pack_bitmap(img, tspl_polarity=True)
    ref_esc_bytes, _, _ = _legacy_pack_bitmap(img, tspl_polarity=False)

    assert f"BITMAP 0,0,{bpl},{h},0,".encode() + ref_tspl_bytes + b"\r\n" in tspl
    assert bytes([bpl & 0xFF, (bpl >> 8) & 0xFF, h & 0xFF, (h >> 8) & 0xFF]) + ref_esc_bytes in esc
    # Exact polarity duality: TSPL bitmap is bitwise complement of ESC/POS bitmap
    assert bytes(b ^ 0xFF for b in ref_esc_bytes) == ref_tspl_bytes

    # LayoutEngine (center alignment padding) and IP802Printer
    rr = LayoutEngine()
    rr_bytes = rr._image_to_raster(img, Alignment.CENTER)
    ref_center_bytes, _, _ = _legacy_pack_bitmap(img, tspl_polarity=False, center_pad=True)
    assert rr_bytes.endswith(ref_center_bytes)

    ip802 = IP802Printer.__new__(IP802Printer)
    ip802_bytes = ip802._image_to_raster(img)
    assert ip802_bytes.endswith(ref_esc_bytes)

    # PhotoboothRollReceiptGenerator & WheelPrizeRollReceiptGenerator
    roll_gen = PhotoboothRollReceiptGenerator()
    roll_cmd = roll_gen.image_to_escpos(img.convert("L"))
    assert roll_cmd.startswith(b"\x1b@\x1b3\x18\x1dv0\x00")
    assert roll_cmd.endswith(b"\x1b2\x1dV\x01")
    if width == 576:
        wheel_gen = WheelPrizeRollReceiptGenerator()
        wheel_cmd = wheel_gen.image_to_escpos(img.convert("L"))
        assert wheel_cmd.startswith(b"\x1b@\x1b3\x18\x1dv0\x00")
        assert wheel_cmd.endswith(b"\x1b2\x1bd\x04\x1dV\x01")


# ---------------------------------------------------------------------------
# (b) Vectorized idle_scenes & pixel_font: pixel-exactness & bounds-safety
# ---------------------------------------------------------------------------


def _make_lightweight_idle_anim(cam_frame: np.ndarray | None = None) -> RotatingIdleAnimation:
    anim = RotatingIdleAnimation.__new__(RotatingIdleAnimation)
    anim.state = SceneState()
    anim.teal = (0, 220, 200)
    anim.pink = (255, 80, 180)
    anim._effects = ["normal", "negative", "dither"]
    anim._effect_index = 2
    anim.entrance_confetti = []
    anim.entrance_diamonds = [
        {"x": 20, "y": 25, "phase": 0, "scale": 0.8},
        {"x": 108, "y": 25, "phase": 1.5, "scale": 0.8},
    ]
    anim.entrance_snow = [{"x": i * 2.5, "y": 100 + (i % 27), "speed": 0.2, "size": 1} for i in range(50)]
    anim.flames = [[0] * 70 for _ in range(62)]
    anim.snowflakes = [{"x": i % 128, "y": (i * 3) % 128, "speed": 1.0, "size": (i % 3) + 1} for i in range(150)]
    anim.hypercube_vertices = [
        [x, y, z, w] for w in (-1, 1) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)
    ]
    anim.hypercube_edges = [
        (i, j)
        for i in range(16)
        for j in range(i + 1, 16)
        if sum(abs(anim.hypercube_vertices[i][k] - anim.hypercube_vertices[j][k]) for k in range(4)) == 2
    ]
    anim._camera_frame = cam_frame
    anim._update_camera = lambda: None
    return anim


@settings(max_examples=40, deadline=None)
@given(
    h=st.integers(min_value=1, max_value=180),
    w=st.integers(min_value=1, max_value=180),
    seed=st.integers(min_value=0, max_value=2**31 - 1),
)
def test_resize_helpers_pixel_exact(h: int, w: int, seed: int) -> None:
    frame = np.random.default_rng(seed).integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    s_got = _resize_stretch_128(frame)
    s_exp = _legacy_resize_stretch(frame)
    assert s_got.shape == (128, 128, 3) and s_got.dtype == np.uint8
    assert np.array_equal(s_got, s_exp)

    c_got = _resize_crop_fill_128(frame)
    c_exp = _legacy_resize_crop_fill(frame)
    assert c_got.shape == (128, 128, 3) and c_got.dtype == np.uint8
    assert np.array_equal(c_got, c_exp)


@settings(max_examples=50, deadline=None)
@given(
    t_ms=st.floats(min_value=-1e9, max_value=1e9, allow_nan=False, allow_infinity=False),
    scene_method=st.sampled_from(
        [
            "_render_vnvnc_entrance",
            "_render_camera",
            "_render_fire_silhouette",
            "_render_neon_tunnel",
            "_render_glitch_grid",
            "_render_matrix_rain",
            "_render_starfield_3d",
            "_render_fireplace",
            "_render_snowfall",
            "_render_dna_helix",
            "_render_hypercube",
        ]
    ),
    effect_idx=st.integers(min_value=0, max_value=2),
)
def test_active_idle_scenes_bounds_and_immutability_for_arbitrary_timestamps(
    t_ms: float, scene_method: str, effect_idx: int
) -> None:
    cam = np.random.default_rng(7).integers(0, 256, size=(128, 128, 3), dtype=np.uint8)
    cam_snapshot = cam.copy()
    anim = _make_lightweight_idle_anim(cam)
    anim._effect_index = effect_idx
    anim.state.scene_time = t_ms
    buf = np.zeros((128, 128, 3), dtype=np.uint8)
    getattr(anim, scene_method)(buf)
    assert buf.shape == (128, 128, 3)
    assert buf.dtype == np.uint8
    # Vectorized camera effects must never mutate the shared camera_service buffer
    assert np.array_equal(cam, cam_snapshot)


@settings(max_examples=40, deadline=None)
@given(
    text=st.text(
        alphabet=st.sampled_from("VNVNC ABCXYZ 01239!? НАЖМИСТАРЗЕКЛОПЁ"),
        min_size=0,
        max_size=16,
    ),
    x=st.integers(min_value=-20, max_value=135),
    y=st.integers(min_value=-15, max_value=135),
    scale=st.integers(min_value=0, max_value=3),
)
def test_draw_text_bitmap_pixel_exact(text: str, x: int, y: int, scale: int) -> None:
    font = load_font("cyrillic")
    b1 = np.zeros((128, 128, 3), dtype=np.uint8)
    b2 = np.zeros((128, 128, 3), dtype=np.uint8)
    r1 = _legacy_draw_text_bitmap(b1, text, x, y, (200, 120, 255), font, scale)
    r2 = draw_text_bitmap(b2, text, x, y, (200, 120, 255), font, scale)
    assert r1 == r2
    assert np.array_equal(b1, b2)


# ---------------------------------------------------------------------------
# (c) Schedule / date selection & clock-skew resilience invariants
# ---------------------------------------------------------------------------


@settings(max_examples=80, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    epoch=st.integers(min_value=1750000000, max_value=1820000000),
    offset_hours=st.integers(min_value=-12, max_value=14),
    schedule_name=st.sampled_from(
        ["mean-girls-2026", "  MEAN-GIRLS-2026  ", "black-friday-2026", "project-x-2026"]
    ),
)
def test_club_theme_schedule_timezone_invariant(
    monkeypatch, epoch: int, offset_hours: int, schedule_name: str
) -> None:
    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", schedule_name)
    dt_utc = datetime.fromtimestamp(epoch, tz=timezone.utc)
    dt_alt = dt_utc.astimezone(timezone(timedelta(hours=offset_hours)))
    res_utc = club_theme_schedule.scheduled_theme(dt_utc)
    res_alt = club_theme_schedule.scheduled_theme(dt_alt)
    assert res_utc == res_alt
    assert res_utc in {"mean-girls", "black-friday", "project-x", "vse-svoi"}


def test_club_theme_schedule_rejects_naive_clock(monkeypatch) -> None:
    monkeypatch.setenv("ARTIFACT_CLUB_THEME_SCHEDULE", "mean-girls-2026")
    with pytest.raises(ValueError):
        club_theme_schedule.scheduled_theme(datetime(2026, 11, 28, 23, 30))


@settings(max_examples=80, deadline=None)
@given(
    epoch=st.integers(min_value=1760000000, max_value=1800000000),
    offset_hours=st.integers(min_value=-12, max_value=14),
    is_vse_svoi=st.booleans(),
)
def test_ticketscloud_select_theme_midnight_rollover_and_tz_invariance(
    epoch: int, offset_hours: int, is_vse_svoi: bool
) -> None:
    dt_utc = datetime.fromtimestamp(epoch, tz=timezone.utc)
    dt_alt = dt_utc.astimezone(timezone(timedelta(hours=offset_hours)))
    local = dt_utc.astimezone(MOSCOW)
    club_day = local.date() - timedelta(days=1) if local.hour < 7 else local.date()
    events = [{"id": "1", "date": club_day.isoformat(), "title": "ВСЕ СВОИ", "vse_svoi": is_vse_svoi}]

    r1 = ticketscloud_theme_schedule.select_theme(dt_utc, events, "mean-girls")
    r2 = ticketscloud_theme_schedule.select_theme(dt_alt, events, "mean-girls")
    assert r1 == r2
    in_window = local.hour >= 23 or local.hour < 7
    expected = "vse-svoi" if (in_window and is_vse_svoi) else "mean-girls"
    assert r1 == expected


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"version": 1, "events": ["not-a-dict"]},
        {"version": 1, "events": [{"date": "2026-11-29", "vse_svoi": "yes"}]},
        {"version": 1, "events": [{"date": "not-a-date", "vse_svoi": True}]},
    ],
)
def test_ticketscloud_event_feed_rejects_corrupt_cache_without_assert(tmp_path: Path, bad_payload: dict) -> None:
    cache = tmp_path / "club-events.json"
    cache.write_text(json.dumps(bad_payload), encoding="utf-8")
    feed = ticketscloud_theme_schedule.EventFeed(cache_path=cache)
    assert feed.snapshot() == []


def _load_clock_sync_module():
    spec = importlib.util.spec_from_file_location("clock_sync_prop", REPO_ROOT / "scripts/sync-clock-https.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_CLOCK_SYNC = _load_clock_sync_module()


@settings(max_examples=80, deadline=None)
@given(
    true_epoch=st.floats(min_value=1_700_000_000.0, max_value=1_900_000_000.0),
    obs1=st.floats(min_value=0.0, max_value=1000.0),
    obs2=st.floats(min_value=0.0, max_value=1000.0),
    now=st.floats(min_value=1000.0, max_value=2000.0),
    drift=st.floats(min_value=-9.5, max_value=9.5),
    outlier_offset=st.floats(min_value=50.0, max_value=1_000_000.0),
)
def test_clock_sync_agreed_time_invariants(
    true_epoch: float, obs1: float, obs2: float, now: float, drift: float, outlier_offset: float
) -> None:
    s_outlier = (true_epoch + outlier_offset - (now - obs1), obs1)
    s1 = (true_epoch - (now - obs1), obs1)
    s2 = (true_epoch + drift - (now - obs2), obs2)
    agreed = _CLOCK_SYNC.agreed_time([s_outlier, s1, s2], now)
    assert abs(agreed - (true_epoch + drift / 2.0)) < 1e-4


@settings(max_examples=50, deadline=None)
@given(
    year=st.integers(min_value=2024, max_value=2030),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),
    hour=st.integers(min_value=0, max_value=23),
    minute=st.integers(min_value=0, max_value=59),
)
def test_photobooth_roll_naive_timestamp_uses_moscow_tz(
    year: int, month: int, day: int, hour: int, minute: int
) -> None:
    gen = PhotoboothRollReceiptGenerator()
    naive_dt = datetime(year, month, day, hour, minute)
    parsed_dt = gen._parse_timestamp({"timestamp": naive_dt})
    parsed_str = gen._parse_timestamp({"timestamp": naive_dt.isoformat()})
    assert parsed_dt.tzinfo == MOSCOW
    assert parsed_dt.hour == hour and parsed_dt.minute == minute
    assert parsed_str == parsed_dt


@settings(max_examples=40, deadline=None)
@given(
    w=st.integers(min_value=1, max_value=2000),
    h=st.integers(min_value=1, max_value=2000),
    target_w=st.integers(min_value=1, max_value=600),
)
def test_photobooth_roll_fit_photo_never_zero_height(w: int, h: int, target_w: int) -> None:
    gen = PhotoboothRollReceiptGenerator()
    img = Image.new("RGB", (w, h), (120, 80, 40))
    fitted = gen._fit_photo(img, width=target_w)
    assert fitted.width == target_w
    assert fitted.height >= 1


# ---------------------------------------------------------------------------
# (d) Receipt numbering, backward clock-skew recovery, spool atomicity & idempotency
# ---------------------------------------------------------------------------


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    job_indices=st.lists(st.integers(min_value=0, max_value=9), min_size=1, max_size=25),
    future_skew_sec=st.integers(min_value=300, max_value=10_000_000),
)
def test_offline_cards_monotonic_idempotent_and_backward_clock_skew_recovery(
    monkeypatch, job_indices: list[int], future_skew_sec: int
) -> None:
    monkeypatch.setenv("ARTIFACT_KIOSK_DEVICE_ID", "pi-test-01")
    monkeypatch.setenv("ARTIFACT_KIOSK_DEVICE_SECRET", "s" * 32)
    base_ts = int(datetime(2026, 9, 19, 1, 0, tzinfo=MOSCOW).timestamp())

    with tempfile.TemporaryDirectory() as tmp:
        cards = party_exam_offline.OfflineCards(root=Path(tmp))
        alloc_id = "a" * 32
        cards.configure(
            {
                "scheme": party_exam_offline.SCHEME,
                "allocation_id": alloc_id,
                "device_id": "pi-test-01",
                "first_number": 100,
                "last_number": 200,
                "nights": list(party_exam_offline.NIGHTS),
            },
            device_id="pi-test-01",
        )

        seen_cards: dict[str, dict] = {}
        assigned_numbers: list[int] = []
        for idx in job_indices:
            job_id = f"{idx:032x}"
            card = cards.reserve(job_id, issued_at=base_ts)
            if job_id in seen_cards:
                # Replaying same job_id MUST return identical number and claim_url
                assert card == seen_cards[job_id]
            else:
                seen_cards[job_id] = card
                assigned_numbers.append(card["student_number"])

        # Strict contiguous monotonic sequence with zero duplicates
        assert assigned_numbers == list(range(100, 100 + len(seen_cards)))
        assert cards.remaining() == 101 - len(seen_cards)

        # Simulate backward NTP clock jump after defer() under a future-skewed clock
        first_job_id = f"{job_indices[0]:032x}"
        portrait = Path(tmp) / "p.png"
        portrait.write_bytes(b"png")
        cards.ready(first_job_id, portrait)
        due_before = cards.due(now=base_ts)
        assert any(j["job_id"] == first_job_id for j in due_before)

        # Defer when system clock is falsely far in the future
        monkeypatch.setattr(party_exam_offline.time, "time", lambda: float(base_ts + future_skew_sec))
        cards.defer(due_before[0], RuntimeError("offline"))

        # Now NTP steps clock backward to real base_ts -> job MUST NOT be stranded!
        due_after_step_back = cards.due(now=float(base_ts))
        assert any(j["job_id"] == first_job_id for j in due_after_step_back)


@pytest.mark.parametrize("bad_num,bad_ts", [(-1, 100), (2**32, 100), (1, -1), (1, 2**32)])
def test_offline_encode_token_rejects_out_of_range_uint32(bad_num: int, bad_ts: int) -> None:
    with pytest.raises(ValueError, match="INVALID_OFFLINE_TOKEN_FIELDS"):
        party_exam_offline.encode_token(bad_num, bad_ts, "dev-1", "k" * 24)


@settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    n_locked=st.integers(min_value=1, max_value=4),
    n_unlocked=st.integers(min_value=1, max_value=4),
    limit=st.integers(min_value=0, max_value=5),
)
def test_s3_upload_spool_atomic_and_fair_limit_under_locks(
    monkeypatch, n_locked: int, n_unlocked: int, limit: int
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        spool_dir = Path(tmp)
        monkeypatch.setattr(s3_upload, "UPLOAD_SPOOL_DIR", spool_dir)
        monkeypatch.setattr(s3_upload, "_upload_redirect_html", lambda sid, url: True)
        monkeypatch.setattr(s3_upload, "refresh_public_photo_manifest", lambda prefix="photobooth": True)
        from artifact.telegram import events as tg_events

        recorded_events: list[tuple[str, dict]] = []
        monkeypatch.setattr(
            tg_events,
            "append_bot_event",
            lambda event_type, payload: recorded_events.append((event_type, payload)) or "test-evt",
        )
        uploaded_keys: list[str] = []

        def fake_upload(local_path, s3_key, content_type, **kwargs):
            uploaded_keys.append(s3_key)
            return subprocess.CompletedProcess([], 0, b"", b"")

        monkeypatch.setattr(s3_upload, "_upload_local_path_to_s3", fake_upload)

        # Create n_locked + n_unlocked spool jobs; seed one with a stale 0-byte file first
        # to verify _create_pending_upload atomically heals truncated payloads.
        locked_names = [f"photobooth_20261129_00000{i}_aaaa000{i}.jpg" for i in range(n_locked)]
        unlocked_names = [f"photobooth_20261129_00001{i}_bbbb000{i}.jpg" for i in range(n_unlocked)]

        for fname in locked_names + unlocked_names:
            f_path, _ = s3_upload._pending_paths("photobooth", fname)
            f_path.write_bytes(b"")  # stale truncated 0-byte payload
            pending = s3_upload._create_pending_upload(
                b"REAL_JPEG_BYTES",
                prefix="photobooth",
                filename=fname,
                extension="jpg",
                content_type="image/jpeg",
                s3_key=f"artifact/photobooth/{fname}",
                short_id=fname.rsplit("_", 1)[-1].split(".")[0],
            )
            assert Path(pending.file_path).read_bytes() == b"REAL_JPEG_BYTES"

        # Hold locks on locked_names using separate open descriptors (cross-descriptor flock)
        import contextlib

        with contextlib.ExitStack() as stack:
            for fname in locked_names:
                acquired = stack.enter_context(s3_upload._upload_job_lock("photobooth", fname, blocking=True))
                assert acquired
            stats = s3_upload.retry_pending_uploads(prefix="photobooth", limit=limit)

        expected = min(limit, n_unlocked)
        assert stats["retried"] == expected
        assert stats["succeeded"] == expected
        assert stats["failed"] == 0
        # No stray hidden temp files left behind
        assert not list((spool_dir / "photobooth").glob(".*"))


@settings(max_examples=30, deadline=None)
@given(
    issue_sequence=st.lists(st.integers(min_value=1, max_value=6), min_size=1, max_size=20),
)
def test_print_manager_idempotent_dedup_and_mutation_safety(issue_sequence: list[int]) -> None:
    async def _run_scenario() -> None:
        bus = EventBus()
        printer = MockRP80ReceiptPrinter()
        await printer.connect()
        manager = PrintManager(bus, printer=printer, mock=True)
        printed_keys: list[str] = []

        async def fake_print(receipt) -> bool:
            printed_keys.append(str(len(printed_keys)))
            return True

        manager._print_receipt = fake_print
        manager._broadcast_to_telegram = lambda mode_name, data: asyncio.sleep(0)

        # Avoid real font/QR overhead by stubbing receipt generation while exercising real
        # PrintManager claim/queue/complete/release/idempotency machinery.
        from artifact.printing.spiderverse_quest_roll import SpiderverseQuestRollReceipt

        class DummyGen:
            def generate_receipt(self, mode_name, data):
                return SpiderverseQuestRollReceipt(b"RAW", b"PNG", (0, 0, 1, 1))

        import artifact.printing.manager as pm_mod

        orig_gen = pm_mod.SpiderverseQuestRollReceiptGenerator
        pm_mod.SpiderverseQuestRollReceiptGenerator = DummyGen
        try:
            await manager.start()
            for num in issue_sequence:
                payload = {
                    "type": "spiderverse_quest",
                    "issue_id": f"issue-{num}",
                    "quest_start_url": "https://t.me/vnvncbattlebot?start=spiderquest",
                }
                manager.queue_print_sync(payload)
                # Mutate caller dict immediately after enqueue: MUST NOT leak _pending_print_keys!
                payload["issue_id"] = "mutated-by-caller"
                payload.pop("type", None)

            await manager._queue.join()
            await manager.stop()
        finally:
            pm_mod.SpiderverseQuestRollReceiptGenerator = orig_gen

        assert len(printed_keys) == len(set(issue_sequence))
        assert manager._pending_print_keys == set()

    asyncio.run(_run_scenario())


def test_pixel_font_cache_tracks_in_place_glyph_mutation() -> None:
    from artifact.graphics.fonts.pixel_font import PixelFont

    font = PixelFont(name="mut", char_height=2, char_width=2, spacing=1, glyphs={"A": [[1, 0], [0, 1]]})
    b1 = np.zeros((8, 8, 3), dtype=np.uint8)
    draw_text_bitmap(b1, "A", 0, 0, (255, 255, 255), font, scale=1)
    assert tuple(b1[0, 0]) == (255, 255, 255)

    # Mutate glyph list in place via get_glyph() -> cache MUST reflect new pixels
    font.get_glyph("A")[0][0] = 0
    b2 = np.zeros((8, 8, 3), dtype=np.uint8)
    draw_text_bitmap(b2, "A", 0, 0, (255, 255, 255), font, scale=1)
    assert tuple(b2[0, 0]) == (0, 0, 0)
    assert tuple(b2[1, 1]) == (255, 255, 255)


def test_atomic_write_bytes_respects_umask_and_existing_mode(tmp_path: Path) -> None:
    import os

    target = tmp_path / "private.json"
    old_umask = os.umask(0o077)
    try:
        s3_upload._atomic_write_bytes(target, b"{}")
        assert (target.stat().st_mode & 0o777) == 0o600
    finally:
        os.umask(old_umask)

    # Replacing an existing 0o600 file under a looser umask preserves 0o600
    s3_upload._atomic_write_bytes(target, b'{"ok":true}')
    assert (target.stat().st_mode & 0o777) == 0o600
    assert target.read_bytes() == b'{"ok":true}'
