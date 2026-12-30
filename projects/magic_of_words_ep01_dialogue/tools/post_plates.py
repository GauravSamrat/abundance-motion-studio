"""Cinematic grade + story-light effects for the v3 plates.

raw render:   art/gen/raw/<key>.png  (1080x1920, from tools/render_plates.py)
final plate:  art/gen/<key>.png      (1080x1920, graded, dimmed oval behind text)
also writes:  art/bg_brand.png, art/gen/black.png

Run with the venv python (numpy + Pillow):
    "<venv python>" projects/magic_of_words_ep01_dialogue/tools/post_plates.py [--only key1,key2]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
ART = PROJ / "art"
RAW = ART / "gen" / "raw"
OUT = ART / "gen"
W, H = 1080, 1920
rng = np.random.default_rng(11)

# background names that are generated / copied directly instead of from a raw render
SPECIAL = {"brand", "black"}


# ------------------------------------------------------------------ helpers
def f32(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("RGB")).astype(np.float32) / 255.0


def u8(a: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8))


def blur_arr(a: np.ndarray, radius: float) -> np.ndarray:
    im = u8(np.clip(a, 0, 1))
    return f32(im.filter(ImageFilter.GaussianBlur(radius)))


def screen(a: np.ndarray, light: np.ndarray, gain: float = 1.0) -> np.ndarray:
    """Add a light layer (HxWx3, 0..1) on top of image a with a screen blend."""
    l = np.clip(light * gain, 0, 1)
    return 1.0 - (1.0 - np.clip(a, 0, 1)) * (1.0 - l)


def glow_layer(draw_fn, glow_radii=(14,), gain=1.0):
    """Draw bright marks on black RGB, return (sharp, glow) float layers."""
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    draw_fn(d)
    sharp = f32(im)
    glow = np.zeros_like(sharp)
    for r in glow_radii:
        glow += blur_arr(sharp, r)
    return sharp, np.clip(glow * gain, 0, 1)


def radial(cx, cy, rx, ry, power=2.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    return np.clip(1.0 - d, 0.0, 1.0) ** power


def rgb_col(c):
    return np.array(c, dtype=np.float32)[None, None, :]


def ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def dim_centre(a: np.ndarray, strength: float) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - 540.0) / 560.0) ** 2 + ((yy - 900.0) / 520.0) ** 2)
    t = np.clip((r - 0.30) / 0.95, 0.0, 1.0)
    mask = 1.0 - (t * t * (3 - 2 * t))
    return a * (1.0 - strength * mask)[..., None]


def grade(a, exposure=1.0, contrast=1.08, sat=1.06, warm=0.08, cool=0.10,
          vignette=0.42, bloom=0.22, bloom_thr=0.82, grain=0.018, pivot=0.40):
    """Warm amber highlights, cooler umber shadows, soft bloom on the very brightest
    areas only (crystal, flames, lamps), gentle vignette, fine film grain."""
    a = np.clip(a, 0, 1) * exposure
    W3 = np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lum = a @ W3
    # bloom only from near-white / saturated bright areas
    br = np.clip((lum - bloom_thr) / (1.0 - bloom_thr), 0, 1)[..., None] * a
    if bloom > 0:
        a = a + bloom * (0.30 * br + 0.75 * blur_arr(br, 16) + 0.65 * blur_arr(br, 48))
    # contrast around the flat-colour pivot
    a = pivot + (a - pivot) * contrast
    # saturation
    lum = (a @ W3)[..., None]
    a = lum + (a - lum) * sat
    # split tone, multiplicative so hues stay natural (no green cast on skin)
    hi = np.clip((lum - 0.46) / 0.38, 0, 1)
    lo = 1.0 - hi
    a = a * (1.0 + hi * warm * np.array([1.0, 0.12, -1.0], dtype=np.float32)
             + lo * cool * np.array([-0.30, 0.03, 1.0], dtype=np.float32))
    # vignette
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - 540.0) / 640.0) ** 2 + ((yy - 900.0) / 1010.0) ** 2)
    v = 1.0 - vignette * np.clip((r - 0.38) / 1.0, 0, 1) ** 1.6
    a = a * v[..., None]
    # film grain
    if grain > 0:
        n = rng.normal(0.0, grain, (H, W, 1)).astype(np.float32)
        a = a + n * (0.35 + 0.65 * np.clip(lum, 0, 1))
    return np.clip(a, 0, 1)


def scatter(d, pts, colour=(255, 215, 140)):
    for x, y, s, k in pts:
        c = tuple(int(v * k) for v in colour)
        d.ellipse((x - s, y - s, x + s, y + s), fill=c)


def gear(d, cx, cy, r, teeth=12, rot=0.0, col=(255, 220, 150), width=4, inner=0.70):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=width)
    d.ellipse((cx - r * inner, cy - r * inner, cx + r * inner, cy + r * inner), outline=col, width=max(2, width - 1))
    d.ellipse((cx - r * 0.20, cy - r * 0.20, cx + r * 0.20, cy + r * 0.20), outline=col, width=width)
    for i in range(teeth):
        a = rot + i * 2 * math.pi / teeth
        d.line((cx + r * 0.86 * math.cos(a), cy + r * 0.86 * math.sin(a),
                cx + r * 1.14 * math.cos(a), cy + r * 1.14 * math.sin(a)), fill=col, width=width)
    for i in range(4):
        a = rot + i * math.pi / 2
        d.line((cx + r * 0.2 * math.cos(a), cy + r * 0.2 * math.sin(a),
                cx + r * inner * math.cos(a), cy + r * inner * math.sin(a)), fill=col, width=max(2, width - 1))


# ------------------------------------------------------------------ named plates
def fx_n08_ideas(a, d, pts_n=90):
    def draw(dr):
        for i in range(7):
            x0 = W * (0.02 + 0.12 * rng.random()); y0 = H * (0.50 + 0.16 * rng.random())
            x2 = W * (0.52 + 0.46 * rng.random()); y2 = H * (0.04 + 0.20 * rng.random())
            x1 = W * (0.20 + 0.20 * rng.random()); y1 = H * (0.06 + 0.14 * rng.random())
            n = 48
            prev = None
            for k in range(n + 1):
                t = k / n
                x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * x1 + t * t * x2
                y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y1 + t * t * y2
                if prev:
                    wdt = 4 if t < 0.7 else 2
                    dr.line((prev[0], prev[1], x, y), fill=(255, int(196 + 30 * rng.random()), int(96 + 30 * rng.random())), width=wdt)
                prev = (x, y)
        pts = [(W * (0.02 + 0.96 * rng.random()), H * (0.03 + 0.46 * rng.random()), 2 + 4 * rng.random() ** 2, 0.5 + 0.5 * rng.random()) for _ in range(pts_n)]
        scatter(dr, pts, (255, 226, 150))
    sharp, glow = glow_layer(draw, (10, 36), 1.25)
    a = screen(a, sharp + glow * 0.75, 0.62)
    return a


def fx_n11_embers(a, d):
    g = radial(W * 0.50, H * 0.66, W * 0.48, H * 0.26, 2.2)
    a = screen(a, g[..., None] * rgb_col((1.0, 0.42, 0.14)), 0.55)

    def draw(dr):
        pts = []
        for _ in range(110):
            x = W * (0.26 + 0.50 * rng.random()); y = H * (0.52 + 0.42 * rng.random())
            s = 1.5 + 4.5 * rng.random() ** 2.2
            k = 0.45 + 0.55 * rng.random()
            pts.append((x, y, s, k))
        scatter(dr, pts, (255, 150, 60))
    sharp, glow = glow_layer(draw, (8, 26), 1.4)
    return screen(a, sharp + glow * 0.8, 0.85)


def fx_n12_paradox(a, d):
    cx, cy = W * 0.50, H * 0.385

    def draw(dr):
        prev = None
        n = 220
        for k in range(n + 1):
            t = k / n
            ang = t * 3.3 * 2 * math.pi + 0.6
            rad = 26 + 232 * t
            x = cx + rad * math.cos(ang)
            y = cy + rad * math.sin(ang) * 0.60
            if prev:
                wdt = max(2, int(9 * (1 - t) + 2))
                c = int(170 + 85 * (1 - t))
                dr.line((prev[0], prev[1], x, y), fill=(255, int(c * 0.86), int(90 + 60 * (1 - t))), width=wdt)
            prev = (x, y)
        pts = [(cx + (rng.random() * 2 - 1) * W * 0.40, cy + (rng.random() * 2 - 1) * H * 0.24, 1.5 + 3 * rng.random() ** 2, 0.35 + 0.6 * rng.random()) for _ in range(80)]
        scatter(dr, pts, (255, 224, 160))
    sharp, glow = glow_layer(draw, (10, 30), 1.3)
    a = screen(a, sharp + glow * 0.85, 0.82)
    return a


def fx_d02_plan(a, d):
    def draw(dr):
        gear(dr, W * 0.20, H * 0.815, 72, 14, 0.2, width=5)
        gear(dr, W * 0.805, H * 0.845, 56, 12, 0.5, (235, 200, 130), 4)
        gear(dr, W * 0.77, H * 0.705, 36, 10, 0.0, (235, 200, 130), 3)
        # clock dial with hands
        ccx, ccy, cr = W * 0.70, H * 0.665, 58
        dr.ellipse((ccx - cr, ccy - cr, ccx + cr, ccy + cr), outline=(255, 224, 150), width=4)
        for i in range(12):
            an = i * math.pi / 6
            dr.line((ccx + cr * 0.80 * math.cos(an), ccy + cr * 0.80 * math.sin(an),
                     ccx + cr * 0.98 * math.cos(an), ccy + cr * 0.98 * math.sin(an)), fill=(255, 224, 150), width=3)
        dr.line((ccx, ccy, ccx + cr * 0.50 * math.cos(-1.1), ccy + cr * 0.50 * math.sin(-1.1)), fill=(255, 224, 150), width=5)
        dr.line((ccx, ccy, ccx + cr * 0.72 * math.cos(0.9), ccy + cr * 0.72 * math.sin(0.9)), fill=(255, 224, 150), width=4)
        # sweeping arrow across the baize
        pts = []
        for k in range(40):
            t = k / 39
            x = W * (0.235 + 0.40 * t)
            y = H * (0.715 + 0.030 * math.sin(t * math.pi) + 0.022 * t)
            pts.append((x, y))
        for p, q in zip(pts, pts[1:]):
            dr.line((p[0], p[1], q[0], q[1]), fill=(255, 224, 150), width=4)
        ex, ey = pts[-1]
        dr.polygon([(ex + 22, ey + 6), (ex - 6, ey - 16), (ex - 2, ey + 18)], fill=(255, 224, 150))
        # dotted orbit
        for k in range(46):
            an = k * 2 * math.pi / 46
            dr.ellipse((W * 0.5 + 300 * math.cos(an) - 3, H * 0.80 + 70 * math.sin(an) - 3,
                        W * 0.5 + 300 * math.cos(an) + 3, H * 0.80 + 70 * math.sin(an) + 3), fill=(255, 224, 150))
    sharp, glow = glow_layer(draw, (6, 16), 1.1)
    a = screen(a, sharp + glow * 0.55, 0.62)
    return a


def fx_d03_workshop(a, d):
    def draw(dr):
        gear(dr, W * 0.11, H * 0.14, 150, 16, 0.1, (255, 205, 130), 6)
        gear(dr, W * 0.93, H * 0.23, 118, 14, 0.3, (255, 205, 130), 6)
        gear(dr, W * 0.86, H * 0.08, 62, 10, 0.0, (255, 205, 130), 5)
        pts = [(W * rng.random(), H * (0.05 + 0.55 * rng.random()), 2 + 4 * rng.random() ** 2, 0.3 + 0.5 * rng.random()) for _ in range(70)]
        scatter(dr, pts, (255, 214, 150))
    sharp, glow = glow_layer(draw, (3, 22), 1.0)
    a = screen(a, sharp + glow * 0.6, 0.55)
    return a


def fx_d04_future(a, d):
    # low red sun behind the machine
    sun = radial(W * 0.50, H * 0.235, W * 0.30, W * 0.30, 1.4)
    halo = radial(W * 0.50, H * 0.235, W * 0.95, W * 0.75, 2.0)
    core = radial(W * 0.50, H * 0.235, W * 0.17, W * 0.17, 1.2)
    a = screen(a, sun[..., None] * rgb_col((1.0, 0.45, 0.16)), 0.70)
    a = screen(a, halo[..., None] * rgb_col((0.55, 0.16, 0.06)), 0.75)
    a = screen(a, (core[..., None] ** 1.5) * rgb_col((1.0, 0.86, 0.62)), 0.70)
    # model shimmering with speed streaks
    a = screen(a, radial(W * 0.48, H * 0.60, W * 0.22, W * 0.16, 1.8)[..., None] * rgb_col((1.0, 0.72, 0.36)), 0.55)

    def draw(dr):
        fx, fy = W * 0.48, H * 0.595
        for _ in range(64):
            an = rng.uniform(-0.55, 0.55) * math.pi
            if abs(an) < 0.9:
                an = (1 if rng.random() < 0.5 else -1) * rng.uniform(0.55, 1.15) * math.pi
            r0 = rng.uniform(0.12, 0.30) * W
            ln = rng.uniform(0.10, 0.30) * W
            x0, y0 = fx + r0 * math.cos(an), fy + r0 * 0.72 * math.sin(an)
            x1, y1 = fx + (r0 + ln) * math.cos(an), fy + (r0 + ln) * 0.72 * math.sin(an)
            col = (255, int(190 + 50 * rng.random()), int(90 + 50 * rng.random()))
            dr.line((x0, y0, x1, y1), fill=col, width=int(2 + 5 * rng.random()))
        pts = [(fx + (rng.random() * 2 - 1) * W * 0.46, fy + (rng.random() * 2 - 1) * H * 0.24, 2 + 5 * rng.random() ** 2, 0.5 + 0.5 * rng.random()) for _ in range(110)]
        scatter(dr, pts, (255, 226, 150))
    sharp, glow = glow_layer(draw, (8, 26), 1.25)
    a = screen(a, sharp + glow * 0.8, 0.80)
    return a


def fx_d05_vanish(a, d):
    cx, cy = W * 0.46, H * 0.58
    a = screen(a, radial(cx, cy - 40, W * 0.24, W * 0.20, 2.0)[..., None] * rgb_col((1.0, 0.72, 0.36)), 0.60)

    def draw(dr):
        for _ in range(150):
            t = rng.random() ** 0.85
            ang = t * 4.2 * 2 * math.pi + rng.uniform(-0.5, 0.5)
            rad = (1 - t) * 0.19 * W + rng.uniform(-18, 18) + 14 * math.sin(t * 20)
            x = cx + rad * math.cos(ang)
            y = cy + 34 - t * 0.30 * H + rad * 0.42 * math.sin(ang)
            s = max(1.5, (1 - 0.7 * t) * (2.0 + 6.5 * rng.random() ** 2))
            k = 0.5 + 0.5 * rng.random()
            c = (255, int(205 + 40 * rng.random()), int(110 + 80 * rng.random()))
            dr.ellipse((x - s, y - s, x + s, y + s), fill=tuple(int(v * k) for v in c))
        for _ in range(48):
            x = cx + rng.uniform(-1, 1) * W * 0.30
            y = cy - rng.uniform(0.0, 0.42) * H
            s = 1.5 + 3 * rng.random() ** 2
            dr.ellipse((x - s, y - s, x + s, y + s), fill=(255, 228, 170))
    sharp, glow = glow_layer(draw, (7, 24), 1.35)
    a = screen(a, sharp + glow * 0.9, 0.88)
    return a


def fx_d08_empty(a, d):
    cx, cy, rx, ry = W * 0.49, H * 0.655, W * 0.24, H * 0.058
    a = screen(a, radial(cx, cy, rx * 1.5, ry * 2.4, 2.0)[..., None] * rgb_col((1.0, 0.74, 0.40)), 0.40)

    def draw(dr):
        dr.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(255, 214, 140), width=9)
        dr.ellipse((cx - rx * 0.74, cy - ry * 0.70, cx + rx * 0.74, cy + ry * 0.70), outline=(230, 170, 95), width=4)
        pts = []
        for _ in range(34):
            an = rng.uniform(0, 2 * math.pi)
            rr = rng.uniform(0.2, 1.05)
            pts.append((cx + rx * rr * math.cos(an), cy + ry * rr * math.sin(an), 1.5 + 3.5 * rng.random() ** 2, 0.45 + 0.5 * rng.random()))
        scatter(dr, pts, (255, 222, 150))
    sharp, glow = glow_layer(draw, (6, 20), 1.25)
    a = screen(a, sharp + glow * 0.8, 0.78)
    return a


def fx_d09_lab(a, d):
    # shafts of warm lamp light from upper right
    def draw_rays(dr):
        ox, oy = W * 0.90, -H * 0.05
        for k in range(7):
            an = math.radians(118 + k * 9 + rng.uniform(-2, 2))
            ln = H * 1.15
            wdt = math.radians(2.0 + 2.2 * rng.random())
            p1 = (ox + ln * math.cos(an - wdt), oy + ln * math.sin(an - wdt))
            p2 = (ox + ln * math.cos(an + wdt), oy + ln * math.sin(an + wdt))
            dr.polygon([(ox, oy), p1, p2], fill=(255, 198, 120))
    rays = f32(u8(np.zeros((H, W, 3), dtype=np.float32)).filter(ImageFilter.GaussianBlur(1)))
    im = Image.new("RGB", (W, H), (0, 0, 0))
    draw_rays(ImageDraw.Draw(im))
    rays = f32(im.filter(ImageFilter.GaussianBlur(46)))
    a = screen(a, rays, 0.26)
    a = screen(a, (radial(W * 0.42, H * 0.64, W * 0.20, W * 0.16, 1.8))[..., None] * rgb_col((1.0, 0.76, 0.42)), 0.45)

    def draw(dr):
        pts = [(W * (0.1 + 0.85 * rng.random()), H * (0.05 + 0.75 * rng.random()), 1.5 + 4.5 * rng.random() ** 2, 0.3 + 0.55 * rng.random()) for _ in range(90)]
        scatter(dr, pts, (255, 218, 150))
    sharp, glow = glow_layer(draw, (6, 18), 1.1)
    a = screen(a, sharp + glow * 0.6, 0.62)
    return a


def fx_e01_machine(a, d):
    cx, cy = W * 0.50, H * 0.50

    def draw(dr):
        for k in range(4):
            rx = W * (0.34 + 0.04 * k); ry = H * (0.062 + 0.012 * k)
            bbox = (cx - rx, cy - ry + 120, cx + rx, cy + ry + 120)
            dr.arc(bbox, start=200 + k * 12, end=340 - k * 10, fill=(255, 208, 120), width=5 - (k % 2))
            dr.arc(bbox, start=20 + k * 12, end=160 - k * 10, fill=(255, 196, 104), width=4 - (k % 2))
        pts = [(W * rng.random(), H * (0.04 + 0.62 * rng.random()), 1.5 + 3.5 * rng.random() ** 2, 0.3 + 0.6 * rng.random()) for _ in range(90)]
        scatter(dr, pts, (255, 226, 170))
    sharp, glow = glow_layer(draw, (8, 26), 1.25)
    a = screen(a, sharp + glow * 0.8, 0.70)
    a = screen(a, radial(W * 0.40, H * 0.60, W * 0.14, W * 0.11, 1.6)[..., None] * rgb_col((1.0, 0.72, 0.38)), 0.5)
    a = screen(a, radial(W * 0.62, H * 0.635, W * 0.14, W * 0.11, 1.6)[..., None] * rgb_col((1.0, 0.72, 0.38)), 0.45)
    return a


def fx_e02_traveller(a, d):
    # a far, glowing horizon beyond him
    sun = radial(W * 0.62, H * 0.215, W * 0.25, W * 0.21, 1.3)
    halo = radial(W * 0.62, H * 0.215, W * 0.95, W * 0.60, 2.2)
    a = screen(a, halo[..., None] * rgb_col((0.62, 0.22, 0.08)), 0.80)
    a = screen(a, sun[..., None] * rgb_col((1.0, 0.62, 0.28)), 0.72)
    a = screen(a, (radial(W * 0.62, H * 0.215, W * 0.12, W * 0.10, 1.2) ** 1.4)[..., None] * rgb_col((1.0, 0.90, 0.70)), 0.75)

    def draw(dr):
        pts = []
        for _ in range(70):
            x = W * (0.12 + 0.78 * rng.random()); y = H * (0.08 + 0.55 * rng.random())
            pts.append((x, y, 1.5 + 3.5 * rng.random() ** 2, 0.3 + 0.55 * rng.random()))
        scatter(dr, pts, (255, 224, 160))
    sharp, glow = glow_layer(draw, (6, 20), 1.2)
    return screen(a, sharp + glow * 0.7, 0.68)


def fx_e03_machine(a, d):
    a = screen(a, radial(W * 0.50, H * 0.615, W * 0.34, W * 0.27, 2.0)[..., None] * rgb_col((1.0, 0.55, 0.24)), 0.45)

    def draw(dr):
        cx, cy = W * 0.50, H * 0.55
        for k in range(3):
            rx = W * (0.36 + 0.05 * k); ry = H * (0.070 + 0.014 * k)
            bbox = (cx - rx, cy - ry + 100, cx + rx, cy + ry + 100)
            dr.arc(bbox, start=205 + k * 10, end=335 - k * 8, fill=(255, 198, 112), width=4)
        pts = [(W * rng.random(), H * (0.10 + 0.62 * rng.random()), 1.5 + 4 * rng.random() ** 2, 0.25 + 0.55 * rng.random()) for _ in range(70)]
        scatter(dr, pts, (255, 220, 160))
    sharp, glow = glow_layer(draw, (8, 26), 1.2)
    return screen(a, sharp + glow * 0.8, 0.62)


# key -> (grade kwargs, dim strength, fx function or None, fx kwargs)
PLATES = {
    "n01_talk":        (dict(exposure=1.02, contrast=1.08, bloom=0.24, vignette=0.46), 0.40, None, {}),
    "n02_eyes":        (dict(exposure=1.04, contrast=1.10, sat=1.04, bloom=0.26, vignette=0.48, warm=0.08), 0.34, None, {}),
    "n03_face":        (dict(exposure=1.03, contrast=1.09, sat=1.08, bloom=0.24, vignette=0.44, warm=0.08), 0.36, None, {}),
    "n04_fire":        (dict(exposure=0.98, contrast=1.10, sat=1.12, bloom=0.34, bloom_thr=0.60, vignette=0.50, warm=0.09), 0.36, None, {}),
    "n05_glass":       (dict(exposure=1.04, contrast=1.09, sat=1.06, bloom=0.26, vignette=0.44), 0.36, None, {}),
    "n06_chairs":      (dict(exposure=1.03, contrast=1.08, bloom=0.22, vignette=0.44), 0.36, None, {}),
    "n07_afterdinner": (dict(exposure=1.04, contrast=1.08, bloom=0.24, vignette=0.46), 0.42, None, {}),
    "n08_ideas":       (dict(exposure=0.94, contrast=1.09, bloom=0.24, vignette=0.46), 0.34, fx_n08_ideas, {}),
    "n09_finger":      (dict(exposure=1.02, contrast=1.08, bloom=0.22, vignette=0.42), 0.36, None, {}),
    "n10_paradox":     (dict(exposure=1.03, contrast=1.09, sat=1.06, bloom=0.26, vignette=0.46), 0.36, None, {}),
    "n11_embers":      (dict(exposure=0.60, contrast=1.10, sat=1.08, vignette=0.58, bloom=0.30, bloom_thr=0.60, grain=0.026), 0.20, fx_n11_embers, {}),
    "n12_paradox":     (dict(exposure=0.52, contrast=1.10, sat=0.90, cool=0.30, warm=0.05, vignette=0.62, bloom=0.24, grain=0.024), 0.16, fx_n12_paradox, {}),
    "d01_model":       (dict(exposure=1.03, contrast=1.08, bloom=0.24, vignette=0.44), 0.36, None, {}),
    "d02_plan":        (dict(exposure=0.97, contrast=1.09, bloom=0.26, vignette=0.46), 0.36, fx_d02_plan, {}),
    "d03_workshop":    (dict(exposure=0.88, contrast=1.10, sat=0.90, warm=0.10, vignette=0.56, bloom=0.28, bloom_thr=0.72), 0.28, fx_d03_workshop, {}),
    "d04_lever":       (dict(exposure=1.02, contrast=1.09, sat=1.06, bloom=0.28, vignette=0.44), 0.36, None, {}),
    "d04_future":      (dict(exposure=0.88, contrast=1.09, sat=1.06, warm=0.09, vignette=0.50, bloom=0.24, bloom_thr=0.78), 0.36, fx_d04_future, {}),
    "d05_press":       (dict(exposure=1.02, contrast=1.08, bloom=0.24, vignette=0.46), 0.38, None, {}),
    "d05_vanish":      (dict(exposure=0.96, contrast=1.09, sat=1.08, warm=0.09, vignette=0.48, bloom=0.26, bloom_thr=0.74), 0.30, fx_d05_vanish, {}),
    "d06_hand":        (dict(exposure=1.03, contrast=1.08, bloom=0.24, vignette=0.42), 0.36, None, {}),
    "d07_filby":       (dict(exposure=1.04, contrast=1.09, sat=1.06, bloom=0.24, vignette=0.46, warm=0.08), 0.36, None, {}),
    "d08_doctor":      (dict(exposure=1.03, contrast=1.09, bloom=0.24, vignette=0.46), 0.36, None, {}),
    "d08_empty":       (dict(exposure=0.98, contrast=1.09, bloom=0.24, vignette=0.48), 0.34, fx_d08_empty, {}),
    "d09_reply":       (dict(exposure=1.03, contrast=1.08, bloom=0.24, vignette=0.42, warm=0.08), 0.36, None, {}),
    "d09_lab":         (dict(exposure=0.74, contrast=1.10, sat=1.06, warm=0.10, bloom=0.26, bloom_thr=0.78, vignette=0.56), 0.38, fx_d09_lab, {}),
    "d10_invite":      (dict(exposure=1.04, contrast=1.08, bloom=0.24, vignette=0.46), 0.42, None, {}),
    "e01_machine":     (dict(exposure=0.72, contrast=1.10, sat=0.94, cool=0.28, warm=0.08, vignette=0.62, bloom=0.30, bloom_thr=0.72, grain=0.024), 0.14, fx_e01_machine, {}),
    "e02_traveller":   (dict(exposure=0.60, contrast=1.10, sat=0.98, cool=0.24, warm=0.08, vignette=0.62, bloom=0.26, bloom_thr=0.78, grain=0.024), 0.14, fx_e02_traveller, {}),
    "e03_machine":     (dict(exposure=0.62, contrast=1.10, sat=0.96, cool=0.24, warm=0.09, vignette=0.64, bloom=0.30, bloom_thr=0.72, grain=0.024), 0.12, fx_e03_machine, {}),
}


def make_brand():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - 540) / 700) ** 2 + ((yy - 860) / 900) ** 2)
    g = np.clip(1 - d, 0, 1) ** 1.6
    base = np.zeros((H, W, 3), dtype=np.float32)
    base += rgb_col((0.035, 0.030, 0.028))
    base += g[..., None] * rgb_col((0.115, 0.085, 0.060))
    halo = radial(540, 820, 430, 430, 2.0)
    base = screen(base, halo[..., None] * rgb_col((0.55, 0.36, 0.14)), 0.42)
    base += rng.normal(0, 0.016, (H, W, 1)).astype(np.float32)
    # thin gold rules above/below the brand block
    def draw(dr):
        for y in (690, 990):
            dr.line((350, y, 730, y), fill=(217, 178, 105), width=2)
    sharp, glow = glow_layer(draw, (6,), 0.8)
    base = screen(base, sharp + glow * 0.5, 0.55)
    return Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8))


def make_black():
    a = np.zeros((H, W, 3), dtype=np.float32) + rgb_col((0.018, 0.015, 0.014))
    a += rng.normal(0, 0.004, (H, W, 1)).astype(np.float32)
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))


def main():
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    OUT.mkdir(parents=True, exist_ok=True)
    (ART / "bg_brand.png").write_bytes(b"")  # ensure parent exists only
    make_brand().save(ART / "bg_brand.png")
    make_black().save(OUT / "black.png")
    for key, (gkw, dim, fx, fkw) in PLATES.items():
        if only and key not in only:
            continue
        src = RAW / f"{key}.png"
        if not src.exists():
            print("MISSING RAW", key)
            continue
        im = Image.open(src).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
        a = f32(im)
        a = grade(a, **gkw)
        if fx is not None:
            a = fx(a, fkw)
        a = dim_centre(np.clip(a, 0, 1), dim)
        u8(a).save(OUT / f"{key}.png")
        print("graded", key)
    print("done")


if __name__ == "__main__":
    main()
