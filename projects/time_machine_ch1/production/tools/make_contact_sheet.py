"""Compose the demonstration previz stills into labelled contact sheets.

Run with the project venv Python (needs Pillow):

    python make_contact_sheet.py --demo ../demo --cols 5 --cell-w 300

Reads <demo>/demo_report.json ("stills" manifest) and writes
<demo>/contact_sheet_XX.png (plus contact_sheet.png for the first sheet).
Nothing is rendered here; pure 2D composition.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load_font(size):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", required=True)
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--rows", type=int, default=3)
    ap.add_argument("--cell-w", type=int, default=300)
    ap.add_argument("--title", default="The Time Machine - Miniature Demonstration previz (low-res)")
    args = ap.parse_args()

    demo = Path(args.demo).resolve()
    report = json.loads((demo / "demo_report.json").read_text(encoding="utf-8"))
    stills = [s for s in report["stills"] if (demo / "stills" / s["file"]).is_file()]
    if not stills:
        raise SystemExit("no stills listed in demo_report.json")

    cols, rows, cell_w = args.cols, args.rows, args.cell_w
    pad, cap_h, head_h = 14, 52, 56
    with Image.open(demo / "stills" / stills[0]["file"]) as im0:
        aspect = im0.height / im0.width
    cell_h = round(cell_w * aspect)
    per_sheet = cols * rows
    font_cap = load_font(max(13, cell_w // 21))
    font_small = load_font(max(11, cell_w // 26))
    font_head = load_font(22)
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = head_h + rows * (cell_h + cap_h + pad) + pad

    sheets = []
    for start in range(0, len(stills), per_sheet):
        chunk = stills[start:start + per_sheet]
        sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 17, 13))
        draw = ImageDraw.Draw(sheet)
        part = start // per_sheet + 1
        draw.text((pad, 14), f"{args.title}   [{part}]   {start + 1}-{start + len(chunk)} / {len(stills)}",
                  fill=(236, 222, 196), font=font_head)
        for i, s in enumerate(chunk):
            r, c = divmod(i, cols)
            x = pad + c * (cell_w + pad)
            y = head_h + r * (cell_h + cap_h + pad)
            with Image.open(demo / "stills" / s["file"]) as im:
                im = im.convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
                sheet.paste(im, (x, y))
            draw.rectangle([x, y + cell_h, x + cell_w, y + cell_h + cap_h], fill=(38, 28, 21))
            draw.text((x + 6, y + cell_h + 4), f"{s['shot']}  t={s['t_s']:.2f}s  f{s['frame']}",
                      fill=(245, 205, 120), font=font_cap)
            label = s["label"]
            words, line, lines = label.split(), "", []
            for w in words:
                if draw.textlength((line + " " + w).strip(), font=font_small) > cell_w - 12:
                    lines.append(line)
                    line = w
                else:
                    line = (line + " " + w).strip()
            if line:
                lines.append(line)
            for li, text in enumerate(lines[:2]):
                draw.text((x + 6, y + cell_h + 24 + li * 13), text, fill=(214, 204, 188), font=font_small)
        out = demo / (f"contact_sheet_{part:02d}.png" if start + per_sheet < len(stills) or part > 1
                      else "contact_sheet.png")
        if part == 1:
            sheet.save(demo / "contact_sheet.png")
        sheet.save(out)
        sheets.append({"file": out.name, "stills": [s["file"] for s in chunk], "size": [sheet_w, sheet_h]})
        print(f"AMS_SHEET {out.name} {len(chunk)} stills {sheet_w}x{sheet_h}")
    return sheets


if __name__ == "__main__":
    main()
