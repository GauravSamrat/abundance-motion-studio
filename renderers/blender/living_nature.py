import bpy
import sys
import math

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root

OUTPUT = output_root(ROOT)

scene = bpy.context.scene

# 1. ANIMATED WATER

river = bpy.data.objects.get("River")

assert river is not None, "River object not found"

material = river.data.materials[0]
material.use_nodes = True

nodes = material.node_tree.nodes
links = material.node_tree.links

shader = nodes.get("Principled BSDF")

shader.inputs["Base Color"].default_value = (
    0.025, 0.18, 0.24, 1
)

shader.inputs["Roughness"].default_value = 0.16
shader.inputs["Metallic"].default_value = 0.1

# Noise texture se water surface par chhoti ripples banao.
noise = nodes.new("ShaderNodeTexNoise")
noise.label = "Animated Water Ripples"
noise.noise_dimensions = "4D"

noise.inputs["Scale"].default_value = 3.5
noise.inputs["Detail"].default_value = 2
noise.inputs["Roughness"].default_value = 0.6

coords = nodes.new("ShaderNodeTexCoord")

links.new(
    coords.outputs["Object"],
    noise.inputs["Vector"]
)

# Bump mapping se extra geometry ke bina surface detail milegi.
bump = nodes.new("ShaderNodeBump")

bump.inputs["Strength"].default_value = 0.35
bump.inputs["Distance"].default_value = 0.08

links.new(
    noise.outputs["Fac"],
    bump.inputs["Height"]
)

links.new(
    bump.outputs["Normal"],
    shader.inputs["Normal"]
)

# Time ke saath water texture badlega.
for frame, value in [(1, 0), (36, 2.5)]:

    noise.inputs["W"].default_value = value

    noise.inputs["W"].keyframe_insert(
        data_path="default_value",
        frame=frame
    )


# 2. WATER GEOMETRY MOVEMENT

# Shape keys se river ki asli geometry bhi animate hogi.
river.shape_key_add(name="Basis")

wave_a = river.shape_key_add(name="Wave A")
wave_b = river.shape_key_add(name="Wave B")

for vertex in wave_a.data:

    vertex.co.z += 0.025 * math.sin(
        vertex.co.y * 1.8
    )

for vertex in wave_b.data:

    vertex.co.z += 0.025 * math.cos(
        vertex.co.y * 1.8
    )

for key in [wave_a, wave_b]:

    key.slider_min = -1
    key.slider_max = 1

# Do waves ko combine karke traveling wave banao.
for frame in range(1, 37, 3):

    phase = (frame - 1) * 0.18

    wave_a.value = math.cos(phase)
    wave_b.value = math.sin(phase)

    wave_a.keyframe_insert(
        data_path="value", frame=frame
    )

    wave_b.keyframe_insert(
        data_path="value", frame=frame
    )


# 3. WIND AND FOREST MOVEMENT

tree_count = 0

for tree in scene.objects:

    if not tree.name.startswith("Pine Crown"):
        continue

    tree_count += 1

    # Location se har tree ka wind response alag hoga.
    phase = tree.location.x * 0.15
    phase += tree.location.y * 0.08

    for frame in [1, 6, 12, 18, 24, 30, 36]:

        t = frame / scene.render.fps

        sway = math.sin(t * 2.2 + phase)

        tree.rotation_euler.x = 0.025 * sway
        tree.rotation_euler.y = 0.045 * sway

        tree.keyframe_insert(
            data_path="rotation_euler",
            frame=frame
        )

print("Animated tree crowns:", tree_count)


# 4. RESOURCE-FRIENDLY PREVIEW

scene.cycles.samples = 4
configure_preview(scene)

scene.render.resolution_x = 320
scene.render.resolution_y = 180

scene.render.fps = 12
scene.frame_start = 1
scene.frame_end = 36

scene.render.filepath = "//living-frames/frame_"

scene.frame_set(1)

# Original animated world ko safe rakho.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "living-world.blend")
)

print("LIVING NATURE ENGINE READY")
