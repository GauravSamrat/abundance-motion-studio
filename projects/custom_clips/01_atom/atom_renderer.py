"""Inside an Atom: deterministic cinematic renderer (Pillow + NumPy).

Public API:  render_frame(t, width, height, scene, brand) -> RGBA Image

Every frame is a pure function of its arguments. The lru_cache entries hold only
immutable derived assets (sprites, fonts, samples), never animation state.
All layout is authored on a 1280x720 design canvas and scaled to the output.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Mapping

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

DESIGN_W, DESIGN_H = 1280, 720
CENTER = (640.0, 372.0)        # atom centre, design units
CLOUD_PX = 132.0               # design pixels per model length unit
NUCLEON_R = 17.0

SCENE_DEFAULTS: dict[str, Any] = {
    "duration": 10.0,
    "seed": 12,
    "title": "INSIDE AN ATOM",
    "element": "CARBON-12",
    "protons": 6,
    "neutrons": 6,
    "electrons": 6,
    "cloud_points": 5200,
    "dust_particles": 110,
    "show_labels": True,
    "transparent_background": False,
    "disclaimer": "SIMPLIFIED CONCEPTUAL MODEL  \u00b7  NOT TO SCALE",
}

BRAND_DEFAULTS: dict[str, Any] = {
    "background": "#1B1D1E",
    "text": "#E8E3D8",
    "gold": "#BDA377",
    "blue": "#55B9F5",
    "proton": "#E0725A",
    "neutron": "#A3ABB4",
    "font_regular": None,      # optional path to a .ttf/.otf
    "font_bold": None,
}

# ---------------------------------------------------------------- timing ----

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def smooth(t: float, start: float, end: float) -> float:
    """Smootherstep ramp: 0 before `start`, 1 after `end`."""
    u = clamp((t - start) / (end - start))
    return u * u * u * (u * (u * 6 - 15) + 10)


def ease_out_back(u: float, k: float = 1.25) -> float:
    u = clamp(u) - 1
    return 1 + u * u * ((k + 1) * u + k)

# ---------------------------------------------------------------- assets ----

def rgb(color: str) -> tuple[int, int, int]:
    return ImageColor.getrgb(color)[:3]


@lru_cache(maxsize=64)
def load_font(path: str | None, size: int, bold: bool) -> ImageFont.ImageFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = [
        path,
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
        f"/usr/share/fonts/truetype/dejavu/{name}",
        name,
    ]
    for candidate in filter(None, candidates):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


@lru_cache(maxsize=8)
def background(width: int, height: int, base: str, accent: str) -> Image.Image:
    """Charcoal field with a faint blue core, vignette and anti-banding grain."""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    dx = (x - width * 0.5) / (width * 0.5)
    dy = (y - height * 0.52) / (height * 0.5)
    core = np.exp(-(dx**2 * 2.6 + dy**2 * 1.7))[..., None]
    vignette = 1 - 0.38 * np.clip((dx**2 + dy**2) / 2, 0, 1)[..., None]
    img = np.array(rgb(base), np.float32) * vignette
    img += core * np.array(rgb(accent), np.float32) * 0.045
    img += np.random.default_rng(3).uniform(-0.8, 0.8, (height, width, 1))
    return Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


@lru_cache(maxsize=64)
def glow_sprite(radius: int, color: str) -> Image.Image:
    radius = max(2, radius)
    y, x = np.mgrid[-radius:radius + 1, -radius:radius + 1].astype(np.float32)
    d2 = (x * x + y * y) / radius**2
    alpha = np.clip((np.exp(-d2 * 4.5) - math.exp(-4.5)) * 255, 0, 255)
    out = np.empty((*alpha.shape, 4), np.uint8)
    out[..., :3] = rgb(color)
    out[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(out, "RGBA")


@lru_cache(maxsize=16)
def nucleon_sprite(radius: int, color: str, is_proton: bool) -> Image.Image:
    """Shaded sphere, supersampled 4x. Protons carry a '+', so colour is not
    the only thing that tells them apart from neutrons."""
    ss = 4
    r = radius * ss
    size = 2 * r + 2 * ss
    y, x = (np.mgrid[0:size, 0:size].astype(np.float32) - size / 2 + 0.5) / r
    d = np.sqrt(x * x + y * y)
    z = np.sqrt(np.clip(1 - d * d, 0, 1))
    light = np.clip(-0.45 * x - 0.55 * y + 0.70 * z, 0, 1)
    spec = light**18
    rim = np.clip(d, 0, 1) ** 6
    col = np.array(rgb(color), np.float32)
    shade = col * (0.30 + 0.82 * light[..., None])
    shade += 110 * spec[..., None] + 35 * rim[..., None]
    out = np.zeros((size, size, 4), np.uint8)
    out[..., :3] = np.clip(shade, 0, 255)
    out[..., 3] = np.where(d <= 1, 255, 0)
    img = Image.fromarray(out, "RGBA")
    if is_proton:
        draw = ImageDraw.Draw(img)
        c, arm, w = size / 2, r * 0.36, max(1, int(r * 0.13))
        draw.line((c - arm, c, c + arm, c), fill=(255, 244, 232, 235), width=w)
        draw.line((c, c - arm, c, c + arm), fill=(255, 244, 232, 235), width=w)
    return img.resize((size // ss, size // ss), Image.Resampling.LANCZOS)


@lru_cache(maxsize=8)
def nucleus_layout(protons: int, neutrons: int, seed: int) -> tuple:
    """Packed cluster as (x, y, depth, is_proton, phase), sorted back to front.
    A 2D schematic: real nucleons are not hard balls at fixed positions."""
    total = protons + neutrons
    if total == 0:
        return ()
    rng = np.random.default_rng(seed)
    kinds = np.array([True] * protons + [False] * neutrons)
    rng.shuffle(kinds)
    golden = math.pi * (3 - math.sqrt(5))
    items = []
    for i in range(total):
        r = NUCLEON_R * 1.22 * math.sqrt(i + 0.35)
        a = i * golden + 0.6
        items.append((r * math.cos(a), r * math.sin(a), 1 - i / total,
                      bool(kinds[i]), float(rng.uniform(0, math.tau))))
    return tuple(sorted(items, key=lambda n: n[2]))


def sample_density(rng: np.random.Generator, n: int, electrons: int) -> np.ndarray:
    """Draw n 3D positions from hydrogen-like radial distributions and project
    them to 2D. Up to 2 electrons use an n=1 shape (r^2 e^{-2r/a}); the rest use
    a broader n=2 shape (r^4 e^{-r/a}). The result is spherically averaged and
    illustrative, not a quantum-chemistry calculation."""
    inner_share = min(electrons, 2) / max(electrons, 1)
    inner = rng.random(n) < inner_share
    radius = np.where(inner, rng.gamma(3, 0.17, n), rng.gamma(5, 0.25, n))
    direction = rng.normal(size=(n, 3))
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    return (direction[:, :2] * radius[:, None]).astype(np.float32)


@lru_cache(maxsize=4)
def cloud_points(count: int, seed: int, electrons: int):
    rng = np.random.default_rng(seed + 101)
    pool = sample_density(rng, max(count * 8, 1), electrons)
    period = rng.uniform(1.4, 3.2, count)
    phase = rng.uniform(0, 4, count)
    bright = rng.uniform(0.3, 1.0, count) ** 1.5
    for arr in (pool, period, phase, bright):
        arr.setflags(write=False)
    return pool, period, phase, bright


@lru_cache(maxsize=4)
def haze_field(seed: int, electrons: int):
    """Smooth projected density on a half-resolution 640x360 grid, plus radii."""
    rng = np.random.default_rng(seed + 202)
    pts = sample_density(rng, 600_000, electrons) * (CLOUD_PX / 2)
    hist, _, _ = np.histogram2d(
        pts[:, 1] + CENTER[1] / 2, pts[:, 0] + CENTER[0] / 2,
        bins=(360, 640), range=((0, 360), (0, 640)))
    # FFT Gaussian blur (sigma = 5 grid cells)
    fy = np.fft.fftfreq(360)[:, None]
    fx = np.fft.rfftfreq(640)[None, :]
    kernel = np.exp(-2 * (math.pi * 5) ** 2 * (fx**2 + fy**2))
    dens = np.fft.irfft2(np.fft.rfft2(hist) * kernel, s=hist.shape)
    dens = np.clip(dens / dens.max(), 0, 1).astype(np.float32)
    y, x = np.mgrid[0:360, 0:640].astype(np.float32)
    x, y = x - CENTER[0] / 2, y - CENTER[1] / 2
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    for arr in (dens, rad, ang):
        arr.setflags(write=False)
    return dens, rad, ang

# ------------------------------------------------------- drawing helpers ----

class Canvas:
    """Per-frame drawing context mapping design units to output pixels."""

    def __init__(self, img: Image.Image, brand: Mapping[str, Any]):
        self.img, self.brand = img, brand
        self.s = min(img.width / DESIGN_W, img.height / DESIGN_H)
        self.ox = (img.width - DESIGN_W * self.s) / 2
        self.oy = (img.height - DESIGN_H * self.s) / 2

    def pt(self, x: float, y: float) -> tuple[float, float]:
        return self.ox + x * self.s, self.oy + y * self.s

    def paste(self, sprite: Image.Image, x: float, y: float, alpha: float = 1.0):
        if alpha <= 0.003:
            return
        if alpha < 0.997:
            sprite = sprite.copy()
            sprite.putalpha(sprite.getchannel("A").point(lambda v: int(v * alpha)))
        px, py = self.pt(x, y)
        left, top = round(px - sprite.width / 2), round(py - sprite.height / 2)
        # alpha_composite rejects negative destinations, so crop the source.
        self.img.alpha_composite(
            sprite, (max(left, 0), max(top, 0)), (max(-left, 0), max(-top, 0)))

    def glow(self, x: float, y: float, radius: float, color: str, alpha: float):
        self.paste(glow_sprite(round(radius * self.s), color), x, y, alpha)

    def text(self, x: float, y: float, value: str, size: float, color: str,
             alpha: float, *, bold=False, track=0.0, align="left"):
        """Letter-spaced text; (x, y) is the baseline anchor in design units."""
        if alpha <= 0.003 or not value:
            return
        key = "font_bold" if bold else "font_regular"
        font = load_font(self.brand[key], max(6, round(size * self.s)), bold)
        gap = track * self.s
        widths = [font.getlength(ch) for ch in value]
        total = sum(widths) + gap * (len(value) - 1)
        px, py = self.pt(x, y)
        px -= {"left": 0, "center": total / 2, "right": total}[align]
        pad = round(size * self.s)
        layer = Image.new("RGBA", (int(total) + 2 * pad, 3 * pad), (*rgb(color), 0))
        draw = ImageDraw.Draw(layer)
        cursor = float(pad)
        for ch, w in zip(value, widths):
            draw.text((cursor, 2 * pad), ch, font=font,
                      fill=(*rgb(color), round(255 * alpha)), anchor="ls")
            cursor += w + gap
        left, top = round(px) - pad, round(py) - 2 * pad
        self.img.alpha_composite(
            layer, (max(left, 0), max(top, 0)), (max(-left, 0), max(-top, 0)))

    def leader(self, points: list, color: str, progress: float):
        """Anti-aliased polyline that draws itself from label toward target."""
        if progress <= 0.001:
            return
        pts = [self.pt(*p) for p in points]
        lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        remaining = sum(lengths) * progress
        path = [pts[0]]
        for (ax, ay), (bx, by), length in zip(pts, pts[1:], lengths):
            f = clamp(remaining / max(length, 1e-6))
            path.append((ax + (bx - ax) * f, ay + (by - ay) * f))
            remaining -= length
            if remaining <= 0:
                break
        ss, pad = 3, 8
        x0 = int(min(p[0] for p in path)) - pad
        y0 = int(min(p[1] for p in path)) - pad
        w = int(max(p[0] for p in path)) - x0 + pad
        h = int(max(p[1] for p in path)) - y0 + pad
        layer = Image.new("RGBA", (w * ss, h * ss), (*rgb(color), 0))
        draw = ImageDraw.Draw(layer)
        local = [((x - x0) * ss, (y - y0) * ss) for x, y in path]
        draw.line(local, fill=(*rgb(color), 190),
                  width=max(1, round(1.3 * self.s * ss)), joint="curve")
        ex, ey = local[-1]
        dot = 3.0 * self.s * ss
        draw.ellipse((ex - dot, ey - dot, ex + dot, ey + dot), fill=(*rgb(color), 255))
        layer = layer.resize((w, h), Image.Resampling.LANCZOS)
        self.img.alpha_composite(
            layer, (max(x0, 0), max(y0, 0)), (max(-x0, 0), max(-y0, 0)))

# ---------------------------------------------------------------- layers ----

def draw_dust(cv: Canvas, t: float, count: int, seed: int, alpha: float):
    """Three depth planes of slowly drifting ambient motes."""
    rng = np.random.default_rng(seed + 303)
    for _ in range(count):
        x, y, depth, phase = rng.random(4)
        px = (x * DESIGN_W + t * (3 + 9 * depth)) % DESIGN_W
        py = (y * DESIGN_H - t * (1 + 5 * depth)) % DESIGN_H
        twinkle = 0.65 + 0.35 * math.sin(t * 0.9 + phase * math.tau)
        color = cv.brand["gold"] if phase > 0.72 else cv.brand["text"]
        cv.glow(px, py, 1.8 + 3.8 * depth**3, color,
                alpha * twinkle * (0.12 + 0.34 * depth))


def draw_cloud(cv: Canvas, t: float, reveal: float, scene: Mapping[str, Any]):
    """Probability cloud: soft density haze plus short-lived sample points.

    Each point fades in, fades out, then reappears somewhere unrelated, so no
    trajectory or orbit is ever implied. The shimmer is artistic: the density
    of an atom in a stationary state does not itself change with time.
    """
    electrons = scene["electrons"]
    if reveal <= 0 or electrons <= 0:
        return
    blue = rgb(cv.brand["blue"])
    s = cv.s

    # haze, revealed by an expanding soft edge
    dens, rad, ang = haze_field(scene["seed"], electrons)
    front = reveal * 390 / 2
    edge = np.clip((front - rad) / 35 + 0.3, 0, 1)
    ripple = 1 + 0.10 * np.sin(rad * 0.11 - t * 1.7) * np.sin(ang * 3 + t * 0.45)
    breathe = 1 + 0.08 * math.sin(t * 1.5)
    alpha = np.clip(dens**0.62 * 180 * ripple * breathe * edge * min(1, reveal * 2), 0, 255)
    haze = Image.new("RGBA", (640, 360), (*blue, 0))
    haze.putalpha(Image.fromarray(alpha.astype(np.uint8), "L"))
    size = (round(DESIGN_W * s), round(DESIGN_H * s))
    haze = haze.resize(size, Image.Resampling.BICUBIC)
    cv.paste(haze, DESIGN_W / 2, DESIGN_H / 2)

    # sample points, splatted bilinearly into one buffer
    count = scene["cloud_points"]
    if count <= 0:
        return
    pool, period, phase, bright = cloud_points(count, scene["seed"], electrons)
    cycle = (t + phase) / period
    index = (np.arange(count) + np.floor(cycle).astype(np.int64) * 7919) % len(pool)
    pos = pool[index] * CLOUD_PX
    life = np.sin(math.pi * (cycle % 1)) ** 2
    dist = np.hypot(pos[:, 0], pos[:, 1])
    weight = life * bright * np.clip((reveal * 390 - dist) / 60, 0, 1)
    x = cv.ox + (CENTER[0] + pos[:, 0]) * s
    y = cv.oy + (CENTER[1] + pos[:, 1]) * s
    w, h = cv.img.size
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    ok = (ix >= 0) & (iy >= 0) & (ix < w - 1) & (iy < h - 1)
    base = iy[ok] * w + ix[ok]
    buf = np.zeros(w * h, np.float64)
    for off, frac in ((0, (1 - fx) * (1 - fy)), (1, fx * (1 - fy)),
                      (w, (1 - fx) * fy), (w + 1, fx * fy)):
        buf += np.bincount(base + off, (weight * frac)[ok], minlength=w * h)
    a = np.clip(buf.reshape(h, w) * 560, 0, 255).astype(np.uint8)
    dots = Image.new("RGBA", (w, h), (*(min(255, c + 55) for c in blue), 0))
    dots.putalpha(Image.fromarray(a, "L"))
    cv.img.alpha_composite(dots)


def nucleon_position(item: tuple, t: float) -> tuple[float, float]:
    x, y, _, _, phase = item
    return (CENTER[0] + x + 0.9 * math.sin(t * 2.3 + phase),
            CENTER[1] + y + 0.9 * math.cos(t * 1.9 + phase * 1.7))


def draw_nucleus(cv: Canvas, t: float, tl: float, scene: Mapping[str, Any]):
    """`t` drives motion; `tl` is timeline time used for the reveal."""
    appear = smooth(tl, 0.9, 2.2)
    if appear <= 0:
        return
    gold = cv.brand["gold"]
    pulse = 1 + 0.05 * math.sin(t * 2.0)
    cv.glow(*CENTER, 118 * pulse, gold, 0.42 * appear)
    # a single point of light that hands over to individual nucleons
    seed_alpha = appear * (1 - smooth(tl, 2.4, 3.3))
    cv.glow(*CENTER, 36 * pulse, cv.brand["text"], seed_alpha)

    layout = nucleus_layout(scene["protons"], scene["neutrons"], scene["seed"])
    for i, item in enumerate(layout):
        start = 2.3 + 1.4 * i / max(len(layout), 1)
        u = clamp((tl - start) / 0.65)
        if u <= 0:
            continue
        depth, is_proton = item[2], item[3]
        x, y = nucleon_position(item, t)
        travel = smooth(u, 0, 1)
        x = CENTER[0] + (x - CENTER[0]) * travel
        y = CENTER[1] + (y - CENTER[1]) * travel
        radius = max(2, round(NUCLEON_R * (0.90 + 0.14 * depth) * cv.s
                              * max(0.15, ease_out_back(u))))
        color = cv.brand["proton" if is_proton else "neutron"]
        cv.glow(x + 4, y + 6, 27, "#000000", 0.55 * u)          # contact shadow
        cv.paste(nucleon_sprite(radius, color, is_proton), x, y, smooth(u, 0, 0.6))


def draw_label(cv: Canvas, tl: float, start: float, title: str, note: str,
               x: float, y: float, path: list, color: str, align: str):
    a = smooth(tl, start, start + 0.7)
    if a <= 0:
        return
    slide = (1 - a) * (-12 if align == "left" else 12)
    cv.text(x + slide, y, title, 19, cv.brand["text"], a, bold=True, track=2.2, align=align)
    cv.text(x + slide, y + 22, note, 13, color, a * 0.95, track=0.4, align=align)
    cv.leader(path, color, smooth(tl, start + 0.2, start + 1.1))


def draw_labels(cv: Canvas, t: float, tl: float, scene: Mapping[str, Any]):
    b = cv.brand
    layout = nucleus_layout(scene["protons"], scene["neutrons"], scene["seed"])

    def pick(is_proton: bool):
        """Frontmost-leftmost nucleon of the requested kind."""
        found = [n for n in layout if n[3] == is_proton]
        return nucleon_position(min(found, key=lambda n: n[0]), t) if found else None

    for is_proton, start, y, name, note, key in (
            (True, 5.4, 250, "PROTON (+)", "positive charge", "proton"),
            (False, 5.8, 478, "NEUTRON (0)", "no net charge", "neutron")):
        target = pick(is_proton)
        if target:
            draw_label(cv, tl, start, name, note, 96, y,
                       [(290, y - 7), (420, y - 7),
                        (target[0] - NUCLEON_R, target[1])], b[key], "left")

    if layout:
        ring = max(math.hypot(n[0], n[1]) for n in layout) + NUCLEON_R + 9
        a = smooth(tl, 6.2, 7.0)
        if a > 0:
            size = max(8, round((ring + 3) * 2 * cv.s))
            layer = Image.new("RGBA", (size * 3, size * 3), (*rgb(b["gold"]), 0))
            ImageDraw.Draw(layer).arc(
                (8, 8, size * 3 - 8, size * 3 - 8), -90, -90 + 360 * a,
                fill=(*rgb(b["gold"]), 175), width=max(1, round(3.5 * cv.s)))
            cv.paste(layer.resize((size, size), Image.Resampling.LANCZOS), *CENTER)
        edge = (CENTER[0] + ring * 0.766, CENTER[1] - ring * 0.643)
        draw_label(cv, tl, 6.2, "NUCLEUS", "protons + neutrons", 1184, 188,
                   [(1048, 181), (800, 181), edge], b["gold"], "right")

    if scene["electrons"] > 0:
        draw_label(cv, tl, 6.7, "ELECTRON (\u2212)", "negative charge \u00b7 no fixed path",
                   1184, 372, [(958, 365), (795, 388)], b["blue"], "right")
        draw_label(cv, tl, 7.2, "ELECTRON PROBABILITY CLOUD",
                   "brighter = more likely in this view", 1184, 580,
                   [(884, 556), (884, 532), (760, 502)], b["blue"], "right")


def draw_titles(cv: Canvas, tl: float, scene: Mapping[str, Any]):
    b = cv.brand
    a = smooth(tl, 0.35, 1.5)
    cv.text(64, 70 + (1 - a) * 8, scene["title"], 32, b["text"], a, track=7)
    cv.leader([(65, 89), (135, 89)], b["gold"], smooth(tl, 0.9, 1.8))
    counts = (f'{scene["element"]}   {scene["protons"]} PROTONS \u00b7 '
              f'{scene["neutrons"]} NEUTRONS \u00b7 {scene["electrons"]} ELECTRONS')
    cv.text(64, 117, counts, 13, b["gold"], smooth(tl, 1.4, 2.4), track=1.6)
    f = smooth(tl, 1.6, 2.6)
    cv.text(64, 674, scene["disclaimer"], 13, b["text"], 0.72 * f, track=1.8)
    cv.text(1216, 674, "Real nuclei are over 10,000\u00d7 smaller across than atoms",
            12, b["text"], 0.55 * smooth(tl, 7.6, 8.4), align="right")
    cv.text(1216, 694, "Shimmer is illustrative, not electron motion",
            12, b["text"], 0.55 * smooth(tl, 7.8, 8.6), align="right")

# ------------------------------------------------------------ public API ----

def render_frame(t: float, width: int, height: int,
                 scene: Mapping[str, Any] | None = None,
                 brand: Mapping[str, Any] | None = None) -> Image.Image:
    """Return the RGBA frame at `t` seconds (clamped to the scene duration)."""
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    scene = {**SCENE_DEFAULTS, **(scene or {})}
    brand = {**BRAND_DEFAULTS, **(brand or {})}
    duration = float(scene["duration"])
    if duration <= 0:
        raise ValueError("duration must be positive")
    t = clamp(float(t), 0.0, duration)
    tl = t * 10.0 / duration          # choreography is authored for 10 s

    transparent = scene["transparent_background"]
    img = (Image.new("RGBA", (width, height), (0, 0, 0, 0)) if transparent
           else background(width, height, brand["background"], brand["blue"]).copy())
    cv = Canvas(img, brand)

    draw_dust(cv, t, scene["dust_particles"], scene["seed"], smooth(tl, 0.0, 1.2))
    draw_cloud(cv, t, smooth(tl, 3.7, 6.3), scene)
    draw_nucleus(cv, t, tl, scene)
    if scene["show_labels"]:
        draw_labels(cv, t, tl, scene)
    draw_titles(cv, tl, scene)

    if not transparent:               # opening fade from the flat brand colour
        fade = smooth(tl, 0.0, 0.8)
        if fade < 1:
            flat = Image.new("RGBA", img.size, (*rgb(brand["background"]), 255))
            img = Image.blend(flat, img, fade)
    return img
