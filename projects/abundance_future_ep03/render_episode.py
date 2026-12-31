"""python render_episode.py --preset draft|final   (--allow-estimated is for pipeline testing only)"""
import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REL = "projects/abundance_future_ep03"

# Reuse Episode 02's ffprobe / loudness measuring functions (imported read-only).
_spec = importlib.util.spec_from_file_location("ep02_render", ROOT / "projects/abundance_future_ep02/render_episode.py")
ep02 = importlib.util.module_from_spec(_spec)
sys.dont_write_bytecode = True
_spec.loader.exec_module(ep02)


def master(video, target=-14.0, max_tp=-1.0):
    """Gain to target loudness, limit at 4x sample rate, measure the ENCODED file, repeat until safe."""
    source = video.with_name(video.stem + ".premaster.mp4")
    shutil.move(video, source)
    before = ep02.measure_ebur128(source)
    gain, ceiling = target - before["integrated_lufs"], -2.0
    for attempt in range(1, 7):
        chain = (f"volume={gain:.2f}dB,aresample=192000,"
                 f"alimiter=limit={10 ** (ceiling / 20):.4f}:level=false:attack=4:release=80,aresample=48000")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-map", "0:v:0", "-map", "0:a:0",
                        "-c:v", "copy", "-af", chain, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "1",
                        "-movflags", "+faststart", str(video)], check=True)
        after = ep02.measure_ebur128(video)
        peak_ok = after["true_peak_dbfs"] <= max_tp
        if peak_ok and abs(after["integrated_lufs"] - target) <= 0.7:
            break
        if not peak_ok:
            ceiling -= after["true_peak_dbfs"] - max_tp + 0.2
        gain += target - after["integrated_lufs"]
    if after["true_peak_dbfs"] > max_tp:
        raise SystemExit(f"True peak {after['true_peak_dbfs']} dBTP is above {max_tp}; premaster kept at {source}")
    source.unlink()
    return {"before": before, "after": after, "attempts": attempt}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=["draft", "final"], default="draft")
    ap.add_argument("--allow-estimated", action="store_true")
    a = ap.parse_args()
    timeline = json.loads((HERE / "timeline.json").read_text(encoding="utf-8"))
    if timeline["timing_source"] != "measured" and not a.allow_estimated:
        raise SystemExit("Timing is ESTIMATED (no narration WAVs). Run: python make_episode.py  (see COLAB.md)")
    project, out = f"{REL}/ams_project_{a.preset}.json", f"{REL}/output/{a.preset}"
    subprocess.run([sys.executable, "-X", "utf8", "src/engine.py", "render", project, "--output", out,
                    "--profile", a.preset], cwd=ROOT, check=True)
    video = ROOT / out / json.loads((ROOT / project).read_text(encoding="utf-8"))["project"]["output"]
    loudness = master(video)
    summary = ep02.ffprobe_summary(video)
    summary.update(loudness=loudness, timing_source=timeline["timing_source"])
    video.with_suffix(".ffprobe.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
