"""Vertical 9:16 layout for the deterministic Atom scientific scene.

Reuses the probability-cloud, nucleon and background primitives from
``atom_renderer`` while arranging typography and particle cards for a phone
screen.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Mapping

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

from . import atom_renderer as ar

VW, VH = 1080, 1920
CENTER = (540.0, 880.0)
CLOUD_PX = 132.0
NUCLEON_SCALE = 1.45
NUCLEON_R = ar.NUCLEON_R * NUCLEON_SCALE


class VCanvas:
    def __init__(self, img: Image.Image, brand: Mapping[str, Any]):
        self.img, self.brand = img, brand
        self.s = img.width / VW
        self.ox = (img.width - VW * self.s) / 2
        self.oy = (img.height - VH * self.s) / 2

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
        self.img.alpha_composite(
            sprite, (max(left, 0), max(top, 0)),
            (max(-left, 0), max(-top, 0)),
        )

    def glow(self, x: float, y: float, radius: float, color: str, alpha: float):
        self.paste(ar.glow_sprite(max(2, round(radius * self.s)), color), x, y, alpha)

    def text(self, x: float, y: float, value: str, size: float, color: str,
             alpha: float, *, bold=False, track=0.0, align="left"):
        if alpha <= 0.003 or not value:
            return
        key = "font_bold" if bold else "font_regular"
        font = ar.load_font(self.brand[key], max(6, round(size * self.s)), bold)
        gap = track * self.s
        widths = [font.getlength(ch) for ch in value]
        total = sum(widths) + gap * max(0, len(value) - 1)
        px, py = self.pt(x, y)
        px -= {"left": 0, "center": total / 2, "right": total}[align]
        pad = round(size * self.s)
        layer = Image.new("RGBA", (int(total) + 2 * pad, 3 * pad),
                          (*ar.rgb(color), 0))
        draw = ImageDraw.Draw(layer)
        cursor = float(pad)
        for ch, width in zip(value, widths):
            draw.text((cursor, 2 * pad), ch, font=font,
                      fill=(*ar.rgb(color), round(255 * alpha)), anchor="ls")
            cursor += width + gap
        left, top = round(px) - pad, round(py) - 2 * pad
        self.img.alpha_composite(
            layer, (max(left, 0), max(top, 0)),
            (max(-left, 0), max(-top, 0)),
        )

    def rule(self, x1: float, y1: float, x2: float, y2: float, color: str,
             alpha: float, thickness: float = 4.0):
        if alpha <= 0.003:
            return
        ax, ay = self.pt(x1, y1)
        bx, by = self.pt(x2, y2)
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        draw.line(
            [(round(ax), round(ay)), (round(bx), round(by))],
            fill=(*ar.rgb(color), round(230 * alpha)),
            width=max(1, round(thickness * self.s)),
        )
        self.img.alpha_composite(layer)


@lru_cache(maxsize=4)
def haze_field(seed: int, electrons: int):
    """Projected radial density on a half-resolution vertical grid."""
    height, width = VH // 2, VW // 2
    rng = np.random.default_rng(seed + 202)
    pts = ar.sample_density(rng, 450_000, electrons) * (CLOUD_PX / 2)
    hist, _, _ = np.histogram2d(
        pts[:, 1] + CENTER[1] / 2, pts[:, 0] + CENTER[0] / 2,
        bins=(height, width), range=((0, height), (0, width)),
    )
    fy = np.fft.fftfreq(height)[:, None]
    fx = np.fft.rfftfreq(width)[None, :]
    kernel = np.exp(-2 * (math.pi * 5) ** 2 * (fx ** 2 + fy ** 2))
    dens = np.fft.irfft2(np.fft.rfft2(hist) * kernel, s=hist.shape)
    dens = np.clip(dens / dens.max(), 0, 1).astype(np.float32)
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    x, y = x - CENTER[0] / 2, y - CENTER[1] / 2
    rad, ang = np.hypot(x, y), np.arctan2(y, x)
    for array in (dens, rad, ang):
        array.setflags(write=False)
    return dens, rad, ang


def draw_dust(cv: VCanvas, t: float, count: int, seed: int, alpha: float):
    rng = np.random.default_rng(seed + 303)
    for _ in range(count):
        x, y, depth, phase = rng.random(4)
        px = (x * VW + t * (3 + 9 * depth)) % VW
        py = (y * VH - t * (1 + 5 * depth)) % VH
        twinkle = 0.65 + 0.35 * math.sin(t * 0.9 + phase * math.tau)
        color = cv.brand["gold"] if phase > 0.72 else cv.brand["text"]
        cv.glow(px, py, 2.2 + 4.8 * depth ** 3, color,
                alpha * twinkle * (0.12 + 0.34 * depth))


def draw_cloud(cv: VCanvas, t: float, reveal: float, scene: Mapping[str, Any]):
    electrons = scene["electrons"]
    if reveal <= 0 or electrons <= 0:
        return
    blue = ar.rgb(cv.brand["blue"])
    s = cv.s

    dens, rad, ang = haze_field(scene["seed"], electrons)
    front = reveal * 430 / 2
    edge = np.clip((front - rad) / 35 + 0.3, 0, 1)
    ripple = 1 + 0.10 * np.sin(rad * 0.11 - t * 1.7) * np.sin(ang * 3 + t * 0.45)
    breathe = 1 + 0.08 * math.sin(t * 1.5)
    alpha = np.clip(
        dens ** 0.62 * 185 * ripple * breathe * edge * min(1, reveal * 2),
        0, 255,
    )
    haze = Image.new("RGBA", (VW // 2, VH // 2), (*blue, 0))
    haze.putalpha(Image.fromarray(alpha.astype(np.uint8), "L"))
    haze = haze.resize((round(VW * s), round(VH * s)), Image.Resampling.BICUBIC)
    cv.paste(haze, VW / 2, VH / 2)

    count = scene["cloud_points"]
    if count <= 0:
        return
    pool, period, phase, bright = ar.cloud_points(count, scene["seed"], electrons)
    cycle = (t + phase) / period
    index = (np.arange(count) + np.floor(cycle).astype(np.int64) * 7919) % len(pool)
    pos = pool[index] * CLOUD_PX
    life = np.sin(math.pi * (cycle % 1)) ** 2
    dist = np.hypot(pos[:, 0], pos[:, 1])
    weight = life * bright * np.clip((reveal * 430 - dist) / 60, 0, 1)
    x = cv.ox + (CENTER[0] + pos[:, 0]) * s
    y = cv.oy + (CENTER[1] + pos[:, 1]) * s
    w, h = cv.img.size
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    ok = (ix >= 0) & (iy >= 0) & (ix < w - 1) & (iy < h - 1)
    base = iy[ok] * w + ix[ok]
    buf = np.zeros(w * h, np.float64)
    for off, frac in (
        (0, (1 - fx) * (1 - fy)), (1, fx * (1 - fy)),
        (w, (1 - fx) * fy), (w + 1, fx * fy),
    ):
        buf += np.bincount(base + off, (weight * frac)[ok], minlength=w * h)
    a = np.clip(buf.reshape(h, w) * 560, 0, 255).astype(np.uint8)
    dots = Image.new("RGBA", (w, h), (*(min(255, c + 55) for c in blue), 0))
    dots.putalpha(Image.fromarray(a, "L"))
    cv.img.alpha_composite(dots)


def nucleon_position(item: tuple, t: float) -> tuple[float, float]:
    x, y, _, _, phase = item
    return (
        CENTER[0] + x * NUCLEON_SCALE + 1.2 * math.sin(t * 2.3 + phase),
        CENTER[1] + y * NUCLEON_SCALE + 1.2 * math.cos(t * 1.9 + phase * 1.7),
    )


def draw_nucleus(cv: VCanvas, t: float, tl: float, scene: Mapping[str, Any]):
    appear = ar.smooth(tl, 0.9, 2.2)
    if appear <= 0:
        return
    gold = cv.brand["gold"]
    pulse = 1 + 0.05 * math.sin(t * 2.0)
    cv.glow(*CENTER, 175 * pulse, gold, 0.42 * appear)
    seed_alpha = appear * (1 - ar.smooth(tl, 2.4, 3.3))
    cv.glow(*CENTER, 54 * pulse, cv.brand["text"], seed_alpha)

    layout = ar.nucleus_layout(scene["protons"], scene["neutrons"], scene["seed"])
    for i, item in enumerate(layout):
        start = 2.3 + 1.4 * i / max(len(layout), 1)
        u = ar.clamp((tl - start) / 0.65)
        if u <= 0:
            continue
        depth, is_proton = item[2], item[3]
        x, y = nucleon_position(item, t)
        travel = ar.smooth(u, 0, 1)
        x = CENTER[0] + (x - CENTER[0]) * travel
        y = CENTER[1] + (y - CENTER[1]) * travel
        radius = max(2, round(
            NUCLEON_R * (0.90 + 0.14 * depth) * cv.s * max(0.15, ar.ease_out_back(u))
        ))
        color = cv.brand["proton" if is_proton else "neutron"]
        cv.glow(x + 5, y + 8, 38, "#000000", 0.55 * u)
        cv.paste(ar.nucleon_sprite(radius, color, is_proton), x, y,
                 ar.smooth(u, 0, 0.6))


def draw_titles(cv: VCanvas, tl: float, scene: Mapping[str, Any]):
    brand = cv.brand
    kicker = scene.get("kicker", "")
    if kicker:
        cv.text(72, 132, kicker, 23, brand["gold"],
                ar.smooth(tl, 0.2, 1.1), bold=True, track=3.2)
    appear = ar.smooth(tl, 0.35, 1.5)
    cv.text(72, 200 + (1 - appear) * 8, scene["title"], 54,
            brand["text"], appear, bold=True, track=4.5)
    cv.rule(72, 232, 72 + 172 * ar.smooth(tl, 0.9, 1.8), 232,
            brand["gold"], 0.9, 4)
    counts = (
        f'{scene["element"]}   {scene["protons"]} PROTONS · '
        f'{scene["neutrons"]} NEUTRONS · {scene["electrons"]} ELECTRONS'
    )
    cv.text(72, 286, counts, 25, brand["gold"],
            ar.smooth(tl, 1.2, 2.2), track=1.2)
    cv.text(72, 1872, scene["disclaimer"], 20, brand["text"],
            0.62 * ar.smooth(tl, 1.6, 2.8), track=1.2)


def draw_cards(cv: VCanvas, tl: float, scene: Mapping[str, Any]):
    if not scene["show_labels"]:
        return
    b = cv.brand
    cards = (
        ("PROTON (+)", "positive charge", b["proton"], 2.5),
        ("ELECTRON (\u2212)", "negative charge", b["blue"], 4.8),
        ("NEUTRON (0)", "no net charge", b["neutron"], 7.0),
    )
    x, width, height, gap, y0 = 72, 936, 104, 12, 1360
    for i, (title, note, color, start) in enumerate(cards):
        alpha = ar.smooth(tl, start, start + 0.7)
        if alpha <= 0:
            continue
        slide = (1 - alpha) * 18
        pw, ph = max(1, round(width * cv.s)), max(1, round(height * cv.s))
        panel = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        draw = ImageDraw.Draw(panel)
        draw.rounded_rectangle(
            (0, 0, pw - 1, ph - 1), radius=round(18 * cv.s),
            fill=(18, 23, 31, round(205 * alpha)),
            outline=(*ar.rgb(color), round(125 * alpha)),
            width=max(1, round(2 * cv.s)),
        )
        bx = round(24 * cv.s)
        draw.rounded_rectangle(
            (bx, round(26 * cv.s), bx + round(8 * cv.s), ph - round(26 * cv.s)),
            radius=round(4 * cv.s), fill=(*ar.rgb(color), round(230 * alpha)),
        )
        font_title = ar.load_font(None, max(6, round(34 * cv.s)), True)
        font_note = ar.load_font(None, max(6, round(23 * cv.s)), False)
        tx = round(54 * cv.s)
        draw.text((tx, round(17 * cv.s)), title, font=font_title,
                  fill=(*ar.rgb(b["text"]), round(255 * alpha)))
        draw.text((tx, round(61 * cv.s)), note, font=font_note,
                  fill=(*ar.rgb(color), round(225 * alpha)))
        px = round(cv.ox + x * cv.s)
        py = round(cv.oy + (y0 + i * (height + gap) + slide) * cv.s)
        cv.img.alpha_composite(panel, (px, py))


def render_frame(t: float, width: int, height: int,
                 scene: Mapping[str, Any] | None = None,
                 brand: Mapping[str, Any] | None = None) -> Image.Image:
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    scene = {**ar.SCENE_DEFAULTS, **(scene or {})}
    brand = {**ar.BRAND_DEFAULTS, **(brand or {})}
    duration = float(scene["duration"])
    if duration <= 0:
        raise ValueError("duration must be positive")
    t = ar.clamp(float(t), 0.0, duration)
    tl = t * 10.0 / duration

    if scene["transparent_background"]:
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    else:
        img = ar.background(width, height, brand["background"],
                            brand["blue"]).copy()
    cv = VCanvas(img, brand)

    draw_dust(cv, t, scene["dust_particles"], scene["seed"],
              ar.smooth(tl, 0.0, 1.2))
    draw_cloud(cv, t, ar.smooth(tl, 3.7, 6.3), scene)
    draw_nucleus(cv, t, tl, scene)
    draw_titles(cv, tl, scene)
    draw_cards(cv, tl, scene)

    if not scene["transparent_background"]:
        fade = ar.smooth(tl, 0.0, 0.8)
        if fade < 1:
            flat = Image.new("RGBA", img.size, (*ar.rgb(brand["background"]), 255))
            img = Image.blend(flat, img, fade)
    return img
