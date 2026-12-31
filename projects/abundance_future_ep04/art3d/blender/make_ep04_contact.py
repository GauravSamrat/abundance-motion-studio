"""Tile Ep04 plate PNGs into a labelled contact sheet (PIL only).

Usage:
  python make_ep04_contact.py --src <dir> --ids S01_01,S01_02 --out sheet.jpg [--cols 4 --width 480]
  python make_ep04_contact.py --src <dir> --all --out sheet.jpg
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for name in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--title", default="")
    ap.add_argument("--label", default="")
    args = ap.parse_args()
    src = Path(args.src)
    if args.all:
        ids = sorted(p.stem for p in src.glob("S*.png"))
    else:
        ids = [s.strip() for s in args.ids.split(",") if s.strip()]
    tiles = []
    lbl_f = font(max(12, args.width // 32))
    for sid in ids:
        p = src / (sid + ".png")
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB")
        h = int(args.width * im.height / im.width)
        im = im.resize((args.width, h), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        tw = d.textlength(sid, font=lbl_f)
        d.rectangle([0, 0, tw + 12, lbl_f.size + 10], fill=(0, 0, 0))
        d.text((6, 4), sid, fill=(255, 255, 255), font=lbl_f)
        tiles.append(im)
    if not tiles:
        raise SystemExit("no tiles")
    cols = args.cols
    rows = (len(tiles) + cols - 1) // cols
    tw, th = tiles[0].size
    top = 0
    if args.title:
        top = lbl_f.size + 22
    sheet = Image.new("RGB", (cols * tw, rows * th + top), (18, 16, 20))
    if args.title:
        d = ImageDraw.Draw(sheet)
        d.text((10, 8), args.title, fill=(240, 230, 214), font=lbl_f)
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * tw, top + (i // cols) * th))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)
    print("sheet", sheet.size, len(tiles), "tiles ->", out)


if __name__ == "__main__":
    main()
