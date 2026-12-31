"""Flat-shaded low-poly drawing primitives, cast and props for Episode 04 art."""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
INK = (26, 19, 15)

CAST = {
    "tt": dict(skin="#C99A78", skin_d="#A97C5E", hair="#3A2A22", coat="#5B2B2A", coat_d="#3E1C1C",
               lapel="#7A3A34", collar="#E8DCC8", eye="#2A1D16", beard=True, stubble="#6B5446"),
    "filby": dict(skin="#D2A079", skin_d="#B07F5C", hair="#8A5A36", coat="#3F5A3F", coat_d="#2C3F2C",
                  lapel="#53744F", collar="#EADFCB", eye="#2A1D16", moustache=True),
    "medical_man": dict(skin="#C89474", skin_d="#A7765B", hair="#B9B3AA", coat="#3B3F4A", coat_d="#282B33",
                        lapel="#4E5463", collar="#EDE6D8", eye="#2A1D16", moustache=True, glasses=True, age=True),
    "editor": dict(skin="#D6A783", skin_d="#B28565", hair="#2A211E", coat="#2F3D5C", coat_d="#1F2A41",
                   lapel="#40527A", collar="#F0E9DB", eye="#2A1D16"),
    "psychologist": dict(skin="#D0A382", skin_d="#AC8266", hair="#9C7B58", coat="#5A6470", coat_d="#404751",
                         lapel="#6F7B89", collar="#ECE3D2", eye="#2A1D16", glasses=True, thin=True),
    "narrator": dict(skin="#C89A78", skin_d="#A57C60", hair="#4A3B32", coat="#6A4A2E", coat_d="#4A3220",
                     lapel="#83603F", collar="#EFE7D6", eye="#2A1D16", greying=True),
    "housekeeper": dict(skin="#D3AA8C", skin_d="#B08768", hair="#5A4636", coat="#3F4A5A", coat_d="#2C3440",
                        lapel="#55637A", collar="#E9E2D4", eye="#2A1D16", female=True, bun=True),
    "elo": dict(skin="#E3C3A6", skin_d="#C4A084", hair="#C9A45C", coat="#7C8C6A", coat_d="#5D6B4E",
                lapel="#93A37E", collar="#F0EADA", eye="#3C5A4A"),
}


def rgb(c):
    if isinstance(c, tuple):
        return c[:3]
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def shade(c, f):
    r, g, b = rgb(c)
    return tuple(max(0, min(255, int(v * f))) for v in (r, g, b))


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def P(d: ImageDraw.ImageDraw, pts, fill, outline=INK, width=4):
    pts = [(int(x), int(y)) for x, y in pts]
    d.polygon(pts, fill=fill)
    if width and outline is not None:
        d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def E(d, box, fill, outline=INK, width=4):
    d.ellipse([int(v) for v in box], fill=fill, outline=outline, width=width)


def R(d, box, fill, outline=INK, width=4, radius=0):
    b = [int(v) for v in box]
    if radius:
        d.rounded_rectangle(b, radius=radius, fill=fill, outline=outline, width=width)
    else:
        d.rectangle(b, fill=fill, outline=outline, width=width)


def L(d, pts, fill, width=4):
    d.line([(int(x), int(y)) for x, y in pts], fill=fill, width=width, joint="curve")


def vgrad(img: Image.Image, top, bottom, box=None):
    w, h = img.size
    x0, y0, x1, y1 = box or (0, 0, w, h)
    t, b = np.array(rgb(top), dtype=np.float32), np.array(rgb(bottom), dtype=np.float32)
    g = np.linspace(0, 1, max(1, y1 - y0), dtype=np.float32)[:, None]
    strip = (t[None, :] * (1 - g) + b[None, :] * g).astype(np.uint8)
    arr = np.repeat(strip[:, None, :], x1 - x0, axis=1)
    base = np.asarray(img).copy()
    base[y0:y1, x0:x1, :3] = arr
    if base.shape[2] == 4:
        base[y0:y1, x0:x1, 3] = 255
    img.paste(Image.fromarray(base, img.mode))


def glow(img: Image.Image, cx, cy, r, color, strength=0.6, mode="screen"):
    """Soft radial light (additive-ish) composited onto an RGB/RGBA image."""
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    y0, y1 = max(0, int(cy - r)), min(h, int(cy + r))
    x0, x1 = max(0, int(cx - r)), min(w, int(cx + r))
    if y1 <= y0 or x1 <= x0:
        return img
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / float(r)
    fall = np.clip(1.0 - dist, 0, 1) ** 2
    col = np.array(rgb(color), dtype=np.float32)
    region = arr[y0:y1, x0:x1, :3]
    add = col[None, None, :] * (fall * strength)[..., None]
    region[:] = 255 - (255 - region) * (1 - add / 255.0) if mode == "screen" else region + add
    arr[y0:y1, x0:x1, :3] = np.clip(region, 0, 255)
    if arr.shape[2] == 4:
        arr[y0:y1, x0:x1, 3] = 255
    img.paste(Image.fromarray(arr.astype(np.uint8), img.mode))
    return img


def vignette(img: Image.Image, strength=0.45):
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / 1.414
    v = np.clip((d - 0.35) / 0.65, 0, 1) ** 1.8 * strength
    arr[..., :3] = arr[..., :3] * (1 - v[..., None])
    img.paste(Image.fromarray(arr.astype(np.uint8), img.mode))
    return img


def grain(img: Image.Image, amount=5, seed=1):
    rng = np.random.default_rng(seed)
    arr = np.asarray(img).astype(np.float32)
    n = rng.normal(0, amount, arr.shape[:2])[..., None]
    arr[..., :3] = np.clip(arr[..., :3] + n, 0, 255)
    img.paste(Image.fromarray(arr.astype(np.uint8), img.mode))
    return img


def paste_center(img: Image.Image, sprite: Image.Image, cx, cy):
    x, y = int(cx - sprite.width / 2), int(cy - sprite.height / 2)
    img.alpha_composite(sprite, (x, y)) if img.mode == "RGBA" else img.paste(sprite, (x, y), sprite if sprite.mode == "RGBA" else None)


# ------------------------------------------------------------------ characters
def _mouth(d, cx, cy, s, kind, ink=INK):
    if kind in ("line", "neutral"):
        L(d, [(cx - 14 * s, cy), (cx + 14 * s, cy)], ink, max(2, int(3 * s)))
    elif kind == "smile":
        d.arc([cx - 20 * s, cy - 14 * s, cx + 20 * s, cy + 10 * s], 20, 160, fill=ink, width=max(2, int(3 * s)))
    elif kind == "smirk":
        d.arc([cx - 18 * s, cy - 12 * s, cx + 22 * s, cy + 8 * s], 25, 150, fill=ink, width=max(2, int(3 * s)))
    elif kind == "laugh":
        E(d, (cx - 17 * s, cy - 6 * s, cx + 17 * s, cy + 14 * s), "#3A1414", ink, max(2, int(3 * s)))
        d.rectangle([cx - 11 * s, cy - 5 * s, cx + 11 * s, cy + 1 * s], fill="#F2E8D8")
    elif kind == "open":
        E(d, (cx - 10 * s, cy - 4 * s, cx + 10 * s, cy + 11 * s), "#3A1414", ink, max(2, int(3 * s)))
    elif kind == "frown":
        d.arc([cx - 18 * s, cy + 2 * s, cx + 18 * s, cy + 24 * s], 200, 340, fill=ink, width=max(2, int(3 * s)))
    elif kind == "small":
        E(d, (cx - 5 * s, cy - 1 * s, cx + 5 * s, cy + 6 * s), "#3A1414", ink, max(1, int(2 * s)))
    elif kind == "tight":
        L(d, [(cx - 16 * s, cy + 2 * s), (cx + 16 * s, cy + 2 * s)], ink, max(2, int(4 * s)))


def draw_bust(img: Image.Image, cx, cy, s, who, expr="neutral", variant="normal",
              mouth="line", eyes="open", tilt=0.0, flip=False, alpha=1.0):
    """Head-and-shoulders character in the flat low-poly + ink-outline style.
    cx, cy = head centre; s = scale (1.0 -> head ~150 px tall on a 1080p frame)."""
    c = CAST[who]
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    skin, skin_d, hair, coat, coat_d = c["skin"], c["skin_d"], c["hair"], c["coat"], c["coat_d"]
    if variant == "dishevelled":
        skin = mix(skin, "#B9B2A4", 0.18)
        skin_d = mix(skin_d, "#8E877B", 0.2)
        hair = mix(hair, "#9A948B", 0.45)
        coat = mix(coat, "#6E655C", 0.32)
        coat_d = mix(coat_d, "#4C453F", 0.3)
    elif variant == "washed":
        skin = mix(skin, "#E0C0A6", 0.35)
        hair = mix(hair, "#6E6760", 0.35)
        coat = mix(coat, "#6A5F56", 0.25)
    if c.get("greying"):
        hair = mix(hair, "#B8B1A6", 0.35)
    skinny = 0.9 if c.get("thin") else 1.0
    sx = s * skinny
    # body / coat
    shoulder_y = cy + 96 * s
    P(d, [(cx - 165 * sx, cy + 420 * s), (cx - 150 * sx, shoulder_y + 58 * s), (cx - 86 * sx, shoulder_y + 8 * s),
          (cx - 34 * sx, shoulder_y - 6 * s), (cx + 34 * sx, shoulder_y - 6 * s), (cx + 86 * sx, shoulder_y + 8 * s),
          (cx + 150 * sx, shoulder_y + 58 * s), (cx + 165 * sx, cy + 420 * s)], coat, INK, max(3, int(5 * s)))
    # shaded side plane
    P(d, [(cx + 40 * sx, shoulder_y + 12 * s), (cx + 86 * sx, shoulder_y + 12 * s), (cx + 150 * sx, shoulder_y + 58 * s),
          (cx + 165 * sx, cy + 420 * s), (cx + 70 * sx, cy + 420 * s)], coat_d, None, 0)
    L(d, [(cx - 150 * sx, shoulder_y + 58 * s), (cx - 86 * sx, shoulder_y + 8 * s), (cx - 34 * sx, shoulder_y - 6 * s),
          (cx + 34 * sx, shoulder_y - 6 * s), (cx + 86 * sx, shoulder_y + 8 * s), (cx + 150 * sx, shoulder_y + 58 * s),
          (cx + 165 * sx, cy + 420 * s)], INK, max(3, int(5 * s)))
    # shirt / cravat
    P(d, [(cx - 34 * sx, shoulder_y - 6 * s), (cx, shoulder_y + 74 * s), (cx + 34 * sx, shoulder_y - 6 * s),
          (cx + 20 * sx, shoulder_y - 30 * s), (cx - 20 * sx, shoulder_y - 30 * s)], c["collar"], INK, max(2, int(4 * s)))
    # lapels
    P(d, [(cx - 36 * sx, shoulder_y - 4 * s), (cx - 12 * sx, shoulder_y + 44 * s), (cx - 52 * sx, shoulder_y + 120 * s),
          (cx - 96 * sx, shoulder_y + 24 * s)], c["lapel"], INK, max(2, int(3 * s)))
    P(d, [(cx + 36 * sx, shoulder_y - 4 * s), (cx + 12 * sx, shoulder_y + 44 * s), (cx + 52 * sx, shoulder_y + 120 * s),
          (cx + 96 * sx, shoulder_y + 24 * s)], c["lapel"], INK, max(2, int(3 * s)))
    # neck
    P(d, [(cx - 26 * sx, cy + 52 * s), (cx - 28 * sx, shoulder_y + 4 * s), (cx + 28 * sx, shoulder_y + 4 * s),
          (cx + 26 * sx, cy + 52 * s)], skin_d, INK, max(3, int(4 * s)))
    # head (jaw + cranium)
    hw, hh = 56 * sx, 70 * s
    P(d, [(cx - hw * 0.86, cy - 30 * s), (cx - hw, cy + 4 * s), (cx - hw * 0.8, cy + 40 * s),
          (cx - 26 * sx, cy + hh), (cx + 26 * sx, cy + hh), (cx + hw * 0.8, cy + 40 * s),
          (cx + hw, cy + 4 * s), (cx + hw * 0.86, cy - 30 * s), (cx + 30 * sx, cy - 62 * s),
          (cx - 30 * sx, cy - 62 * s)], skin, INK, max(3, int(5 * s)))
    # side shadow plane
    P(d, [(cx + 26 * sx, cy - 50 * s), (cx + hw * 0.86, cy - 30 * s), (cx + hw, cy + 4 * s),
          (cx + hw * 0.8, cy + 40 * s), (cx + 26 * sx, cy + hh), (cx + 34 * sx, cy + 30 * s)], skin_d, None, 0)
    L(d, [(cx + hw * 0.86, cy - 30 * s), (cx + hw, cy + 4 * s), (cx + hw * 0.8, cy + 40 * s), (cx + 26 * sx, cy + hh)], INK, max(3, int(5 * s)))
    # ears
    E(d, (cx - hw - 12 * s, cy - 4 * s, cx - hw + 6 * s, cy + 26 * s), skin, INK, max(2, int(4 * s)))
    E(d, (cx + hw - 6 * s, cy - 4 * s, cx + hw + 12 * s, cy + 26 * s), skin_d, INK, max(2, int(4 * s)))
    # hair
    if c.get("bun"):
        E(d, (cx + 18 * s, cy - 96 * s, cx + 78 * s, cy - 36 * s), hair, INK, max(3, int(4 * s)))
        P(d, [(cx - hw - 6 * s, cy - 2 * s), (cx - hw - 2 * s, cy - 46 * s), (cx - 28 * s, cy - 78 * s),
              (cx + 30 * s, cy - 78 * s), (cx + hw + 4 * s, cy - 44 * s), (cx + hw + 2 * s, cy - 2 * s),
              (cx + 40 * s, cy - 34 * s), (cx - 40 * s, cy - 34 * s)], hair, INK, max(3, int(5 * s)))
    else:
        P(d, [(cx - hw - 6 * s, cy - 8 * s), (cx - hw - 4 * s, cy - 46 * s), (cx - 34 * sx, cy - 76 * s),
              (cx + 30 * sx, cy - 78 * s), (cx + hw + 6 * s, cy - 44 * s), (cx + hw + 4 * s, cy - 8 * s),
              (cx + 44 * sx, cy - 34 * s), (cx + 18 * sx, cy - 24 * s), (cx - 10 * sx, cy - 44 * s),
              (cx - 40 * sx, cy - 28 * s)], hair, INK, max(3, int(5 * s)))
        if variant == "dishevelled" or expr == "shaken":
            P(d, [(cx - 50 * s, cy - 66 * s), (cx - 78 * s, cy - 92 * s), (cx - 28 * s, cy - 80 * s)], hair, INK, max(2, int(4 * s)))
            P(d, [(cx + 12 * s, cy - 78 * s), (cx + 30 * s, cy - 104 * s), (cx + 44 * s, cy - 68 * s)], hair, INK, max(2, int(4 * s)))
    # forehead highlight
    P(d, [(cx - 30 * s, cy - 40 * s), (cx - 4 * s, cy - 50 * s), (cx + 14 * s, cy - 30 * s), (cx - 20 * s, cy - 24 * s)],
      shade(mix(skin, "#FFFFFF", 0.25), 1.0), None, 0)
    # brows
    brow_y = cy - 16 * s
    btilt = {"worry": 6, "shaken": -5, "angry": -8, "stern": -5, "surprised": 5}.get(expr, 0)
    L(d, [(cx - 40 * s, brow_y - btilt * 0.4), (cx - 12 * s, brow_y + btilt * 0.6)], hair if hair != "#B9B3AA" else "#8F8A82", max(3, int(5 * s)))
    L(d, [(cx + 12 * s, brow_y + btilt * 0.6), (cx + 40 * s, brow_y - btilt * 0.4)], hair if hair != "#B9B3AA" else "#8F8A82", max(3, int(5 * s)))
    # eyes
    for ex in (cx - 24 * sx, cx + 24 * sx):
        if eyes == "closed":
            L(d, [(ex - 11 * s, cy - 2 * s), (ex + 11 * s, cy - 2 * s)], INK, max(2, int(3 * s)))
        else:
            E(d, (ex - 11 * s, cy - 9 * s, ex + 11 * s, cy + 5 * s), "#F3EBDD", INK, max(2, int(3 * s)))
            E(d, (ex - 5 * s + (2 * s if flip else 0), cy - 6 * s, ex + 5 * s + (2 * s if flip else 0), cy + 4 * s), c["eye"], INK, 1)
            E(d, (ex - 2 * s, cy - 4 * s, ex + 1 * s, cy - 1 * s), "#FFFFFF", None, 0)
    # nose
    P(d, [(cx - 5 * s, cy + 2 * s), (cx + 6 * s, cy + 19 * s), (cx - 8 * s, cy + 21 * s)], skin_d, INK, max(2, int(3 * s)))
    # cheeks / age
    if c.get("age"):
        L(d, [(cx - 46 * s, cy + 8 * s), (cx - 36 * s, cy + 18 * s)], skin_d, max(2, int(3 * s)))
        L(d, [(cx + 46 * s, cy + 8 * s), (cx + 36 * s, cy + 18 * s)], skin_d, max(2, int(3 * s)))
    # facial hair
    if c.get("beard"):
        P(d, [(cx - 44 * s, cy + 22 * s), (cx - 30 * s, cy + 30 * s), (cx - 14 * s, cy + 24 * s), (cx, cy + 28 * s),
              (cx + 14 * s, cy + 24 * s), (cx + 30 * s, cy + 30 * s), (cx + 44 * s, cy + 22 * s),
              (cx + 34 * s, cy + 56 * s), (cx, cy + hh + 8 * s), (cx - 34 * s, cy + 56 * s)],
          c["stubble"], INK if False else None, 0)
    if c.get("moustache"):
        P(d, [(cx - 30 * s, cy + 26 * s), (cx, cy + 18 * s), (cx + 30 * s, cy + 26 * s), (cx + 16 * s, cy + 34 * s),
              (cx, cy + 30 * s), (cx - 16 * s, cy + 34 * s)], c["hair"], INK, max(2, int(3 * s)))
    # mouth
    my = cy + 46 * s
    _mouth(d, cx, my, s, expr if mouth == "auto" else mouth)
    # glasses
    if c.get("glasses"):
        R(d, (cx - 44 * sx, cy - 14 * s, cx - 6 * sx, cy + 10 * s), None, "#2A2622", max(2, int(3 * s)), radius=int(8 * s))
        R(d, (cx + 6 * sx, cy - 14 * s, cx + 44 * sx, cy + 10 * s), None, "#2A2622", max(2, int(3 * s)), radius=int(8 * s))
        L(d, [(cx - 6 * sx, cy - 2 * s), (cx + 6 * sx, cy - 2 * s)], "#2A2622", max(2, int(3 * s)))
        # lens sheen
        L(d, [(cx - 36 * sx, cy - 8 * s), (cx - 24 * sx, cy - 10 * s)], "#FFFFFF", max(1, int(2 * s)))
    # TT injury details
    if who == "tt" and variant in ("dishevelled", "washed", "journey_dirty"):
        L(d, [(cx + 30 * s, cy + 50 * s), (cx + 42 * s, cy + 58 * s)], "#B5322B", max(2, int(3 * s)))
        L(d, [(cx + 33 * s, cy + 53 * s), (cx + 39 * s, cy + 55 * s)], "#E36B5E", max(1, int(2 * s)))
    if who == "tt" and variant in ("dishevelled", "journey_dirty"):
        rng = random.Random(7)
        for _ in range(22):
            px = cx + rng.uniform(-150, 150) * sx
            py = cy + rng.uniform(110, 330) * s
            E(d, (px - 3 * s, py - 3 * s, px + 3 * s, py + 3 * s), mix(coat, "#C9C2B4", 0.55), None, 0)
        P(d, [(cx - 110 * sx, cy + 150 * s), (cx - 70 * sx, cy + 140 * s), (cx - 82 * sx, cy + 176 * s), (cx - 122 * sx, cy + 182 * s)],
          "#5F8A3A", "#2F4A1C", max(2, int(3 * s)))
        P(d, [(cx + 62 * sx, cy + 190 * s), (cx + 100 * sx, cy + 178 * s), (cx + 112 * sx, cy + 208 * s), (cx + 78 * sx, cy + 222 * s)],
          "#5F8A3A", "#2F4A1C", max(2, int(3 * s)))
    if who == "tt" and variant == "washed":
        P(d, [(cx - 110 * sx, cy + 150 * s), (cx - 70 * sx, cy + 140 * s), (cx - 82 * sx, cy + 176 * s), (cx - 122 * sx, cy + 182 * s)],
          "#5F8A3A", "#2F4A1C", max(2, int(3 * s)))
        P(d, [(cx + 62 * sx, cy + 190 * s), (cx + 100 * sx, cy + 178 * s), (cx + 112 * sx, cy + 208 * s), (cx + 78 * sx, cy + 222 * s)],
          "#5F8A3A", "#2F4A1C", max(2, int(3 * s)))
    if tilt:
        layer = layer.rotate(tilt, center=(cx, cy + 120 * s), resample=Image.BICUBIC, expand=False)
    if alpha < 1.0:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def draw_figure(img: Image.Image, cx, floor_y, h, who, variant="normal", pose="stand",
                mouth="line", expr="neutral", flip=False, hold_glass=False, seated=False,
                face_dir=0):
    """Full-body figure (flat low-poly) for wides. h = total height in px."""
    c = CAST[who]
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    skin, skin_d, hair, coat, coat_d = c["skin"], c["skin_d"], c["hair"], c["coat"], c["coat_d"]
    if variant == "dishevelled":
        skin = mix(skin, "#B9B2A4", 0.18)
        hair = mix(hair, "#9A948B", 0.45)
        coat = mix(coat, "#6E655C", 0.32)
        coat_d = mix(coat_d, "#4C453F", 0.3)
    elif variant == "washed":
        skin = mix(skin, "#E0C0A6", 0.3)
        hair = mix(hair, "#6E6760", 0.35)
    lw = max(2, int(h * 0.012))
    lean = 0.0
    if pose == "limp":
        lean = -10 if not flip else 10
    top = floor_y - h
    head_r = h * 0.085
    hy = top + head_r * 1.15
    hip_y = floor_y - h * (0.36 if seated else 0.47)
    sh_y = top + h * 0.24 + lean * h * 0.004
    # legs
    if variant in ("dishevelled", "journey_dirty"):
        trouser = "#3A3531"
    else:
        trouser = "#2C2A30"
    lx = h * 0.055
    if seated:
        # thighs forward, shins down
        d.line([(cx - lx, hip_y), (cx - lx * 1.6, hip_y + h * 0.04)], fill=trouser, width=int(h * 0.07))
        P(d, [(cx - lx * 1.6, hip_y + h * 0.02), (cx - lx * 0.2, hip_y + h * 0.02), (cx - lx * 0.3, floor_y), (cx - lx * 1.6, floor_y)], trouser, INK, lw)
        P(d, [(cx + lx * 0.2, hip_y + h * 0.02), (cx + lx * 1.4, hip_y + h * 0.02), (cx + lx * 1.4, floor_y), (cx + lx * 0.2, floor_y)], shade(trouser, 0.85), INK, lw)
    else:
        for i, dx in enumerate((-lx, lx)):
            off = (h * 0.035) * (1 if pose == "limp" and i == 1 else 0)
            P(d, [(cx + dx - h * 0.04, hip_y), (cx + dx + h * 0.04, hip_y), (cx + dx + h * 0.032, floor_y - h * 0.06 + off),
                  (cx + dx - h * 0.034, floor_y - h * 0.06 + off)], trouser if i == 0 else shade(trouser, 0.85), INK, lw)
            if variant in ("dishevelled", "journey_dirty") or True:
                # boots/shoes; dishevelled TT has only torn socks
                pass
            if variant in ("dishevelled", "journey_dirty"):
                sock = "#D8D0BF" if i == 0 else "#C9C0AE"
                P(d, [(cx + dx - h * 0.036, floor_y - h * 0.075 + off), (cx + dx + h * 0.034, floor_y - h * 0.075 + off),
                      (cx + dx + h * 0.05, floor_y + off), (cx + dx - h * 0.04, floor_y + off)], sock, INK, lw)
                L(d, [(cx + dx - h * 0.02, floor_y - h * 0.03 + off), (cx + dx + h * 0.02, floor_y - h * 0.03 + off)], "#8A3B32", max(1, lw - 1))
            else:
                P(d, [(cx + dx - h * 0.04, floor_y - h * 0.07 + off), (cx + dx + h * 0.04, floor_y - h * 0.07 + off),
                      (cx + dx + h * 0.07, floor_y + off), (cx + dx - h * 0.05, floor_y + off)], "#1E1A18", INK, lw)
    # coat body
    torso_top = sh_y
    P(d, [(cx - h * 0.105, torso_top), (cx - h * 0.13, torso_top + h * 0.06), (cx - h * 0.115, hip_y + h * 0.12),
          (cx - h * 0.04, hip_y + h * 0.14), (cx + h * 0.04, hip_y + h * 0.14), (cx + h * 0.115, hip_y + h * 0.12),
          (cx + h * 0.13, torso_top + h * 0.06), (cx + h * 0.105, torso_top)], coat, INK, lw)
    P(d, [(cx + h * 0.02, torso_top + h * 0.01), (cx + h * 0.105, torso_top + h * 0.01), (cx + h * 0.125, torso_top + h * 0.06),
          (cx + h * 0.11, hip_y + h * 0.12), (cx + h * 0.03, hip_y + h * 0.14)], coat_d, None, 0)
    # shirt collar
    P(d, [(cx - h * 0.04, torso_top), (cx, torso_top + h * 0.07), (cx + h * 0.04, torso_top)], c["collar"], INK, max(1, lw - 1))
    # arms
    if hold_glass:
        P(d, [(cx + h * 0.09, torso_top + h * 0.03), (cx + h * 0.16, torso_top + h * 0.12), (cx + h * 0.19, torso_top + h * 0.1),
              (cx + h * 0.12, torso_top - h * 0.01)], coat, INK, lw)
        gx, gy = cx + h * 0.20, torso_top + h * 0.04
        draw_glass(layer, gx, gy, h * 0.00042, wine=True, outline=INK)
    else:
        for sgn in (-1, 1):
            P(d, [(cx + sgn * h * 0.10, torso_top + h * 0.01), (cx + sgn * h * 0.15, torso_top + h * 0.16),
                  (cx + sgn * h * 0.125, hip_y + h * 0.08), (cx + sgn * h * 0.085, hip_y + h * 0.07),
                  (cx + sgn * h * 0.10, torso_top + h * 0.12)], coat if sgn < 0 else coat_d, INK, lw)
    # neck + head
    R(d, (cx - h * 0.032, sh_y - h * 0.035, cx + h * 0.032, sh_y + h * 0.01), skin_d, INK, lw)
    E(d, (cx - head_r * 0.86, hy - head_r, cx + head_r * 0.86, hy + head_r), skin, INK, lw)
    # hair cap
    P(d, [(cx - head_r * 0.92, hy - head_r * 0.1), (cx - head_r * 0.8, hy - head_r * 0.85),
          (cx - head_r * 0.1, hy - head_r * 1.12), (cx + head_r * 0.7, hy - head_r * 0.8),
          (cx + head_r * 0.92, hy - head_r * 0.05), (cx + head_r * 0.55, hy - head_r * 0.5),
          (cx - head_r * 0.5, hy - head_r * 0.45)], hair, INK, lw)
    # face hint
    if h > 220:
        for ex in (cx - head_r * 0.32, cx + head_r * 0.32):
            E(d, (ex - head_r * 0.09, hy - head_r * 0.08, ex + head_r * 0.09, hy + head_r * 0.06), INK, None, 0)
        if expr == "laugh":
            E(d, (cx - head_r * 0.28, hy + head_r * 0.3, cx + head_r * 0.28, hy + head_r * 0.62), "#3A1414", INK, 1)
        elif c.get("moustache"):
            L(d, [(cx - head_r * 0.32, hy + head_r * 0.42), (cx + head_r * 0.32, hy + head_r * 0.42)], hair, max(2, int(h * 0.02)))
        else:
            L(d, [(cx - head_r * 0.26, hy + head_r * 0.45), (cx + head_r * 0.26, hy + head_r * 0.45)], INK, max(2, int(h * 0.014)))
        if c.get("glasses"):
            E(d, (cx - head_r * 0.5, hy - head_r * 0.18, cx - head_r * 0.08, hy + head_r * 0.14), None, INK, max(2, int(h * 0.012)))
            E(d, (cx + head_r * 0.08, hy - head_r * 0.18, cx + head_r * 0.5, hy + head_r * 0.14), None, INK, max(2, int(h * 0.012)))
    if variant in ("dishevelled", "journey_dirty"):
        # green smears on coat
        P(d, [(cx - h * 0.09, torso_top + h * 0.10), (cx - h * 0.03, torso_top + h * 0.09), (cx - h * 0.04, torso_top + h * 0.15), (cx - h * 0.10, torso_top + h * 0.14)],
          "#5F8A3A", "#2F4A1C", max(1, lw - 1))
        P(d, [(cx + h * 0.02, torso_top + h * 0.16), (cx + h * 0.08, torso_top + h * 0.15), (cx + h * 0.085, torso_top + h * 0.21), (cx + h * 0.03, torso_top + h * 0.22)],
          "#5F8A3A", "#2F4A1C", max(1, lw - 1))
        # cut on chin (screen-right)
        L(d, [(cx + head_r * 0.35, hy + head_r * 0.72), (cx + head_r * 0.62, hy + head_r * 0.84)], "#B5322B", max(2, int(h * 0.012)))
    if lean:
        layer = layer.rotate(lean * 0.4, center=(cx, hip_y), resample=Image.BICUBIC)
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


# ------------------------------------------------------------------ props
def draw_glass(img: Image.Image, cx, cy, s=1.0, wine=True, outline=INK, level=0.55, fill_alpha=210, tilt=0.0):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = max(0.25, s)
    col = (222, 232, 236, 95)
    # bowl
    P(d, [(cx - 46 * s, cy - 120 * s), (cx + 46 * s, cy - 120 * s), (cx + 38 * s, cy - 26 * s), (cx + 14 * s, cy), (cx - 14 * s, cy), (cx - 38 * s, cy - 26 * s)],
      col, outline, max(2, int(4 * s)))
    if wine:
        lv = cy - 120 * s + (1 - level) * 94 * s
        wl = 46 * s * (0.55 + 0.45 * ((lv - (cy - 120 * s)) / (94 * s))) if False else 43 * s
        P(d, [(cx - 42 * s, lv + 8 * s), (cx + 42 * s, lv + 8 * s), (cx + 40 * s, cy - 26 * s), (cx + 13 * s, cy - 2 * s),
              (cx - 13 * s, cy - 2 * s), (cx - 40 * s, cy - 26 * s)], (128, 24, 30, fill_alpha), outline, max(1, int(3 * s)))
        d.ellipse([cx - 42 * s, lv - 4 * s, cx + 42 * s, lv + 12 * s], fill=(158, 36, 40, fill_alpha), outline=outline, width=max(1, int(2 * s)))
    # stem + foot
    L(d, [(cx, cy), (cx, cy + 70 * s)], (215, 225, 230, 160), max(2, int(7 * s)))
    d.ellipse([cx - 42 * s, cy + 64 * s, cx + 42 * s, cy + 82 * s], fill=(215, 225, 230, 130), outline=outline, width=max(1, int(3 * s)))
    if tilt:
        layer = layer.rotate(tilt, center=(cx, cy), resample=Image.BICUBIC)
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def draw_plate_food(img, cx, cy, s=1.0):
    d = ImageDraw.Draw(img)
    E(d, (cx - 190 * s, cy - 52 * s, cx + 190 * s, cy + 56 * s), "#E9E2D2", INK, max(3, int(5 * s)))
    E(d, (cx - 150 * s, cy - 36 * s, cx + 150 * s, cy + 38 * s), "#F4EFE4", "#8C8377", max(2, int(3 * s)))
    # mutton pieces (brown, rounded polygons)
    for dx, dy, w, h, c in [(-70, -12, 90, 46, "#6B3A22"), (-8, -26, 100, 50, "#7C4529"), (58, -8, 86, 44, "#5E301C"),
                            (-25, 4, 78, 36, "#8A4E2E")]:
        P(d, [(cx + (dx - w / 2) * s, cy + (dy - h / 2) * s), (cx + (dx + w / 2) * s, cy + (dy - h / 3) * s),
              (cx + (dx + w / 2 - 8) * s, cy + (dy + h / 2) * s), (cx + (dx - w / 2 + 6) * s, cy + (dy + h / 2 - 3) * s)],
          c, INK, max(2, int(4 * s)))
        L(d, [(cx + (dx - w / 4) * s, cy + dy * s), (cx + (dx + w / 4) * s, cy + (dy - 4) * s)], "#B57848", max(2, int(4 * s)))
    # gravy
    E(d, (cx - 98 * s, cy + 2 * s, cx + 96 * s, cy + 28 * s), (104, 58, 30, 180), None, 0)


def draw_watch(img, cx, cy, s=1.0, face=True):
    d = ImageDraw.Draw(img)
    E(d, (cx - 80 * s, cy - 80 * s, cx + 80 * s, cy + 80 * s), "#C9A24E", INK, max(3, int(5 * s)))
    E(d, (cx - 64 * s, cy - 64 * s, cx + 64 * s, cy + 64 * s), "#F3ECD9", INK, max(2, int(4 * s)))
    for i in range(12):
        a = math.radians(i * 30)
        L(d, [(cx + math.sin(a) * 54 * s, cy - math.cos(a) * 54 * s), (cx + math.sin(a) * 48 * s, cy - math.cos(a) * 48 * s)], "#2B2018", max(2, int(3 * s)))
    # crown / chain ring
    E(d, (cx - 14 * s, cy - 100 * s, cx + 14 * s, cy - 72 * s), "#C9A24E", INK, max(2, int(4 * s)))
    # hands stopped at 10:09
    L(d, [(cx, cy), (cx - 22 * s, cy - 30 * s)], "#1E1B17", max(3, int(6 * s)))
    L(d, [(cx, cy), (cx + 34 * s, cy - 22 * s)], "#1E1B17", max(3, int(5 * s)))
    E(d, (cx - 6 * s, cy - 6 * s, cx + 6 * s, cy + 6 * s), "#C9A24E", INK, max(1, int(2 * s)))


def draw_leaf(img, cx, cy, s=1.0, angle=20, colour="#6E9B3F", vein="#3E5C22"):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(cx - 90 * s, cy), (cx - 30 * s, cy - 34 * s), (cx + 40 * s, cy - 26 * s), (cx + 96 * s, cy - 6 * s),
           (cx + 40 * s, cy + 26 * s), (cx - 30 * s, cy + 30 * s)]
    P(d, pts, colour, INK, max(2, int(4 * s)))
    L(d, [(cx - 100 * s, cy + 2 * s), (cx + 110 * s, cy - 4 * s)], vein, max(2, int(4 * s)))
    for t in (-0.4, -0.1, 0.25, 0.55):
        L(d, [(cx + t * 120 * s, cy - 2 * s), (cx + (t + 0.14) * 120 * s, cy - 18 * s)], vein, max(1, int(2 * s)))
        L(d, [(cx + t * 120 * s, cy + 2 * s), (cx + (t + 0.14) * 120 * s, cy + 18 * s)], vein, max(1, int(2 * s)))
    layer = layer.rotate(angle, center=(cx, cy), resample=Image.BICUBIC)
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def draw_flower(img, cx, cy, s=1.0, petals=9, colour="#F7F3EA", center="#E9C25B", stem=True, wilt=0.0, angle=0.0):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if stem:
        L(d, [(cx, cy + 18 * s), (cx + 20 * s, cy + 150 * s), (cx + 44 * s, cy + 250 * s)], "#4F6E3A", max(3, int(7 * s)))
        P(d, [(cx + 12 * s, cy + 120 * s), (cx + 70 * s, cy + 96 * s), (cx + 56 * s, cy + 150 * s), (cx + 22 * s, cy + 156 * s)], "#6E9B4A", INK, max(2, int(3 * s)))
    for i in range(petals):
        a = 2 * math.pi * i / petals + 0.2
        rd = 44 * s * (1 if i % 2 == 0 else 0.86)
        px, py = cx + math.cos(a) * rd, cy + math.sin(a) * rd * (1 - wilt * 0.3)
        E(d, (px - 26 * s, py - 16 * s, px + 26 * s, py + 16 * s), colour, "#9E9587", max(1, int(3 * s)))
    E(d, (cx - 18 * s, cy - 18 * s, cx + 18 * s, cy + 18 * s), center, "#9A7422", max(2, int(3 * s)))
    if angle:
        layer = layer.rotate(angle, center=(cx, cy), resample=Image.BICUBIC)
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def draw_clock_face(img, cx, cy, r, hours=10, minutes=1, wood="#5A3A22", face="#F2E8D2", rim="#C9A24E"):
    d = ImageDraw.Draw(img)
    E(d, (cx - r * 1.16, cy - r * 1.16, cx + r * 1.16, cy + r * 1.16), wood, INK, max(3, int(r * 0.05)))
    E(d, (cx - r * 1.02, cy - r * 1.02, cx + r * 1.02, cy + r * 1.02), rim, INK, max(2, int(r * 0.035)))
    E(d, (cx - r, cy - r, cx + r, cy + r), face, INK, max(2, int(r * 0.03)))
    for i in range(12):
        a = math.radians(i * 30)
        r1, r2 = (0.80, 0.94) if i % 3 else (0.72, 0.94)
        L(d, [(cx + math.sin(a) * r * r1, cy - math.cos(a) * r * r1), (cx + math.sin(a) * r * r2, cy - math.cos(a) * r * r2)], "#2B2018", max(2, int(r * 0.035)))
    ah = math.radians((hours % 12) * 30 + minutes * 0.5)
    am = math.radians(minutes * 6)
    L(d, [(cx, cy), (cx + math.sin(ah) * r * 0.52, cy - math.cos(ah) * r * 0.52)], "#1E1B17", max(3, int(r * 0.07)))
    L(d, [(cx, cy), (cx + math.sin(am) * r * 0.78, cy - math.cos(am) * r * 0.78)], "#1E1B17", max(2, int(r * 0.045)))
    E(d, (cx - r * 0.07, cy - r * 0.07, cx + r * 0.07, cy + r * 0.07), rim, INK, max(1, int(r * 0.02)))


def draw_machine(img: Image.Image, cx, base_y, s=1.0, tilt=0.0, broken=False, highlight=False):
    """Full-size time machine: nickel frame, brass fittings, ivory saddle, crystal bar,
    two white levers, dials. Flat low-poly with ink outline."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lw = max(2, int(5 * s))
    brass, brass_d = "#C9A24E", "#8E6C2E"
    nickel, nickel_d = "#B9BEC4", "#7E858E"
    ivory = "#EFE4CB"
    # base rails
    P(d, [(cx - 180 * s, base_y - 26 * s), (cx + 190 * s, base_y - 26 * s), (cx + 220 * s, base_y + 18 * s), (cx - 210 * s, base_y + 18 * s)], nickel_d, INK, lw)
    P(d, [(cx - 180 * s, base_y - 26 * s), (cx + 190 * s, base_y - 26 * s), (cx + 186 * s, base_y - 6 * s), (cx - 176 * s, base_y - 6 * s)], nickel, INK, lw)
    # front pillar + rear pillar
    P(d, [(cx - 150 * s, base_y - 24 * s), (cx - 118 * s, base_y - 24 * s), (cx - 104 * s, base_y - 300 * s), (cx - 130 * s, base_y - 300 * s)], brass, INK, lw)
    P(d, [(cx + 120 * s, base_y - 24 * s), (cx + 152 * s, base_y - 24 * s), (cx + 138 * s, base_y - 330 * s), (cx + 110 * s, base_y - 330 * s)], brass_d, INK, lw)
    # curved nickel arch (top)
    d.arc([cx - 170 * s, base_y - 430 * s, cx + 190 * s, base_y - 250 * s], 190, 350, fill=INK, width=int(26 * s))
    d.arc([cx - 170 * s, base_y - 430 * s, cx + 190 * s, base_y - 250 * s], 190, 350, fill=nickel, width=int(16 * s))
    # crystal bar
    P(d, [(cx - 190 * s, base_y - 342 * s), (cx + 205 * s, base_y - 346 * s), (cx + 212 * s, base_y - 330 * s), (cx - 188 * s, base_y - 326 * s)], "#CFE6EE", INK, lw)
    P(d, [(cx - 160 * s, base_y - 340 * s), (cx + 120 * s, base_y - 342 * s), (cx + 120 * s, base_y - 335 * s), (cx - 160 * s, base_y - 334 * s)], "#FFFFFF", None, 0)
    # crystal glow
    glow(layer, cx + 10 * s, base_y - 335 * s, 160 * s, "#9FD8E8", 0.35 if highlight else 0.18)
    # seat post + saddle
    P(d, [(cx - 34 * s, base_y - 30 * s), (cx + 34 * s, base_y - 30 * s), (cx + 24 * s, base_y - 165 * s), (cx - 24 * s, base_y - 165 * s)], nickel_d, INK, lw)
    P(d, [(cx - 110 * s, base_y - 190 * s), (cx - 60 * s, base_y - 222 * s), (cx + 70 * s, base_y - 222 * s), (cx + 120 * s, base_y - 190 * s),
          (cx + 96 * s, base_y - 166 * s), (cx - 92 * s, base_y - 166 * s)], ivory, INK, lw)
    P(d, [(cx - 60 * s, base_y - 222 * s), (cx + 70 * s, base_y - 222 * s), (cx + 50 * s, base_y - 210 * s), (cx - 44 * s, base_y - 210 * s)], "#D6C6A4", None, 0)
    # armrests
    P(d, [(cx - 148 * s, base_y - 246 * s), (cx - 92 * s, base_y - 252 * s), (cx - 88 * s, base_y - 234 * s), (cx - 144 * s, base_y - 228 * s)], brass, INK, lw)
    P(d, [(cx + 96 * s, base_y - 252 * s), (cx + 152 * s, base_y - 246 * s), (cx + 148 * s, base_y - 228 * s), (cx + 92 * s, base_y - 234 * s)], brass_d, INK, lw)
    # levers (white handles) — front right side of saddle
    for i, (lx, tip) in enumerate([(cx + 150 * s, base_y - 330 * s), (cx + 190 * s, base_y - 315 * s)]):
        P(d, [(lx - 12 * s, base_y - 240 * s), (lx + 12 * s, base_y - 240 * s), (lx + 8 * s, tip), (lx - 8 * s, tip)], brass_d, INK, lw)
        E(d, (lx - 18 * s, tip - 34 * s, lx + 18 * s, tip + 2 * s), "#F6F1E6", INK, lw)
    # dials
    for i, dx in enumerate((-70, -28, 16)):
        E(d, (cx + (dx - 19) * s, base_y - 132 * s, cx + (dx + 19) * s, base_y - 94 * s), "#F2E8D2", INK, lw)
        L(d, [(cx + dx * s, base_y - 113 * s), (cx + (dx + 9) * s, base_y - 124 * s)], "#1E1B17", max(2, int(3 * s)))
    # wheel / gear housing
    E(d, (cx - 86 * s, base_y - 78 * s, cx + 86 * s, base_y + 24 * s), brass, INK, lw)
    E(d, (cx - 44 * s, base_y - 44 * s, cx + 44 * s, base_y + 2 * s), brass_d, INK, lw)
    if broken:
        L(d, [(cx - 90 * s, base_y - 96 * s), (cx - 10 * s, base_y - 60 * s), (cx + 40 * s, base_y - 88 * s), (cx + 110 * s, base_y - 42 * s)], "#E8E3D8", max(3, int(6 * s)))
        # white levers flung up
        L(d, [(cx + 150 * s, base_y - 240 * s), (cx + 230 * s, base_y - 370 * s)], "#F6F1E6", max(3, int(10 * s)))
    if tilt:
        layer = layer.rotate(tilt, center=(cx, base_y - 40 * s), resample=Image.BICUBIC)
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def draw_sphinx(img: Image.Image, cx, base_y, s=1.0, dusk=False, haze=0.0):
    """White winged sphinx on a bronze pedestal.  Face calm, weathered marble."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    marble, marble_d, marble_s = "#EFEAE0", "#C9C2B4", "#9F988B"
    bronze, bronze_d = "#8A6A3A", "#5E4626"
    lw = max(2, int(5 * s))
    # pedestal
    P(d, [(cx - 190 * s, base_y), (cx + 190 * s, base_y), (cx + 168 * s, base_y - 110 * s), (cx - 168 * s, base_y - 110 * s)], bronze_d, INK, lw)
    P(d, [(cx - 180 * s, base_y - 14 * s), (cx + 180 * s, base_y - 14 * s), (cx + 172 * s, base_y - 38 * s), (cx - 172 * s, base_y - 38 * s)], bronze, INK, lw)
    P(d, [(cx - 176 * s, base_y - 88 * s), (cx + 176 * s, base_y - 88 * s), (cx + 168 * s, base_y - 110 * s), (cx - 168 * s, base_y - 110 * s)], bronze, INK, lw)
    # frieze marks
    for i in range(-3, 4):
        R(d, (cx + i * 46 * s - 12 * s, base_y - 74 * s, cx + i * 46 * s + 12 * s, base_y - 54 * s), bronze, INK, max(1, int(2 * s)))
    ly = base_y - 110 * s  # top of pedestal
    # wings (behind body)
    for sgn in (-1, 1):
        P(d, [(cx + sgn * 80 * s, ly - 210 * s), (cx + sgn * 340 * s, ly - 380 * s), (cx + sgn * 430 * s, ly - 250 * s),
              (cx + sgn * 370 * s, ly - 90 * s), (cx + sgn * 250 * s, ly - 30 * s), (cx + sgn * 120 * s, ly - 90 * s)],
          marble_d if sgn > 0 else marble, INK, lw)
        for k in range(4):
            P(d, [(cx + sgn * (110 + k * 60) * s, ly - (190 + k * 18) * s), (cx + sgn * (300 + k * 32) * s, ly - (360 - k * 30) * s),
                  (cx + sgn * (350 + k * 22) * s, ly - (300 - k * 34) * s), (cx + sgn * (170 + k * 46) * s, ly - (130 - k * 12) * s)],
              marble if sgn > 0 else marble_d, marble_s, max(1, int(3 * s)))
    # lion body (couchant)
    P(d, [(cx - 270 * s, ly), (cx - 190 * s, ly - 70 * s), (cx - 40 * s, ly - 92 * s), (cx + 120 * s, ly - 76 * s),
          (cx + 250 * s, ly - 22 * s), (cx + 280 * s, ly), (cx + 250 * s, ly - 6 * s), (cx - 250 * s, ly)], marble, INK, lw)
    # front paws
    for px in (-230, -150, 160, 240):
        P(d, [(cx + px * s - 42 * s, ly - 22 * s), (cx + px * s + 42 * s, ly - 22 * s), (cx + px * s + 54 * s, ly), (cx + px * s - 50 * s, ly)], marble_d if px > 0 else marble, INK, lw)
    # chest + head (calm human face)
    hy = ly - 250 * s
    P(d, [(cx - 90 * s, ly - 84 * s), (cx - 120 * s, ly - 200 * s), (cx - 86 * s, ly - 300 * s), (cx + 80 * s, ly - 300 * s),
          (cx + 112 * s, ly - 190 * s), (cx + 86 * s, ly - 84 * s)], marble, INK, lw)
    # nemes headdress wings
    P(d, [(cx - 150 * s, hy - 100 * s), (cx - 196 * s, hy + 60 * s), (cx - 120 * s, hy + 130 * s), (cx - 80 * s, hy + 40 * s)], marble_d, INK, lw)
    P(d, [(cx + 150 * s, hy - 100 * s), (cx + 196 * s, hy + 60 * s), (cx + 120 * s, hy + 130 * s), (cx + 80 * s, hy + 40 * s)], marble_s, INK, lw)
    E(d, (cx - 96 * s, hy - 120 * s, cx + 96 * s, hy + 120 * s), marble, INK, lw)
    # face plane / calm features
    P(d, [(cx - 60 * s, hy - 70 * s), (cx - 30 * s, hy - 100 * s), (cx + 20 * s, hy - 96 * s), (cx + 54 * s, hy - 60 * s),
          (cx + 40 * s, hy + 40 * s), (cx, hy + 90 * s), (cx - 44 * s, hy + 36 * s)], "#F7F4EC", None, 0)
    for ex in (cx - 38 * s, cx + 38 * s):
        d.arc([ex - 24 * s, hy - 28 * s, ex + 24 * s, hy + 10 * s], 200, 340, fill=INK, width=max(2, int(5 * s)))
        E(d, (ex - 18 * s, hy - 16 * s, ex + 18 * s, hy - 2 * s), "#E8E4DA", None, 0)
    P(d, [(cx - 8 * s, hy - 10 * s), (cx + 12 * s, hy + 34 * s), (cx - 12 * s, hy + 36 * s)], marble_d, INK, max(2, int(3 * s)))
    d.arc([cx - 34 * s, hy + 40 * s, cx + 34 * s, hy + 74 * s], 15, 165, fill=INK, width=max(2, int(5 * s)))
    # weathering cracks
    L(d, [(cx + 60 * s, hy - 86 * s), (cx + 40 * s, hy - 50 * s), (cx + 58 * s, hy - 30 * s)], marble_s, max(1, int(3 * s)))
    L(d, [(cx - 120 * s, ly - 70 * s), (cx - 90 * s, ly - 96 * s)], marble_s, max(1, int(3 * s)))
    if dusk:
        arr = np.asarray(layer).astype(np.float32)
        arr[..., 0] *= 0.82; arr[..., 1] *= 0.74; arr[..., 2] *= 0.72
        layer = Image.fromarray(arr.astype(np.uint8), "RGBA")
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)
    return layer
