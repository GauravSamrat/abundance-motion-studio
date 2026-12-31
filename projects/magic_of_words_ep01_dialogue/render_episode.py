"""Render Episode 01 with the existing AMS engine, then master the audio.

  python render_episode.py --preset draft    # 1080x1920, draft engine profile
  python render_episode.py --preset final    # 1080x1920, final engine profile

The project is authored at 1080x1920 / 30 fps. Outputs stay under
projects/magic_of_words_ep01_dialogue/output/<preset>/ and a loudness/ffprobe
report is written next to the MP4. Run build_dialogue.py first so the narration,
stems, text sprites and ams_project.json are present and measured.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REL = "projects/magic_of_words_ep01_dialogue"

_spec = importlib.util.spec_from_file_location(
    "ep02_render_helpers", ROOT / "projects" / "abundance_future_ep02" / "render_episode.py"
)
ep02 = importlib.util.module_from_spec(_spec)
sys.dont_write_bytecode = True
_spec.loader.exec_module(ep02)


def render(preset: str = "final", normalize: bool = True) -> Path:
    if preset not in ("draft", "final"):
        raise ValueError(preset)
    project_rel = f"{REL}/ams_project.json"
    out_rel = f"{REL}/output/{preset}"
    cmd = [sys.executable, "-X", "utf8", "src/engine.py", "render", project_rel,
           "--output", out_rel, "--profile", preset]
    print("[engine]", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    settings = json.loads((ROOT / project_rel).read_text(encoding="utf-8"))["project"]
    video = ROOT / out_rel / settings["output"]
    if not video.exists():
        raise RuntimeError(f"engine finished but video not found: {video}")
    norm = ep02.loudnorm_file(video) if normalize else {"applied": False}
    summary = ep02.ffprobe_summary(video)
    summary.update(preset=preset, loudnorm=norm, loudness_measured=ep02.measure_ebur128(video))
    report = video.with_suffix(".ffprobe.json")
    report.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[ffprobe]", json.dumps(summary, ensure_ascii=False, indent=1))
    return video


def main() -> None:
    ap = argparse.ArgumentParser(description="Render Episode 01 (draft / final)")
    ap.add_argument("--preset", choices=["draft", "final"], default="final")
    ap.add_argument("--no-loudnorm", action="store_true")
    args = ap.parse_args()
    render(args.preset, normalize=not args.no_loudnorm)


if __name__ == "__main__":
    main()
