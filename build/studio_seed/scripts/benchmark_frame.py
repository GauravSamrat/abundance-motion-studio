"""Time one low-cost CPU frame of a trusted local .blend without saving the scene."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

from PIL import Image


def benchmark(scene, frame):
    scene = scene.resolve(strict=True)
    if scene.suffix.lower() != ".blend":
        raise ValueError("Expected a .blend file")
    with tempfile.TemporaryDirectory(prefix="ams_bench_") as directory:
        image = Path(directory) / "frame.png"
        # Skip compositor file-output nodes and the sequencer for an isolated probe.
        setup = f"""
import bpy
scene = bpy.context.scene
scene.frame_set({frame})
r = scene.render
r.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
r.use_compositing = r.use_sequencer = r.use_border = r.use_multiview = False
r.resolution_x, r.resolution_y, r.resolution_percentage = 160, 90, 100
r.image_settings.file_format = 'PNG'
r.filepath = {str(image)!r}
bpy.ops.render.render(write_still=True)
"""
        start = time.monotonic()
        subprocess.run(["blender", "--background", "--factory-startup", "--disable-autoexec",
                        str(scene), "-noaudio", "-t", "2", "--python-exit-code", "1",
                        "--python-expr", setup], timeout=45, check=True,
                       stdout=subprocess.DEVNULL)
        elapsed = time.monotonic() - start
        with Image.open(image) as result:
            result.load()
            if result.size != (160, 90):
                raise RuntimeError("Unexpected frame dimensions")
            extrema = result.convert("L").getextrema()
        return dict(scene=scene.name, frame=frame, seconds=round(elapsed, 3),
                    luminance_range=extrema, bytes=image.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("--frame", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.scene, args.frame)))
