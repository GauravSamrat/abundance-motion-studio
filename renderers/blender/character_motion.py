import bpy
import sys
import math

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root
from valley import VALLEY
from characters import catalog

OUTPUT = output_root(ROOT)

scene = bpy.context.scene

assets = catalog()
binding = assets["valley-walk"]["bindings"]["fox-original"]
clip = assets["fox-original"]["character"]["actions"]["walk"]
controller = bpy.data.objects.get(binding["controller"])
terrain = bpy.data.objects.get("Mountain Valley")
camera = bpy.data.objects.get("Wildlife Camera")

assert controller, "Fox Controller missing"
assert terrain, "Terrain missing"
assert camera, "Wildlife Camera missing"

FPS = 12
FRAMES = 24

scene.frame_set(scene.frame_start)

# Character aur camera ki original position safe rakho.
origin = controller.location.copy()
camera_origin = camera.location.copy()


# 1. REUSABLE WALKING CYCLE

rig_count = 0

for rig in controller.children_recursive:

    if rig.type != "ARMATURE":
        continue

    data = rig.animation_data

    if not data or not data.action:
        continue

    action = data.action

    if not any(t.name == clip and any(s.action == action for s in t.strips)
               for t in data.nla_tracks):
        continue

    length = action.frame_range[1] - action.frame_range[0]

    assert length > 0

    # Purani animation ko repeatable NLA strip banao.
    action.use_fake_user = True

    for track in data.nla_tracks:
        track.mute = True

    data.action = None

    track = data.nla_tracks.new()
    track.name = "AMS Walking Cycle"

    strip = track.strips.new(
        clip, 1, action
    )

    strip.repeat = max(1, math.ceil(FRAMES / length))
    strip.blend_type = "REPLACE"
    strip.extrapolation = "HOLD"

    rig_count += 1

assert rig_count > 0, "Walking rig not found"


# 2. TERRAIN DETECTION

inverse = terrain.matrix_world.inverted()


def ground(x, y):

    start = inverse @ Vector((x, y, 100))

    direction = inverse.to_3x3() @ Vector((0, 0, -1))

    hit, point, normal, index = terrain.ray_cast(
        start, direction.normalized()
    )

    assert hit, "Path outside terrain"

    return (terrain.matrix_world @ point).z


# 3. CHARACTER PATH

start_y = VALLEY.walk_start
end_y = VALLEY.walk_end

start_x = VALLEY.road_x(start_y)
start_z = ground(start_x, start_y)

controller.animation_data_clear()
camera.animation_data_clear()

scene.frame_start = 1
scene.frame_end = FRAMES
scene.render.fps = FPS
scene.render.fps_base = 1

for frame in range(1, FRAMES + 1):

    progress = (frame - 1) / (FRAMES - 1)

    # Character ko road ke curved path par chalao.
    y = start_y + (end_y - start_y) * progress

    x = VALLEY.road_x(y)
    z = ground(x, y)

    movement = Vector((
        x - start_x,
        y - start_y,
        z - start_z
    ))

    controller.location = origin + movement
    controller.rotation_euler.z = VALLEY.fox_heading(y)
    controller.keyframe_insert(data_path="rotation_euler", frame=frame)

    controller.keyframe_insert(
        data_path="location",
        frame=frame
    )

    # Camera character ke saath move karega.
    camera.location = camera_origin + movement

    target = Vector((x, y, z + 0.32))

    camera.rotation_euler = (
        target - camera.location
    ).to_track_quat("-Z", "Y").to_euler()

    camera.keyframe_insert(
        data_path="location",
        frame=frame
    )

    camera.keyframe_insert(
        data_path="rotation_euler",
        frame=frame
    )


# Constant movement speed rakho.
for obj in [controller, camera]:

    for curve in obj.animation_data.action.fcurves:

        for point in curve.keyframe_points:

            point.interpolation = "LINEAR"


# Correct the authored path too. Existing saved scenes get the same adjustment
# in the plate adapter without changing the original blend.
sys.path.insert(0, str(Path(__file__).parent))
from grounding import FOX, walk_samples, ground as ground_actor
meshes = [o for o in controller.children_recursive if o.type == "MESH" and o.find_armature()]
ground_actor(scene, controller, meshes, FOX, walk_samples())

# 4. PREVIEW SETTINGS

scene.camera = camera

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 4
configure_preview(scene)

scene.render.resolution_x = 320
scene.render.resolution_y = 180
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.render.filepath = "//character-frames/frame_"

scene.frame_set(1)

# Original wildlife scene ko overwrite mat karo.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "character-journey.blend")
)

print("CHARACTER MOVEMENT READY")
print("Animated rigs:", rig_count)
print("Frames:", FRAMES)
print("Duration:", FRAMES / FPS)
