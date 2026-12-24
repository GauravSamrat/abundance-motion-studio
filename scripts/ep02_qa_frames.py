"""Render selected frames of an Ep02 localized draft project for visual QA.

Usage:
    python scripts/ep02_qa_frames.py [en|bn] [t ...]   (absolute seconds)
Frames saved (draft 540x960) to temp ep02_qa/<lang>/ and stitched to sheet.png.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from compiler import ProjectCompiler  # noqa: E402
from scene_registry import SCENES  # noqa: E402

OUT = Path(r"C:\Users\gaura\AppData\Local\Temp\opencode\ep02_qa")


def main() -> int:
    args = sys.argv[1:]
    lang = "en"
    if args and args[0] in ("en", "bn"):
        lang = args.pop(0)
    out_dir = OUT / lang
    out_dir.mkdir(parents=True, exist_ok=True)
    draft = ROOT / "projects" / f"electronics_ep02_{lang}_draft.json"
    times = [float(x) for x in args] or [
        1.2, 4.2, 6.5, 10.8, 13.5, 16.5, 19.5, 23.0, 26.0, 28.8,
        31.0, 34.5, 38.0, 42.0, 46.0, 49.5, 53.0, 57.8]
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
        path = out_dir / f"f_{t:05.2f}_{scene['id']}.png"
        img.save(path)
        frames.append((t, scene["id"], img.resize((270, 480), Image.Resampling.LANCZOS)))
        print(f"{t:5.2f}s  scene={scene['id']:<18} local={local:4.2f}  -> {path.name}")
    cols = min(6, len(frames))
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 270, rows * 480), "#222222")
    for i, (t, sid, th) in enumerate(frames):
        sheet.paste(th, ((i % cols) * 270, (i // cols) * 480))
    sheet_path = out_dir / "sheet.png"
    sheet.save(sheet_path)
    print("sheet:", sheet_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
