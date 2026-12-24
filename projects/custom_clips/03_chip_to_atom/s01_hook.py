import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from scenes.cinematic_s01 import render

WIDTH, HEIGHT, FPS = 1920, 1080, 30
DURATION = 20.0


def context():
    return {
        "width": WIDTH,
        "height": HEIGHT,
        "brand": {
            "background": "#F2F6FA",
            "foreground": "#0F172A",
            "accent": "#087E9A",
        },
    }


def export_png(folder, still=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scene = {"title": "CHIP SE ATOM TAK"}
    ctx = context()
    if still is not None:
        render(scene, float(still), ctx).convert("RGB").save(folder / "still.png")
        print("Wrote", folder / "still.png")
        return
    frames = round(DURATION * FPS)
    for index in range(frames):
        render(scene, index / FPS, ctx).convert("RGB").save(
            folder / ("frame_%04d.png" % index),
            compress_level=3,
        )
    print("Wrote", frames, "frames")


def export_mp4(output):
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg not found on PATH")
    scene = {"title": "CHIP SE ATOM TAK"}
    ctx = context()
    frames = round(DURATION * FPS)
    command = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "%dx%d" % (WIDTH, HEIGHT),
        "-r", str(FPS), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "medium",
        "-crf", "17", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    for index in range(frames):
        frame = render(scene, index / FPS, ctx).convert("RGB")
        process.stdin.write(frame.tobytes())
        if index % FPS == 0:
            print("frame %d/%d" % (index, frames), flush=True)
    process.stdin.close()
    if process.wait():
        sys.exit("FFmpeg failed")
    print("Wrote", output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--png", metavar="DIR")
    parser.add_argument("--still", type=float)
    parser.add_argument("--out", default="chip_to_atom_s01.mp4")
    args = parser.parse_args()
    if args.png:
        export_png(args.png, args.still)
    elif args.still is not None:
        export_png(".", args.still)
    else:
        export_mp4(args.out)


if __name__ == "__main__":
    main()
