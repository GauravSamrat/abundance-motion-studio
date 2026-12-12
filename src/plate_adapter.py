"""Bounded CPU Cycles jobs. No project-supplied code or command arguments."""
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "renderers/blender/plates.py"


def hardware():
    cpus = (getattr(os, "process_cpu_count", os.cpu_count)() or 1)
    if hasattr(os, "sched_getaffinity"):
        cpus = min(cpus, len(os.sched_getaffinity(0)))
    limits = []
    if hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
        limits.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    group = Path("/sys/fs/cgroup")
    try:
        quota, period = (group / "cpu.max").read_text().split()
        if quota != "max":
            cpus = min(cpus, max(1, int(quota) // int(period)))
    except OSError:
        pass
    try:
        limit = (group / "memory.max").read_text().strip()
        if limit != "max":
            limits.append(int(limit))
    except OSError:
        pass
    return cpus, min(limits, default=0)


def profile(name, width, height, resources=None):
    cpus, memory = resources or hardware()
    small = cpus <= 2 or memory < 10 * 1024**3
    if name not in ("draft", "final"):
        raise ValueError("Unknown render profile")
    draft = name == "draft"
    scale = min(1, (320 if small else 640) / max(width, height)) if draft else 1
    return dict(size=[max(2, int(n * scale / 2) * 2) for n in (width, height)],
                median=name == "draft",
                threads=max(1, min(cpus, 2 if small else 4)),
                samples=((4 if small else 8) if draft else (16 if small else 32)))


def execute(source, job, folder):
    request = folder / "job.json"
    request.write_text(json.dumps(job), encoding="utf-8")
    start = time.monotonic()
    result = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                             "-noaudio", str(source), "-t", str(job["threads"]),
                             "--python-exit-code", "1", "-P", str(SCRIPT), "--", str(request)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            timeout=90)
    frames = [json.loads(line[10:]) for line in result.stdout.splitlines()
              if line.startswith("AMS_FRAME ")]
    if result.returncode or len(frames) != len(job["items"]):
        raise RuntimeError(result.stdout[-1500:])
    return dict(wall_seconds=round(time.monotonic() - start, 3), frames=frames)


class Plates:
    """Resolve lazily on segment misses. Only this layer calls Blender."""

    def __init__(self, project, name, directory):
        from cache import hash_file
        from creative import checked_source, compile_shots

        settings = project["project"]
        self.options = profile(name, settings["width"], settings["height"])
        version = subprocess.check_output(["blender", "--version"], text=True, timeout=10)
        import PIL
        common = (SCRIPT, Path(__file__), ROOT / "src/creative.py", ROOT / "src/characters.py",
                  ROOT / "src/cache.py", ROOT / "renderers/blender/grounding.py")
        imports = (ROOT / "src/blender_preview.py", ROOT / "renderers/blender/actors.py",
                   ROOT / "renderers/blender/encounter.py")
        renderer = {"common": [version.strip(), PIL.__version__, *map(hash_file, common)],
                    "import": list(map(hash_file, imports))}
        self.plan = compile_shots(project, self.options, renderer)
        self.sources = {key: checked_source(key, digest) for key, digest in sorted({
            (entry["asset"], entry["sha256"]) for entry in self.plan.values()})}
        from characters import catalog, verified_glb
        for entry in self.plan.values():
            actor = entry["actor"]
            if actor["mode"] == "import":
                verified_glb(catalog()[actor["asset"]])
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.ready = {}
        self.report = dict(profile=name, settings=self.options, rendered=0, reused=0,
                           jobs=[], plan=self.plan)

    def keys(self, scene):
        return [item["key"] for item in self.plan[scene["id"]]["samples"]]

    def load(self, scene, progress, preview=False):
        from tempfile import TemporaryDirectory
        from PIL import Image, ImageFilter
        from cache import hash_file

        entry = self.plan[scene["id"]]
        samples = entry["samples"]
        requested = samples[min(int(progress * len(samples)), len(samples) - 1)]
        key = requested["key"]
        if key not in self.ready:
            with TemporaryDirectory(dir=self.directory) as temp:
                folder = Path(temp)
                pending = {}
                for item in ([requested] if preview else samples):
                    digest = item["key"]
                    if digest in self.ready:
                        continue
                    path = self.directory / (digest + ".png")
                    checksum = path.with_suffix(".sha256")
                    if (path.is_file() and checksum.is_file()
                            and checksum.read_bytes() == hash_file(path).encode()):
                        self.ready[digest] = path
                        self.report["reused"] += 1
                    else:
                        pending[digest] = dict(item, output=str(folder / path.name))
                if pending:
                    job = dict(self.options, camera=entry["camera"], actor=entry["actor"],
                               items=list(pending.values()))
                    stats = execute(self.sources[entry["asset"]], job, folder)
                    self.report["jobs"].append(stats)
                    self.report["rendered"] += len(pending)
                    for digest, item in pending.items():
                        source = Path(item["output"])
                        with Image.open(source) as image:
                            image.load()
                            if list(image.size) != self.options["size"]:
                                raise RuntimeError("Incorrect plate dimensions")
                            if self.options["median"]:
                                filtered = image.filter(ImageFilter.MedianFilter(3))
                        if self.options["median"]:
                            filtered.save(source)
                        path = self.directory / source.name
                        checksum = source.with_suffix(".sha256")
                        checksum.write_bytes(hash_file(source).encode())
                        source.replace(path)
                        checksum.replace(path.with_suffix(".sha256"))
                        self.ready[digest] = path
        with Image.open(self.ready[key]) as image:
            return image.convert("RGBA")
