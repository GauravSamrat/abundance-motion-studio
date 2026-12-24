"""Render selected frames of the Ep02 v2 draft project for visual QA.

Usage:
    python scripts/ep02_v2_qa_frames.py 0.8 3.4 6.2 ...  (absolute seconds)
Frames are saved (draft 540x960) to an output dir and stitched into a sheet.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from compiler import ProjectCompiler  # noqa: E402
from scene_registry import SCENES  # noqa: E402

DRAFT = ROOT / "projects" / "electronics_ep02_v2_draft.json"
OUT = Path(r"C:\Users\gaura\AppData\Local\Temp\opencode\ep02_v2_qa")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    times = [float(x) for x in sys.argv[1:]] or [1.0, 4.0, 8.5, 11.5, 14.5, 17.0,
                                                 21.0, 24.0, 26.5, 28.8, 31.5, 35.5,
                                                 38.5, 42.5, 46.5, 50.5, 53.0, 56.5, 58.8]
    comp = ProjectCompiler(DRAFT, profile="draft")
    scenes = comp.project["scenes"]
    starts = []
    incoming = []
    acc = 0.0
    prev_out = 0
    for s in scenes:
        starts.append(acc)
        incoming.append(prev_out)
        tr = s.get("transition")
        out = round(tr["duration"] * 30) if tr else 0
        acc += s["duration"] - out / 30.0  # cut = cue boundary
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
