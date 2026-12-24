#!/usr/bin/env python3
"""Abundance India Studio - procedural brand art + Episode 1 Shorts cover.

100% generated in-house with Pillow + NumPy (no AI image generation, no
network, no stock assets). Every pixel is produced by this script.

Outputs
-------
assets/brand/
    logo_gold.png          1600x1600 RGBA  gold mark, transparent bg
    logo_black.png         1600x1600 RGBA  espresso mark, transparent bg
    logo_cream.png         1600x1600 RGBA  cream mark, transparent bg (dark bg)
    mark_gold_cream.png    1600x1600 RGB   gold mark on cream card
    avatar_gold_cream.png  1024x1024 RGB   channel avatar (cream, gold mark)
    wordmark_banner.png    2560x1440 RGB   mark + ABUNDANCE INDIA STUDIO + tagline
assets/youtube/
    ep01_shorts_cover.png  2160x3840 RGB   9:16 Shorts cover (Hindi headline)
    ep01_shorts_cover.jpg  2160x3840 RGB   same cover, JPEG q93 (upload-friendly)

Devanagari text is rasterised through the locally installed Chrome/Edge
headless (proper OpenType shaping, system font "Nirmala UI"); Pillow 13 on
this machine has no HarfBuzz, so Hindi matras would break in Pillow alone.
Latin text, all artwork, shading, glows, lightning, particles and finishing
are pure Pillow + NumPy.

Run from the repository root:
    custom_clips/02_copper_current/.venv/Scripts/python.exe scripts/make_brand_art.py
    ... --only cover    # or: mark avatar banner cover
    ... --only cover --spec cover.json
        # cover.json = {"badge","line1","line2","stem","accent","highlight","overwrite"}
        # (see COVER_DEFAULTS / normalize_cover_spec; used by Studio's Art view)
    ... --only banner --spec banner.json
        # banner.json = {"word","tagline","stem","overwrite"}
        # (see BANNER_DEFAULTS / normalize_banner_spec) or {"banner": {...}}
"""
from __future__ import annotations

import html
import json
import math
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "assets" / "brand"
YOUTUBE = ROOT / "assets" / "youtube"

FONT_CANDIDATES = {
    "nirmala_bold": [r"C:\Windows\Fonts\NirmalaB.ttf", r"C:\Windows\Fonts\Nirmala.ttf"],
    "sans_bold": [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"],
    "sans_semibold": [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\segoeuib.ttf"],
    "sans_regular": [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"],
    "sans_light": [r"C:\Windows\Fonts\segoeuil.ttf", r"C:\Windows\Fonts\segoeui.ttf"],
    "barlow_bold": [r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\segoeuib.ttf"],
}

CREAM = (244, 238, 227)
CREAM_HI = (250, 246, 238)
ESPRESSO = (30, 27, 23)
ESPRESSO_SOFT = (56, 49, 42)
NAVY = (8, 16, 26)
NAVY_2 = (11, 20, 36)
AMBER = (255, 200, 87)
AMBER_DEEP = (245, 158, 44)
CYAN = (86, 196, 245)
CREAM_TXT = (245, 238, 221)
DEFAULT_ACCENT = (86, 196, 245)      # #56C4F5
DEFAULT_HIGHLIGHT = (255, 212, 108)  # #FFD46C
COVER_DEFAULTS = {
    "badge": "EP 1",
    "line1": "मोबाइल में",
    "line2": "बिजली?",
    "stem": "ep01_shorts_cover",
    "accent": "#56C4F5",
    "highlight": "#FFD46C",
}


def _parse_hex(value, fallback):
    text = str(value if value is not None else "").strip().lstrip("#")
    if not text:
        return fallback
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in text):
        raise ValueError(f"invalid colour {value!r} (use #RRGGBB)")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def _shade(c, k):
    return tuple(max(0, min(255, int(round(v * k)))) for v in c)


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def normalize_cover_spec(raw):
    """Validate Studio cover params and return a clean dict (raises ValueError)."""
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("cover params must be a JSON object")
    spec = {}
    for key, limit in (("badge", 12), ("line1", 20), ("line2", 20)):
        value = raw.get(key, COVER_DEFAULTS[key])
        value = re.sub(r"[\r\n\t]+", " ", str(value if value is not None else ""))
        value = re.sub(r" {2,}", " ", value).strip()
        if len(value) > limit:
            raise ValueError(f"{key} is too long ({len(value)} > {limit} chars)")
        spec[key] = value
    stem = str(raw.get("stem", COVER_DEFAULTS["stem"]) or "").strip()
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$", stem):
        raise ValueError("stem must be 1-48 chars: letters, digits, - or _ (example: ep02_shorts_cover)")
    spec["stem"] = stem
    spec["accent"] = "#%02X%02X%02X" % _parse_hex(raw.get("accent"), DEFAULT_ACCENT)
    spec["highlight"] = "#%02X%02X%02X" % _parse_hex(raw.get("highlight"), DEFAULT_HIGHLIGHT)
    spec["overwrite"] = bool(raw.get("overwrite", False))
    return spec


def cover_palette(accent, highlight):
    """Colour table for make_cover. Defaults reproduce the original palette exactly."""
    acc = _parse_hex(accent, DEFAULT_ACCENT)
    hi = _parse_hex(highlight, DEFAULT_HIGHLIGHT)
    white = (255, 255, 255)
    P = {}
    if acc == DEFAULT_ACCENT:
        P.update(
            bg_cool=(18, 74, 104), pill_fill=(10, 36, 56), pill_line=(92, 206, 248), pill_glow=(60, 190, 245),
            pill_text=(126, 224, 255), pill_rim=(190, 240, 255), screen_halo=(16, 92, 132),
            screen_tint=(0.6, 0.9, 1.3), trace=[(64, 176, 220), (86, 196, 245), (52, 140, 184)],
            trace_dot=(120, 215, 250), refl=(190, 220, 245), pin=(150, 214, 240), pin_hi=(226, 246, 255),
            chip_fill=(16, 52, 78), chip_line=(112, 214, 250), chip_inner=(11, 34, 54),
            chip_inner_line=(64, 160, 200), die_fill=(18, 74, 104), die_line=(150, 232, 255),
            pad=(130, 222, 250), core_fill=(34, 120, 158), core_line=(190, 244, 255), core_centre=(210, 248, 255),
        )
    else:
        P.update(
            bg_cool=_shade(acc, 0.40), pill_fill=_mix((10, 36, 56), acc, 0.22), pill_line=acc, pill_glow=acc,
            pill_text=_mix(acc, white, 0.55), pill_rim=_mix(acc, white, 0.72), screen_halo=_shade(acc, 0.50),
            screen_tint=tuple(round(v / 255 * 1.4, 3) for v in acc),
            trace=[_shade(acc, 0.72), acc, _shade(acc, 0.60)], trace_dot=_mix(acc, white, 0.25),
            refl=_mix(acc, white, 0.55), pin=_mix(acc, white, 0.5), pin_hi=_mix(acc, white, 0.8),
            chip_fill=_mix((8, 20, 34), acc, 0.26), chip_line=_mix(acc, white, 0.12),
            chip_inner=_mix((8, 20, 34), acc, 0.16), chip_inner_line=_shade(acc, 0.72),
            die_fill=_mix((8, 20, 34), acc, 0.38), die_line=_mix(acc, white, 0.45),
            pad=_mix(acc, white, 0.40), core_fill=_mix((8, 20, 34), acc, 0.48), core_line=_mix(acc, white, 0.68),
            core_centre=_mix(acc, white, 0.82),
        )
    if hi == DEFAULT_HIGHLIGHT:
        P.update(
            bg_warm=(96, 46, 8), screen_warm=(92, 46, 8), line2_top=(255, 212, 108), line2_bot=(245, 160, 46), warm_glow=(255, 150, 40),
            warm_glow2=(255, 176, 66), underline=(255, 196, 84), halo1=(250, 150, 48), halo2=(255, 190, 90),
            bolt_glow1=(255, 150, 40, 150), bolt_glow2=(255, 190, 80, 120), bolt_glow3=(255, 150, 40, 110),
            bolt_core=(255, 158, 44, 255), bolt_hot=(255, 243, 208, 255), bolt_branch=(255, 170, 60, 235),
            bolt_branch_hot=(255, 240, 200, 235), spark=[(255, 205, 120), (255, 170, 70), (255, 232, 190)],
            ember=(255, 200, 110), ember2=(255, 190, 96),
        )
    else:
        P.update(
            bg_warm=_shade(hi, 0.36), screen_warm=_shade(hi, 0.35), line2_top=hi, line2_bot=_shade(hi, 0.82), warm_glow=_shade(hi, 0.92),
            warm_glow2=_mix(hi, white, 0.22), underline=hi, halo1=_shade(hi, 0.90), halo2=_mix(hi, white, 0.25),
            bolt_glow1=_shade(hi, 0.92) + (150,), bolt_glow2=_mix(hi, white, 0.3) + (120,),
            bolt_glow3=_shade(hi, 0.92) + (110,), bolt_core=_shade(hi, 0.95) + (255,),
            bolt_hot=_mix(hi, white, 0.8) + (255,), bolt_branch=_mix(hi, white, 0.1) + (235,),
            bolt_branch_hot=_mix(hi, white, 0.75) + (235,),
            spark=[_mix(hi, white, 0.35), hi, _mix(hi, white, 0.65)],
            ember=_mix(hi, white, 0.2), ember2=hi,
        )
    return P


def font(key: str, size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES[key]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise FileNotFoundError(f"No font for {key}")


# ------------------------------------------------------------------ maths helpers
def smoothstep(a: float, b: float, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def rgb_lerp(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def bezier(p0, p1, p2, p3, n=120):
    p0, p1, p2, p3 = (np.array(p, float) for p in (p0, p1, p2, p3))
    t = np.linspace(0.0, 1.0, n)[:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * (t ** 2) * p2 + (t ** 3) * p3


def quad_bezier(p0, p1, p2, n=60):
    p0, p1, p2 = (np.array(p, float) for p in (p0, p1, p2))
    t = np.linspace(0.0, 1.0, n)[:, None]
    return ((1 - t) ** 2) * p0 + 2 * (1 - t) * t * p1 + (t ** 2) * p2


def polyline_offsets(curve: np.ndarray):
    d = np.gradient(curve, axis=0)
    norm = np.hypot(d[:, 0], d[:, 1])
    norm[norm == 0] = 1.0
    tx, ty = d[:, 0] / norm, d[:, 1] / norm
    nx, ny = -ty, tx
    return tx, ty, nx, ny


def ribbon_polygon(curve: np.ndarray, half_widths: np.ndarray):
    tx, ty, nx, ny = polyline_offsets(curve)
    hw = np.asarray(half_widths, float)
    left = np.column_stack([curve[:, 0] + nx * hw, curve[:, 1] + ny * hw])
    right = np.column_stack([curve[:, 0] - nx * hw, curve[:, 1] - ny * hw])
    return np.vstack([left, right[::-1]])


def as_points(poly: np.ndarray):
    return [tuple(p) for p in poly]


# ------------------------------------------------------------------ infinity + leaf mark
def _mark_mask(size: int, ss: int = 3) -> np.ndarray:
    """Return float alpha [0..1] of the Abundance mark at ``size`` px square."""
    S = size * ss
    u = S / 1600.0  # design units (1600 base) -> supersampled px
    layer = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(layer)

    cx, cy = 800.0, 800.0
    a, bmax = 640.0, 250.0
    gap = 0.36  # opening on the right where the leaf sprig grows
    hmax, hmin = 93.0, 29.0
    n = 520
    t = np.linspace(gap, 2 * math.pi - gap, n)
    xs = cx + a * np.cos(t)
    ys = cy + bmax * np.sin(2 * t)
    curve = np.column_stack([xs, ys])
    base_h = hmin + (hmax - hmin) * (0.5 + 0.5 * np.cos(2 * t))
    # taper the stroke towards the gap ends so leaves stand clear of the loop
    from_start = smoothstep(0.0, 0.62, t - gap)
    from_end = smoothstep(0.0, 0.62, (2 * math.pi - gap) - t)
    taper = 0.52 + 0.48 * np.minimum(from_start, from_end)
    half = base_h * taper * u
    poly = ribbon_polygon(curve * u, half)
    d.polygon(as_points(poly), fill=255)
    # solid centre line removes any even-odd pinholes from ribbon self-overlap
    d.line(as_points(curve * u), fill=255, width=int(2.0 * hmin * u), joint="curve")
    # rounded ends of the stroke
    for idx in (0, -1):
        px, py = curve[idx] * u
        r = float(half[idx])
        d.ellipse((px - r, py - r, px + r, py + r), fill=255)

    def leaf(base, ctrl, tip, width, power=0.9):
        c = quad_bezier(base, ctrl, tip, 80)
        s = np.linspace(0.0, 1.0, len(c))
        profile = (np.sin(np.pi * (s ** 0.94)) ** power) * width * 0.5
        profile[[0, -1]] = 0.0
        profile = np.maximum(profile, 0.0)
        poly = ribbon_polygon(c * u, profile * u)
        d.polygon(as_points(poly), fill=255)

    # leaf sprig (base, control, tip, max width in design units)
    leaf((1358, 648), (1340, 500), (1398, 352), 94)    # tall inner leaf
    leaf((1408, 646), (1470, 520), (1512, 392), 90)    # tall outer leaf
    leaf((1366, 704), (1466, 692), (1552, 802), 104)   # front right leaf
    leaf((1382, 946), (1468, 996), (1550, 908), 96)    # lower sweeping leaf

    # a few cut-outs (negative space) for leaf midribs
    for (base, ctrl, tip, w) in [
        ((1362, 612), (1352, 522), (1388, 410), 9),
        ((1422, 610), (1466, 516), (1502, 430), 8),
        ((1382, 712), (1458, 708), (1520, 790), 9),
        ((1406, 948), (1466, 976), (1526, 920), 8),
    ]:
        c = quad_bezier(base, ctrl, tip, 40)
        s = np.linspace(0, 1, len(c))
        prof = np.sin(np.pi * s) ** 0.5 * w * 0.5
        d.polygon(as_points(ribbon_polygon(c * u, prof * u)), fill=0)

    layer = layer.resize((size, size), Image.LANCZOS)
    return np.asarray(layer, np.float32) / 255.0


def _gold_rgb(size: int, seed: int = 7) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    g = (xx / size) * 0.42 + (yy / size) * 0.58
    stops = [(0.00, (242, 208, 98)), (0.35, (214, 170, 54)), (0.70, (184, 140, 34)),
             (0.90, (160, 116, 24)), (1.00, (139, 98, 20))]
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    rgb = np.stack([np.interp(g, pos, cols[:, c]) for c in range(3)], axis=-1)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 2.2, (size, size, 1)).astype(np.float32)
    rgb = np.clip(rgb + grain, 0, 255)
    return rgb


def _shade_mark(mask: np.ndarray, mode: str, size: int) -> Image.Image:
    if mode == "gold":
        rgb = _gold_rgb(size)
        # subtle top-left sheen and bottom-right shade for a foil feel
        m_img = Image.fromarray((mask * 255).astype(np.uint8))
        hi = np.asarray(m_img.filter(ImageFilter.GaussianBlur(size * 0.004)), np.float32) / 255.0
        shifted = np.roll(np.roll(mask, -int(size * 0.0022), axis=0), -int(size * 0.0016), axis=1)
        edge_hi = np.clip(shifted - hi, 0, 1)
        rgb = np.clip(rgb + edge_hi[..., None] * 46.0, 0, 255)
    elif mode == "black":
        rgb = np.empty((size, size, 3), np.float32)
        rgb[:] = ESPRESSO
        shifted = np.roll(np.roll(mask, -int(size * 0.002), axis=0), -int(size * 0.0014), axis=1)
        edge = np.clip(shifted - mask, 0, 1)
        rgb = np.clip(rgb - edge[..., None] * 26.0, 0, 255)
    elif mode == "cream":
        rgb = np.empty((size, size, 3), np.float32)
        rgb[:] = CREAM_HI
        shifted = np.roll(np.roll(mask, -int(size * 0.002), axis=0), -int(size * 0.0014), axis=1)
        edge = np.clip(shifted - mask, 0, 1)
        rgb = np.clip(rgb + edge[..., None] * 14.0, 0, 255)
    else:
        raise ValueError(mode)
    alpha = (np.clip(mask, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")


def _cream_paper(size, seed=11):
    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    cx, cy = size[0] / 2, size[1] * 0.46
    r = np.hypot((xx - cx) / (size[0] * 0.72), (yy - cy) / (size[1] * 0.72))
    base = np.array(CREAM, np.float32)
    hi = np.array(CREAM_HI, np.float32)
    t = np.clip(1.0 - r, 0, 1) ** 1.3
    rgb = base + (hi - base) * t[..., None]
    # warm corner falloff
    corner = np.clip(r - 0.55, 0, 1)
    rgb = rgb - corner[..., None] * np.array([10, 12, 14], np.float32)
    rng = np.random.default_rng(seed)
    rgb = rgb + rng.normal(0, 1.9, (size[1], size[0], 1)).astype(np.float32)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def make_mark_assets():
    BRAND.mkdir(parents=True, exist_ok=True)
    size = 1600
    mask = _mark_mask(size, ss=3)
    for mode, name in [("gold", "logo_gold.png"), ("black", "logo_black.png"), ("cream", "logo_cream.png")]:
        _shade_mark(mask, mode, size).save(BRAND / name, "PNG", optimize=True)
        print("wrote", BRAND / name)

    # gold mark on cream card (square) with a soft warm drop shadow
    rgba = _shade_mark(mask, "gold", size)
    card = Image.fromarray(_cream_paper((size, size), 21), "RGB").convert("RGBA")
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sh_alpha = Image.fromarray((np.clip(np.roll(mask, 26, axis=0) * 0.26, 0, 1) * 255).astype(np.uint8))
    sh_alpha = sh_alpha.filter(ImageFilter.GaussianBlur(30))
    shadow.putalpha(sh_alpha)
    shadow_rgb = Image.new("RGBA", (size, size), (96, 70, 26, 0))
    shadow_rgb.putalpha(sh_alpha)
    card = Image.alpha_composite(card, shadow_rgb)
    card = Image.alpha_composite(card, rgba)
    card.convert("RGB").save(BRAND / "mark_gold_cream.png", "PNG", optimize=True)
    print("wrote", BRAND / "mark_gold_cream.png")

    # avatar: 1024 square, mark scaled to sit safely inside a circular crop
    avatar_card = Image.fromarray(_cream_paper((1024, 1024), 22), "RGB").convert("RGBA")
    m_full = _shade_mark(mask, "gold", 1600)
    m_crop = m_full.crop(m_full.getbbox())
    target_w = 800
    m_rgba = m_crop.resize((target_w, int(m_crop.size[1] * target_w / m_crop.size[0])), Image.LANCZOS)
    mx = (1024 - m_rgba.size[0]) // 2
    my = (1024 - m_rgba.size[1]) // 2 - 10
    base = avatar_card.copy()
    sh_a = m_rgba.split()[3].point(lambda v: int(v * 0.24))
    sh_rgb = Image.new("RGBA", m_rgba.size, (96, 70, 26, 0))
    sh_rgb.putalpha(sh_a)
    sh = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sh.paste(sh_rgb, (mx + 4, my + 10), sh_rgb)
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    base = Image.alpha_composite(base, sh)
    base.alpha_composite(m_rgba, (mx, my))
    base.convert("RGB").save(BRAND / "avatar_gold_cream.png", "PNG", optimize=True)
    print("wrote", BRAND / "avatar_gold_cream.png")


# ------------------------------------------------------------------ Chrome/Edge Devanagari text
def _browser() -> str:
    for p in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]:
        if Path(p).exists():
            return p
    raise FileNotFoundError("Chrome/Edge not found (needed for Devanagari text shaping)")


def hindi_mask(text: str, size: int, weight: int = 700, pad: int = 60) -> Image.Image:
    """Rasterise (Devanagari) text to a trimmed L mask using headless Chrome."""
    tmp = Path(tempfile.mkdtemp(prefix="ams_text_"))
    try:
        css_size = size
        page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
        html,body{{margin:0;padding:0;background:transparent}}
        #t{{display:inline-block;padding:{pad}px;font-family:"Nirmala UI","Nirmala",sans-serif;
            font-weight:{weight};font-size:{css_size}px;line-height:1.32;color:#fff;white-space:nowrap}}
        </style></head><body><div id="t">{html.escape(text)}</div></body></html>"""
        (tmp / "t.html").write_text(page, encoding="utf-8")
        # generous window; trimmed afterwards
        chars = max(len(text), 4)
        w = min(12000, pad * 2 + int(css_size * chars * 0.82))
        h = pad * 2 + int(css_size * 1.9)
        shot = tmp / "t.png"
        url = "file:///" + str(tmp / "t.html").replace("\\", "/")
        cmd = [
            _browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check",
            f"--user-data-dir={tmp / 'profile'}",
            f"--window-size={w},{h}", "--force-device-scale-factor=1",
            "--default-background-color=00000000",
            f"--screenshot={shot}", url,
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        img = Image.open(shot).convert("RGBA")
        alpha = np.asarray(img)[..., 3]
        if alpha.max() < 8:  # fallback: opaque white-on-black
            lum = np.asarray(img.convert("L"))
            alpha = lum
        ys, xs = np.nonzero(alpha > 4)
        mask = Image.fromarray(alpha, "L").crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
        return mask
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def colorize(mask: Image.Image, top_rgb, bottom_rgb=None) -> Image.Image:
    w, h = mask.size
    a = np.asarray(mask, np.float32) / 255.0
    if bottom_rgb is None:
        bottom_rgb = top_rgb
    g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, np.float32)[None, None, :]
    bot = np.array(bottom_rgb, np.float32)[None, None, :]
    rgb = top + (bot - top) * g
    rgb = np.broadcast_to(rgb, (h, w, 3))
    return Image.fromarray(np.dstack([rgb.astype(np.uint8), (a * 255).astype(np.uint8)]), "RGBA")


def add_glow(layer: Image.Image, radius: float, gain: float = 1.0, tint=None) -> Image.Image:
    """Blurred copy of the layer's alpha in a tint colour for soft glow."""
    a = layer.split()[3]
    blur = a.filter(ImageFilter.GaussianBlur(radius))
    if gain != 1.0:
        blur = blur.point(lambda v: min(255, int(v * gain)))
    rgb = tint if tint else (255, 255, 255)
    glow = Image.new("RGBA", layer.size, rgb + (0,))
    glow.putalpha(blur)
    return glow


# ------------------------------------------------------------------ wordmark banner 2560x1440
def _sparkle(d: ImageDraw.ImageDraw, cx, cy, r, fill):
    pts = []
    for i in range(8):
        ang = -math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    d.polygon(pts, fill=fill)


def _icon_chip(d, cx, cy, s, col):
    d.rounded_rectangle((cx - s, cy - s, cx + s, cy + s), radius=s * 0.22, outline=col, width=3)
    d.rectangle((cx - s * 0.42, cy - s * 0.42, cx + s * 0.42, cy + s * 0.42), outline=col, width=3)
    for k in range(-2, 3):
        off = k * s * 0.34
        d.line((cx + off, cy - s - s * 0.3, cx + off, cy - s), fill=col, width=3)
        d.line((cx + off, cy + s, cx + off, cy + s + s * 0.3), fill=col, width=3)
        d.line((cx - s - s * 0.3, cy + off, cx - s, cy + off), fill=col, width=3)
        d.line((cx + s, cy + off, cx + s + s * 0.3, cy + off), fill=col, width=3)


def _icon_frame(d, cx, cy, s, col):
    d.rectangle((cx - s, cy - s * 0.78, cx + s, cy + s * 0.78), outline=col, width=3)
    d.line((cx - s, cy + s * 0.5, cx - s * 0.3, cy - s * 0.2, cx + s * 0.1, cy + s * 0.2,
            cx + s * 0.45, cy - s * 0.35, cx + s, cy + s * 0.42), fill=col, width=3, joint="curve")
    d.ellipse((cx + s * 0.42, cy - s * 0.6, cx + s * 0.62, cy - s * 0.4), outline=col, width=3)


def _icon_play(d, cx, cy, s, col):
    d.ellipse((cx - s, cy - s, cx + s, cy + s), outline=col, width=3)
    d.polygon([(cx - s * 0.28, cy - s * 0.42), (cx - s * 0.28, cy + s * 0.42), (cx + s * 0.46, cy)], outline=col, width=3)


def _icon_cursor(d, cx, cy, s, col):
    d.rounded_rectangle((cx - s, cy - s * 0.75, cx + s * 0.2, cy + s * 0.75), radius=6, outline=col, width=3)
    d.polygon([(cx + s * 0.05, cy + s * 0.08), (cx + s * 0.62, cy + s * 0.36), (cx + s * 0.3, cy + s * 0.48),
               (cx + s * 0.42, cy + s * 0.8), (cx + s * 0.26, cy + s * 0.86), (cx + s * 0.14, cy + s * 0.55),
               (cx - s * 0.1, cy + s * 0.72)], fill=col)


BANNER_DEFAULTS = {
    "word": "ABUNDANCE INDIA STUDIO",
    "tagline": "Infinite Ideas. Real Creations.",
    "stem": "wordmark_banner",
    "overwrite": True,
}


def normalize_banner_spec(raw):
    """Validate Studio banner params (word / tagline / stem / overwrite)."""
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("banner params must be a JSON object")
    spec = {}
    for key, limit, default in (("word", 36, BANNER_DEFAULTS["word"]),
                                ("tagline", 64, BANNER_DEFAULTS["tagline"])):
        value = raw.get(key, default)
        value = re.sub(r"[\r\n\t]+", " ", str(value if value is not None else ""))
        value = re.sub(r" {2,}", " ", value).strip()
        if len(value) > limit:
            raise ValueError(f"{key} is too long ({len(value)} > {limit} chars)")
        spec[key] = value
    if not spec["word"]:
        raise ValueError("word (brand name) is required")
    stem = str(raw.get("stem", BANNER_DEFAULTS["stem"]) or "").strip()
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$", stem):
        raise ValueError("stem must be 1-48 chars: letters, digits, - or _ (example: wordmark_banner)")
    spec["stem"] = stem
    spec["overwrite"] = bool(raw.get("overwrite", BANNER_DEFAULTS["overwrite"]))
    return spec


def _fit_word_size(draw, text, size, tracking, max_width, min_size=48):
    """Shrink the tracked wordmark font size until the word fits max_width."""
    total = sum(draw.textlength(ch, font=font("sans_bold", size)) for ch in text) + tracking * (len(text) - 1)
    if total <= max_width:
        return size
    return max(min_size, int(size * max_width / total))


def make_banner(spec=None):
    """2560x1440 wordmark banner. `spec` may override word/tagline/stem."""
    if spec is None:
        spec = normalize_banner_spec({"overwrite": True})
    else:
        spec = normalize_banner_spec(spec)
    BRAND.mkdir(parents=True, exist_ok=True)
    dst = BRAND / f"{spec['stem']}.png"
    if not spec["overwrite"] and dst.exists():
        raise FileExistsError(f"{dst.name} already exists - change Output name or tick overwrite")
    W, H = 2560, 1440
    rng = random.Random(41)
    base = Image.fromarray(_cream_paper((W, H), 31), "RGB").convert("RGBA")

    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(deco)

    # flowing ribbons sweeping across the banner
    ribbons = [
        ((0, 690), (520, 420), (1040, 880), (1560, 640), (2060, 420), (2360, 560), (2560, 620)),
        ((0, 820), (480, 560), (1020, 980), (1580, 760), (2060, 560), (2380, 690), (2560, 740)),
        ((0, 560), (420, 700), (900, 470), (1420, 560), (1900, 650), (2320, 600), (2560, 520)),
        ((0, 980), (560, 880), (1080, 1010), (1620, 920), (2100, 830), (2400, 860), (2560, 900)),
    ]
    for idx, (p0, p1, p2, p3, p4, p5, p6) in enumerate(ribbons):
        c1 = bezier(p0, p1, p2, p3, 90)
        c2 = bezier(p3, p4, p5, p6, 90)
        curve = np.vstack([c1, c2[1:]])
        n = len(curve)
        # soft filled band under the line
        s = np.linspace(0, 1, n)
        band_w = (18 + 46 * np.sin(np.pi * s) ** 1.2) if idx < 2 else (8 + 16 * np.sin(np.pi * s) ** 1.2)
        band = ribbon_polygon(curve, band_w)
        d.polygon(as_points(band), fill=(214, 170, 76, 20 if idx < 2 else 16))
        # main line with varying alpha (fade at the ends)
        segs = 160
        for k in range(segs):
            i0 = int(k * (n - 1) / segs)
            i1 = int((k + 1) * (n - 1) / segs)
            if i1 <= i0:
                continue
            mid = (i0 + i1) // 2 / n
            fade = math.sin(math.pi * mid) ** 0.6
            col = (176, 132, 46, int((120 if idx < 2 else 78) * fade))
            d.line(as_points(curve[i0:i1 + 1]), fill=col, width=4 if idx < 2 else 2, joint="curve")

    # dotted trails
    for (p0, p1, p2, p3, dots) in [
        ((120, 700), (480, 460), (900, 760), (1300, 620), 26),
        ((1420, 860), (1780, 760), (2140, 560), (2460, 660), 24),
        ((180, 900), (520, 800), (840, 960), (1180, 860), 18),
    ]:
        c = bezier(p0, p1, p2, p3, 200)
        for j in range(dots):
            pos = c[int(j * (len(c) - 1) / (dots - 1))]
            fade = math.sin(math.pi * (j + 0.5) / dots) ** 0.7
            r = 1.8 + 2.2 * rng.random()
            d.ellipse((pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r), fill=(172, 128, 44, int(150 * fade)))

    # tiny sparkles
    for _ in range(34):
        sx, sy = rng.uniform(60, W - 60), rng.uniform(150, H - 120)
        if 760 < sx < 1800 and 300 < sy < 900:
            continue
        r = rng.choice([5, 7, 9, 12, 15])
        _sparkle(d, sx, sy, r, (198, 156, 64, rng.randint(70, 150)))

    # line icons placed on the ribbons
    gold_line = (168, 126, 48, 120)
    _icon_chip(d, 330, 600, 34, gold_line)
    _icon_frame(d, 2185, 548, 40, gold_line)
    _icon_cursor(d, 520, 900, 36, gold_line)
    _icon_play(d, 2300, 760, 30, gold_line)
    _icon_chip(d, 1830, 860, 24, (168, 126, 48, 90))

    deco = deco.filter(ImageFilter.GaussianBlur(0.6))
    base = Image.alpha_composite(base, deco)

    # mark
    mark_size = 1500
    mask = _mark_mask(mark_size, ss=3)
    mark = _shade_mark(mask, "gold", mark_size)
    bbox = mark.getbbox()
    mark = mark.crop(bbox)
    target_w = 540
    mark = mark.resize((target_w, int(mark.size[1] * target_w / mark.size[0])), Image.LANCZOS)
    mx = (W - mark.size[0]) // 2
    my = 292
    # soft shadow under mark
    sh_a = mark.split()[3].point(lambda v: int(v * 0.20))
    sh_rgb = Image.new("RGBA", mark.size, (96, 70, 26, 0))
    sh_rgb.putalpha(sh_a)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste(sh_rgb, (mx + 6, my + 14), sh_rgb)
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    base = Image.alpha_composite(base, shadow)
    base.alpha_composite(mark, (mx, my))

    # wordmark (tracked, auto-fitted to the banner width)
    word = spec["word"]
    tracking = 5
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    word_size = _fit_word_size(probe, word, 118, tracking, W - 240)
    wf = font("sans_bold", word_size)
    widths = [wf.getlength(ch) for ch in word]
    total = sum(widths) + tracking * (len(word) - 1)
    x = (W - total) / 2
    wy = my + mark.size[1] + 78
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    for ch, cw in zip(word, widths):
        td.text((x, wy), ch, font=wf, fill=ESPRESSO + (255,))
        x += cw + tracking
    base = Image.alpha_composite(base, txt)

    # tagline
    tag = spec["tagline"]
    if tag:
        tf = font("sans_light", 58)
        tw = tf.getlength(tag) + 1.6 * (len(tag) - 1)
        if tw > W - 300:
            tf = font("sans_light", max(22, int(58 * (W - 300) / tw)))
            tw = tf.getlength(tag) + 1.6 * (len(tag) - 1)
        x = (W - tw) / 2
        ty = wy + 168
        td2 = ImageDraw.Draw(base)
        for ch in tag:
            td2.text((x, ty), ch, font=tf, fill=ESPRESSO_SOFT + (255,))
            x += tf.getlength(ch) + 1.6

    out = base.convert("RGB")
    out.save(dst, "PNG", optimize=True)
    print("wrote", dst, f"({dst.stat().st_size / 1024 / 1024:.2f} MB)")
    return [dst]


# ------------------------------------------------------------------ Episode 1 Shorts cover 2160x3840
def _fractal_bolt(rng: random.Random, p0, p1, rough=0.24, depth=5):
    pts = [tuple(p0), tuple(p1)]
    for d in range(depth):
        new = []
        for a, b in zip(pts, pts[1:]):
            mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
            off = rng.uniform(-1, 1) * L * rough * (0.62 ** d)
            new.extend([a, (mx + nx * off, my + ny * off)])
        new.append(pts[-1])
        pts = new
    return pts


def _draw_bolt(draw, rng, p0, p1, width, main_layer, glow_layer, depth=5, branches=4, rough=0.24, palette=None):
    P = palette or {}
    pts = _fractal_bolt(rng, p0, p1, rough=rough, depth=depth)
    # branches
    branches_pts = []
    for _ in range(branches):
        i = rng.randint(len(pts) // 5, len(pts) * 4 // 5)
        bx, by = pts[i]
        ang = rng.uniform(-0.9, 0.9) + (0.55 if p1[1] > p0[1] else math.pi - 0.55)
        blen = rng.uniform(90, 260)
        ex, ey = bx + math.cos(ang) * blen, by + math.sin(ang) * blen
        branches_pts.append(_fractal_bolt(rng, (bx, by), (ex, ey), rough=0.3, depth=depth - 1))
    # glow layer: wide soft strokes
    draw.line(pts, fill=P.get("bolt_glow1", (255, 150, 40, 150)), width=int(width * 4.2), joint="curve")
    draw.line(pts, fill=P.get("bolt_glow2", (255, 190, 80, 120)), width=int(width * 2.2), joint="curve")
    for bp in branches_pts:
        draw.line(bp, fill=P.get("bolt_glow3", (255, 150, 40, 110)), width=int(width * 2.2), joint="curve")
    # core layer
    main_layer.line(pts, fill=P.get("bolt_core", (255, 158, 44, 255)), width=int(width * 1.25), joint="curve")
    main_layer.line(pts, fill=P.get("bolt_hot", (255, 243, 208, 255)), width=max(3, int(width * 0.55)), joint="curve")
    for bp in branches_pts:
        main_layer.line(bp, fill=P.get("bolt_branch", (255, 170, 60, 235)), width=max(2, int(width * 0.5)), joint="curve")
        main_layer.line(bp, fill=P.get("bolt_branch_hot", (255, 240, 200, 235)), width=max(1, int(width * 0.22)), joint="curve")
    return pts


def make_cover(spec=None):
    """Render the 9:16 Shorts cover. `spec` may override badge/lines/stem/colours
    (see COVER_DEFAULTS + normalize_cover_spec). Without a spec the original
    Episode 1 cover is reproduced and overwritten, exactly like before."""
    if spec is None:
        spec = normalize_cover_spec({})
        spec["overwrite"] = True
    else:
        spec = normalize_cover_spec(spec)
    YOUTUBE.mkdir(parents=True, exist_ok=True)
    stem = spec["stem"]
    dst = YOUTUBE / f"{stem}.png"
    jpg = YOUTUBE / f"{stem}.jpg"
    if not spec["overwrite"] and (dst.exists() or jpg.exists()):
        raise FileExistsError(
            f"{dst.name} / {jpg.name} already exists - change Output name or tick overwrite")
    P = cover_palette(spec["accent"], spec["highlight"])
    badge, line1, line2 = spec["badge"], spec["line1"], spec["line2"]
    W, H = 2160, 3840
    rng = random.Random(1207)
    nrng = np.random.default_rng(1207)

    # ---------- background
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W
    v = yy / H
    top = np.array([5, 9, 17], np.float32)
    mid = np.array([9, 19, 34], np.float32)
    bot = np.array([4, 7, 13], np.float32)
    g = np.where(v < 0.58, v / 0.58, (v - 0.58) / 0.42)
    bg = np.where((v < 0.58)[..., None], top + (mid - top) * g[..., None], mid + (bot - mid) * g[..., None])

    def radial(cx, cy, rx, ry, col, power=2.0):
        r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        f = np.clip(1.0 - r, 0, 1) ** power
        return f[..., None] * np.array(col, np.float32)

    bg = bg + radial(0.50 * W, 0.62 * H, 0.72 * W, 0.42 * H, P["bg_cool"], 1.9)      # cool halo behind phone
    bg = bg + radial(0.86 * W, 0.60 * H, 0.46 * W, 0.30 * H, P["bg_warm"], 2.1)        # warm right glow
    bg = bg + radial(0.50 * W, 0.17 * H, 0.80 * W, 0.20 * H, (10, 24, 40), 1.5)       # lift behind headline
    # soft cloud noise for depth
    small = nrng.normal(0, 1, (H // 24, W // 24)).astype(np.float32)
    cloud = np.asarray(Image.fromarray(small).resize((W, H), Image.BICUBIC), np.float32)
    bg = bg + cloud[..., None] * np.array([5, 9, 12], np.float32)
    # vignette
    vig = np.clip(1.0 - 0.42 * (((u - 0.5) / 0.62) ** 2 + ((v - 0.54) / 0.70) ** 2) ** 1.2, 0, 1)
    bg = bg * vig[..., None]
    base = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # faint PCB-style traces / dust behind the phone
    back = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(back)
    for _ in range(22):
        x0 = rng.uniform(0.04, 0.96) * W
        y0 = rng.uniform(0.46, 0.95) * H
        segs = [rng.choice([-1, 1]) * rng.uniform(120, 320) for _ in range(4)]
        pts = [(x0, y0)]
        horiz = rng.random() < 0.5
        for s in segs:
            lx, ly = pts[-1]
            pts.append((lx + s, ly) if horiz else (lx, ly + s * 0.7))
            horiz = not horiz
        bd.line(pts, fill=(70, 150, 190, rng.randint(14, 34)), width=rng.choice([3, 4, 5]), joint="curve")
        bd.ellipse((pts[-1][0] - 6, pts[-1][1] - 6, pts[-1][0] + 6, pts[-1][1] + 6), fill=(90, 180, 220, 46))
    back = back.filter(ImageFilter.GaussianBlur(0.8))
    base = Image.alpha_composite(base, back)

    # dust / stars
    dust = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(170):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([1.5, 2, 2, 3, 4, 5])
        a = rng.randint(22, 100)
        col = rng.choice([(140, 200, 235), (255, 220, 160), (200, 220, 240)])
        dd.ellipse((x - r, y - r, x + r, y + r), fill=col + (a,))
    base = Image.alpha_composite(base, dust.filter(ImageFilter.GaussianBlur(0.7)))

    # ---------- phone layer (axis-aligned, then tilted clockwise)
    PW, PH = 1360, 2240
    phone = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    pd = ImageDraw.Draw(phone)
    x0, y0, x1, y1 = 186, 120, 1174, 2110
    rad = 128

    def metal_frame():
        fx = np.arange(PW, dtype=np.float32)[None, :] / PW
        fy = np.arange(PH, dtype=np.float32)[:, None] / PH
        stops = [(0.13, (232, 240, 247)), (0.19, (160, 174, 188)), (0.34, (104, 118, 132)),
                 (0.55, (76, 90, 104)), (0.80, (48, 60, 74)), (0.88, (92, 106, 122)), (0.90, (176, 190, 204))]
        pos = np.array([s[0] for s in stops], np.float32)
        cols = np.array([s[1] for s in stops], np.float32)
        rgb = np.stack([np.interp(fx, pos, cols[:, c]) for c in range(3)], axis=-1)
        rgb = np.broadcast_to(rgb, (PH, PW, 3)).copy()
        rgb *= (0.82 + 0.26 * fy)[..., None]
        # warm bounce on right edge, cool on left
        warm = np.exp(-((fx - 0.86) / 0.05) ** 2) * (0.6 + 0.4 * np.exp(-((fy - 0.5) / 0.4) ** 2))
        rgb = rgb + warm[..., None] * np.array([80, 44, 10], np.float32)
        return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    frame = metal_frame()
    fmask = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(fmask).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=255)
    phone.paste(frame, (0, 0), fmask)
    pd = ImageDraw.Draw(phone)
    pd.rounded_rectangle((x0, y0, x1, y1), radius=rad, outline=(236, 242, 250, 120), width=5)
    pd.rounded_rectangle((x0 + 14, y0 + 16, x1 - 14, y1 - 16), radius=rad - 12, outline=(10, 16, 24, 150), width=5)

    # side buttons
    pd.rounded_rectangle((x1 - 6, 620, x1 + 16, 810), radius=9, fill=(150, 164, 180, 255))
    pd.rounded_rectangle((x1 - 6, 620, x1 + 8, 810), radius=8, fill=(214, 224, 236, 190))
    pd.rounded_rectangle((x0 - 16, 540, x0 + 6, 660), radius=9, fill=(150, 164, 180, 255))
    pd.rounded_rectangle((x0 - 16, 700, x0 + 6, 840), radius=9, fill=(150, 164, 180, 255))

    # black bezel + screen
    bx0, by0, bx1, by1 = x0 + 26, y0 + 26, x1 - 26, y1 - 26
    pd.rounded_rectangle((bx0, by0, bx1, by1), radius=rad - 20, fill=(4, 6, 10, 255))
    sx0, sy0, sx1, sy1 = x0 + 54, y0 + 54, x1 - 54, y1 - 54
    scr_r = rad - 42
    scr_mask = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(scr_mask).rounded_rectangle((sx0, sy0, sx1, sy1), radius=scr_r, fill=255)

    # screen background: navy gradient + halo glows
    syy, sxx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    scx, scy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
    chip_cx, chip_cy = (sx0 + sx1) / 2 + 6, sy0 + (sy1 - sy0) * 0.545
    sg = np.zeros((PH, PW, 3), np.float32)
    sg[:] = np.array([7, 13, 24], np.float32)
    r1 = np.sqrt(((sxx - chip_cx) / 430) ** 2 + ((syy - chip_cy) / 560) ** 2)
    sg += (np.clip(1 - r1, 0, 1) ** 1.9)[..., None] * np.array(P["screen_halo"], np.float32)
    r2 = np.sqrt(((sxx - (sx1 - 40)) / 380) ** 2 + ((syy - (sy1 - 120)) / 520) ** 2)
    sg += (np.clip(1 - r2, 0, 1) ** 2.0)[..., None] * np.array(P["screen_warm"], np.float32)
    sg += (np.exp(-((syy - sy0) / 240) ** 2) * 14)[..., None] * np.array(P["screen_tint"], np.float32)
    screen_img = Image.fromarray(np.clip(sg, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # screen reflections: diagonal soft streak
    refl = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    rd = ImageDraw.Draw(refl)
    rd.polygon([(sx0 - 100, sy0 + 120), (sx0 + 260, sy0 - 50), (sx0 + 640, sy0 - 50), (sx0 - 100, sy0 + 520)],
               fill=P["refl"] + (20,))
    rd.polygon([(sx0 - 100, sy0 + 700), (sx1 + 100, sy0 + 120), (sx1 + 100, sy0 + 230), (sx0 - 100, sy0 + 820)],
               fill=P["refl"] + (12,))
    refl = refl.filter(ImageFilter.GaussianBlur(6))
    screen_img = Image.alpha_composite(screen_img, refl)

    sd = ImageDraw.Draw(screen_img)

    # circuit traces radiating from the chip
    cx_pin_tip = 40
    chip_half = 158
    trace_cols = P["trace"]
    for side in ("t", "b", "l", "r"):
        for k in range(9):
            off = (k - 4) * 34
            col = rng.choice(trace_cols) + (rng.randint(90, 170),)
            lw = rng.choice([4, 5, 6])
            if side == "t":
                px, py = chip_cx + off, chip_cy - chip_half - cx_pin_tip - 12
                dx, dy = rng.choice([-1, 1]) * rng.uniform(20, 120), -rng.uniform(120, 420)
            elif side == "b":
                px, py = chip_cx + off, chip_cy + chip_half + cx_pin_tip + 12
                dx, dy = rng.choice([-1, 1]) * rng.uniform(20, 140), rng.uniform(140, 460)
            elif side == "l":
                px, py = chip_cx - chip_half - cx_pin_tip - 12, chip_cy + off
                dx, dy = -rng.uniform(90, 190), rng.choice([-1, 1]) * rng.uniform(10, 70)
            else:
                px, py = chip_cx + chip_half + cx_pin_tip + 12, chip_cy + off
                dx, dy = rng.uniform(70, 150), rng.choice([-1, 1]) * rng.uniform(10, 70)
            mid = (px + dx * 0.55, py + dy * 0.55)
            end = (px + dx, py + dy)
            sd.line([(px, py), mid, (mid[0] + (dx - dx * 0.55) * 0.15, mid[1] + (dy - dy * 0.55) * 0.55), end],
                    fill=col, width=lw, joint="curve")
            sd.ellipse((end[0] - 9, end[1] - 9, end[0] + 9, end[1] + 9), fill=P["trace_dot"] + (190,))

    # chip pins
    for side in ("t", "b", "l", "r"):
        for k in range(11):
            off = (k - 5) * 28
            if side in ("t", "b"):
                px, py = chip_cx + off, chip_cy + (-chip_half - cx_pin_tip if side == "t" else chip_half)
                sd.rounded_rectangle((px - 9, py, px + 9, py + cx_pin_tip), radius=6, fill=P["pin"] + (240,))
                sd.rounded_rectangle((px - 4, py + 3, px + 4, py + cx_pin_tip - 3), radius=3, fill=P["pin_hi"] + (230,))
            else:
                px, py = chip_cx + (-chip_half - cx_pin_tip if side == "l" else chip_half), chip_cy + off
                sd.rounded_rectangle((px, py - 9, px + cx_pin_tip, py + 9), radius=6, fill=P["pin"] + (240,))
                sd.rounded_rectangle((px + 3, py - 4, px + cx_pin_tip - 3, py + 4), radius=3, fill=P["pin_hi"] + (230,))

    # chip body
    c0x, c0y, c1x, c1y = chip_cx - chip_half, chip_cy - chip_half, chip_cx + chip_half, chip_cy + chip_half
    sd.rounded_rectangle((c0x, c0y, c1x, c1y), radius=30, fill=P["chip_fill"] + (255,), outline=P["chip_line"] + (255,), width=9)
    sd.rounded_rectangle((c0x + 16, c0y + 16, c1x - 16, c1y - 16), radius=22, fill=P["chip_inner"] + (255,),
                         outline=P["chip_inner_line"] + (230,), width=4)
    # die
    d0x, d0y, d1x, d1y = c0x + 62, c0y + 62, c1x - 62, c1y - 62
    sd.rounded_rectangle((d0x, d0y, d1x, d1y), radius=14, fill=P["die_fill"] + (255,), outline=P["die_line"] + (255,), width=6)
    # matrix of tiny pads
    for gy in range(9):
        for gx in range(9):
            if 2 <= gx <= 6 and 2 <= gy <= 6:
                continue
            px = d0x + 22 + gx * (d1x - d0x - 44) / 8
            py = d0y + 22 + gy * (d1y - d0y - 44) / 8
            sd.ellipse((px - 4.5, py - 4.5, px + 4.5, py + 4.5), fill=P["pad"] + (210,))
    # centre core
    sd.rounded_rectangle((chip_cx - 44, chip_cy - 44, chip_cx + 44, chip_cy + 44), radius=10,
                         fill=P["core_fill"] + (255,), outline=P["core_line"] + (255,), width=5)
    sd.rectangle((chip_cx - 18, chip_cy - 18, chip_cx + 18, chip_cy + 18), fill=P["core_centre"] + (255,))
    sd.line([(c0x + 28, c0y + 40), (c1x - 60, c0y - 2)], fill=(255, 255, 255, 46), width=7)

    # notch + speaker (draw above screen)
    pd.rounded_rectangle(((sx0 + sx1) / 2 - 108, sy0 + 26, (sx0 + sx1) / 2 + 108, sy0 + 68), radius=21, fill=(4, 6, 10, 255))
    pd.rounded_rectangle(((sx0 + sx1) / 2 - 46, sy0 + 43, (sx0 + sx1) / 2 + 6, sy0 + 51), radius=4, fill=(40, 52, 66, 255))
    pd.ellipse(((sx0 + sx1) / 2 + 36, sy0 + 38, (sx0 + sx1) / 2 + 56, sy0 + 58), fill=(18, 36, 56, 255))
    pd.ellipse(((sx0 + sx1) / 2 + 42, sy0 + 44, (sx0 + sx1) / 2 + 50, sy0 + 52), fill=(52, 96, 140, 255))

    # screen clipped onto phone
    phone.paste(screen_img, (0, 0), scr_mask)

    # ---------- lightning (drawn over the phone, clipped to phone layer bounds w/ glow)
    bolt_glow = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    bolt_core = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    bgd = ImageDraw.Draw(bolt_glow)
    bcd = ImageDraw.Draw(bolt_core)
    bolt_rng = random.Random(88)

    top_bolt_pts = _draw_bolt(bgd, bolt_rng, (chip_cx + 96, sy0 + 20), (chip_cx - 10, chip_cy - chip_half - 6), 19,
                              bcd, bgd, depth=5, branches=6, rough=0.23, palette=P)
    bot_bolt_pts = _draw_bolt(bgd, bolt_rng, (chip_cx - 6, chip_cy + chip_half + 4), (chip_cx - 118, sy1 - 26), 19,
                              bcd, bgd, depth=5, branches=6, rough=0.23, palette=P)
    # small crackle on the chip edge
    _draw_bolt(bgd, bolt_rng, (chip_cx + chip_half - 6, chip_cy - 44), (chip_cx + chip_half + 128, chip_cy - 128), 9,
               bcd, bgd, depth=4, branches=1, rough=0.3, palette=P)

    # sparks + embers
    spark_core = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    spd = ImageDraw.Draw(spark_core)
    for pts in (top_bolt_pts, bot_bolt_pts):
        for _ in range(46):
            i = rng.randint(0, len(pts) - 1)
            px, py = pts[i]
            ox, oy = rng.gauss(0, 58), rng.gauss(0, 58)
            x, y = px + ox, py + oy
            if i % 4 == 0:  # short ember dash along the bolt direction
                a = rng.uniform(0, math.pi)
                L = rng.uniform(8, 26)
                col = rng.choice(P["spark"])
                spd.line([(x - math.cos(a) * L, y - math.sin(a) * L), (x + math.cos(a) * L, y + math.sin(a) * L)],
                         fill=col + (rng.randint(150, 240),), width=rng.choice([3, 4, 5]))
            else:
                r = rng.choice([2.5, 3.5, 4.5, 6, 8])
                spd.ellipse((x - r, y - r, x + r, y + r), fill=P["ember"] + (rng.randint(120, 240),))
    for _ in range(70):
        x, y = rng.gauss(PW * 0.54, 260), rng.gauss(PH * 0.5, 520)
        r = rng.choice([2, 3, 4, 6])
        spd.ellipse((x - r, y - r, x + r, y + r), fill=P["ember2"] + (rng.randint(70, 190),))

    glow_wide = bolt_glow.filter(ImageFilter.GaussianBlur(88))
    glow_soft = bolt_glow.filter(ImageFilter.GaussianBlur(34))
    glow_mid = bolt_glow.filter(ImageFilter.GaussianBlur(11))
    core_soft = bolt_core.filter(ImageFilter.GaussianBlur(1.6))
    spark_soft = spark_core.filter(ImageFilter.GaussianBlur(6))

    # assemble phone layer: body + screen (already in phone) -> glows -> core -> sparks
    phone = Image.alpha_composite(phone, _add(glow_wide, 0.50))
    phone = Image.alpha_composite(phone, _add(glow_soft, 1.0))
    phone = Image.alpha_composite(phone, _add(glow_mid, 1.0))
    phone = Image.alpha_composite(phone, core_soft)
    phone = Image.alpha_composite(phone, spark_core)
    phone = Image.alpha_composite(phone, _add(spark_soft, 0.65))

    # rotate clockwise so phone leans top-right -> bottom-left
    phone = phone.rotate(-13, resample=Image.BICUBIC, expand=True)
    ppx = int(W * 0.535 - phone.size[0] / 2)
    ppy = int(H * 0.675 - phone.size[1] / 2)

    # ambient halo *behind* the phone
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse((W * 0.26, H * 0.60, W * 0.86, H * 0.86), fill=P["halo1"] + (46,))
    hd.ellipse((W * 0.30, H * 0.64, W * 0.74, H * 0.82), fill=P["halo2"] + (40,))
    halo = halo.filter(ImageFilter.GaussianBlur(110))
    base = Image.alpha_composite(base, halo)

    # wide glow behind + phone pasted
    shadow_halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shadow_halo)
    shd.rounded_rectangle((W * 0.22, H * 0.46, W * 0.86, H * 0.96), radius=200, fill=(0, 0, 0, 140))
    shadow_halo = shadow_halo.filter(ImageFilter.GaussianBlur(70))
    base = Image.alpha_composite(base, shadow_halo)
    base.alpha_composite(phone, (ppx, ppy))

    # ---------- typography (rendered separately, then placed)
    # Badge pill (kept inside the central 2:3 safe area of a 9:16 Shorts cover:
    # a centred 2160x3240 crop drops 300 px top and bottom)
    if badge:
        ep_font = font("sans_bold", 118)
        label = badge
        tr = 6
        lw = sum(ep_font.getlength(c) for c in label) + tr * (len(label) - 1)
        pill_w, pill_h = max(548, int(math.ceil(lw)) + 152), 196
        pill = Image.new("RGBA", (W, 760), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(pill)
        px0, py0 = (W - pill_w) // 2, 320
        pdraw.rounded_rectangle((px0, py0, px0 + pill_w, py0 + pill_h), radius=pill_h // 2,
                                fill=P["pill_fill"] + (150,), outline=P["pill_line"] + (255,), width=13)
        pill_glow = add_glow(pill, 24, 1.5, tint=P["pill_glow"])
        pill = Image.alpha_composite(_add(pill_glow, 0.95), pill)
        # inner rim highlight
        ImageDraw.Draw(pill).rounded_rectangle((px0 + 14, py0 + 12, px0 + pill_w - 14, py0 + pill_h - 12),
                                               radius=(pill_h - 24) // 2, outline=P["pill_rim"] + (70,), width=3)
        lx = (W - lw) / 2
        ly = py0 + (pill_h - 118) / 2 - 18
        ldraw = ImageDraw.Draw(pill)
        for ch in label:
            ldraw.text((lx, ly), ch, font=ep_font, fill=P["pill_text"] + (255,))
            lx += ep_font.getlength(ch) + tr
        base.alpha_composite(pill, (0, 0))

    # ---------- headline lines (Devanagari / Latin, auto-fitted to the safe area)
    y = 612
    line2_w = 0
    ul_y = 0
    if line1:
        m1 = hindi_mask(line1, 420)
        k1 = min(1880 / m1.size[0], 533 / m1.size[1])
        bw1, bh1 = max(1, round(m1.size[0] * k1)), max(1, round(m1.size[1] * k1))
        m1 = m1.resize((bw1, bh1), Image.LANCZOS)
        t1 = colorize(m1, (250, 243, 227), (238, 226, 204))
        x1 = (W - bw1) // 2
        y1 = y
        # soft shadow for depth
        sh1 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh1a = m1.point(lambda v: int(v * 0.55))
        sh_rgb = Image.new("RGBA", m1.size, (0, 0, 0, 0))
        sh_rgb.putalpha(sh1a)
        sh1.paste(sh_rgb, (x1 + 6, y1 + 16), sh_rgb)
        sh1 = sh1.filter(ImageFilter.GaussianBlur(18))
        base = Image.alpha_composite(base, sh1)
        base.alpha_composite(t1, (x1, y1))
        y = y1 + bh1 + 34
    if line2:
        m2 = hindi_mask(line2, 420)
        k2 = min(1730 / m2.size[0], 557 / m2.size[1])
        bw2, bh2 = max(1, round(m2.size[0] * k2)), max(1, round(m2.size[1] * k2))
        m2 = m2.resize((bw2, bh2), Image.LANCZOS)
        t2 = colorize(m2, P["line2_top"], P["line2_bot"])
        x2 = (W - bw2) // 2
        y2 = y
        # warm glow behind line 2
        g2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ga = m2.filter(ImageFilter.GaussianBlur(34)).point(lambda v: min(255, int(v * 1.25)))
        grgb = Image.new("RGBA", m2.size, P["warm_glow"] + (0,))
        grgb.putalpha(ga)
        g2.paste(grgb, (x2, y2 + 6), grgb)
        # tighter glow
        g3 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ga2 = m2.filter(ImageFilter.GaussianBlur(10)).point(lambda v: min(255, int(v * 0.7)))
        grgb2 = Image.new("RGBA", m2.size, P["warm_glow2"] + (0,))
        grgb2.putalpha(ga2)
        g3.paste(grgb2, (x2, y2), grgb2)
        base = Image.alpha_composite(base, g2)
        base = Image.alpha_composite(base, g3)
        # shadow under the highlight line
        sh2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh2a = m2.point(lambda v: int(v * 0.5))
        sh2_rgb = Image.new("RGBA", m2.size, (30, 12, 0, 0))
        sh2_rgb.putalpha(sh2a)
        sh2.paste(sh2_rgb, (x2 + 6, y2 + 16), sh2_rgb)
        sh2 = sh2.filter(ImageFilter.GaussianBlur(18))
        base = Image.alpha_composite(base, sh2)
        base.alpha_composite(t2, (x2, y2))
        line2_w = bw2
        ul_y = y2 + bh2 + 40

    # underline
    if line2_w:
        ul = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ud = ImageDraw.Draw(ul)
        ul_w = line2_w - 40
        ud.rounded_rectangle(((W - ul_w) // 2, ul_y, (W + ul_w) // 2, ul_y + 16), radius=8,
                             fill=P["underline"] + (255,))
        base = Image.alpha_composite(base, _add(Image.fromarray(np.dstack([
            np.zeros((H, W, 3), np.uint8) + np.array(P["warm_glow"], np.uint8),
            np.asarray(ul.filter(ImageFilter.GaussianBlur(22)))[..., 3] // 2]), "RGBA"), 0.9))
        base = Image.alpha_composite(base, ul)

    # ---------- finishing: bloom, particles overlay, vignette, grain
    arr = np.asarray(base.convert("RGB"), np.float32) / 255.0
    lum = arr.max(axis=2)
    bright = np.clip((lum - 0.62) / 0.38, 0, 1)[..., None] * arr
    for radius, gain in [(18, 0.30), (52, 0.26), (130, 0.18)]:
        b = np.asarray(Image.fromarray(np.clip(bright * 255, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius)), np.float32) / 255.0
        arr = 1.0 - (1.0 - arr) * (1.0 - np.clip(b * gain, 0, 1))

    # floating foreground bokeh (few, soft)
    bok = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd2 = ImageDraw.Draw(bok)
    for _ in range(26):
        x, y = rng.uniform(0, W), rng.uniform(0.42 * H, 0.98 * H)
        r = rng.uniform(10, 46)
        col = rng.choice([(255, 180, 90), (120, 200, 240), (255, 210, 140)])
        bd2.ellipse((x - r, y - r, x + r, y + r), fill=col + (rng.randint(22, 60),))
    bok = bok.filter(ImageFilter.GaussianBlur(9))
    ba = np.asarray(bok, np.float32) / 255.0
    arr = 1.0 - (1.0 - arr) * (1.0 - ba[..., :3] * ba[..., 3:4])

    # vignette + grain + gentle contrast
    uu, vv = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32))
    vg = np.clip(1.0 - 0.34 * (((uu - 0.5) / 0.62) ** 2 + ((vv - 0.52) / 0.74) ** 2) ** 1.35, 0, 1)
    arr = arr * vg[..., None]
    grain = nrng.normal(0, 0.009, (H, W, 1)).astype(np.float32)
    arr = np.clip(arr + grain, 0, 1)
    arr = np.clip((arr - 0.5) * 1.045 + 0.5, 0, 1)
    out = Image.fromarray((arr * 255 + 0.5).astype(np.uint8), "RGB")
    out.save(dst, "PNG", optimize=True)
    out.save(jpg, "JPEG", quality=93, subsampling=0, optimize=True)
    print("wrote", dst, f"({dst.stat().st_size / 1024 / 1024:.2f} MB)")
    print("wrote", jpg, f"({jpg.stat().st_size / 1024 / 1024:.2f} MB)")
    return [dst, jpg]


def _add(layer: Image.Image, gain: float) -> Image.Image:
    """Scale an RGBA layer's alpha (for glow strength)."""
    r, g, b, a = layer.split()
    a = a.point(lambda v: min(255, int(v * gain)))
    return Image.merge("RGBA", (r, g, b, a))


# ------------------------------------------------------------------ main
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    only, spec_path = [], None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--only":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                only.append(argv[i])
                i += 1
            continue
        if arg == "--spec":
            if i + 1 >= len(argv):
                raise SystemExit("--spec needs a JSON file path")
            spec_path = argv[i + 1]
            i += 2
            continue
        i += 1
    cover_spec, banner_spec = None, None
    if spec_path:
        raw = json.loads(Path(spec_path).read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            raise SystemExit("--spec must contain a JSON object")
        # either {"cover": {...}, "banner": {...}} or a flat single-target object
        cover_spec = raw.get("cover", raw if not ({"banner"} & set(raw)) else None)
        banner_spec = raw.get("banner", raw if "cover" not in raw and ("word" in raw or "tagline" in raw) else None)
    jobs = {
        "mark": make_mark_assets,
        "banner": lambda: make_banner(banner_spec),
        "cover": lambda: make_cover(cover_spec),
    }
    for name, fn in jobs.items():
        if only and name not in only:
            continue
        fn()


if __name__ == "__main__":
    main()
