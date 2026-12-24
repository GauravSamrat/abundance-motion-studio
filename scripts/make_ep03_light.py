"""Episode 3 "SAND se AI" — light editorial plates + overlay sprites (Pillow).

Same paper/lab daylight world as Ep02 v2 (reuses scripts/make_ep02_light.py
primitives). 2x oversample: logical 1080x1920 -> 2160x3840 (lanes plate is
1620x1920 logical for the horizontal pan). NO baked headlines/labels — only
permanent symbols (P/N letters, +/-, 1/0, diode/LED/resistor shapes).

Outputs (assets/images/):
  ep03_light_hook.png, lanes.png, doping.png, diode.png, oneway.png, led.png,
  transistor.png, switches.png, notes.png
  ep03_light_pblock.png, nblock.png, junction.png, electron.png, hole.png,
  gate_closed.png, led_on.png, gate_press.png

Run:
  python scripts/make_ep03_light.py            # all
  python scripts/make_ep03_light.py hook diode # subset by key
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_ep02_light as ep2  # noqa: E402

OUT = Path(os.environ.get("AMS_EP03_LIGHT_OUT", str(ROOT / "assets" / "images")))
K = ep2.K
sc = ep2.sc
rgb_alpha = ep2.rgb_alpha
PAPER, PAPER_DEEP = ep2.PAPER, ep2.PAPER_DEEP
INK, INK_SOFT = ep2.INK, ep2.INK_SOFT
BLUE, BLUE_DEEP, BLUE_PALE = ep2.BLUE, ep2.BLUE_DEEP, ep2.BLUE_PALE
SKY, GOLD, GOLD_LIGHT, GOLD_DEEP = ep2.SKY, ep2.GOLD, ep2.GOLD_LIGHT, ep2.GOLD_DEEP
COPPER, COPPER_LIGHT, COPPER_DARK = ep2.COPPER, ep2.COPPER_LIGHT, ep2.COPPER_DARK
WHITE, MINT, MINT_PALE, PEACH, PEACH_PALE = ep2.WHITE, ep2.MINT, ep2.MINT_PALE, ep2.PEACH, ep2.PEACH_PALE
BUTTER, ICE = ep2.BUTTER, ep2.ICE
FONT_BOLD, FONT_REG = ep2.FONT_BOLD, ep2.FONT_REG

# Ep03 palette (brief): semiconductor brown, diode teal, transistor navy, current blue
BROWN = (138, 90, 43)
BROWN_PALE = (250, 240, 229)
TEAL = (0, 121, 107)
TEAL_PALE = (232, 251, 247)
RUBBER = (58, 64, 76)
RUBBER_PALE = (241, 243, 248)
SILICON = (116, 132, 156)
SILICON_PALE = (236, 242, 250)
N_PANEL = (234, 244, 255)
P_PANEL = (255, 239, 230)


def save(image: Image.Image, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    if image.mode == "RGBA":
        ext = image.getextrema()
        alpha_min = ext[3][0] if len(ext[0]) == 2 and isinstance(ext[0], tuple) else 255
        out = image if alpha_min < 255 else image.convert("RGB")
    else:
        out = image
    out.save(path, optimize=True)
    print("saved:", path.name, image.size, flush=True)


def bg(width=1080, height=1920, top=PAPER, bottom=PAPER_DEEP, seed=31, grid=True,
       grid_alpha=14, speck_dark=(150, 120, 80), border=True):
    """paper_base clone that supports arbitrary logical width (for lane pans)."""
    rng = random.Random(seed)
    w, h = round(sc(width)), round(sc(height))
    image = Image.new("RGBA", (w, h), (*top, 255))
    draw = ImageDraw.Draw(image)
    for y in range(h):
        f = y / max(1, h - 1)
        f = f * f * 0.55
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(3))
        draw.line([(0, y), (w, y)], fill=(*color, 255))
    if grid:
        ink = rgb_alpha(INK, grid_alpha)
        gx = 45
        while gx < width:
            ep2.line(draw, [(gx, 0), (gx, height)], ink, 1.2)
            gx += 90
        for gy in range(45, height, 90):
            ep2.line(draw, [(0, gy), (width, gy)], ink, 1.2)
    for _ in range(int(2600 * width / 1080)):
        x = rng.uniform(0, width)
        y = rng.uniform(0, height)
        r = rng.uniform(0.6, 1.9)
        dark = rng.random() < 0.6
        color = rgb_alpha(speck_dark, rng.uniform(10, 26)) if dark \
            else rgb_alpha(WHITE, rng.uniform(20, 50))
        ep2.ell(draw, x, y, r, r, fill=color)
    if border:
        ep2.rrect(draw, 26, 26, width - 26, height - 26, 44,
                  outline=rgb_alpha(INK, 34), width=2.4)
    return image


def soft_glow(canvas, cx, cy, rx, ry, color, alpha=90, blur=40):
    ep2.soft_layer(canvas, lambda dd: ep2.ell(dd, cx, cy, rx, ry,
                                              fill=rgb_alpha(color, alpha)), blur=blur)


# ------------------------------------------------------------------ pieces
def sand_pile(canvas, cx, base_y, half, height, seed=5, grains=420):
    soft_glow(canvas, cx + 14, base_y + 4, half * 0.95, 30, (90, 60, 20), 90, 16)
    d = ImageDraw.Draw(canvas)
    apex = (cx, base_y - height)
    left = (cx - half, base_y)
    right = (cx + half, base_y)
    ep2.poly(d, [left, (cx - half * 0.20, base_y - height * 0.72), apex,
                 (cx + half * 0.22, base_y - height * 0.74), right],
             GOLD)
    # lighter lit face + golden shadow face
    ep2.poly(d, [left, (cx - half * 0.20, base_y - height * 0.72), apex,
                 (cx - half * 0.04, base_y)], (255, 205, 92))
    ep2.poly(d, [apex, (cx + half * 0.22, base_y - height * 0.74), right,
                 (cx + half * 0.05, base_y)], rgb_alpha(GOLD_DEEP, 110))
    rng = random.Random(seed)
    for _ in range(grains):
        y = rng.uniform(base_y - height + 8, base_y - 4)
        half_at = (base_y - y) / height * half * 0.96
        x = cx + rng.uniform(-half_at, half_at)
        r = rng.uniform(1.6, 4.4)
        col = BROWN if rng.random() < 0.62 else (rng.choice([GOLD_DEEP, COPPER, (255, 236, 170)]))
        ep2.ell(d, x, y, r, r, fill=col)
    # fallen grains at the base
    for _ in range(34):
        x = cx + rng.uniform(-half * 1.12, half * 1.12)
        y = base_y + rng.uniform(-6, 14)
        ep2.ell(d, x, y, rng.uniform(1.6, 3.6), rng.uniform(1.6, 3.2),
                fill=BROWN if rng.random() < 0.7 else GOLD_DEEP)


def arrow(draw, pts, color, width, head=34):
    ep2.line(draw, pts, color, width, joint="curve")
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    ang = math.atan2(y1 - y0, x1 - x0)
    for s in (-1, 1):
        a = ang + math.pi + s * 0.50
        ep2.line(draw, [(x1, y1), (x1 + math.cos(a) * head * 1.55,
                                   y1 + math.sin(a) * head * 1.55)], color, width, joint="curve")


def bead(canvas, cx, cy, r, sign="-", color=BLUE, glow=True):
    if glow:
        soft_glow(canvas, cx, cy, r * 2.4, r * 2.4, color, 80, r * 0.9)
    d = ImageDraw.Draw(canvas)
    ep2.ell(d, cx, cy, r, r, fill=BLUE_DEEP if color == BLUE else GOLD_DEEP)
    ep2.ell(d, cx, cy, r * 0.93, r * 0.93, fill=color)
    ep2.ell(d, cx - r * 0.34, cy - r * 0.40, r * 0.30, r * 0.20, fill=rgb_alpha(WHITE, 110))
    if sign:
        ep2.line(d, [(cx - r * 0.44, cy + r * 0.04), (cx + r * 0.44, cy + r * 0.44 * 0)], WHITE, r * 0.26)
    ep2.ell(d, cx - r * 0.46, cy - r * 0.52, r * 0.10, r * 0.10, fill=rgb_alpha(WHITE, 200))


def tape(canvas, cx, cy, w=150, h=42, angle=0.0):
    d = ImageDraw.Draw(canvas)
    ep2.poly(d, [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2 - 4),
                 (cx + w / 2 + 4, cy + h / 2), (cx - w / 2 + 2, cy + h / 2 + 4)],
             rgb_alpha((250, 226, 150), 215))
    for i in range(4):
        lx = cx - w / 2 + 16 + i * (w - 30) / 3.2
        ep2.line(d, [(lx, cy - h / 2 + 5), (lx + 6, cy + h / 2 - 5)],
                 rgb_alpha(WHITE, 90), 2)


def sticky(canvas, x0, y0, x1, y1, fill, seed=1):
    d = ImageDraw.Draw(canvas)
    # shift shadow
    ep2.rrect(d, x0 + 8, y0 + 10, x1 + 10, y1 + 12, 12, fill=rgb_alpha((80, 60, 30), 46))
    ep2.rrect(d, x0, y0, x1, y1, 12, fill=fill, outline=rgb_alpha(INK, 40), width=2.4)
    # curled corner
    ep2.poly(d, [(x1 - 42, y1), (x1, y1 - 42), (x1 - 5, y1 - 5)],
             rgb_alpha((255, 255, 255), 170))
    ep2.line(d, [(x1 - 42, y1), (x1, y1 - 42)], rgb_alpha(INK, 60), 2.4)
    tape(canvas, (x0 + x1) / 2, y0 + 2, w=132, h=36)


# ------------------------------------------------------------------ plates
def plate_hook():
    canvas = bg(1080, 1920, PAPER, PAPER_DEEP, seed=31)
    # soft golden halo behind the transformation
    soft_glow(canvas, 700, 1080, 330, 330, BLUE, 55, 70)
    sand_pile(canvas, 285, 1545, 250, 300, seed=13)
    # grain stream flowing from the pile top toward the chip
    d = ImageDraw.Draw(canvas)
    rng = random.Random(23)
    for i in range(46):
        u = i / 45
        x = 350 + u * 250 + rng.uniform(-16, 16)
        y = 1280 - u * 190 + math.sin(u * math.pi) * 46 + rng.uniform(-10, 10)
        r = 3.0 + (1 - u) * 3.0
        ep2.ell(d, x, y, r, r, fill=BROWN if i % 3 else GOLD_DEEP)
    # golden hero arrow from sand to chip
    arrow(d, [(455, 1225), (548, 1070), (612, 1056)], GOLD_DEEP, 26, head=30)
    arrow(d, [(455, 1225), (548, 1070), (612, 1056)], GOLD, 16, head=24)
    # chip on the right
    ep2.chip_icon(canvas, 782, 1060, size=292)
    # Eli mascot cheering the transformation
    ep2.eli_electron(canvas, 238, 1120, r=96, sweat=False)
    d = ImageDraw.Draw(canvas)
    for (sx, sy, sr, col) in ((585, 770, 20, BLUE), (930, 760, 16, GOLD),
                              (570, 1330, 14, GOLD), (980, 1320, 18, BLUE),
                              (115, 860, 14, GOLD), (420, 1420, 12, BLUE)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=225)
    return canvas


def plate_lanes():
    W = 1620
    canvas = bg(W, 1920, (255, 248, 236), (244, 232, 208), seed=32, border=False)
    d = ImageDraw.Draw(canvas)
    ep2.rrect(d, 26, 26, W - 26, 1894, 44, outline=rgb_alpha(INK, 34), width=2.4)
    lane_x = [(70, 530), (570, 1030), (1070, 1530)]
    top, bottom = 800, 1810
    # --- lane 1: copper conductor
    x0, x1 = lane_x[0]
    cx = (x0 + x1) / 2
    soft_glow(canvas, cx, 1290, 190, 430, BLUE, 34, 60)
    ep2.rrect(d, x0, top, x1, bottom, 40, fill=rgb_alpha(WHITE, 190),
              outline=rgb_alpha(BLUE_DEEP, 90), width=4)
    ep2.rrect(d, cx - 52, top + 60, cx + 52, bottom - 60, 52, fill=COPPER_DARK)
    ep2.rrect(d, cx - 42, top + 60, cx + 42, bottom - 60, 42, fill=COPPER)
    ep2.rrect(d, cx - 24, top + 60, cx + 2, bottom - 60, 24, fill=COPPER_LIGHT)
    for i, gy in enumerate(range(top + 120, bottom - 90, 96)):
        bead(canvas, cx + (-22 if i % 2 else 24), gy, 19, "-", BLUE, glow=True)
    # energy motion strokes beside the copper bus
    d = ImageDraw.Draw(canvas)
    for i in range(5):
        gy = top + 130 + i * 150
        ep2.line(d, [(x0 + 46, gy), (x0 + 46, gy + 54)], rgb_alpha(BLUE, 120), 9)
        ep2.line(d, [(x1 - 46, gy + 30), (x1 - 46, gy + 84)], rgb_alpha(BLUE, 90), 9)
    # --- lane 2: rubber insulator
    x0, x1 = lane_x[1]
    cx = (x0 + x1) / 2
    ep2.rrect(d, x0, top, x1, bottom, 40, fill=rgb_alpha(WHITE, 190),
              outline=rgb_alpha(INK, 70), width=4)
    # wire from top into rubber slab
    ep2.rrect(d, cx - 44, top + 50, cx + 44, top + 240, 40, fill=COPPER_DARK)
    ep2.rrect(d, cx - 34, top + 50, cx + 34, top + 240, 34, fill=COPPER)
    ep2.rrect(d, cx - 50, top + 230, cx + 50, top + 275, 20, fill=RUBBER)
    # rubber slab
    ep2.rrect(d, x0 + 46, top + 285, x1 - 46, bottom - 230, 40, fill=RUBBER)
    ep2.rrect(d, x0 + 64, top + 303, x1 - 64, bottom - 248, 30, fill=(74, 82, 98))
    for k in range(7):
        yy = top + 330 + k * 82
        ep2.line(d, [(x0 + 92, yy + 26), (x1 - 92, yy - 8)], rgb_alpha(WHITE, 26), 9)
    # blocked electrons piling up above the slab
    d = ImageDraw.Draw(canvas)
    for i, (ox, oy) in enumerate(((-58, 300), (62, 296), (-18, 296), (96, 304))):
        pass
    # pale dashed wire below (no current)
    for k in range(6):
        y0 = bottom - 190 + k * 24
        ep2.line(d, [(cx, y0), (cx, y0 + 12)], rgb_alpha(INK, 70), 9)
    # stop marks
    for sx in (-1, 1):
        xa = cx + sx * 110
        ep2.line(d, [(xa - 26, bottom - 380 - 26), (xa + 26, bottom - 380 + 26)],
                 rgb_alpha(PEACH, 200), 16)
        ep2.line(d, [(xa - 26, bottom - 380 + 26), (xa + 26, bottom - 380 - 26)],
                 rgb_alpha(PEACH, 200), 16)
    # --- lane 3: silicon semiconductor
    x0, x1 = lane_x[2]
    cx = (x0 + x1) / 2
    soft_glow(canvas, cx, 1270, 190, 420, TEAL, 42, 60)
    ep2.rrect(d, x0, top, x1, bottom, 40, fill=rgb_alpha(WHITE, 190),
              outline=rgb_alpha(TEAL, 110), width=4)
    # silicon crystal slab
    ep2.rrect(d, x0 + 50, top + 110, x1 - 50, bottom - 260, 36, fill=SILICON,
              outline=(84, 98, 122), width=6)
    ep2.rrect(d, x0 + 66, top + 126, x1 - 66, top + 170, 22, fill=(160, 174, 196))
    # crystal lattice with two dopant sites
    inner_x0, inner_x1 = x0 + 100, x1 - 100
    inner_y0, inner_y1 = top + 230, bottom - 330
    cols, rows = 4, 6
    pts = []
    for r in range(rows):
        for c in range(cols):
            px = inner_x0 + c * (inner_x1 - inner_x0) / (cols - 1)
            py = inner_y0 + r * (inner_y1 - inner_y0) / (rows - 1)
            pts.append((px, py))
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if c < cols - 1:
                ep2.line(d, [pts[i], pts[i + 1]], rgb_alpha(INK, 70), 6)
            if r < rows - 1:
                ep2.line(d, [pts[i], pts[i + cols]], rgb_alpha(INK, 70), 6)
    for i, (px, py) in enumerate(pts):
        if i == 9:      # extra electron site (n-type)
            bead(canvas, px, py, 17, "-", BLUE, glow=True)
            continue
        if i == 14:     # hole site (p-type)
            ep2.ell(d, px, py, 19, 19, fill=P_PANEL, outline=PEACH, width=5)
            continue
        ep2.ell(d, px, py, 17, 17, fill=(226, 233, 244), outline=(84, 98, 122), width=4)
    # control knob / gate lever on the right edge of the slab
    ep2.rrect(d, x1 - 78, top + 150, x1 - 30, top + 150 + 150, 22, fill=GOLD,
              outline=GOLD_DEEP, width=4)
    ep2.ell(d, x1 - 54, top + 186, 12, 12, fill=INK)
    # sticky note (blank; text overlay in JSON) in the lower middle of the header area
    sticky(canvas, 800, 588, 1070, 732, (255, 232, 150))
    d = ImageDraw.Draw(canvas)
    for (sx, sy, sr, col) in ((210, 880, 14, BLUE), (1180, 900, 14, TEAL),
                              (1560, 920, 12, GOLD), (100, 1700, 12, GOLD)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def plate_doping():
    canvas = bg(1080, 1920, (240, 249, 255), (218, 236, 252), seed=33,
                grid_alpha=15, speck_dark=(90, 120, 160))
    d = ImageDraw.Draw(canvas)
    # two doped silicon cards
    ep2.rrect(d, 50, 790, 525, 1500, 44, fill=N_PANEL, outline=rgb_alpha(BLUE_DEEP, 110), width=5)
    ep2.rrect(d, 555, 790, 1030, 1500, 44, fill=P_PANEL, outline=rgb_alpha(PEACH, 120), width=5)
    cols, rows = 4, 5
    for x0, x1, accent, kind in ((50, 525, BLUE, "N"), (555, 1030, PEACH, "P")):
        cx = (x0 + x1) / 2
        pts = []
        for r in range(rows):
            for c in range(cols):
                px = cx + (c - (cols - 1) / 2) * 96
                py = 880 + r * 100
                pts.append((px, py))
        for r in range(rows):
            for c in range(cols):
                i = r * cols + c
                if c < cols - 1:
                    passes = not ((kind == "N" and i == 7 and c == 2) or
                                  (kind == "P" and i == 6 and c == 1))
                    if passes:
                        ep2.line(d, [pts[i], pts[i + 1]], rgb_alpha(INK, 55), 7)
                if r < rows - 1:
                    ep2.line(d, [pts[i], pts[i + cols]], rgb_alpha(INK, 55), 7)
        for px, py in pts:
            ep2.ell(d, px, py, 25, 25, fill=(224, 231, 242), outline=(96, 112, 140), width=5)
            ep2.ell(d, px, py, 9, 9, fill=(150, 164, 186))
        # dopant atom badge at the defect site
    # N: donor atom (extra electron lands over it via sprite); P: acceptor atom (hole sprite)
    soft_glow(canvas, 287, 1010, 120, 120, BLUE, 46, 34)
    soft_glow(canvas, 792, 1010, 120, 120, PEACH, 46, 34)
    d = ImageDraw.Draw(canvas)
    for (sx, sy, sr, col) in ((130, 880, 14, BLUE), (950, 880, 14, PEACH),
                              (130, 1700, 12, GOLD), (960, 1700, 13, BLUE)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def plate_diode():
    canvas = bg(1080, 1920, (255, 246, 227), (252, 236, 205), seed=35)
    d = ImageDraw.Draw(canvas)
    # breadboard white panel where opaque P/N sprites can sit seamlessly
    ep2.rrect(d, 36, 760, 1044, 1500, 44, fill=(255, 255, 255),
              outline=rgb_alpha(BLUE_DEEP, 90), width=5)
    for gy in range(820, 1480, 62):
        for gx in range(86, 1020, 62):
            ep2.ell(d, gx, gy, 3.2, 3.2, fill=rgb_alpha(INK, 40))
    # copper leads entering the panel from both sides
    ep2.line(d, [(10, 1130), (70, 1130)], COPPER_DARK, 46)
    ep2.line(d, [(10, 1120), (70, 1120)], COPPER, 26)
    ep2.line(d, [(1010, 1130), (1070, 1130)], COPPER_DARK, 46)
    ep2.line(d, [(1010, 1120), (1070, 1120)], COPPER, 26)
    ep2.ell(d, 62, 1130, 24, 24, fill=COPPER_LIGHT, outline=COPPER_DARK, width=4)
    ep2.ell(d, 1018, 1130, 24, 24, fill=COPPER_LIGHT, outline=COPPER_DARK, width=4)
    # permanent polarity marks on the board (anode left / cathode right)
    ep2.labelled(d, 86, 830, "+", 54, rgb_alpha(PEACH, 220))
    ep2.labelled(d, 994, 830, "−", 54, rgb_alpha(BLUE_DEEP, 220))
    for (sx, sy, sr, col) in ((150, 690, 14, GOLD), (930, 690, 16, BLUE),
                              (130, 1620, 13, GOLD), (960, 1620, 14, TEAL)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def diode_symbol(d, cx, cy, size, color, bar=True):
    """Diode schematic: triangle pointing right into a vertical bar."""
    h = size * 0.62
    ep2.poly(d, [(cx - size * 0.52, cy - h), (cx - size * 0.52, cy + h),
                 (cx + size * 0.34, cy)], color)
    ep2.rrect(d, cx + size * 0.36, cy - h * 1.08, cx + size * 0.50, cy + h * 1.08,
              6, fill=color)
    if bar:
        ep2.line(d, [(cx - size * 0.70, cy), (cx - size * 0.52, cy)], color, size * 0.12)
        ep2.line(d, [(cx + size * 0.50, cy), (cx + size * 0.70, cy)], color, size * 0.12)


def plate_oneway():
    canvas = bg(1080, 1920, (238, 252, 249), (214, 245, 238), seed=36,
                grid_alpha=14, speck_dark=(70, 120, 110))
    d = ImageDraw.Draw(canvas)
    soft_glow(canvas, 540, 1160, 420, 250, TEAL, 46, 70)
    # glass tube
    ep2.rrect(d, 60, 970, 1020, 1350, 190, fill=(238, 250, 255),
              outline=rgb_alpha(INK, 80), width=6)
    ep2.rrect(d, 96, 1002, 984, 1052, 26, fill=rgb_alpha(WHITE, 200))
    ep2.rrect(d, 96, 1002, 984, 1318, 158, outline=rgb_alpha(INK, 34), width=3)
    # end caps
    ep2.rrect(d, 36, 1050, 112, 1270, 30, fill=COPPER, outline=COPPER_DARK, width=5)
    ep2.rrect(d, 968, 1050, 1044, 1270, 30, fill=COPPER, outline=COPPER_DARK, width=5)
    # big diode symbol in the middle
    diode_symbol(d, 540, 1160, 240, TEAL)
    # small field lines around the junction
    for sx in (-1, 1):
        for k in range(3):
            x = 540 + sx * (150 + k * 46)
            ep2.line(d, [(x, 1060 - k * 8), (x, 1090 - k * 8)], rgb_alpha(TEAL, 110), 10)
            ep2.line(d, [(x, 1230 + k * 8), (x, 1260 + k * 8)], rgb_alpha(TEAL, 110), 10)
    # forward direction arrow hint below the tube
    arrow(d, [(360, 1470), (700, 1470)], rgb_alpha(BLUE, 190), 18, head=26)
    for (sx, sy, sr, col) in ((160, 880, 15, TEAL), (930, 880, 15, GOLD),
                              (150, 1560, 13, BLUE), (930, 1560, 13, GOLD)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def gate_closed_overlay():
    canvas = Image.new("RGBA", (round(sc(1080)), round(sc(1920))), (0, 0, 0, 0))
    # blocked glow around the junction
    soft_glow(canvas, 540, 1160, 330, 230, PEACH, 120, 60)
    d = ImageDraw.Draw(canvas)
    # barrier slab with hazard stripes
    ep2.rrect(d, 486, 1010, 594, 1310, 26, fill=INK, outline=PEACH, width=8)
    # clip stripes inside the slab
    stripe = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripe)
    for k in range(-4, 10):
        y = 1010 + k * 46
        ep2.poly(sd, [(500, y), (580, y + 46), (580, y + 70), (500, y + 24)],
                 rgb_alpha(GOLD, 235))
    mask = Image.new("L", canvas.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((sc(498), sc(1020), sc(582), sc(1300)),
                         radius=sc(18), fill=255)
    canvas.paste(stripe, (0, 0), Image.composite(stripe.getchannel("A"), Image.new("L", canvas.size, 0), mask))
    d = ImageDraw.Draw(canvas)
    ep2.rrect(d, 486, 1010, 594, 1310, 26, outline=rgb_alpha(WHITE, 120), width=4)
    # block badge on the right of the gate
    ep2.rrect(d, 740, 1040, 940, 1280, 40, fill=rgb_alpha(WHITE, 245),
              outline=PEACH, width=8)
    cx, cy, r = 840, 1160, 58
    ep2.ell(d, cx, cy, r, r, outline=PEACH, width=16)
    ep2.line(d, [(cx - 34, cy - 34), (cx + 34, cy + 34)], PEACH, 18)
    return canvas


def draw_led(canvas, cx, cy, r, lit=False, glow=True):
    if lit:
        soft_glow(canvas, cx, cy, r * 3.0, r * 3.0, (255, 200, 60), 150, r * 1.2)
        soft_glow(canvas, cx, cy, r * 1.7, r * 1.7, (255, 230, 140), 170, r * 0.6)
    d = ImageDraw.Draw(canvas)
    # legs
    ep2.line(d, [(cx - r * 0.42, cy + r * 0.80), (cx - r * 0.42, cy + r * 1.55)], (90, 100, 120), 15)
    ep2.line(d, [(cx + r * 0.42, cy + r * 0.80), (cx + r * 0.42, cy + r * 1.30)], (90, 100, 120), 15)
    # base rim
    ep2.rrect(d, cx - r * 1.20, cy + r * 0.62, cx + r * 1.20, cy + r * 0.92,
              r * 0.15, fill=(210, 220, 236), outline=(90, 104, 128), width=6)
    # dome
    dome_fill = (255, 206, 80) if lit else (206, 224, 244)
    edge = (198, 130, 12) if lit else (96, 112, 140)
    ep2.ell(d, cx, cy, r, r, fill=dome_fill, outline=edge, width=9)
    ep2.ell(d, cx, cy, r * 0.80, r * 0.80, fill=(255, 240, 170) if lit else (232, 242, 252),
            outline=rgb_alpha(edge, 110), width=5)
    # LED chip cup inside
    ep2.poly(d, [(cx - r * 0.34, cy + r * 0.24), (cx, cy - r * 0.30),
                 (cx + r * 0.34, cy + r * 0.24)], (255, 255, 255) if lit else (150, 170, 200))
    ep2.poly(d, [(cx - r * 0.22, cy + r * 0.16), (cx, cy - r * 0.16),
                 (cx + r * 0.22, cy + r * 0.16)], (255, 236, 150) if lit else (188, 204, 226))
    if lit:
        # rays
        for k in range(9):
            a = -math.pi * 0.92 + k * (math.pi * 0.84 / 8)
            x0 = cx + math.cos(a) * r * 1.32
            y0 = cy + math.sin(a) * r * 1.32
            x1 = cx + math.cos(a) * r * 1.86
            y1 = cy + math.sin(a) * r * 1.86
            ep2.line(d, [(x0, y0), (x1, y1)], rgb_alpha(GOLD, 230), 16)
    else:
        ep2.ell(d, cx - r * 0.36, cy - r * 0.44, r * 0.22, r * 0.15, fill=rgb_alpha(WHITE, 190))


def resistor(d, cx, cy, w=230, h=88):
    ep2.rrect(d, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, h * 0.42,
              fill=(244, 232, 208), outline=(150, 122, 86), width=5)
    for i, col in enumerate((BROWN, (30, 30, 30), PEACH, GOLD)):
        bx = cx - w / 2 + w * (0.22 + i * 0.18)
        ep2.rrect(d, bx - 9, cy - h / 2 + 5, bx + 9, cy + h / 2 - 5, 6, fill=col)
    ep2.line(d, [(cx - w / 2 - 40, cy), (cx - w / 2, cy)], (90, 100, 120), 18)
    ep2.line(d, [(cx + w / 2, cy), (cx + w / 2 + 40, cy)], (90, 100, 120), 18)


def battery(d, cx, cy, w=230, h=126):
    ep2.rrect(d, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, 26, fill=WHITE,
              outline=INK, width=7)
    ep2.rrect(d, cx - w / 2 + 14, cy - h / 2 + 14, cx + w / 2 - 14, cy + h / 2 - 14,
              16, outline=rgb_alpha(INK, 50), width=3)
    ep2.labelled(d, cx - w * 0.26, cy, "−", 62, BLUE_DEEP)
    ep2.labelled(d, cx + w * 0.24, cy, "+", 62, PEACH)
    # nub on the + side
    ep2.rrect(d, cx + w / 2, cy - 26, cx + w / 2 + 22, cy + 26, 8, fill=PEACH, outline=INK, width=4)


def circuit_loop_path(cx=540, cy=1180, half_w=320, half_h=320, rad=70):
    """Rounded-rect loop points, clockwise starting from bottom centre."""
    pts = []
    # bottom from centre-left to right corner
    pts += [(cx, cy + half_h), (cx - half_w + rad, cy + half_h)]
    # bottom-left corner up
    for k in range(1, 7):
        a = math.pi / 2 + k * (math.pi / 2) / 6
        pts.append((cx - half_w + rad + math.cos(a) * rad, cy + half_h - rad + math.sin(a) * rad))
    # left side up (end already at top-left corner start)
    pts += [(cx - half_w, cy - half_h + rad)]
    for k in range(1, 7):
        a = math.pi + k * (math.pi / 2) / 6
        pts.append((cx - half_w + rad + math.cos(a) * rad, cy - half_h + rad + math.sin(a) * rad))
    pts += [(cx + half_w - rad, cy - half_h)]
    for k in range(1, 7):
        a = -math.pi / 2 + k * (math.pi / 2) / 6
        pts.append((cx + half_w - rad + math.cos(a) * rad, cy - half_h + rad + math.sin(a) * rad))
    pts += [(cx + half_w, cy + half_h - rad)]
    for k in range(1, 7):
        a = k * (math.pi / 2) / 6
        pts.append((cx + half_w - rad + math.cos(a) * rad, cy + half_h - rad + math.sin(a) * rad))
    pts += [(cx + half_w - rad, cy + half_h), (cx, cy + half_h)]
    return [(round(x, 1), round(y, 1)) for x, y in pts]


def plate_led():
    canvas = bg(1080, 1920, (238, 252, 246), (220, 243, 232), seed=37,
                grid_alpha=14, speck_dark=(70, 115, 95))
    d = ImageDraw.Draw(canvas)
    soft_glow(canvas, 540, 1180, 420, 420, MINT, 40, 80)
    pts = circuit_loop_path()
    # outer copper loop
    ep2.line(d, pts + [pts[0]], COPPER_DARK, 56, joint="curve")
    ep2.line(d, pts + [pts[0]], COPPER, 36, joint="curve")
    ep2.line(d, pts + [pts[0]], COPPER_LIGHT, 12, joint="curve")
    d = ImageDraw.Draw(canvas)
    # small solder pads at corners
    for (px, py) in ((300, 860), (780, 860), (860, 1180)):
        ep2.ell(d, px, py, 16, 16, fill=GOLD_LIGHT, outline=GOLD_DEEP, width=4)
    # resistor on top wire (series resistor for the LED)
    resistor(d, 540, 860)
    # battery on bottom wire
    battery(d, 540, 1500)
    # LED (unlit base) on right side
    draw_led(canvas, 860, 1180, 88, lit=False)
    for (sx, sy, sr, col) in ((180, 760, 16, GOLD), (930, 800, 14, BLUE),
                              (160, 1440, 13, TEAL), (930, 1560, 14, GOLD)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=215)
    return canvas


def led_on_overlay():
    canvas = Image.new("RGBA", (round(sc(1080)), round(sc(1920))), (0, 0, 0, 0))
    draw_led(canvas, 860, 1180, 88, lit=True)
    return canvas


def plate_transistor():
    canvas = bg(1080, 1920, (238, 246, 255), (220, 236, 255), seed=39,
                grid_alpha=14, speck_dark=(90, 110, 150))
    d = ImageDraw.Draw(canvas)
    # package
    soft_glow(canvas, 540, 1090, 430, 430, BLUE_DEEP, 46, 70)
    ep2.rrect(d, 128, 680, 952, 1480, 56, fill=(22, 44, 82), outline=BLUE_DEEP, width=8)
    ep2.rrect(d, 154, 706, 926, 1454, 44, fill=(28, 54, 98),
              outline=rgb_alpha(BLUE_PALE, 60), width=3)
    # die metal-gate region
    ep2.rrect(d, 290, 960, 790, 1240, 30, fill=(40, 72, 124),
              outline=rgb_alpha(BLUE_PALE, 90), width=4)
    # source / drain gold pads
    for px in (246, 706):
        ep2.rrect(d, px, 1030, px + 128, 1210, 26, fill=GOLD, outline=GOLD_DEEP, width=6)
        ep2.rrect(d, px + 16, 1046, px + 112, 1082, 14, fill=GOLD_LIGHT)
    # channel: 3 gold lanes between source and drain
    for k in range(3):
        y = 1064 + k * 40
        ep2.rrect(d, 408, y, 672, y + 24, 12, fill=GOLD_LIGHT, outline=GOLD_DEEP, width=4)
    # gate electrode plate below the channel
    ep2.rrect(d, 408, 1196, 672, 1234, 14, fill=TEAL, outline=(0, 80, 70), width=4)
    # gate pad (bottom centre) + via
    ep2.line(d, [(540, 1234), (540, 1284)], TEAL, 26)
    ep2.rrect(d, 462, 1278, 618, 1424, 30, fill=TEAL, outline=(0, 80, 70), width=6)
    ep2.rrect(d, 480, 1296, 600, 1326, 12, fill=(88, 205, 188))
    # source/drain vias to package pins
    ep2.line(d, [(310, 1030), (310, 760)], GOLD_DEEP, 26)
    ep2.line(d, [(770, 1030), (770, 760)], GOLD_DEEP, 26)
    ep2.line(d, [(310, 760), (540, 690)], GOLD_DEEP, 22)
    ep2.line(d, [(770, 760), (540, 690)], GOLD_DEEP, 22)
    # pin-1 marker dot
    ep2.ell(d, 196, 748, 16, 16, fill=GOLD_LIGHT)
    for (sx, sy, sr, col) in ((150, 660, 14, TEAL), (940, 660, 15, GOLD),
                              (140, 1520, 12, BLUE), (950, 1520, 14, TEAL)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=212)
    return canvas


def gate_press_overlay():
    canvas = Image.new("RGBA", (round(sc(1080)), round(sc(1920))), (0, 0, 0, 0))
    soft_glow(canvas, 540, 1350, 230, 200, GOLD, 160, 46)
    d = ImageDraw.Draw(canvas)
    ep2.rrect(d, 462, 1278, 618, 1424, 30, fill=rgb_alpha(GOLD_LIGHT, 90),
              outline=GOLD, width=10)
    # press ripple rings
    for r, w in ((176, 10), (220, 6)):
        ep2.rrect(d, 540 - r, 1351 - r * 0.78, 540 + r, 1351 + r * 0.78, 60,
                  outline=rgb_alpha(GOLD, 150), width=4)
    # tiny spark bolts
    for (sx, sy) in ((404, 1262), (676, 1262)):
        ep2.line(d, [(sx - 14, sy - 22), (sx, sy), (sx - 10, sy + 4), (sx + 12, sy + 30)],
                 GOLD, 12)
    return canvas


def plate_switches():
    canvas = bg(1080, 1920, (255, 246, 227), (250, 235, 206), seed=41)
    d = ImageDraw.Draw(canvas)
    rng = random.Random(8)
    cols, rows = 12, 13
    cell, gap = 66, 11
    x0 = (1080 - (cols * cell + (cols - 1) * gap)) / 2
    y0 = 720
    center = (5, 6)
    for r in range(rows):
        for c in range(cols):
            cx = x0 + c * (cell + gap) + cell / 2
            cy = y0 + r * (cell + gap) + cell / 2
            is_center = (c, r) == center or (c == 6 and r == 6)
            on = is_center or rng.random() < 0.56
            if is_center:
                soft_glow(canvas, cx, cy, 90, 90, GOLD, 150, 24)
                d = ImageDraw.Draw(canvas)
                ep2.rrect(d, cx - cell / 2 - 6, cy - cell / 2 - 6, cx + cell / 2 + 6,
                          cy + cell / 2 + 6, 20, fill=GOLD, outline=GOLD_DEEP, width=6)
                ep2.rrect(d, cx - cell / 2 + 4, cy - cell / 2 + 4, cx + cell / 2 - 4,
                          cy + cell / 2 - 4, 14, fill=GOLD_LIGHT)
                ep2.labelled(d, cx, cy, "1", 42, INK)
            elif on:
                ep2.rrect(d, cx - cell / 2, cy - cell / 2, cx + cell / 2, cy + cell / 2,
                          14, fill=BLUE, outline=BLUE_DEEP, width=4)
                if rng.random() < 0.55:
                    ep2.labelled(d, cx, cy, "1", 32, WHITE)
                else:
                    ep2.ell(d, cx + 12, cy, 12, 12, fill=WHITE)
            else:
                ep2.rrect(d, cx - cell / 2, cy - cell / 2, cx + cell / 2, cy + cell / 2,
                          14, fill=(246, 249, 255), outline=rgb_alpha(INK, 70), width=4)
                if rng.random() < 0.55:
                    ep2.labelled(d, cx, cy, "0", 32, rgb_alpha(INK, 170))
                else:
                    ep2.ell(d, cx - 12, cy, 12, 12, fill=rgb_alpha(INK, 60))
    # faint frame around the switch field
    d = ImageDraw.Draw(canvas)
    fx0 = x0 - 22
    fy0 = y0 - 22
    fx1 = 1080 - x0 + 22
    fy1 = y0 + rows * (cell + gap) - gap + 22
    ep2.rrect(d, fx0, fy0, fx1, fy1, 36, outline=rgb_alpha(INK, 50), width=4)
    for (sx, sy, sr, col) in ((110, 660, 14, BLUE), (960, 660, 15, GOLD),
                              (100, 1730, 12, TEAL), (980, 1730, 14, BLUE)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def plate_notes():
    canvas = bg(1080, 1920, (255, 246, 227), (251, 236, 208), seed=43)
    d = ImageDraw.Draw(canvas)
    # 3 sticky notes (blank; text overlay in JSON)
    sticky(canvas, 96, 590, 574, 892, (255, 233, 152))
    sticky(canvas, 506, 916, 984, 1218, (224, 250, 236))
    sticky(canvas, 96, 1242, 600, 1520, (224, 242, 255))
    # small colored index tabs (permanent shapes)
    for (tx, ty, col) in ((120, 612, BLUE), (530, 938, TEAL), (120, 1264, GOLD)):
        ep2.rrect(d, tx, ty, tx + 64, ty + 18, 9, fill=col)
    for (sx, sy, sr, col) in ((640, 560, 14, BLUE), (80, 1000, 12, GOLD),
                              (1010, 1300, 13, TEAL), (960, 1570, 14, GOLD)):
        ep2.sparkle(d, sx, sy, sr, col, alpha=210)
    return canvas


def _paper_card(w, h):
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 8, 12, w - 6, h - 4, 48, fill=rgb_alpha((80, 60, 30), 34))
    ep2.rrect(d, 4, 4, w - 8, h - 10, 48, fill=(255, 246, 227, 247),
              outline=rgb_alpha(INK, 46), width=3)
    return img


def sprite_titlecard():
    return _paper_card(1000, 430)


def sprite_bottomcard():
    return _paper_card(1000, 330)


def sprite_nexttag():
    w, h = 860, 154
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 8, 22, w - 8, 132, 55, fill=rgb_alpha((80, 60, 30), 40))
    ep2.rrect(d, 8, 16, w - 8, 126, 55, fill=WHITE, outline=INK, width=7)
    ep2.rrect(d, 26, 34, w - 26, 108, 44, outline=rgb_alpha(GOLD, 200), width=4)
    tape(img, w / 2, 18, w=150, h=38)
    return img


def sprite_quizcard():
    w, h = 928, 350
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    soft_glow(img, w / 2, 176, 440, 160, INK, 40, 34)
    d = ImageDraw.Draw(img)
    # speech bubble (bubble body y 34..300, tail to y 348)
    ep2.rrect(d, 10, 36, 918, 302, 46, fill=WHITE, outline=INK, width=7)
    ep2.poly(d, [(744, 298), (852, 350), (826, 298)], WHITE)
    ep2.line(d, [(744, 302), (852, 350)], INK, 7)
    ep2.line(d, [(852, 350), (826, 300)], INK, 7)
    # QUIZ tag pill
    ep2.rrect(d, 48, 6, 244, 82, 34, fill=GOLD, outline=GOLD_DEEP, width=5)
    return img


# ------------------------------------------------------------------ sprites
def sprite_pblock():
    w, h = 380, 540
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    soft_glow(img, w / 2, h / 2, 160, 220, PEACH, 60, 34)
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 26, 40, w - 26, h - 40, 44, fill=(255, 205, 190),
              outline=PEACH, width=8)
    ep2.rrect(d, 46, 60, w - 46, h - 60, 30, fill=(255, 224, 212))
    ep2.labelled(d, w / 2, h / 2 - 46, "P", 210, (176, 62, 46))
    # holes inside P-type material
    for (hx, hy) in ((112, 96), (268, 96), (112, h - 96), (268, h - 96), (190, h - 92)):
        ep2.ell(d, hx, hy, 16, 16, fill=(255, 250, 246), outline=PEACH, width=5)
    return img


def sprite_nblock():
    w, h = 380, 540
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    soft_glow(img, w / 2, h / 2, 160, 220, BLUE, 60, 34)
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 26, 40, w - 26, h - 40, 44, fill=(180, 214, 255),
              outline=BLUE_DEEP, width=8)
    ep2.rrect(d, 46, 60, w - 46, h - 60, 30, fill=(206, 228, 255))
    ep2.labelled(d, w / 2, h / 2 - 46, "N", 210, (16, 70, 160))
    for (ex, ey) in ((112, 96), (268, 96), (112, h - 96), (268, h - 96), (190, h - 92)):
        ep2.ell(d, ex, ey, 16, 16, fill=BLUE, outline=BLUE_DEEP, width=4)
        ep2.line(d, [(ex - 7, ey), (ex + 7, ey)], WHITE, 4)
    return img


def sprite_junction():
    # golden glow orb (used with ad_scene shape=circle so no square edges)
    w = h = 320
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (255, 232, 150, 255))
    soft_glow(img, w / 2, h / 2, 140, 140, GOLD, 190, 40)
    soft_glow(img, w / 2, h / 2, 80, 80, WHITE, 230, 26)
    d = ImageDraw.Draw(img)
    ep2.ell(d, w / 2, h / 2, 128, 128, outline=GOLD_DEEP, width=8)
    ep2.sparkle(d, w / 2, h / 2, 46, GOLD_DEEP, alpha=245)
    ep2.sparkle(d, w / 2, h / 2, 34, WHITE, alpha=255)
    return img


def sprite_electron():
    # round "extra electron" token badge (ad_scene shape=circle)
    w, h = 300, 300
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (*N_PANEL, 255))
    soft_glow(img, w / 2, h / 2, 140, 140, BLUE, 70, 26)
    d = ImageDraw.Draw(img)
    ep2.ell(d, w / 2, h / 2, 140, 140, outline=BLUE, width=10)
    ep2.ell(d, w / 2, h / 2, 118, 118, outline=rgb_alpha(WHITE, 130), width=5)
    bead(img, w / 2, h / 2, 58, "-", BLUE, glow=True)
    return img


def sprite_hole():
    # round "hole" token badge (ad_scene shape=circle)
    w, h = 300, 300
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (*P_PANEL, 255))
    soft_glow(img, w / 2, h / 2, 140, 140, PEACH, 70, 26)
    d = ImageDraw.Draw(img)
    ep2.ell(d, w / 2, h / 2, 140, 140, outline=PEACH, width=10)
    ep2.ell(d, w / 2, h / 2, 118, 118, outline=rgb_alpha(WHITE, 130), width=5)
    ep2.ell(d, w / 2, h / 2 - 6, 52, 52, fill=(255, 246, 240), outline=PEACH, width=11)
    for k in range(12):
        a = k * math.pi / 6
        ep2.ell(d, w / 2 + math.cos(a) * 52, h / 2 - 6 + math.sin(a) * 52, 7, 7,
                fill=(255, 252, 248))
    ep2.labelled(d, w / 2, h / 2 - 8, "+", 44, PEACH)
    return img


def sprite_nexttag():
    w, h = 860, 154
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 8, 22, w - 8, 132, 55, fill=rgb_alpha((80, 60, 30), 40))
    ep2.rrect(d, 8, 16, w - 8, 126, 55, fill=WHITE, outline=INK, width=7)
    ep2.rrect(d, 26, 34, w - 26, 108, 44, outline=rgb_alpha(GOLD, 200), width=4)
    tape(img, w / 2, 18, w=150, h=38)
    return img


def sprite_quizcard():
    w, h = 928, 350
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    soft_glow(img, w / 2, 176, 440, 160, INK, 40, 34)
    d = ImageDraw.Draw(img)
    # speech bubble (bubble body y 34..300, tail to y 348)
    ep2.rrect(d, 10, 36, 918, 302, 46, fill=WHITE, outline=INK, width=7)
    ep2.poly(d, [(744, 298), (852, 350), (826, 298)], WHITE)
    ep2.line(d, [(744, 302), (852, 350)], INK, 7)
    ep2.line(d, [(852, 350), (826, 300)], INK, 7)
    # QUIZ tag pill
    ep2.rrect(d, 48, 6, 244, 82, 34, fill=GOLD, outline=GOLD_DEEP, width=5)
    return img


# ------------------------------------------------------------------ sprites
def sprite_pblock():
    w, h = 380, 540
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    soft_glow(img, w / 2, h / 2, 160, 220, PEACH, 60, 34)
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 26, 40, w - 26, h - 40, 44, fill=(255, 205, 190),
              outline=PEACH, width=8)
    ep2.rrect(d, 46, 60, w - 46, h - 60, 30, fill=(255, 224, 212))
    ep2.labelled(d, w / 2, h / 2 - 46, "P", 210, (176, 62, 46))
    # holes inside P-type material
    for (hx, hy) in ((112, 96), (268, 96), (112, h - 96), (268, h - 96), (190, h - 92)):
        ep2.ell(d, hx, hy, 16, 16, fill=(255, 250, 246), outline=PEACH, width=5)
    return img


def sprite_nblock():
    w, h = 380, 540
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    soft_glow(img, w / 2, h / 2, 160, 220, BLUE, 60, 34)
    d = ImageDraw.Draw(img)
    ep2.rrect(d, 26, 40, w - 26, h - 40, 44, fill=(180, 214, 255),
              outline=BLUE_DEEP, width=8)
    ep2.rrect(d, 46, 60, w - 46, h - 60, 30, fill=(206, 228, 255))
    ep2.labelled(d, w / 2, h / 2 - 46, "N", 210, (16, 70, 160))
    for (ex, ey) in ((112, 96), (268, 96), (112, h - 96), (268, h - 96), (190, h - 92)):
        ep2.ell(d, ex, ey, 16, 16, fill=BLUE, outline=BLUE_DEEP, width=4)
        ep2.line(d, [(ex - 7, ey), (ex + 7, ey)], WHITE, 4)
    return img


def sprite_junction():
    w = h = 320
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    soft_glow(img, w / 2, h / 2, 130, 130, GOLD, 200, 40)
    soft_glow(img, w / 2, h / 2, 76, 76, TEAL, 150, 26)
    d = ImageDraw.Draw(img)
    ep2.sparkle(d, w / 2, h / 2, 44, GOLD, alpha=245)
    ep2.sparkle(d, w / 2, h / 2, 26, WHITE, alpha=250)
    return img


def sprite_electron():
    w, h = 300, 300
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    soft_glow(img, w / 2, h / 2, 110, 110, BLUE, 120, 34)
    bead(img, w / 2, h / 2, 46, "-", BLUE, glow=True)
    return img


def sprite_hole():
    w, h = 300, 300
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))
    soft_glow(img, w / 2, h / 2, 110, 110, PEACH, 120, 34)
    d = ImageDraw.Draw(img)
    ep2.ell(d, w / 2, h / 2, 48, 48, fill=(255, 244, 236), outline=PEACH, width=10)
    for k in range(12):
        a = k * math.pi / 6
        ep2.ell(d, w / 2 + math.cos(a) * 48, h / 2 + math.sin(a) * 48, 7, 7, fill=(255, 250, 244))
    ep2.labelled(d, w / 2, h / 2 - 2, "+", 40, PEACH)
    return img


PLATES = {
    "hook": plate_hook,
    "lanes": plate_lanes,
    "doping": plate_doping,
    "diode": plate_diode,
    "oneway": plate_oneway,
    "gate_closed": gate_closed_overlay,
    "led": plate_led,
    "led_on": led_on_overlay,
    "transistor": plate_transistor,
    "gate_press": gate_press_overlay,
    "switches": plate_switches,
    "notes": plate_notes,
    "pblock": sprite_pblock,
    "nblock": sprite_nblock,
    "junction": sprite_junction,
    "electron": sprite_electron,
    "hole": sprite_hole,
    "nexttag": sprite_nexttag,
    "quizcard": sprite_quizcard,
    "titlecard": sprite_titlecard,
    "bottomcard": sprite_bottomcard,
}


def main(argv: list[str]) -> int:
    keys = argv or list(PLATES)
    for key in keys:
        if key not in PLATES:
            raise SystemExit(f"unknown plate key: {key}")
        image = PLATES[key]()
        name = f"ep03_light_{key}.png"
        save(image, name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
