"""Blender 4.0 single-armature GLB adapter. Only trusted catalog assets."""
import math

import bpy
from mathutils import Vector
from blender_preview import ensure_numpy
from characters import ROOT, catalog, verified_glb


def geometry(meshes):
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    for mesh in meshes:
        evaluated = mesh.evaluated_get(deps)
        matrix = evaluated.matrix_world
        for vertex in evaluated.data.vertices:
            yield matrix @ vertex.co


def bounds(meshes):
    points = list(geometry(meshes))
    return tuple(Vector([op(p[i] for p in points) for i in range(3)]) for op in (min, max))


def import_character(spec):
    ensure_numpy(ROOT)
    entry = catalog()[spec["asset"]]
    c = entry["character"]
    if entry["sha256"] != spec["sha256"] or c != spec["character"]:
        raise ValueError("Character registration changed since compilation")
    path = verified_glb(entry)
    existing = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [o for o in bpy.data.objects if o not in existing]
    rig, = [o for o in imported if o.type == "ARMATURE"]
    if len(rig.data.bones) != c["bones"]:
        raise ValueError("Unexpected skeleton")
    data = rig.animation_data
    clips = {}
    for track in data.nla_tracks:
        track.mute = True
        for strip in track.strips:
            clips[track.name] = strip.action
    if spec["clip"] not in clips:
        raise ValueError(f"Clip {spec['clip']} unavailable. Found {sorted(clips)}")
    data.action = clips[spec["clip"]]
    controller = bpy.data.objects.new(spec["controller"], None)
    bpy.context.scene.collection.objects.link(controller)
    rig.parent = controller
    meshes = []
    for obj in imported:
        if obj.type == "MESH":
            if obj.find_armature() == rig or obj.name in c["attachments"]:
                meshes.append(obj)
            else:
                obj.hide_render = True
                obj.hide_set(True)
    if not meshes:
        raise ValueError("Missing character geometry")
    bpy.context.scene.frame_set(0)
    low, high = bounds(meshes)
    scale = c["height_m"] / (high.z - low.z) if c["height_m"] else c["meters_per_unit"]
    controller.scale = (scale,) * 3
    # The application yaw convention is a rotation from Blender -Y.
    correction = {"-Y": 0, "+Y": math.pi, "+X": -math.pi/2, "-X": math.pi/2}
    controller.rotation_euler.z = spec["yaw"] + correction[c["forward"]]
    print("AMS_ACTOR", spec["asset"], len(clips), spec["clip"], len(meshes), "meshes")
    return controller, rig, meshes


def place(controller, meshes, terrain, xy, clearance):
    inverse = terrain.matrix_world.inverted()
    hit, location, _, _ = terrain.ray_cast(inverse @ Vector((*xy, 100)),
                                           inverse.to_3x3() @ Vector((0, 0, -1)))
    if not hit:
        raise ValueError("Character outside terrain")
    floor = (terrain.matrix_world @ location).z
    low, high = bounds(meshes)
    center = (low + high) / 2
    controller.location += Vector((xy[0] - center.x, xy[1] - center.y, floor + clearance - low.z))
    bpy.context.view_layer.update()
    return floor
