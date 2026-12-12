import bpy
import math
import sys
import argparse

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root, render_stage_preview

OUTPUT = output_root(ROOT) / "atmosphere"

OUTPUT.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene

# Har environment ke liye alag lighting settings.
PRESETS = {
    "sunrise": {
        "elevation": 7,
        "rotation": 145,
        "strength": 0.35,
        "dust": 2.5
    },
    "day": {
        "elevation": 65,
        "rotation": 90,
        "strength": 0.45,
        "dust": 0.8
    },
    "sunset": {
        "elevation": 5,
        "rotation": 220,
        "strength": 0.35,
        "dust": 3.0
    },
    "cloudy": {
        "elevation": 45,
        "rotation": 135,
        "strength": 0.35,
        "dust": 1.5
    },
    "mist": {
        "elevation": 12,
        "rotation": 145,
        "strength": 0.35,
        "dust": 2.0
    },
    "night": {}
}

parser = argparse.ArgumentParser()

parser.add_argument(
    "--preset",
    choices=PRESETS,
    default="sunset"
)

args = parser.parse_args(
    sys.argv[sys.argv.index("--") + 1:]
    if "--" in sys.argv else []
)

preset = args.preset


# 1. SKY AND LIGHTING

# Purane world ko badalne ki jagah naya world banao.
world = bpy.data.worlds.new(
    f"Atmosphere - {preset}"
)

scene.world = world
world.use_nodes = True

nodes = world.node_tree.nodes
links = world.node_tree.links

nodes.clear()

background = nodes.new("ShaderNodeBackground")
output = nodes.new("ShaderNodeOutputWorld")

links.new(
    background.outputs[0],
    output.inputs["Surface"]
)


if preset == "night":

    # Raat ke liye dark blue ambient lighting.
    background.inputs["Color"].default_value = (
        0.025, 0.055, 0.15, 1
    )

    background.inputs["Strength"].default_value = 0.2

    # Chand ki roshni ke liye directional light.
    light = bpy.data.lights.new("Moonlight", "SUN")
    light.energy = 0.15
    light.color = (0.55, 0.7, 1.0)
    light.angle = math.radians(5)

    moon = bpy.data.objects.new("Moonlight", light)
    scene.collection.objects.link(moon)

    moon.rotation_euler = Vector(
        (0.3, 0.5, -1)
    ).to_track_quat("-Z", "Y").to_euler()

else:

    settings = PRESETS[preset]

    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"

    sky.sun_elevation = math.radians(
        settings["elevation"]
    )

    sky.sun_rotation = math.radians(
        settings["rotation"]
    )

    sky.dust_density = settings["dust"]

    background.inputs["Strength"].default_value = (
        settings["strength"]
    )

    links.new(
        sky.outputs["Color"],
        background.inputs["Color"]
    )


# 2. PROCEDURAL CLOUDS

if preset == "cloudy":

    # Cloudy sky ke liye procedural noise use karo.
    # Koi cloud image download nahi karna hai.

    sky.sun_disc = False

    coords = nodes.new("ShaderNodeTexCoord")

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5
    noise.inputs["Detail"].default_value = 4

    links.new(
        coords.outputs["Normal"],
        noise.inputs["Vector"]
    )

    ramp = nodes.new("ShaderNodeValToRGB")

    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[1].position = 0.65

    links.new(
        noise.outputs["Fac"],
        ramp.inputs["Fac"]
    )

    mix = nodes.new("ShaderNodeMixRGB")

    mix.inputs[2].default_value = (
        0.65, 0.69, 0.75, 1
    )

    links.new(ramp.outputs["Color"], mix.inputs[0])
    links.new(sky.outputs["Color"], mix.inputs[1])

    links.new(
        mix.outputs["Color"],
        background.inputs["Color"]
    )


# 3. LOW-COST DISTANCE FOG

if preset == "mist":

    # Asli volumetric simulation ki jagah depth fog.
    # Door ki objects dhundhli dikhengi.

    world.mist_settings.start = 5
    world.mist_settings.depth = 45
    world.mist_settings.falloff = "LINEAR"

    bpy.context.view_layer.use_pass_mist = True

    scene.use_nodes = True

    compositor = scene.node_tree
    compositor.nodes.clear()

    layers = compositor.nodes.new(
        "CompositorNodeRLayers"
    )

    mix = compositor.nodes.new(
        "CompositorNodeMixRGB"
    )

    mix.inputs[2].default_value = (
        0.42, 0.48, 0.52, 1
    )

    composite = compositor.nodes.new(
        "CompositorNodeComposite"
    )

    compositor.links.new(
        layers.outputs["Mist"],
        mix.inputs[0]
    )

    compositor.links.new(
        layers.outputs["Image"],
        mix.inputs[1]
    )

    compositor.links.new(
        mix.outputs["Image"],
        composite.inputs["Image"]
    )


# 4. OPTIMIZED PREVIEW

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"

scene.cycles.samples = 8
configure_preview(scene)

scene.render.resolution_x = 480
scene.render.resolution_y = 270
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.frame_set(18)

scene.render.filepath = f"//{preset}.png"

# Editable world save karo, original safe rahega.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / f"{preset}.blend")
)

render_stage_preview()

print("ATMOSPHERE READY:", preset)
