"""Reusable procedural armature + skinning for AMS generated humans.

The AMS character generator (projects/time_machine_ch1/characters/generator)
produces 20-25 separate mesh parts parented to an empty `CharacterRoot`, with
shape keys but NO skeleton.  This module adds a compact, game-style FK humanoid
rig (21 bones) and computes deterministic vertex weights from the generator's
own body metrics, so any preset built by that generator can be rigged the same
way without touching the generator or the saved character assets.

Usage (inside Blender):
    import tt_rig
    rig, info = tt_rig.rig_character(preset, collection_name="CHARACTER")
    # rig is the armature object already linked into the collection;
    # info holds rest-pose joint metrics used by tt_motion.

Bone list (L = -X side, R = +X side, matching the generator's own part suffixes
Ear_L / Ear_R; the character faces -Y, so his anatomical right is at -X):
    root, hips, spine, chest, neck, head,
    shoulder.L, upper_arm.L, forearm.L, hand.L,
    shoulder.R, upper_arm.R, forearm.R, hand.R,
    thigh.L, shin.L, foot.L, thigh.R, shin.R, foot.R
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
CHAR_ROOT = HERE.parent / "characters"
GEN_DIR = CHAR_ROOT / "generator"
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from model_body import (  # noqa: E402
    ARM_V, LEG_U, arm_centerline, body_metrics, leg_centerline,
)

SIDES = ((-1, "L"), (1, "R"))

# part -> rigid bone (head follows the head bone entirely)
HEAD_PARTS = {
    "Head", "Nose", "Nostrils", "Mouth", "Hair", "FacialHair", "AgeLines",
    "Eye_L", "Eye_R", "Lash_L", "Lash_R", "Brow_L", "Brow_R", "Ear_L", "Ear_R",
    "Spectacles", "FlatCap",
}
TORSO_PARTS = {"Coat", "Neckwear", "PocketWatch", "CravatPin"}
ARM_PARTS = {"Sleeves", "Cuffs"}
LEG_PARTS = {"Trousers"}
BOOT_PARTS = {"Boots"}


def _clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def _smooth(a, b, x):
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = _clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def _at(param, stations, pts):
    """Interpolate a chain point at a fractional station value."""
    if param <= stations[0]:
        return Vector(pts[0])
    for i in range(len(stations) - 1):
        if stations[i] <= param <= stations[i + 1]:
            t = (param - stations[i]) / (stations[i + 1] - stations[i])
            return Vector(pts[i]).lerp(Vector(pts[i + 1]), t)
    return Vector(pts[-1])


def _polyline_param(p, pts, stations):
    """Closest-point parameter of p on a polyline whose stations are given."""
    best_d, best_s = 1e18, stations[0]
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        ab = b - a
        t = _clamp((p - a).dot(ab) / max(ab.length_squared, 1e-12))
        q = a + ab * t
        d = (p - q).length_squared
        if d < best_d:
            best_d, best_s = d, stations[i] + t * (stations[i + 1] - stations[i])
    return best_s


def _mesh_islands(mesh):
    """Connected components of a mesh, as lists of vertex indices."""
    parent = list(range(len(mesh.vertices)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in mesh.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[b] = a
    groups = {}
    for i in range(len(mesh.vertices)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _bone_layout(preset, top_z=None):
    """Rest-pose joint positions for every bone, in character-local metres."""
    m = body_metrics(preset)
    s = m["s"]
    hip_z, shoulder_z = m["hip_z"], m["shoulder_z"]
    torso_bottom, torso_top = m["torso_bottom_z"], m["torso_top_z"]
    head_c = m["head_center_z"]
    ff = m["foot_f"]

    spine_base_z = hip_z + 0.13 * s
    chest_base_z = torso_bottom + 0.62 * (torso_top - torso_bottom)
    chest_top_z = shoulder_z + 0.005 * s
    neck_top_z = head_c - 0.085 * s
    top = top_z if top_z else m["height_m"]
    arms = {side: arm_centerline(m, side) for side, _ in SIDES}
    legs = {side: leg_centerline(m, side) for side, _ in SIDES}

    bones = {}

    def add(name, head, tail, parent=None, connect=False, deform=True, roll=True):
        bones[name] = {
            "head": Vector(head), "tail": Vector(tail), "parent": parent,
            "connect": connect, "deform": deform, "roll": roll,
        }

    add("root", (0, 0, 0), (0, 0.25, 0), None, False, False, roll=False)
    add("hips", (0, 0.004 * s, hip_z), (0, 0.004 * s, spine_base_z), "root")
    add("spine", (0, 0.004 * s, spine_base_z), (0, 0.003 * s, chest_base_z), "hips", True)
    add("chest", (0, 0.003 * s, chest_base_z), (0, 0.005 * s, chest_top_z), "spine", True)
    add("neck", (0, 0.005 * s, chest_top_z), (0, 0.004 * s, neck_top_z), "chest", True)
    add("head", (0, 0.004 * s, neck_top_z), (0, -0.004 * s, top), "neck", True)

    joints = {"arms": {}, "legs": {}}
    for side, sfx in SIDES:
        arm = arms[side]
        apts = arm["points"]
        shoulder = Vector(apts[0])
        elbow = _at(0.50, ARM_V, apts)
        wrist = Vector(apts[-1])
        adir = (wrist - Vector(apts[-2])).normalized()
        hand_tip = wrist + adir * 0.145 * s
        add(f"shoulder.{sfx}", (side * 0.035, 0.006 * s, chest_top_z), shoulder, "chest")
        add(f"upper_arm.{sfx}", shoulder, elbow, f"shoulder.{sfx}", True)
        add(f"forearm.{sfx}", elbow, wrist, f"upper_arm.{sfx}", True)
        add(f"hand.{sfx}", wrist, hand_tip, f"forearm.{sfx}", True)

        leg = legs[side]
        lpts = leg["points"]
        hip_j = Vector(lpts[0])
        knee = _at(0.50, LEG_U, lpts)
        ankle = Vector(lpts[-1])
        toe = Vector((side * (leg["ankle_x"] + 0.004 * s), -0.176 * ff * s, 0.030 * s))
        add(f"thigh.{sfx}", hip_j, knee, "hips")
        add(f"shin.{sfx}", knee, ankle, f"thigh.{sfx}", True)
        add(f"foot.{sfx}", ankle, toe, f"shin.{sfx}", True)

        joints["arms"][side] = {"shoulder": shoulder, "elbow": elbow, "wrist": wrist, "points": apts}
        joints["legs"][side] = {"hip": hip_j, "knee": knee, "ankle": ankle, "toe": toe, "points": lpts}
    return bones, m, joints


def _create_armature(name, bones, collection):
    arm_data = bpy.data.armatures.new(name + "_Armature")
    rig = bpy.data.objects.new(name, arm_data)
    collection.objects.link(rig)
    rig.show_in_front = True
    arm_data.display_type = "OCTAHEDRAL"

    prev_active = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = arm_data.edit_bones
    for bname, spec in bones.items():
        eb = ebs.new(bname)
        eb.head, eb.tail = spec["head"], spec["tail"]
        eb.use_deform = spec["deform"]
        if spec["roll"]:
            # Align so local X = world +X for every limb/spine bone: local Z = X x Y.
            d = (eb.tail - eb.head).normalized()
            z_axis = Vector((1.0, 0.0, 0.0)).cross(d)
            if z_axis.length > 1e-6:
                eb.align_roll(z_axis)
    for bname, spec in bones.items():
        if spec["parent"]:
            ebs[bname].parent = ebs[spec["parent"]]
            ebs[bname].use_connect = spec["connect"]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = prev_active
    return rig


def _weight_functions(preset, bones, top_z):
    """Return a dict part_name -> callable(Vector) -> {bone: weight}."""
    m = body_metrics(preset)
    s = m["s"]
    hip_z, shoulder_z = m["hip_z"], m["shoulder_z"]
    torso_bottom, torso_top = m["torso_bottom_z"], m["torso_top_z"]
    arm_f, leg_f = m["arm_f"], m["leg_f"]
    waist_z = hip_z + 0.13 * s
    chest_z = torso_bottom + 0.62 * (torso_top - torso_bottom)
    neck_top_z = bones["neck"]["tail"].z
    hem_z = hip_z - 0.23 * s
    arms = {side: arm_centerline(m, side) for side, _ in SIDES}
    legs = {side: leg_centerline(m, side) for side, _ in SIDES}
    ankle_z = m["ankle_z"]
    wrist_z = arms[1]["wrist"][2]

    def torso_w(p):
        z = p.z
        a = _smooth(waist_z - 0.085 * s, waist_z + 0.085 * s, z)
        b = _smooth(chest_z - 0.10 * s, chest_z + 0.10 * s, z)
        return {"hips": 1 - a, "spine": a * (1 - b), "chest": a * b}

    def neck_w(p):
        z = p.z
        a = _smooth(torso_top - 0.035 * s, torso_top + 0.045 * s, z)
        b = _smooth(neck_top_z - 0.075 * s, neck_top_z, z)
        return {"chest": 1 - a, "neck": a * (1 - b), "head": a * b}

    def arm_w(side, include_hand):
        sfx = "L" if side < 0 else "R"
        pts = arms[side]["points"]

        def fn(p):
            v = _polyline_param(p, pts, ARM_V)
            w_fore0 = _smooth(0.42, 0.58, v)
            w_hand0 = _smooth(0.955, 1.03, v) if include_hand else 0.0
            w_clav = 0.25 * (1 - _smooth(0.0, 0.16, v))
            share = 1 - w_clav
            out = {
                f"shoulder.{sfx}": w_clav,
                f"upper_arm.{sfx}": share * (1 - w_fore0),
                f"forearm.{sfx}": share * w_fore0 * (1 - w_hand0),
                f"hand.{sfx}": share * w_fore0 * w_hand0,
            }
            return {k: val for k, val in out.items() if val > 1e-4}

        return fn

    def leg_w(side, foot_blend=True, hip_blend=True):
        sfx = "L" if side < 0 else "R"
        pts = legs[side]["points"]

        def fn(p):
            u = _polyline_param(p, pts, LEG_U)
            w_shin = _smooth(0.415, 0.585, u)
            w_foot = _smooth(0.94, 1.02, u) if foot_blend else 0.0
            w_hips = 0.35 * _smooth(hip_z - 0.05 * s, hip_z + 0.06 * s, p.z) if hip_blend else 0.0
            rest = 1 - w_hips
            return {
                "hips": w_hips,
                f"thigh.{sfx}": rest * (1 - w_shin),
                f"shin.{sfx}": rest * w_shin * (1 - w_foot),
                f"foot.{sfx}": rest * w_shin * w_foot,
            }

        return fn

    def coat_w(p):
        base = torso_w(p)
        if p.z >= hip_z:
            return base
        t = _clamp((hip_z - p.z) / max(hip_z - hem_z, 1e-4))
        f_leg = 0.60 * _smooth(0.0, 0.85, t)
        share_r = _smooth(-0.09, 0.09, p.x)  # +X is side R
        out = {k: v * (1 - f_leg) for k, v in base.items()}
        out["thigh.L"] = f_leg * (1 - share_r)
        out["thigh.R"] = f_leg * share_r
        return {k: v for k, v in out.items() if v > 1e-4}

    def body_w(mesh):
        # classify each connected island of the one-piece Body mesh
        islands = _mesh_islands(mesh)
        vert_fn = {}
        for isl in islands:
            cos = [mesh.vertices[i].co for i in isl]
            zmin = min(c.z for c in cos)
            zmax = max(c.z for c in cos)
            cx = sum(c.x for c in cos) / len(cos)
            span = zmax - zmin
            if abs(cx) < 0.06 and span > 0.35:
                kind = ("torso", None)  # full torso, hips -> shoulders
            elif abs(cx) < 0.07 and span < 0.25 and zmin > torso_top - 0.08 * s:
                kind = ("neck", None)
            elif abs(cx) > 0.12 and zmax < wrist_z + 0.05:
                kind = ("hand", 1 if cx > 0 else -1)
            elif abs(cx) > 0.12 and zmax > torso_bottom:
                kind = ("arm", 1 if cx > 0 else -1)
            elif zmax < 0.20:
                kind = ("foot", 1 if cx > 0 else -1)
            else:
                kind = ("leg", 1 if cx > 0 else -1)
            for i in isl:
                vert_fn[i] = kind

        def fn(p, idx):
            kind, side = vert_fn[idx]
            if kind == "torso":
                return torso_w(p)
            if kind == "neck":
                return neck_w(p)
            if kind == "hand":
                return {f"hand.{'L' if side < 0 else 'R'}": 1.0}
            if kind == "foot":
                return {f"foot.{'L' if side < 0 else 'R'}": 1.0}
            if kind == "arm":
                return arm_w(side, True)(p)
            return leg_w(side, True, False)(p)

        fn.mesh_level = True
        return fn

    def coatfn(p):
        return coat_w(p)

    def torso_part(p):
        out = torso_w(p)
        return {k: v for k, v in out.items() if v > 1e-4}

    w = {
        "Body": body_w,
        "Coat": coatfn,
        "Neckwear": torso_part,
        "PocketWatch": torso_part,
        "CravatPin": torso_part,
    }
    for pname in HEAD_PARTS:
        w[pname] = (lambda p: {"head": 1.0})

    def arms_all(mesh):
        islands = _mesh_islands(mesh)
        side_of = {}
        for isl in islands:
            cx = sum(mesh.vertices[i].co.x for i in isl) / len(isl)
            side = 1 if cx > 0 else -1
            for i in isl:
                side_of[i] = side

        def fn(p, idx):
            side = side_of[idx]
            f = arm_w(side, True)(p)
            return {k: v for k, v in f.items() if v > 1e-4}

        fn.mesh_level = True
        return fn

    for pname in ARM_PARTS:
        w[pname] = arms_all

    def legs_all(mesh):
        islands = _mesh_islands(mesh)
        side_of = {}
        for isl in islands:
            cx = sum(mesh.vertices[i].co.x for i in isl) / len(isl)
            side = 1 if cx > 0 else -1
            for i in isl:
                side_of[i] = side

        def fn(p, idx):
            side = side_of[idx]
            f = leg_w(side, False, True)(p)
            return {k: v for k, v in f.items() if v > 1e-4}

        fn.mesh_level = True
        return fn

    for pname in LEG_PARTS:
        w[pname] = legs_all

    def boots_all(mesh):
        islands = _mesh_islands(mesh)
        vert_kind = {}
        for isl in islands:
            cos = [mesh.vertices[i].co for i in isl]
            zmin = min(c.z for c in cos)
            zmax = max(c.z for c in cos)
            cy = sum(c.y for c in cos) / len(cos)
            cx = sum(c.x for c in cos) / len(cos)
            side = 1 if cx > 0 else -1
            if zmax - zmin < 0.045:
                kind = "foot"          # sole slab
            elif cy < -0.03:
                kind = "foot"          # shoe body
            else:
                kind = "shaft"         # ankle/lower-calf shaft
            for i in isl:
                vert_kind[i] = (kind, side)

        def fn(p, idx):
            kind, side = vert_kind[idx]
            sfx = "L" if side < 0 else "R"
            if kind == "foot":
                return {f"foot.{sfx}": 1.0}
            w_shin = _smooth(ankle_z - 0.010 * s, ankle_z + 0.065 * s, p.z)
            return {f"shin.{sfx}": w_shin, f"foot.{sfx}": 1 - w_shin}

        fn.mesh_level = True
        return fn

    body_w.mesh_level = True
    arms_all.mesh_level = True
    legs_all.mesh_level = True
    boots_all.mesh_level = True
    w["Boots"] = boots_all
    return w, m


def rig_character(rig_name, preset, collection_name="CHARACTER", top_z=None):
    """Build the armature, skin every mesh in `collection_name`, return (rig, info)."""
    coll = bpy.data.collections.get(collection_name)
    if coll is None:
        raise RuntimeError(f"collection {collection_name!r} not found")
    meshes = [o for o in coll.all_objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no character meshes found")
    if top_z is None:
        top_z = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)

    bones, m, joints = _bone_layout(preset, top_z)
    rig = _create_armature(rig_name, bones, coll)

    weight_fns, m2 = _weight_functions(preset, bones, top_z)
    used_bones = set()
    for obj in meshes:
        part = obj.name
        if part not in weight_fns:
            # unknown accessory: follow the head if it is high up, else the torso
            zc = sum(v.co.z for v in obj.data.vertices) / max(1, len(obj.data.vertices))
            weight_fns[part] = (lambda p: {"head": 1.0}) if zc > m2["shoulder_z"] else (
                lambda p: {"chest": 1.0})
        fn = weight_fns[part]
        if getattr(fn, "mesh_level", False):
            fn = fn(obj.data)
        groups = {}
        per_vert = []
        # per-vertex functions take (co, index); per-point functions take (co)
        takes_index = fn.__code__.co_argcount >= 2
        for i, v in enumerate(obj.data.vertices):
            w = fn(v.co, i) if takes_index else fn(v.co)
            tot = sum(w.values())
            if tot <= 1e-6:
                w, tot = {"hips": 1.0}, 1.0
            per_vert.append({k: val / tot for k, val in w.items() if val / tot > 1e-4})
            for k in per_vert[-1]:
                if k not in groups:
                    groups[k] = obj.vertex_groups.new(name=k)
                used_bones.add(k)
        for i, w in enumerate(per_vert):
            for k, val in w.items():
                groups[k].add([i], val, "REPLACE")
        mod = obj.modifiers.new("AMS_Armature", "ARMATURE")
        mod.object = rig
        mod.use_vertex_groups = True
        obj.parent = rig
        obj.matrix_parent_inverse.identity()
        obj.matrix_world.identity()

    # the generator's root empty is replaced by the armature object
    root_empty = bpy.data.objects.get("CharacterRoot")
    if root_empty is not None:
        bpy.data.objects.remove(root_empty, do_unlink=True)

    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"

    info = {
        "metrics": m,
        "joints": joints,
        "top_z": top_z,
        "bones": {k: {"head": tuple(v["head"]), "tail": tuple(v["tail"]),
                      "parent": v["parent"]} for k, v in bones.items()},
        "rest": {
            "hip_z": bones["thigh.L"]["head"].z,
            "knee_z": bones["shin.L"]["head"].z,
            "ankle_z": bones["foot.L"]["head"].z,
            "thigh_dz": bones["thigh.L"]["head"].z - bones["shin.L"]["head"].z,
            "shin_dz": bones["shin.L"]["head"].z - bones["foot.L"]["head"].z,
            "shoulder_z": bones["upper_arm.L"]["head"].z,
            "elbow_z": bones["forearm.L"]["head"].z,
            "wrist_z": bones["hand.L"]["head"].z,
            "upper_arm_dz": bones["upper_arm.L"]["head"].z - bones["forearm.L"]["head"].z,
            "forearm_dz": bones["forearm.L"]["head"].z - bones["hand.L"]["head"].z,
        },
        "used_bones": sorted(used_bones),
        "deform_bones": sorted(k for k, v in bones.items() if v["deform"]),
        "mesh_count": len(meshes),
    }
    return rig, info
