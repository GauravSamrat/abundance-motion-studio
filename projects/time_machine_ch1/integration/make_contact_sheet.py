"""Host-side helper: build a labelled key-frame contact sheet from rendered frames.

Run with any Python that has Pillow (NOT inside Blender):

    python make_contact_sheet.py
    python make_contact_sheet.py --frames-dir output/frames --out output/preview/contact_sheet.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent

# (frame, caption) — frames are taken from the baked 8 s test timeline
KEYS = [
    (1, "a. stands at start"),
    (23, "b. walk: swing leg"),
    (35, "c. walk: passing"),
    (47, "d. walk: mid-stance"),
    (65, "e. closing step"),
    (71, "f. closing: foot lifts"),
    (84, "g. settles on rug"),
    (112, "h. looks to his left"),
    (136, "i. looks to his right"),
    (160, "j. raises hand"),
    (172, "k. small wave"),
    (192, "l. back to rest"),
]

CROP = (108, 372, 424, 800)   # x0, y0, x1, y1 around the central floor corridor
SCALE = 1.25
COLS = 4
BG = (22, 16, 20)
INK = (240, 230, 213)
ACCENT = (222, 168, 92)


def _font(size, bold=False):
    for name in (("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")):
        for folder in (Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts/truetype/dejavu")):
            p = folder / name
            if p.is_file():
                try:
                    return ImageFont.truetype(str(p), size)
                except OSError:
                    pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir", default=str(HERE / "output" / "frames"))
    ap.add_argument("--out", default=str(HERE / "output" / "preview" / "contact_sheet.png"))
    ap.add_argument("--fps", type=int, default=24)
    args = ap.parse_args()
    fdir = Path(args.frames_dir)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    tw = int((CROP[2] - CROP[0]) * SCALE)
    th = int((CROP[3] - CROP[1]) * SCALE)
    cap_h, gap, pad, head = 30, 10, 18, 64
    rows = (len(KEYS) + COLS - 1) // COLS
    W = pad * 2 + COLS * tw + (COLS - 1) * gap
    H = head + rows * (th + cap_h) + (rows - 1) * gap + pad
    sheet = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(sheet)
    f_title, f_small, f_cap = _font(24, True), _font(14), _font(16, True)
    d.text((pad, 12), "The Time Traveller in the Victorian room - 8 s motion test (24 fps, 192 frames)",
           font=f_title, fill=INK)
    d.text((pad, 42), "AMS integration test - 540x960 Cycles preview frames - key frames shown", font=f_small, fill=ACCENT)

    for i, (f, cap) in enumerate(KEYS):
        p = fdir / f"frame_{f:04d}.png"
        r, c = divmod(i, COLS)
        x = pad + c * (tw + gap)
        y = head + r * (th + cap_h + gap)
        if not p.is_file():
            d.rectangle((x, y, x + tw, y + th), outline=(90, 70, 70))
            d.text((x + 8, y + 8), f"missing {p.name}", font=f_small, fill=(200, 120, 120))
            continue
        im = Image.open(p).convert("RGB").crop(CROP)
        im = im.resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + tw - 1, y + th - 1), outline=(70, 50, 46))
        t = (f - 1) / args.fps
        d.text((x + 2, y + th + 5), f"f{f:03d}  {t:4.2f}s  {cap}", font=f_cap, fill=INK)
    sheet.save(out, optimize=True)
    print(f"contact sheet: {out} ({W}x{H}, {len(KEYS)} key frames)")


if __name__ == "__main__":
    main()
