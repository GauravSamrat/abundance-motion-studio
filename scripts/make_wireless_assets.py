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


# ------------------------------------------------ Devanagari baked kickers
def gdi_text(text: str, out_png: Path, pixel_size: float = 128,
             color: str = "#B4472A", weight: str = "bold",
             family: str = "Nirmala UI") -> None:
    """Shape+render one Devanagari line on Windows GDI+ and trim to content."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ams_wireless_gdi_") as td:
        spec = {
            "text": text,
            "pixel_size": pixel_size,
            "line_height": 1.1,
            "color": color,
            "align": "center",
            "weight": weight,
            "font_family": family,
            "out_png": str(out_png),
            "out_json": str(Path(td) / "meta.json"),
        }
        spec_path = Path(td) / "spec.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(GDI_PS1), "-SpecFile", str(spec_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if res.returncode != 0 or not out_png.is_file():
            raise RuntimeError(f"GDI text render failed: {res.stderr or res.stdout}")
    im = Image.open(out_png).convert("RGBA")
    bbox = im.getchannel("A").getbbox()
    if bbox:
        pad = 4
        box = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
               min(im.width, bbox[2] + pad), min(im.height, bbox[3] + pad))
        im = im.crop(box)
    im.save(out_png, optimize=True)
    print(f"saved: {out_png.relative_to(ROOT)} {im.size} (GDI shaped)", flush=True)


def make_kicker_chitthi():
    gdi_text("बीच में चिट्ठी!", OUT / "kicker_chitthi.png", 128, "#B4472A")


def make_kicker_kaise():
    gdi_text("पर कैसे?", OUT / "kicker_kaise.png", 128, "#B4472A")


def make_sub_s1():
    # One static subtitle for the 3s hook; shaped once on Windows GDI+.
    gdi_text("अरे! बिना तार के phone charge? पर कैसे?", OUT / "sub_s1.png", 78, "#1F2A44")


MAKERS = {
    "bg_takht": make_bg_takht,
    "phone": make_phone,
    "phone_charge": make_phone_charge,
    "pad": make_pad,
    "postcard": make_postcard,
    "chip_charging": make_chip_charging,
    "pulse_ring": make_pulse_ring,
    "kicker_chitthi": make_kicker_chitthi,
    "kicker_kaise": make_kicker_kaise,
    "sub_s1": make_sub_s1,
}


def main(argv):
    keys = argv or list(MAKERS)
    for key in keys:
        if key not in MAKERS:
            raise SystemExit(f"unknown asset key: {key}")
        MAKERS[key]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
