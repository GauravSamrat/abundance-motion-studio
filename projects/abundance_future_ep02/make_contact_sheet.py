"""One still frame per shot at draft size (540x960) + a contact sheet.

Renders through the real engine scene renderer (ad_scene) at a single moment
inside each shot, so it also exercises the project JSON, every asset path,
the camera keyframes and the text sprites.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from PIL import Image, ImageDraw  # noqa: E402

from scene_registry import SCENES  # noqa: E402

OUT_DIR = HERE / "previews" / "draft_frames"
SHEET = HERE / "previews" / "contact_sheet.jpg"


def main(project_name="ams_project_draft.json", at_frac=0.74):
    import os
    os.chdir(REPO_ROOT)  # ad_scene resolves project image paths from the repo root
    project = json.loads((HERE / project_name).read_text(encoding="utf-8"))
    brand = project["brand"]
    ctx = {"width": 540, "height": 960, "brand": brand, "draft": True}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.png"):
        old.unlink()
    frames = []
    for scene in project["scenes"]:
        sid = scene["id"]
        dur = float(scene["duration"])
        t = min(dur - 0.05, max(0.05, dur * at_frac))
        img = SCENES["ad_scene"](scene, t, ctx)
        if img.mode != "RGB":
            img = img.convert("RGB")
        if img.size != (540, 960):
            img = img.resize((540, 960), Image.LANCZOS)
        p = OUT_DIR / f"{sid}.png"
        img.save(p)
        frames.append((sid, img))
        print(f"  still {sid} @ {t:.2f}s")
    tw, th = 270, 480
    cols = 7
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), (22, 18, 16))
    d = ImageDraw.Draw(sheet)
    for i, (sid, img) in enumerate(frames):
        x = (i % cols) * tw
        y = (i // cols) * (th + 22)
        sheet.paste(img.resize((tw, th), Image.LANCZOS), (x, y))
        d.text((x + 6, y + th + 4), sid, fill=(232, 185, 102))
    sheet.save(SHEET, quality=88)
    print(f"contact sheet: {SHEET} ({len(frames)} frames, {sheet.size[0]}x{sheet.size[1]})")
    return frames


if __name__ == "__main__":
    main()
