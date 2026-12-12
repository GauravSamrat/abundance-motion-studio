"""Procedural valley materials and low-cost exterior lighting."""
from math import cos, radians, sin

import bpy
from mathutils import Vector

# Scene-linear colors, world-space noise scale, bump strength and roughness.
SURFACES = {
    "Grass": ((.058, .105, .019), (.25, .33, .081), 2.5, .17, .86),
    "Village Road": ((.15, .089, .06), (.34, .25, .158), 9, .22, .88),
    "Mountain Rock": ((.138, .132, .144), (.34, .29, .25), 1.9, .24, .83),
    "Stone Foundation": ((.125, .108, .101), (.37, .29, .22), 5, .24, .82),
    "Dark Wood": ((.067, .03, .014), (.23, .115, .047), 3, .22, .64),
    "Tree Bark": ((.058, .029, .014), (.20, .106, .043), 2.6, .2, .85),
    "River": ((.016, .076, .088), (.038, .19, .202), 2.9, .21, .23),
    "Pine Leaves": ((.023, .061, .045), (.073, .177, .091), 4, .11, .82),
    "Cream Plaster": ((.49, .374, .255), (.74, .65, .47), 6, .11, .89),
}


def dress_surfaces():
    for name, (dark, light, scale, strength, roughness) in SURFACES.items():
        material = bpy.data.materials.get(name)
        if not material or not material.use_nodes:
            continue
        nodes, links = material.node_tree.nodes, material.node_tree.links
        shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
        coords = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
        stretch = {"River": (3.5, .46, 1), "Dark Wood": (6, 6, .3), "Tree Bark": (5, 5, .32)}
        if name in stretch:
            vector = nodes.new("ShaderNodeVectorMath")
            vector.operation = "MULTIPLY"
            vector.inputs[1].default_value = stretch[name]
            links.new(coords, vector.inputs[0])
            coords = vector.outputs["Vector"]
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 2.2
        links.new(coords, noise.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        for entry, value, color in zip(ramp.color_ramp.elements, (.22, .77), (dark, light)):
            entry.position, entry.color = value, (*color, 1)
        links.new(noise.outputs["Fac"], ramp.inputs[0])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = .045 if name != "River" else .025
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs[0], shader.inputs["Normal"])
        shader.inputs["Roughness"].default_value = roughness


def light_scene(scene, preset, anchor):
    # Elevation and azimuth, key power/color/size, sky power, fill watts and exposure.
    elevation, bearing, power, color, angle, sky_power, fill_watts, exposure = {
        "daylight": (39, 245, 2.2, (1, .90, .74), 4, .32, 85, -.15),
        "sunset": (23, 245, 2.7, (1, .64, .35), 6, .34, 175, .05),
        "overcast": (43, 245, .45, (.78, .87, 1), 30, .58, 100, .2),
        "trail-sunset": (28, 196, 2.4, (1, .77, .51), 6, .26, 175, .05),
    }[preset]
    scene.world = bpy.data.worlds.new("AMS " + preset)
    scene.world.use_nodes = True
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_elevation = radians(elevation)
    sky.sun_rotation = radians(bearing)
    background = nodes.get("Background")
    links.new(sky.outputs["Color"], background.inputs["Color"])
    background.inputs["Strength"].default_value = sky_power

    sun = bpy.data.lights.new("AMS soft sun", "SUN")
    sun.color, sun.energy, sun.angle = color, power, radians(angle)
    key = bpy.data.objects.new(sun.name, sun)
    scene.collection.objects.link(key)
    azimuth, height = radians(bearing), radians(elevation)
    direction = Vector((cos(azimuth) * cos(height), sin(azimuth) * cos(height), sin(height)))
    key.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.lights.new("AMS bounce fill", "AREA")
    fill.color, fill.energy, fill.shape, fill.size = (.69, .81, 1), fill_watts, "DISK", 4
    bounce = bpy.data.objects.new(fill.name, fill)
    scene.collection.objects.link(bounce)
    bounce.location = anchor + Vector((-2.5, -.6, 2.9))
    bounce.rotation_euler = (anchor - bounce.location).to_track_quat("-Z", "Y").to_euler()

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1

    # Screen-space atmospheric perspective keeps the Cycles volume budget at zero.
    scene.render.use_compositing = True
    scene.world.mist_settings.start = 6
    scene.world.mist_settings.depth = 44
    scene.world.mist_settings.falloff = "LINEAR"
    bpy.context.view_layer.use_pass_mist = True
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    layers = tree.nodes.new("CompositorNodeRLayers")
    strength = tree.nodes.new("CompositorNodeMath")
    strength.operation = "MULTIPLY"
    strength.inputs[1].default_value = .40 if preset in ("sunset", "trail-sunset") else .32
    tree.links.new(layers.outputs["Mist"], strength.inputs[0])
    haze = tree.nodes.new("CompositorNodeMixRGB")
    haze.inputs[2].default_value = (.40, .39, .51, 1) if preset in ("sunset", "trail-sunset") else (.39, .47, .58, 1)
    tree.links.new(strength.outputs[0], haze.inputs[0])
    tree.links.new(layers.outputs["Image"], haze.inputs[1])
    output = tree.nodes.new("CompositorNodeComposite")
    tree.links.new(haze.outputs[0], output.inputs["Image"])
