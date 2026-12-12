import bpy
import sys
import math

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root, render_stage_preview
from characters import catalog
sys.path.insert(0, str(Path(__file__).parent))
from actors import import_character, place
from valley import VALLEY

OUTPUT = output_root(ROOT)

scene = bpy.context.scene

# Fixture-specific direction and camera stay here. The importer is shared.
scene.render.fps = 12
scene.render.fps_base = 1
asset_id = "fox-original"
entry = catalog()[asset_id]
character = entry["character"]
y = VALLEY.walk_start
x = VALLEY.road_x(y)
spec = dict(asset=asset_id, sha256=entry["sha256"], character=character,
            clip=character["actions"]["walk"], controller="Fox Controller",
            yaw=VALLEY.fox_heading(y))
controller, rig, meshes = import_character(spec)
walk_action = rig.animation_data.action
scene.frame_start = max(0, math.ceil(walk_action.frame_range[0]))
scene.frame_end = math.floor(walk_action.frame_range[1])
scene.frame_set(scene.frame_start)
ground_z = place(controller, meshes, scene.objects["Mountain Valley"], (x, y), .08)

# 6. CINEMATIC CHARACTER CAMERA

# Fox ko close-up mein dekhne ke liye naya camera.
bpy.ops.object.camera_add(
    location=(x+3, y-4, ground_z+1.6)
)

camera = bpy.context.object
camera.name = "Wildlife Camera"

target = Vector((x, y, ground_z+0.32))

camera.rotation_euler = (
    target - camera.location
).to_track_quat("-Z", "Y").to_euler()

camera.data.lens = 48

scene.camera = camera


# 7. LOW-RESOURCE PREVIEW

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
configure_preview(scene)

scene.render.resolution_x = 480
scene.render.resolution_y = 270
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.render.filepath = "//first-wildlife.png"

# Existing world overwrite nahi karna hai.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "first-wildlife.blend")
)

render_stage_preview()

print("LIFE ENGINE READY")
print("Animation:", walk_action.name)
print("Frames:", scene.frame_start, scene.frame_end)
