"""Runs inside Blender: blender -b --factory-startup --python blender_job.py -- scene.json out.png"""
import json
import math
import sys

import bpy
from mathutils import Vector

scene_path, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
with open(scene_path, encoding="utf-8") as f:
    data = json.load(f)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, rgb, glow=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = (*rgb, 1)
    node.inputs["Roughness"].default_value = 0.4
    for key in ("Emission Color", "Emission"):
        if key in node.inputs:
            node.inputs[key].default_value = (*rgb, 1)
            break
    node.inputs["Emission Strength"].default_value = glow
    return mat


def make(obj):
    p = obj["params"]
    if obj["type"] == "cube":
        bpy.ops.mesh.primitive_cube_add(size=p["size"])
    elif obj["type"] == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=p["radius"], segments=48, ring_count=24)
        bpy.ops.object.shade_smooth()
    elif obj["type"] == "circle":
        bpy.ops.mesh.primitive_torus_add(major_radius=p["radius"], minor_radius=p["width"] / 2,
                                         major_segments=96, minor_segments=16)
    else:  # line: a thin cylinder along the X axis
        bpy.ops.mesh.primitive_cylinder_add(radius=p["width"] / 2, depth=p["length"], rotation=(0, math.pi / 2, 0))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    return bpy.context.object


COLORS = {"line": (1.0, 0.55, 0.05), "circle": (0.05, 0.75, 0.9), "sphere": (0.9, 0.15, 0.2), "cube": (0.15, 0.35, 1.0)}
reach = 2.5
for item in data["objects"]:
    shape = make(item)
    shape.name = item["id"]
    shape.location = item["location"]
    shape.rotation_euler = [math.radians(a) for a in item["rotation_deg"]]
    shape.scale = item["scale"]
    shape.data.materials.append(material(item["id"], COLORS[item["type"]]))
    size = max(item["params"].values()) * max(item["scale"])
    reach = max(reach, Vector(item["location"]).length + size)

# thin X (red), Y (green), Z (blue) guides
for axis, rot, rgb in ((0, (0, math.pi / 2, 0), (1, 0.05, 0.05)), (1, (-math.pi / 2, 0, 0), (0.05, 0.8, 0.1)),
                       (2, (0, 0, 0), (0.05, 0.2, 1))):
    loc = [0, 0, 0]
    loc[axis] = reach / 2
    bpy.ops.mesh.primitive_cylinder_add(radius=reach * 0.004, depth=reach, location=loc, rotation=rot)
    bpy.context.object.data.materials.append(material("axis", rgb, 0.8))

camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.lens = 60
direction = Vector((1, -1.6, 1)).normalized()
camera.location = direction * reach * 4.2
camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3
sun.rotation_euler = (math.radians(45), math.radians(20), 0)
scene.collection.objects.link(sun)
scene.world = bpy.data.worlds.new("world")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.04, 0.06, 0.12, 1)
bg.inputs["Strength"].default_value = 1.0

scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = False
scene.view_settings.view_transform = "Standard"
scene.render.resolution_x = data["render"]["width"]
scene.render.resolution_y = data["render"]["height"]
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = out_path
bpy.ops.render.render(write_still=True)
print("AMS_STUDIO2_OK:", out_path)
