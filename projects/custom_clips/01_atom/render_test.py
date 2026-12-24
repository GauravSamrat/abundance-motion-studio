"""Standalone export: MP4 via FFmpeg, or PNG frames / stills via Pillow.

  python render_test.py                    -> atom.mp4
  python render_test.py --png frames       -> frames/frame_0000.png ...
  python render_test.py --still 9.5        -> still.png
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from atom_renderer import SCENE_DEFAULTS, render_frame

WIDTH, HEIGHT, FPS = 1280, 720, 30


def load_config(path: Path) -> tuple[dict, dict]:
    if not path.exists():
        print(f"{path} not found, using defaults")
        return {}, {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("scene", {}), data.get("brand", {})


def export_mp4(out: str, frames: int, scene: dict, brand: dict) -> None:
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg not found on PATH. Install it, or use: --png frames")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium",
           "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(frames):                       # streamed: one frame in RAM
        frame = render_frame(i / FPS, WIDTH, HEIGHT, scene, brand)
        proc.stdin.write(frame.convert("RGB").tobytes())
        if i % FPS == 0:
            print(f"frame {i}/{frames}", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("FFmpeg failed")
    print(f"Wrote {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=Path(__file__).with_name("scene.json"), type=Path)
    ap.add_argument("--out", default="atom.mp4")
    ap.add_argument("--png", metavar="DIR", help="write a PNG sequence (keeps alpha)")
    ap.add_argument("--still", type=float, metavar="SECONDS")
    args = ap.parse_args()

    scene, brand = load_config(args.config)
    frames = round(float(scene.get("duration", SCENE_DEFAULTS["duration"])) * FPS)

    if args.still is not None:
        render_frame(args.still, WIDTH, HEIGHT, scene, brand).save("still.png")
        print("Wrote still.png")
    elif args.png:
        folder = Path(args.png)
        folder.mkdir(parents=True, exist_ok=True)
        for i in range(frames):
            render_frame(i / FPS, WIDTH, HEIGHT, scene, brand).save(
                folder / f"frame_{i:04d}.png", compress_level=3)
        print(f"Wrote {frames} frames to {folder}")
    else:
        export_mp4(args.out, frames, scene, brand)


if __name__ == "__main__":
    main()
