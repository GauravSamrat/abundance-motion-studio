"""Build the reusable Khatpat backgrounds, prop and two-scene reuse test (M3).

Run from the repository root:
    py -3.11 scripts/make_khatpat_scenes.py

Writes:
    assets/library/env_khatpat_lab_01/      (bg.png + asset.json)
    assets/library/env_khatpat_terrace_02/  (bg.png + asset.json)
    assets/library/prop_khatpat_orb_01/     (orb.png + asset.json)
    projects/khatpat_test/scene_01_lab.json
    projects/khatpat_test/scene_02_terrace.json

Both scenes reference the exact same character asset ids
(``chr_ratta_01`` and ``chr_khurach_01``) from assets/library/. Deterministic.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import library  # noqa: E402
from validator import validate_project  # noqa: E402

W, H = 1080, 1920
PROJECT_DIR = ROOT / "projects" / "khatpat_test"
CREATED = "2026-12-29"


# --------------------------------------------------------------------------- helpers
def rgba(hex_text: str, alpha: int = 255):
    value = hex_text.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


def gradient_v(w, h, stops):
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        mask = (ys >= p0) & (ys <= p1)
        if not mask.any():
            continue
        t = ((ys[mask] - p0) / max(1e-9, p1 - p0))[:, None]
        for ch in range(3):
            arr[mask, :, ch] = c0[ch] + (c1[ch] - c0[ch]) * t
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def add_glow(base, cx, cy, radius, colour, strength, power=2.0):
    """Additive-feel soft radial glow, computed only inside its bounding box."""
    w, h = base.size
    reach = radius * 1.9
    x0, x1 = max(0, int(cx - reach)), min(w, int(cx + reach) + 1)
    y0, y1 = max(0, int(cy - reach)), min(h, int(cy + reach) + 1)
    if x1 <= x0 or y1 <= y0:
        return base
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / float(radius)
    a = np.clip(np.exp(-(d * d) * power * 1.5) - math.exp(-(1.9 * 1.9) * power * 1.5), 0.0, None)
    peak = float(a.max())
    if peak <= 0:
        return base
    patch = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    patch[..., 0], patch[..., 1], patch[..., 2] = colour
    patch[..., 3] = np.clip(a / peak * strength * 255.0, 0, 255).astype(np.uint8)
    region = base.crop((x0, y0, x1, y1))
    base.paste(Image.alpha_composite(region, Image.fromarray(patch, "RGBA")), (x0, y0))
    return base


def rr(d, box, radius, fill=None, outline=None, width=0, ss=2):
    d.rounded_rectangle([int(round(v * ss)) for v in box], radius=int(round(radius * ss)),
                        fill=fill, outline=outline, width=int(round(width * ss)) if width else 0)


def el(d, box, fill=None, outline=None, width=0, ss=2):
    d.ellipse([int(round(v * ss)) for v in box], fill=fill, outline=outline,
              width=int(round(width * ss)) if width else 0)


def pl(d, pts, fill, ss=2):
    d.polygon([(int(round(x * ss)), int(round(y * ss))) for x, y in pts], fill=fill)


def ln(d, pts, fill, width, ss=2):
    d.line([(int(round(x * ss)), int(round(y * ss))) for x, y in pts], fill=fill,
           width=max(1, int(round(width * ss))), joint="curve")


# --------------------------------------------------------------------------- lab background
def draw_lab():
    base = gradient_v(W, H, [(0.0, (8, 32, 38)), (0.45, (18, 62, 68)),
                             (0.82, (24, 74, 76)), (1.0, (16, 44, 48))])
    base = add_glow(base, 540, 860, 800, (46, 190, 200), 0.22)
    base = add_glow(base, 540, 560, 480, (255, 196, 130), 0.24)

    shapes = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(shapes)
    for x in (180, 360, 540, 720, 900):
        ln(d, [(x, 96), (x, 1180)], (4, 20, 24, 50), 2)
    ln(d, [(0, 1180), (W, 1180)], (4, 20, 24, 40), 2)
    rr(d, (0, 0, W, 92), 0, (7, 26, 31, 255))
    rr(d, (0, 86, W, 97), 0, (245, 229, 195, 55))

    # round porthole window
    cx, cy, r = 886, 520, 150
    el(d, (cx - r - 18, cy - r - 18, cx + r + 18, cy + r + 18), (8, 26, 30, 255))
    el(d, (cx - r - 16, cy - r - 16, cx + r + 16, cy + r + 16), (245, 229, 195, 255))
    el(d, (cx - r, cy - r, cx + r, cy + r), (8, 26, 30, 255))
    el(d, (cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8), (16, 62, 86, 255))
    el(d, (cx - r + 22, cy - r + 22, cx + r - 22, cy + r - 22), (42, 140, 150, 255))
    el(d, (cx - 62, cy - 78, cx + 22, cy + 6), (128, 224, 218, 90))
    el(d, (cx + 22, cy - 40, cx + 50, cy - 12), (245, 229, 195, 235))
    for sx, sy in ((-72, -42), (38, -94), (66, 44), (-30, 64), (-96, 20)):
        el(d, (cx + sx - 3, cy + sy - 3, cx + sx + 3, cy + sy + 3), (245, 229, 195, 225))
    ln(d, [(cx, cy - r), (cx, cy + r)], (8, 26, 30, 255), 9)
    ln(d, [(cx - r, cy), (cx + r, cy)], (8, 26, 30, 255), 9)
    ln(d, [(cx, cy - r), (cx, cy + r)], (245, 229, 195, 255), 5)
    ln(d, [(cx - r, cy), (cx + r, cy)], (245, 229, 195, 255), 5)
    el(d, (cx - 14, cy - 14, cx + 14, cy + 14), (245, 229, 195, 255), (8, 26, 30, 255), 4)
    rr(d, (700, 668, 1072, 694), 10, (8, 26, 30, 255))
    rr(d, (700, 664, 1072, 686), 9, (215, 190, 147, 255))
    rr(d, (724, 684, 1048, 700), 5, (8, 26, 30, 90))

    # shelf with jars and books
    rr(d, (50, 742, 394, 762), 6, (8, 26, 30, 255))
    rr(d, (54, 740, 390, 755), 5, (138, 92, 58, 255))
    rr(d, (58, 740, 386, 746), 3, (224, 176, 116, 255))
    rr(d, (72, 774, 372, 790), 5, (4, 18, 22, 80))
    rr(d, (88, 650, 152, 742), 18, (60, 233, 244, 100), (8, 26, 30, 255), 4)
    rr(d, (94, 680, 146, 738), 14, (60, 233, 244, 170))
    rr(d, (82, 634, 158, 656), 8, (245, 229, 195, 255), (8, 26, 30, 255), 4)
    el(d, (106, 692, 116, 702), (255, 255, 255, 150))
    el(d, (128, 714, 134, 720), (255, 255, 255, 130))
    rr(d, (178, 604, 254, 742), 16, (201, 86, 42, 255), (8, 26, 30, 255), 4)
    rr(d, (184, 612, 198, 734), 5, (238, 138, 76, 170))
    rr(d, (196, 656, 238, 704), 7, (245, 229, 195, 255))
    rr(d, (206, 668, 228, 674), 3, (201, 86, 42, 255))
    rr(d, (206, 684, 222, 690), 3, (44, 44, 122, 255))
    rr(d, (184, 592, 248, 612), 7, (13, 11, 36, 255))
    rr(d, (280, 712, 356, 742), 4, (44, 44, 122, 255), (8, 26, 30, 255), 3)
    rr(d, (288, 684, 350, 712), 4, (245, 229, 195, 255), (8, 26, 30, 255), 3)
    rr(d, (284, 660, 344, 684), 4, (201, 86, 42, 255), (8, 26, 30, 255), 3)
    ln(d, [(292, 726), (344, 726)], (245, 229, 195, 200), 3)
    ln(d, [(298, 698), (338, 698)], (44, 44, 122, 200), 3)
    ln(d, [(294, 672), (332, 672)], (245, 229, 195, 200), 3)

    # pinned orb blueprint
    rr(d, (744, 816, 1026, 1122), 12, (8, 26, 30, 255))
    rr(d, (742, 812, 1022, 1116), 12, (245, 229, 195, 255))
    rr(d, (754, 824, 1010, 1104), 7, (12, 39, 54, 255))
    for gx in range(778, 1000, 36):
        ln(d, [(gx, 832), (gx, 1096)], (60, 233, 244, 35), 1.2)
    for gy in range(848, 1100, 36):
        ln(d, [(762, gy), (1002, gy)], (60, 233, 244, 35), 1.2)
    c2x, c2y = 882, 946
    for radius, wd, colour in ((64, 5, (60, 233, 244, 235)), (42, 3, (166, 247, 251, 200)),
                               (16, 4, (245, 229, 195, 235))):
        el(d, (c2x - radius, c2y - radius, c2x + radius, c2y + radius), None, colour, wd)
    el(d, (c2x - 74, c2y - 26, c2x + 74, c2y + 26), None, (60, 233, 244, 170), 3)
    ln(d, [(c2x - 102, c2y), (c2x - 74, c2y)], (60, 233, 244, 170), 2)
    ln(d, [(c2x + 74, c2y), (c2x + 102, c2y)], (60, 233, 244, 170), 2)
    ln(d, [(c2x, c2y - 64), (c2x, c2y - 96)], (60, 233, 244, 170), 2)
    ln(d, [(c2x + 98, c2y - 98), (c2x + 98, c2y - 42)], (60, 233, 244, 120), 2)
    ln(d, [(c2x + 90, c2y - 76), (c2x + 106, c2y - 76)], (60, 233, 244, 160), 2)
    for bx, by in ((c2x - 64, c2y), (c2x + 64, c2y), (c2x, c2y - 16), (c2x, c2y + 16)):
        el(d, (bx - 5, by - 5, bx + 5, by + 5), (245, 229, 195, 235))
    rr(d, (776, 1040, 988, 1080), 5, None, (60, 233, 244, 120), 2)
    for i, wdt in enumerate((150, 112, 72)):
        rr(d, (788, 1050 + i * 10, 788 + wdt, 1054 + i * 10), 2, (245, 229, 195, 110))
    for tx, ty in ((786, 806), (978, 806)):
        rr(d, (tx - 34, ty - 9, tx + 34, ty + 10), 3, (233, 217, 184, 225))

    # workbench
    pl(d, [(0, 1570), (W, 1570), (W, 1660), (0, 1660)], (104, 68, 46, 255))
    rr(d, (0, 1570, W, 1582), 0, (227, 181, 126, 200))
    for gy in (1604, 1632):
        ln(d, [(0, gy), (W, gy)], (66, 40, 26, 70), 2)
    for hx in (120, 390, 660, 930):
        el(d, (hx - 46, 1612, hx + 46, 1618), (66, 40, 26, 60))
    pl(d, [(0, 1660), (W, 1660), (W, 1714), (0, 1714)], (201, 145, 90, 255))
    ln(d, [(0, 1660), (W, 1660)], (8, 26, 30, 255), 5)
    rr(d, (0, 1710, W, 1740), 0, (8, 26, 30, 255))
    rr(d, (0, 1736, W, 1920), 0, (52, 36, 33, 255))
    for x0, x1 in ((58, 514), (566, 1022)):
        rr(d, (x0, 1764, x1, 1872), 14, (34, 23, 23, 255), (8, 17, 20, 255), 5)
        rr(d, (x0 + 6, 1768, x1 - 6, 1778), 5, (92, 66, 54, 120))
        rr(d, ((x0 + x1) // 2 - 52, 1808, (x0 + x1) // 2 + 52, 1822), 7,
           (233, 197, 144, 255), (8, 17, 20, 255), 3)

    base = Image.alpha_composite(base, shapes.resize((W, H), Image.Resampling.LANCZOS))
    base = add_glow(base, 540, 392, 320, (255, 214, 150), 0.5)

    lamp = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lamp)
    ln(d, [(540, 0), (540, 292)], (8, 26, 30, 255), 5)
    ln(d, [(540, 0), (540, 292)], (201, 145, 90, 255), 3)
    el(d, (516, 282, 564, 308), (8, 26, 30, 255))
    pl(d, [(462, 302), (618, 302), (658, 382), (422, 382)], (201, 86, 42, 255))
    d.line([(462 * 2, 302 * 2), (422 * 2, 382 * 2), (658 * 2, 382 * 2), (618 * 2, 302 * 2)],
           fill=(8, 26, 30, 255), width=10)
    ln(d, [(486, 320), (600, 320), (626, 362), (454, 362)], (238, 160, 96, 190), 7)
    rr(d, (424, 372, 656, 388), 8, (8, 26, 30, 255))
    rr(d, (430, 374, 650, 384), 5, (255, 224, 170, 255))
    el(d, (510, 380, 570, 418), (255, 241, 201, 255), (8, 26, 30, 255), 4)
    base = Image.alpha_composite(base, lamp.resize((W, H), Image.Resampling.LANCZOS))
    base = add_glow(base, 540, 404, 160, (255, 236, 190), 0.6)
    return base.convert("RGB")


# --------------------------------------------------------------------------- terrace background
def draw_terrace():
    base = gradient_v(W, H, [(0.0, (7, 10, 36)), (0.36, (20, 25, 76)), (0.62, (56, 50, 116)),
                             (0.83, (104, 84, 140)), (1.0, (28, 26, 64))])
    rng = random.Random(20261229)
    shapes = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(shapes)
    for _ in range(180):
        x, y = rng.uniform(10, W - 10), rng.uniform(10, 1290)
        sr = rng.choice((1.2, 1.5, 2.0, 2.6, 3.2))
        el(d, (x - sr, y - sr, x + sr, y + sr), (245, 238, 220, rng.randint(110, 235)))
    for _ in range(10):
        x, y, s = rng.uniform(40, W - 40), rng.uniform(30, 900), rng.uniform(7, 12)
        ln(d, [(x - s, y), (x + s, y)], (245, 238, 220, 190), 1.8)
        ln(d, [(x, y - s), (x, y + s)], (245, 238, 220, 190), 1.8)

    mx, my, mr = 770, 600, 150
    el(d, (mx - mr, my - mr, mx + mr, my + mr), (245, 229, 195, 255))
    el(d, (mx - mr + 22, my - mr + 20, mx + mr - 26, my + mr - 24), (255, 238, 208, 120))
    for dx, dy, cr in ((-42, -36, 26), (38, -58, 17), (54, 34, 24), (-24, 56, 18), (-72, 28, 11)):
        el(d, (mx + dx - cr, my + dy - cr, mx + dx + cr, my + dy + cr), (214, 190, 148, 90))
    for cx, cy, cw, ch, alpha in ((210, 1220, 420, 70, 55), (820, 1330, 520, 64, 45),
                                   (470, 1400, 360, 50, 40)):
        rr(d, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), ch / 2, (188, 170, 214, alpha))

    pl(d, [(0, 1470), (0, 1340), (150, 1300), (280, 1360), (430, 1290), (560, 1350),
           (700, 1310), (840, 1370), (980, 1320), (1080, 1360), (1080, 1520), (0, 1520)],
       (23, 24, 64, 255))
    pl(d, [(0, 1500), (0, 1420), (180, 1390), (360, 1436), (520, 1400), (700, 1440),
           (900, 1406), (1080, 1448), (1080, 1540), (0, 1540)], (34, 33, 84, 255))

    # terrace railing and ledge
    rr(d, (0, 1496, W, 1520), 8, (12, 13, 44, 255))
    rr(d, (0, 1496, W, 1504), 4, (74, 72, 126, 170))
    for x in (40, 300, 560, 820, 1040):
        rr(d, (x - 9, 1504, x + 9, 1598), 4, (15, 16, 52, 255))
    for x in range(80, 1080, 80):
        if all(abs(x - post) > 22 for post in (40, 300, 560, 820, 1040)):
            rr(d, (x - 5, 1524, x + 5, 1594), 3, (15, 16, 52, 220))

    # floor with perspective joints
    pl(d, [(0, 1596), (W, 1596), (W, H), (0, H)], (21, 22, 58, 255))
    rr(d, (0, 1592, W, 1600), 0, (110, 104, 170, 170))
    vx, vy = 540, 1370
    for xb in range(-260, 1400, 140):
        t0 = (1596 - vy) / float(H - vy)
        ln(d, [(vx + (xb - vx) * t0, 1596), (xb, H)], (72, 70, 128, 70), 2)
    for gy in (1640, 1700, 1780, 1880):
        ln(d, [(0, gy), (W, gy)], (72, 70, 128, 65), 2)

    base = Image.alpha_composite(base, shapes.resize((W, H), Image.Resampling.LANCZOS))
    base = add_glow(base, mx, my, 560, (245, 229, 195), 0.42)

    # sagging string of warm bulbs
    p0, p1, p2 = (0, 1436), (540, 1536), (1080, 1436)
    lights = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lights)
    pts = []
    for i in range(41):
        t = i / 40.0
        pts.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]))
    ln(d, pts, (12, 13, 44, 235), 3)
    base = Image.alpha_composite(base, lights.resize((W, H), Image.Resampling.LANCZOS))
    bulbs = []
    for i in range(1, 12):
        t = i / 12.0
        bulbs.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                      (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1] + 11))
    for bx, by in bulbs:
        base = add_glow(base, bx, by, 62, (255, 214, 150), 0.62)
    gl = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(gl)
    for bx, by in bulbs:
        el(d, (bx - 11, by - 11, bx + 11, by + 11), (8, 10, 30, 255))
        el(d, (bx - 8, by - 8, bx + 8, by + 8), (255, 226, 174, 255))
        el(d, (bx - 4, by - 4, bx + 1, by + 1), (255, 250, 235, 220))
    base = Image.alpha_composite(base, gl.resize((W, H), Image.Resampling.LANCZOS))
    return base.convert("RGB")


# --------------------------------------------------------------------------- orb prop (transparent)
def draw_orb():
    SS = 2
    ow, oh = 360, 440
    sprite = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite)

    # base and stem
    rr(d, (92, 356, 268, 392), 18, (8, 26, 30, 255), ss=SS)
    rr(d, (96, 352, 264, 384), 15, (44, 44, 122, 255), ss=SS)
    rr(d, (106, 356, 254, 364), 4, (115, 117, 224, 190), ss=SS)
    pl(d, [(150, 304), (210, 304), (232, 360), (128, 360)], (8, 26, 30, 255), ss=SS)
    pl(d, [(156, 306), (204, 306), (222, 352), (138, 352)], (44, 44, 122, 255), ss=SS)
    pl(d, [(160, 310), (172, 310), (158, 348), (146, 348)], (115, 117, 224, 190), ss=SS)

    # back half of the orbit ring
    d.arc([66 * SS, 214 * SS, 294 * SS, 274 * SS], 180, 360, fill=(60, 233, 244, 120),
          width=6 * SS)

    # glowing sphere
    cx, cy, r = 180, 212, 74
    el(d, (cx - r, cy - r, cx + r, cy + r), (8, 26, 30, 255), ss=SS)
    el(d, (cx - r + 4, cy - r + 4, cx + r - 4, cy + r - 4), (18, 126, 150, 255), ss=SS)
    el(d, (cx - r + 12, cy - r + 12, cx + r - 14, cy + r - 16), (31, 169, 196, 255), ss=SS)
    el(d, (cx - r + 24, cy - r + 20, cx + r - 34, cy + r - 34), (82, 231, 242, 255), ss=SS)
    el(d, (cx - 36, cy - 48, cx + 18, cy + 2), (166, 247, 251, 205), ss=SS)
    el(d, (cx - 23, cy - 37, cx + 3, cy - 19), (255, 255, 255, 215), ss=SS)
    el(d, (cx - 17, cy - 2, cx + 17, cy + 32), None, (245, 229, 195, 235), 4, ss=SS)
    el(d, (cx - 6, cy + 9, cx + 6, cy + 21), (245, 229, 195, 245), ss=SS)

    # cradle ring in front of the sphere's base
    el(d, (92, 266, 268, 332), None, (8, 26, 30, 255), 19, ss=SS)
    el(d, (92, 266, 268, 332), None, (245, 229, 195, 255), 11, ss=SS)
    el(d, (94, 270, 266, 326), None, (255, 255, 255, 90), 3, ss=SS)

    # front half of the orbit ring + bead
    d.arc([66 * SS, 214 * SS, 294 * SS, 274 * SS], 0, 180, fill=(166, 247, 251, 230),
          width=6 * SS)
    el(d, (284, 240, 300, 256), (8, 26, 30, 255), ss=SS)
    el(d, (287, 243, 297, 253), (245, 229, 195, 255), ss=SS)

    sprite = sprite.resize((ow, oh), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    add_glow(out, 180, 212, 128, (60, 233, 244), 0.58, power=2.0)
    out = Image.alpha_composite(out, sprite)
    # crop to the visible glow bounds but keep canvas coordinates stable
    return out


# --------------------------------------------------------------------------- asset + project writers
def write_photo_asset(asset_id, name, asset_type, file_name, image, tags):
    asset_dir = library.LIBRARY_ROOT / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    image.save(asset_dir / file_name, optimize=True)
    manifest = {
        "schema": library.SCHEMA,
        "id": asset_id,
        "type": asset_type,
        "version": "1.0.0",
        "name": name,
        "tags": list(tags) + ["khatpat"],
        "asset_class": "photo",
        "provenance": {
            "origin": "procedural", "generator": "scripts/make_khatpat_scenes.py",
            "model": None, "prompt": None, "seed": None, "source": None, "created": CREATED,
        },
        "licence": {
            "name": "AMS Original - Khatpat (Abundance India)", "commercial_use": True,
            "attribution_required": False,
            "notes": "Original art drawn procedurally inside AMS; no third-party assets.",
        },
        "files": {"photo": file_name},
    }
    library.write_asset(asset_dir, manifest)
    library.validate_asset(asset_dir)
    return asset_dir


LAB_BG = "assets/library/env_khatpat_lab_01/bg.png"
TERRACE_BG = "assets/library/env_khatpat_terrace_02/bg.png"
ORB = "assets/library/prop_khatpat_orb_01/orb.png"


def base_project(name, output, bg_top, bg_bottom, accent, width=720, height=1280, fps=24):
    return {
        "uss_version": "0.1",
        "project": {"name": name, "width": width, "height": height, "fps": fps, "output": output},
        "brand": {"background": bg_top, "foreground": "#F5EEDD", "accent": accent},
        "scenes": [],
    }


def scene_01_lab():
    project = base_project("Khatpat | Scene 01 - The Lab Bench Experiment",
                           "khatpat_scene_01_lab.mp4", "#0B252B", "#16474C", "#3CE9F4")
    project["scenes"] = [{
        "id": "khatpat_scene_01_lab",
        "template": "ad_scene",
        "duration": 5.0,
        "background": "#0B252B",
        "background_bottom": "#16474C",
        "seed": 31,
        "elements": [
            {
                "kind": "photo", "path": LAB_BG, "x": 0, "y": 0, "width": 1080, "height": 1920,
                "focal_x": 0.5, "focal_y": 0.55,
                "keyframes": {"zoom": [[0.0, 1.0], [2.5, 1.035], [5.0, 1.07]]},
                "grade": {"exposure": 1.0, "contrast": 1.04, "saturation": 1.04, "temperature": 0.02},
                "grain": 0.03, "vignette": 0.22, "seed": 11,
            },
            {
                "kind": "photo", "path": ORB, "x": 300, "y": 1203, "width": 300, "height": 367,
                "focal_x": 0.5, "focal_y": 0.5, "start": 0.6, "in": 0.5,
                "keyframes": {"zoom": [[0.6, 1.0], [2.2, 1.05], [3.8, 1.0]]},
                "grain": 0.0, "vignette": 0.0,
            },
            {
                "kind": "rig", "asset": "chr_ratta_01", "pose": "lecture",
                "expression": "confident", "x": 330, "y": 1140, "scale": 1.25,
                "start": 0.1, "in": 0.5, "out": 0.35, "ease": "smoothstep",
                "keyframes": {
                    "y": [[0.1, 1168], [1.3, 1128], [2.5, 1158], [3.7, 1126], [4.9, 1160]],
                    "rotation": [[0.1, -2.0], [2.5, 2.0], [4.9, -2.0]],
                },
            },
            {
                "kind": "rig", "asset": "chr_khurach_01", "pose": "tinker",
                "expression": "focus", "x": 660, "y": 1600, "scale": 1.3,
                "start": 0.3, "in": 0.45, "out": 0.35, "ease": "smoothstep",
                "keyframes": {
                    "y": [[0.3, 1612], [0.9, 1586], [1.5, 1612], [2.1, 1586], [2.7, 1612],
                          [3.3, 1586], [3.9, 1612], [4.5, 1586], [5.1, 1612]],
                    "rotation": [[0.3, 2.0], [2.7, -1.5], [5.1, 2.0]],
                },
            },
            {
                "kind": "text", "text": "KHATPAT  \u00b7  EPISODE 01  \u00b7  SCENE 01",
                "x": 84, "y": 126, "size": 28, "family": "sans", "weight": "bold",
                "tracking": 7, "colour": "#3CE9F4", "align": "left", "start": 0.0, "in": 0.45,
            },
            {
                "kind": "text", "text": "The Lab Bench\nExperiment",
                "x": 80, "y": 176, "size": 92, "family": "serif", "weight": "bold",
                "leading": 1.0, "colour": "#F5E5C3", "align": "left", "max_width": 800,
                "start": 0.05, "in": 0.55,
            },
            {
                "kind": "text", "text": "Ratta predicts. Khurach cannot stop tinkering.",
                "x": 84, "y": 420, "size": 34, "family": "sans", "weight": "regular",
                "leading": 1.22, "colour": "#CFE7E3", "align": "left", "max_width": 560,
                "start": 0.4, "in": 0.6,
            },
            {
                "kind": "text", "text": "Scene 1  \u00b7  characters loaded from assets/library/",
                "x": 84, "y": 1812, "size": 30, "family": "sans", "weight": "bold",
                "tracking": 1.5, "colour": "#E9D9C2", "align": "left", "start": 0.8, "in": 0.6,
            },
        ],
    }]
    return project


def scene_02_terrace():
    project = base_project("Khatpat | Scene 02 - Test on the Terrace",
                           "khatpat_scene_02_terrace.mp4", "#070B26", "#2A2550", "#FFD9A0")
    project["scenes"] = [{
        "id": "khatpat_scene_02_terrace",
        "template": "ad_scene",
        "duration": 5.0,
        "background": "#070B26",
        "background_bottom": "#2A2550",
        "seed": 47,
        "elements": [
            {
                "kind": "photo", "path": TERRACE_BG, "x": 0, "y": 0, "width": 1080, "height": 1920,
                "focal_x": 0.5, "focal_y": 0.45,
                "keyframes": {"zoom": [[0.0, 1.08], [2.5, 1.04], [5.0, 1.0]],
                              "focal_y": [[0.0, 0.48], [5.0, 0.42]]},
                "grade": {"exposure": 1.0, "contrast": 1.03, "saturation": 1.05, "temperature": -0.02},
                "grain": 0.035, "vignette": 0.28, "seed": 17,
            },
            {
                "kind": "rig", "asset": "chr_ratta_01", "pose": "cheer",
                "expression": "delighted", "x": 760, "y": 1170, "scale": 1.22,
                "start": 0.1, "in": 0.5, "out": 0.35, "ease": "smoothstep",
                "keyframes": {
                    "y": [[0.1, 1200], [1.1, 1136], [2.1, 1172], [3.1, 1128], [4.1, 1170],
                          [5.1, 1200]],
                    "rotation": [[0.1, 2.5], [2.6, -2.5], [5.1, 2.5]],
                },
            },
            {
                "kind": "photo", "path": ORB, "x": 400, "y": 1235, "width": 280, "height": 342,
                "focal_x": 0.5, "focal_y": 0.5, "start": 0.2, "in": 0.4,
                "keyframes": {"zoom": [[0.2, 1.02], [1.0, 1.12], [1.8, 1.03], [2.6, 1.14],
                                       [3.4, 1.03], [4.2, 1.12], [5.0, 1.04]]},
                "grain": 0.0, "vignette": 0.0,
            },
            {
                "kind": "rig", "asset": "chr_khurach_01", "pose": "excited",
                "expression": "happy", "x": 360, "y": 1620, "scale": 1.28,
                "start": 0.3, "in": 0.45, "out": 0.35, "ease": "smoothstep",
                "keyframes": {
                    "y": [[0.3, 1624], [0.7, 1578], [1.1, 1624], [1.9, 1624], [2.3, 1574],
                          [2.7, 1624], [3.5, 1624], [3.9, 1578], [4.3, 1624]],
                    "rotation": [[0.3, -2.5], [2.3, 2.0], [4.3, -2.5]],
                    "x": [[0.3, 360], [2.3, 380], [4.3, 360]],
                },
            },
            {
                "kind": "text", "text": "KHATPAT  \u00b7  EPISODE 01  \u00b7  SCENE 02",
                "x": 84, "y": 126, "size": 28, "family": "sans", "weight": "bold",
                "tracking": 7, "colour": "#FFD9A0", "align": "left", "start": 0.0, "in": 0.45,
            },
            {
                "kind": "text", "text": "Test on the\nTerrace",
                "x": 80, "y": 176, "size": 92, "family": "serif", "weight": "bold",
                "leading": 1.0, "colour": "#F5E5C3", "align": "left", "max_width": 800,
                "start": 0.05, "in": 0.55,
            },
            {
                "kind": "text", "text": "Same characters, new place. The orb finally wakes up.",
                "x": 84, "y": 420, "size": 34, "family": "sans", "weight": "regular",
                "leading": 1.22, "colour": "#D8D6F5", "align": "left", "max_width": 540,
                "start": 0.4, "in": 0.6,
            },
            {
                "kind": "text", "text": "Scene 2  \u00b7  same chr_ratta_01 + chr_khurach_01, zero rebuilds",
                "x": 84, "y": 1812, "size": 30, "family": "sans", "weight": "bold",
                "tracking": 1.5, "colour": "#E9D9C2", "align": "left", "start": 0.8, "in": 0.6,
            },
        ],
    }]
    return project


def main():
    lab = draw_lab()
    terrace = draw_terrace()
    orb = draw_orb()
    print("asset:", write_photo_asset("env_khatpat_lab_01", "Khatpat Lab Bench", "environment",
                                      "bg.png", lab, ["environment", "background", "lab"]))
    print("asset:", write_photo_asset("env_khatpat_terrace_02", "Khatpat Night Terrace", "environment",
                                      "bg.png", terrace, ["environment", "background", "terrace"]))
    print("asset:", write_photo_asset("prop_khatpat_orb_01", "Khatpat Experiment Orb", "product",
                                      "orb.png", orb, ["prop", "orb", "gadget"]))

    PROJECT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, project in (("scene_01_lab.json", scene_01_lab()),
                              ("scene_02_terrace.json", scene_02_terrace())):
        path = PROJECT_DIR / filename
        summary = validate_project(project, PROJECT_DIR)
        if not summary.get("valid"):
            raise SystemExit(f"{filename} is invalid: {summary}")
        path.write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")
        print("scene:", path, "frames:", summary.get("frames"), "duration:", summary.get("duration"))

    # Asset lock: records the exact version + content hash each scene was built against.
    locked_ids = ("chr_ratta_01", "chr_khurach_01", "env_khatpat_lab_01",
                  "env_khatpat_terrace_02", "prop_khatpat_orb_01")
    lock = {
        "schema": "khatpat.asset_lock/1",
        "created": CREATED,
        "generator": "scripts/make_khatpat_scenes.py",
        "assets": {},
    }
    for asset_id in locked_ids:
        asset_dir = library.LIBRARY_ROOT / asset_id
        manifest = library.validate_asset(asset_dir)["manifest"]
        lock["assets"][asset_id] = {
            "type": manifest["type"],
            "version": manifest["version"],
            "sha256": library.asset_hash(asset_dir),
        }
    lock_path = PROJECT_DIR / "assets.lock.json"
    lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    print("lock:", lock_path)


if __name__ == "__main__":
    main()
