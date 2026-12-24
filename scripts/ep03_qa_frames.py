"""Render selected frames of the Ep03 draft project for visual QA.

Usage:
    python scripts/ep03_qa_frames.py [lang] 0.8 3.4 ...   (absolute seconds)
Default lang=hi. Frames are saved (draft 540x960) and stitched into sheet.png.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from compiler import ProjectCompiler  # noqa: E402
from scene_registry import SCENES  # noqa: E402

OUT = Path(r"C:\Users\gaura\AppData\Local\Temp\opencode\ep03_qa")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    args = sys.argv[1:]
    lang = "hi"
    if args and args[0] in ("hi", "en", "bn"):
        lang = args.pop(0)
    draft = ROOT / "projects" / f"electronics_ep03_{lang}_draft.json"
    times = [float(x) for x in args] or [
        1.0, 4.0, 6.0, 9.0, 11.5, 14.0, 17.5, 20.0, 21.5, 24.0, 26.5, 29.3,
        31.5, 33.5, 35.5, 38.5, 42.0, 44.5, 46.0, 49.0, 52.5, 55.5, 58.5]
    comp = ProjectCompiler(draft, profile="draft")
    scenes = comp.project["scenes"]
    starts, incoming = [], []
    acc, prev_out = 0.0, 0
    for s in scenes:
        starts.append(acc)
        incoming.append(prev_out)
        tr = s.get("transition")
        out = round(tr["duration"] * 30) if tr else 0
        acc += s["duration"] - out / 30.0
        prev_out = out
    frames = []
    for t in times:
        idx = max(i for i, st in enumerate(starts) if st <= t + 1e-6)
        scene = scenes[idx]
        local = min(max(t - starts[idx] + incoming[idx] / 30.0, 0.0),
                    scene["duration"] - 1e-3)
        img = SCENES[scene["template"]](scene, local, comp.ctx)
        img = img.convert("RGB")
        path = OUT / f"f_{t:05.2f}_{scene['id']}.png"
        img.save(path)
        frames.append((t, scene["id"], img.resize((270, 480), Image.Resampling.LANCZOS)))
        print(f"{t:5.2f}s  scene={scene['id']:<18} local={local:4.2f}  -> {path.name}")
    cols = min(5, len(frames))
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 270, rows * 480), "#222222")
    for i, (t, sid, th) in enumerate(frames):
        sheet.paste(th, ((i % cols) * 270, (i // cols) * 480))
    sheet_path = OUT / "sheet.png"
    sheet.save(sheet_path)
    print("sheet:", sheet_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
