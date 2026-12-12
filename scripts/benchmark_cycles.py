"""Compare one frame at fixed resolution. Peak RSS is measured on Linux."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageChops, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from plate_adapter import execute, profile


def quality(reference, path):
    with Image.open(path) as image:
        diff = ImageChops.difference(reference, image.convert("RGB"))
        mse = sum(ImageStat.Stat(diff).sum2) / (3 * image.width * image.height)
        return dict(bytes=path.stat().st_size, psnr_db=round(10 * math.log10(255**2 / mse), 2)
                    if mse else None)


def measure(folder, scene, mode):
    start = time.monotonic()
    output = folder / (mode + ".png")
    if mode == "median":
        from PIL import ImageFilter
        start_cpu = time.process_time()
        with Image.open(folder / "fixed.png") as image:
            image.filter(ImageFilter.MedianFilter(3)).save(output)
        stats = {"wall_seconds": round(time.monotonic() - start, 3)}
    elif mode == "spatial":
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(folder / "fixed.png"),
                        "-vf", "hqdn3d=4:3:0:0", "-threads", "1", str(output)],
                       check=True, timeout=15)
        stats = {"wall_seconds": round(time.monotonic() - start, 3)}
    else:
        from characters import catalog, resolve_actor
        assets = catalog()
        job = profile("final", 160, 90)
        job["actor"], _ = resolve_actor(assets, assets["valley-walk"], "fox-original", "walk", "wildlife")
        job.update(samples=64 if mode == "reference" else 16,
                   adaptive=mode == "adaptive", persistent=mode == "persistent")
        outputs = [output]
        if mode in ("fixed", "persistent"):
            outputs.insert(0, folder / (mode + "-cold.png"))
        job["items"] = [dict(frame=12, visible=True, output=str(path)) for path in outputs]
        stats = execute(scene, job, folder)
    if sys.platform.startswith("linux"):
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF if mode == "median" else resource.RUSAGE_CHILDREN)
        stats.update(peak_mib=round(usage.ru_maxrss / 1024, 2),
                     cpu_seconds=round(usage.ru_utime + usage.ru_stime, 3))
    if mode == "median":
        stats["cpu_seconds"] = round(time.process_time() - start_cpu, 3)
    with Image.open(folder / "reference.png") as ref:
        stats.update(quality(ref.convert("RGB"), output))
    (folder / (mode + ".json")).write_text(json.dumps(stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    modes = ("reference", "fixed", "adaptive", "persistent", "spatial", "median")
    parser.add_argument("--mode", choices=modes)
    parser.add_argument("--folder", type=Path)
    args = parser.parse_args()
    if args.mode:
        measure(args.folder, args.scene, args.mode)
    else:
        Path("output").mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir="output", prefix="cycles-")).resolve()
        print(folder, flush=True)
        for mode in modes:
            subprocess.run([sys.executable, __file__, str(args.scene.resolve()), "--mode", mode,
                            "--folder", str(folder)], check=True)
            print(mode, (folder / (mode + ".json")).read_text(), flush=True)
