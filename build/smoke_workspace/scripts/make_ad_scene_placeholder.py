"""Procedurally build the ad_scene placeholder photo (sunlit spa corner).

Run from the repo root:
    custom_clips/02_copper_current/.venv/Scripts/python.exe scripts/make_ad_scene_placeholder.py

Writes assets/ad_scene/placeholder_salon.png (1080x1920 RGB). Deterministic.
This is a stand-in environment plate until real/AI photography is generated.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "ad_scene" / "placeholder_salon.png"
W, H = 1080, 1920


def gradient():
    stops = [(0.0, (240, 221, 196)), (0.42, (224, 181, 146)),
             (0.74, (189, 122, 92)), (1.0, (140, 84, 66))]
    rows = np.zeros((H, 3), dtype=np.float32)
    for y in range(H):
        u = y / (H - 1)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= u <= b:
                k = (u - a) / (b - a)
                rows[y] = np.asarray(ca) + (np.asarray(cb) - np.asarray(ca)) * k
                break
    array = np.repeat(rows[:, None, :], W, axis=1).astype(np.uint8)
    return Image.fromarray(array, "RGB").convert("RGBA")


def leaf(layer, cx, cy, length, width, angle, colour):
    size = int(max(length, width) * 1.7) | 1
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    c = size / 2.0
    draw.ellipse((c - length / 2, c - width / 2, c + length / 2, c + width / 2), fill=colour)
    draw.line((c - length / 2 + 6, c, c + length / 2 - 6, c), fill=(0, 0, 0, 26), width=max(2, int(width * 0.06)))
    tile = tile.rotate(angle, resample=Image.Resampling.BICUBIC)
    layer.alpha_composite(tile, (int(cx - size / 2), int(cy - size / 2)))


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    base = gradient()

    # soft window light shafts
    shafts = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(shafts)
    draw.polygon([(60, -80), (430, -80), (900, 980), (470, 980)], fill=(255, 240, 210, 72))
    draw.polygon([(520, -80), (700, -80), (1080, 700), (1000, 700)], fill=(255, 236, 204, 44))
    shafts = shafts.filter(ImageFilter.GaussianBlur(46))
    base = Image.alpha_composite(base, shafts)

    # arched niche in the wall
    niche = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(niche)
    d.rectangle((150, 560, 780, 1520), fill=(178, 100, 74, 255))
    d.ellipse((150, 250, 780, 880), fill=(178, 100, 74, 255))
    niche = niche.filter(ImageFilter.GaussianBlur(2.2))
    base = Image.alpha_composite(base, niche)

    # inner arch shade + sun disc
    inner = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(inner)
    d.rectangle((186, 590, 744, 1520), fill=(160, 86, 64, 255))
    d.ellipse((186, 286, 744, 850), fill=(160, 86, 64, 255))
    d.ellipse((330, 470, 620, 760), fill=(238, 190, 122, 220))
    inner = inner.filter(ImageFilter.GaussianBlur(9))
    base = Image.alpha_composite(base, inner)

    # floor ledge
    floor = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(floor)
    d.rectangle((0, 1520, W, H), fill=(150, 92, 72, 255))
    d.rectangle((0, 1520, W, 1548), fill=(214, 168, 120, 190))
    floor = floor.filter(ImageFilter.GaussianBlur(5))
    base = Image.alpha_composite(base, floor)

    # vase shadow
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((300, 1600, 780, 1720), fill=(60, 34, 28, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(30))
    base = Image.alpha_composite(base, shadow)

    # vase
    vase = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(vase)
    d.ellipse((338, 1330, 642, 1660), fill=(243, 233, 216, 255))
    d.rectangle((430, 1270, 548, 1372), fill=(238, 226, 206, 255))
    d.ellipse((412, 1250, 566, 1300), fill=(250, 242, 228, 255))
    d.arc((356, 1350, 470, 1640), 100, 250, fill=(214, 196, 172, 200), width=14)
    d.ellipse((430, 1258, 548, 1292), fill=(120, 82, 62, 255))
    vase = vase.filter(ImageFilter.GaussianBlur(1.6))
    base = Image.alpha_composite(base, vase)

    # eucalyptus stems and leaves
    stems = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(stems)
    branches = [
        ((486, 1272), (352, 900), (300, 700)),
        ((492, 1272), (520, 860), (590, 640)),
        ((478, 1272), (432, 980), (420, 760)),
        ((498, 1272), (610, 1000), (720, 840)),
    ]
    for (x0, y0), (x1, y1), (x2, y2) in branches:
        d.line((x0, y0, x1, y1, x2, y2), fill=(78, 98, 80, 255), width=8, joint="curve")
    base = Image.alpha_composite(base, stems)

    foliage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sage, sage_dark, sage_light = (98, 122, 98, 255), (62, 84, 68, 255), (132, 152, 122, 255)
    leaves = [
        (350, 880, 150, 64, 62, sage), (392, 812, 132, 58, -28, sage_dark),
        (300, 760, 124, 54, 84, sage_light), (342, 706, 116, 50, -18, sage),
        (520, 880, 150, 64, 118, sage), (556, 800, 134, 56, 30, sage_dark),
        (596, 706, 120, 52, 70, sage_light), (588, 660, 108, 46, -22, sage),
        (430, 1000, 138, 58, 150, sage_dark), (416, 900, 128, 54, 18, sage),
        (432, 800, 114, 48, 100, sage_light), (626, 1020, 140, 58, 168, sage),
        (686, 940, 122, 52, 22, sage_dark), (718, 852, 106, 46, 96, sage_light),
    ]
    for cx, cy, length, width, angle, colour in leaves:
        leaf(foliage, cx, cy, length, width, angle, colour)
    base = Image.alpha_composite(base, foliage)

    # out-of-focus foreground leaves framing the corners
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for cx, cy, length, width, angle, colour in [
        (1040, 1280, 420, 190, 74, (44, 62, 52, 225)),
        (930, 1500, 330, 150, -38, (50, 70, 58, 205)),
        (60, 1700, 380, 170, 36, (46, 64, 54, 220)),
        (150, 1870, 320, 150, -62, (54, 74, 60, 195)),
        (1050, 240, 300, 140, 118, (52, 72, 58, 170)),
    ]:
        leaf(fg, cx, cy, length, width, angle, colour)
    fg = fg.filter(ImageFilter.GaussianBlur(11))
    base = Image.alpha_composite(base, fg)

    # warm haze from the top-left window
    haze = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(haze).ellipse((-260, -320, 760, 700), fill=(255, 236, 204, 105))
    haze = haze.filter(ImageFilter.GaussianBlur(110))
    base = Image.alpha_composite(base, haze)

    base.convert("RGB").save(OUT, optimize=False)
    print("placeholder:", OUT, base.size)


if __name__ == "__main__":
    main()
