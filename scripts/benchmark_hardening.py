#!/usr/bin/env python3
"""Reproducible before/after benchmark comparing backup/pre-hardening-20261129 against HEAD.

Verifies 100% bit-for-bit / pixel-for-pixel equivalence BEFORE timing each kernel.

Note: For `_render_camera` in `"dither"` mode with an already-128x128 input frame,
the legacy implementation mutated `self._camera_frame` in place on the first render;
the hardened implementation preserves input immutability, so repeated renders of an
unresized 128x128 camera frame intentionally avoid that corruption.
"""

from __future__ import annotations

import importlib.util
import random
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from artifact.animation import idle_scenes as new_idle
from artifact.graphics import text_utils as tu
from artifact.graphics.fonts import pixel_font as new_font
from artifact.printing.label_layout import LabelLayoutEngine
from artifact.printing.raster import pack_1bit_raster

BASE_REF = "backup/pre-hardening-20261129"


def _load_git_module(rel_path: str, name: str):
    code = subprocess.check_output(["git", "show", f"{BASE_REF}:{rel_path}"], text=True)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(code)
        tmp_path = tf.name
    spec = importlib.util.spec_from_file_location(name, tmp_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    Path(tmp_path).unlink(missing_ok=True)
    return mod


def _make_anim(mod, cam: np.ndarray):
    a = mod.RotatingIdleAnimation.__new__(mod.RotatingIdleAnimation)
    a.state = mod.SceneState()
    a.teal = (0, 220, 200)
    a.pink = (255, 80, 180)
    a._effects = ["normal", "negative", "dither"]
    a._effect_index = 2
    a.entrance_confetti = []
    a.entrance_diamonds = [
        {"x": 20, "y": 25, "phase": 0, "scale": 0.8},
        {"x": 108, "y": 25, "phase": 1.5, "scale": 0.8},
    ]
    a.entrance_snow = [{"x": i * 2.5, "y": 100 + (i % 27), "speed": 0.2, "size": 1} for i in range(50)]
    a.flames = [[0] * 70 for _ in range(62)]
    a.snowflakes = [{"x": i % 128, "y": (i * 3) % 128, "speed": 1.0, "size": (i % 3) + 1} for i in range(150)]
    a._camera_frame = cam.copy()
    a._update_camera = lambda: None
    return a


def main() -> None:
    orig_label = _load_git_module("src/artifact/printing/label_layout.py", "orig_label_layout")
    orig_idle = _load_git_module("src/artifact/animation/idle_scenes.py", "orig_idle_scenes")
    orig_font = _load_git_module("src/artifact/graphics/fonts/pixel_font.py", "orig_pixel_font")

    rng = np.random.default_rng(42)
    print("=== 1. Thermal Raster Bit-Packing (Bit-Exact Verification + Benchmark) ===")
    lr_old = orig_label.LabelLayoutEngine()
    lr_new = LabelLayoutEngine()
    for desc, (w, h) in [
        ("IP-802 TSPL 464x800", (464, 800)),
        ("RP80 ESC/POS 576x1100", (576, 1100)),
        ("Non-mult-8 TSPL 467x800", (467, 800)),
    ]:
        bits = (rng.integers(0, 2, size=(h, w)) * 255).astype(np.uint8)
        img = Image.fromarray(bits, mode="L").convert("1", dither=Image.Dither.NONE)
        is_tspl = "TSPL" in desc
        fn_old = lr_old._image_to_tspl_commands if is_tspl else lr_old._image_to_escpos_raster
        fn_new = lr_new._image_to_tspl_commands if is_tspl else lr_new._image_to_escpos_raster

        out_old = fn_old(img)
        out_new = fn_new(img)
        assert out_old == out_new, f"Bit mismatch in {desc}!"

        t0 = time.perf_counter()
        for _ in range(5):
            fn_old(img)
        ms_old = (time.perf_counter() - t0) * 1000 / 5

        t0 = time.perf_counter()
        for _ in range(100):
            fn_new(img)
        ms_new = (time.perf_counter() - t0) * 1000 / 100
        print(f"  [BIT-EXACT] {desc:24s}: {ms_old:7.2f} ms -> {ms_new:7.4f} ms  ({ms_old / ms_new:7.1f}x)")

    print("\n=== 2. Active Idle Scenes & Hot Pixel Loops (Pixel-Exact Verification + Benchmark) ===")
    cam = rng.integers(0, 256, size=(480, 640, 3), dtype=np.uint8)

    # Isolated hot crop-fill resize loop
    a_old_tmp = _make_anim(orig_idle, cam)
    t0 = time.perf_counter()
    for _ in range(10):
        r_old = a_old_tmp._resize_camera_fill(cam)
    ms_old = (time.perf_counter() - t0) * 1000 / 10
    r_new = new_idle._resize_crop_fill_128(cam)
    assert np.array_equal(r_old, r_new)
    t0 = time.perf_counter()
    for _ in range(500):
        new_idle._resize_crop_fill_128(cam)
    ms_new = (time.perf_counter() - t0) * 1000 / 500
    print(f"  [PX-EXACT]  {'camera_resize_128x128':24s}: {ms_old:7.3f} ms -> {ms_new:7.4f} ms  ({ms_old / ms_new:7.1f}x)")

    saved_draw = tu.draw_text_bitmap
    for method in [
        "_render_vnvnc_entrance",
        "_render_camera",
        "_render_fire_silhouette",
        "_render_glitch_grid",
        "_render_starfield_3d",
        "_render_matrix_rain",
        "_render_neon_tunnel",
        "_render_fireplace",
        "_render_snowfall",
        "_render_dna_helix",
    ]:
        a_old = _make_anim(orig_idle, cam)
        a_new = _make_anim(new_idle, cam)
        a_old.state.scene_time = 12345.0
        a_new.state.scene_time = 12345.0
        b_old = np.zeros((128, 128, 3), dtype=np.uint8)
        b_new = np.zeros((128, 128, 3), dtype=np.uint8)

        tu.draw_text_bitmap = orig_font.draw_text_bitmap
        random.seed(999)
        getattr(a_old, method)(b_old)
        tu.draw_text_bitmap = saved_draw
        random.seed(999)
        getattr(a_new, method)(b_new)
        assert np.array_equal(b_old, b_new), f"Pixel mismatch in {method}!"

        tu.draw_text_bitmap = orig_font.draw_text_bitmap
        t0 = time.perf_counter()
        for _ in range(25):
            getattr(a_old, method)(b_old)
        ms_old = (time.perf_counter() - t0) * 1000 / 25
        tu.draw_text_bitmap = saved_draw

        t0 = time.perf_counter()
        for _ in range(200):
            getattr(a_new, method)(b_new)
        ms_new = (time.perf_counter() - t0) * 1000 / 200
        print(f"  [PX-EXACT]  {method:24s}: {ms_old:7.3f} ms -> {ms_new:7.4f} ms  ({ms_old / ms_new:7.1f}x)")


if __name__ == "__main__":
    main()
