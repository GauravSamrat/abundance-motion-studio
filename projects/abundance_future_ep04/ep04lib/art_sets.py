"""Scene sets (drawing room, laboratory, time stream, sphinx lawn) for Episode 04."""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from art_common import (W, H, INK, CAST, rgb, shade, mix, P, E, R, L, vgrad, glow, vignette,
                        grain, draw_bust, draw_figure, draw_glass, draw_plate_food, draw_watch,
                        draw_leaf, draw_flower, draw_clock_face, draw_machine, draw_sphinx)


def new_img(top="#2A1712", bottom="#0D0807"):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    vgrad(img, top, bottom)
    return img


def soft_ellipse(img, box, colour, blur=60, alpha=120):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([int(v) for v in box], fill=rgb(colour) + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def bokeh(img, n=18, seed=3, colour="#FFB45A", area=(0, 0, W, H), rmax=46, alpha=70):
    rng = random.Random(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rng.uniform(area[0], area[2]); y = rng.uniform(area[1], area[3]); r = rng.uniform(8, rmax)
        d.ellipse([x - r, y - r, x + r, y + r], fill=rgb(colour) + (rng.randint(alpha // 2, alpha),))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(6)))


# ============================================================ drawing room
def fire(img, cx, base_y, s=1.0, intensity=1.0, seed=5):
    d = ImageDraw.Draw(img)
    # fireplace surround
    P(d, [(cx - 260 * s, base_y), (cx - 250 * s, base_y - 330 * s), (cx - 190 * s, base_y - 380 * s), (cx + 190 * s, base_y - 380 * s),
          (cx + 250 * s, base_y - 330 * s), (cx + 260 * s, base_y), (cx + 190 * s, base_y), (cx + 180 * s, base_y - 270 * s),
          (cx + 120 * s, base_y - 320 * s), (cx - 120 * s, base_y - 320 * s), (cx - 180 * s, base_y - 270 * s), (cx - 190 * s, base_y)], "#4A2C20", INK, max(3, int(6 * s)))
    # mantel shelf
    P(d, [(cx - 300 * s, base_y - 378 * s), (cx + 300 * s, base_y - 378 * s), (cx + 280 * s, base_y - 408 * s), (cx - 280 * s, base_y - 408 * s)], "#5E3A28", INK, max(3, int(6 * s)))
    P(d, [(cx - 210 * s, base_y - 330 * s), (cx + 210 * s, base_y - 330 * s), (cx + 180 * s, base_y - 280 * s), (cx - 180 * s, base_y - 280 * s)], "#1A0E0A", INK, max(2, int(4 * s)))
    # logs
    P(d, [(cx - 150 * s, base_y - 26 * s), (cx + 150 * s, base_y - 30 * s), (cx + 150 * s, base_y - 2 * s), (cx - 150 * s, base_y - 2 * s)], "#3A2418", INK, max(2, int(4 * s)))
    # flames (layered tongues)
    rng = random.Random(seed)
    for i, (dx, w, h, col) in enumerate([(-70, 70, 150, "#E0602A"), (30, 90, 190, "#F08A2E"), (-10, 60, 130, "#FFC04A"), (80, 55, 120, "#D94E22"), (-100, 45, 100, "#F6A63C")]):
        w *= s; h *= (0.8 + 0.25 * intensity); dx *= s
        pts = [(cx + dx - w / 2, base_y - 20 * s), (cx + dx - w * 0.2, base_y - 20 * s - h * 0.5), (cx + dx + rng.uniform(-8, 8), base_y - 20 * s - h),
               (cx + dx + w * 0.3, base_y - 20 * s - h * 0.45), (cx + dx + w / 2, base_y - 20 * s)]
        P(d, pts, col, None, 0)
    glow(img, cx, base_y - 110 * s, 420 * s, "#FF9A3C", 0.55 * intensity)
    # hearth
    P(d, [(cx - 290 * s, base_y), (cx + 290 * s, base_y), (cx + 320 * s, base_y + 40 * s), (cx - 320 * s, base_y + 40 * s)], "#3A231A", INK, max(3, int(5 * s)))


def room_door(img, x0, y0, x1, y1, open_=True, blue=True):
    d = ImageDraw.Draw(img)
    # frame
    R(d, (x0 - 26, y0 - 26, x1 + 26, y1 + 8), "#3A231A", INK, 6)
    R(d, (x0, y0, x1, y1), "#120C0A", INK, 5)
    if open_:
        # opening: dark corridor with cold blue spill
        vgrad(img, "#22364E", "#0E1724", (x0 + 6, y0 + 6, x1 - 6, y1 - 4))
        if blue:
            glow(img, (x0 + x1) // 2, (y0 + y1) // 2, 420, "#5A8EC9", 0.55)
            # floor spill
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            ld.polygon([(x0 + 10, y1), (x1 - 10, y1), (x1 + 330, H), (x0 - 260, H)], fill=(70, 110, 165, 62))
            img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(18)))
        # door leaf swung inward (perspective)
        P(d, [(x0, y0), (x0 - 70, y0 + 40), (x0 - 70, y1 - 40), (x0, y1)], "#4A2C1E", INK, 6)
        P(d, [(x0 - 56, y0 + 60), (x0 - 14, y0 + 30), (x0 - 14, y1 - 40), (x0 - 56, y1 - 70)], "#5A3726", "#2B1810", 3)
        E(d, (x0 - 34, (y0 + y1) // 2, x0 - 20, (y0 + y1) // 2 + 16), "#D6A454", INK, 2)
    else:
        R(d, (x0 + 10, y0 + 10, x1 - 10, y1 - 8), "#4A2C1E", INK, 4)
        for ry in (0.28, 0.55, 0.80):
            ry_ = y0 + (y1 - y0) * ry
            R(d, (x0 + 40, ry_ - 78, x1 - 40, ry_ + 78), "#573425", "#2B1810", 3)
        E(d, (x1 - 56, (y0 + y1) // 2, x1 - 36, (y0 + y1) // 2 + 20), "#D6A454", INK, 3)


def room_guest_row(img, guests, y=505, s=0.5, expressions=None, mouths=None, look_flip=False):
    """guests: list of (who, x, variant)."""
    expressions = expressions or {}
    mouths = mouths or {}
    for who, x, variant in guests:
        draw_bust(img, x, y, s, who, expr=expressions.get(who, "neutral"), variant=variant,
                  mouth=mouths.get(who, "line"), eyes="open")


def room_table(img, x0=60, x1=1280, top=735, guests_x=None, glasses_x=None, plates_x=None):
    d = ImageDraw.Draw(img)
    # table top trapezoid
    P(d, [(x0 + 40, top), (x1 - 30, top - 26), (x1 + 40, top + 72), (x0 - 40, top + 96)], "#5E3A24", INK, 6)
    P(d, [(x0 + 40, top), (x1 - 30, top - 26), (x1 - 20, top - 6), (x0 + 44, top + 20)], "#7A4D30", "#2B1810", 3)
    # front panel
    P(d, [(x0 - 40, top + 96), (x1 + 40, top + 72), (x1 + 20, top + 150), (x0 - 20, top + 176)], "#3E2518", INK, 6)
    # table runner
    P(d, [(x0 + 240, top + 6), (x1 - 200, top - 14), (x1 - 170, top + 48), (x0 + 260, top + 76)], "#7C2A2A", "#4A1818", 3)
    # plates and glasses
    gx = glasses_x or [200, 420, 640, 860, 1080, 1230]
    for i, x in enumerate(gx):
        draw_plate_food_plain = [(x - 44, top + 20), (x + 44, top + 14), (x + 52, top + 38), (x - 52, top + 44)]
        P(d, draw_plate_food_plain, "#E7DFCF", INK, 3)
        E(d, (x - 30, top + 22, x + 30, top + 38), "#F3EEE2", "#9A9184", 2)
        if i % 2 == 0:
            draw_glass(img, x + 58, top + 8, 0.34, wine=True, level=0.5)
    # candle sticks
    for cx in (x0 + 120, x1 - 150):
        R(d, (cx - 8, top - 70, cx + 8, top + 6), "#D8C9A8", INK, 3)
        P(d, [(cx - 12, top - 70), (cx, top - 106), (cx + 12, top - 70)], "#FFD27A", "#C98A2A", 2)
        glow(img, cx, top - 96, 120, "#FFC35A", 0.5)


def room_chair(img, cx, floor_y=1010, s=1.0, sitter=None, variant="normal", mouth="line", expr="neutral", with_tt=False):
    d = ImageDraw.Draw(img)
    w = 150 * s
    # high-back armchair facing camera-left (host's chair front right)
    P(d, [(cx - w, floor_y), (cx - w * 0.94, floor_y - 330 * s), (cx - w * 0.6, floor_y - 400 * s), (cx + w * 0.6, floor_y - 400 * s),
          (cx + w * 0.94, floor_y - 330 * s), (cx + w, floor_y), (cx + w * 0.7, floor_y), (cx + w * 0.66, floor_y - 250 * s),
          (cx - w * 0.66, floor_y - 250 * s), (cx - w * 0.7, floor_y)], "#5A2A22", INK, 6)
    P(d, [(cx - w * 0.74, floor_y - 250 * s), (cx + w * 0.74, floor_y - 250 * s), (cx + w * 0.8, floor_y - 120 * s), (cx - w * 0.8, floor_y - 120 * s)], "#7A3A2E", INK, 5)
    # arms
    P(d, [(cx - w * 1.08, floor_y - 250 * s), (cx - w * 0.7, floor_y - 250 * s), (cx - w * 0.7, floor_y - 200 * s), (cx - w * 1.08, floor_y - 200 * s)], "#3E1C18", INK, 5)
    P(d, [(cx + w * 0.7, floor_y - 250 * s), (cx + w * 1.08, floor_y - 250 * s), (cx + w * 1.08, floor_y - 200 * s), (cx + w * 0.7, floor_y - 200 * s)], "#3E1C18", INK, 5)
    if with_tt:
        draw_figure(img, cx, floor_y - 100 * s, 520 * s, "tt", variant=variant, pose="stand", mouth=mouth, expr=expr, seated=True, hold_glass=True)


def room_base(door_open=False, night=False, fire_intensity=1.0, passage_dark=True, lamp_level=1.0):
    img = new_img("#3A1F1A" if not night else "#241310", "#140B09")
    d = ImageDraw.Draw(img)
    # back wall panels
    for x in range(0, 1920, 240):
        R(d, (x + 14, 80, x + 226, 720), "#472520" if not night else "#331B17", "#2A1411", 4)
        R(d, (x + 40, 120, x + 200, 420), "#4F2A23" if not night else "#381D19", "#2E1512", 3)
    # picture frame
    R(d, (760, 150, 1000, 330), "#2B1810", INK, 6)
    R(d, (780, 170, 980, 310), "#5E6E62", INK, 3)
    P(d, [(800, 300), (860, 215), (900, 260), (935, 205), (970, 300)], "#7C8F7E", None, 0)
    # wainscot + floor
    R(d, (0, 720, W, 820), "#3A2018", INK, 5)
    vgrad(img, "#4A2B1C", "#1E120C", (0, 820, W, H))
    d = ImageDraw.Draw(img)
    for i in range(-6, 14):
        L(d, [(i * 160 + 40, 820), (i * 260 - 300, H)], "#2A180F", 3)
    # rug
    P(d, [(430, 880), (1420, 850), (1830, H), (160, H)], "#6A2622", INK, 6)
    P(d, [(510, 900), (1360, 876), (1700, H - 10), (280, H - 10)], "#8A3A2A", "#4A1A16", 4)
    P(d, [(620, 924), (1260, 906), (1480, H - 24), (450, H - 24)], "#6A2622", "#4A1A16", 3)
    # fireplace centre
    fire(img, 1010, 745, 1.0, fire_intensity)
    draw_clock_face(img, 1010, 300, 46, 10, 10)
    # wall lamps
    for lx in (560, 1510):
        P(d, [(lx - 26, 470), (lx + 26, 470), (lx + 14, 520), (lx - 14, 520)], "#C9A24E", INK, 4)
        P(d, [(lx - 34, 470), (lx - 16, 410), (lx + 16, 410), (lx + 34, 470)], "#F6D690" if not night else "#C99A4A", INK, 4)
        glow(img, lx, 440, 190, "#FFC66A", 0.42 * lamp_level)
    # dark passage to laboratory (screen-right)
    if passage_dark:
        R(d, (1690, 330, 1840, 830), "#120C0A", INK, 6)
        L(d, [(1700, 340), (1700, 820)], "#0A0706", 4)
    # door screen-left
    room_door(img, 160, 270, 430, 830, open_=door_open, blue=door_open)
    if night:
        arr = np.asarray(img).astype(np.float32)
        arr[..., 0] *= 0.86; arr[..., 1] *= 0.80; arr[..., 2] *= 0.82
        img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    return img


def room_wide(door_open=False, night=False, guests=None, tt_door=None, tt_seated=None,
              fire_intensity=1.0, lamp_level=1.0, show_table=True, expressions=None, mouths=None,
              footprint=False, chair_empty=True, extra_tt_walk=None, editor_fg=False):
    img = room_base(door_open=door_open, night=night, fire_intensity=fire_intensity,
                    passage_dark=True, lamp_level=lamp_level)
    d = ImageDraw.Draw(img)
    # guests behind table
    if guests is None:
        guests = [("psychologist", 310, "normal"), ("medical_man", 500, "normal"), ("editor", 700, "normal"),
                  ("filby", 900, "normal"), ("narrator", 1100, "normal")]
    if guests:
        room_guest_row(img, guests, y=520, s=0.52, expressions=expressions, mouths=mouths)
    if show_table:
        room_table(img)
    if tt_seated:
        variant, mouth, expr = tt_seated
        # TT at host chair front-right, body turned left toward table; draw bust above chair back
        draw_bust(img, 1560, 640, 1.15, "tt", expr=expr, variant=variant, mouth=mouth)
        room_chair(img, 1560, 1010, 1.05, with_tt=False)
    elif chair_empty:
        room_chair(img, 1560, 1010, 1.05, with_tt=False)
    if tt_door:
        variant = tt_door
        draw_figure(img, 300, 840, 470, "tt", variant=variant, pose="limp", mouth="small", expr="shaken")
    if extra_tt_walk:
        x, variant, pose = extra_tt_walk
        # dust footprints on rug
        rng = random.Random(4)
        for k in range(6):
            fx = x + 120 + k * 48; fy = 980 + (k % 2) * 12
            E(d, (fx - 18, fy - 7, fx + 18, fy + 7), "#8E847A", None, 0)
        draw_figure(img, x, 960, 540, "tt", variant=variant, pose=pose, mouth="line", expr="tired")
    if editor_fg:
        # back of Editor's head / shoulder, bottom-left foreground silhouette
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([40, 690, 340, 1010], fill=(18, 12, 10, 245))
        ld.polygon([(0, 900), (150, 820), (420, 900), (480, H), (0, H)], fill=(18, 12, 10, 245))
        ld.ellipse([90, 640, 310, 760], fill=(26, 18, 14, 240))
        img.alpha_composite(layer)
    vignette(img, 0.42)
    return img


# ============================================================ soft portrait backgrounds
def bg_room_blur(side="right", warmth=1.0, dark=False):
    img = new_img("#3A1F1A", "#120A08")
    glow(img, 560 if side == "right" else 1360, 560, 560, "#FF9A3C", 0.5 * warmth)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 260):
        R(d, (x + 20, 60, x + 240, 760), "#472520" if not dark else "#2C1814", "#2A1411", 4)
    R(d, (0, 760, W, H), "#2A1610", INK, 4)
    draw_clock_face(img, 420 if side == "right" else 1500, 300, 44, 10, 10)
    bokeh(img, 16, seed=11, colour="#FFB45A", area=(0, 200, W, 800), rmax=52, alpha=75)
    img = img.filter(ImageFilter.GaussianBlur(7))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.alpha_composite(layer)
    vignette(img, 0.5)
    return img


def bg_lab_blur(dark=False):
    img = new_img("#7E99AA" if not dark else "#31424E", "#22323D" if not dark else "#101920")
    d = ImageDraw.Draw(img)
    # high window screen-right
    R(d, (1240, 70, 1770, 520), "#20303A", INK, 8)
    R(d, (1262, 92, 1748, 498), "#CFE6F2", INK, 4)
    L(d, [(1505, 92), (1505, 498)], "#20303A", 10)
    L(d, [(1262, 295), (1748, 295)], "#20303A", 10)
    # shelves
    for y in (300, 440, 580):
        R(d, (80, y, 720, y + 18), "#5A4636", INK, 4)
        for x in range(100, 700, 46):
            R(d, (x, y - 60, x + 26, y), ["#7A5A3A", "#4A6A7A", "#8A4A3A", "#6A7A4A"][x % 4], INK, 2)
    # floor
    R(d, (0, 800, W, H), "#3A4046", INK, 4)
    for i in range(-4, 12):
        L(d, [(i * 200, 800), (i * 260 - 200, H)], "#2B3036", 3)
    img = img.filter(ImageFilter.GaussianBlur(5))
    vignette(img, 0.35)
    return img


def bg_stream_blur(night=False, green=False):
    top, bottom = ("#1B2E4A", "#0C1726") if night else ("#F4C56A", "#C96A2E")
    if green:
        top, bottom = "#8FB06A", "#2F4A2A"
    img = new_img(top, bottom)
    d = ImageDraw.Draw(img)
    rng = random.Random(21)
    for _ in range(26):
        y = rng.randint(40, H - 40)
        x = rng.randint(-200, W)
        col = (255, 240, 200, rng.randint(40, 120)) if not night else (160, 190, 240, rng.randint(30, 90))
        L(d, [(x, y), (x + rng.randint(260, 900), y + rng.randint(-14, 14))], col, rng.randint(4, 18))
    img = img.filter(ImageFilter.GaussianBlur(9))
    vignette(img, 0.35)
    return img


def bg_lawn_blur(dusk=False, hail=0.0):
    top, bottom = ("#E9C890", "#A8B27A") if not dusk else ("#5A4A6A", "#3A3038")
    img = new_img(top, bottom)
    d = ImageDraw.Draw(img)
    # sky band + bushes + lawn
    vgrad(img, "#8FB4CE" if not dusk else "#4A4468", "#F1D9A8" if not dusk else "#B07A5A", (0, 0, W, 430))
    d = ImageDraw.Draw(img)
    for i in range(14):
        bx = 40 + i * 150
        E(d, (bx - 120, 330, bx + 130, 560), "#4E6E3A" if not dusk else "#2E3A2A", INK, 5)
    vgrad(img, "#9DB05E" if not dusk else "#4A5A3A", "#6A8A3E" if not dusk else "#2E3A24", (0, 560, W, H))
    d = ImageDraw.Draw(img)
    rng = random.Random(8)
    for _ in range(120):
        x = rng.randint(0, W); y = rng.randint(600, H - 10)
        L(d, [(x, y), (x - 6, y - 22)], "#5E8A3A", 3)
    if hail > 0:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for _ in range(int(220 * hail)):
            x = rng.randint(0, W); y = rng.randint(0, H); r = rng.randint(3, 8)
            ld.line([(x, y), (x - 10, y + 26)], fill=(235, 242, 248, rng.randint(90, 170)), width=3)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    img = img.filter(ImageFilter.GaussianBlur(4))
    vignette(img, 0.32)
    return img


def portrait(who, s=2.4, cx=960, cy=470, expr="neutral", mouth="line", variant="normal",
            bg="room", eyes="open", tilt=0.0, side="right", flip=False):
    if bg == "room":
        img = bg_room_blur(side=side)
    elif bg == "lab":
        img = bg_lab_blur()
    elif bg == "stream":
        img = bg_stream_blur()
    elif bg == "green":
        img = bg_stream_blur(green=True)
    elif bg == "lawn":
        img = bg_lawn_blur()
    elif bg == "dusk":
        img = bg_lawn_blur(dusk=True)
    else:
        img = new_img("#241713", "#0D0807")
    draw_bust(img, cx, cy, s, who, expr=expr, mouth=mouth, variant=variant, eyes=eyes, tilt=tilt, flip=flip)
    vignette(img, 0.35)
    return img
