"""Original flat/editorial assets for the Wireless Charging Short (Aangan Science).

All art is drawn procedurally with Pillow in logical pixels and rendered at 2x
then downsampled, so every plate stays light and original. Scene 1 keys:

    bg_takht, phone, phone_charge, pad, postcard, chip_charging, pulse_ring,
    kicker_chitthi, kicker_kaise

Run:
    python scripts/make_wireless_assets.py                # all keys
    python scripts/make_wireless_assets.py bg_takht phone # subset

The two Devanagari kickers are shaped once on Windows GDI+ (Nirmala UI) and
saved as transparent PNGs; the Colab renderer only composites those PNGs, so
no runtime Indic shaping is needed.
"""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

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

# Aangan palette
CREAM = (255, 243, 214)
CREAM_DEEP = (247, 224, 186)
INK = (31, 42, 68)
INK_SOFT = (70, 86, 112)
RUST = (180, 71, 42)
RUST_DEEP = (132, 48, 28)
WOOD = (156, 91, 46)
WOOD_DARK = (110, 59, 27)
WOOD_LIGHT = (191, 118, 67)
MAT = (248, 230, 190)
MARIGOLD = (242, 159, 5)
MARIGOLD_LIGHT = (255, 208, 84)
LEAF = (30, 122, 76)
BLUE = (35, 64, 142)
BLUE_DEEP = (22, 42, 98)
BLUE_LIGHT = (54, 92, 190)
COPPER = (180, 71, 42)
COPPER_LIGHT = (226, 128, 72)
MINT = (30, 155, 107)
WHITE = (255, 255, 255)
SOFT = (255, 248, 231)


def rgba(c, a=255):
    return (c[0], c[1], c[2], int(a))


def new_image(w=1080, h=1920):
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
        lay = lay.filter(ImageFilter.GaussianBlur(sc(blur)))
    canvas.alpha_composite(lay)


def linear_bg(w: int, h: int, top: tuple[int, int, int], bottom: tuple[int, int, int]):
    img = Image.new("RGBA", (round(sc(w)), round(sc(h))), rgba(top))
    d = ImageDraw.Draw(img)
    for y in range(img.height):
        f = y / max(1, img.height - 1)
        col = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(3))
        d.line([(0, y), (img.width, y)], fill=rgba(col))
    return img


def marigold(draw, cx, cy, r, color=MARIGOLD, centre=MARIGOLD_LIGHT, petals=7):
    # outer ruffled petals
    for i in range(petals):
        a = 2 * math.pi * i / petals + 0.35
        px = cx + math.cos(a) * r * 0.56
        py = cy + math.sin(a) * r * 0.56
        ell(draw, px, py, r * 0.55, r * 0.55, fill=rgba(color))
    ell(draw, cx, cy, r * 0.82, r * 0.82, fill=rgba(color))
    ell(draw, cx, cy, r * 0.56, r * 0.56, fill=rgba(tuple(min(255, c + 18) for c in color)))
    ell(draw, cx - r * 0.18, cy - r * 0.18, r * 0.34, r * 0.34, fill=rgba(centre))


# ---------------------------------------------------------------- Scene 1: BG
def make_bg_takht():
    W, H = 1080, 1920
    img = linear_bg(W, H, CREAM, CREAM_DEEP)

    # warm floor band under the wall
    layer(img, lambda d: rrect(d, -5, 440, 1085, 1925, 0, fill=rgba((244, 216, 172, 255))))

    # sandstone tile joints + rangoli rings on the floor
    def floor_lines(d):
        for y in range(620, 2000, 170):
            line(d, [(0, y), (1080, y)], rgba((150, 102, 60), 26), 2.0)
        for x in range(-80, 1200, 220):
            line(d, [(x, 440), (x - 120, 1920)], rgba((150, 102, 60), 20), 2.0)
        # rangoli halo peeking out below the takht
        cx, cy = 540, 1805
        for r, col, w in [(255, (180, 71, 42, 48), 9), (212, (242, 159, 5, 62), 7),
                          (172, (30, 122, 76, 42), 6), (132, (180, 71, 42, 38), 5)]:
            ell(d, cx, cy, r * 1.18, r * 0.72, outline=col, width=w)
        for i in range(18):
            a = 2 * math.pi * i / 18
            ell(d, cx + math.cos(a) * 288, cy + math.sin(a) * 174, 8, 8,
                fill=rgba((180, 71, 42), 70))
    layer(img, floor_lines)

    # ---- takht shadow + frame
    layer(img, lambda d: rrect(d, 66, 530, 1024, 1550, 48, fill=rgba((80, 45, 18), 110)), blur=22)

    d = ImageDraw.Draw(img)
    rrect(d, 48, 500, 1032, 1528, 48, fill=rgba(WOOD), outline=rgba(WOOD_DARK), width=5)
    rrect(d, 62, 514, 1018, 1514, 39, fill=rgba(WOOD_LIGHT), outline=rgba(WOOD_DARK), width=2.5)
    rrect(d, 86, 538, 994, 1490, 30, fill=rgba(MAT), outline=rgba((183, 138, 82)), width=2.5)

    # brass tacks on frame corners
    for cx, cy in [(74, 526), (1006, 526), (74, 1502), (1006, 1502)]:
        ell(d, cx, cy, 7.5, 7.5, fill=rgba(MARIGOLD), outline=rgba(WOOD_DARK), width=1.8)
        ell(d, cx - 2, cy - 2, 2.2, 2.2, fill=rgba((255, 236, 170)))

    # woven mat: crosshatch clipped to the rounded mat shape
    mat_layer = new_image(W, H)
    md = ImageDraw.Draw(mat_layer)
    for y in range(556, 1480, 25):
        line(md, [(98, y), (982, y)], rgba((155, 112, 60), 40), 1.4)
    for x in range(110, 985, 25):
        line(md, [(x, 548), (x, 1482)], rgba((155, 112, 60), 28), 1.2)
    # a few darker warp strands for texture
    for x in range(128, 985, 100):
        line(md, [(x, 548), (x, 1482)], rgba((120, 82, 42), 38), 2.2)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (round(sc(86)), round(sc(538)), round(sc(994)), round(sc(1490))),
        radius=round(sc(30)), fill=255)
    mat_layer.putalpha(ImageChops.multiply(mat_layer.getchannel("A"), mask))
    img.alpha_composite(mat_layer)

    # marigold garland along the takht head
    d = ImageDraw.Draw(img)
    pts = []
    for i in range(64):
        u = i / 63
        x = 82 + (998 - 82) * u
        y = 514 + math.sin(math.pi * u) * 30
        pts.append((x, y))
    line(d, pts, rgba(LEAF, 210), 4.5)
    for i, (x, y) in enumerate(pts[1:-1:2]):
        if i % 5 == 4:
            ell(d, x + 9, y + 12, 16, 8, fill=rgba(LEAF))
            ell(d, x - 10, y + 11, 15, 7, fill=rgba((46, 145, 92)))
        r = 13 if i % 2 == 0 else 11.5
        col = MARIGOLD if i % 3 else (245, 136, 20)
        marigold(d, x, y, r, color=col, centre=MARIGOLD_LIGHT if i % 2 else (255, 226, 138))

    # small diya on the top-right corner of the takht
    ell(d, 922, 606, 54, 54, fill=rgba((255, 205, 92), 90))
    poly(d, [(884, 584), (956, 584), (944, 606), (896, 606)], rgba((172, 82, 39)))
    ell(d, 920, 584, 36, 11, fill=rgba((205, 108, 55)))
    ell(d, 920, 578, 29, 8, fill=rgba((124, 57, 29)))
    poly(d, [(920, 540), (908, 570), (920, 582), (932, 570)], rgba(MARIGOLD))
    poly(d, [(920, 555), (914, 571), (920, 579), (926, 571)], rgba((255, 240, 176)))

    # loose marigolds and leaves on the mat corners
    marigold(d, 150, 1424, 16, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 186, 1452, 12, (245, 136, 20), MARIGOLD_LIGHT)
    ell(d, 128, 1452, 20, 9, fill=rgba(LEAF))
    marigold(d, 918, 1410, 14, MARIGOLD, MARIGOLD_LIGHT)
    ell(d, 946, 1432, 18, 8, fill=rgba(LEAF))

    # subtle paper speckles
    rng = random.Random(31)
    def speckles(sd):
        for _ in range(2400):
            x = rng.uniform(0, W)
            y = rng.uniform(0, H)
            r = rng.uniform(0.6, 1.7)
            col = (120, 82, 42, int(rng.uniform(8, 20))) if rng.random() < 0.55 else (255, 255, 255, int(rng.uniform(16, 40)))
            ell(sd, x, y, r, r, fill=col)
    layer(img, speckles)

    save_image(img, "bg_takht.png", (1296, 2304), rgb=True)


# ------------------------------------------------------------- Scene 1: phone
def _phone_base():
    W, H = 520, 1000
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 16, 22, 512, 996, 82, fill=rgba((28, 20, 12), 95)), blur=15)
    d = ImageDraw.Draw(img)
    # side button
    rrect(d, 512, 262, 522, 370, 5, fill=rgba((18, 28, 54)))
    # body
    rrect(d, 8, 8, 512, 992, 78, fill=rgba(INK), outline=rgba((12, 19, 38)), width=6)
    rrect(d, 19, 19, 501, 981, 68, outline=rgba((82, 101, 144)), width=3)
    # screen
    rrect(d, 34, 34, 486, 966, 58, fill=rgba(SOFT), outline=rgba((218, 198, 162)), width=2.5)
    # soft inner screen tint at top
    layer(img, lambda dd: rrect(dd, 46, 46, 474, 260, 48, fill=rgba((255, 236, 193), 110)), blur=18)
    # notch
    rrect(d, 206, 52, 314, 84, 16, fill=rgba(INK))
    ell(d, 286, 68, 4.5, 4.5, fill=rgba((44, 62, 100)))
    # pale charging halo behind the battery
    d = ImageDraw.Draw(img)
    rrect(d, 148, 226, 372, 404, 54, fill=rgba((255, 227, 211)), outline=rgba((234, 190, 160)), width=2.5)
    # battery shell
    rrect(d, 170, 252, 350, 382, 28, fill=rgba(SOFT), outline=rgba(INK), width=11)
    rrect(d, 354, 296, 372, 338, 8, fill=rgba(INK))
    # low battery sliver
    rrect(d, 188, 270, 226, 364, 11, fill=rgba((217, 92, 69)))
    # small low-power ticks
    line(d, [(260, 300), (260, 326)], rgba(INK_SOFT), 6)
    ell(d, 260, 344, 5, 5, fill=rgba(INK_SOFT))
    # bottom nav pill
    rrect(d, 226, 916, 294, 926, 5, fill=rgba((206, 186, 150)))
    return img


def make_phone():
    save_image(_phone_base(), "phone.png", (520, 1000))


def make_phone_charge():
    W, H = 520, 1000
    img = new_image(W, H)
    # green glow around the battery area
    layer(img, lambda d: rrect(d, 154, 232, 366, 398, 50, fill=rgba(MINT, 120)), blur=26)
    d = ImageDraw.Draw(img)
    # full battery fill inside the same shell coords as phone.png
    rrect(d, 188, 270, 336, 364, 12, fill=rgba(MINT))
    rrect(d, 196, 278, 328, 298, 8, fill=rgba((78, 196, 148)))
    # charging bolt
    poly(d, [(274, 276), (236, 324), (258, 324), (244, 360), (290, 306), (266, 306)],
         rgba((255, 250, 224)))
    save_image(img, "phone_charge.png", (520, 1000))


# --------------------------------------------------------------- Scene 1: pad
def make_pad():
    W, H = 620, 360
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 34, 34, 588, 360, 86, fill=rgba((50, 32, 14), 95)), blur=18)
    d = ImageDraw.Draw(img)
    # cable curling out to the right
    cable = [(446, 232), (508, 262), (548, 300), (596, 306)]
    line(d, cable, rgba(BLUE_DEEP), 22)
    line(d, cable, rgba(BLUE), 13)
    line(d, [(578, 298), (604, 304)], rgba((214, 222, 242)), 12)
    # round pad
    cx, cy, r = 288, 172, 166
    ell(d, cx, cy + 4, r + 5, r + 5, fill=rgba(BLUE_DEEP))
    ell(d, cx, cy, r, r, fill=rgba(BLUE), outline=rgba(BLUE_DEEP), width=5)
    ell(d, cx, cy, r - 18, r - 18, fill=rgba(BLUE_LIGHT), outline=rgba((78, 116, 212)), width=3)
    # charging zone
    ell(d, cx, cy, 112, 112, fill=rgba(CREAM), outline=rgba(MARIGOLD), width=7)
    ell(d, cx, cy, 94, 94, outline=rgba((224, 190, 138)), width=2)
    # copper coil spiral (two turns with leads)
    pts = []
    turns = 2.65
    for i in range(150):
        u = i / 149
        ang = -math.pi * 0.5 + u * turns * 2 * math.pi
        rad = 18 + (84 - 18) * u
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    line(d, pts, rgba(COPPER), 9)
    line(d, pts, rgba(COPPER_LIGHT), 4.5)
    # coil pads / leads
    ell(d, cx - 8, cy, 13, 13, fill=rgba(COPPER))
    ell(d, cx - 8, cy, 6, 6, fill=rgba(MARIGOLD_LIGHT))
    # status LED on the rim
    ell(d, cx + 116, cy + 112, 11, 11, fill=rgba(MARIGOLD), outline=rgba(RUST_DEEP), width=2.5)
    ell(d, cx + 113, cy + 109, 3.5, 3.5, fill=rgba((255, 248, 224)))
    save_image(img, "pad.png", (620, 360))


# --------------------------------------------------------- Scene 1: postcard
def make_postcard():
    W, H = 700, 440
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 22, 26, 690, 432, 26, fill=rgba((55, 32, 14), 105)), blur=16)
    d = ImageDraw.Draw(img)
    rrect(d, 8, 8, 692, 424, 24, fill=rgba((255, 250, 238)), outline=rgba(RUST), width=6)
    rrect(d, 27, 27, 673, 405, 13, outline=rgba((220, 178, 126)), width=2.8)
    # divider
    line(d, [(438, 48), (438, 386)], rgba((210, 172, 122)), 3)

    # left: postcard heading + note lines + question stamp
    d.text((round(sc(54)), round(sc(52))), "POST CARD", font=ep2.font(33, True), fill=rgba(RUST))
    ell(d, 214, 196, 64, 64, fill=rgba((255, 227, 211)), outline=rgba(RUST), width=4)
    bb = d.textbbox((0, 0), "?", font=ep2.font(86, True))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((round(sc(214) - tw / 2 - bb[0]), round(sc(196) - th / 2 - bb[1])),
           "?", font=ep2.font(86, True), fill=rgba(RUST))
    for i, yy in enumerate((292, 322, 352)):
        line(d, [(66, yy), (390 - i * 28, yy)], rgba((151, 119, 86), 135), 4.5)

    # right: marigold postage stamp + cancellation lines
    rrect(d, 524, 52, 646, 178, 8, fill=rgba((255, 224, 138)), outline=rgba(RUST), width=3.5)
    rrect(d, 535, 63, 635, 167, 5, outline=rgba((255, 250, 238)), width=3)
    marigold(d, 585, 112, 28, MARIGOLD, MARIGOLD_LIGHT)
    # cancellation wavy lines
    for k in range(4):
        pts = [(452 + i * 3, 158 + k * 14 + math.sin(i * 0.9 + k) * 4) for i in range(0, 19)]
        line(d, pts, rgba((111, 81, 56), 115), 2.5)
    # address lines
    for yy in (238, 284, 330, 376):
        line(d, [(468, yy), (646, yy)], rgba((151, 119, 86), 120), 3.5)

    # little washi tape at the top edge
    poly(d, [(58, 8), (158, 8), (148, 30), (68, 30)], rgba((255, 224, 138), 235))
    poly(d, [(520, 8), (618, 8), (608, 30), (530, 30)], rgba((255, 224, 138), 235))

    save_image(img, "postcard.png", (700, 440))


# --------------------------------------------------- Scene 1: charging chip
def make_chip_charging():
    W, H = 560, 110
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 16, 22, 552, 106, 46, fill=rgba((70, 42, 18), 90)), blur=10)
    d = ImageDraw.Draw(img)
    rrect(d, 8, 8, 552, 98, 45, fill=rgba((255, 252, 243)), outline=rgba((214, 190, 150)), width=3)
    ell(d, 68, 53, 19, 19, fill=rgba((232, 247, 239)))
    ell(d, 68, 53, 12, 12, fill=rgba(MINT))
    ell(d, 64, 49, 4, 4, fill=rgba((160, 228, 198)))
    d.text((round(sc(112)), round(sc(53))), "CHARGING", font=ep2.font(53, True),
           fill=rgba(INK), anchor="lm")
    save_image(img, "chip_charging.png", (560, 110))


# ---------------------------------------------------- Scene 1: pulse rings
def make_pulse_ring():
    W, H = 900, 900
    img = new_image(W, H)
    cx = cy = 450

    def draw(d):
        ell(d, cx, cy, 392, 392, outline=rgba(MARIGOLD, 95), width=8)
        ell(d, cx, cy, 348, 348, outline=rgba(MINT, 170), width=13)
        ell(d, cx, cy, 316, 316, outline=rgba(MINT, 95), width=5)
    layer(img, draw, blur=7)
    draw(ImageDraw.Draw(img))
    save_image(img, "pulse_ring.png", (900, 900))


# =========================================================== scenes 2-9 assets
# ---------------------------------------------------------------- helpers
def spiral(cx, cy, r0, r1, turns, n=300, wob=0.0, start=-math.pi / 2):
    pts = []
    for i in range(n):
        u = i / (n - 1)
        ang = start + u * turns * 2 * math.pi
        rad = r0 + (r1 - r0) * u + (wob * math.sin(u * 37.0) if wob else 0.0)
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    return pts


def wavy(x0, y0, x1, y1, amp, waves, n=48):
    pts = []
    for i in range(n):
        u = i / (n - 1)
        x = x0 + (x1 - x0) * u + math.sin(u * waves * 2 * math.pi) * amp * (1 - 0.3 * u)
        y = y0 + (y1 - y0) * u
        pts.append((x, y))
    return pts


def soft_shadow(img, x0, y0, x1, y1, radius=30, blur=12, alpha=80, color=(60, 40, 20)):
    layer(img, lambda d: rrect(d, x0, y0, x1, y1, radius, fill=rgba(color, alpha)), blur=blur)


# --------------------------------------------------------- S2: socket wall
def make_bg_socket_wall():
    W, H = 1080, 1920
    img = linear_bg(W, H, (234, 244, 244), (219, 235, 234))
    rng = random.Random(71)
    # chuna lime-wash patches
    lay = new_image(W, H)
    d = ImageDraw.Draw(lay)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, 1300)
        rx, ry = rng.uniform(60, 180), rng.uniform(18, 50)
        d.ellipse((sc(x - rx), sc(y - ry), sc(x + rx), sc(y + ry)),
                  fill=(255, 255, 255, rng.randint(10, 26)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(sc(8))))
    # floor
    layer(img, lambda d: rrect(d, -5, 1336, 1085, 1925, 0, fill=rgba((244, 226, 203, 255))))

    def floor(d):
        for y in range(1420, 1960, 140):
            line(d, [(0, y), (1080, y)], rgba((150, 115, 80), 26), 2.2)
        for x in range(-100, 1200, 200):
            line(d, [(x, 1336), (x - 140, 1920)], rgba((150, 115, 80), 20), 2.2)
        rrect(d, -5, 1300, 1085, 1338, 0, fill=rgba((255, 250, 240, 235)))
        line(d, [(0, 1338), (1080, 1338)], rgba((120, 95, 70), 70), 2.5)
        for r, col, w in [(300, (180, 71, 42, 34), 9), (250, (242, 159, 5, 38), 7),
                          (200, (30, 122, 76, 30), 6)]:
            ell(d, 540, 1810, r * 1.15, r * 0.62, outline=col, width=w)
    layer(img, floor)
    # soft board shadows
    layer(img, lambda d: rrect(d, 102, 568, 378, 880, 32, fill=rgba((40, 60, 100), 60)), blur=14)
    layer(img, lambda d: rrect(d, 796, 586, 1018, 736, 24, fill=rgba((40, 60, 100), 45)), blur=10)
    d = ImageDraw.Draw(img)
    # main switchboard
    rrect(d, 92, 548, 368, 860, 30, fill=rgba((255, 250, 238)), outline=rgba(INK), width=5)
    rrect(d, 104, 560, 356, 848, 22, outline=rgba((196, 178, 150)), width=2.5)
    ell(d, 198, 692, 72, 72, fill=rgba((243, 232, 212)), outline=rgba((176, 146, 105)), width=4)
    ell(d, 178, 668, 8, 8, fill=rgba(INK))
    ell(d, 218, 668, 8, 8, fill=rgba(INK))
    rrect(d, 188, 704, 208, 734, 6, fill=rgba(INK))
    rrect(d, 272, 622, 326, 702, 14, fill=rgba(WHITE), outline=rgba((176, 146, 105)), width=4)
    rrect(d, 282, 650, 316, 664, 5, fill=rgba((230, 222, 208)))
    ell(d, 299, 684, 6, 6, fill=rgba(MARIGOLD))
    # second decorative board
    rrect(d, 786, 566, 1008, 720, 24, fill=rgba((255, 250, 238)), outline=rgba(INK), width=5)
    for bx in (835, 915):
        rrect(d, bx, 596, bx + 52, 656, 12, fill=rgba(WHITE), outline=rgba((176, 146, 105)), width=4)
        rrect(d, bx + 8, 606, bx + 44, 622, 5, fill=rgba((230, 222, 208)))
        ell(d, bx + 26, 644, 5, 5, fill=rgba(MARIGOLD))
    rrect(d, 978, 606, 990, 680, 6, fill=rgba((200, 188, 170)))
    # wire from socket to pad side
    wire = [(198, 770), (198, 960), (250, 1080), (350, 1160), (470, 1206), (560, 1212)]
    line(d, wire, rgba(BLUE_DEEP), 18)
    line(d, wire, rgba(BLUE), 11)
    layer(img, lambda dd: line(dd, wire, rgba((130, 160, 235), 160), 3))
    d = ImageDraw.Draw(img)
    rrect(d, 178, 764, 218, 790, 10, fill=rgba((220, 226, 236)), outline=rgba(BLUE_DEEP), width=3)
    # marigold corner
    marigold(d, 70, 70, 22, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 112, 44, 15, (245, 136, 20), MARIGOLD_LIGHT)
    ell(d, 40, 60, 26, 11, fill=rgba(LEAF))
    ell(d, 96, 104, 24, 10, fill=rgba(LEAF))
    # speckles
    rng2 = random.Random(9)

    def speck(sd):
        for _ in range(1600):
            x, y = rng2.uniform(0, W), rng2.uniform(0, H)
            r = rng2.uniform(0.6, 1.6)
            col = (255, 255, 255, rng2.randint(14, 34)) if rng2.random() < 0.6 else (110, 90, 70, rng2.randint(6, 16))
            sd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)), fill=col)
    layer(img, speck)
    save_image(img, "bg_socket_wall.png", (1296, 2304), rgb=True)


def make_plug():
    W, H = 220, 300
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 44, 96, 176, 286, 38, fill=rgba((40, 30, 20), 80)), blur=12)
    d = ImageDraw.Draw(img)
    # pins
    for px in (78, 124):
        rrect(d, px, 22, px + 18, 86, 7, fill=rgba((214, 220, 232)), outline=rgba((90, 100, 120)), width=3.5)
        rrect(d, px + 4, 28, px + 9, 78, 3, fill=rgba((250, 252, 255)))
    # cable
    cable = [(110, 262), (110, 292)]
    line(d, cable, rgba(BLUE_DEEP), 24)
    line(d, cable, rgba(BLUE), 15)
    # body
    rrect(d, 46, 84, 174, 266, 36, fill=rgba((255, 247, 230)), outline=rgba(INK), width=5.5)
    rrect(d, 46, 92, 174, 150, 24, fill=rgba(BLUE))
    rrect(d, 60, 160, 160, 172, 5, fill=rgba((214, 190, 150)))
    rrect(d, 60, 184, 132, 194, 5, fill=rgba((226, 210, 180)))
    ell(d, 110, 228, 13, 13, fill=rgba(MARIGOLD), outline=rgba(RUST), width=2.5)
    save_image(img, "plug.png", (220, 300))


def make_spark_dot():
    W = H = 96
    img = new_image(W, H)
    layer(img, lambda d: ell(d, 48, 48, 44, 44, fill=rgba(MARIGOLD, 150)), blur=10)
    layer(img, lambda d: ell(d, 48, 48, 24, 24, fill=rgba((255, 236, 160), 235)), blur=4)
    d = ImageDraw.Draw(img)
    ell(d, 48, 48, 13, 13, fill=rgba((255, 250, 225)))
    save_image(img, "spark_dot.png", (96, 96))


# ------------------------------------------------------ S3: halwai paper
def make_bg_halwai_paper():
    W, H = 1080, 1920
    img = linear_bg(W, H, (251, 239, 217), (246, 226, 196))
    # wooden counter
    layer(img, lambda d: rrect(d, -5, 470, 1085, 1925, 0, fill=rgba((205, 142, 87, 255))))
    def wood(d):
        for y in range(470, 1930):
            pass
    # simple plank bands
    for i, y in enumerate(range(470, 1920, 148)):
        col = (198, 134, 80) if i % 2 else (210, 148, 92)
        layer(img, lambda d, y=y, col=col: rrect(d, -5, y, 1085, y + 148, 0, fill=rgba(col, 255)))
        layer(img, lambda d, y=y: line(d, [(0, y), (1080, y)], rgba((110, 62, 28), 90), 4))
    rng = random.Random(52)
    def grain(sd):
        for _ in range(90):
            y = rng.uniform(480, 1900); x = rng.uniform(-50, 900); ln = rng.uniform(120, 380)
            line(sd, [(x, y), (x + ln, y + rng.uniform(-6, 6))], rgba((120, 70, 34), rng.randint(16, 34)), rng.uniform(1.5, 3))
    layer(img, grain)
    # halwai paper sheet
    soft_shadow(img, 56, 600, 1034, 1510, radius=22, blur=18, alpha=95, color=(60, 34, 12))
    d = ImageDraw.Draw(img)
    rrect(d, 44, 586, 1036, 1488, 20, fill=rgba((255, 243, 220)), outline=rgba((226, 200, 158)), width=3.5)
    # creases + faint syrup stains
    layer(img, lambda dd: line(dd, [(44, 900), (1036, 906)], rgba((190, 155, 105), 60), 3))
    layer(img, lambda dd: line(dd, [(560, 586), (566, 1488)], rgba((190, 155, 105), 50), 3))
    layer(img, lambda dd: ell(dd, 250, 1280, 150, 80, fill=rgba((242, 159, 5), 20)), blur=22)
    layer(img, lambda dd: ell(dd, 840, 720, 110, 66, fill=rgba((242, 159, 5), 16)), blur=22)
    layer(img, lambda dd: ell(dd, 620, 1180, 70, 40, fill=rgba((242, 159, 5), 22)), blur=16)
    # corner marigold / leaf sprigs on the counter
    d = ImageDraw.Draw(img)
    marigold(d, 92, 1470, 24, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 134, 1508, 16, (245, 136, 20), MARIGOLD_LIGHT)
    ell(d, 70, 1432, 30, 12, fill=rgba(LEAF))
    ell(d, 150, 1462, 26, 11, fill=rgba((46, 145, 92)))
    save_image(img, "bg_halwai_paper.png", (1296, 2304), rgb=True)


def make_jalebi():
    W = H = 600
    img = new_image(W, H)
    cx = cy = 300
    layer(img, lambda d: ell(d, cx, cy + 22, 188, 174, fill=rgba((110, 50, 12), 95)), blur=16)
    pts = spiral(cx, cy, 26, 206, 5.4, 320, wob=9)
    layer(img, lambda d: line(d, pts, rgba((170, 72, 20)), 60), blur=3)
    d = ImageDraw.Draw(img)
    line(d, pts, rgba((226, 116, 30)), 46)
    pts2 = spiral(cx - 4, cy - 4, 26, 202, 5.4, 320, wob=9)
    line(d, pts2, rgba((244, 152, 44)), 25)
    pts3 = spiral(cx - 7, cy - 7, 26, 200, 5.4, 320, wob=9)[:230]
    line(d, pts3, rgba((255, 204, 108)), 9)
    save_image(img, "jalebi.png", (600, 600))


def make_coil_copper():
    W = H = 600
    img = new_image(W, H)
    cx, cy = 300, 292
    layer(img, lambda d: ell(d, cx, cy, 232, 232, fill=rgba(MARIGOLD, 58)), blur=28)
    layer(img, lambda d: ell(d, cx, cy + 20, 170, 170, fill=rgba((70, 30, 12), 85)), blur=14)
    pts = spiral(cx, cy, 44, 234, 4.6, 320)
    a, b = pts[0], pts[-1]
    d = ImageDraw.Draw(img)
    # contact pads + leads
    ell(d, 96, 500, 20, 20, fill=rgba((226, 128, 72)), outline=rgba((110, 45, 22)), width=4)
    ell(d, 160, 520, 20, 20, fill=rgba((226, 128, 72)), outline=rgba((110, 45, 22)), width=4)
    for lead in ([a, (74, 430), (96, 500)], [b, (188, 502), (160, 520)]):
        line(d, lead, rgba((110, 45, 22)), 20)
        line(d, lead, rgba((196, 92, 50)), 12)
        line(d, lead, rgba((236, 150, 96)), 4)
    line(d, pts, rgba((110, 45, 22)), 22)
    line(d, pts, rgba((180, 71, 42)), 15)
    line(d, pts, rgba((232, 140, 86)), 5)
    save_image(img, "coil_copper.png", (600, 600))


def make_ac_wave():
    W, H = 360, 140
    img = new_image(W, H)
    pts = [(24 + i * (312 / 59), 70 - math.sin(i / 59 * 2.5 * 2 * math.pi) * 36) for i in range(60)]
    layer(img, lambda d: line(d, pts, rgba((120, 155, 235), 120), 18), blur=5)
    d = ImageDraw.Draw(img)
    line(d, pts, rgba(BLUE), 12)
    line(d, [(p[0] - 1, p[1] - 2) for p in pts], rgba((130, 160, 235)), 3)
    # arrowheads both ends (AC alternates)
    poly(d, [(10, 70), (34, 52), (34, 88)], rgba(BLUE))
    poly(d, [(350, 70), (326, 52), (326, 88)], rgba(BLUE))
    save_image(img, "ac_wave.png", (360, 140))


def make_wave_dc():
    W, H = 360, 140
    img = new_image(W, H)
    layer(img, lambda d: line(d, [(22, 70), (300, 70)], rgba((120, 220, 180), 130), 18), blur=5)
    d = ImageDraw.Draw(img)
    line(d, [(22, 70), (296, 70)], rgba(MINT), 13)
    line(d, [(24, 67), (290, 67)], rgba((120, 224, 182)), 3.5)
    poly(d, [(344, 70), (296, 40), (296, 100)], rgba(MINT))
    save_image(img, "wave_dc.png", (360, 140))


def make_arrow_right():
    W, H = 200, 120
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    layer(img, lambda dd: poly(dd, [(14, 46), (124, 46), (124, 12), (192, 60), (124, 108), (124, 74), (14, 74)],
                               rgba((90, 30, 14), 80)), blur=6)
    d = ImageDraw.Draw(img)
    poly(d, [(10, 44), (120, 44), (120, 10), (190, 60), (120, 110), (120, 76), (10, 76)], rgba(RUST))
    layer(img, lambda dd: line(dd, [(22, 50), (116, 50)], rgba((236, 150, 96), 170), 5))
    save_image(img, "arrow_right.png", (200, 120))


# ------------------------------------------------------------- S7: matka shelf
def make_bg_matka_shelf():
    W, H = 1080, 1920
    img = linear_bg(W, H, (255, 240, 210), (246, 221, 180))
    rng = random.Random(88)
    lay = new_image(W, H)
    d = ImageDraw.Draw(lay)
    for _ in range(60):
        x, y = rng.uniform(0, W), rng.uniform(0, 1300)
        rx, ry = rng.uniform(70, 200), rng.uniform(22, 60)
        d.ellipse((sc(x - rx), sc(y - ry), sc(x + rx), sc(y + ry)), fill=(255, 255, 255, rng.randint(10, 24)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(sc(8))))
    # wooden shelf + lower table
    d = ImageDraw.Draw(img)
    rrect(d, -5, 1318, 1085, 1392, 0, fill=rgba(WOOD), outline=rgba(WOOD_DARK), width=4)
    rrect(d, -5, 1352, 1085, 1366, 0, fill=rgba(WOOD_LIGHT))
    layer(img, lambda dd: rrect(dd, -5, 1392, 1085, 1930, 0, fill=rgba((236, 205, 160, 255))))
    d = ImageDraw.Draw(img)
    for y in range(1480, 1940, 150):
        layer(img, lambda dd, y=y: line(dd, [(0, y), (1080, y)], rgba((150, 110, 70), 26), 2.2))
    # side matkas on shelf (low contrast props)
    def pot(dd, cx, base, w, h, col):
        ell(dd, cx, base - h * 0.42, w * 0.5, h * 0.44, fill=rgba(col), outline=rgba((110, 58, 30)), width=4)
        rrect(dd, cx - w * 0.24, base - h * 0.98, cx + w * 0.24, base - h * 0.62, w * 0.12, fill=rgba(tuple(max(0, c - 22) for c in col)), outline=rgba((110, 58, 30)), width=4)
        rrect(dd, cx - w * 0.30, base - h * 1.06, cx + w * 0.30, base - h * 0.92, w * 0.08, fill=rgba(tuple(min(255, c + 18) for c in col)), outline=rgba((110, 58, 30)), width=4)
    layer(img, lambda dd: pot(dd, 92, 1318, 150, 210, (214, 140, 88)))
    layer(img, lambda dd: pot(dd, 996, 1318, 132, 178, (198, 124, 78)))
    layer(img, lambda dd: pot(dd, 962, 1318, 84, 112, (230, 172, 110)))
    # hanging brass ladle? keep clean; add marigold corner
    d = ImageDraw.Draw(img)
    marigold(d, 990, 82, 24, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 944, 52, 16, (245, 136, 20), MARIGOLD_LIGHT)
    ell(d, 1016, 118, 28, 12, fill=rgba(LEAF))
    # speckles
    rng2 = random.Random(19)
    def speck(sd):
        for _ in range(1300):
            x, y = rng2.uniform(0, W), rng2.uniform(0, H)
            r = rng2.uniform(0.6, 1.6)
            sd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                       fill=(255, 255, 255, rng2.randint(14, 30)) if rng2.random() < 0.6 else (120, 80, 40, rng2.randint(6, 16)))
    layer(img, speck)
    save_image(img, "bg_matka_shelf.png", (1296, 2304), rgb=True)


def make_battery_matka():
    W, H = 300, 420
    base = new_image(W, H)
    layer(base, lambda d: ell(d, 150, 386, 118, 26, fill=rgba((70, 40, 16), 80)), blur=10)
    d = ImageDraw.Draw(base)
    # body
    ell(d, 150, 252, 128, 150, fill=rgba((214, 138, 78)), outline=rgba((110, 58, 30)), width=6)
    rrect(d, 104, 96, 196, 206, 26, fill=rgba((214, 138, 78)), outline=rgba((110, 58, 30)), width=6)
    layer(base, lambda dd: ell(dd, 96, 252, 28, 78, fill=rgba((236, 170, 108), 150)), blur=8)
    d = ImageDraw.Draw(base)
    # rim
    rrect(d, 88, 40, 212, 96, 24, fill=rgba((196, 118, 64)), outline=rgba((110, 58, 30)), width=6)
    rrect(d, 104, 52, 196, 70, 10, fill=rgba((232, 160, 98)))
    # battery window
    rrect(d, 66, 186, 234, 368, 34, fill=rgba((255, 243, 214)), outline=rgba(INK), width=8)
    rrect(d, 78, 198, 222, 356, 24, outline=rgba((205, 180, 138)), width=2.5)
    # + / - marks
    line(d, [(88, 220), (112, 220)], rgba(INK), 7)
    line(d, [(100, 208), (100, 232)], rgba(INK), 7)
    line(d, [(190, 220), (214, 220)], rgba(INK), 7)
    # empty charge slots
    for i in range(3):
        y = 244 + i * 36
        rrect(d, 84, y, 216, y + 28, 10, fill=rgba((234, 220, 194)), outline=rgba((196, 176, 140)), width=2.5)
    save_image(base, "battery_matka.png", (300, 420))

    full = new_image(W, H)
    layer(full, lambda dd: rrect(dd, 60, 236, 240, 372, 30, fill=rgba(MINT, 120)), blur=18)
    d = ImageDraw.Draw(full)
    for i in range(3):
        y = 244 + i * 36
        rrect(d, 84, y, 216, y + 28, 10, fill=rgba(MINT))
        rrect(d, 92, y + 4, 208, y + 11, 5, fill=rgba((88, 208, 158)))
    poly(d, [(156, 262), (122, 310), (146, 310), (134, 344), (176, 292), (152, 292)], rgba((255, 250, 224)))
    save_image(full, "battery_full.png", (300, 420))


# ------------------------------------------------------------ S8: carrom
def make_bg_carrom():
    W, H = 1080, 1920
    img = linear_bg(W, H, (255, 243, 220), (248, 226, 194))
    # floor tiles at very bottom
    layer(img, lambda d: rrect(d, -5, 1440, 1085, 1930, 0, fill=rgba((237, 213, 178, 255))))
    # carrom board
    layer(img, lambda d: rrect(d, 84, 552, 1026, 1448, 40, fill=rgba((60, 34, 14), 95)), blur=22)
    d = ImageDraw.Draw(img)
    rrect(d, 60, 520, 1020, 1420, 38, fill=rgba((185, 119, 69)), outline=rgba((112, 62, 28)), width=8)
    rrect(d, 78, 538, 1002, 1402, 28, fill=rgba((204, 140, 88)), outline=rgba((112, 62, 28)), width=3)
    rrect(d, 108, 568, 972, 1372, 18, fill=rgba((250, 232, 190)), outline=rgba((170, 126, 78)), width=4)
    # grain on the playing surface
    rng = random.Random(41)
    def grain(sd):
        for _ in range(70):
            y = rng.uniform(590, 1360); x = rng.uniform(110, 820); ln = rng.uniform(80, 240)
            line(sd, [(x, y), (x + ln, y + rng.uniform(-4, 4))], rgba((180, 140, 90), rng.randint(10, 24)), rng.uniform(1.5, 2.6))
    layer(img, grain)
    # pockets
    def pockets(dd):
        for px, py in [(152, 610), (928, 610), (152, 1330), (928, 1330)]:
            ell(dd, px, py, 48, 48, fill=rgba((70, 40, 20)), outline=rgba((112, 62, 28)), width=5)
            ell(dd, px, py, 36, 36, fill=rgba((44, 24, 12)), outline=rgba((160, 105, 62)), width=3)
    layer(img, pockets)
    # board markings (faint so sprites read on top)
    def marks(dd):
        cx, cy = 540, 972
        ell(dd, cx, cy, 118, 118, outline=rgba(RUST, 110), width=6)
        ell(dd, cx, cy, 154, 154, outline=rgba(RUST, 70), width=4)
        ell(dd, cx, cy, 34, 34, outline=rgba(RUST, 110), width=5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0, y0 = cx + sx * 160, cy + sy * 160
                line(dd, [(x0, y0), (x0 + sx * 130, y0 + sy * 70)], rgba((112, 62, 28), 80), 5)
                poly(dd, [(x0 + sx * 150, y0 + sy * 78), (x0 + sx * 116, y0 + sy * 78), (x0 + sx * 142, y0 + sy * 58)], rgba((112, 62, 28), 80))
        # base lines
        for y in (1208, 1244):
            line(dd, [(250, y), (830, y)], rgba((112, 62, 28), 85), 5)
        for y in (700, 664):
            line(dd, [(250, y), (830, y)], rgba((112, 62, 28), 70), 4)
        for x in (250, 830):
            line(dd, [(x, 640), (x, 730)], rgba((112, 62, 28), 70), 4)
            line(dd, [(x, 1215), (x, 1300)], rgba((112, 62, 28), 85), 4)
    layer(img, marks)
    # small marigold at the board's top-left corner
    d = ImageDraw.Draw(img)
    marigold(d, 92, 548, 20, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 56, 580, 13, (245, 136, 20), MARIGOLD_LIGHT)
    save_image(img, "bg_carrom.png", (1296, 2304), rgb=True)


def make_pad_top():
    W = H = 320
    img = new_image(W, H)
    cx = cy = 160
    layer(img, lambda d: ell(d, cx, cy + 8, 146, 142, fill=rgba((50, 32, 14), 90)), blur=12)
    d = ImageDraw.Draw(img)
    ell(d, cx, cy, 150, 150, fill=rgba(BLUE_DEEP))
    ell(d, cx, cy, 144, 144, fill=rgba(BLUE), outline=rgba(BLUE_DEEP), width=4)
    ell(d, cx, cy, 126, 126, fill=rgba(BLUE_LIGHT), outline=rgba((78, 116, 212)), width=3)
    ell(d, cx, cy, 102, 102, fill=rgba(CREAM), outline=rgba(MARIGOLD), width=7)
    ell(d, cx, cy, 86, 86, outline=rgba((224, 190, 138)), width=2)
    pts = spiral(cx, cy, 20, 76, 3.2, 200)
    line(d, pts, rgba((110, 45, 22)), 14)
    line(d, pts, rgba(COPPER), 9)
    line(d, pts, rgba(COPPER_LIGHT), 3.5)
    ell(d, cx + 110, cy + 104, 11, 11, fill=rgba(MARIGOLD), outline=rgba(RUST_DEEP), width=2.5)
    ell(d, cx + 107, cy + 101, 3.5, 3.5, fill=rgba((255, 248, 224)))
    save_image(img, "pad_top.png", (320, 320))


def make_phone_coil_top():
    W = H = 340
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 18, 28, 332, 340, 58, fill=rgba((30, 20, 10), 95)), blur=14)
    d = ImageDraw.Draw(img)
    rrect(d, 8, 8, 332, 332, 58, fill=rgba(INK), outline=rgba((12, 19, 38)), width=6)
    rrect(d, 18, 18, 322, 322, 50, fill=rgba((255, 247, 228)), outline=rgba((218, 198, 162)), width=2.5)
    cx = cy = 170
    ell(d, cx, cy, 118, 118, fill=rgba((255, 236, 205)), outline=rgba(MARIGOLD), width=6)
    pts = spiral(cx, cy, 22, 94, 3.6, 240)
    line(d, pts, rgba((110, 45, 22)), 16)
    line(d, pts, rgba(COPPER), 10)
    line(d, pts, rgba(COPPER_LIGHT), 4)
    rrect(d, 128, 26, 212, 44, 9, fill=rgba(INK))
    save_image(img, "phone_coil_top.png", (340, 340))


def make_phone_coil_tilt():
    """Pre-rotated copy of phone_coil_top for the misaligned (tilted) beat."""
    import io
    W = H = 520
    src = Image.new("RGBA", (round(sc(340)), round(sc(340))), (0, 0, 0, 0))
    # reuse the straight sprite by drawing the same shapes via make_phone_coil_top
    layer(src, lambda d: rrect(d, 18, 28, 332, 340, 58, fill=rgba((30, 20, 10), 95)), blur=14)
    d = ImageDraw.Draw(src)
    rrect(d, 8, 8, 332, 332, 58, fill=rgba(INK), outline=rgba((12, 19, 38)), width=6)
    rrect(d, 18, 18, 322, 322, 50, fill=rgba((255, 247, 228)), outline=rgba((218, 198, 162)), width=2.5)
    cx = cy = 170
    ell(d, cx, cy, 118, 118, fill=rgba((255, 236, 205)), outline=rgba(MARIGOLD), width=6)
    pts = spiral(cx, cy, 22, 94, 3.6, 240)
    line(d, pts, rgba((110, 45, 22)), 16)
    line(d, pts, rgba(COPPER), 10)
    line(d, pts, rgba(COPPER_LIGHT), 4)
    rrect(d, 128, 26, 212, 44, 9, fill=rgba(INK))
    rot = src.rotate(-15, resample=Image.Resampling.BICUBIC, expand=True)
    out = new_image(W, H)
    out.alpha_composite(rot, (round((sc(W) - rot.width) / 2), round((sc(H) - rot.height) / 2)))
    save_image(out, "phone_coil_tilt.png", (W, H))


def make_heat_waves():
    W, H = 320, 240
    img = new_image(W, H)
    def draw(dd, width_mul=1.0, alpha=255):
        for i, (x, col) in enumerate([(92, MARIGOLD), (160, RUST), (228, MARIGOLD)]):
            pts = wavy(x, 218, x, 22, 15, 2.2, 46)
            line(dd, pts, rgba(col, alpha), 15 * width_mul)
            line(dd, [(p[0] - 2, p[1]) for p in pts[:30]], rgba((255, 232, 170), alpha), 4 * width_mul)
    layer(img, lambda d: draw(d, 1.5, 150), blur=9)
    draw(ImageDraw.Draw(img))
    save_image(img, "heat_waves.png", (320, 240))


# ---------------------------------------------- S5: tiffin shelf + layers
def make_bg_tiffin_shelf():
    W, H = 1080, 1920
    img = linear_bg(W, H, (247, 231, 206), (235, 208, 168))
    # calm shelf backdrop
    layer(img, lambda d: rrect(d, -5, 520, 1085, 560, 0, fill=rgba(WOOD)), blur=0)
    layer(img, lambda d: line(d, [(0, 562), (1080, 562)], rgba(WOOD_DARK), 5))
    layer(img, lambda d: rrect(d, -5, 1372, 1085, 1420, 0, fill=rgba(WOOD)), blur=0)
    layer(img, lambda d: line(d, [(0, 1374), (1080, 1374)], rgba(WOOD_DARK), 5))
    layer(img, lambda d: rrect(d, -5, 1420, 1085, 1930, 0, fill=rgba((205, 160, 110, 255))))
    # soft tiffin stacks at far edges (behind focal layers)
    def tiffin_stack(dd, cx, base, tiers, w):
        h = w * 0.34
        y = base
        for i in range(tiers):
            rrect(dd, cx - w / 2, y - h, cx + w / 2, y, h * 0.34, fill=rgba((232, 236, 238)), outline=rgba((120, 130, 140)), width=4)
            rrect(dd, cx - w / 2 + 8, y - h + 8, cx + w / 2 - 8, y - h + 20, 6, fill=rgba((250, 252, 254)))
            rrect(dd, cx - w / 2 + 6, y - 8, cx + w / 2 - 6, y, 8, fill=rgba((182, 190, 198)), outline=rgba((120, 130, 140)), width=3)
            y -= h + 2
        ell(dd, cx, y - 8, 22, 14, outline=rgba((120, 130, 140)), width=6)
    layer(img, lambda d: tiffin_stack(d, 104, 1330, 3, 150), blur=0.7)
    layer(img, lambda d: tiffin_stack(d, 996, 520, 2, 132), blur=0.7)
    # a spice jar / cloth on right shelf, low contrast
    layer(img, lambda d: tiffin_stack(d, 984, 1330, 2, 132), blur=0.7)
    # warm sun wash at top for headline
    layer(img, lambda d: rrect(d, -5, -5, 1085, 470, 0, fill=rgba((250, 236, 212), 120)), blur=26)
    # speckles
    rng = random.Random(33)
    def speck(sd):
        for _ in range(1200):
            x, y = rng.uniform(0, W), rng.uniform(0, H)
            r = rng.uniform(0.6, 1.6)
            sd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                       fill=(255, 255, 255, rng.randint(14, 32)) if rng.random() < 0.6 else (120, 80, 40, rng.randint(6, 16)))
    layer(img, speck)
    save_image(img, "bg_tiffin_shelf.png", (1296, 2304), rgb=True)


def _slab_shell(d, top_col, outline=INK, lip=None):
    W, H = 600, 150
    lip = lip or tuple(max(0, c - 34) for c in top_col[:3])
    rrect(d, 6, 10, 594, 146, 42, fill=rgba(lip), outline=rgba(outline), width=5)
    rrect(d, 6, 4, 594, 132, 42, fill=rgba(top_col), outline=rgba(outline), width=5)


def make_layer_back():
    W, H = 600, 150
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    _slab_shell(d, (35, 64, 142))
    rrect(d, 20, 16, 580, 64, 24, fill=rgba((54, 92, 190)))
    rrect(d, 470, 30, 556, 110, 22, fill=rgba((24, 44, 100)), outline=rgba((84, 108, 170)), width=3)
    ell(d, 498, 58, 12, 12, fill=rgba(INK), outline=rgba((84, 108, 170)), width=2.5)
    ell(d, 532, 58, 12, 12, fill=rgba(INK), outline=rgba((84, 108, 170)), width=2.5)
    ell(d, 514, 88, 7, 7, fill=rgba(MARIGOLD))
    save_image(img, "layer_back.png", (600, 150))


def make_layer_battery():
    W, H = 600, 150
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    _slab_shell(d, (255, 247, 230))
    # battery cell
    rrect(d, 54, 40, 392, 112, 22, fill=rgba((233, 247, 239)), outline=rgba(INK), width=6)
    rrect(d, 392, 62, 414, 90, 7, fill=rgba(INK))
    for i, x0 in enumerate((74, 138, 202, 266)):
        rrect(d, x0, 52, x0 + 52, 100, 10, fill=rgba(MINT))
        rrect(d, x0 + 6, 57, x0 + 46, 65, 5, fill=rgba((96, 212, 164)))
    poly(d, [(340, 48), (306, 82), (326, 82), (314, 108), (352, 72), (332, 72)], rgba(RUST))
    # charge management chips right
    rrect(d, 448, 44, 520, 108, 14, fill=rgba(INK))
    for k in range(4):
        layer_x = 460 + k * 14
        line(d, [(layer_x, 44), (layer_x, 30)], rgba(INK), 5)
        line(d, [(layer_x, 108), (layer_x, 122)], rgba(INK), 5)
    ell(d, 484, 70, 9, 9, fill=rgba(MARIGOLD))
    line(d, [(432, 62), (446, 62), (446, 92), (432, 92)], rgba(INK), 4)
    save_image(img, "layer_battery.png", (600, 150))


def make_layer_coil():
    W, H = 600, 150
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    _slab_shell(d, (255, 247, 230))
    # glowing coil bay
    layer(img, lambda dd: ell(dd, 300, 68, 78, 46, fill=rgba(MARIGOLD, 110)), blur=12)
    d = ImageDraw.Draw(img)
    ell(d, 300, 68, 86, 50, fill=rgba((255, 236, 205)), outline=rgba(MARIGOLD), width=5)
    pts = spiral(300, 68, 14, 66, 3.4, 220)
    line(d, pts, rgba((110, 45, 22)), 13)
    line(d, pts, rgba(COPPER), 8)
    line(d, pts, rgba(COPPER_LIGHT), 3.2)
    rrect(d, 42, 44, 196, 100, 16, fill=rgba((255, 236, 205)), outline=rgba((218, 198, 162)), width=3)
    rrect(d, 404, 44, 558, 100, 16, fill=rgba((255, 236, 205)), outline=rgba((218, 198, 162)), width=3)
    for x in (70, 100, 130, 160, 430, 460, 490, 520):
        ell(d, x, 72, 6, 6, fill=rgba(MARIGOLD))
    save_image(img, "layer_coil.png", (600, 150))


def make_layer_frame():
    W, H = 600, 150
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    rrect(d, 6, 10, 594, 146, 42, fill=rgba((18, 28, 54)), outline=rgba(INK), width=5)
    rrect(d, 6, 4, 594, 132, 42, fill=rgba((43, 58, 94)), outline=rgba(INK), width=5)
    rrect(d, 22, 16, 578, 120, 30, fill=rgba((84, 104, 150)), outline=rgba((24, 36, 66)), width=4)
    rrect(d, 34, 26, 566, 110, 22, fill=rgba((20, 30, 56)))
    rrect(d, 286, 18, 314, 30, 6, fill=rgba(INK))
    save_image(img, "layer_frame.png", (600, 150))


def make_layer_screen():
    W, H = 600, 150
    img = new_image(W, H)
    d = ImageDraw.Draw(img)
    _slab_shell(d, (255, 247, 230))
    rrect(d, 24, 14, 576, 120, 28, fill=rgba((255, 243, 214)), outline=rgba((218, 198, 162)), width=3)
    rrect(d, 50, 36, 128, 48, 6, fill=rgba((70, 86, 112)))
    rrect(d, 50, 58, 106, 66, 4, fill=rgba((180, 164, 136)))
    rrect(d, 452, 34, 552, 62, 12, fill=rgba((233, 247, 239)), outline=rgba(INK), width=3)
    rrect(d, 458, 39, 512, 57, 7, fill=rgba(MINT))
    rrect(d, 535, 42, 548, 54, 4, fill=rgba(INK))
    rrect(d, 268, 104, 332, 113, 4, fill=rgba((206, 186, 150)))
    for i, x in enumerate((180, 228, 276)):
        ell(d, x, 52, 12, 12, fill=rgba([(242, 159, 5), (180, 71, 42), (30, 122, 76)][i]))
    ell(d, 308, 52, 10, 10, fill=rgba((56, 100, 190)))
    save_image(img, "layer_screen.png", (600, 150))


# -------------------------------------------- S4: rangoli + field loops
def make_bg_rangoli():
    W, H = 1080, 1920
    img = linear_bg(W, H, (255, 229, 212), (248, 208, 186))
    rng = random.Random(64)
    lay = new_image(W, H)
    d = ImageDraw.Draw(lay)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        rx, ry = rng.uniform(60, 170), rng.uniform(20, 52)
        d.ellipse((sc(x - rx), sc(y - ry), sc(x + rx), sc(y + ry)), fill=(255, 255, 255, rng.randint(12, 30)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(sc(10))))
    # floor tile joints
    def tiles(dd):
        for y in range(430, 1960, 150):
            line(dd, [(0, y), (1080, y)], rgba((176, 112, 86), 26), 2.2)
        for x in range(-100, 1220, 190):
            line(dd, [(x, 0), (x - 120, 1920)], rgba((176, 112, 86), 20), 2.2)
    layer(img, tiles)
    # soft top wash for headline
    layer(img, lambda dd: rrect(dd, -5, -5, 1085, 480, 0, fill=rgba((255, 238, 224), 150)), blur=30)
    # corner rangoli arcs
    def corners(dd):
        for cx, cy, sx, sy, col in [(0, 1920, 1, -1, RUST), (0, 1920, 1, -1, MARIGOLD), (0, 1920, 1, -1, LEAF),
                                    (1080, 0, -1, 1, LEAF), (1080, 0, -1, 1, RUST)]:
            pass
        for k, (r, col, w) in enumerate([(250, (255, 255, 255, 190), 14), (200, (30, 122, 76, 140), 10),
                                          (150, (242, 159, 5, 150), 9), (100, (180, 71, 42, 130), 7)]):
            ell(dd, -20, 1940, r, r, outline=col, width=w)
            ell(dd, 1100, -20, r * 0.8, r * 0.8, outline=col, width=w)
    layer(img, corners)
    # petals around bottom corner rangoli
    d = ImageDraw.Draw(img)
    for i in range(7):
        a = -math.pi / 2 + (i + 0.5) * (math.pi / 2) / 7
        ell(d, 20 + math.cos(a) * 252, 1940 + math.sin(a) * 252, 13, 13, fill=rgba((255, 255, 255), 230))
    marigold(d, 986, 138, 30, MARIGOLD, MARIGOLD_LIGHT)
    marigold(d, 1032, 98, 19, (245, 136, 20), MARIGOLD_LIGHT)
    ell(d, 962, 172, 34, 13, fill=rgba(LEAF))
    rng2 = random.Random(14)
    def speck(sd):
        for _ in range(1400):
            x, y = rng2.uniform(0, W), rng2.uniform(0, H)
            r = rng2.uniform(0.6, 1.6)
            sd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                       fill=(255, 255, 255, rng2.randint(16, 36)) if rng2.random() < 0.6 else (140, 80, 50, rng2.randint(6, 16)))
    layer(img, speck)
    save_image(img, "bg_rangoli.png", (1296, 2304), rgb=True)


def make_rangoli_rings():
    W = H = 900
    img = new_image(W, H)
    cx = cy = 450

    def rings(dd):
        ell(dd, cx, cy, 428, 428, outline=rgba((255, 255, 255), 235), width=16)
        ell(dd, cx, cy, 384, 384, outline=rgba(LEAF), width=11)
        ell(dd, cx, cy, 300, 300, outline=rgba(MARIGOLD), width=13)
        ell(dd, cx, cy, 244, 244, outline=rgba(RUST), width=7)
        ell(dd, cx, cy, 196, 196, outline=rgba((255, 255, 255), 240), width=9)
        for i in range(24):
            a = 2 * math.pi * i / 24
            r = 342
            col = [MINT, MARIGOLD, (255, 255, 255)][i % 3]
            ell(dd, cx + math.cos(a) * r, cy + math.sin(a) * r, 16, 16, fill=rgba(col), outline=rgba((255, 255, 255), 230), width=3)
        for i in range(28):
            a = 2 * math.pi * (i + 0.5) / 28
            ell(dd, cx + math.cos(a) * 416, cy + math.sin(a) * 416, 7, 7, fill=rgba((255, 255, 255), 240))
        for i in range(16):
            a = 2 * math.pi * (i + 0.5) / 16
            ell(dd, cx + math.cos(a) * 268, cy + math.sin(a) * 268, 11, 11, fill=rgba((255, 255, 255), 235))
            ell(dd, cx + math.cos(a) * 222, cy + math.sin(a) * 222, 8, 8, fill=rgba(MARIGOLD))
    layer(img, lambda d: rings(d), blur=0.5)
    save_image(img, "rangoli_rings.png", (900, 900))


def make_field_loops():
    W, H = 760, 520
    img = new_image(W, H)
    cx, cy = 380, 260
    specs = [(340, 218, 10), (252, 158, 9), (160, 96, 8)]

    def glow(dd):
        for rx, ry, w in specs:
            ell(dd, cx, cy, rx, ry, outline=rgba((150, 190, 245), 200), width=w + 12)
    layer(img, glow, blur=14)
    layer(img, lambda dd: ell(dd, cx, cy, 66, 40, fill=rgba(MARIGOLD, 190)), blur=16)

    def loops(dd):
        for rx, ry, w in specs:
            ell(dd, cx, cy, rx, ry, outline=rgba(BLUE_DEEP), width=w + 4)
            ell(dd, cx, cy, rx, ry, outline=rgba((58, 104, 208)), width=w - 2)
            # arrowheads at right (down) and left (up)
            poly(dd, [(cx + rx - 17, cy - 26), (cx + rx + 17, cy - 26), (cx + rx, cy + 4)], rgba(BLUE_DEEP))
            poly(dd, [(cx - rx - 17, cy + 26), (cx - rx + 17, cy + 26), (cx - rx, cy - 4)], rgba(BLUE_DEEP))
    layer(img, loops)
    save_image(img, "field_loops.png", (760, 520))


# ------------------------------------------------------------ S6: painted wall
def make_bg_painted_wall():
    W, H = 1080, 1920
    img = linear_bg(W, H, (234, 244, 244), (217, 234, 234))
    rng = random.Random(27)
    lay = new_image(W, H)
    d = ImageDraw.Draw(lay)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, 1400)
        rx, ry = rng.uniform(70, 190), rng.uniform(20, 50)
        d.ellipse((sc(x - rx), sc(y - ry), sc(x + rx), sc(y + ry)), fill=(255, 255, 255, rng.randint(10, 26)))
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(sc(9))))
    # top calm wash for headline
    layer(img, lambda dd: rrect(dd, -5, -5, 1085, 470, 0, fill=rgba((244, 250, 248), 130)), blur=28)
    # floor
    layer(img, lambda dd: rrect(dd, -5, 1424, 1085, 1930, 0, fill=rgba((236, 216, 190, 255))))
    # painted border bands
    def borders(dd):
        for side in (0, 1):
            x0 = 0 if side == 0 else 1044
            rrect(dd, x0, 0, x0 + 36, 1424, 0, fill=rgba(BLUE, 230))
            rrect(dd, x0 + 36, 0, x0 + 46, 1424, 0, fill=rgba(MARIGOLD, 220))
        for i, y in enumerate(range(470, 1420, 86)):
            for x0 in (48, 1014):
                col = [RUST, MARIGOLD, LEAF, BLUE][i % 4]
                poly(dd, [(x0, y), (x0 + 18, y + 26), (x0, y + 52)], rgba(col, 210))
                poly(dd, [(x0 + 22, y), (x0 + 4, y + 26), (x0 + 22, y + 52)], rgba(col, 210))
        # bottom border band
        rrect(dd, -5, 1392, 1085, 1424, 0, fill=rgba(BLUE, 230))
        for i, x in enumerate(range(-20, 1100, 70)):
            col = [MARIGOLD, (255, 255, 255), RUST, LEAF][i % 4]
            poly(dd, [(x, 1424), (x + 35, 1372), (x + 70, 1424)], rgba(col, 220))
        # skirting
        rrect(dd, -5, 1424, 1085, 1448, 0, fill=rgba((255, 250, 240), 240))
    layer(img, borders)
    # hanging painted floral motif top-right (light)
    def motif(dd):
        cx, cy = 940, 110
        for i in range(8):
            a = 2 * math.pi * i / 8
            ell(dd, cx + math.cos(a) * 34, cy + math.sin(a) * 34, 17, 17, fill=rgba(MARIGOLD, 200))
        ell(dd, cx, cy, 18, 18, fill=rgba(RUST, 220))
        for i in range(8):
            a = 2 * math.pi * (i + 0.5) / 8
            ell(dd, cx + math.cos(a) * 62, cy + math.sin(a) * 62, 7, 7, fill=rgba(LEAF, 200))
    layer(img, motif)
    # floor lines + speckles
    layer(img, lambda dd: [line(dd, [(0, y), (1080, y)], rgba((150, 115, 80), 22), 2.2) for y in range(1520, 1930, 140)])
    rng2 = random.Random(12)
    def speck(sd):
        for _ in range(1300):
            x, y = rng2.uniform(0, W), rng2.uniform(0, H)
            r = rng2.uniform(0.6, 1.5)
            sd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                       fill=(255, 255, 255, rng2.randint(14, 30)) if rng2.random() < 0.6 else (110, 90, 70, rng2.randint(6, 14)))
    layer(img, speck)
    save_image(img, "bg_painted_wall.png", (1296, 2304), rgb=True)


def make_circuit_dabba():
    W, H = 400, 360
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 34, 142, 376, 356, 44, fill=rgba((50, 30, 14), 90)), blur=14)
    d = ImageDraw.Draw(img)
    # tiffin tiers
    rrect(d, 30, 92, 370, 342, 34, fill=rgba((232, 236, 238)), outline=rgba((60, 72, 88)), width=6)
    rrect(d, 30, 46, 370, 132, 34, fill=rgba((214, 222, 228)), outline=rgba((60, 72, 88)), width=6)
    rrect(d, 44, 58, 356, 84, 14, fill=rgba((244, 248, 250)))
    arc(d, 200, 48, 78, 44, 180, 360, rgba((60, 72, 88)), 8)
    rrect(d, 30, 152, 370, 342, 34, fill=rgba((248, 243, 230)), outline=rgba((60, 72, 88)), width=6)
    # PCB
    rrect(d, 58, 174, 342, 318, 20, fill=rgba(LEAF), outline=rgba((14, 78, 48)), width=4)
    # traces
    trace_col = rgba((255, 224, 138))
    for pts in ([(84, 206), (128, 206), (128, 236), (170, 236)], [(84, 284), (128, 284), (128, 258), (170, 258)],
                [(232, 238), (270, 238), (270, 206), (314, 206)], [(232, 258), (286, 258), (286, 290), (314, 290)]):
        line(d, pts, trace_col, 5)
    for x, y in ((84, 206), (84, 284), (314, 206), (314, 290)):
        ell(d, x, y, 7, 7, fill=trace_col)
    # chip
    rrect(d, 170, 220, 232, 276, 10, fill=rgba(INK), outline=rgba((8, 14, 28)), width=3)
    for k in range(4):
        xx = 180 + k * 14
        line(d, [(xx, 212), (xx, 220)], trace_col, 4)
        line(d, [(xx, 276), (xx, 284)], trace_col, 4)
    # little coil symbol left & lightning right
    pts = spiral(110, 246, 8, 34, 2.6, 90)
    line(d, pts, rgba((255, 224, 138)), 5)
    ell(d, 300, 250, 26, 26, fill=rgba(MARIGOLD))
    poly(d, [(302, 228), (282, 256), (298, 256), (290, 274), (312, 244), (296, 244)], rgba(INK))
    save_image(img, "circuit_dabba.png", (400, 360))


# ------------------------------------------------ S9: chulha card + vote chips
def make_chulha_card():
    W, H = 640, 360
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 16, 24, 632, 356, 38, fill=rgba((60, 34, 14), 95)), blur=16)
    d = ImageDraw.Draw(img)
    rrect(d, 8, 8, 632, 344, 36, fill=rgba((255, 250, 238)), outline=rgba(RUST), width=5)
    rrect(d, 22, 22, 618, 330, 26, outline=rgba((224, 196, 154)), width=2.5)
    # induction stove body
    rrect(d, 46, 96, 350, 310, 34, fill=rgba(INK), outline=rgba((10, 16, 30)), width=5)
    rrect(d, 64, 112, 332, 292, 24, fill=rgba((32, 46, 80)))
    layer(img, lambda dd: ell(dd, 198, 196, 102, 58, outline=rgba(MARIGOLD, 210), width=15), blur=9)
    d = ImageDraw.Draw(img)
    ell(d, 198, 196, 100, 56, outline=rgba(MARIGOLD), width=11)
    ell(d, 198, 196, 78, 42, outline=rgba((255, 224, 138)), width=8)
    ell(d, 198, 196, 52, 27, outline=rgba(RUST), width=7)
    ell(d, 92, 272, 8, 8, fill=rgba(MINT))
    ell(d, 122, 272, 8, 8, fill=rgba((120, 150, 225)))
    rrect(d, 150, 264, 226, 280, 8, fill=rgba((110, 132, 180)))
    # pot on the stove
    ell(d, 198, 164, 64, 48, fill=rgba((212, 134, 78)), outline=rgba((110, 58, 30)), width=5)
    rrect(d, 170, 104, 226, 136, 14, fill=rgba((212, 134, 78)), outline=rgba((110, 58, 30)), width=5)
    rrect(d, 158, 90, 238, 110, 12, fill=rgba((190, 112, 60)), outline=rgba((110, 58, 30)), width=5)
    rrect(d, 176, 70, 220, 92, 10, fill=rgba((244, 248, 250)), outline=rgba((140, 150, 160)), width=4)
    # steam
    for sx in (160, 198, 236):
        pts = wavy(sx, 62, sx, 22, 9, 1.5, 26)
        layer(img, lambda dd, pts=pts: line(dd, pts, rgba(MARIGOLD, 190), 8), blur=2)
    # right text: INDUCT(ION) + बिना आग!
    d = ImageDraw.Draw(img)
    ptext(d, 486, 152, "INDUCTION", 33, BLUE_DEEP)
    paste_gdi(img, "बिना आग!", 486, 222, 50, "#B4472A")
    for i, x in enumerate((408, 470, 532, 594)):
        ell(d, x - 40, 280, 7, 7, fill=rgba([MARIGOLD, MINT, RUST, BLUE][i]))
    save_image(img, "chulha_card.png", (round(W * 2), round(H * 2)))


def make_heat_chip():
    W, H = 280, 100
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 16, W - 10, H - 4, 46, fill=rgba((60, 34, 14), 80)), blur=9)
    d = ImageDraw.Draw(img)
    rrect(d, 6, 6, W - 8, H - 10, 44, fill=rgba((255, 243, 214)), outline=rgba(RUST), width=4.5)
    for sx in (52, 66, 80):
        pts = wavy(sx, 66, sx, 26, 5, 1.2, 22)
        line(d, pts, rgba(RUST), 6.5)
    ptext(d, 180, 45, "HEAT", 42, RUST)
    save_image(img, "chip_heat.png", (round(W * 2), round(H * 2)))


# ------------------------------------------------ Devanagari baked kickers
from PIL import ImageFont  # noqa: E402

FONT_DIR = ROOT / "assets" / "fonts"


def pfont(size: float, bold: bool = True) -> ImageFont.ImageFont:
    name = "Poppins-ExtraBold.ttf" if bold else "Poppins-Bold.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), max(6, round(sc(size))))


def ptext(draw, x, y, s, size, fill, bold=True, anchor="mm"):
    draw.text((sc(x), sc(y)), s, font=pfont(size, bold), fill=fill, anchor=anchor)


def render_gdi(text: str, pixel_size: float = 110, color: str = "#1F2A44",
               weight: str = "bold", family: str = "Nirmala UI",
               line_height: float = 1.28) -> Image.Image:
    """Shape Devanagari + Latin on Windows GDI+ and return a trimmed RGBA image."""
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
             color: str = "#B4472A", weight: str = "bold",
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
KICKERS = {
    "kicker_chitthi": ("बीच में चिट्ठी!", 128, "#B4472A"),
    "kicker_kaise": ("पर कैसे?", 128, "#B4472A"),
    "kicker_2coil": ("बस 2 COIL!", 118, "#B4472A"),
    "kicker_plug_pad": ("PLUG, PAD", 120, "#B4472A"),
    "kicker_jalebi_coil": ("जलेबी जैसी COIL", 118, "#1F2A44"),
    "kicker_dikhta_nahi": ("दिखता नहीं, होता है", 112, "#1F2A44"),
    "kicker_phone_coil": ("phone में भी COIL", 116, "#B4472A"),
    "kicker_battery_dc": ("BATTERY को DC चाहिए", 104, "#B4472A"),
    "kicker_tedha_dheema": ("टेढ़ा रखा = धीमा", 116, "#1F2A44"),
    "kicker_next_chulha": ("NEXT: INDUCTION चूल्हा", 108, "#1F2A44"),
}

SUB_LINES = {
    "s1_1": "बीच में चिट्ठी, फिर भी charge?\nबस 2 coil!",
    "s2_1": "जादू नहीं! ये pad plug में लगा है।",
    "s2_2": "बिजली free नहीं—पर बिना तार\nपहुँचती कैसे?",
    "s3_1": "Pad के अंदर जलेबी जैसी\ncopper coil है,",
    "s3_2": "जिसमें AC current बहुत तेज़\nदिशा बदलता है।",
    "s4_1": "बदलता current, coil के आसपास\nबदलता magnetic field बनाता है।",
    "s4_2": "दिखता नहीं, पर होता है।",
    "s5_1": "Phone के अंदर भी एक coil है।",
    "s5_2": "बदलता field उसमें\ncurrent पैदा करता है।",
    "s5_3": "यही induction!",
    "s6_1": "Wi-Fi है?",
    "s6_2": "ना! Wi-Fi नहीं, Bluetooth नहीं,\nहवा में बिजली भी नहीं।",
    "s6_3": "Magnetic field है।",
    "s7_1": "Coil में AC, battery को DC—\nphone का circuit बदल देता है।",
    "s7_2": "पर गलती से धीमा क्यों?",
    "s8_1": "दोनों coil आमने-सामने रखो।",
    "s8_2": "टेढ़ा रखा तो charging\nधीमी या बंद।",
    "s8_3": "थोड़ी गर्मी भी निकलती है।",
    "s9_1": "दो coil, एक magnetic field, बस!",
    "s9_2": "आप कौन सा charger? तार वाला एक,\nबिना तार दो!",
    "s9_3": "अगला: induction चूल्हा!",
}


def make_kicker():
    for key, (text, px, color) in KICKERS.items():
        gdi_text(text, OUT / f"{key}.png", px, color)


def make_subtitles():
    for key, text in SUB_LINES.items():
        gdi_text(text, OUT / f"sub_{key}.png", 58, "#1F2A44", line_height=1.34)


def make_sub_pill():
    W, H = 1000, 206
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 10, 14, W - 8, H - 8, 46, fill=rgba((40, 26, 10), 85)), blur=13)
    d = ImageDraw.Draw(img)
    rrect(d, 4, 4, W - 6, H - 18, 44, fill=rgba((255, 250, 238, 243)),
          outline=rgba((180, 71, 42, 105)), width=3.5)
    save_image(img, "sub_pill.png", (round(W * 2), round(H * 2)))


def make_strip_qikhz():
    W, H = 760, 96
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 14, W - 2, H - 2, 40, fill=rgba((50, 32, 14), 75)), blur=9)
    d = ImageDraw.Draw(img)
    rrect(d, 4, 4, W - 6, H - 12, 40, fill=rgba((255, 253, 246, 242)),
          outline=rgba((35, 64, 142, 150)), width=3.5)
    paste_gdi(img, "100–205 kHz  ·  CLASSIC Qi", 380, 43, 44, "#23408E")
    save_image(img, "strip_qikhz.png", (round(W * 2), round(H * 2)))


# -------------------------------------------------------------- scene cards
def _card_base(W, H, fill=(255, 253, 246, 246), outline=(214, 196, 164), radius=28):
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 12, 18, W - 4, H - 2, radius, fill=rgba((60, 40, 20), 85)), blur=10)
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
    layer(img, lambda dd: poly(dd, [(p[0] + 4, p[1] + 6) for p in bolt], rgba((60, 40, 20), 70)), blur=5)
    poly(d, bolt, rgba(MARIGOLD))
    layer(img, lambda dd: poly(dd, [(p[0] - 5, p[1] - 3) for p in bolt], rgba((255, 214, 120), 180)), blur=3)
    paste_gdi(img, "हवा में बिजली?", 155, 206, 38, "#1F2A44")
    rrect(d, 38, H - 30, W - 38, H - 18, 6, fill=rgba(RUST))
    save_image(img, "card_air.png", (round(W * 2), round(H * 2)))


def make_cross():
    W = H = 200
    img = new_image(W, H)
    layer(img, lambda d: [line(d, [(58, 58), (142, 142)], rgba((30, 20, 10), 110), 46),
                          line(d, [(142, 58), (58, 142)], rgba((30, 20, 10), 110), 46)], blur=8)
    d = ImageDraw.Draw(img)
    segs = [[(56, 56), (144, 144)], [(144, 56), (56, 144)]]
    for seg in segs:
        line(d, seg, rgba(WHITE), 46)
    for x, y in [(56, 56), (144, 144), (144, 56), (56, 144)]:
        ell(d, x, y, 23, 23, fill=rgba(WHITE))
    for seg in segs:
        line(d, seg, rgba(RUST), 28)
    for x, y in [(56, 56), (144, 144), (144, 56), (56, 144)]:
        ell(d, x, y, 14, 14, fill=rgba(RUST))
    save_image(img, "cross.png", (200, 200))


def make_card_field():
    W, H = 760, 400
    img = new_image(W, H)
    layer(img, lambda d: rrect(d, 14, 22, W - 4, H - 2, 38, fill=rgba((14, 26, 62), 110)), blur=16)
    d = ImageDraw.Draw(img)
    rrect(d, 6, 6, W - 6, H - 10, 36, fill=rgba(BLUE), outline=rgba(BLUE_DEEP), width=5)
    rrect(d, 22, 22, W - 22, H - 26, 26, outline=rgba((255, 255, 255, 55)), width=3)
    # field icon in gold
    cx, cy = 186, 156
    layer(img, lambda dd: [ell(dd, cx, cy, rx, ry, outline=rgba((255, 208, 84), 190), width=20)
                           for rx, ry in ((104, 64), (76, 46), (48, 28))], blur=10)
    d = ImageDraw.Draw(img)
    for rx, ry, w in ((104, 64, 7), (76, 46, 6), (48, 28, 5)):
        ell(d, cx, cy, rx, ry, outline=rgba((255, 224, 138)), width=w)
    ell(d, cx, cy, 13, 13, fill=rgba(MARIGOLD_LIGHT), outline=rgba(RUST), width=3)
    # headline words
    ptext(d, 532, 100, "MAGNETIC", 62, WHITE)
    ptext(d, 532, 180, "FIELD", 86, (255, 224, 138))
    layer(img, lambda dd: line(dd, [(64, 282), (696, 282)], rgba((255, 255, 255), 70), 3))
    paste_gdi(img, "दिखता नहीं, पर होता है", 380, 330, 46, "#FFE08A")
    save_image(img, "card_field.png", (round(W * 2), round(H * 2)))


def make_vote_chips():
    for num, label, accent, name in [(1, "तार वाला", RUST, "chip_vote1.png"),
                                     (2, "बिना तार", MINT, "chip_vote2.png")]:
        W, H = 460, 124
        img = new_image(W, H)
        layer(img, lambda d: rrect(d, 10, 16, W - 6, H - 4, 60, fill=rgba((50, 30, 14), 85)), blur=10)
        d = ImageDraw.Draw(img)
        rrect(d, 4, 4, W - 6, H - 12, 58, fill=rgba((255, 251, 239, 247)), outline=rgba(accent), width=5)
        ell(d, 64, 56, 42, 42, fill=rgba(accent), outline=rgba(WHITE), width=4)
        ptext(d, 64, 55, str(num), 50, WHITE)
        paste_gdi(img, label, 276, 56, 50, "#1F2A44")
        save_image(img, name, (round(W * 2), round(H * 2)))


MAKERS = {
    "bg_takht": make_bg_takht,
    "phone": make_phone,
    "phone_charge": make_phone_charge,
    "pad": make_pad,
    "postcard": make_postcard,
    "chip_charging": make_chip_charging,
    "pulse_ring": make_pulse_ring,
    # S2
    "bg_socket_wall": make_bg_socket_wall,
    "plug": make_plug,
    "spark_dot": make_spark_dot,
    # S3
    "bg_halwai_paper": make_bg_halwai_paper,
    "jalebi": make_jalebi,
    "coil_copper": make_coil_copper,
    "ac_wave": make_ac_wave,
    # S4
    "bg_rangoli": make_bg_rangoli,
    "rangoli_rings": make_rangoli_rings,
    "field_loops": make_field_loops,
    # S5
    "bg_tiffin_shelf": make_bg_tiffin_shelf,
    "layer_back": make_layer_back,
    "layer_battery": make_layer_battery,
    "layer_coil": make_layer_coil,
    "layer_frame": make_layer_frame,
    "layer_screen": make_layer_screen,
    # S6
    "bg_painted_wall": make_bg_painted_wall,
    "card_wifi": make_card_wifi,
    "card_bluetooth": make_card_bluetooth,
    "card_air": make_card_air,
    "card_field": make_card_field,
    "cross": make_cross,
    # S7
    "bg_matka_shelf": make_bg_matka_shelf,
    "wire_dc": make_wave_dc,
    "arrow_right": make_arrow_right,
    "circuit_dabba": make_circuit_dabba,
    "battery_matka": make_battery_matka,
    # S8
    "bg_carrom": make_bg_carrom,
    "pad_top": make_pad_top,
    "phone_coil_top": make_phone_coil_top,
    "phone_coil_tilt": make_phone_coil_tilt,
    "heat_waves": make_heat_waves,
    "chip_heat": make_heat_chip,
    # S9
    "chulha_card": make_chulha_card,
    "vote_chips": make_vote_chips,
    # text
    "kicker": make_kicker,
    "subtitles": make_subtitles,
    "sub_pill": make_sub_pill,
    "strip_qikhz": make_strip_qikhz,
}

# `wire_dc` is the module-level maker name for make_wave_dc.
MAKERS["wire_dc"] = make_wave_dc


def main(argv):
    keys = argv or list(MAKERS)
    for key in keys:
        if key not in MAKERS:
            raise SystemExit(f"unknown asset key: {key}")
        MAKERS[key]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
