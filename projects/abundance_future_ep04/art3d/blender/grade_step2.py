"""Ep01-style post grade for the Ep04 Step 2 test renders (review aid only).

Mirrors the default look of projects/magic_of_words_ep01_dialogue/tools/post_plates.py:grade()
(warm amber highlights, cooler umber/teal shadows, soft bloom on bright areas only, gentle
vignette, fine film grain) at 16:9. No text overlay, no dim-centre mask, no fx.

Usage (venv python):
    python art3d/blender/grade_step2.py [--step2 art3d/tests/step2]
Reads   <step2>/raw/T*.png
Writes  <step2>/T*.png + <step2>/grade_report.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
EP04 = HERE.parents[1]

GRADE = dict(exposure=1.03, contrast=1.085, sat=1.06, warm=0.08, cool=0.10,
             bloom=0.24, bloom_thr=0.82, vignette=0.45, grain=0.018, pivot=0.40)


def f32(im):
    return np.asarray(im.convert("RGB")).astype(np.float32) / 255.0


def u8(a):
    return Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8))


def blur_arr(a, radius):
    return f32(u8(np.clip(a, 0, 1)).filter(ImageFilter.GaussianBlur(radius)))


def grade(a, W, H, rng, exposure=1.03, contrast=1.085, sat=1.06, warm=0.08, cool=0.10,
          bloom=0.24, bloom_thr=0.82, vignette=0.45, grain=0.018, pivot=0.40):
    a = np.clip(a, 0, 1) * exposure
    W3 = np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lum = a @ W3
    br = np.clip((lum - bloom_thr) / (1.0 - bloom_thr), 0, 1)[..., None] * a
    if bloom > 0:
        k = W / 1080.0
        a = a + bloom * (0.30 * br + 0.75 * blur_arr(br, 16 * k) + 0.65 * blur_arr(br, 48 * k))
    a = pivot + (a - pivot) * contrast
    lum = (a @ W3)[..., None]
    a = lum + (a - lum) * sat
    hi = np.clip((lum - 0.46) / 0.38, 0, 1)
    lo = 1.0 - hi
    a = a * (1.0 + hi * warm * np.array([1.0, 0.12, -1.0], dtype=np.float32)
             + lo * cool * np.array([-0.30, 0.03, 1.0], dtype=np.float32))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W * 0.5) / (W * 0.593)) ** 2 + ((yy - H * 0.5) / (H * 0.526)) ** 2)
    v = 1.0 - vignette * np.clip((r - 0.38) / 1.0, 0, 1) ** 1.6
    a = a * v[..., None]
    if grain > 0:
        n = rng.normal(0.0, grain, (H, W, 1)).astype(np.float32)
        a = a + n * (0.35 + 0.65 * np.clip(lum, 0, 1))
    return np.clip(a, 0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--step2", default=str(EP04 / "art3d" / "tests" / "step2"))
    args = ap.parse_args()
    step2 = Path(args.step2).resolve()
    raw_dir = step2 / "raw"
    rng = np.random.default_rng(11)
    done = {}
    for src in sorted(raw_dir.glob("T*.png")):
        im = Image.open(src).convert("RGB")
        W, H = im.size
        out = grade(f32(im), W, H, rng, **GRADE)
        dst = step2 / src.name
        u8(out).save(dst, optimize=True)
        done[src.name] = {"size": [W, H], "raw_bytes": src.stat().st_size, "graded_bytes": dst.stat().st_size}
        print("graded", src.name, W, H)
    (step2 / "grade_report.json").write_text(json.dumps({
        "schema": 1, "grade": GRADE, "source": "Ep01 post_plates.py:grade() defaults at 16:9 (no dim mask / fx)",
        "files": done}, indent=2) + "\n", encoding="utf-8")
    print("WROTE", step2 / "grade_report.json")


if __name__ == "__main__":
    main()
