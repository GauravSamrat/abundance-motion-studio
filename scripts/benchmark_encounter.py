"""Render single-frame Mage and Fox plates through the creative compiler."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from compiler import ProjectCompiler

BASELINE = ROOT / "output/milestones/mage-and-fox.png"


def render_still(directory, name, cache_dir=None):
    compiler = ProjectCompiler(ROOT / "projects/encounter.json", name)
    report = compiler._prepare_plates(cache_dir or directory / name)["plates"]
    scene, = compiler.project["scenes"]
    image = compiler.ctx["plates"].load(scene, 0, preview=True)
    path = directory / (name + ".png")
    image.convert("RGB").save(path)
    return report, path


def compare(destination, before, after, profile, before_label="v0.5 checkpoint"):
    width, height = 480, 270
    with Image.open(before) as baseline, Image.open(after) as rendered:
        if baseline.size == rendered.size == (640, 360):
            width, height = rendered.size
    sheet = Image.new("RGB", (2 * width + 12, height + 33), "#1b2027")
    draw = ImageDraw.Draw(sheet)
    for x, path, label in [(0, before, before_label), (width + 12, after, f"AMS {profile}")]:
        with Image.open(path) as image:
            size = image.size
            sheet.paste(image.convert("RGB").resize((width, height), Image.Resampling.LANCZOS), (x, 33))
        draw.text((x + 10, 10), f"{label}  /  {size[0]}x{size[1]}", fill="#f0e7d5")
    sheet.save(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", action="append", choices=("draft", "balanced", "cinematic"))
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--baseline-label", default="v0.5 checkpoint")
    parser.add_argument("--cache-dir", type=Path, help="Reuse the compiler's plate cache in this directory")
    args = parser.parse_args()
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(dir=output, prefix="cinematic-v06-"))
    print(directory, flush=True)
    profiles = dict.fromkeys(args.profile or ("draft", "balanced"))
    report = {}
    for name in profiles:
        report[name], image = render_still(directory, name, args.cache_dir)
        (directory / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n")
        if report[name]["jobs"]:
            result, = report[name]["jobs"]
            print(name, result["wall_seconds"], result.get("peak_rss_kib"), flush=True)
        else:
            print(name, "cached plate", flush=True)
    if args.baseline.is_file():
        compare(directory / "before-after.png", args.baseline, image, name, args.baseline_label)


if __name__ == "__main__":
    main()
