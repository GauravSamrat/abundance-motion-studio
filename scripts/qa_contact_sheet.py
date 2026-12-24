"""Build a 3x3 contact sheet from a rendered project (for layout QA)."""
from __future__ import annotations
import json, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
project_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "projects" / "electronics_ep02.json"
video = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output" / "electronics_ep02_draft" / "electronics_ep02_draft.mp4"
out = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / "output" / "electronics_ep02_qa" / "contact_sheet.png"

project = json.loads(project_path.read_text(encoding="utf-8"))
scenes = project["scenes"]
cursor = 0.0
times = []
for scene in scenes:
    dur = float(scene["duration"])
    local = dur * 0.72
    for el in scene.get("elements", []):
        if el.get("kind") == "dialogue" and el.get("lines"):
            last = el["lines"][-1]
            local = min(dur - 0.15, max(0.1, (float(last["start"]) + float(last["end"])) / 2.0))
    times.append(cursor + local)
    cursor += dur

out.parent.mkdir(parents=True, exist_ok=True)
cols = 3
cell_w, cell_h = 360, 640
rows = (len(scenes) + cols - 1) // cols
sheet = Image.new("RGB", (cell_w * cols, cell_h * rows), (11, 18, 32))
with tempfile.TemporaryDirectory() as td:
    for i, scene in enumerate(scenes):
        dest = Path(td) / f"f{i}.png"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{times[i]:.3f}", "-i", str(video), "-frames:v", "1", str(dest)], check=True)
        im = Image.open(dest).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(im)
        label = f"S{i+1} {scene['id'].replace('ep02-', '')} {times[i]:.1f}s"
        d.rectangle((0, 0, 240, 22), fill=(0, 0, 0))
        d.text((6, 5), label, fill=(255, 200, 87))
        sheet.paste(im, ((i % cols) * cell_w, (i // cols) * cell_h))
sheet.save(out)
print("saved:", out)
