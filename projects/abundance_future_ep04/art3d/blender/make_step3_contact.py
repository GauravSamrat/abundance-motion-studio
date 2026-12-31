"""Step 3 batch contact sheet: new 3D shot plates + preserved original 2D references.

Usage (venv python):
  python art3d/blender/make_step3_contact.py --batch 1 \
      --report art3d/tests/step3_batch1/stage_report.json \
      --out art3d/tests/step3_batch1/EP04_STEP3_batch1_contact_sheet.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
EP04 = HERE.parents[1]
PLATES_3D = EP04 / "art" / "plates_3d"
PLATES_2D = EP04 / "art" / "plates"


def font(size):
    for name in ("arialbd.ttf", "arial.ttf", "segoeuib.ttf"):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/" + name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="1")
    ap.add_argument("--report", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "stage_report.json"))
    ap.add_argument("--out", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "EP04_STEP3_batch1_contact_sheet.png"))
    args = ap.parse_args()

    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    shots = report["shots"]
    W = 1920
    pad = 28
    title_h = 72
    cols = 2
    cell_w = (W - pad * (cols + 1)) // cols
    cell_h = int(cell_w * 9 / 16)
    cap_h = 64
    rows = (len(shots) + cols - 1) // cols
    sec_h = 46
    ref_w = (W - pad * (len(shots) + 1)) // len(shots)
    ref_h = int(ref_w * 9 / 16)
    ref_cap = 34
    H = title_h + rows * (cell_h + cap_h + pad) + sec_h + ref_h + ref_cap + pad

    sheet = Image.new("RGB", (W, H), "#120d12")
    d = ImageDraw.Draw(sheet)
    f_title = font(30)
    f_sub = font(17)
    f_cap = font(21)
    f_cap2 = font(16)
    f_sec = font(21)
    f_ref = font(17)

    d.text((pad, 14), f"EPISODE 04 - STEP 3 VISUAL PRODUCTION  |  BATCH {args.batch}  |  {len(shots)} new 3D shot plates (Ep01/Ep02 look, corrected cast)",
           fill="#F1E4C8", font=f_title)
    d.text((pad, 48), "New plates saved separately in art/plates_3d/  |  original 2D plates in art/plates/ are preserved untouched and shown below for reference",
           fill="#B8A88E", font=f_sub)

    y = title_h
    max_lines = 2
    for i, sh in enumerate(shots):
        col, row = i % cols, i // cols
        x = pad + col * (cell_w + pad)
        cy = y + row * (cell_h + cap_h + pad)
        plate_path = PLATES_3D / sh["file"]
        if not plate_path.is_file():
            raise SystemExit(f"missing graded plate: {plate_path}")
        im = Image.open(plate_path).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        sheet.paste(im, (x, cy))
        d.rectangle([x, cy, x + cell_w - 1, cy + cell_h - 1], outline="#5a4636", width=2)
        d.text((x + 2, cy + cell_h + 4), f"{sh['shot_id']}  -  {sh['title']}", fill="#F1E4C8", font=f_cap)
        cast_txt = "cast: " + ", ".join(sh["cast"])
        if sh.get("props"):
            cast_txt += "  |  props: " + ", ".join(f"{k}={v}" for k, v in sh["props"].items())
        if sh.get("glass_hand"):
            cast_txt += "  |  glass hand: " + ", ".join(f"{k}={v}" for k, v in sh["glass_hand"].items())
        d.text((x + 2, cy + cell_h + 4 + 27), cast_txt[:150], fill="#B8A88E", font=f_cap2)

    y_ref_title = title_h + rows * (cell_h + cap_h + pad)
    d.text((pad, y_ref_title), "ORIGINAL 2D PLATES (preserved, replaced by the new 3D set above)", fill="#F1E4C8", font=f_sec)
    y_ref = y_ref_title + sec_h
    for i, sh in enumerate(shots):
        x = pad + i * (ref_w + pad)
        src = PLATES_2D / sh["file"]
        im = Image.open(src).convert("RGB").resize((ref_w, ref_h), Image.LANCZOS)
        sheet.paste(im, (x, y_ref))
        d.rectangle([x, y_ref, x + ref_w - 1, y_ref + ref_h - 1], outline="#4a3a30", width=2)
        d.text((x + 2, y_ref + ref_h + 4), f"{sh['shot_id']} - old 2D plate (backup only)", fill="#B8A88E", font=f_ref)

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    meta = {
        "contact_sheet": out.name,
        "batch": args.batch,
        "size": [W, H],
        "plates_3d": [{"shot_id": s["shot_id"], "file": s["file"], "title": s["title"], "cast": s["cast"]} for s in shots],
        "original_2d_references": [{"shot_id": s["shot_id"], "file": s["file"]} for s in shots],
    }
    (out.parent / "contact_sheet.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("WROTE", out, W, H, round(out.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
