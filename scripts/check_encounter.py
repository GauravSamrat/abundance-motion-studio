"""Build a fresh one-frame encounter and a short baked two-rig GLB."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from compiler import ProjectCompiler
from plate_adapter import ROOT, Plates, execute, profile
from inspect_asset import inspect_binary
from PIL import Image, ImageFilter

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true",
                        help="Check contact and visibility, render three stills instead of exporting GLB")
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / "scripts/check_blender.py")], check=True)
    studio = ProjectCompiler(ROOT / "projects/encounter.json")
    (ROOT / "output").mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(dir=ROOT / "output", prefix="encounter-"))
    print(directory, flush=True)
    plates = Plates(studio.project, "draft", directory)
    entry, = plates.plan.values()
    sample, = entry["samples"]
    image = directory / "encounter.png"
    glb = directory / "encounter.glb"
    job = dict(profile("final", 480, 270), actor=entry["actor"], camera=entry["camera"],
               items=[dict(sample, output=str(image))], export=str(glb))
    job.update(size=[480, 270], samples=12)
    if args.verify:
        job.pop("export")
        job["verify_poses"] = str(directory / "poses.json")
        job["items"] = [dict(frame=frame, visible=True, output=str(directory / (label + ".png")))
                        for frame, label in [(1, "begin"), (6.5, "middle"), (12, "end")]]
    report = execute(plates.sources[entry["asset"]], job, directory)
    if args.verify:
        for item in job["items"]:
            raw = Path(item["output"])
            with Image.open(raw) as result:
                if list(result.size) != job["size"] or len(set(result.convert("L").getextrema())) == 1:
                    raise ValueError("Invalid preview frame")
                result.filter(ImageFilter.MedianFilter(3)).save(raw.with_name(raw.stem + "-draft.png"))
        (directory / "report.json").write_text(json.dumps(report, indent=2))
        print(report)
        sys.exit(0)
    with Image.open(image) as result:
        result.filter(ImageFilter.MedianFilter(3)).save(directory / "draft.png")
        low, high = result.convert("L").getextrema()
        if high == low:
            raise ValueError("Flat render")
    report.update(glb=inspect_binary(glb), image_bytes=image.stat().st_size, glb_bytes=glb.stat().st_size)
    if report["glb"]["skins"] != 2 or not report["glb"]["clips"]:
        raise ValueError("Incomplete character export")
    print(report)
    (directory / "report.json").write_text(json.dumps(report, indent=2))
