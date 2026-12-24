"""Generate stylised hero visuals for Episode 1 scenes 3, 4, 5, 7, 8, 9.

Run with Pillow:
    python scripts/make_ep01_visuals.py
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
S = 2

PROTON = (224, 114, 90)
NEUTRON = (163, 171, 184)
BLUE = (85, 185, 245)
GOLD = (255, 200, 87)
WHITE = (240, 248, 255)
INK = (10, 18, 32)


def sc(value: float) -> int:
    return round(value * S)


def new_canvas(width: int, height: int) -> Image.Image:
    return Image.new("RGBA", (sc(width), sc(height)), (0, 0, 0, 0))


def save(image: Image.Image, width: int, height: int, name: str) -> None:
    image.resize((width, height), Image.Resampling.LANCZOS).save(OUT / name)
    print("saved:", OUT / name)


def add_glow(canvas: Image.Image, ellipses, blur: float) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for box, color, alpha in ellipses:
        draw.ellipse((sc(box[0]), sc(box[1]), sc(box[2]), sc(box[3])),
                     fill=(*color, alpha))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(sc(blur))))


def sphere(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color) -> None:
    cx, cy, r = sc(cx), sc(cy), sc(r)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*color, 255))
    dark = tuple(max(0, int(c * 0.55)) for c in color)
    light = tuple(min(255, c + 65) for c in color)
    draw.arc((cx - r + sc(2), cy - r + sc(2), cx + r - sc(2), cy + r - sc(2)),
             start=15, end=165, fill=(*dark, 150), width=max(1, round(r * 0.18)))
    draw.ellipse((cx - r * 0.62, cy - r * 0.68, cx - r * 0.05, cy - r * 0.18),
                 fill=(*light, 155))
    draw.ellipse((cx - r * 0.55, cy - r * 0.62, cx - r * 0.28, cy - r * 0.38),
                 fill=(255, 255, 255, 180))


def rounded_gradient_layer(canvas: Image.Image, box, radius: float,
                           top, bottom) -> None:
    x0, y0, x1, y1 = (sc(v) for v in box)
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    art = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ad = ImageDraw.Draw(art)
    height = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        f = (y - y0) / height
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(4))
        ad.line([(x0, y), (x1, y)], fill=color)
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1),
                                           radius=sc(radius), fill=255)
    art.putalpha(mask)
    canvas.alpha_composite(art)


def make_circuit() -> None:
    w = h = 720
    canvas = new_canvas(w, h)
    add_glow(canvas, [((90, 90, 630, 630), BLUE, 42),
                      ((210, 210, 510, 510), GOLD, 34)], 62)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(105), sc(105), sc(615), sc(615)),
                           radius=sc(72), fill=(*INK, 235),
                           outline=(120, 185, 240, 120), width=sc(3))
    for x in range(150, 600, 60):
        for y in range(150, 600, 60):
            draw.ellipse((sc(x - 2), sc(y - 2), sc(x + 2), sc(y + 2)),
                         fill=(120, 190, 255, 45))

    nodes = [(180, 230), (540, 230), (360, 575)]
    traces = [
        [(360, 360), (360, 285), (270, 285), (210, 245)],
        [(360, 360), (360, 285), (450, 285), (510, 245)],
        [(360, 360), (360, 470), (360, 540)],
    ]
    for line, color in zip(traces, (BLUE, GOLD, BLUE)):
        pts = [(sc(x), sc(y)) for x, y in line]
        draw.line(pts, fill=(*color, 45), width=sc(17), joint="curve")
        draw.line(pts, fill=(*color, 190), width=sc(5), joint="curve")
        for x, y in line[1:-1]:
            draw.ellipse((sc(x - 8), sc(y - 8), sc(x + 8), sc(y + 8)),
                         fill=(*INK, 255), outline=(*color, 220), width=sc(3))

    for (x, y), color in zip(nodes, (GOLD, BLUE, GOLD)):
        draw.ellipse((sc(x - 34), sc(y - 34), sc(x + 34), sc(y + 34)),
                     fill=(12, 22, 38, 255), outline=(*color, 230), width=sc(5))
        draw.ellipse((sc(x - 13), sc(y - 13), sc(x + 13), sc(y + 13)),
                     fill=(*color, 220))

    rounded_gradient_layer(canvas, (250, 250, 470, 470), 42,
                           (28, 42, 68, 255), (8, 13, 24, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(250), sc(250), sc(470), sc(470)), radius=sc(42),
                           outline=(*GOLD, 235), width=sc(6))
    draw.rounded_rectangle((sc(288), sc(288), sc(432), sc(432)), radius=sc(24),
                           outline=(*BLUE, 160), width=sc(3))
    add_glow(canvas, [((300, 300, 420, 420), BLUE, 150)], 26)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(306), sc(306), sc(414), sc(414)), radius=sc(18),
                           fill=(*BLUE, 215), outline=(225, 246, 255, 230), width=sc(4))
    draw.rounded_rectangle((sc(338), sc(338), sc(382), sc(382)), radius=sc(9),
                           fill=(248, 253, 255, 245))
    save(canvas, w, h, "ep01_circuit.png")


def make_atom_gateway() -> None:
    w = h = 720
    canvas = new_canvas(w, h)
    add_glow(canvas, [((120, 120, 600, 600), BLUE, 58),
                      ((240, 240, 480, 480), GOLD, 48)], 56)

    rng = random.Random(4)
    dots = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for _ in range(380):
        radius = max(95, min(310, rng.gauss(205, 50)))
        angle = rng.uniform(0, math.tau)
        x = 360 + math.cos(angle) * radius
        y = 360 + math.sin(angle) * radius
        r = rng.uniform(1.8, 4.6)
        alpha = int(rng.uniform(55, 190))
        color = WHITE if rng.random() < 0.3 else BLUE
        dd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                   fill=(*color, alpha))
    canvas.alpha_composite(dots)

    draw = ImageDraw.Draw(canvas)
    for dx, dy, r, color in (
        (-34, -22, 32, PROTON), (8, -38, 31, NEUTRON), (38, -8, 30, PROTON),
        (-10, 22, 32, NEUTRON), (-44, 16, 29, NEUTRON), (22, 32, 31, PROTON),
    ):
        sphere(draw, 360 + dx, 360 + dy, r, color)
    add_glow(canvas, [((320, 320, 400, 400), WHITE, 80)], 18)
    save(canvas, w, h, "ep01_atom_gateway.png")


def make_atoms_everywhere() -> None:
    w = h = 800
    canvas = new_canvas(w, h)
    add_glow(canvas, [((70, 70, 730, 730), BLUE, 32)], 70)
    draw = ImageDraw.Draw(canvas)

    satellites = [
        (170, 190, BLUE, "water"), (630, 190, (150, 210, 255), "wind"),
        (170, 610, PROTON, "heart"), (630, 610, GOLD, "chip"),
    ]
    for sx, sy, color, _ in satellites:
        draw.line([(sc(400), sc(400)), (sc(sx), sc(sy))],
                  fill=(*color, 55), width=sc(4))
        draw.ellipse((sc(sx - 118), sc(sy - 118), sc(sx + 118), sc(sy + 118)),
                     fill=(10, 18, 32, 240), outline=(*color, 200), width=sc(4))

    rng = random.Random(9)
    cloud = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cloud)
    for _ in range(150):
        radius = max(55, min(140, rng.gauss(92, 24)))
        angle = rng.uniform(0, math.tau)
        x = 400 + math.cos(angle) * radius
        y = 400 + math.sin(angle) * radius
        r = rng.uniform(1.5, 3.4)
        cd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                   fill=(*(WHITE if rng.random() < 0.3 else BLUE), rng.randint(70, 190)))
    canvas.alpha_composite(cloud)
    draw = ImageDraw.Draw(canvas)
    for dx, dy, r, color in ((-16, -14, 20, PROTON), (16, -10, 19, NEUTRON),
                             (0, 18, 20, PROTON)):
        sphere(draw, 400 + dx, 400 + dy, r, color)

    for sx, sy, color, kind in satellites:
        if kind == "water":
            draw.polygon([(sc(sx), sc(sy - 60)), (sc(sx - 36), sc(sy + 22)),
                          (sc(sx + 36), sc(sy + 22))], fill=(*BLUE, 240))
            draw.ellipse((sc(sx - 40), sc(sy - 2), sc(sx + 40), sc(sy + 62)),
                         fill=(*BLUE, 240))
            draw.ellipse((sc(sx - 18), sc(sy + 12), sc(sx - 4), sc(sy + 34)),
                         fill=(220, 248, 255, 190))
        elif kind == "wind":
            for offset, span in ((-22, 44), (6, 56), (34, 38)):
                box = (sc(sx - span), sc(sy + offset - 24),
                       sc(sx + span), sc(sy + offset + 24))
                draw.arc(box, start=200, end=20, fill=color + (235,),
                         width=sc(8))
                draw.arc((sc(sx - span), sc(sy + offset - 24),
                          sc(sx + span), sc(sy + offset + 24)),
                         start=20, end=70, fill=color + (235,), width=sc(8))
        elif kind == "heart":
            draw.ellipse((sc(sx - 46), sc(sy - 42), sc(sx + 2), sc(sy + 6)),
                         fill=(*color, 240))
            draw.ellipse((sc(sx - 2), sc(sy - 42), sc(sx + 46), sc(sy + 6)),
                         fill=(*color, 240))
            draw.polygon([(sc(sx - 42), sc(sy - 8)), (sc(sx + 42), sc(sy - 8)),
                          (sc(sx), sc(sy + 56))], fill=(*color, 240))
            draw.ellipse((sc(sx - 30), sc(sy - 32), sc(sx - 12), sc(sy - 14)),
                         fill=(255, 240, 230, 170))
        else:
            draw.rounded_rectangle((sc(sx - 42), sc(sy - 42), sc(sx + 42), sc(sy + 42)),
                                   radius=sc(12), fill=(12, 22, 38, 255),
                                   outline=(*GOLD, 235), width=sc(5))
            draw.rounded_rectangle((sc(sx - 22), sc(sy - 22), sc(sx + 22), sc(sy + 22)),
                                   radius=sc(7), fill=(*BLUE, 210),
                                   outline=(220, 245, 255, 220), width=sc(3))
            for i in range(-2, 3):
                off = i * 17
                draw.line([(sc(sx + off), sc(sy - 52)), (sc(sx + off), sc(sy - 42))],
                          fill=(*GOLD, 220), width=sc(5))
                draw.line([(sc(sx + off), sc(sy + 42)), (sc(sx + off), sc(sy + 52))],
                          fill=(*GOLD, 220), width=sc(5))
                draw.line([(sc(sx - 52), sc(sy + off)), (sc(sx - 42), sc(sy + off))],
                          fill=(*GOLD, 220), width=sc(5))
                draw.line([(sc(sx + 42), sc(sy + off)), (sc(sx + 52), sc(sy + off))],
                          fill=(*GOLD, 220), width=sc(5))
    save(canvas, w, h, "ep01_atoms_everywhere.png")


def make_nucleus() -> None:
    w = h = 640
    canvas = new_canvas(w, h)
    add_glow(canvas, [((50, 50, 590, 590), GOLD, 55),
                      ((160, 160, 480, 480), BLUE, 38)], 56)
    draw = ImageDraw.Draw(canvas)
    cluster = [
        (-78, -46, 52, NEUTRON), (0, -84, 51, PROTON), (78, -44, 52, NEUTRON),
        (-96, 28, 50, PROTON), (-18, -18, 54, NEUTRON), (60, 18, 52, PROTON),
        (-42, 76, 52, NEUTRON), (38, 84, 50, PROTON), (4, 34, 48, NEUTRON),
        (96, 54, 42, NEUTRON), (-100, 62, 40, PROTON),
    ]
    for dx, dy, r, color in cluster:
        sphere(draw, 320 + dx, 320 + dy, r, color)
    add_glow(canvas, [((260, 260, 380, 380), WHITE, 60)], 20)
    save(canvas, w, h, "ep01_nucleus.png")


def make_electrons() -> None:
    w = h = 720
    canvas = new_canvas(w, h)
    add_glow(canvas, [((90, 90, 630, 630), BLUE, 62)], 70)
    rng = random.Random(21)
    haze = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(haze)
    for _ in range(18):
        radius = max(130, min(290, rng.gauss(205, 42)))
        angle = rng.uniform(0, math.tau)
        x = 360 + math.cos(angle) * radius
        y = 360 + math.sin(angle) * radius
        r = rng.uniform(22, 44)
        hd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                   fill=(*BLUE, 46))
    canvas.alpha_composite(haze.filter(ImageFilter.GaussianBlur(sc(34))))

    cloud = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cloud)
    for _ in range(620):
        radius = max(105, min(320, rng.gauss(215, 55)))
        angle = rng.uniform(0, math.tau)
        x = 360 + math.cos(angle) * radius
        y = 360 + math.sin(angle) * radius
        r = rng.uniform(1.4, 4.0)
        color = WHITE if rng.random() < 0.32 else BLUE
        cd.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                   fill=(*color, rng.randint(60, 205)))
    canvas.alpha_composite(cloud)

    draw = ImageDraw.Draw(canvas)
    for dx, dy, r, color in ((-18, -12, 24, PROTON), (18, -10, 23, NEUTRON),
                             (0, 20, 24, PROTON)):
        sphere(draw, 360 + dx, 360 + dy, r, color)
    add_glow(canvas, [((330, 330, 390, 390), WHITE, 75)], 14)
    save(canvas, w, h, "ep01_electrons.png")


def make_current_tease() -> None:
    w, h = 800, 480
    canvas = new_canvas(w, h)
    add_glow(canvas, [((60, 90, 740, 390), BLUE, 48),
                      ((200, 160, 600, 320), GOLD, 28)], 58)

    rounded_gradient_layer(canvas, (70, 178, 730, 302), 58,
                           (30, 48, 78, 255), (8, 14, 26, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(70), sc(178), sc(730), sc(302)), radius=sc(58),
                           outline=(*GOLD, 215), width=sc(5))
    draw.rounded_rectangle((sc(102), sc(206), sc(698), sc(274)), radius=sc(32),
                           outline=(*BLUE, 95), width=sc(2))

    glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    rng = random.Random(12)
    dots = []
    for i in range(26):
        x = 128 + i * 21.5 + rng.uniform(-5, 5)
        y = 240 + rng.uniform(-13, 13)
        r = rng.uniform(9, 14)
        dots.append((x, y, r))
        gd.ellipse((sc(x - r * 2.4), sc(y - r * 2.4), sc(x + r * 2.4), sc(y + r * 2.4)),
                   fill=(*BLUE, 75))
    canvas.alpha_composite(glow_layer.filter(ImageFilter.GaussianBlur(sc(14))))

    draw = ImageDraw.Draw(canvas)
    for x, y, r in dots:
        draw.line([(sc(x - r * 3.4), sc(y)), (sc(x - r), sc(y))],
                  fill=(*BLUE, 70), width=sc(5))
        draw.ellipse((sc(x - r), sc(y - r), sc(x + r), sc(y + r)),
                     fill=(*BLUE, 235))
        draw.ellipse((sc(x - r * 0.62), sc(y - r * 0.66),
                      sc(x - r * 0.08), sc(y - r * 0.12)),
                     fill=(235, 250, 255, 245))

    for x in (390, 500, 610):
        draw.line([(sc(x - 40), sc(112)), (sc(x), sc(142))],
                  fill=(*GOLD, 175), width=sc(6))
        draw.line([(sc(x), sc(142)), (sc(x - 40), sc(172))],
                  fill=(*GOLD, 175), width=sc(6))
    save(canvas, w, h, "ep01_current_tease.png")


def make_support_icons() -> None:
    """Small supporting component icons for the poster rows."""
    # resistor
    w, h = 240, 140
    canvas = new_canvas(w, h)
    add_glow(canvas, [((24, 26, 216, 114), BLUE, 46)], 24)
    rounded_gradient_layer(canvas, (56, 42, 184, 98), 22,
                           (34, 48, 74, 255), (8, 13, 24, 255))
    draw = ImageDraw.Draw(canvas)
    draw.line([(sc(8), sc(70)), (sc(56), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.line([(sc(184), sc(70)), (sc(232), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.rounded_rectangle((sc(56), sc(42), sc(184), sc(98)), radius=sc(22),
                           outline=(210, 224, 242, 220), width=sc(4))
    for x, color in ((78, BLUE), (100, GOLD), (122, PROTON), (144, NEUTRON), (162, GOLD)):
        draw.rectangle((sc(x - 5), sc(46), sc(x + 5), sc(94)), fill=(*color, 235))
    save(canvas, w, h, "ep01_resistor.png")

    # capacitor
    w, h = 220, 140
    canvas = new_canvas(w, h)
    add_glow(canvas, [((28, 26, 192, 114), GOLD, 42)], 24)
    draw = ImageDraw.Draw(canvas)
    draw.line([(sc(8), sc(70)), (sc(90), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.line([(sc(130), sc(70)), (sc(212), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.rounded_rectangle((sc(90), sc(24), sc(102), sc(116)), radius=sc(6),
                           fill=(*BLUE, 240))
    draw.rounded_rectangle((sc(118), sc(24), sc(130), sc(116)), radius=sc(6),
                           fill=(*GOLD, 240))
    save(canvas, w, h, "ep01_capacitor.png")

    # diode
    w, h = 240, 140
    canvas = new_canvas(w, h)
    add_glow(canvas, [((28, 26, 212, 114), BLUE, 44)], 24)
    draw = ImageDraw.Draw(canvas)
    draw.line([(sc(8), sc(70)), (sc(84), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.line([(sc(160), sc(70)), (sc(232), sc(70))], fill=(206, 216, 230, 235), width=sc(7))
    draw.polygon([(sc(84), sc(32)), (sc(84), sc(108)), (sc(156), sc(70))],
                 fill=(*GOLD, 235))
    draw.line([(sc(162), sc(30)), (sc(162), sc(110))], fill=(235, 246, 255, 240),
              width=sc(8))
    save(canvas, w, h, "ep01_diode.png")

    # battery
    w, h = 260, 140
    canvas = new_canvas(w, h)
    add_glow(canvas, [((32, 28, 228, 112), GOLD, 42)], 24)
    rounded_gradient_layer(canvas, (50, 38, 210, 102), 18,
                           (34, 48, 74, 255), (8, 13, 24, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(50), sc(38), sc(210), sc(102)), radius=sc(18),
                           outline=(*GOLD, 230), width=sc(5))
    draw.rounded_rectangle((sc(210), sc(58), sc(232), sc(82)), radius=sc(7),
                           fill=(206, 216, 230, 235))
    draw.line([(sc(130), sc(46)), (sc(130), sc(94))], fill=(120, 190, 255, 110), width=sc(3))
    draw.line([(sc(72), sc(70)), (sc(108), sc(70))], fill=(*BLUE, 245), width=sc(9))
    draw.line([(sc(90), sc(52)), (sc(90), sc(88))], fill=(*BLUE, 245), width=sc(9))
    draw.line([(sc(152), sc(70)), (sc(188), sc(70))], fill=(*GOLD, 245), width=sc(9))
    save(canvas, w, h, "ep01_battery.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    make_circuit()
    make_atom_gateway()
    make_atoms_everywhere()
    make_nucleus()
    make_electrons()
    make_current_tease()
    make_support_icons()
