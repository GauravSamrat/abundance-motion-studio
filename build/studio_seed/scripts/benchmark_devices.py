"""Probe Cycles or benchmark one matched Mage and Fox still per device."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from compiler import ProjectCompiler
from plate_adapter import Plates
from render_device import DeviceUnavailable, probe


def benchmark(devices, directory):
    original = ProjectCompiler(ROOT / "projects/encounter.json").project
    scene, = original["scenes"]
    runs = {}
    for device in devices:
        project = deepcopy(original)
        quality = project["creative"].setdefault("quality", {})
        quality.update(device=device, cpu_fallback=False, seconds=120)
        # An isolated cache guarantees timed renders, with the shared baked valley as input.
        runs[device] = Plates(project, "balanced", directory / "plates")
    comparison = {}
    for device, plates in runs.items():
        settings = {key: value for key, value in plates.options.items()
                    if key not in ("device", "device_identity")}
        entry = plates.plan[scene["id"]]
        shot = {key: value for key, value in entry.items() if key != "samples"}
        samples = [{key: value for key, value in item.items() if key != "key"}
                   for item in entry["samples"]]
        if len(samples) != 1:
            raise ValueError("Device benchmark requires exactly one authored sample")
        signature = (settings, shot, samples)
        if comparison and signature != next(iter(comparison.values())):
            raise ValueError("Device comparisons require identical quality and scene inputs")
        comparison[device] = signature
    report = {}
    for device, plates in runs.items():
        out = directory / f"{device}.png"
        plates.load(scene, 0, preview=True).convert("RGB").save(out)
        job, = plates.report["jobs"]
        actual = job["resources"]["backend"]
        if actual != device:
            raise RuntimeError(f"Requested {device}, got {actual}")
        report[device] = dict(plates.report, image=out.name)
        (directory / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(device, json.dumps(dict(frame_seconds=job["frames"][0]["seconds"],
                                      job_seconds=job["wall_seconds"],
                                      peak_rss_kib=job.get("peak_rss_kib"),
                                      denoiser=job["resources"]["denoiser"])), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--probe-only", action="store_true", help="Only enumerate devices")
    mode.add_argument("--gpu", choices=("cuda", "optix"), help="Time CPU and this GPU on the same still")
    args = parser.parse_args()
    try:
        if args.probe_only:
            print(json.dumps(probe(), indent=2))
            return
        devices = ("cpu", args.gpu) if args.gpu else ("cpu",)
        output = ROOT / "output"
        output.mkdir(exist_ok=True)
        directory = Path(tempfile.mkdtemp(dir=output, prefix="device-benchmark-"))
        print(directory, flush=True)
        benchmark(devices, directory)
    except DeviceUnavailable as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
