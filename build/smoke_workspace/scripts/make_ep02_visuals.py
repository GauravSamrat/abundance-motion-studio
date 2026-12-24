"""Generate Episode 2 character avatars and hero visuals with Pillow.

Run:
    python scripts/make_ep02_visuals.py
"""
from __future__ import annotations

import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("AMS_EP02_OUT", str(ROOT / "assets" / "images")))
S = 2

BLUE = (85, 185, 245)
GOLD = (255, 200, 87)
WHITE = (240, 248, 255)
INK = (10, 18, 32)
PROTON = (224, 114, 90)
NEUTRON = (163, 171, 184)
COPPER = (226, 146, 98)
TEAL = (52, 196, 186)
CREAM = (245, 238, 221)

FONT_BOLD = ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf")
FONT_REG = ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf")


def sc(value: float) -> int:
    return round(value * S)


def new_canvas(width: int, height: int) -> Image.Image:
    return Image.new("RGBA", (sc(width), sc(height)), (0, 0, 0, 0))


def save(image: Image.Image, width: int, height: int, name: str) -> None:
    image.resize((width, height), Image.Resampling.LANCZOS).save(OUT / name)
    print("saved:", name)


def font(size: float, bold: bool = True) -> ImageFont.ImageFont:
    for path in (FONT_BOLD if bold else FONT_REG):
        try:
            return ImageFont.truetype(path, max(6, sc(size)))
        except OSError:
            continue
    return ImageFont.load_default(max(6, sc(size)))


def text(draw, x, y, value, size, fill, bold=True, anchor="mm", tracking=0):
    face = font(size, bold)
    if not tracking:
        draw.text((sc(x), sc(y)), value, font=face, fill=fill, anchor=anchor)
        return
    widths = [face.getlength(ch) for ch in value]
    total = sum(widths) + sc(tracking) * max(0, len(value) - 1)
    cursor = sc(x) - total / 2 if anchor == "mm" else sc(x)
    for ch, width in zip(value, widths):
        draw.text((cursor, sc(y)), ch, font=face, fill=fill, anchor="lm")
        cursor += width + sc(tracking)


def add_glow(canvas, ellipses, blur):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for box, color, alpha in ellipses:
        draw.ellipse((sc(box[0]), sc(box[1]), sc(box[2]), sc(box[3])),
                     fill=(*color, alpha))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(sc(blur))))


def rrect(draw, x0, y0, x1, y1, radius, fill=None, outline=None, width=0):
    draw.rounded_rectangle(
        (sc(x0), sc(y0), sc(x1), sc(y1)), radius=sc(radius), fill=fill,
        outline=outline, width=max(1, sc(width)) if width else 0)


def ell(draw, cx, cy, rx, ry, fill=None, outline=None, width=0):
    draw.ellipse((sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)),
                 fill=fill, outline=outline,
                 width=max(1, sc(width)) if width else 0)


def line(draw, pts, fill, width, joint="curve"):
    draw.line([(sc(x), sc(y)) for x, y in pts], fill=fill,
              width=max(1, sc(width)), joint=joint)


def poly(draw, pts, fill):
    draw.polygon([(sc(x), sc(y)) for x, y in pts], fill=fill)


def arc(draw, cx, cy, rx, ry, start, end, fill, width):
    draw.arc((sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)),
             start=start, end=end, fill=fill, width=max(1, sc(width)))


def rounded_gradient(canvas, x0, y0, x1, y1, radius, top, bottom):
    X0, Y0, X1, Y1 = sc(x0), sc(y0), sc(x1), sc(y1)
    art = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ad = ImageDraw.Draw(art)
    height = max(1, Y1 - Y0)
    for y in range(Y0, Y1 + 1):
        f = (y - Y0) / height
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(4))
        ad.line([(X0, y), (X1, y)], fill=color)
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((X0, Y0, X1, Y1),
                                           radius=sc(radius), fill=255)
    art.putalpha(mask)
    canvas.alpha_composite(art)


# ---------------------------------------------------------------- portraits

def _portrait_base(top, bottom):
    img = Image.new("RGBA", (sc(512), sc(512)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    height = max(1, sc(512) - 1)
    for y in range(sc(512)):
        f = y / height
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(3))
        draw.line([(0, y), (sc(512), y)], fill=(*color, 255))
    return img


def make_portrait(kind):
    if kind == "meera":
        img = _portrait_base((34, 98, 104), (8, 15, 27))
        add_glow(img, [((90, 40, 450, 420), TEAL, 72),
                       ((170, 110, 350, 330), GOLD, 26)], 70)
        skin = (192, 134, 96)
        skin_dark = (152, 100, 70)
        hair = (28, 22, 34)
        hair_hi = (96, 72, 86)
        accent = TEAL
    else:
        img = _portrait_base((24, 58, 108), (8, 15, 27))
        add_glow(img, [((90, 40, 450, 420), BLUE, 72),
                       ((170, 110, 350, 330), GOLD, 24)], 70)
        skin = (162, 110, 78)
        skin_dark = (124, 82, 58)
        hair = (24, 21, 30)
        hair_hi = (86, 78, 98)
        accent = BLUE

    draw = ImageDraw.Draw(img)
    coat = (230, 237, 245)
    coat_shade = (196, 209, 226)

    # shoulders / lab coat
    rrect(draw, 54, 418, 458, 640, 130, fill=(*coat, 255))
    poly(draw, [(62, 640), (88, 468), (150, 426), (168, 640)],
         (*coat_shade, 190))
    poly(draw, [(450, 640), (424, 468), (362, 426), (344, 640)],
         (*coat_shade, 160))
    # inner shirt
    poly(draw, [(194, 420), (256, 496), (318, 420)], (16, 34, 54, 255))
    poly(draw, [(204, 424), (256, 486), (308, 424)], (*accent, 220))
    # lapels
    poly(draw, [(168, 420), (226, 420), (256, 482), (212, 526), (148, 470)],
         (242, 247, 252, 255))
    poly(draw, [(344, 420), (286, 420), (256, 482), (300, 526), (364, 470)],
         (242, 247, 252, 255))
    line(draw, [(168, 420), (212, 526)], (*coat_shade, 220), 3)
    line(draw, [(344, 420), (300, 526)], (*coat_shade, 220), 3)

    # neck
    rrect(draw, 226, 316, 286, 432, 28, fill=(*skin_dark, 255))

    # back hair
    if kind == "meera":
        ell(draw, 256, 196, 104, 108, fill=(*hair, 255))
        ell(draw, 354, 116, 40, 40, fill=(*hair, 255))
        arc(draw, 354, 116, 26, 26, 40, 300, (*hair_hi, 190), 4)
        ell(draw, 340, 138, 9, 9, fill=(*GOLD, 235))
    else:
        ell(draw, 256, 190, 94, 94, fill=(*hair, 255))

    # ears
    ell(draw, 172, 240, 14, 21, fill=(*skin_dark, 255))
    ell(draw, 340, 240, 14, 21, fill=(*skin_dark, 255))

    # face
    ell(draw, 256, 226, 82, 97, fill=(*skin, 255))
    blush = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    ell(bd, 214, 278, 20, 13, fill=(236, 128, 104, 64))
    ell(bd, 298, 278, 20, 13, fill=(236, 128, 104, 64))
    img.alpha_composite(blush.filter(ImageFilter.GaussianBlur(sc(8))))
    draw = ImageDraw.Draw(img)

    # top hair
    if kind == "meera":
        ell(draw, 256, 158, 94, 60, fill=(*hair, 255))
        ell(draw, 286, 148, 66, 32, fill=(*hair, 255))
        poly(draw, [(172, 186), (160, 250), (172, 320), (190, 272), (184, 208)],
             (*hair, 255))
        poly(draw, [(340, 186), (352, 250), (340, 320), (322, 272), (328, 208)],
             (*hair, 255))
        arc(draw, 256, 170, 74, 40, 205, 320, (*hair_hi, 165), 4)
        ell(draw, 322, 156, 16, 5, fill=(*GOLD, 240))
    else:
        ell(draw, 250, 148, 92, 56, fill=(*hair, 255))
        poly(draw, [(184, 178), (210, 114), (284, 96), (334, 126),
                    (348, 168), (288, 142), (226, 158)], (*hair, 255))
        ell(draw, 176, 224, 12, 26, fill=(*hair, 255))
        ell(draw, 336, 224, 12, 26, fill=(*hair, 255))
        line(draw, [(204, 138), (260, 112), (310, 122)], (*hair_hi, 165), 4)

    # brows
    if kind == "meera":
        line(draw, [(198, 202), (218, 195), (238, 200)], (48, 32, 34, 255), 5)
        line(draw, [(274, 200), (294, 195), (314, 202)], (48, 32, 34, 255), 5)
    else:
        line(draw, [(194, 201), (218, 194), (240, 201)], (34, 26, 30, 255), 7)
        line(draw, [(272, 201), (294, 194), (318, 201)], (34, 26, 30, 255), 7)

    # eyes
    if kind == "meera":
        eyes = (222, 290)
    else:
        eyes = (216, 296)
    for ex in eyes:
        ell(draw, ex, 238, 13, 10, fill=(250, 250, 252, 255))
        ell(draw, ex, 238, 7, 9, fill=(42, 30, 34, 255))
        ell(draw, ex - 3, 235, 2.5, 2.5, fill=(255, 255, 255, 245))

    # glasses
    lens = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lens)
    if kind == "meera":
        tint = (190, 228, 245, 76)
        for ex in (222, 290):
            ell(ld, ex, 238, 29, 29, fill=tint)
    else:
        tint = (150, 210, 250, 72)
        for box in ((188, 212, 244, 258), (268, 212, 324, 258)):
            rrect(ld, box[0], box[1], box[2], box[3], 13, fill=tint)
    img.alpha_composite(lens)
    draw = ImageDraw.Draw(img)
    if kind == "meera":
        for ex in (222, 290):
            ell(draw, ex, 238, 29, 29, fill=None,
                outline=(*GOLD, 255), width=4)
            line(draw, [(ex - 14, 224), (ex - 4, 252)], (255, 255, 255, 150), 3)
        line(draw, [(250, 236), (262, 236)], (*GOLD, 255), 4)
        line(draw, [(164, 236), (194, 236)], (*GOLD, 240), 4)
        line(draw, [(318, 236), (348, 236)], (*GOLD, 240), 4)
        ell(draw, 171, 268, 7, 7, fill=(*GOLD, 245))
    else:
        for box in ((188, 212, 244, 258), (268, 212, 324, 258)):
            rrect(draw, box[0], box[1], box[2], box[3], 13, fill=None,
                  outline=(120, 198, 255, 255), width=4)
            line(draw, [(box[0] + 12, box[1] + 10), (box[0] + 24, box[3] - 12)],
                 (255, 255, 255, 140), 3)
        line(draw, [(244, 234), (268, 234)], (120, 198, 255, 255), 4)
        line(draw, [(164, 234), (188, 234)], (120, 198, 255, 240), 4)
        line(draw, [(324, 234), (348, 234)], (120, 198, 255, 240), 4)

    # nose and mouth
    line(draw, [(256, 250), (250, 274), (260, 278)], (*skin_dark, 220), 3)
    if kind == "meera":
        arc(draw, 256, 288, 22, 16, 20, 160, (126, 60, 62, 255), 4)
        ell(draw, 256, 302, 12, 4, fill=(196, 94, 94, 170))
    else:
        line(draw, [(240, 294), (256, 299), (272, 294)], (110, 58, 52, 255), 5)
        ell(draw, 256, 302, 13, 4, fill=(170, 100, 86, 130))

    # lanyard + badge
    if kind == "meera":
        line(draw, [(216, 420), (214, 450)], (*accent, 235), 4)
        rrect(draw, 192, 448, 240, 494, 9, fill=(*CREAM, 240),
              outline=(*accent, 235), width=3)
        rrect(draw, 198, 454, 234, 464, 3, fill=(*accent, 240))
        text(draw, 216, 479, "M", 20, (14, 22, 34, 255), bold=True)
    else:
        line(draw, [(298, 420), (322, 450)], (*accent, 235), 4)
        rrect(draw, 300, 448, 348, 494, 9, fill=(*CREAM, 240),
              outline=(*accent, 235), width=3)
        rrect(draw, 306, 454, 342, 464, 3, fill=(*accent, 240))
        text(draw, 324, 479, "A", 20, (14, 22, 34, 255), bold=True)

    # tiny rim sparkle
    for sx, sy, r in ((128, 120, 3), (392, 176, 2.5), (108, 330, 2.2)):
        ell(draw, sx, sy, r, r, fill=(*GOLD, 205))

    # circular crop
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse((sc(3), sc(3), sc(509), sc(509)), fill=255)
    img.putalpha(mask)
    return img.resize((512, 512), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- heroes

def make_duo(meera, arjun):
    w, h = 880, 500
    c = new_canvas(w, h)
    add_glow(c, [((20, 60, 300, 460), TEAL, 68),
                 ((580, 60, 860, 460), BLUE, 68),
                 ((390, 110, 490, 410), GOLD, 62)], 62)
    d = ImageDraw.Draw(c)
    # connecting wires
    line(d, [(292, 250), (400, 250)], (*GOLD, 130), 5)
    line(d, [(480, 250), (588, 250)], (*BLUE, 130), 5)
    for i in range(4):
        ell(d, 318 + i * 20, 250, 5, 5, fill=(*GOLD, 220))
        ell(d, 500 + i * 20, 250, 5, 5, fill=(*BLUE, 220))
    # avatars
    left = meera.resize((sc(254), sc(254)), Image.Resampling.LANCZOS)
    right = arjun.resize((sc(254), sc(254)), Image.Resampling.LANCZOS)
    c.alpha_composite(left, (sc(36), sc(123)))
    c.alpha_composite(right, (sc(590), sc(123)))
    d = ImageDraw.Draw(c)
    ell(d, 163, 250, 127, 127, outline=(*GOLD, 245), width=6)
    ell(d, 163, 250, 136, 136, outline=(*GOLD, 85), width=2)
    ell(d, 717, 250, 127, 127, outline=(*BLUE, 245), width=6)
    ell(d, 717, 250, 136, 136, outline=(*BLUE, 85), width=2)
    # center battery
    rounded_gradient(c, 400, 150, 480, 350, 26,
                     (44, 54, 78, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 400, 150, 480, 350, 26, outline=(*GOLD, 240), width=6)
    rrect(d, 422, 122, 458, 150, 10, fill=(*GOLD, 240))
    poly(d, [(447, 180), (416, 262), (442, 262), (426, 322),
             (466, 240), (440, 240)], (*GOLD, 255))
    for sx, sy, r in ((330, 140, 4), (540, 152, 3.5), (400, 395, 3.5),
                      (470, 100, 3), (240, 80, 3)):
        ell(d, sx, sy, r, r, fill=(*GOLD, 210))
    save(c, w, h, "ep02_duo_hero.png")


def make_electron_flow():
    w, h = 820, 460
    c = new_canvas(w, h)
    add_glow(c, [((40, 110, 780, 390), BLUE, 46),
                 ((280, 170, 540, 330), GOLD, 22)], 60)
    rounded_gradient(c, 40, 140, 780, 320, 90, (46, 60, 86, 255), (9, 15, 28, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 40, 140, 780, 320, 90, outline=(*COPPER, 225), width=5)
    rrect(d, 84, 180, 736, 280, 50, fill=(6, 11, 20, 235),
          outline=(*BLUE, 100), width=2)
    for x in (130, 230, 330, 430, 530, 630, 700):
        for y in (140, 320):
            ell(d, x, y, 16, 16, fill=(*INK, 255),
                outline=(*COPPER, 155), width=3)
            ell(d, x, y, 5, 5, fill=(*COPPER, 225))
    # electrons are animated at render time (kind: flow)
    for x in (650, 690, 730):
        line(d, [(x, 92), (x + 22, 114), (x, 136)], (*GOLD, 225), 6)
    save(c, w, h, "ep02_electron_flow.png")


def make_direction_twist():
    w, h = 880, 470
    c = new_canvas(w, h)
    add_glow(c, [((40, 70, 840, 250), BLUE, 34),
                 ((40, 270, 840, 440), GOLD, 32)], 56)
    d = ImageDraw.Draw(c)
    text(d, 70, 80, "ELECTRONS  (- to +)", 25, (*BLUE, 255), anchor="lm")
    rounded_gradient(c, 50, 108, 830, 222, 57, (26, 44, 72, 255), (8, 14, 26, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 50, 108, 830, 222, 57, outline=(*BLUE, 225), width=4)
    line(d, [(776, 165), (806, 165)], (*BLUE, 240), 6)
    poly(d, [(806, 154), (826, 165), (806, 176)], (*BLUE, 240))

    text(d, 70, 274, "CONVENTIONAL CURRENT  (+ to -)", 25, (*GOLD, 255),
         anchor="lm")
    rounded_gradient(c, 50, 302, 830, 416, 57, (64, 50, 22, 255), (14, 12, 18, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 50, 302, 830, 416, 57, outline=(*GOLD, 225), width=4)
    line(d, [(104, 359), (74, 359)], (*GOLD, 240), 6)
    poly(d, [(74, 348), (54, 359), (74, 370)], (*GOLD, 240))
    save(c, w, h, "ep02_direction_twist.png")


def make_battery_push():
    w, h = 820, 520
    c = new_canvas(w, h)
    add_glow(c, [((90, 90, 740, 460), GOLD, 32),
                 ((80, 360, 760, 480), BLUE, 34)], 64)
    d = ImageDraw.Draw(c)
    wire = (206, 218, 236, 240)
    line(d, [(170, 220), (110, 220), (110, 430), (700, 430),
             (700, 220), (642, 220)], wire, 10)
    # electrons are animated at render time (kind: flow)
    # push chevrons
    for x in range(180, 641, 46):
        line(d, [(x - 12, 392), (x + 4, 408), (x - 12, 424)],
             (*GOLD, 180), 5)
    # battery
    rounded_gradient(c, 170, 130, 590, 310, 46,
                     (40, 54, 82, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 170, 130, 590, 310, 46, outline=(*GOLD, 235), width=6)
    rrect(d, 590, 190, 644, 250, 14, fill=(230, 200, 120, 255),
          outline=(*GOLD, 255), width=4)
    line(d, [(498, 220), (542, 220)], (*GOLD, 255), 12)
    line(d, [(520, 198), (520, 242)], (*GOLD, 255), 12)
    line(d, [(212, 220), (256, 220)], (*BLUE, 255), 12)
    poly(d, [(392, 168), (358, 238), (385, 238), (368, 290),
             (414, 214), (386, 214)], (*GOLD, 225))
    for i, r in enumerate((46, 76)):
        d.arc((sc(560 - r), sc(220 - r), sc(560 + r), sc(220 + r)),
              start=-55, end=55, fill=(*GOLD, 140 - 45 * i),
              width=sc(5))
    save(c, w, h, "ep02_battery_push.png")


def make_circuit_loop():
    w, h = 700, 620
    c = new_canvas(w, h)
    add_glow(c, [((90, 80, 610, 540), BLUE, 38),
                 ((240, 60, 460, 260), GOLD, 62)], 64)
    d = ImageDraw.Draw(c)
    rrect(d, 130, 160, 570, 480, 80, outline=(204, 216, 234, 235), width=10)
    # battery on left side
    rounded_gradient(c, 84, 258, 176, 382, 24,
                     (40, 54, 82, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 84, 258, 176, 382, 24, outline=(*GOLD, 235), width=5)
    line(d, [(114, 292), (146, 292)], (*GOLD, 255), 6)
    line(d, [(130, 276), (130, 308)], (*GOLD, 255), 6)
    line(d, [(114, 348), (146, 348)], (*BLUE, 255), 6)
    # bulb
    add_glow(c, [((258, 66, 442, 250), GOLD, 92)], 38)
    d = ImageDraw.Draw(c)
    ell(d, 350, 150, 58, 58, fill=(255, 228, 150, 225),
        outline=(255, 240, 190, 255), width=5)
    ell(d, 350, 150, 34, 34, fill=(255, 244, 200, 90))
    line(d, [(318, 152), (334, 152), (342, 132), (352, 170),
             (362, 132), (370, 152), (384, 152)],
         (255, 252, 235, 255), 4)
    arc(d, 350, 150, 44, 44, 200, 265, (255, 255, 255, 150), 4)
    rrect(d, 324, 202, 376, 226, 8, fill=(138, 150, 168, 255),
          outline=(214, 224, 236, 255), width=3)
    for y in (208, 215, 222):
        line(d, [(330, y), (370, y)], (58, 68, 86, 210), 2)
    # closed switch at bottom
    ell(d, 296, 480, 12, 12, fill=(*INK, 255), outline=(*BLUE, 235), width=4)
    ell(d, 428, 480, 12, 12, fill=(*INK, 255), outline=(*BLUE, 235), width=4)
    line(d, [(300, 480), (416, 464)], (*GOLD, 255), 8)
    ell(d, 421, 462, 9, 9, fill=(*GOLD, 255))
    # electrons around the loop are animated at render time (kind: flow)
    save(c, w, h, "ep02_circuit_loop.png")


def make_resistor():
    w, h = 820, 440
    c = new_canvas(w, h)
    add_glow(c, [((60, 120, 760, 340), BLUE, 40),
                 ((280, 90, 540, 360), GOLD, 54)], 60)
    rounded_gradient(c, 40, 150, 780, 310, 80, (44, 58, 84, 255), (9, 15, 28, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 40, 150, 780, 310, 80, outline=(205, 216, 232, 210), width=5)
    line(d, [(92, 230), (290, 230)], (200, 213, 230, 235), 10)
    line(d, [(530, 230), (728, 230)], (200, 213, 230, 235), 10)
    # flowing electrons are animated at render time (kind: flow)
    rounded_gradient(c, 290, 120, 530, 340, 48, (42, 52, 76, 255), (10, 15, 26, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 290, 120, 530, 340, 48, outline=(*GOLD, 235), width=6)
    for x, col in ((336, BLUE), (376, GOLD), (416, PROTON), (456, COPPER),
                   (492, GOLD)):
        rrect(d, x - 11, 140, x + 11, 320, 8, fill=(*col, 235))
    # heat waves
    for k, x0 in enumerate((360, 410, 460)):
        pts = []
        for i in range(11):
            y = 108 - i * 4.6
            x = x0 + math.sin(i * 1.3 + k) * 7
            pts.append((x, y))
        line(d, pts, (*GOLD, 175 - 25 * k), 4)
    save(c, w, h, "ep02_resistor.png")


def make_ohms_law():
    w, h = 760, 560
    c = new_canvas(w, h)
    add_glow(c, [((70, 80, 690, 500), GOLD, 46),
                 ((120, 120, 640, 460), BLUE, 26)], 64)
    rounded_gradient(c, 70, 90, 690, 470, 54, (30, 42, 66, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 70, 90, 690, 470, 54, outline=(*GOLD, 220), width=5)
    rrect(d, 96, 116, 664, 444, 36, outline=(*BLUE, 80), width=2)
    text(d, 380, 156, "OHM'S LAW", 27, (*BLUE, 255), tracking=4)
    text(d, 380, 262, "V = I \u00d7 R", 108, (*GOLD, 255))
    line(d, [(248, 340), (512, 340)], (150, 180, 220, 110), 2)
    for x, big, label, col in (
        (182, "V", "VOLTAGE", GOLD),
        (380, "I", "CURRENT", BLUE),
        (578, "R", "RESISTANCE", COPPER),
    ):
        text(d, x, 384, big, 44, (*col, 255))
        text(d, x, 424, label, 18, (*col, 235), bold=True, tracking=1)
    save(c, w, h, "ep02_ohms_law.png")


def make_bulb_chip():
    w, h = 760, 500
    c = new_canvas(w, h)
    add_glow(c, [((130, 60, 450, 420), GOLD, 62),
                 ((450, 150, 730, 430), BLUE, 48)], 60)
    d = ImageDraw.Draw(c)
    ell(d, 290, 225, 118, 118, fill=(255, 224, 140, 36),
        outline=(255, 232, 166, 235), width=6)
    ell(d, 290, 225, 82, 82, fill=(255, 235, 170, 42),
        outline=(255, 240, 200, 80), width=3)
    filament = [(246, 232), (262, 204), (278, 256), (294, 196),
                (310, 256), (326, 204), (342, 232)]
    line(d, filament, (*GOLD, 240), 6)
    line(d, filament, (255, 250, 225, 255), 2)
    arc(d, 290, 225, 84, 84, 200, 280, (255, 255, 255, 150), 6)
    rrect(d, 258, 338, 322, 392, 12, fill=(120, 132, 150, 255),
          outline=(210, 220, 232, 255), width=3)
    for y in (350, 366, 382):
        line(d, [(262, y), (318, y)], (60, 70, 88, 220), 3)
    line(d, [(360, 260), (430, 260), (470, 290)],
         (200, 214, 232, 220), 7)
    rounded_gradient(c, 480, 190, 690, 390, 30, (32, 46, 74, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 480, 190, 690, 390, 30, outline=(*BLUE, 235), width=5)
    rrect(d, 518, 228, 652, 352, 16, fill=(18, 58, 78, 255),
          outline=(*GOLD, 180), width=3)
    add_glow(c, [((540, 250, 630, 330), BLUE, 82)], 22)
    d = ImageDraw.Draw(c)
    for i in range(5):
        off = 536 + i * 28
        rrect(d, off - 5, 172, off + 5, 192, 3, fill=(*GOLD, 230))
        rrect(d, off - 5, 388, off + 5, 408, 3, fill=(*GOLD, 230))
        rrect(d, 462, 220 + i * 32, 482, 230 + i * 32, 3, fill=(*GOLD, 230))
        rrect(d, 688, 220 + i * 32, 708, 230 + i * 32, 3, fill=(*GOLD, 230))
    line(d, [(548, 320), (566, 300), (566, 280), (584, 262), (602, 262)],
         (*BLUE, 235), 4)
    save(c, w, h, "ep02_bulb_chip.png")


def make_next_semicon():
    w, h = 880, 520
    c = new_canvas(w, h)
    add_glow(c, [((60, 90, 420, 430), BLUE, 42),
                 ((460, 90, 820, 430), GOLD, 42),
                 ((390, 50, 490, 170), GOLD, 40)], 60)
    # diode card
    rounded_gradient(c, 60, 120, 410, 410, 40, (26, 42, 70, 255), (8, 13, 24, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 60, 120, 410, 410, 40, outline=(*BLUE, 205), width=4)
    line(d, [(98, 265), (170, 265)], (205, 216, 232, 235), 10)
    line(d, [(305, 265), (372, 265)], (205, 216, 232, 235), 10)
    poly(d, [(170, 200), (170, 330), (300, 265)], (*GOLD, 238))
    line(d, [(310, 195), (310, 335)], (242, 248, 255, 245), 9)
    text(d, 235, 368, "DIODE", 26, (*BLUE, 255), tracking=3)
    # transistor card
    rounded_gradient(c, 470, 120, 820, 410, 40, (54, 42, 20, 255), (10, 13, 22, 255))
    d = ImageDraw.Draw(c)
    rrect(d, 470, 120, 820, 410, 40, outline=(*GOLD, 205), width=4)
    ell(d, 645, 252, 84, 84, fill=(10, 16, 28, 255),
        outline=(*GOLD, 235), width=5)
    line(d, [(516, 252), (606, 252)], (205, 216, 232, 235), 8)
    line(d, [(606, 206), (606, 298)], (*GOLD, 245), 9)
    line(d, [(606, 232), (678, 186), (700, 186)],
         (242, 248, 255, 240), 7)
    line(d, [(606, 274), (678, 318), (700, 318)],
         (242, 248, 255, 240), 7)
    poly(d, [(658, 300), (683, 306), (668, 324)], (*BLUE, 245))
    text(d, 645, 368, "TRANSISTOR", 25, (*GOLD, 255), tracking=2)
    # center spark
    poly(d, [(440, 62), (430, 96), (440, 96), (432, 122),
             (452, 86), (441, 86)], (*GOLD, 250))
    save(c, w, h, "ep02_next_semicon.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meera = make_portrait("meera")
    arjun = make_portrait("arjun")
    meera.save(OUT / "ep02_meera_avatar.png")
    print("saved:", "ep02_meera_avatar.png")
    arjun.save(OUT / "ep02_arjun_avatar.png")
    print("saved:", "ep02_arjun_avatar.png")
    make_duo(meera, arjun)
    make_electron_flow()
    make_direction_twist()
    make_battery_push()
    make_circuit_loop()
    make_resistor()
    make_ohms_law()
    make_bulb_chip()
    make_next_semicon()


if __name__ == "__main__":
    main()
