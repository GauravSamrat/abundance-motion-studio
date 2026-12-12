import bpy
import sys

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root

OUTPUT = output_root(ROOT)

scene = bpy.context.scene
camera = scene.camera

assert camera is not None, "Camera not found"

# Purani camera animation clear karo.
camera.animation_data_clear()

# Preview settings: kam resources, jaldi feedback.
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 4
configure_preview(scene)

scene.render.resolution_x = 320
scene.render.resolution_y = 180
scene.render.resolution_percentage = 100

scene.render.fps = 12
scene.render.fps_base = 1

scene.frame_start = 1
scene.frame_end = 36


def camera_position(frame, location, target):

    # Camera ki position aur dekhne ki direction set karo.
    camera.location = location

    direction = Vector(target) - camera.location

    camera.rotation_euler = direction.to_track_quat(
        "-Z", "Y"
    ).to_euler()

    # Blender beech ke frames automatically interpolate karega.
    camera.keyframe_insert(
        data_path="location",
        frame=frame
    )

    camera.keyframe_insert(
        data_path="rotation_euler",
        frame=frame
    )


# Opening: poori valley ka aerial view.
camera_position(
    1,
    (0, -25, 10),
    (0, 10, 2)
)

# Middle: camera river ke kareeb aayega.
camera_position(
    18,
    (-1, -17, 7),
    (0, 16, 2)
)

# Ending: valley ke andar aage badhega.
camera_position(
    36,
    (2, -8, 5),
    (0, 22, 2)
)

# Natural camera movement.
action = camera.animation_data.action

for curve in action.fcurves:

    for point in curve.keyframe_points:
        point.interpolation = "BEZIER"
        point.handle_left_type = "AUTO_CLAMPED"
        point.handle_right_type = "AUTO_CLAMPED"

camera.data.lens = 28

scene.render.image_settings.file_format = "PNG"
scene.render.filepath = "//world-frames/frame_"

scene.frame_set(1)

# Original world ko overwrite nahi karna hai.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "world-journey.blend")
)

print("CAMERA ANIMATION READY")
