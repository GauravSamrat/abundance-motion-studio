"""Original modern "FLUXPOP" assets for the Wireless Charging Short (Hindi).

Everything is drawn procedurally with Pillow in logical pixels at 2x and
downsampled, so every plate stays light and original (no stock, no AI video,
no emoji fonts). Theme: the GenZ futuristic reboot of the old Aangan look -
glossy tech symbols, gradient editorial plates, gold coils, electric-blue
field loops, navy / peacock / parrot-green / peach / yellow backgrounds.
Inspired by the clean editorial energy of Episode 2 (Ohm's Law) but with its
own palette and motif (concentric field rings). No desi props.

Keys (output into assets/images/wireless/):

    backgrounds  bg_hero bg_plug bg_coil bg_field bg_layers bg_myth
                 bg_convert bg_align bg_vote
    S1  phone phone_charge pad paper_slip chip_charging pulse_ring
    S2  plug spark_dot
    S3  coil_glow coil_copper ac_wave strip_qikhz
    S4  field_rings field_loops pad_top
    S5  layer_back layer_battery layer_coil layer_frame layer_screen
    S6  card_wifi card_bluetooth card_air cross card_field
    S7  chip_circuit battery_capsule battery_full wave_dc arrow_right
    S8  phone_coil_top phone_coil_tilt heat_waves chip_heat
    S9  chip_vote1 chip_vote2 chip_subscribe like_heart like_ring like_spark
    text kicker (Devanagari kickers) subtitles (per-line cards) sub_pill

Run:
    python scripts/make_wireless_assets.py                # all keys
    python scripts/make_wireless_assets.py bg_hero phone  # subset

Devanagari kickers/subtitles are shaped once on Windows GDI+ (Nirmala UI) and
saved as transparent PNGs; the Colab renderer only composites those PNGs, so
no runtime Indic shaping is needed.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_ep02_light as ep2  # noqa: E402

OUT = Path(os.environ.get("AMS_WIRELESS_OUT", str(ROOT / "assets" / "images" / "wireless")))
GDI_PS1 = ROOT / "scripts" / "gdi_text.ps1"

sc = ep2.sc
ell = ep2.ell
rrect = ep2.rrect
poly = ep2.poly
line = ep2.line
arc = ep2.arc

# FLUXPOP palette (Peacock Volt)
WHITE = (255, 255, 255)
ICE = (245, 250, 255)
NAVY = (11, 31, 75)          # 0B1F4B
NAVY_DEEP = (7, 20, 48)
INK = NAVY
BLUE = (23, 105, 255)        # 1769FF
BLUE_DEEP = (14, 64, 180)
BLUE_LIGHT = (92, 150, 255)
CYAN = (57, 223, 255)        # 39DFFF
GOLD = (255, 200, 61)        # FFC83D
GOLD_LIGHT = (255, 224, 120)
GOLD_DEEP = (222, 148, 18)
COPPER = (255, 186, 70)
COPPER_DEEP = (156, 86, 30)
COPPER_LIGHT = (255, 232, 160)
TEAL = (8, 126, 139)         # 087E8B
TEAL_DEEP = (6, 86, 100)
MAROON = (107, 36, 52)       # 6B2434
PARROT = (126, 217, 87)      # 7ED957
PARROT_LIGHT = (201, 245, 176)
PEACH = (255, 225, 210)      # FFE1D2
PEACH_LIGHT = (255, 248, 243)
YELLOW = (255, 244, 184)     # FFF4B8
HEAT = (244, 81, 61)         # F4513D
HEAT_DEEP = (214, 58, 40)
HEAT_LIGHT = (255, 159, 28)
MINT = (157, 240, 215)
SOFT = (226, 238, 255)


def rgba(c, a=255):
    return (c[0], c[1], c[2], int(a))


def new_image(w=1080, h=1080):
    return Image.new("RGBA", (round(sc(w)), round(sc(h))), (0, 0, 0, 0))


def save_image(img: Image.Image, name: str, size: tuple[int, int], rgb: bool = False):
    OUT.mkdir(parents=True, exist_ok=True)
    out = img.resize(size, Image.Resampling.LANCZOS)
    if rgb:
        out = out.convert("RGB")
    path = OUT / name
    out.save(path, optimize=True)
    print(f"saved: {path.relative_to(ROOT)} {out.size} {out.mode}", flush=True)


def layer(canvas: Image.Image, fn, blur: float = 0.0):
    lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(lay))
    if blur:
        # premultiplied blur avoids dark fringes around bright glows
        prem = lay.convert("RGBa").filter(ImageFilter.GaussianBlur(sc(blur)))
        lay = prem.convert("RGBA")
    canvas.alpha_composite(lay)


def grad_bg(top, bottom):
    """Full logical 1080x1920 vertical gradient (2x raster, fast + smooth)."""
    w, h = round(sc(1080)), round(sc(1920))
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    t = np.array(top, dtype=np.float32)
    b = np.array(bottom, dtype=np.float32)
    col = np.clip(t * (1.0 - ys) + b * ys, 0, 255).astype(np.uint8)
    return Image.fromarray(np.repeat(col, w, axis=1), "RGB").convert("RGBA")


def grad_rrect(canvas, x0, y0, x1, y1, radius, top, bottom, outline=None,
               width=0, horizontal=False):
    """Gradient-filled rounded rectangle in logical coordinates."""
    xa, ya, xb, yb = round(sc(x0)), round(sc(y0)), round(sc(x1)), round(sc(y1))
    w, h = max(1, xb - xa), max(1, yb - ya)
    t = np.array(top, dtype=np.float32)
    b = np.array(bottom, dtype=np.float32)
    if horizontal:
        f = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
        col = np.clip(t * (1.0 - f) + b * f, 0, 255).astype(np.uint8)
        arr = np.repeat(col, h, axis=0)
    else:
        f = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
        col = np.clip(t * (1.0 - f) + b * f, 0, 255).astype(np.uint8)
        arr = np.repeat(col, w, axis=1)
    tile = Image.fromarray(arr, "RGB").convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, w - 1, h - 1), radius=max(1, round(sc(radius))), fill=255)
    tile.putalpha(mask)
    canvas.alpha_composite(tile, (xa, ya))
    if outline is not None and width:
        rrect(ImageDraw.Draw(canvas), x0, y0, x1, y1, radius, outline=rgba(outline), width=width)


def soft_glow(img, cx, cy, rx, ry, color, alpha=120, blur=50):
    layer(img, lambda d: ell(d, cx, cy, rx, ry, fill=rgba(color, alpha)), blur=blur)


def dots(d, step=84, r=3.0, color=CYAN, alpha=26, y0=60, y1=1900, x0=30, x1=1050, dx=0.0):
    rows = int((y1 - y0) / step) + 1
    cols = int((x1 - x0) / step) + 1
    for j in range(rows):
        off = dx + (step * 0.5 if j % 2 else 0.0)
        for i in range(cols):
            x = x0 + i * step + off
            if x > x1:
                continue
            ell(d, x, y0 + j * step, r, r, fill=rgba(color, alpha))


def star4(d, x, y, r, fill):
    k = r * 0.26
    poly(d, [(x, y - r), (x + k, y - k), (x + r, y), (x + k, y + k),
             (x, y + r), (x - k, y + k), (x - r, y), (x - k, y - k)], fill)


def spiral(cx, cy, r0, r1, turns, n=300, start=-math.pi / 2):
    pts = []
    for i in range(n):
        u = i / (n - 1)
        ang = start + u * turns * 2 * math.pi
        rad = r0 + (r1 - r0) * u
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    return pts


def wavy(x, y0, y1, amp, waves, n=48):
    pts = []
    for i in range(n):
        u = i / (n - 1)
        y = y0 + (y1 - y0) * u
        pts.append((x + math.sin(u * waves * 2 * math.pi) * amp * (0.55 + 0.45 * math.sin(math.pi * u)), y))
    return pts


def save_bg(img, name):
    save_image(img, name, (1296, 2304), rgb=True)


def _gloss(img, x0, y0, x1, y1, radius, alpha=44):
    layer(img, lambda d: rrect(d, x0, y0, x1, y1, radius, fill=rgba(WHITE, alpha)), blur=5)


# ============================================================ backgrounds
def make_bg_hero():
    """S1 - dark navy -> electric blue, thin gold rings + cyan dot grid."""
    img = grad_bg(NAVY, (18, 60, 140))
    soft_glow(img, 540, 820, 430, 430, (30, 96, 230), 120, 70)
    layer(img, lambda d: [ell(d, 540, 845, r, r, outline=rgba(GOLD, a), width=w)
                          for r, a, w in ((250, 64, 3.4), (335, 52, 3.0), (430, 42, 2.8),
                                          (535, 32, 2.6), (640, 24, 2.4))])
    layer(img, lambda d: dots(d, step=86, r=3.0, color=CYAN, alpha=26, y0=70))
    layer(img, lambda d: [star4(d, x, y, s, rgba(GOLD_LIGHT, a)) for x, y, s, a in
                          ((112, 600, 16, 200), (952, 470, 12, 170), (928, 1330, 20, 190),
                           (128, 1430, 12, 150), (860, 1010, 9, 130), (186, 1050, 8, 110))], blur=0.6)
    layer(img, lambda d: rrect(d, -5, 1500, 1085, 1925, 0, fill=rgba((7, 20, 52), 160)), blur=40)
    save_bg(img, "bg_hero.png")


def make_bg_plug():
    """S2 - light peach -> white editorial wash, dot grid, wall plate + wire."""
    img = grad_bg(PEACH, PEACH_LIGHT)
    soft_glow(img, 600, 1200, 400, 300, WHITE, 180, 60)
    layer(img, lambda d: [ell(d, 900, 410, r, r, outline=rgba(WHITE, a), width=w)
                          for r, a, w in ((220, 190, 9), (315, 140, 8), (410, 100, 7))])
    layer(img, lambda d: dots(d, step=88, r=3.0, color=MAROON, alpha=22, y0=480))
    layer(img, lambda d: [line(d, [(28, y), (28 + (34 if i % 5 == 0 else 18), y)], rgba(NAVY, 36), 2.4)
                          for i, y in enumerate(range(560, 1500, 36))])
    # wall plate (the plug lands at 181, 743)
    layer(img, lambda d: rrect(d, 104, 606, 294, 892, 46, fill=rgba(NAVY, 50)), blur=18)
    grad_rrect(img, 92, 584, 282, 872, 42, (255, 255, 255), (224, 236, 255), outline=NAVY, width=4.5)
    d = ImageDraw.Draw(img)
    ell(d, 187, 714, 62, 62, fill=rgba((234, 243, 255)), outline=rgba(NAVY), width=4)
    ell(d, 166, 698, 8.5, 8.5, fill=rgba(NAVY))
    ell(d, 208, 698, 8.5, 8.5, fill=rgba(NAVY))
    rrect(d, 177, 732, 197, 760, 6, fill=rgba(NAVY))
    rrect(d, 208, 820, 252, 848, 12, fill=rgba(GOLD), outline=rgba(NAVY), width=3)
    # wire from the socket to the pad (hidden under the pad disc at the end)
    wire = [(187, 800), (187, 900), (187, 990), (206, 1060), (250, 1128), (320, 1174),
            (400, 1194), (480, 1200), (548, 1202)]
    line(d, wire, rgba(NAVY_DEEP), 21)
    line(d, wire, rgba(BLUE), 13)
    line(d, wire, rgba((130, 180, 255), 190), 3.5)
    rrect(d, 171, 796, 203, 824, 10, fill=rgba((226, 236, 255)), outline=rgba(NAVY), width=3.5)
    layer(img, lambda dd: [star4(dd, x, y, s, rgba(GOLD_DEEP, a)) for x, y, s, a in
                           ((950, 640, 16, 190), (120, 1250, 13, 160), (890, 300, 11, 150))], blur=0.6)
    layer(img, lambda dd: rrect(dd, -5, -5, 1085, 470, 0, fill=rgba((255, 250, 246), 175)), blur=36)
    save_bg(img, "bg_plug.png")


def make_bg_coil():
    """S3 - light yellow -> white, large faint rings + radial tick dots."""
    img = grad_bg(YELLOW, WHITE)
    soft_glow(img, 240, 230, 340, 260, (255, 214, 120), 150, 60)
    def rings(d):
        for r, a, w in ((250, 52, 9), (350, 46, 8), (455, 38, 7), (565, 30, 6), (685, 22, 5)):
            ell(d, 540, 885, r, r, outline=rgba(GOLD_DEEP, a), width=w)
        for r, a in ((300, 62), (398, 52), (508, 42)):
            ell(d, 540, 885, r, r, outline=rgba(BLUE, a), width=4)
    layer(img, rings)
    def tick_dots(d):
        for i in range(36):
            a = 2 * math.pi * i / 36
            big = i % 3 == 0
            r = 614 if big else 630
            ell(d, 540 + math.cos(a) * r, 885 + math.sin(a) * r, 6 if big else 3.4, 6 if big else 3.4,
                fill=rgba(GOLD_DEEP if big else GOLD, 160))
    layer(img, tick_dots)
    layer(img, lambda d: dots(d, step=94, r=2.6, color=NAVY, alpha=16, y0=50))
    save_bg(img, "bg_coil.png")


def make_bg_field():
    """S4 - dark peacock teal -> navy, radial rays + concentric arcs."""
    img = grad_bg((6, 95, 107), NAVY)
    soft_glow(img, 540, 1010, 450, 360, (24, 150, 210), 115, 70)
    def rays(d):
        for i in range(36):
            a = 2 * math.pi * i / 36
            r0, r1 = 340, 940
            line(d, [(540 + math.cos(a) * r0, 1010 + math.sin(a) * r0),
                     (540 + math.cos(a) * r1, 1010 + math.sin(a) * r1)],
                 rgba(CYAN, 30 if i % 2 else 44), 2.2)
    layer(img, rays)
    layer(img, lambda d: [ell(d, 540, 1020, r, r, outline=rgba(CYAN, a), width=w)
                          for r, a, w in ((300, 84, 3.6), (420, 66, 3.2), (545, 52, 3.0),
                                          (675, 40, 2.6), (805, 30, 2.4))])
    layer(img, lambda d: dots(d, step=98, r=2.6, color=WHITE, alpha=22, y0=70))
    layer(img, lambda d: [star4(d, x, y, s, rgba(GOLD_LIGHT, a)) for x, y, s, a in
                          ((110, 560, 13, 190), (955, 610, 15, 190), (930, 1430, 12, 170),
                           (140, 1370, 10, 150), (820, 330, 9, 140))], blur=0.6)
    save_bg(img, "bg_field.png")


def make_bg_layers():
    """S5 - ice blue -> white, isometric blueprint lines + dot grid."""
    img = grad_bg((228, 240, 255), WHITE)
    soft_glow(img, 540, 850, 430, 370, (170, 205, 255), 140, 70)
    def iso(d):
        m = 0.577
        for b in range(-120, 1525, 112):
            x0, x1 = max(0.0, (500 - b) / m), min(1080.0, (1520 - b) / m)
            if x1 > x0:
                line(d, [(x0, b + m * x0), (x1, b + m * x1)], rgba(BLUE, 28), 2.2)
        for b in range(500, 2145, 112):
            x0, x1 = max(0.0, (b - 1520) / m), min(1080.0, (b - 500) / m)
            if x1 > x0:
                line(d, [(x0, b - m * x0), (x1, b - m * x1)], rgba(BLUE, 24), 2.2)
    layer(img, iso)
    layer(img, lambda d: dots(d, step=92, r=2.8, color=BLUE, alpha=24, y0=70))
    layer(img, lambda d: rrect(d, -5, -5, 1085, 430, 0, fill=rgba((246, 250, 255), 175)), blur=36)
    save_bg(img, "bg_layers.png")


def make_bg_myth():
    """S6 - light parrot green -> pale, diagonal band + soft circles."""
    img = grad_bg(PARROT_LIGHT, (244, 255, 239))
    layer(img, lambda d: poly(d, [(-40, 1280), (1120, 520), (1120, 770), (-40, 1540)], rgba(PARROT, 100)), blur=2)
    layer(img, lambda d: poly(d, [(-40, 1580), (1120, 860), (1120, 898), (-40, 1622)], rgba(WHITE, 190)), blur=1.5)
    layer(img, lambda d: poly(d, [(640, -20), (1120, -20), (1120, 190), (870, 190)], rgba(PARROT, 120)))
    soft_glow(img, 170, 320, 260, 200, WHITE, 130, 60)
    layer(img, lambda d: [ell(d, 900, 290, r, r, outline=rgba(WHITE, a), width=w)
                          for r, a, w in ((150, 130, 7), (235, 105, 6), (320, 85, 5))])
    layer(img, lambda d: dots(d, step=90, r=3.0, color=(18, 110, 70), alpha=28, y0=80))
    layer(img, lambda d: rrect(d, -5, -5, 1085, 460, 0, fill=rgba((232, 255, 220), 160)), blur=36)
    save_bg(img, "bg_myth.png")


def make_bg_convert():
    """S7 - electric blue -> deep blue, gold circuit traces + dot grid."""
    img = grad_bg(BLUE, (13, 64, 176))
    soft_glow(img, 540, 900, 470, 320, (120, 180, 255), 105, 70)
    layer(img, lambda d: dots(d, step=86, r=3.0, color=WHITE, alpha=24, y0=70))
    def traces(d):
        paths = [
            [(40, 520), (170, 520), (210, 560), (360, 560)],
            [(1040, 520), (900, 520), (860, 480), (700, 480)],
            [(30, 1220), (150, 1220), (190, 1180), (330, 1180)],
            [(1050, 1320), (920, 1320), (880, 1360), (740, 1360)],
            [(60, 1500), (220, 1500), (260, 1460), (520, 1460)],
            [(1040, 1660), (840, 1660), (800, 1700), (600, 1700)],
            [(40, 760), (110, 760), (150, 800), (150, 900)],
            [(1040, 980), (960, 980), (930, 950), (930, 860)],
        ]
        for p in paths:
            line(d, p, rgba(GOLD, 130), 3.6)
            ell(d, p[0][0], p[0][1], 8, 8, fill=rgba(GOLD, 230))
            ell(d, p[-1][0], p[-1][1], 8, 8, outline=rgba(GOLD_LIGHT, 240), width=3)
        rrect(d, 868, 1668, 1010, 1810, 22, outline=rgba(WHITE, 70), width=3.5)
        for k in range(4):
            x = 892 + k * 28
            line(d, [(x, 1650), (x, 1668)], rgba(WHITE, 70), 3.5)
            line(d, [(x, 1810), (x, 1828)], rgba(WHITE, 70), 3.5)
    layer(img, traces)
    layer(img, lambda d: rrect(d, -5, -5, 1085, 470, 0, fill=rgba((16, 72, 190), 130)), blur=36)
    save_bg(img, "bg_convert.png")


def make_bg_align():
    """S8 - white -> peach, blue/gold target rings + crosshair grid."""
    img = grad_bg(WHITE, PEACH)
    soft_glow(img, 540, 950, 430, 360, (190, 215, 255), 120, 70)
    def target(d):
        for r, col, a, w in ((150, BLUE, 86, 8), (290, BLUE, 62, 7), (430, BLUE, 46, 6), (570, BLUE, 34, 5)):
            ell(d, 540, 950, r, r, outline=rgba(col, a), width=w)
        for r, a in ((220, 54), (360, 42), (500, 32)):
            ell(d, 540, 950, r, r, outline=rgba(GOLD, a), width=4)
        line(d, [(16, 950), (1064, 950)], rgba(BLUE, 50), 3)
        line(d, [(540, 430), (540, 1470)], rgba(BLUE, 50), 3)
        line(d, [(16, 950), (74, 950)], rgba(NAVY, 140), 6)
        line(d, [(1006, 950), (1064, 950)], rgba(NAVY, 140), 6)
        for i in range(24):
            a = 2 * math.pi * i / 24
            rr = 570 if i % 2 else 556
            ell(d, 540 + math.cos(a) * rr, 950 + math.sin(a) * rr, 5.5 if i % 2 == 0 else 3.4,
                5.5 if i % 2 == 0 else 3.4, fill=rgba(BLUE, 120))
    layer(img, target)
    layer(img, lambda d: dots(d, step=96, r=2.8, color=BLUE, alpha=20, y0=60))
    layer(img, lambda d: [star4(d, x, y, s, rgba(BLUE, a)) for x, y, s, a in
                          ((110, 580, 13, 80), (950, 640, 15, 80), (920, 1400, 12, 70))], blur=0.6)
    save_bg(img, "bg_align.png")


def make_bg_vote():
    """S9 - dark peacock teal -> navy, gold rings (S1's sibling for the loop)."""
    img = grad_bg(TEAL, NAVY)
    soft_glow(img, 540, 830, 430, 430, (20, 150, 190), 130, 70)
    layer(img, lambda d: [ell(d, 540, 845, r, r, outline=rgba(GOLD, a), width=w)
                          for r, a, w in ((250, 66, 3.4), (335, 54, 3.0), (430, 44, 2.8),
                                          (535, 34, 2.6), (640, 26, 2.4))])
    layer(img, lambda d: dots(d, step=86, r=3.0, color=WHITE, alpha=24, y0=70))
    layer(img, lambda d: [star4(d, x, y, s, rgba(GOLD_LIGHT, a)) for x, y, s, a in
                          ((120, 600, 16, 200), (950, 500, 12, 170), (935, 1330, 20, 180),
                           (130, 1430, 12, 150), (840, 1010, 9, 120))], blur=0.6)
    layer(img, lambda d: rrect(d, -5, 1480, 1085, 1925, 0, fill=rgba((8, 24, 58), 170)), blur=40)
    save_bg(img, "bg_vote.png")


# ============================================================ fonts (Latin)
FONT_DIR = ROOT / "assets" / "fonts"


def pfont(size: float, bold: bool = True) -> ImageFont.ImageFont:
    name = "Poppins-ExtraBold.ttf" if bold else "Poppins-Bold.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), max(6, round(sc(size))))


def ptext(draw, x, y, s, size, fill, bold=True, anchor="mm"):
    draw.text((sc(x), sc(y)), s, font=pfont(size, bold), fill=fill, anchor=anchor)


# ============================================================ S1 assets
def _phone_base():
    W, H = 520, 1000
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 18, 26, 508, 998, 84, fill=rgba((3, 10, 30), 150)), blur=16)
    d = ImageDraw.Draw(img)
    rrect(d, 512, 262, 524, 372, 6, fill=rgba(BLUE))            # side button
    rrect(d, 6, 6, 514, 994, 80, fill=rgba((4, 12, 34)))        # dark bezel
    grad_rrect(img, 14, 14, 506, 986, 72, (30, 56, 124), (8, 18, 46), outline=(104, 140, 230), width=3)
    grad_rrect(img, 34, 34, 486, 966, 58, (34, 112, 255), (10, 34, 116), outline=(120, 164, 255), width=2.5)
    layer(img, lambda dd: rrect(dd, 50, 50, 470, 300, 46, fill=rgba(WHITE, 34)), blur=22)
    d = ImageDraw.Draw(img)
    rrect(d, 206, 52, 314, 86, 17, fill=rgba(NAVY_DEEP))
    ell(d, 286, 69, 5, 5, fill=rgba((74, 104, 180)))
    # glass battery widget backdrop
    rrect(d, 140, 214, 380, 420, 58, fill=rgba(WHITE, 22), outline=rgba(WHITE, 60), width=2.5)
    # battery shell (almost empty)
    rrect(d, 170, 252, 350, 382, 28, fill=rgba((18, 48, 120), 150), outline=rgba(WHITE), width=10)
    rrect(d, 354, 296, 372, 338, 8, fill=rgba(WHITE))
    rrect(d, 188, 270, 234, 364, 11, fill=rgba(HEAT))
    rrect(d, 195, 277, 205, 357, 5, fill=rgba((255, 160, 140)))
    ell(d, 292, 306, 5, 5, fill=rgba(WHITE, 190))
    rrect(d, 288, 320, 296, 350, 4, fill=rgba(WHITE, 190))
    rrect(d, 226, 918, 294, 928, 5, fill=rgba(WHITE, 150))
    return img


def make_phone():
    save_image(_phone_base(), "phone.png", (520, 1000))


def make_phone_charge():
    img = new_image(520, 1000)
    layer(img, lambda d: rrect(d, 150, 228, 372, 402, 54, fill=rgba(PARROT, 130)), blur=26)
    d = ImageDraw.Draw(img)
    rrect(d, 188, 270, 338, 364, 12, fill=rgba(PARROT))
    rrect(d, 196, 277, 332, 298, 8, fill=rgba((196, 248, 150)))
    rrect(d, 196, 340, 332, 356, 8, fill=rgba((104, 200, 80)))
    poly(d, [(278, 276), (240, 324), (262, 324), (248, 360), (294, 306), (270, 306)], rgba((255, 250, 220)))
    save_image(img, "phone_charge.png", (520, 1000))


def make_pad():
    """Glossy navy charging puck with a cyan light ring + gold coil."""
    img = new_image(620, 360)
    cx, cy = 288, 172
    layer(img, lambda d: ell(d, cx + 4, cy + 26, 172, 158, fill=rgba((3, 10, 30), 140)), blur=18)
    cable = [(430, 196), (496, 236), (540, 286), (602, 304)]
    layer(img, lambda d: line(d, cable, rgba(NAVY_DEEP), 26))
    layer(img, lambda d: line(d, cable, rgba(BLUE), 15))
    layer(img, lambda d: line(d, [(p[0] - 1, p[1] - 3) for p in cable], rgba((140, 190, 255), 200), 4))
    d = ImageDraw.Draw(img)
    ell(d, cx, cy + 5, 166, 166, fill=rgba(NAVY_DEEP))
    ell(d, cx, cy, 164, 164, fill=rgba((16, 38, 92)), outline=rgba((90, 130, 220)), width=4)
    ell(d, cx, cy, 150, 150, fill=rgba((22, 52, 120)))
    layer(img, lambda dd: arc(dd, cx, cy, 148, 148, 200, 272, rgba((150, 190, 255), 200), 6), blur=1.2)
    layer(img, lambda dd: ell(dd, cx, cy, 131, 131, outline=rgba(CYAN, 215), width=16), blur=9)
    d = ImageDraw.Draw(img)
    ell(d, cx, cy, 131, 131, outline=rgba(CYAN), width=8)
    ell(d, cx, cy, 120, 120, fill=rgba((8, 22, 56)), outline=rgba((50, 96, 190)), width=2.5)
    cpts = spiral(cx, cy, 16, 86, 3.4, 240)
    line(d, cpts, rgba(COPPER_DEEP), 13)
    line(d, cpts, rgba(COPPER), 8)
    line(d, cpts, rgba(COPPER_LIGHT), 3)
    ell(d, cx, cy, 10, 10, fill=rgba(GOLD), outline=rgba(COPPER_DEEP), width=2)
    layer(img, lambda dd: ell(dd, cx + 110, cy + 112, 16, 16, fill=rgba(GOLD, 200)), blur=7)
    d = ImageDraw.Draw(img)
    ell(d, cx + 110, cy + 112, 11, 11, fill=rgba(GOLD), outline=rgba(WHITE), width=2.5)
    ell(d, cx + 107, cy + 109, 3.2, 3.2, fill=rgba(WHITE))
    save_image(img, "pad.png", (620, 360))


def make_paper_slip():
    """Clean white paper slip for the air gap (no postcard, no stamps)."""
    img = new_image(700, 440)
    layer(img, lambda d: rrect(d, 22, 30, 686, 432, 30, fill=rgba((4, 12, 34), 120)), blur=16)
    grad_rrect(img, 10, 10, 690, 418, 26, (255, 255, 255), (228, 238, 252), outline=(196, 212, 240), width=3)
    layer(img, lambda d: poly(d, [(16, 14), (300, 14), (150, 414), (16, 414)], rgba(WHITE, 95)), blur=14)
    d = ImageDraw.Draw(img)
    poly(d, [(604, 10), (690, 96), (604, 96)], rgba((214, 226, 246)))
    line(d, [(604, 14), (604, 96)], rgba((176, 194, 226)), 3)
    line(d, [(604, 96), (686, 96)], rgba((176, 194, 226)), 3)
    rrect(d, 52, 74, 250, 104, 15, fill=rgba(GOLD), outline=rgba(GOLD_DEEP), width=2.5)
    line(d, [(52, 168), (560, 168)], rgba((178, 196, 228)), 18)
    line(d, [(52, 232), (630, 232)], rgba((178, 196, 228)), 18)
    line(d, [(52, 296), (470, 296)], rgba((204, 218, 240)), 18)
    ell(d, 86, 350, 15, 15, fill=rgba(BLUE))
    ell(d, 82, 346, 5, 5, fill=rgba(WHITE, 200))
    line(d, [(116, 350), (380, 350)], rgba((204, 218, 240)), 18)
    save_image(img, "paper_slip.png", (700, 440))


def make_chip_charging():
    img = new_image(560, 110)
    layer(img, lambda d: rrect(d, 14, 20, 548, 106, 46, fill=rgba((2, 10, 30), 130)), blur=10)
    grad_rrect(img, 8, 8, 552, 96, 45, (255, 255, 255), (222, 236, 255), outline=GOLD, width=4.5)
    d = ImageDraw.Draw(img)
    ell(d, 64, 52, 21, 21, fill=rgba(PARROT))
    ell(d, 58, 46, 6, 6, fill=rgba((232, 255, 210)))
    d.text((round(sc(102)), round(sc(53))), "CHARGING", font=pfont(52), fill=rgba(NAVY), anchor="lm")
    poly(d, [(512, 24), (482, 56), (501, 56), (490, 82), (524, 48), (505, 48), (516, 24)], rgba(GOLD_DEEP))
    save_image(img, "chip_charging.png", (560, 110))


def make_pulse_ring():
    img = new_image(900, 900)
    cx = cy = 450
    layer(img, lambda d: ell(d, cx, cy, 350, 350, outline=rgba(GOLD, 220), width=20), blur=12)
    d = ImageDraw.Draw(img)
    ell(d, cx, cy, 350, 350, outline=rgba(GOLD_LIGHT), width=12)
    ell(d, cx, cy, 322, 322, outline=rgba(CYAN, 210), width=5)
    ell(d, cx, cy, 392, 392, outline=rgba(GOLD, 80), width=4)
    save_image(img, "pulse_ring.png", (900, 900))


# ============================================================ S2 assets
def make_plug():
    """Chunky white adapter with gold pins + cable stub."""
    img = new_image(220, 300)
    for x0, x1, y0, y1 in ((70, 88, 26, 104), (132, 150, 26, 104), (101, 119, 10, 104)):
        grad_rrect(img, x0, y0, x1, y1, 7, (255, 236, 160), (212, 148, 28), outline=GOLD_DEEP, width=3)
    d = ImageDraw.Draw(img)
    line(d, [(110, 256), (110, 302)], rgba(NAVY_DEEP), 28)
    line(d, [(110, 256), (110, 302)], rgba(BLUE), 17)
    line(d, [(110, 258), (110, 300)], rgba((140, 190, 255)), 4)
    layer(img, lambda dd: rrect(dd, 46, 98, 186, 284, 44, fill=rgba((4, 14, 40), 100)), blur=10)
    grad_rrect(img, 40, 92, 180, 270, 42, (255, 255, 255), (212, 228, 255), outline=NAVY, width=6)
    layer(img, lambda dd: rrect(dd, 54, 102, 166, 146, 18, fill=rgba(WHITE, 180)), blur=4)
    d = ImageDraw.Draw(img)
    rrect(d, 54, 168, 166, 184, 8, fill=rgba(BLUE))
    grad_rrect(img, 86, 204, 134, 244, 14, (255, 224, 130), (255, 190, 50), outline=GOLD_DEEP, width=2.5)
    save_image(img, "plug.png", (220, 300))


def make_spark_dot():
    img = new_image(96, 96)
    layer(img, lambda d: ell(d, 48, 48, 42, 42, fill=rgba(GOLD, 170)), blur=10)
    layer(img, lambda d: ell(d, 48, 48, 24, 24, fill=rgba((255, 240, 180), 235)), blur=4)
    d = ImageDraw.Draw(img)
    ell(d, 48, 48, 13, 13, fill=rgba((255, 252, 235)))
    save_image(img, "spark_dot.png", (96, 96))


# ============================================================ S3 assets
def _coil_art(glow: bool, name: str):
    """Gold-copper technical spiral (no food look) with two terminal pads."""
    img = new_image(600, 600)
    cx, cy = 300, 276
    layer(img, lambda d: ell(d, cx, cy, 220, 220, fill=rgba(GOLD, 76 if glow else 50)), blur=30)
    if glow:
        layer(img, lambda d: line(d, spiral(cx, cy, 46, 222, 4.5, 340), rgba(GOLD_LIGHT, 200), 54), blur=16)
    layer(img, lambda d: ell(d, cx, cy + 22, 166, 166, fill=rgba((8, 20, 50), 125)), blur=14)
    d = ImageDraw.Draw(img)
    for px, py, ex, ey in ((110, 530, 148, 438), (490, 530, 452, 438)):
        lead = [(px, py - 16), (px, py - 54), (ex, ey)]
        line(d, lead, rgba(COPPER_DEEP), 24)
        line(d, lead, rgba(COPPER), 14)
        line(d, [(p[0] - 2, p[1] - 3) for p in lead], rgba(COPPER_LIGHT), 4)
        ell(d, px, py, 23, 23, fill=rgba(GOLD), outline=rgba(COPPER_DEEP), width=4)
        ell(d, px - 6, py - 6, 6, 6, fill=rgba((255, 246, 214)))
    pts = spiral(cx, cy, 46, 222, 4.5, 340)
    line(d, pts, rgba(COPPER_DEEP), 30)
    line(d, pts, rgba(COPPER), 20)
    line(d, pts, rgba(COPPER_LIGHT), 7)
    hl = spiral(cx - 3, cy - 4, 48, 220, 4.5, 340)
    layer(img, lambda dd: line(dd, hl[:110], rgba(WHITE, 215 if glow else 160), 4.5), blur=1.0)
    ell(d, cx, cy, 15, 15, fill=rgba(GOLD), outline=rgba(COPPER_DEEP), width=3.5)
    save_image(img, name, (600, 600))


def make_coil_glow():
    _coil_art(True, "coil_glow.png")


def make_coil_copper():
    _coil_art(False, "coil_copper.png")


def make_ac_wave():
    img = new_image(360, 140)
    pts = [(24 + i * (312 / 79), 70 - math.sin(i / 79 * 2.5 * 2 * math.pi) * 34) for i in range(80)]
    layer(img, lambda d: line(d, pts, rgba(CYAN, 160), 26), blur=6)
    d = ImageDraw.Draw(img)
    line(d, [(p[0], p[1]) for p in pts], rgba(WHITE), 20)
    line(d, pts, rgba(BLUE), 12)
    line(d, [(p[0] - 1, p[1] - 2) for p in pts], rgba(CYAN), 3.5)
    poly(d, [(4, 70), (38, 44), (38, 96)], rgba(WHITE))
    poly(d, [(17, 70), (38, 53), (38, 87)], rgba(BLUE))
    poly(d, [(356, 70), (322, 44), (322, 96)], rgba(WHITE))
    poly(d, [(343, 70), (322, 53), (322, 87)], rgba(BLUE))
    save_image(img, "ac_wave.png", (360, 140))


def make_wave_dc():
    img = new_image(360, 140)
    layer(img, lambda d: line(d, [(24, 70), (298, 70)], rgba(GOLD, 170), 26), blur=6)
    d = ImageDraw.Draw(img)
    line(d, [(24, 70), (298, 70)], rgba(WHITE), 21)
    line(d, [(24, 70), (298, 70)], rgba(GOLD), 13)
    line(d, [(28, 67), (292, 67)], rgba(GOLD_LIGHT), 3.5)
    poly(d, [(354, 70), (300, 38), (300, 102)], rgba(WHITE))
    poly(d, [(345, 70), (306, 47), (306, 93)], rgba(GOLD))
    ell(d, 24, 70, 12, 12, fill=rgba(GOLD), outline=rgba(WHITE), width=4)
    save_image(img, "wave_dc.png", (360, 140))


def make_arrow_right():
    img = new_image(200, 120)
    layer(img, lambda d: poly(d, [(16, 48), (122, 48), (122, 16), (190, 60), (122, 104), (122, 72), (16, 72)],
                              rgba(NAVY, 110)), blur=7)
    d = ImageDraw.Draw(img)
    poly(d, [(10, 42), (116, 42), (116, 8), (192, 60), (116, 112), (116, 78), (10, 78)], rgba(WHITE))
    poly(d, [(24, 49), (124, 49), (124, 22), (174, 60), (124, 98), (124, 71), (24, 71)], rgba(GOLD))
    layer(img, lambda dd: line(dd, [(34, 55), (118, 55)], rgba((255, 246, 200), 210), 4))
    save_image(img, "arrow_right.png", (200, 120))


# ============================================================ S4 assets
def make_pad_top():
    img = new_image(320, 320)
    cx = cy = 160
    layer(img, lambda d: ell(d, cx, cy + 9, 146, 142, fill=rgba((3, 10, 30), 130)), blur=12)
    d = ImageDraw.Draw(img)
    ell(d, cx, cy, 150, 150, fill=rgba(NAVY_DEEP), outline=rgba((90, 130, 220)), width=4)
    ell(d, cx, cy, 140, 140, fill=rgba((18, 42, 100)))
    layer(img, lambda dd: arc(dd, cx, cy, 134, 134, 198, 262, rgba((150, 190, 255), 200), 5), blur=1.2)
    layer(img, lambda dd: ell(dd, cx, cy, 117, 117, outline=rgba(CYAN, 220), width=14), blur=8)
    d = ImageDraw.Draw(img)
    ell(d, cx, cy, 117, 117, outline=rgba(CYAN), width=7)
    ell(d, cx, cy, 106, 106, fill=rgba((8, 22, 56)), outline=rgba((60, 110, 200)), width=2.5)
    pts = spiral(cx, cy, 14, 88, 4.2, 260)
    line(d, pts, rgba(COPPER_DEEP), 15)
    line(d, pts, rgba(COPPER), 9.5)
    line(d, pts, rgba(COPPER_LIGHT), 3.5)
    ell(d, cx, cy, 12, 12, fill=rgba(GOLD), outline=rgba(COPPER_DEEP), width=3)
    layer(img, lambda dd: ell(dd, cx + 100, cy + 100, 15, 15, fill=rgba(GOLD, 210)), blur=6)
    d = ImageDraw.Draw(img)
    ell(d, cx + 100, cy + 100, 10, 10, fill=rgba(GOLD), outline=rgba(WHITE), width=2.5)
    save_image(img, "pad_top.png", (320, 320))


def make_field_rings():
    """Neon concentric rings (the 'field halo' behind the pad in S4)."""
    img = new_image(900, 900)
    cx = cy = 450
    layer(img, lambda d: [ell(d, cx, cy, r, r, outline=rgba(col, a), width=w) for r, col, a, w in
                          ((358, GOLD, 210, 22), (296, CYAN, 200, 18), (228, GOLD_LIGHT, 170, 16),
                           (168, CYAN, 170, 14))], blur=12)
    d = ImageDraw.Draw(img)
    for r, col, a, w in ((430, CYAN, 190, 7), (358, GOLD, 255, 11), (296, CYAN, 230, 6),
                         (228, GOLD_LIGHT, 210, 5), (168, CYAN, 190, 4)):
        ell(d, cx, cy, r, r, outline=rgba(col, a), width=w)
    for i in range(30):
        a = 2 * math.pi * i / 30
        big = i % 5 == 0
        ell(d, cx + math.cos(a) * 406, cy + math.sin(a) * 406, 7 if big else 3.6, 7 if big else 3.6,
            fill=rgba(GOLD_LIGHT if big else CYAN, 220))
    save_image(img, "field_rings.png", (900, 900))


def make_field_loops():
    """Smooth glowing blue loops with gold core + circulating arrowheads."""
    img = new_image(760, 520)
    cx, cy = 380, 260
    specs = [(340, 218, 10.5), (252, 158, 9), (160, 96, 8)]
    layer(img, lambda d: [ell(d, cx, cy, rx, ry, outline=rgba(CYAN, 210), width=w + 14) for rx, ry, w in specs], blur=14)
    layer(img, lambda d: ell(d, cx, cy, 70, 44, fill=rgba(GOLD, 215)), blur=16)
    def loops(d):
        for rx, ry, w in specs:
            ell(d, cx, cy, rx, ry, outline=rgba((10, 44, 130), 255), width=w + 5)
            ell(d, cx, cy, rx, ry, outline=rgba(BLUE, 255), width=w)
            ell(d, cx, cy, rx, ry, outline=rgba(CYAN, 235), width=max(2.5, w - 6.0))
            poly(d, [(cx + rx - 17, cy - 26), (cx + rx + 17, cy - 26), (cx + rx, cy + 6)], rgba(CYAN))
            poly(d, [(cx - rx - 17, cy + 26), (cx - rx + 17, cy + 26), (cx - rx, cy - 6)], rgba(CYAN))
    layer(img, loops)
    save_image(img, "field_loops.png", (760, 520))


# ============================================================ S5 assets
def make_layer_back():
    """Frosted-glass back cover with camera island (bottom of the stack)."""
    img = new_image(600, 150)
    rrect(ImageDraw.Draw(img), 6, 10, 594, 146, 42, fill=rgba((6, 18, 48)), outline=rgba((4, 12, 34)), width=5)
    grad_rrect(img, 6, 4, 594, 132, 42, (36, 78, 192), (12, 36, 96), outline=(150, 190, 255), width=5)
    layer(img, lambda dd: line(dd, [(46, 17), (420, 17)], rgba(WHITE, 140), 4), blur=1.2)
    grad_rrect(img, 462, 26, 560, 114, 24, (20, 40, 92), (8, 20, 48), outline=(110, 150, 230), width=3)
    d = ImageDraw.Draw(img)
    for lx, ly in ((492, 52), (530, 52), (492, 88)):
        ell(d, lx, ly, 13, 13, fill=rgba((8, 18, 42)), outline=rgba((110, 150, 230)), width=3)
        ell(d, lx - 4, ly - 4, 4, 4, fill=rgba((140, 190, 255)))
    ell(d, 530, 88, 7, 7, fill=rgba(GOLD))
    save_image(img, "layer_back.png", (600, 150))


def make_layer_battery():
    """Frosted-glass battery layer: capsule cells + charge chip + gold bolt."""
    img = new_image(600, 150)
    rrect(ImageDraw.Draw(img), 6, 10, 594, 146, 42, fill=rgba((150, 176, 222)), outline=rgba((70, 96, 150)), width=5)
    grad_rrect(img, 6, 4, 594, 132, 42, (255, 255, 255), (216, 232, 255), outline=(90, 120, 180), width=5)
    rrect(ImageDraw.Draw(img), 46, 40, 392, 114, 24, fill=rgba((222, 236, 255)), outline=rgba(NAVY), width=6)
    rrect(ImageDraw.Draw(img), 392, 62, 416, 92, 8, fill=rgba(NAVY))
    for x0 in (66, 160, 254):
        grad_rrect(img, x0, 52, x0 + 84, 102, 14, (164, 240, 114), PARROT, outline=(84, 170, 60), width=2.5)
        layer(img, lambda dd, x0=x0: rrect(dd, x0 + 8, 58, x0 + 76, 68, 5, fill=rgba(WHITE, 150)))
    d = ImageDraw.Draw(img)
    poly(d, [(372, 48), (340, 78), (358, 78), (346, 106), (384, 72), (364, 72), (376, 48)], rgba(GOLD_DEEP))
    grad_rrect(img, 446, 44, 528, 108, 16, (34, 60, 130), (10, 24, 60), outline=(120, 150, 230), width=3)
    d = ImageDraw.Draw(img)
    for k in range(4):
        x = 462 + k * 16
        line(d, [(x, 44), (x, 30)], rgba(GOLD), 5)
        line(d, [(x, 108), (x, 122)], rgba(GOLD), 5)
    layer(img, lambda dd: ell(dd, 487, 76, 12, 12, fill=rgba(CYAN, 220)), blur=5)
    d = ImageDraw.Draw(img)
    ell(d, 487, 76, 6, 6, fill=rgba(CYAN))
    rrect(d, 424, 64, 438, 88, 5, fill=rgba((150, 176, 226)))
    save_image(img, "layer_battery.png", (600, 150))


def make_layer_coil():
    """Frosted-glass receiver-coil layer with glowing gold spiral bay."""
    img = new_image(600, 150)
    rrect(ImageDraw.Draw(img), 6, 10, 594, 146, 42, fill=rgba((150, 176, 222)), outline=rgba((70, 96, 150)), width=5)
    grad_rrect(img, 6, 4, 594, 132, 42, (255, 255, 255), (216, 232, 255), outline=(90, 120, 180), width=5)
    layer(img, lambda dd: ell(dd, 300, 72, 98, 54, fill=rgba(GOLD, 200)), blur=12)
    for x0, x1 in ((40, 196), (404, 560)):
        grad_rrect(img, x0, 42, x1, 102, 18, (240, 246, 255), (206, 224, 255), outline=(150, 176, 226), width=2.5)
        for k in range(4):
            ell(ImageDraw.Draw(img), x0 + 24 + k * 36, 72, 6.5, 6.5, fill=rgba(GOLD))
    d = ImageDraw.Draw(img)
    ell(d, 300, 72, 86, 50, fill=rgba((8, 22, 56)), outline=rgba(GOLD), width=5)
    pts = spiral(300, 72, 14, 68, 3.4, 220)
    line(d, pts, rgba(COPPER_DEEP), 12)
    line(d, pts, rgba(COPPER), 7.5)
    line(d, pts, rgba(COPPER_LIGHT), 3)
    save_image(img, "layer_coil.png", (600, 150))


def make_layer_frame():
    """Mid-frame chassis (dark metal with gold side keys)."""
    img = new_image(600, 150)
    rrect(ImageDraw.Draw(img), 6, 10, 594, 146, 42, fill=rgba((8, 20, 50)), outline=rgba((4, 12, 34)), width=5)
    grad_rrect(img, 6, 4, 594, 132, 42, (54, 84, 158), (16, 34, 80), outline=(140, 176, 250), width=5)
    layer(img, lambda dd: line(dd, [(46, 17), (420, 17)], rgba(WHITE, 140), 4), blur=1.2)
    grad_rrect(img, 24, 18, 576, 118, 28, (26, 48, 104), (8, 20, 48), outline=(90, 120, 200), width=3)
    d = ImageDraw.Draw(img)
    rrect(d, 284, 12, 316, 28, 6, fill=rgba(NAVY_DEEP))
    for x0 in (14, 578):
        rrect(d, x0, 52, x0 + 8, 88, 4, fill=rgba(GOLD))
    ell(d, 300, 68, 9, 9, fill=rgba((60, 90, 160)))
    save_image(img, "layer_frame.png", (600, 150))


def make_layer_screen():
    """Top-most frosted display layer with blue screen + status glyphs."""
    img = new_image(600, 150)
    rrect(ImageDraw.Draw(img), 6, 10, 594, 146, 42, fill=rgba((150, 176, 222)), outline=rgba((70, 96, 150)), width=5)
    grad_rrect(img, 6, 4, 594, 132, 42, (255, 255, 255), (218, 232, 255), outline=(100, 128, 186), width=5)
    grad_rrect(img, 24, 16, 576, 120, 28, (38, 116, 255), (12, 42, 124), outline=(140, 180, 255), width=3)
    layer(img, lambda dd: rrect(dd, 36, 22, 560, 70, 22, fill=rgba(WHITE, 34)), blur=8)
    d = ImageDraw.Draw(img)
    rrect(d, 50, 36, 124, 50, 7, fill=rgba(WHITE, 225))
    for x, col in ((168, GOLD), (208, PARROT), (248, WHITE), (288, HEAT_LIGHT)):
        rrect(d, x, 36, x + 28, 64, 9, fill=rgba(col))
    rrect(d, 452, 34, 548, 64, 12, fill=rgba((12, 34, 92), 160), outline=rgba(WHITE), width=3)
    rrect(d, 457, 39, 512, 59, 7, fill=rgba(PARROT))
    rrect(d, 550, 42, 561, 56, 4, fill=rgba(WHITE))
    rrect(d, 268, 100, 332, 110, 5, fill=rgba(WHITE, 170))
    rrect(d, 50, 78, 190, 88, 5, fill=rgba(WHITE, 120))
    rrect(d, 50, 96, 140, 104, 4, fill=rgba(WHITE, 70))
    save_image(img, "layer_screen.png", (600, 150))


# ============================================================ S8 assets
def _phone_coil_src():
    """Top-down phone back with the gold receiver coil; returns 2x 340 canvas."""
    img = new_image(340, 340)
    layer(img, lambda d: rrect(d, 16, 24, 328, 336, 60, fill=rgba((3, 10, 30), 130)), blur=14)
    grad_rrect(img, 8, 8, 332, 332, 60, (30, 58, 130), (8, 20, 50), outline=(120, 156, 240), width=4.5)
    d = ImageDraw.Draw(img)
    rrect(d, 22, 22, 318, 318, 48, outline=rgba((70, 108, 200), 160), width=2.5)
    cx = cy = 176
    ell(d, cx, cy, 112, 112, fill=rgba((8, 22, 56)), outline=rgba(BLUE), width=5)
    ell(d, cx, cy, 100, 100, outline=rgba(CYAN, 70), width=4)
    pts = spiral(cx, cy, 18, 94, 4.2, 280)
    line(d, pts, rgba(COPPER_DEEP), 16)
    line(d, pts, rgba(COPPER), 10.5)
    line(d, pts, rgba(COPPER_LIGHT), 3.8)
    ell(d, cx, cy, 12, 12, fill=rgba(GOLD), outline=rgba(COPPER_DEEP), width=3)
    grad_rrect(img, 28, 28, 100, 100, 24, (22, 40, 90), (8, 18, 44), outline=(110, 140, 215), width=2.5)
    d = ImageDraw.Draw(img)
    for lx, ly in ((48, 48), (80, 48), (48, 80)):
        ell(d, lx, ly, 11, 11, fill=rgba((10, 20, 44)), outline=rgba((80, 110, 190)), width=2.5)
        ell(d, lx - 3, ly - 3, 3.5, 3.5, fill=rgba((120, 170, 255)))
    ell(d, 80, 80, 6, 6, fill=rgba(GOLD))
    return img


def make_phone_coil_top():
    save_image(_phone_coil_src(), "phone_coil_top.png", (340, 340))


def make_phone_coil_tilt():
    """Pre-rotated (-15 deg) copy of the phone-coil sprite for the misaligned beat."""
    src = _phone_coil_src()
    rot = src.rotate(-15, resample=Image.Resampling.BICUBIC, expand=True)
    out = new_image(520, 520)
    out.alpha_composite(rot, (round((sc(520) - rot.width) / 2), round((sc(520) - rot.height) / 2)))
    save_image(out, "phone_coil_tilt.png", (520, 520))


def make_heat_waves():
    img = new_image(320, 240)
    def draw(d, wm=1.0, a=255, core=False):
        for x, col in ((92, HEAT_LIGHT), (160, HEAT), (228, HEAT_LIGHT)):
            pts = wavy(x, 220, 26, 14, 2.2, 46)
            line(d, pts, rgba(col, a), 15 * wm)
            if core:
                line(d, [(p[0] - 1, p[1]) for p in pts], rgba((255, 236, 214), 220), 4.5)
    layer(img, lambda d: draw(d, 1.6, 150), blur=9)
    draw(ImageDraw.Draw(img), 1.0, 255, True)
    save_image(img, "heat_waves.png", (320, 240))


# ============================================================ S6 assets
def _card_base(W, H, fill=(255, 255, 255, 248), outline=(196, 212, 240), radius=30):
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 18, W - 4, H - 2, radius, fill=rgba((8, 24, 60), 90)), blur=10)
    d = ImageDraw.Draw(img)
    rrect(d, 6, 6, W - 6, H - 10, radius, fill=rgba(fill), outline=rgba(outline), width=3.5)
    return img


def make_card_wifi():
    W, H = 310, 250
    img = _card_base(W, H)
    d = ImageDraw.Draw(img)
    cx = 155
    for r in (76, 53, 30):
        arc(d, cx, 148, r, r, 225, 315, rgba(BLUE), 13)
    ell(d, cx, 146, 10, 10, fill=rgba(BLUE_DEEP))
    ptext(d, cx, 206, "Wi-Fi", 40, INK)
    rrect(d, 38, H - 30, W - 38, H - 18, 6, fill=rgba(BLUE))
    save_image(img, "card_wifi.png", (round(W * 2), round(H * 2)))


def make_card_bluetooth():
    W, H = 310, 250
    img = _card_base(W, H)
    d = ImageDraw.Draw(img)
    col = rgba(BLUE)
    line(d, [(155, 46), (155, 166)], col, 11)
    line(d, [(155, 46), (196, 82), (155, 112)], col, 11)
    line(d, [(155, 112), (196, 144), (155, 166)], col, 11)
    line(d, [(155, 84), (114, 48)], col, 11)
    line(d, [(155, 144), (114, 166)], col, 11)
    ptext(d, 155, 206, "Bluetooth", 35, INK)
    rrect(d, 38, H - 30, W - 38, H - 18, 6, fill=rgba(BLUE_DEEP))
    save_image(img, "card_bluetooth.png", (round(W * 2), round(H * 2)))


def make_card_air():
    W, H = 310, 250
    img = _card_base(W, H)
    d = ImageDraw.Draw(img)
    bolt = [(174, 44), (116, 116), (150, 116), (134, 172), (200, 96), (162, 96), (184, 44)]
    layer(img, lambda dd: poly(dd, [(p[0] + 4, p[1] + 6) for p in bolt], rgba((8, 24, 60), 80)), blur=5)
    poly(d, bolt, rgba(HEAT_LIGHT))
    layer(img, lambda dd: poly(dd, [(p[0] - 5, p[1] - 3) for p in bolt], rgba((255, 214, 120), 190)), blur=3)
    paste_gdi(img, "हवा में बिजली?", 155, 206, 38, "#18243B")
    rrect(d, 38, H - 30, W - 38, H - 18, 6, fill=rgba(HEAT))
    save_image(img, "card_air.png", (round(W * 2), round(H * 2)))


def make_cross():
    W = H = 200
    img = new_image(W, H)
    layer(img, lambda d: [line(d, [(58, 58), (142, 142)], rgba((8, 20, 50), 120), 46),
                          line(d, [(142, 58), (58, 142)], rgba((8, 20, 50), 120), 46)], blur=8)
    d = ImageDraw.Draw(img)
    segs = [[(56, 56), (144, 144)], [(144, 56), (56, 144)]]
    for seg in segs:
        line(d, seg, rgba(WHITE), 46)
    for x, y in [(56, 56), (144, 144), (144, 56), (56, 144)]:
        ell(d, x, y, 23, 23, fill=rgba(WHITE))
    for seg in segs:
        line(d, seg, rgba(HEAT), 28)
    for x, y in [(56, 56), (144, 144), (144, 56), (56, 144)]:
        ell(d, x, y, 14, 14, fill=rgba(HEAT))
    save_image(img, "cross.png", (200, 200))


def make_card_field():
    W, H = 760, 400
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 14, 22, W - 4, H - 2, 38, fill=rgba((8, 24, 60), 120)), blur=16)
    grad_rrect(img, 6, 6, W - 6, H - 10, 36, (28, 116, 255), (10, 44, 132), outline=(57, 223, 255), width=5)
    d = ImageDraw.Draw(img)
    rrect(d, 22, 22, W - 22, H - 26, 26, outline=rgba((255, 255, 255, 50)), width=3)
    cx, cy = 186, 156
    layer(img, lambda dd: [ell(dd, cx, cy, rx, ry, outline=rgba(CYAN, 200), width=20)
                           for rx, ry in ((104, 64), (76, 46), (48, 28))], blur=10)
    d = ImageDraw.Draw(img)
    for rx, ry, w in ((104, 64, 7), (76, 46, 6), (48, 28, 5)):
        ell(d, cx, cy, rx, ry, outline=rgba(CYAN), width=w)
    ell(d, cx, cy, 15, 15, fill=rgba(GOLD), outline=rgba(WHITE), width=3)
    ptext(d, 532, 102, "MAGNETIC", 60, WHITE)
    ptext(d, 532, 182, "FIELD", 88, GOLD)
    layer(img, lambda dd: line(dd, [(64, 282), (696, 282)], rgba((255, 255, 255), 70), 3))
    paste_gdi(img, "दिखता नहीं, पर असली है", 380, 330, 46, "#FFE08A")
    save_image(img, "card_field.png", (round(W * 2), round(H * 2)))


# ============================================================ S7 assets
def make_chip_circuit():
    """Glossy navy chip module on a teal PCB tray with gold traces."""
    W, H = 400, 360
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 28, 150, 380, 356, 44, fill=rgba((4, 14, 40), 120)), blur=14)
    # PCB tray
    grad_rrect(img, 26, 118, 374, 342, 36, (16, 60, 132), (8, 26, 70), outline=(90, 130, 220), width=5)
    d = ImageDraw.Draw(img)
    for pts in ([(62, 188), (108, 188), (108, 228), (142, 228)], [(62, 280), (108, 280), (108, 250), (142, 250)],
                [(258, 228), (296, 228), (296, 190), (338, 190)], [(258, 250), (310, 250), (310, 288), (338, 288)]):
        line(d, pts, rgba(GOLD, 210), 5.5)
        ell(d, pts[0][0], pts[0][1], 8, 8, fill=rgba(GOLD))
        ell(d, pts[-1][0], pts[-1][1], 8, 8, outline=rgba(GOLD_LIGHT), width=3)
    # chip body
    for k in range(5):
        x = 168 + k * 16
        line(d, [(x, 160), (x, 146)], rgba(GOLD), 5)
        line(d, [(x, 300), (x, 314)], rgba(GOLD), 5)
    grad_rrect(img, 146, 158, 258, 302, 18, (32, 46, 92), (10, 18, 42), outline=(130, 160, 240), width=4)
    d = ImageDraw.Draw(img)
    rrect(d, 160, 172, 244, 288, 12, outline=rgba((90, 120, 200), 150), width=2.5)
    layer(img, lambda dd: ell(dd, 202, 230, 30, 30, fill=rgba(CYAN, 170)), blur=11)
    d = ImageDraw.Draw(img)
    ell(d, 202, 230, 19, 19, fill=rgba(CYAN), outline=rgba(WHITE), width=3)
    poly(d, [(212, 184), (186, 224), (202, 224), (190, 256), (222, 212), (206, 212), (218, 184)], rgba(GOLD_LIGHT))
    # corner status LEDs
    for x, y, col in ((56, 146, PARROT), (344, 146, CYAN), (60, 318, GOLD)):
        layer(img, lambda dd, x=x, y=y, col=col: ell(dd, x, y, 14, 14, fill=rgba(col, 200)), blur=6)
        ell(ImageDraw.Draw(img), x, y, 8, 8, fill=rgba(col), outline=rgba(WHITE), width=2)
    save_image(img, "chip_circuit.png", (400, 360))


def _battery_shell(img, fill_frac: float, liquid_top, liquid_bottom):
    """Vertical glossy battery capsule; fill_frac 0..1 fills from bottom."""
    W, H = 300, 420
    d = ImageDraw.Draw(img)
    # cap
    grad_rrect(img, 104, 14, 196, 56, 14, (255, 232, 160), (214, 150, 30), outline=GOLD_DEEP, width=4)
    # body
    grad_rrect(img, 46, 52, 254, 404, 44, (255, 255, 255), (214, 228, 250), outline=NAVY, width=8)
    d = ImageDraw.Draw(img)
    # inner well
    rrect(d, 68, 74, 232, 382, 26, fill=rgba((16, 34, 74)), outline=rgba((90, 120, 190)), width=3.5)
    # liquid
    x0, x1 = 76, 224
    y_top = 374 - (374 - 84) * fill_frac
    tile = new_image(W, H)
    # build gradient tile in the fill region only
    gl = Image.new("RGBA", (round(sc(x1 - x0)), round(sc(374 - 84))), (0, 0, 0, 0))
    gh = gl.height
    ys = np.linspace(0, 1, gh, dtype=np.float32)[:, None, None]
    a = np.array(liquid_top, dtype=np.float32)
    b = np.array(liquid_bottom, dtype=np.float32)
    col = np.clip(a * (1 - ys) + b * ys, 0, 255).astype(np.uint8)
    arr = np.repeat(col, gl.width, axis=1)
    gl = Image.fromarray(arr, "RGB").convert("RGBA")
    yb = round(sc(374))
    yt = round(sc(y_top))
    tile.alpha_composite(gl.crop((0, 0, gl.width, max(1, yb - yt))), (round(sc(x0)), yt))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (round(sc(68)), round(sc(74)), round(sc(232)), round(sc(382))),
        radius=round(sc(26)), fill=255)
    tile.putalpha(Image.composite(tile.getchannel("A"), Image.new("L", img.size, 0), mask))
    img.alpha_composite(tile)
    d = ImageDraw.Draw(img)
    if fill_frac > 0.02:
        ell(d, 150, y_top, 74, 12, fill=rgba((*liquid_top, 235)))
        layer(img, lambda dd: line(dd, [(90, 100), (90, 360)], rgba(WHITE, 90), 8), blur=2)
    # gloss
    layer(img, lambda dd: rrect(dd, 60, 68, 84, 340, 12, fill=rgba(WHITE, 46)), blur=4)


def make_battery_capsule():
    img = new_image(300, 420)
    layer(img, lambda d: rrect(d, 44, 68, 262, 416, 46, fill=rgba((4, 14, 40), 110)), blur=16)
    _battery_shell(img, 0.10, HEAT_LIGHT, HEAT)
    save_image(img, "battery_capsule.png", (300, 420))


def make_battery_full():
    img = new_image(300, 420)
    _battery_shell(img, 0.86, (196, 250, 130), PARROT)
    d = ImageDraw.Draw(img)
    layer(img, lambda dd: ell(dd, 150, 232, 62, 62, fill=rgba(GOLD, 190)), blur=18)
    d = ImageDraw.Draw(img)
    poly(d, [(162, 178), (112, 240), (142, 240), (126, 292), (184, 222), (154, 222), (172, 178)], rgba(WHITE))
    poly(d, [(158, 190), (124, 234), (146, 234), (134, 274), (170, 224), (150, 224), (162, 190)], rgba(GOLD_LIGHT))
    save_image(img, "battery_full.png", (300, 420))


def make_heat_chip():
    W, H = 280, 100
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 16, W - 10, H - 4, 46, fill=rgba((90, 24, 14), 80)), blur=9)
    d = ImageDraw.Draw(img)
    rrect(d, 6, 6, W - 8, H - 10, 44, fill=rgba((255, 244, 236, 250)), outline=rgba(HEAT), width=4.5)
    for i, sx in enumerate((46, 60, 74)):
        pts = wavy(sx, 74, 22, 6, 1.25, 24)
        line(d, pts, rgba(HEAT if i != 1 else HEAT_LIGHT), 7)
    ptext(d, 180, 45, "HEAT", 42, HEAT)
    save_image(img, "chip_heat.png", (round(W * 2), round(H * 2)))


# ============================================================ S9 assets
def _heart_pts(cx, cy, s, n=260):
    """Parametric heart outline -> 2x pixel points (top lobes first, tip last)."""
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        x = cx + s * 16.0 * math.sin(t) ** 3
        y = cy - s * (13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
                      - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((sc(x), sc(y)))
    return pts


def _heart_mask(size, cx, cy, s):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(_heart_pts(cx, cy, s), fill=255)
    return mask


def make_like_heart():
    """Glossy coral-red Like heart (CTA), white rim + soft glow + spec highlights."""
    W = H = 260
    cx, cy, s = 130, 114, 6.4
    img = new_image(W, H)
    # soft dark halo so the heart pops on navy / teal / pad rim
    layer(img, lambda d: d.polygon(_heart_pts(cx, cy + 8, s * 1.02), fill=rgba((8, 12, 44), 130)),
          blur=12)
    # white rim with a faint warm glow
    layer(img, lambda d: d.polygon(_heart_pts(cx, cy, s * 1.075), fill=rgba(WHITE, 235)), blur=3.5)
    d = ImageDraw.Draw(img)
    d.polygon(_heart_pts(cx, cy, s * 1.075), fill=rgba(WHITE))
    # vertical rosy gradient fill, clipped to the heart shape
    top, bot = (255, 128, 112), (228, 36, 92)
    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ga = np.zeros((img.height, img.width, 4), dtype=np.uint8)
    ys = np.linspace(0.0, 1.0, img.height, dtype=np.float32)[:, None]
    for k in range(3):
        ga[:, :, k] = (top[k] * (1.0 - ys) + bot[k] * ys).astype(np.uint8)
    ga[:, :, 3] = 255
    grad = Image.fromarray(ga, "RGBA")
    mask = _heart_mask(img.size, cx, cy, s)
    grad.putalpha(mask)
    img.alpha_composite(grad)
    # gloss layers clipped to the heart
    gloss = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    gd.ellipse((sc(cx - 86), sc(cy - 56), sc(cx + 8), sc(cy - 8)), fill=rgba(WHITE, 150))
    gd.ellipse((sc(cx - 68), sc(cy - 44), sc(cx - 26), sc(cy - 28)), fill=rgba(WHITE, 235))
    gd.ellipse((sc(cx + 44), sc(cy - 30), sc(cx + 78), sc(cy + 12)), fill=rgba(WHITE, 70))
    gloss = gloss.filter(ImageFilter.GaussianBlur(sc(5)))
    gloss.putalpha(Image.composite(gloss.getchannel("A"), Image.new("L", img.size, 0), mask))
    img.alpha_composite(gloss)
    save_image(img, "like_heart.png", (W * 2, H * 2))


def make_like_ring():
    """Tap ripple ring that expands from the heart like a like-button press."""
    W = H = 300
    img = new_image(W, H)
    layer(img, lambda d: ell(d, 150, 150, 112, 112, outline=rgba(WHITE, 210), width=10), blur=6)
    d = ImageDraw.Draw(img)
    ell(d, 150, 150, 112, 112, outline=rgba(WHITE, 245), width=8)
    ell(d, 150, 150, 126, 126, outline=rgba((255, 196, 206), 130), width=4)
    ell(d, 150, 150, 98, 98, outline=rgba((255, 214, 222), 110), width=3)
    save_image(img, "like_ring.png", (W * 2, H * 2))


def make_like_spark():
    """Small 4-point sparkle for the heart pop."""
    W = H = 120
    img = new_image(W, H)
    layer(img, lambda d: star4(d, 60, 60, 44, rgba(WHITE, 220)), blur=7)
    d = ImageDraw.Draw(img)
    star4(d, 60, 60, 38, rgba(WHITE))
    star4(d, 60, 60, 15, rgba(GOLD_LIGHT))
    save_image(img, "like_spark.png", (W * 2, H * 2))


def make_subscribe_chip():
    """Glossy gold Subscribe button (bell icon + SUBSCRIBE) for the CTA."""
    W, H = 520, 120
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 22, W - 8, H - 4, 54, fill=rgba((4, 10, 34), 150)), blur=12)
    layer(img, lambda d: rrect(d, 8, 8, W - 8, H - 18, 52, outline=rgba(GOLD_LIGHT, 200), width=10),
          blur=8)
    grad_rrect(img, 4, 4, W - 8, H - 18, 52, (255, 238, 158), (255, 196, 52),
               outline=GOLD_DEEP, width=4.5)
    # inner top gloss
    layer(img, lambda d: rrect(d, 26, 12, W - 30, 48, 24, fill=rgba(WHITE, 105)), blur=6)
    d = ImageDraw.Draw(img)
    # bell disc
    ell(d, 64, 53, 38, 38, fill=rgba(NAVY), outline=rgba(WHITE), width=4)
    ell(d, 57, 43, 9, 7, fill=rgba(WHITE, 46))
    ell(d, 64, 37, 4, 4, fill=rgba(WHITE))                       # bell knob
    poly(d, [(48, 60), (50, 48), (64, 43), (78, 48), (80, 60)], rgba(WHITE))
    rrect(d, 46, 58, 82, 64, 3, fill=rgba(WHITE))
    ell(d, 64, 68, 5, 5, fill=rgba(GOLD))                        # clapper
    # notification dot
    ell(d, 94, 24, 12, 12, fill=rgba(HEAT), outline=rgba(WHITE), width=3.5)
    # label
    d.text((round(sc(122)), round(sc(55))), "SUBSCRIBE", font=pfont(52), fill=rgba(NAVY), anchor="lm")
    # little play/arrow chevron on the right
    poly(d, [(468, 42), (486, 53), (468, 64), (468, 57), (474, 53), (468, 49)], rgba(NAVY))
    save_image(img, "chip_subscribe.png", (W * 2, H * 2))


def make_vote_chips():
    for num, label, accent, fill, name in [(1, "तार वाला", GOLD, (255, 250, 236, 248), "chip_vote1.png"),
                                           (2, "बिना तार वाला", CYAN, (236, 250, 255, 248), "chip_vote2.png")]:
        W, H = 460, 124
        img = new_image(W, H)
        layer(img, lambda d: rrect(d, 10, 16, W - 6, H - 4, 60, fill=rgba((4, 14, 40), 110)), blur=10)
        d = ImageDraw.Draw(img)
        rrect(d, 4, 4, W - 6, H - 12, 58, fill=rgba(fill), outline=rgba(accent), width=5)
        ell(d, 64, 56, 42, 42, fill=rgba(accent), outline=rgba(WHITE), width=4)
        ptext(d, 64, 55, str(num), 50, NAVY)
        paste_gdi(img, label, 274, 56, 46, "#18243B")
        save_image(img, name, (round(W * 2), round(H * 2)))


# ------------------------------------------------ Devanagari baked kickers
def render_gdi(text: str, pixel_size: float = 110, color: str = "#18243B",
               weight: str = "bold", family: str = "Nirmala UI",
               line_height: float = 1.28) -> Image.Image:
    """Shape Devanagari + Latin on Windows GDI+ and return a trimmed RGBA image."""
    if os.name != "nt":
        raise SystemExit(
            "GDI text shaping needs Windows PowerShell (Nirmala UI).\n"
            "All baked PNGs are committed in assets/images/wireless/, so on Colab/Linux "
            "just run scripts/build_wireless.py -- do not run make_wireless_assets.py there.\n"
            "To regenerate kickers/subtitles, run this script on a Windows PC.")
    with tempfile.TemporaryDirectory(prefix="ams_wireless_gdi_") as td:
        out = Path(td) / "t.png"
        spec = {
            "text": text, "pixel_size": pixel_size, "line_height": line_height,
            "color": color, "align": "center", "weight": weight,
            "font_family": family, "out_png": str(out),
            "out_json": str(Path(td) / "m.json"),
        }
        spec_path = Path(td) / "spec.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(GDI_PS1), "-SpecFile", str(spec_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if res.returncode != 0 or not out.is_file():
            raise RuntimeError(f"GDI text render failed: {res.stderr or res.stdout}")
        im = Image.open(out).convert("RGBA")
    bbox = im.getchannel("A").getbbox()
    if bbox:
        pad = 2
        im = im.crop((max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                      min(im.width, bbox[2] + pad), min(im.height, bbox[3] + pad)))
    return im


def gdi_text(text: str, out_png: Path, pixel_size: float = 128,
             color: str = "#18243B", weight: str = "bold",
             family: str = "Nirmala UI", line_height: float = 1.12) -> None:
    im = render_gdi(text, pixel_size, color, weight, family, line_height)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_png, optimize=True)
    print(f"saved: {out_png.relative_to(ROOT)} {im.size} (GDI shaped)", flush=True)


def paste_gdi(canvas: Image.Image, text: str, cx: float, cy: float, px: float,
              color: str, weight: str = "bold", family: str = "Nirmala UI",
              line_height: float = 1.22) -> None:
    """Composite a GDI-shaped line centred at logical (cx, cy) on a 2x canvas."""
    im = render_gdi(text, round(px * sc(1)), color, weight, family, line_height)
    canvas.alpha_composite(im, (round(sc(cx) - im.width / 2), round(sc(cy) - im.height / 2)))


# --------------------------------------------------------------- baked text
# Kicker colours: light plates use maroon/ink; dark plates use white / gold.
KICKERS = {
    "kicker_chitthi": ("HOW THOUGH?", 120, "#FFFFFF"),            # S1 dark
    "kicker_2coil": ("WAIT, HOW?", 120, "#FFFFFF"),               # S9 dark (hero)
    "kicker_plug_pad": ("POWER SOURCE", 112, "#6B2434"),           # S2 light
    "kicker_jalebi_coil": ("COPPER COIL", 116, "#6B2434"),         # S3 light
    "kicker_dikhta_nahi": ("INVISIBLE FIELD", 112, "#FFFFFF"),     # S4 dark
    "kicker_phone_coil": ("SECOND COIL", 116, "#087E8B"),          # S5 light
    "kicker_battery_dc": ("CONVERSION COMPLETE", 96, "#FFFFFF"),   # S7 dark
    "kicker_tedha_dheema": ("ALIGN TO CHARGE", 104, "#6B2434"),    # S8 light
    "kicker_so_induction": ("SO, THIS IS INDUCTION", 96, "#FFFFFF"),  # S9 dark (recap)
}

SUB_LINES = {
    "s1_1": "Paper बीच में है।\nफिर भी phone charge?",
    "s2_1": "Twist ये है, pad तो\nplug से connected है।",
    "s2_2": "फिर phone तक power\nबिना wire कैसे पहुँचती है?",
    "s3_1": "Pad में copper coil है।",
    "s3_2": "इसमें AC current तेज़ी से\nदिशा बदलता रहता है।",
    "s4_1": "Current बदलता है, तो आसपास\nmagnetic field भी बदलता है।",
    "s4_2": "दिखता नहीं, पर यही\nअसली तरीका है।",
    "s5_1": "Phone में दूसरी coil है।",
    "s5_2": "बदलता magnetic field उसमें\nAC current बनाता है।",
    "s5_3": "यही induction है!",
    "s6_1": "एक myth clear करें।",
    "s6_2": "Wi-Fi नहीं, Bluetooth नहीं।",
    "s6_3": "बिजली हवा में नहीं उड़ रही।\nये magnetic field का काम है।",
    "s7_1": "Coil में AC बनती है, पर\nbattery को DC चाहिए।",
    "s7_2": "Phone का circuit AC को\nDC में बदल देता है।",
    "s8_1": "Coils सही align हों,\nतो charging बेहतर होती है।",
    "s8_2": "Phone खिसके, तो charging\nघट सकती है।",
    "s8_3": "कुछ energy heat बनती है।",
    "s9_1": "तो ये है induction!",
    "s9_2": "आपका charger कौन सा है —\nतार वाला 1, बिना तार 2?",
    "s9_3": "पसंद आई तो\nlike करो, subscribe करो!",
    "s9_4": "अगली video जल्दी आ रही है!",
}


def make_kicker():
    for key, (text, px, color) in KICKERS.items():
        gdi_text(text, OUT / f"{key}.png", px, color)


def make_subtitles():
    for key, text in SUB_LINES.items():
        gdi_text(text, OUT / f"sub_{key}.png", 58, "#FFFFFF", line_height=1.34)


def make_sub_pill():
    W, H = 1000, 206
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 10, 14, W - 8, H - 8, 46, fill=rgba((4, 12, 34), 130)), blur=13)
    d = ImageDraw.Draw(img)
    rrect(d, 4, 4, W - 6, H - 18, 44, fill=rgba((11, 31, 75, 236)),
          outline=rgba((57, 223, 255, 150)), width=3.5)
    save_image(img, "sub_pill.png", (round(W * 2), round(H * 2)))


def make_strip_qikhz():
    W, H = 760, 96
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 14, W - 2, H - 2, 40, fill=rgba((4, 12, 34), 110)), blur=9)
    d = ImageDraw.Draw(img)
    rrect(d, 4, 4, W - 6, H - 12, 40, fill=rgba((245, 250, 255, 242)),
          outline=rgba((23, 105, 255, 170)), width=3.5)
    paste_gdi(img, "100–205 kHz  ·  CLASSIC Qi", 380, 43, 44, "#1769FF")
    save_image(img, "strip_qikhz.png", (round(W * 2), round(H * 2)))


MAKERS = {
    # backgrounds
    "bg_hero": make_bg_hero,
    "bg_plug": make_bg_plug,
    "bg_coil": make_bg_coil,
    "bg_field": make_bg_field,
    "bg_layers": make_bg_layers,
    "bg_myth": make_bg_myth,
    "bg_convert": make_bg_convert,
    "bg_align": make_bg_align,
    "bg_vote": make_bg_vote,
    # S1
    "phone": make_phone,
    "phone_charge": make_phone_charge,
    "pad": make_pad,
    "paper_slip": make_paper_slip,
    "chip_charging": make_chip_charging,
    "pulse_ring": make_pulse_ring,
    # S2
    "plug": make_plug,
    "spark_dot": make_spark_dot,
    # S3
    "coil_glow": make_coil_glow,
    "coil_copper": make_coil_copper,
    "ac_wave": make_ac_wave,
    "wave_dc": make_wave_dc,
    "arrow_right": make_arrow_right,
    # S4
    "pad_top": make_pad_top,
    "field_rings": make_field_rings,
    "field_loops": make_field_loops,
    # S5
    "layer_back": make_layer_back,
    "layer_battery": make_layer_battery,
    "layer_coil": make_layer_coil,
    "layer_frame": make_layer_frame,
    "layer_screen": make_layer_screen,
    # S6
    "card_wifi": make_card_wifi,
    "card_bluetooth": make_card_bluetooth,
    "card_air": make_card_air,
    "card_field": make_card_field,
    "cross": make_cross,
    # S7
    "chip_circuit": make_chip_circuit,
    "battery_capsule": make_battery_capsule,
    "battery_full": make_battery_full,
    # S8
    "phone_coil_top": make_phone_coil_top,
    "phone_coil_tilt": make_phone_coil_tilt,
    "heat_waves": make_heat_waves,
    "chip_heat": make_heat_chip,
    # S9
    "vote_chips": make_vote_chips,
    "like_heart": make_like_heart,
    "like_ring": make_like_ring,
    "like_spark": make_like_spark,
    "chip_subscribe": make_subscribe_chip,
    # text
    "kicker": make_kicker,
    "subtitles": make_subtitles,
    "sub_pill": make_sub_pill,
    "strip_qikhz": make_strip_qikhz,
}

# convenience aliases for regenerating subsets
MAKERS["wire_dc"] = make_wave_dc
MAKERS["battery"] = make_battery_capsule
MAKERS["circuit"] = make_chip_circuit
MAKERS["coil"] = make_coil_copper
MAKERS["heat_chip"] = make_heat_chip


def main(argv):
    keys = argv or list(MAKERS)
    for key in keys:
        if key not in MAKERS:
            raise SystemExit(f"unknown asset key: {key}")
        MAKERS[key]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
