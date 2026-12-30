"""Draw all missing Episode 02 assets in the Episode 01 visual style.

Every output is written to projects/abundance_future_ep02/art/ep02 (the new
Episode 02 asset folder). Episode 01 files are only read, never written.
Reused plates stay where they are; nothing here overwrites them.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from chrome import text_sprite
from config import ART_DIR, HELPERS_DIR, LABELS_DIR, W, H

SS = 2  # supersampling for figure sprites

INK = (26, 19, 17)
WARM_BLACK = (16, 12, 11)
GOLD = (217, 178, 105)
BRIGHT_GOLD = (250, 214, 132)
BRASS = (176, 128, 52)
IVORY = (244, 238, 223)
TEAL = (74, 190, 184)
TEAL_LIGHT = (168, 236, 228)
WOOD_DARK = (62, 36, 24)
WOOD = (108, 62, 34)
WOOD_LIGHT = (150, 92, 50)
WOOD_PALE = (178, 116, 64)
CRIMSON = (120, 38, 30)
PARCHMENT = (214, 188, 144)
PARCHMENT_DARK = (180, 148, 104)
BROWN_INK = (70, 42, 24)

# geometry shared with visuals.py (map sprite is 900x620; A/B in map pixels)
MAP_SIZE = (900, 620)
MAP_A = (240, 390)
MAP_B = (660, 220)
MAP_CTRL = (420, 90)
BOX_SIZE = (700, 560)
BOX_POS = (190, 360)  # design position used for fx.dim_labels


def out_path(name: str) -> Path:
    return ART_DIR / name


def helper_path(name: str) -> Path:
    return HELPERS_DIR / name


def label_path(name: str) -> Path:
    return LABELS_DIR / name


# ------------------------------------------------------------------ generic helpers
def _save(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


def _canvas(w: int, h: int, rgba: bool = True):
    mode = "RGBA" if rgba else "RGB"
    colour = (0, 0, 0, 0) if rgba else (0, 0, 0)
    return Image.new(mode, (w * SS, h * SS), colour)


def _down(img: Image.Image, w: int, h: int) -> Image.Image:
    return img.resize((w, h), Image.LANCZOS)


def _vertical(stops, w, h):
    """stops: [(pos0..1, (r,g,b)), ...] -> float32 array h x w x 3."""
    ys = np.linspace(0, 1, h, dtype=np.float32)
    xs = np.linspace(0, 1, w, dtype=np.float32)
    out = np.zeros((h, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (ys >= p0) & (ys <= p1)
        if p1 <= p0:
            continue
        t = ((ys[m] - p0) / (p1 - p0))[:, None]
        out[m] = np.array(c0, dtype=np.float32) * (1 - t) + np.array(c1, dtype=np.float32) * t
    return out[:, None, :] * np.ones((1, w, 1), dtype=np.float32)


def _radial_add(arr, cx, cy, rx, ry, colour, strength):
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    m = np.clip(1.0 - r, 0.0, 1.0) ** 1.7 * strength
    arr += m[..., None] * np.array(colour, dtype=np.float32)


def _vignette(arr, strength=0.45, rx=0.72, ry=0.72):
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) / 2) / (w / 2)
    ny = (yy - (h - 1) / 2) / (h / 2)
    r = np.sqrt((nx / rx) ** 2 + (ny / ry) ** 2)
    m = np.clip((r - 0.45) / 0.9, 0.0, 1.0) ** 1.5
    arr *= (1.0 - strength * m)[..., None]


def _grain(arr, amount=4.0, seed=7):
    rng = np.random.default_rng(seed)
    arr += rng.normal(0, amount, arr.shape[:2]).astype(np.float32)[..., None]
    return arr


def _finish_plate(arr) -> Image.Image:
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _with_glow(layer: Image.Image, blur=8, gain=1.25, tint=(255, 196, 104)) -> Image.Image:
    alpha = layer.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(
        lambda v: min(255, int(v * gain)))
    glow = Image.new("RGBA", layer.size, tint + (0,))
    glow.putalpha(alpha)
    return Image.alpha_composite(glow, layer)


def _glow_line(target: Image.Image, pts, fill, width, blur=10, gain=1.2, tint=None):
    layer = Image.new("RGBA", target.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line(pts, fill=fill, width=width, joint="curve")
    gl = _with_glow(layer, blur=blur, gain=gain, tint=tint or fill[:3])
    target.alpha_composite(gl)


def _bezier(p0, p1, p2, n=48):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    return pts


# ------------------------------------------------------------------ helpers / plates
def gen_stage_table() -> None:
    arr = _vertical([(0.0, (28, 19, 17)), (0.40, (66, 39, 28)), (0.52, (88, 52, 32)),
                     (0.523, (118, 72, 42)), (0.66, (82, 46, 28)), (1.0, (30, 18, 14))], W, H)
    # wall wood panels
    for x in range(0, W + 135, 135):
        arr[:, max(0, x - 1):min(W, x + 2), :] *= 0.82
    # table top highlight
    arr[1002:1010, :, :] = arr[1002:1010, :, :] * 1.35 + 18
    _radial_add(arr, 540, 470, 520, 470, (240, 160, 84), 0.38)
    # planks on table
    for y in (1110, 1235, 1390, 1580, 1800):
        arr[y:y + 3, :, :] *= 0.72
    # darken lower band for text
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    m = np.clip((yy - 1060) / 520.0, 0.0, 1.0)
    arr *= (1.0 - 0.52 * m)
    _vignette(arr, 0.5)
    _grain(arr, 3.5, 11)
    _save(_finish_plate(arr), helper_path("stage_table.png"))


def gen_stage_dark() -> None:
    arr = _vertical([(0.0, (18, 14, 14)), (0.45, (44, 29, 24)), (0.7, (30, 21, 19)), (1.0, (12, 10, 10))], W, H)
    _radial_add(arr, 540, 560, 640, 620, (210, 140, 80), 0.20)
    _radial_add(arr, 540, 1330, 620, 420, (40, 50, 60), 0.08)
    # faint floor rings
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for r in (260, 420, 600, 800):
        d.ellipse((540 - r * 1.5, 1040 - r * 0.22, 540 + r * 1.5, 1040 + r * 0.22),
                  outline=(217, 178, 105, 18), width=2)
    layer = layer.filter(ImageFilter.GaussianBlur(1.2))
    img = Image.alpha_composite(_finish_plate(arr).convert("RGBA"), layer)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    _vignette(arr, 0.55)
    _grain(arr, 3.0, 17)
    _save(_finish_plate(arr), helper_path("stage_dark.png"))


def gen_scrim_lower() -> None:
    arr = np.zeros((H, W, 4), dtype=np.float32)
    yy = np.arange(H, dtype=np.float32)
    t = np.clip((yy - 1040) / 360.0, 0.0, 1.0)
    t = t * t * (3 - 2 * t)
    alpha = 215 * t
    alpha = np.maximum(alpha, 55 * np.clip((yy - 860) / 260.0, 0, 1))
    arr[..., 0], arr[..., 1], arr[..., 2] = 12, 9, 9
    arr[..., 3] = alpha[:, None]
    _save(Image.fromarray(arr.astype(np.uint8), "RGBA"), helper_path("scrim_lower.png"))


def gen_black() -> None:
    arr = np.zeros((H, W, 3), dtype=np.float32) + 6
    _grain(arr, 1.0, 5)
    _save(_finish_plate(arr), helper_path("black.png"))


def gen_sepia_overlay() -> None:
    rng = np.random.default_rng(21)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - 540) / 540.0
    ny = (yy - 960) / 960.0
    r = np.sqrt(nx * nx + ny * ny)
    base_a = 46 + rng.normal(0, 8, (H, W)).astype(np.float32)
    vig_a = np.clip((r - 0.35) / 0.75, 0, 1) ** 1.6 * 170
    arr = np.zeros((H, W, 4), dtype=np.float32)
    arr[..., 0], arr[..., 1], arr[..., 2] = 150, 104, 58
    arr[..., 3] = np.clip(base_a + vig_a, 0, 210)
    _save(Image.fromarray(arr.astype(np.uint8), "RGBA"), out_path("fx_sepia.png"))


# ------------------------------------------------------------------ axes / time line
def _axis_layer(size, origin, end, colour, width=14, ticks=False) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line([origin, end], fill=colour + (255,), width=width)
    r = width // 2 + 2
    d.ellipse((origin[0] - r, origin[1] - r, origin[0] + r, origin[1] + r), fill=colour + (255,))
    if ticks:
        dx, dy = end[0] - origin[0], end[1] - origin[1]
        length = math.hypot(dx, dy)
        ux, uy = dx / length, dy / length
        px, py = -uy, ux
        n = int(length // (30 * SS))
        for i in range(2, n + 1):
            cx, cy = origin[0] + ux * i * 30 * SS, origin[1] + uy * i * 30 * SS
            major = (i % 5 == 0)
            half = (20 if major else 11) * SS
            w = 7 if major else 4
            d.line([(cx - px * half, cy - py * half), (cx + px * half, cy + py * half)],
                   fill=colour + (255,), width=w)
    return layer


def gen_axes3() -> None:
    size = 600 * SS
    origin = (110 * SS, 470 * SS)
    axes = {
        "x": ((110 * SS, 470 * SS), (540 * SS, 470 * SS)),
        "y": ((110 * SS, 470 * SS), (110 * SS, 50 * SS)),
        "z": ((110 * SS, 470 * SS), (350 * SS, 290 * SS)),
    }
    layers = {}
    for name, (a, b) in axes.items():
        layer = _axis_layer((size, size), a, b, GOLD, width=15)
        layers[name] = _with_glow(layer, blur=18, gain=1.15, tint=(255, 180, 90))
        _save(_down(layers[name], 600, 600), out_path(f"fx_axes3_{name}.png"))
    comp = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for layer in layers.values():
        comp = Image.alpha_composite(comp, layer)
    _save(_down(comp, 600, 600), out_path("fx_axes3.png"))


def gen_axis_time() -> None:
    size = 600 * SS
    origin = (110 * SS, 470 * SS)
    end = (560 * SS, 120 * SS)
    layer = _axis_layer((size, size), origin, end, TEAL, width=15, ticks=True)
    layer = _with_glow(layer, blur=18, gain=1.1, tint=(70, 220, 215))
    _save(_down(layer, 600, 600), out_path("fx_axis_time.png"))


def _timeline_layer(left_dim: bool = False) -> Image.Image:
    w, h = 1080, 280
    layer = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = 108 * SS
    x0, x1 = 96 * SS, 984 * SS
    line_col = GOLD + (255,)
    # right half + arrow always full
    d.line([(540 * SS, y), (x1, y)], fill=line_col, width=5 * SS)
    d.polygon([(x1 + 22 * SS, y), (x1 - 12 * SS, y - 16 * SS), (x1 - 12 * SS, y + 16 * SS)], fill=line_col)
    # left arrow / line: dimmed for the one-way timeline variant
    la = 70 if left_dim else 255
    d.line([(x0, y), (540 * SS, y)], fill=GOLD + (la,), width=5 * SS)
    for seg_x in range(x0 + 12 * SS, 540 * SS, 42 * SS):
        if left_dim:
            # knock out dashes by drawing transparent gaps is hard; overlay thin dark gaps with transparent
            pass
    d.polygon([(x0 - 22 * SS, y), (x0 + 12 * SS, y - 16 * SS), (x0 + 12 * SS, y + 16 * SS)], fill=GOLD + (la,))
    # tick marks
    for tx in (315, 540, 765):
        d.line([(tx * SS, y - 13 * SS), (tx * SS, y + 13 * SS)], fill=IVORY + (220,), width=4 * SS)
    if left_dim:
        # dashed left half: erase gaps
        for gx in range(x0 + 18 * SS, 520 * SS, 44 * SS):
            d.line([(gx, y - 8 * SS), (gx + 20 * SS, y - 8 * SS)], fill=(0, 0, 0, 0), width=12 * SS)
    layer = _with_glow(layer, blur=12, gain=1.05, tint=(255, 190, 100))
    img = _down(layer, w, h)
    # labels rendered with Chrome/Tiro
    specs = [("बीता कल", 0, 360, 0.95 if not left_dim else 0.48),
             ("आज", 360, 360, 1.0), ("आने वाला कल", 720, 360, 1.0)]
    for i, (text, lx, lw, alpha) in enumerate(specs):
        key = ["past", "today", "future"][i]
        cached = label_path(f"timeline_{key}.png")
        if not cached.exists():
            spr = text_sprite(text, 360, 72, 42, "#F4EEDF" if key != "today" else "#FFD98A",
                              tag=f"label_tl_{key}", align="center", top=2, line_height=1.35)
            _save(spr, cached)
        spr = Image.open(cached).convert("RGBA")
        if alpha < 1:
            a = spr.getchannel("A").point(lambda v: int(v * alpha))
            spr.putalpha(a)
        img.alpha_composite(spr, (lx, 154))
    return img


def gen_timeline() -> None:
    _save(_timeline_layer(False), out_path("fx_timeline.png"))
    _save(_timeline_layer(True), out_path("fx_timeline_leftdim.png"))
    # glowing dot 44x44
    n = 44
    arr = np.zeros((n, n, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    r = np.sqrt((xx - 21.5) ** 2 + (yy - 21.5) ** 2)
    halo = np.clip(1 - r / 21.0, 0, 1) ** 2 * 170
    core = np.clip(1 - r / 8.5, 0, 1) ** 0.5
    arr[..., 0] = 255
    arr[..., 1] = 205 + 40 * core
    arr[..., 2] = 120 + 90 * core
    arr[..., 3] = np.clip(halo + 255 * core, 0, 255)
    _save(Image.fromarray(arr.astype(np.uint8), "RGBA"), out_path("fx_timeline_dot.png"))


# ------------------------------------------------------------------ map + question
def gen_map() -> None:
    w, h = 900, 620
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    rng = np.random.default_rng(31)
    # parchment body
    box = (26, 22, w - 26, h - 22)
    d.rounded_rectangle(box, radius=26, fill=PARCHMENT + (255,), outline=(96, 62, 36, 255), width=4)
    def blend(col, a):
        return tuple(int(round(PARCHMENT[i] * (1 - a) + col[i] * a)) for i in range(3)) + (255,)

    # blotchy ageing (opaque blended tones; ImageDraw does not alpha-blend)
    for _ in range(70):
        cx, cy = rng.uniform(40, w - 40), rng.uniform(40, h - 40)
        r = rng.uniform(20, 90)
        d.ellipse((cx - r, cy - r * 0.7, cx + r, cy + r * 0.7), fill=blend((150, 116, 74), rng.uniform(0.03, 0.10)))
    base = base.filter(ImageFilter.GaussianBlur(0.8))
    d = ImageDraw.Draw(base)
    # inner border
    d.rounded_rectangle((44, 40, w - 44, h - 40), radius=18, outline=blend((96, 62, 36), 0.75), width=2)
    # contours / hill hatch
    for k in range(4):
        pts = [(70 + k * 12, 430 + k * 26), (180, 390 + k * 22), (300, 440 + k * 18),
               (410, 420 + k * 26), (520, 470 + k * 14)]
        d.line(pts, fill=blend((110, 78, 48), 0.32), width=2)
    # river
    river = _bezier((520, 50), (470, 230), (610, 570), 40)
    for i in range(len(river) - 1):
        d.line([river[i], river[i + 1]], fill=blend((86, 112, 112), 0.55), width=11)
    # compass rose
    cx, cy = 126, 120
    d.ellipse((cx - 46, cy - 46, cx + 46, cy + 46), outline=blend((92, 56, 32), 0.78), width=3)
    d.ellipse((cx - 30, cy - 30, cx + 30, cy + 30), outline=blend((92, 56, 32), 0.45), width=2)
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        r1 = 34 if ang % 90 == 0 else 20
        d.line([(cx, cy), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=blend((92, 56, 32), 0.75), width=3 if ang % 90 == 0 else 2)
    # dotted route A -> B (curved)
    route = _bezier(MAP_A, MAP_CTRL, MAP_B, 64)
    for i in range(0, len(route) - 1, 2):
        d.line([route[i], route[i + 1]], fill=(104, 48, 28, 255), width=5)
    # markers
    for (mx, my) in (MAP_A, MAP_B):
        d.ellipse((mx - 20, my - 20, mx + 20, my + 20), fill=(246, 228, 190, 255),
                  outline=BROWN_INK + (255,), width=5)
        d.ellipse((mx - 8, my - 8, mx + 8, my + 8), fill=(150, 60, 32, 255))
    # labels क / ख (Chrome/Tiro)
    for key, text, lx, ly in (("ka", "क", 178, 332), ("kha", "ख", 652, 158)):
        cached = label_path(f"map_{key}.png")
        if not cached.exists():
            spr = text_sprite(text, 120, 96, 68, "#462A18", tag=f"label_map_{key}",
                              align="center", top=0, line_height=1.0)
            _save(spr, cached)
        base.alpha_composite(Image.open(cached).convert("RGBA"), (lx, ly))
    # edge vignette on parchment only
    arr = np.asarray(base).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = np.clip((r - 0.72) / 0.5, 0, 1)[..., None]
    arr[..., :3] *= (1 - 0.35 * vig)
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    _save(base, out_path("fx_map_ab.png"))
    # dot
    n = 40
    arr = np.zeros((n, n, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    rr = np.sqrt((xx - 19.5) ** 2 + (yy - 19.5) ** 2)
    halo = np.clip(1 - rr / 19.0, 0, 1) ** 2 * 160
    core = np.clip(1 - rr / 7.5, 0, 1) ** 0.5
    arr[..., 0], arr[..., 1], arr[..., 2] = 150, 60, 32
    arr[..., 0] = arr[..., 0] * (1 - core) + 255 * core
    arr[..., 1] = arr[..., 1] * (1 - core) + 210 * core
    arr[..., 2] = arr[..., 2] * (1 - core) + 110 * core
    arr[..., 3] = np.clip(halo + 255 * core, 0, 255)
    _save(Image.fromarray(arr.astype(np.uint8), "RGBA"), out_path("fx_map_dot.png"))


def gen_question() -> None:
    cached = label_path("question.png")
    if not cached.exists():
        # gold serif question mark via Tiro Devanagari (has Latin glyphs)
        spr = text_sprite("?", 360, 430, 330, "#E2B867", tag="label_question",
                          align="center", top=0, line_height=1.0, weight="normal")
        _save(spr, cached)
    spr = Image.open(cached).convert("RGBA")
    alpha = spr.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda v: min(255, int(v * 0.9)))
    glow = Image.new("RGBA", spr.size, (255, 170, 70, 0))
    glow.putalpha(alpha)
    _save(Image.alpha_composite(glow, spr), out_path("fx_question.png"))


# ------------------------------------------------------------------ props
def _box_polygons():
    top = [(160, 150), (430, 60), (650, 150), (380, 240)]
    front = [(160, 150), (380, 240), (380, 520), (160, 430)]
    side = [(380, 240), (650, 150), (650, 430), (380, 520)]
    return top, front, side


def _draw_box(age: float = 0.0, seed: int = 3) -> Image.Image:
    w, h = BOX_SIZE
    img = _canvas(w, h)
    rng = random.Random(seed)
    # age 0: fresh; 1: old
    def mix(c, target=(120, 108, 96)):
        return tuple(int(round(c[i] * (1 - 0.45 * age) + target[i] * 0.45 * age)) for i in range(3))
    top_c = mix(WOOD_PALE)
    front_c = mix(WOOD)
    side_c = mix(WOOD_DARK)
    trim_c = mix(GOLD)
    s = SS
    d = ImageDraw.Draw(img)

    def P(poly):
        return [(x * s, y * s) for x, y in poly]

    # shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((95 * s, 455 * s, 640 * s, 545 * s), fill=(0, 0, 0, 165))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16 * s)))
    d = ImageDraw.Draw(img)
    top, front, side = _box_polygons()
    d.polygon(P(side), fill=side_c + (255,))
    d.polygon(P(front), fill=front_c + (255,))
    d.polygon(P(top), fill=top_c + (255,))
    # grain / planks
    for frac in (0.34, 0.68):
        p0 = (160, 150 + (430 - 150) * frac)
        p1 = (380, 240 + (520 - 240) * frac)
        d.line(P([p0, p1]), fill=mix((58, 32, 20)) + (150,), width=3 * s)
        q0 = (380, 240 + (520 - 240) * frac)
        q1 = (650, 150 + (430 - 150) * frac)
        d.line(P([q0, q1]), fill=mix((44, 26, 18)) + (160,), width=3 * s)
    for _ in range(26 + int(age * 30)):
        face = rng.choice(["front", "side", "top"])
        u = rng.random()
        if face == "front":
            t = rng.random()
            x0, y0 = 160 + 220 * u, 150 + 70 * u + 280 * t
            x1, y1 = min(380, x0 + rng.uniform(18, 70)), min(520, y0 + rng.uniform(-6, 10))
            col = mix((70, 38, 22)) + (90,)
        elif face == "side":
            t = rng.random()
            x0, y0 = 380 + 270 * u, 240 - 90 * u + 280 * t
            x1, y1 = min(650, x0 + rng.uniform(18, 70)), min(520, y0 + rng.uniform(-6, 10))
            col = mix((40, 24, 16)) + (100,)
        else:
            t = rng.random()
            x0, y0 = 180 + 300 * u, 130 + 30 * t
            x1, y1 = x0 + rng.uniform(20, 60), y0 + rng.uniform(-10, 20)
            col = mix((205, 150, 92)) + (70,)
        d.line(P([(x0, y0), (x1, y1)]), fill=col, width=2 * s)
    # gold trim + edge highlights
    for a, b in [(top[0], top[1]), (top[1], top[2]), (top[2], top[3]), (top[3], top[0]),
                 (front[0], front[1]), (side[0], side[1]), (front[3], side[3])]:
        d.line(P([a, b]), fill=trim_c + (210,), width=5 * s)
    d.line(P([front[0], front[3]]), fill=trim_c + (150,), width=4 * s)
    d.line(P([side[1], side[2]]), fill=trim_c + (130,), width=4 * s)
    # corner brackets
    for bx, by in ((160, 150), (380, 240), (380, 520), (160, 430), (650, 150), (650, 430)):
        r = 15
        d.ellipse(((bx - r) * s, (by - r) * s, (bx + r) * s, (by + r) * s),
                  fill=mix(BRASS) + (255,), outline=mix((70, 42, 22)) + (255,), width=2 * s)
    # lock plate on front
    lock = [(270, 340), (302, 352), (302, 402), (270, 412), (238, 402), (238, 352)]
    d.polygon(P(lock), fill=mix(BRASS) + (255,), outline=mix((72, 44, 22)) + (255,))
    d.ellipse((262 * s, 362 * s, 278 * s, 378 * s), fill=(38, 26, 18, 255))
    d.rectangle((266 * s, 372 * s, 274 * s, 390 * s), fill=(38, 26, 18, 255))
    # side ring handle
    d.ellipse((490 * s, 340 * s, 550 * s, 400 * s), outline=mix(BRASS) + (255,), width=7 * s)
    # ageing cracks
    if age > 0:
        for _ in range(int(age * 18)):
            x0 = rng.uniform(175, 370)
            y0 = rng.uniform(175, 500)
            pts = [(x0, y0)]
            for _k in range(rng.randint(2, 5)):
                pts.append((x0 + rng.uniform(-25, 25), y0 + rng.uniform(8, 30)))
                x0, y0 = pts[-1]
            d.line(P(pts), fill=(30, 20, 16, int(120 + 100 * age)), width=2 * s)
        # worn light patches on top edges
        for _ in range(int(age * 10)):
            x0, y0 = rng.uniform(190, 600), rng.uniform(100, 220)
            d.ellipse(((x0 - 8) * s, (y0 - 4) * s, (x0 + 8) * s, (y0 + 4) * s),
                      fill=(220, 196, 160, 45))
    return _down(img, w, h)


def gen_boxes() -> None:
    _save(_draw_box(0.0, 3), out_path("prop_box.png"))
    _save(_draw_box(0.35, 5), out_path("prop_box_aged_worn.png"))
    _save(_draw_box(0.85, 9), out_path("prop_box_aged_old.png"))
    _save(_draw_box(0.35, 5), out_path("prop_box_aged.png"))


def _dim_dimension(name: str, text: str, pts, label_xy, label_size=48) -> Image.Image:
    """Full-frame transparent overlay: glowing edge + Devanagari label."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _glow_line(img, pts, BRIGHT_GOLD + (255,), 10, blur=16, gain=1.25, tint=(255, 190, 90))
    d = ImageDraw.Draw(img)
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=(255, 238, 190, 255))
    cached = label_path(f"dim_{name}.png")
    if not cached.exists():
        spr = text_sprite(text, 320, 84, label_size, "#FFE3A6", tag=f"label_dim_{name}",
                          align="center", top=4, line_height=1.35)
        _save(spr, cached)
    spr = Image.open(cached).convert("RGBA")
    x, y = label_xy
    img.alpha_composite(spr, (int(x - 160), int(y - 42)))
    return img


def gen_dim_labels() -> None:
    ox, oy = BOX_POS
    # box was drawn at 700x560 at BOX_POS, so local coords map 1:1
    length = _dim_dimension("length", "लंबाई", [(ox + 160, oy + 430), (ox + 380, oy + 520)], (ox + 270, oy + 560))
    width = _dim_dimension("width", "चौड़ाई", [(ox + 380, oy + 520), (ox + 650, oy + 430)], (ox + 560, oy + 560))
    height = _dim_dimension("height", "ऊँचाई", [(ox + 160, oy + 150), (ox + 160, oy + 430)], (ox + 48, oy + 290))
    comp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for name, im in (("length", length), ("width", width), ("height", height)):
        _save(im, out_path(f"fx_dim_labels_{name}.png"))
        comp = Image.alpha_composite(comp, im)
    _save(comp, out_path("fx_dim_labels.png"))


def _draw_clock(minutes: float) -> Image.Image:
    w, h = 460, 680
    img = _canvas(w, h)
    s = SS
    d = ImageDraw.Draw(img)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((70 * s, 600 * s, 400 * s, 662 * s), fill=(0, 0, 0, 160))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14 * s)))
    d = ImageDraw.Draw(img)
    # pendulous base + case
    d.rounded_rectangle((96 * s, 70 * s, 364 * s, 612 * s), radius=36 * s, fill=WOOD_DARK + (255,), outline=(34, 22, 16, 255), width=5 * s)
    d.rounded_rectangle((112 * s, 86 * s, 348 * s, 596 * s), radius=28 * s, outline=BRASS + (190,), width=4 * s)
    # arched crest
    d.pieslice((128 * s, 20 * s, 332 * s, 170 * s), 180, 360, fill=WOOD + (255,), outline=BRASS + (255,), width=5 * s)
    d.ellipse((216 * s, 42 * s, 244 * s, 70 * s), fill=BRASS + (255,))
    # pendulum window
    d.rounded_rectangle((150 * s, 430 * s, 310 * s, 570 * s), radius=24 * s, fill=(30, 22, 20, 255), outline=BRASS + (220,), width=4 * s)
    d.line([(230 * s, 446 * s), (214 * s, 520 * s)], fill=GOLD + (255,), width=5 * s)
    d.ellipse((194 * s, 508 * s, 244 * s, 558 * s), fill=BRASS + (255,), outline=BRIGHT_GOLD + (255,), width=3 * s)
    # dial
    cx, cy, R = 230 * s, 286 * s, 112 * s
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(230, 216, 184, 255), outline=BRASS + (255,), width=10 * s)
    d.ellipse((cx - R + 12 * s, cy - R + 12 * s, cx + R - 12 * s, cy + R - 12 * s), outline=(92, 70, 48, 200), width=2 * s)
    for i in range(60):
        a = math.radians(i * 6)
        major = (i % 5 == 0)
        r0 = (R - (23 if major else 13) * s)
        r1 = (R - 9 * s)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=(52, 40, 32, 255) if major else (110, 92, 72, 200), width=(5 if major else 2) * s)
    # hands (12:00 + minutes forward)
    h_ang = math.radians(minutes * 0.5 - 90)
    m_ang = math.radians(minutes * 6 - 90)
    d.line([(cx, cy), (cx + math.cos(h_ang) * R * 0.50, cy + math.sin(h_ang) * R * 0.50)], fill=(40, 30, 24, 255), width=10 * s)
    d.line([(cx, cy), (cx + math.cos(m_ang) * R * 0.78, cy + math.sin(m_ang) * R * 0.78)], fill=(40, 30, 24, 255), width=6 * s)
    d.ellipse((cx - 10 * s, cy - 10 * s, cx + 10 * s, cy + 10 * s), fill=BRASS + (255,))
    return _down(img, w, h)


def gen_clocks() -> None:
    for i, mins in enumerate((0, 20, 40, 60)):
        _save(_draw_clock(mins), out_path("prop_clock.png" if i == 0 else f"prop_clock_t{i}.png"))


def _draw_chair() -> Image.Image:
    w, h = 520, 620
    img = _canvas(w, h)
    s = SS
    d = ImageDraw.Draw(img)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((80 * s, 500 * s, 440 * s, 590 * s), fill=(0, 0, 0, 160))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(15 * s)))
    d = ImageDraw.Draw(img)
    # back
    d.rounded_rectangle((140 * s, 54 * s, 380 * s, 380 * s), radius=58 * s, fill=CRIMSON + (255,), outline=(58, 26, 20, 255), width=6 * s)
    d.rounded_rectangle((166 * s, 82 * s, 354 * s, 350 * s), radius=40 * s, outline=(182, 84, 56, 130), width=4 * s)
    for bx, by in ((220, 150), (300, 150), (260, 220), (220, 290), (300, 290)):
        d.ellipse(((bx - 9) * s, (by - 9) * s, (bx + 9) * s, (by + 9) * s), fill=(86, 26, 22, 255), outline=(168, 70, 50, 180), width=2 * s)
    # arms
    for x0, x1 in ((58, 150), (370, 462)):
        d.rounded_rectangle((x0 * s, 244 * s, x1 * s, 308 * s), radius=26 * s, fill=WOOD + (255,), outline=(34, 22, 16, 255), width=5 * s)
        d.rounded_rectangle(((x0 + 8) * s, 250 * s, (x1 - 8) * s, 268 * s), radius=12 * s, fill=WOOD_PALE + (200,))
        d.rounded_rectangle(((x0 + 10) * s, 308 * s, (x1 - 10) * s, 434 * s), radius=16 * s, fill=WOOD_DARK + (255,), outline=(34, 22, 16, 255), width=4 * s)
    # seat
    d.rounded_rectangle((118 * s, 352 * s, 402 * s, 470 * s), radius=34 * s, fill=(138, 46, 34, 255), outline=(58, 26, 20, 255), width=6 * s)
    d.line([(134 * s, 380 * s), (386 * s, 380 * s)], fill=(206, 118, 74, 150), width=5 * s)
    d.rounded_rectangle((104 * s, 452 * s, 416 * s, 492 * s), radius=18 * s, fill=WOOD + (255,), outline=(34, 22, 16, 255), width=5 * s)
    # legs
    for x0, x1 in ((134, 178), (342, 386)):
        d.polygon([(x0 * s, 486 * s), (x1 * s, 486 * s), ((x1 - 6) * s, 584 * s), ((x0 + 6) * s, 584 * s)],
                  fill=WOOD_DARK + (255,), outline=(30, 20, 14, 255))
        d.ellipse(((x0 - 2) * s, 572 * s, (x1 + 2) * s, 602 * s), fill=BRASS + (255,))
    # gold studs
    for x in range(140, 390, 28):
        d.ellipse(((x - 4) * s, 352 * s, (x + 4) * s, 360 * s), fill=BRASS + (220,))
    return _down(img, w, h)


def gen_chair() -> None:
    _save(_draw_chair(), out_path("prop_chair.png"))


def _draw_cabinet() -> Image.Image:
    w, h = 480, 560
    img = _canvas(w, h)
    s = SS
    d = ImageDraw.Draw(img)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((50 * s, 480 * s, 430 * s, 560 * s), fill=(0, 0, 0, 165))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14 * s)))
    d = ImageDraw.Draw(img)
    # legs
    for x0, x1 in ((88, 128), (352, 392)):
        d.rectangle((x0 * s, 500 * s, x1 * s, 548 * s), fill=WOOD_DARK + (255,))
    # body
    d.rounded_rectangle((66 * s, 110 * s, 414 * s, 506 * s), radius=10 * s, fill=WOOD + (255,), outline=(30, 20, 14, 255), width=6 * s)
    d.rectangle((50 * s, 84 * s, 430 * s, 136 * s), fill=WOOD_LIGHT + (255,), outline=(30, 20, 14, 255), width=6 * s)
    d.line([(64 * s, 96 * s), (416 * s, 96 * s)], fill=WOOD_PALE + (180,), width=4 * s)
    # drawer
    d.rounded_rectangle((96 * s, 164 * s, 384 * s, 286 * s), radius=8 * s, fill=WOOD_LIGHT + (255,), outline=(36, 22, 14, 255), width=5 * s)
    d.rounded_rectangle((116 * s, 182 * s, 364 * s, 268 * s), radius=6 * s, outline=BRASS + (180,), width=3 * s)
    d.ellipse((224 * s, 208 * s, 256 * s, 240 * s), fill=BRASS + (255,), outline=(66, 42, 22, 255), width=3 * s)
    # lower door
    d.rounded_rectangle((96 * s, 312 * s, 384 * s, 478 * s), radius=8 * s, fill=WOOD_DARK + (255,), outline=(34, 20, 14, 255), width=5 * s)
    d.rounded_rectangle((118 * s, 334 * s, 362 * s, 456 * s), radius=6 * s, outline=BRASS + (160,), width=3 * s)
    for fx in (160, 240, 320):
        d.line([(fx * s, 338 * s), (fx * s, 452 * s)], fill=(44, 26, 18, 150), width=3 * s)
    d.ellipse((352 * s, 384 * s, 372 * s, 404 * s), fill=BRASS + (255,))
    return _down(img, w, h)


def gen_cabinet() -> None:
    _save(_draw_cabinet(), out_path("prop_cabinet.png"))


def _figure(d, x, baseline, height, kind):
    """Simple silhouette figure centered at x. Drawn at SS coordinates."""
    s = SS
    col = (224, 198, 152, 255)
    r = (46, 34, 26, 255)
    if kind == "child":
        head_r = height * 0.17
        head_cy = baseline - height + head_r
        d.ellipse(((x - head_r) * s, (head_cy - head_r) * s, (x + head_r) * s, (head_cy + head_r) * s), fill=col, outline=r, width=3 * s)
        body_top = head_cy + head_r + 4
        d.polygon([((x - head_r * 0.9) * s, body_top * s), ((x + head_r * 0.9) * s, body_top * s),
                   ((x + head_r * 1.25) * s, (baseline - height * 0.34) * s), ((x - head_r * 1.25) * s, (baseline - height * 0.34) * s)], fill=col, outline=r)
        for dx in (-head_r * 0.6, head_r * 0.6):
            d.line([((x + dx) * s, (baseline - height * 0.35) * s), ((x + dx * 1.2) * s, (baseline - 14) * s)], fill=col, width=14 * s)
            d.ellipse(((x + dx * 1.2 - 18) * s, (baseline - 22) * s, (x + dx * 1.2 + 18) * s, (baseline + 2) * s), fill=col)
    elif kind == "adult":
        head_r = height * 0.095
        head_cy = baseline - height + head_r
        d.ellipse(((x - head_r) * s, (head_cy - head_r) * s, (x + head_r) * s, (head_cy + head_r) * s), fill=col, outline=r, width=3 * s)
        shoulder = head_cy + head_r + 6
        hip = baseline - height * 0.42
        d.polygon([((x - head_r * 0.8) * s, shoulder * s), ((x + head_r * 0.8) * s, shoulder * s),
                   ((x + head_r * 1.5) * s, (shoulder + height * 0.06) * s), ((x + head_r * 1.15) * s, hip * s),
                   ((x - head_r * 1.15) * s, hip * s), ((x - head_r * 1.5) * s, (shoulder + height * 0.06) * s)], fill=col, outline=r)
        for dx in (-head_r * 0.62, head_r * 0.62):
            d.polygon([((x + dx - 18) * s, hip * s), ((x + dx + 18) * s, hip * s),
                       ((x + dx + 14) * s, (baseline - 12) * s), ((x + dx - 14) * s, (baseline - 12) * s)], fill=col, outline=r)
            d.rounded_rectangle(((x + dx - 26) * s, (baseline - 18) * s, (x + dx + 22) * s, (baseline + 2) * s), radius=8 * s, fill=col)
        # arms
        d.line([((x - head_r * 1.4) * s, (shoulder + 20) * s), ((x - head_r * 1.9) * s, (hip - 20) * s)], fill=col, width=14 * s)
        d.line([((x + head_r * 1.4) * s, (shoulder + 20) * s), ((x + head_r * 1.9) * s, (hip - 20) * s)], fill=col, width=14 * s)
    else:  # elder, slightly stooped, with cane
        head_r = height * 0.105
        cx = x + 14
        head_cy = baseline - height + head_r + 14
        d.ellipse(((cx - head_r) * s, (head_cy - head_r) * s, (cx + head_r) * s, (head_cy + head_r) * s), fill=col, outline=r, width=3 * s)
        shoulder = head_cy + head_r + 6
        hip = baseline - height * 0.40
        d.polygon([((cx - head_r * 0.9) * s, shoulder * s), ((cx + head_r * 0.7) * s, (shoulder - 6) * s),
                   ((cx + head_r * 1.25) * s, (shoulder + height * 0.08) * s), ((cx + head_r * 0.95) * s, hip * s),
                   ((cx - head_r * 1.05) * s, (hip + 6) * s), ((cx - head_r * 1.4) * s, (shoulder + height * 0.07) * s)], fill=col, outline=r)
        for dx in (-head_r * 0.45, head_r * 0.55):
            d.polygon([((cx + dx - 16) * s, hip * s), ((cx + dx + 16) * s, hip * s),
                       ((cx + dx + 10) * s, (baseline - 10) * s), ((cx + dx - 12) * s, (baseline - 10) * s)], fill=col, outline=r)
        # cane
        d.line([((cx + head_r * 1.55) * s, (shoulder + 46) * s), ((cx + head_r * 1.8) * s, (baseline - 2) * s)], fill=(196, 170, 128, 255), width=9 * s)
        d.ellipse(((cx + head_r * 1.55 - 10) * s, (shoulder + 32) * s, (cx + head_r * 1.55 + 12) * s, (shoulder + 56) * s), fill=col)


def gen_life_stages() -> None:
    w, h = 1080, 520
    img = _canvas(w, h, rgba=True)
    d = ImageDraw.Draw(img)
    s = SS
    # shadows
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    for x in (200, 540, 880):
        ImageDraw.Draw(sh).ellipse(((x - 80) * s, 448 * s, (x + 80) * s, 496 * s), fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10 * s)))
    d = ImageDraw.Draw(img)
    _figure(d, 200, 470, 240, "child")
    _figure(d, 540, 470, 400, "adult")
    _figure(d, 880, 470, 330, "elder")
    # gold baseline connecting the three stages
    _glow_line(img, [(90 * s, 486 * s), (990 * s, 486 * s)], GOLD + (200,), 4 * s, blur=10, gain=0.9, tint=(255, 190, 100))
    _save(_down(img, w, h), out_path("prop_life_stages.png"))


def gen_machine_concept() -> None:
    w, h = 720, 560
    img = _canvas(w, h)
    s = SS
    d = ImageDraw.Draw(img)
    col = (214, 200, 176, 150)
    col2 = (214, 200, 176, 90)

    def line(pts, width=4, c=col):
        d.line([(x * s, y * s) for x, y in pts], fill=c, width=width * s, joint="curve")

    def rrect(box, r, width=4, c=col):
        d.rounded_rectangle((box[0] * s, box[1] * s, box[2] * s, box[3] * s), radius=r * s, outline=c, width=width * s)

    def ellipse(box, width=4, c=col):
        d.ellipse((box[0] * s, box[1] * s, box[2] * s, box[3] * s), outline=c, width=width * s)

    def circle(box, width=4, c=col):
        ellipse(box, width, c)

    # sketchy double strokes
    line([(120, 470), (600, 470)], 5)
    line([(126, 476), (596, 476)], 2, col2)
    line([(150, 470), (132, 520)], 5)
    line([(570, 470), (588, 520)], 5)
    line([(132, 520), (588, 520)], 4, col2)
    # seat
    rrect((170, 300, 430, 356), 18, 5)
    rrect((176, 306, 424, 350), 14, 2, col2)
    # backrest
    rrect((170, 170, 250, 310), 20, 5)
    line([(182, 190), (182, 296)], 2, col2)
    # frame / front post (sketch, not the real model)
    line([(250, 356), (250, 470)], 5)
    line([(430, 356), (430, 470)], 5)
    line([(250, 390), (430, 390)], 4, col2)
    # lever
    line([(300, 300), (330, 120)], 6)
    circle((308, 82, 356, 130), 6)
    d.ellipse((324 * s, 98 * s, 340 * s, 114 * s), fill=col)
    # big dial
    circle((410, 150, 590, 330), 5)
    circle((440, 180, 560, 300), 2, col2)
    d.line([(500 * s, 240 * s), (500 * s, 170 * s)], fill=col, width=5 * s)
    d.line([(500 * s, 240 * s), (548 * s, 262 * s)], fill=col, width=5 * s)
    d.ellipse((491 * s, 231 * s, 509 * s, 249 * s), fill=col)
    for i in range(12):
        a = math.radians(i * 30)
        line([(500 + math.cos(a) * 66, 240 + math.sin(a) * 66), (500 + math.cos(a) * 78, 240 + math.sin(a) * 78)], 3, col2)
    # pedestal
    line([(470, 330), (470, 470)], 4, col2)
    line([(540, 330), (540, 470)], 4, col2)
    # pencil hatching (clearly a sketch)
    for k in range(8):
        line([(160 + k * 12, 500), (190 + k * 12, 486)], 2, col2)
    img = _down(img, w, h)
    # label "कल्पना" via Chrome
    cached = label_path("concept_label.png")
    if not cached.exists():
        _save(text_sprite("कल्पना", 300, 76, 44, "#FFD98A", tag="label_concept", align="center", top=2), cached)
    img.alpha_composite(Image.open(cached).convert("RGBA"), (400, 6))
    _save(img, out_path("prop_machine_concept.png"))


def _partial_machine_layer() -> Image.Image:
    w, h = 900, 620
    img = _canvas(w, h)
    s = SS
    # shadow
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((170 * s, 430 * s, 800 * s, 585 * s), fill=(0, 0, 0, 190))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22 * s)))
    d = ImageDraw.Draw(img)

    def rod(p0, p1, width, base, hi, outline=(36, 24, 16, 255)):
        pts = [(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)]
        d.line(pts, fill=outline, width=(width + 7) * s)
        d.line(pts, fill=base, width=width * s)
        d.line(pts, fill=hi, width=max(2, width // 4) * s)

    # brass frame rods (only a partial corner; no complete silhouette)
    rod((280, 540), (352, 162), 24, (152, 104, 42, 255), (242, 202, 120, 255))
    rod((352, 162), (668, 96), 20, (170, 120, 50, 255), (250, 214, 134, 255))
    rod((640, 110), (724, 500), 22, (140, 96, 40, 255), (230, 188, 108, 255))
    # rivets
    for x, y in ((352, 162), (640, 112), (668, 96), (280, 540)):
        d.ellipse(((x - 16) * s, (y - 16) * s, (x + 16) * s, (y + 16) * s), fill=(220, 176, 96, 255), outline=(50, 32, 18, 255), width=4 * s)
        d.ellipse(((x - 6) * s, (y - 6) * s, (x + 6) * s, (y + 6) * s), fill=(255, 238, 190, 255))
    # ivory bar
    d.line([(422 * s, 314 * s), (706 * s, 268 * s)], fill=(40, 28, 20, 255), width=40 * s)
    d.line([(422 * s, 310 * s), (706 * s, 264 * s)], fill=(228, 214, 186, 255), width=30 * s)
    d.line([(428 * s, 302 * s), (704 * s, 256 * s)], fill=(255, 248, 232, 230), width=6 * s)
    # crystal-like rod with glow
    cr = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cr)
    cd.line([(486 * s, 430 * s), (668 * s, 186 * s)], fill=(120, 232, 224, 215), width=26 * s)
    cd.line([(480 * s, 430 * s), (660 * s, 186 * s)], fill=(226, 252, 248, 230), width=7 * s)
    cd.polygon([(486 * s, 416 * s), (512 * s, 398 * s), (500 * s, 440 * s)], fill=(190, 246, 240, 235))
    cr = cr.filter(ImageFilter.GaussianBlur(0.8 * s))
    img.alpha_composite(_with_glow(cr, blur=18 * s, gain=1.1, tint=(90, 230, 224)))
    # dark vignette mask on edges of sprite so it stays a fragment
    arr = np.asarray(_down(img, w, h)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.clip((xx - (w - 120)) / 120.0, 0, 1)
    arr[..., 3] *= (1 - 0.55 * edge)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def gen_machine_partial() -> None:
    _save(_partial_machine_layer(), out_path("prop_machine_partial.png"))


def _draw_cloth(slipped: bool) -> Image.Image:
    w, h = 760, 520
    img = _canvas(w, h)
    s = SS
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((110 * s, 380 * s, 670 * s, 470 * s), fill=(0, 0, 0, 170))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16 * s)))
    d = ImageDraw.Draw(img)
    dx = 64 if slipped else 0
    if slipped:
        # revealed brass rod tip + teal glass glint at the left under the cloth
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse(((150) * s, (250) * s, (380) * s, (420) * s), fill=(80, 220, 214, 120))
        img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(24 * s)))
        d.line([(160 * s, 392 * s), (338 * s, 312 * s)], fill=(38, 26, 18, 255), width=20 * s)
        d.line([(160 * s, 388 * s), (338 * s, 308 * s)], fill=(204, 156, 74, 255), width=12 * s)
        d.line([(164 * s, 382 * s), (336 * s, 303 * s)], fill=(255, 228, 160, 230), width=4 * s)
        d.polygon([(286 * s, 392 * s), (330 * s, 330 * s), (360 * s, 380 * s)], fill=(180, 244, 238, 220), outline=(230, 252, 248, 240))
    # cloth mound
    cloth = [(118 + dx, 430), (150 + dx, 350), (245 + dx, 248), (360 + dx, 196), (475 + dx, 242),
             (575 + dx, 332), (640 + dx, 430), (580 + dx, 444), (380 + dx, 452), (170 + dx, 444)]
    d.polygon([(x * s, y * s) for x, y in cloth], fill=(40, 33, 38, 255), outline=(18, 14, 16, 255))
    # folds
    for fx, fy, ex, ey in [(245, 262, 205, 424), (340, 214, 318, 438), (430, 224, 448, 440), (520, 286, 558, 430), (160, 356, 142, 426)]:
        d.line([((fx + dx) * s, fy * s), ((ex + dx) * s, ey * s)], fill=(86, 72, 82, 140), width=7 * s)
        d.line([((fx + dx + 8) * s, fy * s), ((ex + dx + 8) * s, ey * s)], fill=(18, 14, 18, 160), width=5 * s)
    # top highlight
    d.line([((250 + dx) * s, 268 * s), ((360 + dx) * s, 210 * s), ((470 + dx) * s, 252 * s)], fill=(122, 102, 112, 120), width=5 * s)
    # gold embroidered hem
    d.line([((126 + dx) * s, 426 * s), ((378 + dx) * s, 442 * s), ((632 + dx) * s, 426 * s)], fill=GOLD + (210,), width=5 * s)
    return _down(img, w, h)


def gen_covered() -> None:
    _save(_draw_cloth(False), out_path("prop_covered.png"))
    _save(_draw_cloth(True), out_path("prop_covered_slipped.png"))


# ------------------------------------------------------------------ footprints / haze
def gen_footprints() -> None:
    w, h = 900, 360
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(6):
        t = i / 5
        x = 820 - 390 * t
        y = 268 - 110 * t
        sc = 1.0 - 0.55 * t
        a = int(185 * (1 - 0.72 * t))
        col = (226, 196, 148, a)
        for side, (ox, oy) in enumerate(((-20 * sc, -24 * sc), (20 * sc, 24 * sc))):
            fx, fy = x + ox, y + oy
            d.ellipse((fx - 16 * sc, fy - 24 * sc, fx + 16 * sc, fy + 18 * sc), fill=col)
            d.ellipse((fx - 11 * sc, fy - 40 * sc, fx + 11 * sc, fy - 20 * sc), fill=col)
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    _save(img, out_path("fx_footprints.png"))


def gen_haze() -> None:
    rng = np.random.default_rng(41)
    small = rng.normal(0, 1, (48, 27)).astype(np.float32)
    small = np.asarray(Image.fromarray(((small - small.min()) / (small.max() - small.min()) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - 540) / 640) ** 2 + ((yy - 720) / 760) ** 2)
    mask = np.clip(1 - r, 0, 1) ** 1.3
    alpha = np.clip((0.35 + 0.65 * small) * mask * 210, 0, 220)
    arr = np.zeros((H, W, 4), dtype=np.float32)
    arr[..., 0], arr[..., 1], arr[..., 2] = 238, 226, 208
    arr[..., 3] = alpha
    _save(Image.fromarray(arr.astype(np.uint8), "RGBA"), out_path("fx_haze.png"))


# ------------------------------------------------------------------ environments
def gen_env_path() -> None:
    img = _vertical([(0.0, (30, 24, 34)), (0.28, (78, 52, 54)), (0.43, (176, 112, 68)),
                     (0.455, (150, 104, 76)), (0.47, (40, 32, 30)), (1.0, (24, 18, 18))], W, H)
    _radial_add(img, 660, 830, 430, 320, (255, 196, 120), 0.55)
    _radial_add(img, 540, 900, 780, 460, (220, 150, 88), 0.22)
    base = _finish_plate(img).convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    # far hills
    d.polygon([(0, 860), (180, 800), (360, 846), (540, 790), (740, 840), (900, 804), (1080, 850), (1080, 980), (0, 980)],
              fill=(84, 58, 58, 220))
    d.polygon([(0, 900), (240, 860), (470, 900), (700, 856), (920, 896), (1080, 870), (1080, 1040), (0, 1040)],
              fill=(52, 38, 38, 235))
    # side grass / banks
    d.polygon([(0, 940), (390, 930), (250, 1920), (0, 1920)], fill=(34, 27, 24, 255))
    d.polygon([(1080, 940), (690, 930), (860, 1920), (1080, 1920)], fill=(30, 24, 22, 255))
    # plain path, soft depth
    path = [(470, 936), (610, 936), (770, 1180), (980, 1920), (100, 1920), (360, 1180)]
    d.polygon(path, fill=(150, 116, 88, 255))
    d.polygon([(505, 936), (575, 936), (690, 1180), (810, 1920), (320, 1920), (430, 1180)], fill=(178, 142, 108, 255))
    # path edge softness + haze
    lay = lay.filter(ImageFilter.GaussianBlur(1.4))
    base.alpha_composite(lay)
    # trees / bushes silhouettes left and right
    tl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tl)
    for bx, by, br in [(120, 780, 150), (240, 820, 90), (940, 760, 160), (820, 810, 95), (60, 880, 120)]:
        td.ellipse((bx - br, by - br, bx + br, by + br), fill=(28, 22, 24, 235))
    # bare tree trunks
    for tx, ty, tw in ((160, 900, 18), (930, 880, 16)):
        td.line([(tx, ty), (tx + 10, ty - 330)], fill=(30, 23, 24, 240), width=tw)
        td.line([(tx + 8, ty - 190), (tx - 70, ty - 280)], fill=(30, 23, 24, 230), width=10)
        td.line([(tx + 8, ty - 230), (tx + 86, ty - 330)], fill=(30, 23, 24, 230), width=9)
    tl = tl.filter(ImageFilter.GaussianBlur(2.0))
    base.alpha_composite(tl)
    # fog band at horizon
    fog = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(fog).ellipse((-200, 780, 1280, 1030), fill=(240, 190, 140, 85))
    base.alpha_composite(fog.filter(ImageFilter.GaussianBlur(55)))
    arr = np.asarray(base.convert("RGB")).astype(np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    arr *= (1.0 - 0.52 * np.clip((yy - 1060) / 480.0, 0, 1))
    _vignette(arr, 0.45)
    _grain(arr, 3.0, 33)
    _save(_finish_plate(arr), out_path("env_path.png"))


def gen_env_future() -> None:
    img = _vertical([(0.0, (16, 22, 38)), (0.30, (48, 56, 86)), (0.43, (146, 118, 122)),
                     (0.45, (226, 168, 116)), (0.468, (92, 74, 78)), (0.6, (34, 32, 40)), (1.0, (16, 16, 20))], W, H)
    _radial_add(img, 540, 840, 520, 360, (255, 196, 140), 0.58)
    _radial_add(img, 300, 700, 420, 300, (130, 170, 190), 0.14)
    base = _finish_plate(img).convert("RGBA")
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(far)
    # simple unfamiliar towers: domes, needles, ring arches -- no modern devices
    shapes = [
        ("dome", 170, 870, 95, 260), ("needle", 290, 870, 40, 340), ("stack", 410, 870, 70, 220),
        ("ring", 560, 870, 104, 230), ("dome", 700, 870, 78, 300), ("stack", 810, 870, 58, 200),
        ("needle", 930, 870, 52, 320),
    ]
    for kind, x, base_y, w, h in shapes:
        col = (62, 62, 82, 210)
        if kind == "dome":
            d.rectangle((x - w // 2, base_y - h * 0.62, x + w // 2, base_y), fill=col)
            d.ellipse((x - w // 2, base_y - h * 0.62 - w // 2, x + w // 2, base_y - h * 0.62 + w // 2), fill=col)
            d.rectangle((x - 4, base_y - h, x + 4, base_y - h * 0.75), fill=col)
        elif kind == "needle":
            d.polygon([(x, base_y - h), (x + w // 2, base_y), (x - w // 2, base_y)], fill=col)
            d.ellipse((x - w // 2, base_y - 20, x + w // 2, base_y + 12), fill=col)
        elif kind == "stack":
            for k in range(4):
                ww = w * (1 - k * 0.14)
                yy0 = base_y - (k + 1) * h / 5
                d.rounded_rectangle((x - ww // 2, yy0, x + ww // 2, yy0 + h / 5 + 4), radius=12, fill=col)
        elif kind == "ring":
            d.rectangle((x - w // 2, base_y - 50, x + w // 2, base_y), fill=col)
            d.ellipse((x - w, base_y - h, x + w, base_y - h + 2 * w), outline=col, width=24)
    far = far.filter(ImageFilter.GaussianBlur(1.5))
    base.alpha_composite(far)
    # mist layers
    mist = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist)
    md.ellipse((-260, 760, 1340, 1020), fill=(244, 196, 150, 110))
    md.ellipse((-100, 880, 1180, 1100), fill=(190, 160, 160, 70))
    base.alpha_composite(mist.filter(ImageFilter.GaussianBlur(60)))
    arr = np.asarray(base.convert("RGB")).astype(np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    arr *= (1.0 - 0.58 * np.clip((yy - 1040) / 460.0, 0, 1))
    _vignette(arr, 0.45)
    _grain(arr, 3.0, 37)
    _save(_finish_plate(arr), out_path("env_future.png"))


# ------------------------------------------------------------------ walker
def _draw_walker(variant: str) -> Image.Image:
    w, h = 360, 680
    img = _canvas(w, h)
    s = SS
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((70 * s, 610 * s, 300 * s, 668 * s), fill=(0, 0, 0, 165))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12 * s)))
    d = ImageDraw.Draw(img)
    body = (34, 27, 29, 255)
    rim = (226, 164, 92)
    # legs
    if variant == "step_b":
        la, ra = (-34, 26), (34, -8)
    else:
        la, ra = (-22, 38), (26, -32)
    # back leg
    d.line([(180 * s, 390 * s), ((180 + la[0]) * s, 520 * s), ((180 + la[0] + 12) * s, 630 * s)], fill=body, width=34 * s, joint="curve")
    d.line([((180 + la[0] + 12) * s, 628 * s), ((180 + la[0] + 58) * s, 636 * s)], fill=body, width=20 * s)
    # front leg
    d.line([(180 * s, 390 * s), ((180 + ra[0]) * s, 520 * s), ((180 + ra[0] - 8) * s, 630 * s)], fill=body, width=34 * s, joint="curve")
    d.line([((180 + ra[0] - 8) * s, 628 * s), ((180 + ra[0] + 40) * s, 638 * s)], fill=body, width=20 * s)
    # coat
    coat = [(130, 200), (230, 200), (262, 430), (180, 470), (104, 430)]
    d.polygon([(x * s, y * s) for x, y in coat], fill=body)
    # rim light along front of coat
    d.line([(230 * s, 202 * s), (262 * s, 430 * s), (182 * s, 468 * s)], fill=rim + (200,), width=5 * s)
    # arm
    sw = 18 if variant == "step_b" else -22
    d.line([(222 * s, 236 * s), ((232 + sw) * s, 330 * s), ((236 + sw) * s, 402 * s)], fill=body, width=28 * s, joint="curve")
    d.line([((236 + sw) * s, 404 * s), ((236 + sw) * s, 404 * s)], fill=rim + (255,), width=4 * s)
    # head + top hat
    if variant == "lookback":
        # head turned back to the left
        d.ellipse((146 * s, 124 * s, 220 * s, 200 * s), fill=body)
        d.polygon([(148 * s, 162 * s), (128 * s, 172 * s), (150 * s, 180 * s)], fill=body)
        d.polygon([(150 * s, 112 * s), (216 * s, 102 * s), (222 * s, 140 * s), (150 * s, 150 * s)], fill=body)
        d.line([(142 * s, 142 * s), (228 * s, 130 * s)], fill=body, width=16 * s)
        d.line([(150 * s, 150 * s), (222 * s, 140 * s)], fill=rim + (150,), width=4 * s)
    else:
        d.ellipse((150 * s, 120 * s, 222 * s, 198 * s), fill=body)
        d.polygon([(152 * s, 126 * s), (158 * s, 58 * s), (224 * s, 58 * s), (228 * s, 122 * s)], fill=body)
        d.line([(138 * s, 128 * s), (244 * s, 120 * s)], fill=body, width=16 * s)
        d.line([(222 * s, 132 * s), (226 * s, 186 * s)], fill=rim + (180,), width=4 * s)
        d.line([(226 * s, 62 * s), (230 * s, 120 * s)], fill=rim + (150,), width=4 * s)
    return _down(img, w, h)


def gen_walker() -> None:
    _save(_draw_walker("step_a"), out_path("char_walker.png"))
    _save(_draw_walker("step_b"), out_path("char_walker_step_b.png"))
    _save(_draw_walker("lookback"), out_path("char_walker_lookback.png"))


# ------------------------------------------------------------------ end card
def gen_endcard() -> None:
    arr = _vertical([(0.0, (7, 6, 7)), (0.55, (13, 10, 10)), (1.0, (5, 4, 5))], W, H)
    _radial_add(arr, 540, 1320, 520, 380, (190, 130, 70), 0.16)
    base = _finish_plate(arr).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y in (1226, 1446):
        d.line([(340, y), (740, y)], fill=GOLD + (115,), width=2)
    d.ellipse((528, 1216, 552, 1240), outline=GOLD + (150,), width=2)
    d.ellipse((528, 1436, 552, 1460), outline=GOLD + (150,), width=2)
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
    base.alpha_composite(_with_glow(layer, blur=10, gain=0.9, tint=(255, 190, 100)))
    arr = np.asarray(base.convert("RGB")).astype(np.float32)
    _vignette(arr, 0.5)
    _grain(arr, 2.0, 51)
    _save(_finish_plate(arr), out_path("ui_endcard.png"))


# ------------------------------------------------------------------ entry point
GENERATORS = [
    ("helper_table", gen_stage_table), ("helper_dark", gen_stage_dark), ("helper_scrim", gen_scrim_lower),
    ("helper_black", gen_black), ("fx.sepia", gen_sepia_overlay),
    ("fx.axes3", gen_axes3), ("fx.axis_time", gen_axis_time), ("fx.timeline", gen_timeline),
    ("fx.map_ab", gen_map), ("fx.question", gen_question),
    ("prop.box", gen_boxes), ("fx.dim_labels", gen_dim_labels),
    ("prop.clock", gen_clocks), ("prop.chair", gen_chair), ("prop.cabinet", gen_cabinet),
    ("prop.life_stages", gen_life_stages), ("prop.machine_concept", gen_machine_concept),
    ("prop.machine_partial", gen_machine_partial), ("prop.covered", gen_covered),
    ("fx.footprints", gen_footprints), ("fx.haze", gen_haze),
    ("env.path", gen_env_path), ("env.future", gen_env_future),
    ("char.walker", gen_walker), ("ui.endcard", gen_endcard),
]

# expected outputs per group, used for skip / verify
EXPECTED = {
    "helper_table": ["stage_table.png"], "helper_dark": ["stage_dark.png"],
    "helper_scrim": ["scrim_lower.png"], "helper_black": ["black.png"],
    "fx.axes3": ["fx_axes3.png", "fx_axes3_x.png", "fx_axes3_y.png", "fx_axes3_z.png"],
    "fx.axis_time": ["fx_axis_time.png"], "fx.timeline": ["fx_timeline.png", "fx_timeline_leftdim.png", "fx_timeline_dot.png"],
    "fx.map_ab": ["fx_map_ab.png", "fx_map_dot.png"], "fx.question": ["fx_question.png"],
    "prop.box": ["prop_box.png"], "fx.dim_labels": ["fx_dim_labels.png", "fx_dim_labels_length.png", "fx_dim_labels_width.png", "fx_dim_labels_height.png"],
    "prop.clock": ["prop_clock.png", "prop_clock_t1.png", "prop_clock_t2.png", "prop_clock_t3.png"],
    "prop.chair": ["prop_chair.png"], "prop.cabinet": ["prop_cabinet.png"],
    "prop.life_stages": ["prop_life_stages.png"], "prop.machine_concept": ["prop_machine_concept.png"],
    "prop.machine_partial": ["prop_machine_partial.png"], "prop.covered": ["prop_covered.png", "prop_covered_slipped.png"],
    "fx.footprints": ["fx_footprints.png"], "fx.haze": ["fx_haze.png"], "fx.sepia": ["fx_sepia.png"],
    "env.path": ["env_path.png"], "env.future": ["env_future.png"],
    "char.walker": ["char_walker.png", "char_walker_step_b.png", "char_walker_lookback.png"], "ui.endcard": ["ui_endcard.png"],
}


def generate_art(force: bool = False, verbose: bool = True) -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    HELPERS_DIR.mkdir(parents=True, exist_ok=True)
    LABELS_DIR.mkdir(parents=True, exist_ok=True)
    for group, fn in GENERATORS:
        targets = [(HELPERS_DIR / n) if group.startswith("helper") else (ART_DIR / n) for n in EXPECTED[group]]
        if not force and all(p.exists() for p in targets):
            continue
        if verbose:
            print(f"  art: {group}")
        fn()
        missing = [p.name for p in targets if not p.exists()]
        if missing:
            raise RuntimeError(f"art generator {group} did not write {missing}")
    # extra files produced by grouped generators
    for extra in ("prop_box_aged.png", "prop_box_aged_worn.png", "prop_box_aged_old.png"):
        if not (ART_DIR / extra).exists():
            raise RuntimeError(f"missing generated art {extra}")


if __name__ == "__main__":
    generate_art(force=True)
    print("Episode 02 art generated in", ART_DIR)

