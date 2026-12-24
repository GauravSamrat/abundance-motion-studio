"""Pillow textures for the Blender-rendered 3D hero (S1 / S9).

The hero itself is modelled, lit and rendered in Blender by
``scripts/wireless_3d_hero.py`` (run on Colab, or locally with ``bpy``). This
helper only paints the two flat image textures that the 3D meshes carry:

    hero3d_screen.png   phone display: blue flux gradient, dynamic island,
                        glass battery widget with a charged green battery
    hero3d_paper.png    paper slip: gold highlight bar, pale text lines, blue
                        dot and the folded top-right corner

Run (any Python with Pillow; no Blender needed):
    python scripts/make_wireless_hero_textures.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images" / "wireless" / "hero3d_tex"

GOLD = (255, 200, 61)
GOLD_DEEP = (232, 166, 28)
PARROT = (126, 217, 87)


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _grad(size, stops):
    """Vertical multi-stop gradient RGB image. stops: [(pos, (r,g,b)), ...]."""
    w, h = size
    ys = np.linspace(0.0, 1.0, h)
    cols = np.zeros((h, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (ys >= p0) & (ys <= p1)
        t = (ys[m] - p0) / max(1e-6, p1 - p0)
        for k in range(3):
            cols[m, k] = c0[k] + (c1[k] - c0[k]) * t
    cols[ys < stops[0][0]] = stops[0][1]
    cols[ys > stops[-1][0]] = stops[-1][1]
    arr = np.repeat(cols[:, None, :], w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def _rrect(d, box, radius, **kw):
    d.rounded_rectangle(box, radius=radius, **kw)


def _glow_layer(img, fn, blur):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(lay))
    lay = lay.convert("RGBa").filter(ImageFilter.GaussianBlur(blur)).convert("RGBA")
    return Image.alpha_composite(img, lay)


# ---------------------------------------------------------------- phone screen
def make_screen():
    W, H = 960, 2000          # matches the 0.742 x 1.546 screen mesh (0.480)
    K = 2
    w, h = W * K, H * K

    base = _grad((w, h), [
        (0.00, (50, 122, 255)),
        (0.32, (22, 72, 232)),
        (0.62, (11, 42, 178)),
        (0.84, (8, 28, 128)),
        (1.00, (6, 18, 86)),
    ]).convert("RGBA")

    # soft diagonal sheen across the top-left of the glass
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.polygon([(0, 0), (int(0.58 * w), 0), (int(0.10 * w), int(0.46 * h)), (0, int(0.46 * h))],
               fill=(255, 255, 255, 34))
    sd.polygon([(int(0.70 * w), 0), (int(0.80 * w), 0), (int(0.34 * w), int(0.40 * h)),
                (int(0.28 * w), int(0.40 * h))], fill=(255, 255, 255, 20))
    sheen = sheen.convert("RGBa").filter(ImageFilter.GaussianBlur(46 * K)).convert("RGBA")
    base = Image.alpha_composite(base, sheen)

    # green charge glow behind the battery widget
    def glow(d):
        cx, cy = int(0.5 * w), int(0.335 * h)
        r = int(0.34 * w)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(126, 217, 87, 120))
    base = _glow_layer(base, glow, 120 * K)

    d = ImageDraw.Draw(base)

    # dynamic island + camera dot
    iw, ih = int(0.27 * w), int(0.031 * h)
    _rrect(d, (w // 2 - iw // 2, int(0.050 * h), w // 2 + iw // 2, int(0.050 * h) + ih),
           ih // 2, fill=(5, 9, 24, 255))
    r = int(0.013 * w)
    cx, cy = w // 2 + int(0.085 * w), int(0.050 * h) + ih // 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(34, 56, 108, 255))
    r2 = int(0.0045 * w)
    d.ellipse((cx - r2 - 2 * K, cy - r2 - 2 * K, cx + r2 - 2 * K, cy + r2 - 2 * K),
              fill=(120, 150, 220, 150))

    # glass widget plate (translucent, so it goes through an alpha overlay)
    cx, cy = int(0.5 * w), int(0.335 * h)
    half = int(0.325 * w)
    plate = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    _rrect(pd, (cx - half, cy - half, cx + half, cy + half), int(0.20 * w),
           fill=(255, 255, 255, 20), outline=(255, 255, 255, 70), width=3 * K)
    _rrect(pd, (cx - half + 10 * K, cy - half + 10 * K, cx + half - 10 * K, cy - half + int(0.09 * w)),
           int(0.17 * w), fill=(255, 255, 255, 14))
    base = Image.alpha_composite(base, plate)
    d = ImageDraw.Draw(base)

    # battery (fully charged, green, glowing): body + terminal nub
    bw, bh = int(0.46 * w), int(0.215 * w)
    bx0, by0 = cx - bw // 2 - int(0.02 * w), cy - bh // 2
    bx1, by1 = bx0 + bw, by0 + bh
    nub_w, nub_h = int(0.035 * w), int(0.105 * w)
    _rrect(d, (bx1 + 6 * K, cy - nub_h // 2, bx1 + 6 * K + nub_w, cy + nub_h // 2),
           nub_w // 2, fill=(255, 255, 255, 245))
    _rrect(d, (bx0, by0, bx1, by1), int(0.060 * w), fill=(12, 40, 112, 235),
           outline=(255, 255, 255, 255), width=14 * K)

    # green fill (inside the white outline)
    pad_in = 14 * K + 12 * K
    fx0, fy0, fx1, fy1 = bx0 + pad_in, by0 + pad_in, bx1 - pad_in, by1 - pad_in
    grad_box = _grad((fx1 - fx0, fy1 - fy0), [
        (0.00, (208, 250, 158)),
        (0.42, (126, 217, 87)),
        (1.00, (78, 190, 66)),
    ]).convert("RGBA")
    mask = Image.new("L", grad_box.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, grad_box.width - 1, grad_box.height - 1),
                                           radius=int(0.036 * w), fill=255)
    base.paste(grad_box, (fx0, fy0), mask)
    d = ImageDraw.Draw(base)
    # gloss + bottom shade inside the fill
    gloss = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    _rrect(gd, (fx0 + 14 * K, fy0 + 10 * K, fx1 - 14 * K, fy0 + int(0.070 * w)),
           int(0.03 * w), fill=(255, 255, 255, 120))
    _rrect(gd, (fx0 + 2 * K, fy1 - int(0.042 * w), fx1 - 2 * K, fy1 - 2 * K), int(0.03 * w),
           fill=(40, 130, 50, 80))
    base = Image.alpha_composite(base, gloss)
    d = ImageDraw.Draw(base)

    # lightning bolt (cream white)
    s = bw / 460.0
    ox, oy = bx0 + (bw - 460 * s) / 2.0, by0 + (bh - 215 * s) / 2.0

    def P(x, y):
        return (ox + x * s, oy + y * s)

    d.polygon([P(258, 18), P(128, 122), P(222, 122), P(176, 198), P(338, 86), P(238, 86), P(286, 18)],
              fill=(255, 252, 236, 255))

    # home indicator
    hw, hh = int(0.27 * w), int(0.0105 * h)
    _rrect(d, (w // 2 - hw // 2, int(0.966 * h), w // 2 + hw // 2, int(0.966 * h) + hh),
           hh // 2, fill=(255, 255, 255, 165))

    # faint glass grain so the emission does not band
    arr = np.asarray(base.convert("RGB"), dtype=np.float32)
    rng = np.random.default_rng(11)
    arr += rng.normal(0.0, 1.1, arr.shape[:2])[..., None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB")
    img = img.resize((W, H), Image.LANCZOS)
    img.save(OUT / "hero3d_screen.png")
    print("saved hero3d_screen.png", img.size)


# ----------------------------------------------------------------------- paper
def make_paper():
    W, H = 1480, 920           # matches the 0.74 x 0.46 paper sheet (1.609)
    K = 2
    w, h = W * K, H * K

    base = _grad((w, h), [(0.0, (255, 255, 255)), (0.55, (250, 252, 255)), (1.0, (232, 240, 253))])
    # diagonal gradient so the lower right is cooler
    xx = np.linspace(0.0, 1.0, w)[None, :]
    yy = np.linspace(0.0, 1.0, h)[:, None]
    t = np.clip(0.55 * xx + 0.45 * yy, 0.0, 1.0)
    arr = np.asarray(base, dtype=np.float32)
    cool = np.array([228, 238, 252], dtype=np.float32)
    arr = arr + (cool - arr) * (t[..., None] ** 1.6) * 0.85
    # paper fibre grain
    rng = np.random.default_rng(23)
    arr += rng.normal(0.0, 1.6, (h, w, 1))
    base = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"), "RGB").convert("RGBA")

    # sheen band
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.polygon([(int(0.02 * w), 0), (int(0.30 * w), 0), (int(0.10 * w), h), (int(0.0 * w), h)],
               fill=(255, 255, 255, 90))
    sheen = sheen.convert("RGBa").filter(ImageFilter.GaussianBlur(40 * K)).convert("RGBA")
    base = Image.alpha_composite(base, sheen)

    d = ImageDraw.Draw(base)

    # folded top-right corner
    fx, fy = int(0.895 * w), int(0.175 * h)
    d.polygon([(fx, 0), (w, fy), (fx, fy)], fill=(211, 224, 247, 255))
    d.line([(fx, 0), (fx, fy)], fill=(170, 190, 226, 255), width=2 * K)
    d.line([(fx, fy), (w, fy)], fill=(170, 190, 226, 255), width=2 * K)
    # soft shadow under the fold
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(fx - 8 * K, fy + 6 * K), (fx + 4 * K, fy + 16 * K), (w - 40 * K, fy + 16 * K),
                                (w - 20 * K, fy + 2 * K)], fill=(60, 90, 150, 46))
    sh = sh.convert("RGBa").filter(ImageFilter.GaussianBlur(10 * K)).convert("RGBA")
    base = Image.alpha_composite(base, sh)
    d = ImageDraw.Draw(base)

    # gold highlight bar
    gx0, gx1 = int(0.075 * w), int(0.405 * w)
    gy0, gy1 = int(0.180 * h), int(0.252 * h)
    _rrect(d, (gx0, gy0, gx1, gy1), (gy1 - gy0) // 2, fill=GOLD + (255,), outline=GOLD_DEEP + (255,),
           width=2 * K)
    _rrect(d, (gx0 + 14 * K, gy0 + 8 * K, gx0 + int(0.30 * w), gy0 + int(0.029 * h)),
           int(0.014 * h), fill=(255, 255, 255, 90))

    # text bars
    def bar(x0, x1, yc, th, col):
        _rrect(d, (int(x0 * w), int(yc * h - th * h / 2), int(x1 * w), int(yc * h + th * h / 2)),
               int(th * h / 2), fill=col + (255,))

    bar(0.075, 0.795, 0.380, 0.050, (148, 172, 216))
    bar(0.075, 0.905, 0.525, 0.050, (148, 172, 216))
    bar(0.075, 0.670, 0.665, 0.044, (180, 198, 234))

    # blue dot + short bar
    dcx, dcy, dr = int(0.122 * w), int(0.840 * h), int(0.026 * w)
    d.ellipse((dcx - dr, dcy - dr, dcx + dr, dcy + dr), fill=(23, 105, 255, 255))
    hr = int(dr * 0.34)
    d.ellipse((dcx - dr * 0.45 - hr, dcy - dr * 0.45 - hr, dcx - dr * 0.45 + hr, dcy - dr * 0.45 + hr),
              fill=(255, 255, 255, 190))
    bar(0.165, 0.560, 0.840, 0.044, (180, 198, 234))

    img = base.convert("RGB").resize((W, H), Image.LANCZOS)
    img.save(OUT / "hero3d_paper.png")
    print("saved hero3d_paper.png", img.size)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    make_screen()
    make_paper()


if __name__ == "__main__":
    main()
