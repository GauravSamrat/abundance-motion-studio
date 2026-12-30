"""Render Episode 02 with the existing Abundance Motion Studio engine.

  python render_episode.py --preset draft            # 540x960 full draft
  python render_episode.py --preset final            # 1080x1920 (only after owner approves draft)
  python render_episode.py --smoke-s1                # S1 only, draft size

Outputs stay inside projects/abundance_future_ep02/output/.
After the engine muxes the video, a two-pass ffmpeg loudnorm brings the
programme to about -14 LUFS integrated / -1 dBTP, then a short ffprobe
summary is printed and written next to the video as <name>.ffprobe.json.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
PROJECT_REL = "projects/abundance_future_ep02"
TARGET_I, TARGET_TP, TARGET_LRA = -14.0, -1.0, 11.0
# AAC encoding overshoots true peak slightly, so loudnorm aims a little lower;
# the encoded file is measured afterwards and the result is written to the report.
ENCODE_TP = -2.0


def ensure_project(project_file: Path) -> None:
    if not project_file.exists():
        print("[build] project file missing, running make_episode stage project...")
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "make_episode.py"), "--stage", "project",
                        "--reuse-text"], cwd=str(HERE), check=True)


def run_engine(project_rel: str, out_rel: str, preset: str) -> None:
    cmd = [sys.executable, "-X", "utf8", "src/engine.py", "render", project_rel,
           "--output", out_rel, "--profile", preset]
    print("[engine]", " ".join(cmd))
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)


def _loudnorm_filter(measured=None):
    base = f"loudnorm=I={TARGET_I}:TP={ENCODE_TP}:LRA={TARGET_LRA}"
    if not measured:
        return base + ":print_format=json"
    return (base + f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
            f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
            f":offset={measured['target_offset']}:linear=true:print_format=json")


def _parse_loudnorm(stderr: str):
    m = re.findall(r"\{\s*\"input_i\".*?\}", stderr, re.S)
    if not m:
        return None
    try:
        return json.loads(m[-1])
    except json.JSONDecodeError:
        return None


def loudnorm_file(path: Path, ffmpeg="ffmpeg") -> dict:
    """Two-pass EBU R128 normalisation (video stream copied untouched)."""
    if not shutil.which(ffmpeg):
        print("[loudnorm] ffmpeg not found, skipping loudness normalisation")
        return {"applied": False, "reason": "ffmpeg not found"}
    # pass 1: measure
    p1 = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
                         "-af", _loudnorm_filter(), "-f", "null", "-"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    measured = _parse_loudnorm(p1.stderr or "")
    tmp = path.with_name(path.stem + ".loudnorm" + path.suffix)
    filt = _loudnorm_filter(measured) if measured else \
        f"loudnorm=I={TARGET_I}:TP={ENCODE_TP}:LRA={TARGET_LRA}"
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", filt,
           "-ar", "48000", "-ac", "1", "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", str(tmp)]
    p2 = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p2.returncode != 0 or not tmp.exists():
        print("[loudnorm] second pass failed, keeping engine audio:\n" + (p2.stderr or "")[-600:])
        tmp.unlink(missing_ok=True)
        return {"applied": False, "reason": "ffmpeg failed"}
    tmp.replace(path)
    return {"applied": True, "measured_before": measured,
            "target": {"I": TARGET_I, "TP": TARGET_TP, "LRA": TARGET_LRA},
            "after": measure_ebur128(path)}


def measure_ebur128(path: Path, ffmpeg="ffmpeg") -> dict:
    """Measure the encoded file (ffmpeg ebur128): integrated LUFS, LRA, true peak."""
    if not shutil.which(ffmpeg):
        return {}
    res = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
                          "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt = res.stderr or ""
    i_m = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", txt)
    lra_m = re.findall(r"LRA:\s+(-?[\d.]+)\s+LU", txt)
    tp_m = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", txt)
    return {"integrated_lufs": float(i_m[-1]) if i_m else None,
            "lra_lu": float(lra_m[-1]) if lra_m else None,
            "true_peak_dbfs": float(tp_m[-1]) if tp_m else None}


def _ratio(s: str) -> float:
    if not s or s == "0/0":
        return 0.0
    a, _, b = s.partition("/")
    return float(a) / float(b) if b and float(b) else float(a)


def ffprobe_summary(path: Path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError("ffprobe failed: " + res.stderr[-400:])
    data = json.loads(res.stdout)
    fmt = data.get("format", {})
    out = {"path": str(path), "size_bytes": int(fmt.get("size", 0)),
           "size_mb": round(int(fmt.get("size", 0)) / 1048576, 2),
           "duration_s": round(float(fmt.get("duration", 0)), 3),
           "bit_rate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000, 1), "streams": []}
    for st in data.get("streams", []):
        if st.get("codec_type") == "video":
            out["streams"].append({
                "type": "video", "codec": st.get("codec_name"), "profile": st.get("profile"),
                "width": st.get("width"), "height": st.get("height"), "pix_fmt": st.get("pix_fmt"),
                "fps": round(_ratio(st.get("avg_frame_rate")), 3), "frames": st.get("nb_frames"),
                "duration_s": round(float(st.get("duration", 0)), 3),
            })
        elif st.get("codec_type") == "audio":
            out["streams"].append({
                "type": "audio", "codec": st.get("codec_name"), "profile": st.get("profile"),
                "sample_rate": int(st.get("sample_rate", 0)), "channels": st.get("channels"),
                "channel_layout": st.get("channel_layout"),
                "duration_s": round(float(st.get("duration", 0)), 3),
                "bit_rate_kbps": round(int(st.get("bit_rate", 0) or 0) / 1000, 1),
            })
    return out


def render(preset: str = "draft", smoke_s1: bool = False, normalize: bool = True) -> Path:
    if smoke_s1:
        project_rel = f"{PROJECT_REL}/ams_smoke_s1.json"
        out_rel = f"{PROJECT_REL}/output/draft_smoke"
        ensure_project(HERE / "ams_smoke_s1.json")
        # always rebuild smoke JSON from current sources so it matches the episode
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "make_episode.py"), "--stage", "project",
                        "--reuse-text"], cwd=str(HERE), check=True)
    elif preset == "draft":
        project_rel = f"{PROJECT_REL}/ams_project_draft.json"
        out_rel = f"{PROJECT_REL}/output/draft"
    elif preset == "final":
        project_rel = f"{PROJECT_REL}/ams_project_final.json"
        out_rel = f"{PROJECT_REL}/output/final"
    else:
        raise ValueError(preset)
    ensure_project(REPO_ROOT / project_rel)
    run_engine(project_rel, out_rel, "final" if preset == "final" else "draft")
    out_dir = REPO_ROOT / out_rel
    settings = json.loads((REPO_ROOT / project_rel).read_text(encoding="utf-8"))["project"]
    video = out_dir / settings["output"]
    if not video.exists():
        raise RuntimeError(f"engine finished but video not found: {video}")
    norm = {"applied": False}
    if normalize:
        norm = loudnorm_file(video)
    summary = ffprobe_summary(video)
    summary["loudnorm"] = norm
    summary["loudness_measured"] = measure_ebur128(video)
    report = video.with_suffix(".ffprobe.json")
    report.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[ffprobe]", json.dumps(summary, ensure_ascii=False, indent=1))
    return video


def main():
    ap = argparse.ArgumentParser(description="Render Episode 02 (draft / final / S1 smoke)")
    ap.add_argument("--preset", choices=["draft", "final"], default="draft")
    ap.add_argument("--smoke-s1", action="store_true", help="render only S1 at draft size")
    ap.add_argument("--no-loudnorm", action="store_true")
    args = ap.parse_args()
    if args.preset == "final" and not args.smoke_s1:
        print("[note] --preset final is only for after the owner approves the draft.")
    render(args.preset, smoke_s1=args.smoke_s1, normalize=not args.no_loudnorm)


if __name__ == "__main__":
    main()
