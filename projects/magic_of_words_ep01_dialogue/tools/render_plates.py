"""Render vertical story plates from the existing Time Machine previz blend.

Run:
  blender -b <demo_previz.blend> --python render_plates.py -- <spec.json> [--only key1,key2]

Spec JSON: {"out_dir": "...", "width": 270, "height": 480, "samples": 4,
            "plates": [{"key": "...", "frame": 246, "cam": [x,y,z], "look": [x,y,z], "lens": 70}, ...]}
The blend is opened read-only; nothing is saved back to it.
"""
import json
import os
import sys
import time

import bpy
from mathutils import Vector


def look_at(cam, loc, look):
    cam.location = Vector(loc)
    direction = Vector(look) - Vector(loc)
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = direction.to_track_quat("-Z", "Y")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    spec_path = argv[0]
    only = None
    if "--only" in argv:
        only = set(x.strip() for x in argv[argv.index("--only") + 1].split(",") if x.strip())
    spec = json.loads(open(spec_path, encoding="utf-8").read())
    scene = bpy.context.scene
    cam = scene.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.parent = None
    scene.render.resolution_x = int(spec.get("width", 270))
    scene.render.resolution_y = int(spec.get("height", 480))
    scene.render.resolution_percentage = 100
    scene.cycles.samples = int(spec.get("samples", 4))
    scene.cycles.use_denoising = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_freestyle = bool(spec.get("freestyle", True))
    out_dir = spec["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    for p in spec["plates"]:
        if only and p["key"] not in only:
            continue
        out_path = os.path.join(out_dir, p["key"] + ".png")
        if os.path.isfile(out_path) and not spec.get("force", False):
            print("PLATE_SKIP", p["key"], flush=True)
            continue
        scene.frame_set(int(p["frame"]))
        cam.data.lens = float(p["lens"])
        look_at(cam, p["cam"], p["look"])
        scene.render.filepath = out_path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print("PLATE_OK %s %.1fs" % (p["key"], time.time() - t0), flush=True)
    print("PLATES_DONE", flush=True)


if __name__ == "__main__":
    main()
