"""Episode 2 v2 (light editorial) background plates with Pillow.

Worlds are bright paper/lab backgrounds, 2160x3840 (2x of 1080x1920) so
ad_scene can slow push-in/pan without softness. NO baked headlines or labels
(text stays in project JSON for en/hi/bn localization); only permanent symbols
(electron '-', finish flag) are part of plates.

Run:
    python scripts/make_ep02_light.py            # all plates
    python scripts/make_ep02_light.py hook       # one plate by key
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("AMS_EP02_LIGHT_OUT", str(ROOT / "assets" / "images")))
K = 2  # oversample: logical 1080x1920 -> 2160x3840

# palette anchored to the attached Ep02 thumbnails
PAPER = (255, 246, 227)
PAPER_DEEP = (248, 231, 198)
INK = (18, 38, 74)
INK_SOFT = (70, 92, 128)
BLUE = (22, 119, 255)
BLUE_DEEP = (13, 76, 176)
BLUE_PALE = (170, 212, 255)
SKY = (234, 247, 255)
GOLD = (245, 179, 36)
GOLD_LIGHT = (255, 226, 138)
GOLD_DEEP = (198, 130, 12)
COPPER = (184, 112, 54)
COPPER_LIGHT = (232, 170, 110)
COPPER_DARK = (118, 66, 28)
WHITE = (255, 255, 255)
MINT = (22, 134, 93)
MINT_PALE = (237, 255, 244)
PEACH = (217, 92, 69)
PEACH_PALE = (255, 240, 231)
BUTTER = (255, 243, 206)
ICE = (247, 250, 255)
LINE_BLUE = (196, 214, 238)

FONT_BOLD = ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf")
FONT_REG = ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf")


def sc(value: float) -> float:
    return value * K


def rgb_alpha(color, alpha):
    return (color[0], color[1], color[2], max(0, min(255, int(alpha))))


def new_canvas(width: int = 1080, height: int = 1920, fill=PAPER) -> Image.Image:
    return Image.new("RGBA", (round(sc(width)), round(sc(height))), (*fill, 255))


def save(image: Image.Image, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    alpha_min = image.getextrema()[3][0] if image.mode == "RGBA" else 255
    out = image if alpha_min < 255 else image.convert("RGB")
    out.save(path, optimize=True)
    print("saved:", path.name, image.size)


def font(size: float, bold: bool = True) -> ImageFont.ImageFont:
    for path in (FONT_BOLD if bold else FONT_REG):
        try:
            return ImageFont.truetype(path, max(6, round(sc(size))))
        except OSError:
            continue
    return ImageFont.load_default(max(6, round(sc(size))))


def labelled(draw, x, y, value, size, fill, bold=True, anchor="mm"):
    draw.text((sc(x), sc(y)), value, font=font(size, bold), fill=fill, anchor=anchor)


def rrect(draw, x0, y0, x1, y1, radius, fill=None, outline=None, width=0):
    draw.rounded_rectangle(
        (sc(x0), sc(y0), sc(x1), sc(y1)), radius=sc(radius), fill=fill,
        outline=outline, width=max(1, round(sc(width))) if width else 0)


def ell(draw, cx, cy, rx, ry, fill=None, outline=None, width=0):
    draw.ellipse((sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)),
                 fill=fill, outline=outline,
                 width=max(1, round(sc(width))) if width else 0)


def line(draw, pts, fill, width, joint="curve"):
    draw.line([(sc(x), sc(y)) for x, y in pts], fill=fill,
              width=max(1, round(sc(width))), joint=joint)


def poly(draw, pts, fill):
    draw.polygon([(sc(x), sc(y)) for x, y in pts], fill=fill)


def arc(draw, cx, cy, rx, ry, start, end, fill, width):
    draw.arc((sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)),
             start=start, end=end, fill=fill, width=max(1, round(sc(width))))


def soft_layer(canvas: Image.Image, draw_fn, blur: float) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    # premultiplied blur avoids dark/grey fringes around bright glows
    prem = layer.convert("RGBa").filter(ImageFilter.GaussianBlur(sc(blur)))
    canvas.alpha_composite(prem.convert("RGBA"))


def paper_base(seed=7, top=PAPER, bottom=PAPER_DEEP, grid=True, border=True,
               grid_alpha=15, speck_dark=(150, 120, 80)):
    """Warm paper with soft top-light gradient, faint dot grid, speckles."""
    rng = random.Random(seed)
    w, h = round(sc(1080)), round(sc(1920))
    image = Image.new("RGBA", (w, h), (*top, 255))
    draw = ImageDraw.Draw(image)
    # gentler light-to-warm vertical wash
    for y in range(h):
        f = y / max(1, h - 1)
        f = f * f * 0.55
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(3))
        draw.line([(0, y), (w, y)], fill=(*color, 255))
    if grid:
        ink = rgb_alpha(INK, grid_alpha)
        for gx in range(45, 1080, 90):
            line(draw, [(gx, 0), (gx, 1920)], ink, 1.2)
        for gy in range(45, 1920, 90):
            line(draw, [(0, gy), (1080, gy)], ink, 1.2)
    # paper speckles / fibers
    for _ in range(2600):
        x = rng.uniform(0, 1080)
        y = rng.uniform(0, 1920)
        r = rng.uniform(0.6, 1.9)
        dark = rng.random() < 0.6
        color = rgb_alpha(speck_dark, rng.uniform(10, 26)) if dark \
            else rgb_alpha(WHITE, rng.uniform(20, 50))
        ell(draw, x, y, r, r, fill=color)
    if border:
        rrect(draw, 26, 26, 1054, 1894, 44, outline=rgb_alpha(INK, 34), width=2.4)
    return image


def shadow(canvas: Image.Image, draw_fn, blur=14, opacity=90):
    """Soft drop shadow underneath a shape drawn by draw_fn(draw)."""
    def _sh(draw):
        draw_fn(draw, rgb_alpha((60, 40, 10), opacity))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    _sh(ImageDraw.Draw(layer))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(sc(blur))))


# ------------------------------------------------------------------ pieces

def eli_electron(canvas: Image.Image, cx: float, cy: float, r: float = 104,
                 sweat=True, speed_lines=False):
    """Blue electron mascot 'Eli' with face, tiny legs and a '-' chest symbol."""
    # contact shadow
    shadow(canvas, lambda d, c: ell(d, cx + 16, cy + r + 8, r * 0.92, r * 0.22, fill=c),
           blur=10, opacity=80)
    d = ImageDraw.Draw(canvas)
    if speed_lines:
        for i, off in enumerate((-0.55, 0.0, 0.55)):
            y = cy + r * off
            line(d, [(cx - r * 2.15, y), (cx - r * 1.28, y)],
                 rgb_alpha(GOLD, 150), 12 - i * 2)
    # legs (little running feet behind/ahead)
    for dx, lift in ((-0.42, 0.0), (0.44, -10)):
        lx = cx + r * dx
        line(d, [(lx, cy + r * 0.78), (lx - 22 + dx * 16, cy + r * 1.18 + lift)],
             INK, 16)
        ell(d, lx - 30 + dx * 16, cy + r * 1.24 + lift, r * 0.24, r * 0.13, fill=INK)
    # arms
    line(d, [(cx - r * 0.86, cy + r * 0.10), (cx - r * 1.34, cy - r * 0.26)], BLUE_DEEP, 15)
    ell(d, cx - r * 1.40, cy - r * 0.30, r * 0.17, r * 0.17, fill=BLUE_PALE, outline=BLUE_DEEP, width=4)
    line(d, [(cx + r * 0.86, cy - r * 0.04), (cx + r * 1.26, cy - r * 0.40)], BLUE_DEEP, 15)
    ell(d, cx + r * 1.32, cy - r * 0.44, r * 0.17, r * 0.17, fill=BLUE_PALE, outline=BLUE_DEEP, width=4)
    # body
    ell(d, cx, cy, r, r, fill=BLUE_DEEP)
    ell(d, cx, cy, r * 0.94, r * 0.94, fill=BLUE)
    # glossy highlight
    ell(d, cx - r * 0.34, cy - r * 0.42, r * 0.34, r * 0.22, fill=rgb_alpha(WHITE, 95))
    ell(d, cx - r * 0.48, cy - r * 0.52, r * 0.12, r * 0.09, fill=rgb_alpha(WHITE, 190))
    # eyes
    for ex in (-0.36, 0.24):
        ell(d, cx + r * ex, cy - r * 0.16, r * 0.28, r * 0.31, fill=WHITE)
        ell(d, cx + r * (ex + 0.09), cy - r * 0.12, r * 0.13, r * 0.16, fill=INK)
        ell(d, cx + r * (ex + 0.05), cy - r * 0.19, r * 0.045, r * 0.05, fill=WHITE)
    # effort eyebrows
    line(d, [(cx - r * 0.58, cy - r * 0.56), (cx - r * 0.20, cy - r * 0.46)], INK, 9)
    line(d, [(cx + r * 0.44, cy - r * 0.50), (cx + r * 0.14, cy - r * 0.56)], INK, 9)
    # small strained smile
    arc(d, cx - r * 0.04, cy + r * 0.24, r * 0.17, r * 0.13, 20, 160, INK, 8)
    # '-' charge symbol on chest
    line(d, [(cx - r * 0.26, cy + r * 0.58), (cx + r * 0.22, cy + r * 0.58)], WHITE, 15)
    if sweat:
        sx, sy = cx + r * 0.86, cy - r * 0.86
        poly(d, [(sx, sy - 26), (sx - 16, sy + 6), (sx + 16, sy + 6)], rgb_alpha(BLUE_PALE, 255))
        ell(d, sx, sy + 12, 18, 20, fill=BLUE_PALE, outline=BLUE_DEEP, width=4)


def snail(canvas: Image.Image, cx: float, cy: float, r: float = 122):
    """Golden snail with spiral shell, eyestalks and happy face."""
    shadow(canvas, lambda d, c: ell(d, cx + 12, cy + r * 0.92, r * 1.62, r * 0.24, fill=c),
           blur=12, opacity=85)
    d = ImageDraw.Draw(canvas)
    # body (slug foot) in gold gradient-ish layers
    body = GOLD
    body_dark = GOLD_DEEP
    foot = [(cx - r * 1.72, cy + r * 0.80), (cx - r * 1.30, cy + r * 0.34),
            (cx - r * 0.50, cy + r * 0.26), (cx + r * 0.10, cy + r * 0.40),
            (cx + r * 0.52, cy + r * 0.14), (cx + r * 0.86, cy - r * 0.30),
            (cx + r * 1.18, cy - r * 0.38), (cx + r * 1.36, cy - r * 0.05),
            (cx + r * 1.28, cy + r * 0.48), (cx + r * 1.46, cy + r * 0.80)]
    # thicker foot base
    line(d, [(cx - r * 1.66, cy + r * 0.82), (cx + r * 1.44, cy + r * 0.82)],
         GOLD_DEEP, r * 0.34)
    line(d, [(cx - r * 1.62, cy + r * 0.78), (cx + r * 1.40, cy + r * 0.78)],
         GOLD, r * 0.24)
    # neck + head
    neck = [(cx + r * 0.34, cy + r * 0.56), (cx + r * 0.70, cy - r * 0.20),
            (cx + r * 0.82, cy - r * 0.62), (cx + r * 1.24, cy - r * 0.48),
            (cx + r * 1.30, cy + r * 0.06), (cx + r * 1.06, cy + r * 0.62),
            (cx + r * 0.50, cy + r * 0.74)]
    poly(d, neck, GOLD)
    ell(d, cx + r * 1.02, cy - r * 0.24, r * 0.44, r * 0.46, fill=GOLD)
    ell(d, cx + r * 1.00, cy - r * 0.29, r * 0.36, r * 0.35, fill=GOLD_LIGHT)
    # cheek
    ell(d, cx + r * 1.20, cy - r * 0.08, r * 0.12, r * 0.09, fill=rgb_alpha(PEACH, 130))
    # eyestalks
    for dx, tip in ((0.88, 0.92), (1.18, 0.98)):
        bx, by = cx + r * dx, cy - r * 0.50
        tx, ty = cx + r * (dx + 0.05), cy - r * tip
        line(d, [(bx, by), (tx, ty)], GOLD_DEEP, r * 0.11)
        ell(d, tx, ty, r * 0.17, r * 0.17, fill=WHITE, outline=INK, width=5)
        ell(d, tx + r * 0.05, ty + r * 0.01, r * 0.075, r * 0.085, fill=INK)
        ell(d, tx + r * 0.03, ty - r * 0.03, r * 0.028, r * 0.03, fill=WHITE)
    # smile
    arc(d, cx + r * 1.04, cy - r * 0.02, r * 0.20, r * 0.16, 20, 160, INK, 7)
    # shell: layered amber spiral sitting on the back
    sx, sy = cx - r * 0.34, cy - r * 0.16
    sr = r * 1.12
    ell(d, sx, sy + sr * 0.12, sr * 1.02, sr * 0.98, fill=rgb_alpha((120, 70, 20), 60))
    ell(d, sx, sy, sr, sr, fill=COPPER_DARK)
    ell(d, sx - sr * 0.035, sy - sr * 0.04, sr * 0.92, sr * 0.92, fill=PEACH)
    ell(d, sx - sr * 0.10, sy - sr * 0.12, sr * 0.72, sr * 0.72, fill=GOLD)
    ell(d, sx - sr * 0.14, sy - sr * 0.16, sr * 0.50, sr * 0.50, fill=GOLD_LIGHT)
    # spiral stroke
    pts = []
    for i in range(70):
        a = i * 0.30
        rad = sr * 0.80 * (1 - i / 76)
        pts.append((sx + math.cos(a) * rad, sy + math.sin(a) * rad * 0.94))
    line(d, pts, COPPER_DARK, 11)
    # shell gloss
    ell(d, sx - sr * 0.42, sy - sr * 0.50, sr * 0.20, sr * 0.10, fill=rgb_alpha(WHITE, 150))
    # speed arcs (snail zooming!)
    for i, off in enumerate((0.0, 0.36, 0.72)):
        y = cy - r * 0.15 + r * off
        line(d, [(cx - r * 2.30, y), (cx - r * 1.80, y)],
             rgb_alpha(COPPER, 170), 12 - i * 2)
    # dust puffs at foot
    for px, py, pr in ((-1.86, 0.92, 0.20), (-2.12, 0.80, 0.14), (-1.98, 1.02, 0.11)):
        ell(d, cx + r * px, cy + r * py, r * pr, r * pr * 0.8, fill=rgb_alpha(WHITE, 200))


def sparkle(draw, x, y, r, color, alpha=230):
    c = rgb_alpha(color, alpha)
    poly(draw, [(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                (x + r * 0.28, y + r * 0.28), (x, y + r),
                (x - r * 0.28, y + r * 0.28), (x - r, y),
                (x - r * 0.28, y - r * 0.28)], c)


def copper_track(canvas: Image.Image, pts, width=58):
    """Soft-shadowed copper wire path with warm highlight + rivets."""
    shadow(canvas, lambda d, c: line(d, pts, c, width + 10), blur=9, opacity=70)
    d = ImageDraw.Draw(canvas)
    line(d, pts, COPPER_DARK, width + 12)
    line(d, pts, COPPER, width)
    line(d, [(x, y - width * 0.16) for x, y in pts], COPPER_LIGHT, width * 0.34)
    # specular dashes along the wire
    for i in range(6, len(pts) - 6, 12):
        x, y = pts[i]
        line(d, [(x - 8, y - width * 0.20), (x + 8, y - width * 0.22)],
             rgb_alpha(WHITE, 150), 4)


def finish_flag(canvas: Image.Image, x: float, y: float, size: float = 96):
    d = ImageDraw.Draw(canvas)
    line(d, [(x, y - size * 1.4), (x, y + size * 1.2)], COPPER_DARK, 12)
    cols, rows = 4, 3
    cw, ch = size / cols, size * 0.78 / rows
    for r in range(rows):
        for c in range(cols):
            col = INK if (r + c) % 2 == 0 else WHITE
            rrect(d, x + c * cw, y - size * 1.32 + r * ch, x + (c + 1) * cw,
                  y - size * 1.32 + (r + 1) * ch, 2, fill=col,
                  outline=rgb_alpha(INK, 60), width=1)


# ------------------------------------------------------------------ plates

def plate_hook():
    """S1: Snail vs Electron race on a copper wire, cream paper world."""
    img = paper_base(seed=11, top=PAPER, bottom=PAPER_DEEP)
    d = ImageDraw.Draw(img)
    # warm halo behind the race zone
    soft_layer(img, lambda dd: ell(dd, 540, 1170, 470, 300,
                                   fill=rgb_alpha(GOLD_LIGHT, 110)), blur=60)
    d = ImageDraw.Draw(img)
    # sun-ray corner accent (subtle, editorial)
    for i, ang in enumerate((-16, -8, 0, 8, 16)):
        a = math.radians(ang)
        x0, y0 = 1050, 120
        line(d, [(x0, y0), (x0 - math.cos(a) * 170, y0 + abs(math.sin(a)) * 170 + 30)],
             rgb_alpha(GOLD, 80), 9)
    # wire track: gentle S-curve across frame (race lane)
    pts = []
    for i in range(0, 101):
        x = 40 + (1000 * i / 100)
        y = 1280 - 110 * (i / 100) - 28 * math.sin(i / 100 * math.pi * 2.1)
        pts.append((x, y))
    copper_track(img, pts, width=58)
    d = ImageDraw.Draw(img)
    # support posts under the wire
    for px in (190, 540, 890):
        yy = 1280 - 110 * ((px - 40) / 1000) - 28 * math.sin((px - 40) / 1000 * math.pi * 2.1)
        rrect(d, px - 13, yy + 20, px + 13, yy + 96, 10, fill=COPPER_DARK)
        rrect(d, px - 34, yy + 88, px + 34, yy + 112, 10, fill=COPPER)
    # speed streaks behind the snail (who is ahead on the right)
    for i in range(4):
        y = 1040 + i * 34
        line(d, [(390 + i * 26, y), (520 + i * 26, y)], rgb_alpha(GOLD, 95), 8)
    # characters: snail ahead/right, Eli struggling behind/left
    snail(img, 742, 1092, r=116)
    eli_electron(img, 356, 1178, r=94, sweat=True, speed_lines=True)
    # tiny dust under Eli
    for px, py, pr in ((250, 1296, 15), (224, 1282, 10), (236, 1308, 8)):
        ell(ImageDraw.Draw(img), px, py, pr, pr * 0.75, fill=rgb_alpha(WHITE, 200))
    finish_flag(img, 1010, 1010, size=78)
    # sparkles
    d = ImageDraw.Draw(img)
    for x, y, r, col in ((150, 1000, 20, GOLD), (930, 1240, 16, BLUE),
                         (88, 1410, 13, GOLD), (1000, 880, 14, GOLD),
                         (600, 940, 11, BLUE)):
        sparkle(d, x, y, r, col)
    # bottom paper strip texture wait zone for chips (subtle ground line)
    line(d, [(80, 1730), (1000, 1730)], rgb_alpha(INK, 28), 2.5)
    return img


# ------------------------------------------------------------ shared icons

def bulb_icon(canvas: Image.Image, cx: float, cy: float, r: float, lit: bool = True):
    if lit:
        soft_layer(canvas, lambda dd: ell(dd, cx, cy, r * 1.75, r * 1.75,
                                           fill=rgb_alpha(GOLD, 120)), blur=r * 0.55)
    d = ImageDraw.Draw(canvas)
    if lit:
        for k in range(11):
            ang = math.radians(-165 + k * 33)
            x0 = cx + math.cos(ang) * r * 1.28
            y0 = cy + math.sin(ang) * r * 1.28
            x1 = cx + math.cos(ang) * r * 1.64
            y1 = cy + math.sin(ang) * r * 1.64
            line(d, [(x0, y0), (x1, y1)], GOLD, max(5, r * 0.085))
    # screw base
    rrect(d, cx - r * 0.36, cy + r * 0.78, cx + r * 0.36, cy + r * 1.36,
          r * 0.10, fill=COPPER_DARK)
    rrect(d, cx - r * 0.32, cy + r * 0.80, cx + r * 0.32, cy + r * 1.32,
          r * 0.08, fill=COPPER)
    for k in range(3):
        yy = cy + r * (0.92 + k * 0.12)
        line(d, [(cx - r * 0.30, yy), (cx + r * 0.30, yy)], COPPER_DARK, 5)
    # glass
    if lit:
        glass, edge, inner = GOLD_LIGHT, GOLD_DEEP, (255, 249, 220)
    else:
        glass, edge, inner = (228, 243, 252), INK_SOFT, (250, 253, 255)
    ell(d, cx, cy, r, r, fill=edge)
    ell(d, cx, cy, r * 0.93, r * 0.93, fill=glass)
    ell(d, cx - r * 0.24, cy - r * 0.26, r * 0.55, r * 0.50,
        fill=rgb_alpha(inner, 170))
    arc(d, cx, cy, r * 0.72, r * 0.72, 200, 255, rgb_alpha(WHITE, 230),
        max(4, r * 0.075))
    # filament
    fcol = (255, 255, 255) if lit else (150, 168, 186)
    fw = max(5, r * 0.075)
    zig = [(cx - r * 0.32, cy + r * 0.40), (cx - r * 0.18, cy + r * 0.08),
           (cx - r * 0.04, cy + r * 0.40), (cx + r * 0.10, cy + r * 0.08),
           (cx + r * 0.24, cy + r * 0.40), (cx + r * 0.34, cy + r * 0.36)]
    line(d, zig, fcol, fw)
    if lit:
        soft_layer(canvas, lambda dd: line(dd, zig, rgb_alpha(WHITE, 210),
                                           fw + 3), blur=6)
    # neck
    rrect(d, cx - r * 0.36, cy + r * 0.64, cx + r * 0.36, cy + r * 0.94,
          r * 0.08, fill=COPPER)
    return canvas


def bulb_sprite():
    img = Image.new("RGBA", (round(sc(420)), round(sc(420))), (0, 0, 0, 0))
    bulb_icon(img, 210, 195, 112, lit=True)
    return img


def chip_icon(canvas: Image.Image, cx: float, cy: float, size: float = 220):
    soft_layer(canvas, lambda dd: ell(dd, cx, cy, size * 1.35, size * 1.35,
                                       fill=rgb_alpha(BLUE, 60)), blur=size * 0.34)
    d = ImageDraw.Draw(canvas)
    half = size / 2
    # pulse rings
    ell(d, cx, cy, size * 1.24, size * 1.24, outline=rgb_alpha(BLUE, 80), width=4)
    ell(d, cx, cy, size * 1.44, size * 1.44, outline=rgb_alpha(BLUE, 40), width=3)
    # gold pins on all four sides
    pin_len, pin_w = size * 0.21, size * 0.075
    for i in range(5):
        t = -0.36 + i * 0.18
        rrect(d, cx + half, cy + t * size - pin_w / 2, cx + half + pin_len,
              cy + t * size + pin_w / 2, pin_w * 0.4, fill=GOLD,
              outline=GOLD_DEEP, width=2.5)
        rrect(d, cx - half - pin_len, cy + t * size - pin_w / 2, cx - half,
              cy + t * size + pin_w / 2, pin_w * 0.4, fill=GOLD,
              outline=GOLD_DEEP, width=2.5)
        rrect(d, cx + t * size - pin_w / 2, cy - half - pin_len,
              cx + t * size + pin_w / 2, cy - half, pin_w * 0.4, fill=GOLD,
              outline=GOLD_DEEP, width=2.5)
        rrect(d, cx + t * size - pin_w / 2, cy + half,
              cx + t * size + pin_w / 2, cy + half + pin_len, pin_w * 0.4,
              fill=GOLD, outline=GOLD_DEEP, width=2.5)
    # package
    rrect(d, cx - half, cy - half, cx + half, cy + half, size * 0.14,
          fill=INK, outline=BLUE_DEEP, width=9)
    rrect(d, cx - half * 0.72, cy - half * 0.72, cx + half * 0.72,
          cy + half * 0.72, size * 0.09, fill=(24, 54, 104),
          outline=rgb_alpha(GOLD, 190), width=4)
    # traces from die to package edge
    for k in range(-1, 2):
        off = k * half * 0.40
        line(d, [(cx + off, cy - half * 0.22), (cx + off, cy - half * 0.68)],
             BLUE_PALE, 7)
        line(d, [(cx + off, cy + half * 0.22), (cx + off, cy + half * 0.68)],
             BLUE_PALE, 7)
        line(d, [(cx - half * 0.22, cy + off), (cx - half * 0.68, cy + off)],
             BLUE_PALE, 7)
        line(d, [(cx + half * 0.22, cy + off), (cx + half * 0.68, cy + off)],
             BLUE_PALE, 7)
        ell(d, cx + off, cy - half * 0.68, 7, 7, fill=GOLD if k else BLUE_PALE)
        ell(d, cx + off, cy + half * 0.68, 7, 7, fill=GOLD if k else BLUE_PALE)
        ell(d, cx - half * 0.68, cy + off, 7, 7, fill=GOLD if k else BLUE_PALE)
        ell(d, cx + half * 0.68, cy + off, 7, 7, fill=GOLD if k else BLUE_PALE)
    # die
    s = size * 0.21
    rrect(d, cx - s, cy - s, cx + s, cy + s, size * 0.05, fill=GOLD,
          outline=GOLD_DEEP, width=5)
    rrect(d, cx - s * 0.62, cy - s * 0.62, cx + s * 0.62, cy + s * 0.62,
          size * 0.03, fill=GOLD_LIGHT)
    ell(d, cx - s * 0.30, cy - s * 0.34, s * 0.26, s * 0.16,
        fill=rgb_alpha(WHITE, 170))


def resistor_badge(canvas: Image.Image, cx: float, cy: float, r: float = 108):
    shadow(canvas, lambda dd, c: ell(dd, cx + 8, cy + 14, r * 0.98, r * 0.98,
                                     fill=c), blur=14, opacity=80)
    d = ImageDraw.Draw(canvas)
    ell(d, cx, cy, r, r, fill=WHITE, outline=rgb_alpha(INK, 50), width=4)
    # leads
    line(d, [(cx - r * 0.72, cy), (cx - r * 0.34, cy)], COPPER_DARK, 9)
    line(d, [(cx + r * 0.34, cy), (cx + r * 0.72, cy)], COPPER_DARK, 9)
    # body
    rrect(d, cx - r * 0.46, cy - r * 0.22, cx + r * 0.46, cy + r * 0.22,
          r * 0.12, fill=COPPER_LIGHT, outline=COPPER_DARK, width=6)
    bands = (INK, PEACH, GOLD, BLUE)
    for i, col in enumerate(bands):
        bx = cx - r * 0.30 + i * r * 0.18
        line(d, [(bx, cy - r * 0.19), (bx, cy + r * 0.19)], col, r * 0.085)


# ------------------------------------------------------------- more plates

def plate_current():
    """S2: Copper wire macro cutaway + bulb (pale cyan lab world)."""
    img = paper_base(seed=21, top=(234, 247, 255), bottom=(212, 236, 252),
                     speck_dark=(110, 150, 190), grid_alpha=12)
    soft_layer(img, lambda dd: ell(dd, 540, 560, 430, 320,
                                   fill=rgb_alpha(WHITE, 130)), blur=70)
    d = ImageDraw.Draw(img)
    ell(d, 882, 900, 360, 360, outline=rgb_alpha(BLUE, 30), width=3)
    ell(d, 882, 900, 470, 470, outline=rgb_alpha(BLUE, 18), width=2.5)
    # sweeping cable
    pts = []
    for i in range(0, 81):
        u = i / 80
        x = -40 + 880 * u
        y = 1240 - 36 * u - 26 * math.sin(u * math.pi * 1.4)
        pts.append((x, y))
    copper_track(img, pts, width=74)
    # cutaway window where slow drifting electrons are animated
    wx0, wx1, wy = 110, 760, 1128
    shadow(img, lambda dd, c: rrect(dd, wx0, wy, wx1, wy + 112, 56, fill=c),
           blur=9, opacity=90)
    d = ImageDraw.Draw(img)
    rrect(d, wx0, wy, wx1, wy + 112, 56, fill=(255, 240, 214),
          outline=COPPER_DARK, width=9)
    rrect(d, wx0 + 12, wy + 12, wx1 - 12, wy + 100, 44, fill=(255, 249, 235))
    line(d, [(wx0 + 70, wy + 56), (wx1 - 70, wy + 56)], rgb_alpha(COPPER, 80), 4)
    for ex in (wx0, wx1):
        rrect(d, ex - 14, wy - 10, ex + 14, wy + 122, 13, fill=COPPER,
              outline=COPPER_DARK, width=5)
    # stem to bulb socket
    rrect(d, 864, 1010, 900, 1180, 12, fill=COPPER, outline=COPPER_DARK, width=5)
    bulb_icon(img, 882, 890, 112, lit=False)
    d = ImageDraw.Draw(img)
    for x, y, r, col in ((250, 860, 20, BLUE), (690, 840, 14, BLUE),
                         (980, 1330, 16, GOLD), (90, 1010, 12, GOLD),
                         (1010, 720, 12, BLUE)):
        sparkle(d, x, y, r, col)
    return img


def _panel_bg(top, bottom, grid_col):
    w, h = round(sc(1080)), round(sc(1700))
    image = Image.new("RGBA", (w, h), (*top, 255))
    draw = ImageDraw.Draw(image)
    for y in range(h):
        f = y / max(1, h - 1)
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(3))
        draw.line([(0, y), (w, y)], fill=(*color, 255))
    for gx in range(60, 1080, 90):
        line(draw, [(gx, 0), (gx, 1700)], grid_col, 1.3)
    for gy in range(60, 1700, 90):
        line(draw, [(0, gy), (1080, gy)], grid_col, 1.3)
    rrect(draw, 30, 30, 1050, 1670, 44, outline=rgb_alpha(INK, 30), width=2.2)
    return image


def plate_direction(kind: str):
    """S3: electron flow (- to +) vs conventional current (+ to -) panels."""
    left = kind == "left"
    top = (255, 255, 255) if left else (238, 247, 255)
    bottom = (241, 249, 255) if left else (219, 239, 255)
    img = _panel_bg(top, bottom, rgb_alpha(BLUE if left else INK, 16))
    soft_layer(img, lambda dd: ell(dd, 540, 870, 390, 250,
                                   fill=rgb_alpha(BLUE if left else GOLD, 36)),
               blur=60)
    d = ImageDraw.Draw(img)
    y = 880
    # lane baseline
    line(d, [(150, y + 140), (930, y + 140)], rgb_alpha(INK, 22), 3)
    edge = BLUE if left else PEACH
    x0, x1 = 262, 762
    line(d, [(x0, y), (x1, y)], edge, 34)
    poly(d, [(x1 + 98, y), (x1 - 22, y - 76), (x1 - 22, y + 76)], edge)
    # nodes: left panel '-' -> '+', right panel '+' -> '-'
    nodeL = (BLUE, WHITE, "-") if left else (GOLD, INK, "+")
    nodeR = (GOLD, INK, "+") if left else (BLUE, WHITE, "-")
    for nx, (col, txtcol, sym) in ((168, nodeL), (912, nodeR)):
        shadow(img, lambda dd, c: ell(dd, nx + 6, y + 12, 112, 112, fill=c),
               blur=12, opacity=70)
        d = ImageDraw.Draw(img)
        ell(d, nx, y, 112, 112, fill=col, outline=rgb_alpha(INK, 60), width=4)
        labelled(d, nx, y - 8, sym, 142, txtcol, bold=True)
    if left:
        # little electron characters riding the lane (- to +)
        for i, ex in enumerate((420, 545, 670)):
            for dy in (-18, 0, 18):
                line(d, [(ex - 82, y + dy), (ex - 58, y + dy)],
                     rgb_alpha(edge, 120), 7)
            ell(d, ex, y, 50, 50, fill=BLUE, outline=BLUE_DEEP, width=5)
            ell(d, ex - 15, y - 17, 14, 9, fill=rgb_alpha(WHITE, 140))
            for dx in (-15, 13):
                ell(d, ex + dx, y - 10, 10, 11, fill=WHITE)
                ell(d, ex + dx + 3, y - 9, 5, 6, fill=INK)
            line(d, [(ex - 21, y + 16), (ex + 21, y + 16)], WHITE, 9)
    else:
        # conventional current pulses (+ to -), no electron mascots here
        for i, ex in enumerate((420, 545, 670)):
            for dy in (-16, 0, 16):
                line(d, [(ex - 66, y + dy), (ex - 46, y + dy)],
                     rgb_alpha(edge, 130), 6)
            ell(d, ex, y, 36, 36, fill=GOLD_LIGHT, outline=GOLD_DEEP, width=5)
            labelled(d, ex, y - 3, "+", 48, GOLD_DEEP, bold=True)
            ell(d, ex - 10, y - 11, 9, 6, fill=rgb_alpha(WHITE, 180))
    # tiny accents
    d = ImageDraw.Draw(img)
    for x, y2, r, col in ((320, 560, 16, GOLD if left else BLUE),
                          (800, 520, 13, BLUE if left else GOLD),
                          (540, 1140, 14, GOLD), (250, 1120, 11, edge),
                          (860, 1100, 11, edge)):
        sparkle(d, x, y2, r, col)
    # top hint shapes: small paper tags (no text)
    rrect(d, 180, 190, 470, 310, 28, fill=rgb_alpha(WHITE, 200),
          outline=rgb_alpha(INK, 40), width=3)
    rrect(d, 610, 190, 900, 310, 28, fill=rgb_alpha(WHITE, 200),
          outline=rgb_alpha(INK, 40), width=3)
    ell(d, 248, 250, 26, 26, fill=BLUE if left else GOLD,
        outline=rgb_alpha(INK, 60), width=3)
    ell(d, 678, 250, 26, 26, fill=GOLD if left else BLUE,
        outline=rgb_alpha(INK, 60), width=3)
    for k, lx in enumerate((330, 370, 410)):
        line(d, [(lx, 236), (lx, 264)], rgb_alpha(INK, 50), 8)
    for k, lx in enumerate((760, 800, 840)):
        line(d, [(lx, 236), (lx, 264)], rgb_alpha(INK, 50), 8)
    return img


def plate_voltage():
    """S4: butter lab bench with gauge and three batteries."""
    img = paper_base(seed=33, top=(255, 243, 206), bottom=(250, 227, 164),
                     speck_dark=(190, 150, 80), grid=False)
    d = ImageDraw.Draw(img)
    # bench mat
    shadow(img, lambda dd, c: rrect(dd, 54, 796, 1026, 1770, 54, fill=c),
           blur=18, opacity=55)
    d = ImageDraw.Draw(img)
    rrect(d, 60, 786, 1020, 1756, 52, fill=(255, 250, 232, 235),
          outline=rgb_alpha(GOLD_DEEP, 110), width=4)
    # gauge
    gx, gy, gr = 540, 930, 150
    shadow(img, lambda dd, c: ell(dd, gx + 8, gy + 14, gr + 14, gr + 14, fill=c),
           blur=14, opacity=80)
    d = ImageDraw.Draw(img)
    ell(d, gx, gy, gr, gr, fill=INK)
    ell(d, gx, gy, gr - 16, gr - 16, fill=WHITE)
    for k in range(11):
        a = math.radians(180 + k * 18)
        r0 = gr - 38 if k % 5 else gr - 52
        line(d, [(gx + math.cos(a) * r0, gy + math.sin(a) * r0),
                 (gx + math.cos(a) * (gr - 66), gy + math.sin(a) * (gr - 66))],
             INK, 7 if k % 5 else 10)
    # needle
    ang = math.radians(180 + 7 * 18)
    line(d, [(gx, gy), (gx + math.cos(ang) * (gr - 78), gy + math.sin(ang) * (gr - 78))],
         PEACH, 12)
    ell(d, gx, gy, 22, 22, fill=GOLD, outline=INK, width=5)
    # AA cell
    cx, bottom, w, h = 224, 1440, 156, 330
    topy = bottom - h
    shadow(img, lambda dd, c: ell(dd, cx + 10, bottom + 18, w * 0.62, 24, fill=c),
           blur=12, opacity=80)
    d = ImageDraw.Draw(img)
    rrect(d, cx - 38, topy - 34, cx + 38, topy + 16, 14, fill=COPPER,
          outline=COPPER_DARK, width=5)
    rrect(d, cx - w / 2, topy, cx + w / 2, bottom, 34, fill=GOLD_DEEP)
    rrect(d, cx - w / 2 + 6, topy + 6, cx + w / 2 - 6, bottom - 6, 30, fill=GOLD)
    rrect(d, cx - w / 2 + 20, topy + 22, cx - w / 2 + 46, bottom - 26, 13,
          fill=rgb_alpha(WHITE, 110))
    rrect(d, cx - w / 2 + 6, topy + h * 0.30, cx + w / 2 - 6, topy + h * 0.40,
          4, fill=rgb_alpha(WHITE, 150))
    rrect(d, cx - w / 2 + 6, bottom - 54, cx + w / 2 - 6, bottom - 6, 28,
          fill=COPPER_DARK)
    # 9V battery
    cx, bottom, w, h = 524, 1440, 214, 258
    topy = bottom - h
    shadow(img, lambda dd, c: ell(dd, cx + 10, bottom + 18, w * 0.56, 24, fill=c),
           blur=12, opacity=80)
    d = ImageDraw.Draw(img)
    for tx, tr, col in ((cx - 62, 26, GOLD), (cx + 46, 20, COPPER_LIGHT)):
        ell(d, tx, topy - 14, tr, tr, fill=col, outline=INK, width=5)
    rrect(d, cx - w / 2, topy, cx + w / 2, bottom, 30, fill=INK,
          outline=BLUE_DEEP, width=6)
    rrect(d, cx - w / 2 + 8, topy + 8, cx + w / 2 - 8, topy + 74, 24, fill=GOLD)
    rrect(d, cx - w / 2 + 26, topy + 108, cx + w / 2 - 26, topy + 168, 14,
          fill=rgb_alpha(WHITE, 36), outline=rgb_alpha(WHITE, 110), width=3)
    rrect(d, cx - w / 2 + 26, topy + 190, cx + w / 2 - 26, topy + 204, 7,
          fill=BLUE_PALE)
    # 12V car battery
    cx, bottom, w, h = 828, 1452, 292, 306
    topy = bottom - h
    shadow(img, lambda dd, c: ell(dd, cx + 10, bottom + 18, w * 0.56, 28, fill=c),
           blur=14, opacity=85)
    d = ImageDraw.Draw(img)
    for tx, tr, col in ((cx - 82, 32, PEACH), (cx + 82, 30, GOLD)):
        rrect(d, tx - tr, topy - 46, tx + tr, topy + 8, 10, fill=col,
              outline=INK, width=5)
    rrect(d, cx - w / 2, topy, cx + w / 2, bottom, 34, fill=INK,
          outline=BLUE_DEEP, width=7)
    rrect(d, cx - w / 2 + 18, topy + 26, cx + w / 2 - 18, topy + 86, 14,
          fill=GOLD)
    for k in range(4):
        bx = cx - w / 2 + 42 + k * 56
        rrect(d, bx, topy + 118, bx + 30, bottom - 30, 10,
              fill=rgb_alpha(WHITE, 30))
    rrect(d, cx - w / 2 + 18, bottom - 62, cx + w / 2 - 18, bottom - 14, 16,
          fill=rgb_alpha(BLUE, 210))
    # energy bolts + sparkles
    d = ImageDraw.Draw(img)
    for bx, by, s in ((366, 1010, 1.0), (678, 1030, 0.85), (950, 1300, 0.7)):
        poly(d, [(bx, by - 44 * s), (bx - 26 * s, by + 6 * s), (bx - 4 * s, by + 6 * s),
                 (bx - 16 * s, by + 48 * s), (bx + 28 * s, by - 8 * s),
                 (bx + 4 * s, by - 8 * s)], GOLD)
    for x, y, r, col in ((112, 900, 16, GOLD), (966, 700, 13, GOLD),
                         (116, 1560, 12, PEACH), (950, 1660, 15, BLUE)):
        sparkle(d, x, y, r, col)
    return img


def plate_circuit(lit: bool):
    """S5: top-down mint circuit loop; switch open or closed, bulb on/off."""
    img = paper_base(seed=45, top=(237, 255, 244) if lit else (240, 252, 247),
                     bottom=(219, 246, 230), speck_dark=(105, 170, 140),
                     grid_alpha=12)
    x0, x1, y0, y1 = 170, 910, 752, 1502
    rad = 172
    def loop(draw, fill, width):
        draw.rounded_rectangle((sc(x0), sc(y0), sc(x1), sc(y1)),
                               radius=sc(rad), outline=fill,
                               width=max(1, round(sc(width))))
    def loop_shadow(draw, col):
        loop(draw, col, 66)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    loop_shadow(ImageDraw.Draw(sh), rgb_alpha((60, 40, 10), 70))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sc(10))))
    d = ImageDraw.Draw(img)
    loop(d, COPPER_DARK, 58)
    loop(d, COPPER, 44)
    loop(d, COPPER_LIGHT, 12)
    # bulb on top wire
    bulb_icon(img, 540, 678, 98, lit=lit)
    d = ImageDraw.Draw(img)
    # battery on bottom wire
    bx, by = 540, y1
    shadow(img, lambda dd, c: rrect(dd, bx - 118 + 8, by - 56 + 12, bx + 118 + 8,
                                    by + 62 + 12, 26, fill=c), blur=10, opacity=70)
    d = ImageDraw.Draw(img)
    rrect(d, bx - 128, by - 54, bx - 88, by + 54, 16, fill=INK)
    rrect(d, bx + 88, by - 54, bx + 128, by + 54, 16, fill=PEACH)
    rrect(d, bx - 100, by - 64, bx + 100, by + 64, 28, fill=WHITE,
          outline=INK, width=8)
    labelled(d, bx - 56, by - 2, "-", 78, INK, bold=True)
    labelled(d, bx + 56, by - 2, "+", 78, PEACH, bold=True)
    # switch on the right vertical wire
    sx, sy = x1, 1130
    d = ImageDraw.Draw(img)
    ell(d, sx, sy, 118, 152, fill=(230, 250, 239, 255))
    for cy_ in (sy - 74, sy + 74):
        ell(d, sx, cy_, 22, 22, fill=GOLD, outline=GOLD_DEEP, width=5)
    if lit:
        line(d, [(sx, sy + 74), (sx, sy - 74)], INK, 22)
        line(d, [(sx - 3, sy + 66), (sx - 3, sy - 66)], COPPER, 8)
    else:
        line(d, [(sx, sy + 74), (sx + 72, sy - 44)], INK, 22)
        line(d, [(sx + 2, sy + 66), (sx + 66, sy - 36)], COPPER, 8)
    # little energy marks
    d = ImageDraw.Draw(img)
    if lit:
        for x, y, r in ((300, 640, 16), (790, 620, 12), (900, 1440, 13),
                        (160, 1400, 11)):
            sparkle(d, x, y, r, GOLD)
    for x, y, r, col in ((110, 880, 13, MINT), (980, 860, 11, BLUE),
                         (980, 1640, 12, GOLD), (100, 1640, 11, MINT)):
        sparkle(d, x, y, r, col)
    return img


def plate_resistance():
    """S6: road wide -> bottleneck with traffic jam + resistor badge."""
    img = paper_base(seed=57, top=(255, 240, 231), bottom=(255, 224, 206),
                     speck_dark=(200, 130, 100), grid_alpha=11)
    # road polygon (top narrow -> bottom wide)
    left_pts, right_pts, centers = [], [], []
    n = 48
    for i in range(n + 1):
        u = i / n
        y = 820 + 820 * u
        w = 180 + 660 * (max(0.0, (u - 0.34)) / 0.66) ** 1.28
        cx = 540 + 18 * math.sin(u * math.pi)
        left_pts.append((cx - w / 2, y))
        right_pts.append((cx + w / 2, y))
        centers.append((cx, y, w))
    road = left_pts + right_pts[::-1]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    poly(ImageDraw.Draw(sh), road, rgb_alpha((120, 70, 40), 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sc(10))))
    d = ImageDraw.Draw(img)
    poly(d, road, (250, 235, 222))
    line(d, left_pts, rgb_alpha(INK, 70), 6)
    line(d, right_pts, rgb_alpha(INK, 70), 6)
    # curbs
    line(d, left_pts, PEACH, 12)
    line(d, right_pts, PEACH, 12)
    # lane dashes down the middle
    for i in range(6, n - 2, 4):
        cx, y, w = centers[i]
        line(d, [(cx, y - 16), (cx, y + 18)], GOLD, 8)
    # traffic jam (dots with highlights)
    palette = (BLUE, GOLD, MINT, PEACH, INK_SOFT)
    rows = ((958, 1), (1004, 2), (1056, 2), (1114, 3), (1180, 4),
            (1252, 5), (1330, 6), (1412, 7))
    idx = 0
    for y, count in rows:
        # width at this y
        u = (y - 820) / 820
        w = 180 + 660 * (max(0.0, (u - 0.34)) / 0.66) ** 1.28
        cx = 540 + 18 * math.sin(u * math.pi)
        r = 16 + (y - 958) * 0.012
        span = w * 0.70
        for k in range(count):
            px = cx - span / 2 + (span * k / max(1, count - 1)) if count > 1 else cx
            py = y + (8 if k % 2 else -6)
            col = palette[idx % len(palette)]
            idx += 1
            ell(d, px + 3, py + 5, r + 2, r + 2, fill=rgb_alpha((120, 70, 40), 60))
            ell(d, px, py, r, r, fill=col, outline=rgb_alpha(WHITE, 180), width=3)
            ell(d, px - r * 0.32, py - r * 0.36, r * 0.34, r * 0.22,
                fill=rgb_alpha(WHITE, 140))
    # cones at bottleneck mouth
    for cx_, cy_ in ((404, 1024), (700, 1040)):
        poly(d, [(cx_, cy_ - 54), (cx_ - 30, cy_ + 22), (cx_ + 30, cy_ + 22)], PEACH)
        line(d, [(cx_ - 20, cy_ - 6), (cx_ + 20, cy_ - 6)], WHITE, 9)
        rrect(d, cx_ - 44, cy_ + 20, cx_ + 44, cy_ + 40, 8, fill=INK)
    # resistor badge floating upper-left
    resistor_badge(img, 220, 880, 104)
    d = ImageDraw.Draw(img)
    for x, y, r, col in ((930, 760, 14, GOLD), (120, 1080, 12, GOLD),
                         (960, 1600, 13, BLUE)):
        sparkle(d, x, y, r, col)
    return img


def plate_ohm():
    """S7: blue graph paper notebook with clean formula card."""
    img = paper_base(seed=71, top=(247, 250, 255), bottom=(237, 245, 255),
                     grid=False)
    d = ImageDraw.Draw(img)
    # graph paper grid
    for gx in range(0, 1081, 40):
        line(d, [(gx, 0), (gx, 1920)], rgb_alpha(LINE_BLUE, 120), 1.4)
    for gy in range(0, 1921, 40):
        line(d, [(0, gy), (1080, gy)], rgb_alpha(LINE_BLUE, 120), 1.4)
    for gx in range(0, 1081, 200):
        line(d, [(gx, 0), (gx, 1920)], rgb_alpha(BLUE, 90), 2.6)
    for gy in range(0, 1921, 200):
        line(d, [(0, gy), (1080, gy)], rgb_alpha(BLUE, 90), 2.6)
    # red notebook margin
    line(d, [(116, 0), (116, 1920)], rgb_alpha(PEACH, 120), 3.5)
    rrect(d, 26, 26, 1054, 1894, 44, outline=rgb_alpha(INK, 32), width=2.4)
    # formula card
    shadow(img, lambda dd, c: rrect(dd, 96, 770, 984, 1256, 52, fill=c),
           blur=20, opacity=65)
    d = ImageDraw.Draw(img)
    rrect(d, 100, 760, 980, 1240, 50, fill=(255, 255, 255, 238),
          outline=rgb_alpha(BLUE, 150), width=5)
    rrect(d, 122, 782, 958, 1218, 38, outline=rgb_alpha(BLUE, 60), width=2.5)
    # gold corner tab
    rrect(d, 150, 724, 372, 796, 26, fill=GOLD, outline=GOLD_DEEP, width=4)
    # ruler triangle top-right
    tx, ty = 990, 120
    poly(d, [(tx, ty), (tx - 150, ty), (tx, ty + 190)],
         rgb_alpha(BLUE_PALE, 0))
    line(d, [(tx, ty), (tx - 140, ty), (tx, ty + 178), (tx, ty)],
         rgb_alpha(BLUE, 180), 5)
    for k in range(1, 5):
        line(d, [(tx - k * 26, ty), (tx - k * 26, ty + 16)],
             rgb_alpha(BLUE, 160), 4)
    for k in range(1, 5):
        line(d, [(tx, ty + k * 32), (tx - 16, ty + k * 32)],
             rgb_alpha(BLUE, 160), 4)
    # little doodles
    d = ImageDraw.Draw(img)
    # lightning bolt bottom-left
    bx, by = 108, 1620
    poly(d, [(bx, by - 38), (bx - 24, by + 6), (bx - 4, by + 6),
             (bx - 14, by + 44), (bx + 24, by - 6), (bx + 4, by - 6)], GOLD)
    for x, y, r, col in ((974, 1450, 13, BLUE), (920, 1640, 11, GOLD),
                         (160, 1450, 12, PEACH)):
        sparkle(d, x, y, r, col)
    # tiny + - symbols in margin
    labelled(d, 72, 980, "+", 64, rgb_alpha(BLUE, 140), bold=True)
    labelled(d, 72, 1090, "-", 64, rgb_alpha(PEACH, 150), bold=True)
    return img


def plate_bulb_chip():
    """S8: split world - glowing bulb (cream) | microchip (cyan)."""
    img = paper_base(seed=83, top=PAPER, bottom=PAPER_DEEP, grid=False)
    d = ImageDraw.Draw(img)
    # right cyan half
    d.rectangle((sc(540), 0, sc(1080), sc(1920)), fill=(234, 247, 255, 255))
    # light grids on each half
    for gx in range(60, 540, 90):
        line(d, [(gx, 0), (gx, 1920)], rgb_alpha(INK, 12), 1.3)
    for gy in range(60, 1920, 90):
        line(d, [(0, gy), (540, gy)], rgb_alpha(INK, 12), 1.3)
    for gx in range(600, 1080, 90):
        line(d, [(gx, 0), (gx, 1920)], rgb_alpha(BLUE, 18), 1.3)
    for gy in range(60, 1920, 90):
        line(d, [(540, gy), (1080, gy)], rgb_alpha(BLUE, 18), 1.3)
    # soft glows
    soft_layer(img, lambda dd: ell(dd, 270, 1090, 300, 300,
                                   fill=rgb_alpha(GOLD, 80)), blur=64)
    soft_layer(img, lambda dd: ell(dd, 810, 1130, 300, 300,
                                   fill=rgb_alpha(BLUE, 70)), blur=64)
    d = ImageDraw.Draw(img)
    # divider
    for y in range(40, 1880, 54):
        line(d, [(540, y), (540, y + 28)], rgb_alpha(INK, 70), 4)
    rrect(d, 26, 26, 1054, 1894, 44, outline=rgb_alpha(INK, 32), width=2.4)
    # bulb left
    bulb_icon(img, 270, 1050, 156, lit=True)
    d = ImageDraw.Draw(img)
    # heat squiggles
    for k in range(3):
        bx = 108 + k * 30
        pts = []
        for i in range(14):
            yy = 1250 - i * 22
            pts.append((bx + 10 * math.sin(i * 0.9 + k), yy))
        line(d, pts, rgb_alpha(PEACH, 140), 7)
    # chip right
    chip_icon(img, 810, 1130, 216)
    d = ImageDraw.Draw(img)
    # tiny current pulses right
    for px, py, pr in ((980, 860, 12), (640, 880, 10), (960, 1450, 13),
                       (650, 1470, 10)):
        ell(d, px, py, pr, pr, fill=GOLD, outline=GOLD_DEEP, width=3)
    for x, y, r, col in ((486, 820, 12, GOLD), (594, 1420, 11, BLUE)):
        sparkle(d, x, y, r, col)
    return img


def plate_recap():
    """S9: cream pop-up poster with panel + CTA speech bubble + confetti."""
    img = paper_base(seed=91, top=(255, 246, 227), bottom=(251, 234, 200),
                     grid_alpha=10)
    # soft center panel for recap cards
    shadow(img, lambda dd, c: rrect(dd, 106, 646, 974, 1500, 54, fill=c),
           blur=20, opacity=55)
    d = ImageDraw.Draw(img)
    rrect(d, 110, 640, 970, 1484, 52, fill=(255, 255, 255, 150),
          outline=rgb_alpha(GOLD_DEEP, 130), width=4.5)
    # CTA speech bubble bottom
    shadow(img, lambda dd, c: rrect(dd, 136, 1528, 944, 1832, 66, fill=c),
           blur=16, opacity=60)
    d = ImageDraw.Draw(img)
    poly(d, [(740, 1814), (850, 1814), (880, 1888)], WHITE)
    rrect(d, 140, 1518, 940, 1820, 66, fill=WHITE, outline=INK, width=6)
    line(d, [(748, 1826), (862, 1880)], WHITE, 14)
    line(d, [(744, 1822), (880, 1886)], INK, 6)
    line(d, [(862, 1880), (866, 1820)], INK, 6)
    # bunting flags on both top corners
    for side in (0, 1):
        if side == 0:
            pts = [(26, 96), (330, 150)]
        else:
            pts = [(1054, 96), (750, 150)]
        line(d, pts, COPPER_DARK, 5)
        cols = (BLUE, GOLD, MINT, PEACH, BLUE, GOLD)
        for k in range(6):
            t = (k + 0.5) / 6
            fx = pts[0][0] + (pts[1][0] - pts[0][0]) * t
            fy = pts[0][1] + (pts[1][1] - pts[0][1]) * t
            poly(d, [(fx - 26, fy), (fx + 26, fy), (fx, fy + 58)], cols[k])
    # confetti (edges only, avoids text and cards)
    rng = random.Random(91)
    cols = (BLUE, GOLD, MINT, PEACH, COPPER_LIGHT)
    for _ in range(70):
        zone = rng.random()
        if zone < 0.35:
            x, y = rng.uniform(20, 1060), rng.uniform(20, 120)
        elif zone < 0.65:
            x = rng.choice((rng.uniform(10, 90), rng.uniform(990, 1070)))
            y = rng.uniform(150, 1860)
        elif zone < 0.85:
            x, y = rng.uniform(20, 1060), rng.uniform(1875, 1905)
        else:
            x, y = rng.uniform(120, 960), rng.uniform(160, 320)
        col = rng.choice(cols)
        kind = rng.random()
        if kind < 0.5:
            ell(d, x, y, rng.uniform(5, 11), rng.uniform(5, 11),
                fill=rgb_alpha(col, 200))
        elif kind < 0.8:
            rrect(d, x - 10, y - 5, x + 10, y + 5, 3, fill=rgb_alpha(col, 200))
        else:
            poly(d, [(x, y - 10), (x - 10, y + 8), (x + 10, y + 8)],
                 rgb_alpha(col, 190))
    return img


def card_sprite():
    """Blank opaque recap card (radius handled by ad_scene photo radius)."""
    img = Image.new("RGBA", (round(sc(840)), round(sc(220))), (255, 253, 247, 255))
    d = ImageDraw.Draw(img)
    rrect(d, 10, 10, 830, 210, 32, outline=rgb_alpha(GOLD_DEEP, 150), width=4)
    rrect(d, 24, 24, 816, 196, 24, outline=rgb_alpha(INK, 28), width=2)
    ell(d, 60, 110, 14, 14, fill=GOLD)
    ell(d, 780, 110, 14, 14, fill=rgb_alpha(BLUE, 150))
    return img


PLATES = {
    "hook": plate_hook,
    "card": card_sprite,
    "current": plate_current,
    "direction_left": lambda: plate_direction("left"),
    "direction_right": lambda: plate_direction("right"),
    "voltage": plate_voltage,
    "circuit_on": lambda: plate_circuit(True),
    "circuit_off": lambda: plate_circuit(False),
    "resistance": plate_resistance,
    "ohm": plate_ohm,
    "bulb_chip": plate_bulb_chip,
    "recap": plate_recap,
    "bulb_on": bulb_sprite,
}


def main(argv: list[str]) -> int:
    keys = argv or list(PLATES)
    for key in keys:
        if key not in PLATES:
            print("unknown plate:", key)
            return 2
        save(PLATES[key](), f"ep02_light_{key}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
