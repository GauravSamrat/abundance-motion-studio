"""Episode 04 - full local 3D plate renderer (all 58 shots).

Builds one self-contained scene per shot from Ep04-local set builders, appends the
approved Ep04 character assets (art3d/characters/<preset>), poses/places the cast,
renders a text-free 1920x1080 RGB raw with Cycles CPU + Freestyle ink, and writes
a stage report. The original 2D plates (art/plates) and time_machine_ch1 are only
read and hash-checked; they are never modified.

Run inside Blender 4.2.18 LTS headless:
  blender -b --factory-startup --python-exit-code 1 -P art3d/blender/stage_ep04_plates.py -- --shots S03_01,S03_03
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EP04 = HERE.parents[1]
REPO = EP04.parents[1]
TM = REPO / "projects" / "time_machine_ch1"
CHAR_EP04 = EP04 / "art3d" / "characters"
PLATES_2D = EP04 / "art" / "plates"

for _p in (HERE, TM / "production" / "tools", TM / "integration", TM / "characters" / "generator"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import params  # noqa: E402
import tt_rig  # noqa: E402
import build_seated_previz as sp  # noqa: E402
import ep04_util  # noqa: E402
import ep04_props  # noqa: E402
import ep04_room  # noqa: E402
import ep04_sets  # noqa: E402
from ep04_shotlist import SHOTS, validate as validate_shotlist  # noqa: E402

GOLDEN = 0.0
BASE_POSE = None
GLASS_DELTA = None
CHAIRS = {}
PLACEMENTS = {}


def sha_tree(root: Path) -> dict:
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        out[p.relative_to(REPO).as_posix()] = h.hexdigest()
    return out


def add_deltas(pose, deltas):
    for bone, delta in (deltas or {}).items():
        bv = pose.get(bone, [0.0, 0.0, 0.0])
        pose[bone] = [bv[i] + delta[i] for i in range(3)]
    return pose


def default_seated_pose(cid, deltas=None):
    variant = sp.SEATED_VARIANTS[cid]
    pose = {b: list(v) for b, v in BASE_POSE.items()}
    for bone, d in GLASS_DELTA.items():
        pose[bone] = [pose.get(bone, [0.0, 0.0, 0.0])[i] + d[i] for i in range(3)]
    for bone, d in variant.get("pose_delta", {}).items():
        bv = pose.get(bone, [0.0, 0.0, 0.0])
        pose[bone] = [bv[i] + d[i] for i in range(3)]
    for bone, deg in variant.get("legs", {}).items():
        pose[bone] = [deg, 0.0, 0.0]
    return add_deltas(pose, deltas)


def attach_prop(obj, rig, bone, palm_world, offset_world=(0.0, 0.0, 0.0),
                grip_z=0.055, tilt_deg=(0.0, 0.0, 0.0)):
    origin = Vector(palm_world) + Vector(offset_world) - Vector((0.0, 0.0, grip_z))
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    obj.matrix_parent_inverse = Matrix.Identity(4)
    sp.update()
    obj.rotation_mode = "XYZ"
    obj.matrix_world = Matrix.Translation(origin) @ Euler([math.radians(a) for a in tilt_deg], "XYZ").to_matrix().to_4x4()
    sp.update()
    return origin


# ------------------------------------------------------------------ materials / overrides
def _override_mat(bgm, name, hexv):
    key = "wk_" + name.lower()
    bgm.CFG["palette"].setdefault(key, hexv)
    return ep04_util.km(bgm, key, "form")


def apply_look_overrides(bgm, cid, coll, spec):
    mode = spec.get("wrecked")
    if mode:
        if mode == "full":
            mapping = {
                "AMS_jacket": "#766d62", "AMS_lapel": "#6b6258", "AMS_waistcoat": "#5e564e",
                "AMS_cravat": "#6f3d47", "AMS_accent": "#6f3d47", "AMS_trousers": "#5c534a",
                "AMS_shirt": "#c9bfae", "AMS_hair": "#8d8880", "AMS_hair_hi": "#b3aea4",
                "AMS_lip": "#8e6a62", "AMS_highlight": "#d8cfc0",
            }
        else:  # coat still dusty, natural hair/skin
            mapping = {"AMS_jacket": "#7d7468", "AMS_lapel": "#6f665c", "AMS_waistcoat": "#655c53",
                       "AMS_cravat": "#70424a", "AMS_accent": "#70424a", "AMS_trousers": "#5f574e"}
    else:
        mapping = {}
    if not mapping:
        return
    cache = {}
    for o in coll.all_objects:
        if o.type != "MESH":
            continue
        for sl in o.material_slots:
            if sl.material is None:
                continue
            base = sl.material.name.split(".")[0]
            if base in mapping:
                if base not in cache:
                    cache[base] = _override_mat(bgm, base, mapping[base])
                sl.material = cache[base]


# ------------------------------------------------------------------ environment builders
def build_environment(bgm, env, shot):
    scene = bpy.context.scene
    kind = env["kind"]
    info = {"kind": kind}
    if kind == "room":
        bgm.CFG["visibility"]["side_tables"] = False
        bgm.build()
        for cid in ("chair_center_left", "chair_center_right"):
            ch = CHAIRS[cid]
            bgm.build_chair(cid, ch["location_m"][0], ch["location_m"][1], math.radians(ch["yaw_deg"]))
        if env.get("remove_curtain"):
            n = ep04_room.remove_left_curtain(bgm)
            info["curtain_children_removed"] = n
        if env.get("table", True):
            info["table"] = ep04_room.build_dinner_table(bgm)
        if env.get("entry"):
            od = 82.0 if env["entry"] == "open" else 0.0
            info["entry_door"] = ep04_room.build_doorway(bgm, "entry_door", -2.55, 0.92, 2.14,
                                                         hinge="left", open_deg=od, corridor="cold")
        if env.get("passage"):
            info["passage"] = ep04_room.build_doorway(bgm, "passage_door", -1.71, 0.62, 2.06,
                                                      hinge="left", open_deg=68.0, corridor="dark")
        if env.get("editor_side"):
            info["editor_side"] = ep04_room.build_side_table_ext(bgm, "editor_side_table", (-1.93, 2.42, 0.0),
                                                                 setting="plate_fork")
        if env.get("clock", True):
            ep04_room.build_mantel_clock(bgm)
        return info

    if kind == "lab":
        info.update(ep04_sets.build_lab(bgm, machine_pos=tuple(env.get("machine_pos", (1.45, 1.55, 0.0))),
                                        machine_scale=float(env.get("machine_scale", 6.8)),
                                        workbench=True, clock=bool(env.get("clock", True))))
        if env.get("housekeeper"):
            hk = ep04_props.build_housekeeper_streak(bgm, "housekeeper_streak", (-4.9, -2.6), (2.6, 0.35),
                                                     count=7, scale=1.0, z=0.02)
            info["housekeeper"] = hk
        ang = float(shot.get("lever_angle", 0.0))
        if abs(ang) > 1e-6:
            for piv in info["machine"].get("levers", []):
                piv.rotation_euler = (math.radians(ang), 0.0, 0.0)
        return info

    if kind in ("stream", "stream_sky"):
        variant = "sky" if kind == "stream_sky" else env.get("variant", "gold")
        info.update(ep04_sets.build_stream(bgm, variant=variant,
                                           machine_pos=tuple(env.get("machine_pos", (0.0, 1.2, 0.0))),
                                           S=float(env.get("machine_scale", 6.8)),
                                           with_machine=(variant != "sky")))
        return info

    if kind == "skyline":
        info.update(ep04_sets.build_skyline(bgm))
        return info

    if kind == "dial_panel":
        info.update(ep04_sets.build_dial_panel(bgm, mode=env.get("mode", "race")))
        return info

    if kind == "brand_bg":
        info.update(ep04_sets.build_brand_bg(bgm))
        return info

    if kind == "glass_closeup":
        info.update(ep04_sets.build_glass_closeup(bgm))
        return info

    if kind == "note_scene":
        info.update(ep04_sets.build_note_scene(bgm))
        return info

    if kind == "pocket_scene":
        info.update(ep04_sets.build_pocket_scene(bgm))
        return info

    if kind == "pulse_scene":
        info.update(ep04_sets.build_pulse_scene(bgm))
        return info

    if kind == "bench_insert":
        info.update(ep04_sets.build_bench_insert(bgm))
        return info

    if kind == "flower_rug":
        info.update(ep04_sets.build_flower_rug(bgm))
        return info

    if kind == "big_clock":
        info.update(ep04_sets.big_clock_scene(bgm))
        return info

    if kind == "ghost_wall":
        info.update(ep04_sets.build_ghost_wall(bgm))
        return info

    if kind == "end_card":
        info.update(ep04_sets.build_end_card(bgm))
        return info

    if kind == "lawn":
        info.update(ep04_sets.build_lawn(
            bgm, dusk=bool(env.get("dusk", False)), hail=float(env.get("hail", 0.0)),
            machine_pos=tuple(env.get("machine_pos", (-3.6, 1.0, 0.0))),
            S=float(env.get("machine_scale", 6.8)),
            with_machine=bool(env.get("with_machine", True)),
            with_sphinx=bool(env.get("with_sphinx", True)),
            bushes=bool(env.get("bushes", True)), close_bushes=bool(env.get("close_bushes", False))))
        return info

    if kind == "lawn_impact":
        info.update(ep04_sets.build_lawn(
            bgm, dusk=False, hail=0.0, machine_pos=tuple(env.get("machine_pos", (1.0, 1.0, 0.0))),
            S=float(env.get("machine_scale", 6.8)), with_machine=True, with_sphinx=False,
            bushes=True, close_bushes=False))
        root = info["machine"]["root"]
        root.rotation_euler = (math.radians(14.0), math.radians(64.0), math.radians(-16.0))
        sp.update()
        zs = []
        for ch in root.children_recursive:
            if ch.type == "MESH":
                zs += [v.z for v in sp.world_verts(ch)]
        if zs:
            root.location.z += 0.12 - min(zs)
        sp.update()
        return info

    if kind == "hail_hand":
        info.update(ep04_sets.build_lawn(bgm, dusk=False, hail=0.92, with_machine=False, with_sphinx=False,
                                         bushes=False, close_bushes=False, sky=True))
        hand = ep04_props.make_hand_prop(bgm, "insert_tt_hand", sleeve_hex="#6d655c", cuff_hex="#d5ccbb",
                                         skin_hex="#c99a7e", pose="flat", side="R", scale=2.3, sleeve_len=0.9)
        hand.location = (0.36, 0.34, 0.28)
        hand.rotation_euler = (math.radians(-12.0), math.radians(10.0), math.radians(108.0))
        ep04_props.cut_flowers_ground(bgm, "insert_petals", None, count=20, seed=23, xr=(-1.0, 1.0),
                                      yr=(-0.2, 1.4), z=0.02, scale_rng=(0.8, 1.25), petal_hex="#f6f1e4")
        info["hand"] = hand
        return info

    if kind == "eloi_lever":
        # Dedicated close-up set (no full machine): a single tall ivory lever grip against
        # a teal/violet twilight garden, a tiny luminous pale Eloi hand and a white flower.
        ep04_sets.register_palette(bgm)
        n = "eloi_lever"
        root = ep04_sets.G(bgm, n, (0, 0, 0))
        ep04_sets.linear_gradient_bg(bgm, n + "_sky", 160, 96, 4.6, "#d98f5a", "#12173a", axis="Z", z_center=1.05,
                                     mid_hex="#3e3a6b", mid_pos=0.42)
        # distant dark garden bushes (soft, no ink)
        bush_a = ep04_util.fm(bgm, "#16282a", "glow")
        bush_b = ep04_util.fm(bgm, "#213a36", "glow")
        for i, (bx, bz, br) in enumerate([(-0.62, 1.20, 0.36), (-0.20, 1.30, 0.42), (0.30, 1.24, 0.38),
                                          (0.74, 1.32, 0.46), (-0.98, 1.34, 0.42)]):
            o = ep04_sets.sphere(bgm, n + "_bush", (bx, 2.8, bz), br, bush_a if i % 2 else bush_b, root,
                                 seg=20, rings=9, squash=(1.25, 0.5, 0.80))
            ep04_util.mark_bg(o)
        for i, (sx, sz) in enumerate([(-0.24, 1.90), (0.12, 1.86), (0.31, 1.91), (-0.10, 1.93), (0.0, 1.84),
                                      (0.22, 1.95), (-0.31, 1.82)]):
            o = ep04_sets.sphere(bgm, n + "_star", (sx, 4.4, sz), 0.006 + 0.002 * (i % 3), ep04_util.fm(bgm, "#f6e6c8", "glow"),
                                 root, seg=6, rings=3)
            ep04_util.mark_bg(o)
        # lever: brass shaft, collar and a big ivory grip (vertical, centre-left)
        gx = 0.02
        brass = ep04_util.km(bgm, "brass", "form")
        brass_d = ep04_util.km(bgm, "brass_dark", "form")
        ivory = ep04_util.fm(bgm, "#f4ecd8", "glow")
        bgm.tube(n + "_shaft", [(gx, 0.0, 0.90), (gx, 0.0, 1.62)], 0.030, brass, root)
        bgm.tube(n + "_collar", [(gx, 0.0, 1.60), (gx, 0.0, 1.68)], 0.068, brass_d, root)
        bgm.tube(n + "_collar_rim", [(gx, 0.0, 1.675), (gx, 0.0, 1.70)], 0.074, brass, root)
        bgm.tube(n + "_grip", [(gx, 0.0, 1.69), (gx, 0.0, 1.955)], 0.058, ivory, root)
        ep04_sets.sphere(bgm, n + "_grip_cap", (gx, 0.0, 1.955), 0.058, ivory, root, seg=20, rings=10, squash=(1.0, 1.0, 0.72))
        bgm.tube(n + "_grip_band", [(gx, 0.0, 1.735), (gx, 0.0, 1.765)], 0.062, brass, root)
        # small white flower tucked at the top-left of the grip, bloom facing camera
        flower = ep04_props.make_white_flower_obj(bgm, "eloi_flower", scale=1.18, wilted=False)
        flower.location = (-0.085, -0.016, 1.760)
        flower.rotation_euler = (math.radians(78.0), math.radians(-6.0), math.radians(16.0))
        # dedicated grip pose: pale forearm enters from lower-right, fingers wrap the grip
        hand = ep04_props.make_eloi_hand(bgm, "eloi_hand", scale=0.94, pose="grip", dusk=True)
        d = Vector((-0.82, -0.38, 0.43)).normalized()           # finger direction: left / toward camera / up
        y_ax = d
        x_ax = (Vector((0.0, 0.0, 1.0)) - d * d.z).normalized()  # curl axis (vertical-ish)
        z_ax = x_ax.cross(y_ax).normalized()
        wrist = Vector((0.250, -0.230, 1.648))
        hand.matrix_world = Matrix(((x_ax.x, y_ax.x, z_ax.x, wrist.x),
                                    (x_ax.y, y_ax.y, z_ax.y, wrist.y),
                                    (x_ax.z, y_ax.z, z_ax.z, wrist.z),
                                    (0.0, 0.0, 0.0, 1.0)))
        # luminous pale Eloi skin / flower for the dusk close-up (match by material prefix)
        glow_map = [("eloi_skin", "#f1e7ff"), ("eloi_tunic", "#d8cdee"),
                    ("flower_white", "#ffffff"), ("flower_centre", "#ffd77a"), ("leaf_green", "#79b866")]
        for ob in (hand, flower):
            for sl in ob.material_slots:
                if sl.material is None:
                    continue
                nm = sl.material.name.split(".")[0]
                for key, hx in glow_map:
                    if nm.startswith(key):
                        sl.material = ep04_util.fm(bgm, hx, "glow")
                        break
        info["flower"] = flower
        info["hand"] = hand
        return info

    if kind == "eloi_silhouette":
        info.update(ep04_sets.build_lawn(bgm, dusk=True, hail=0.0, with_machine=False, with_sphinx=False,
                                         bushes=True, close_bushes=True))
        eloi = ep04_props.build_eloi_figure(bgm, "eloi_figure", (0.0, 2.05, 0.06), yaw_deg=0.0, scale=0.80,
                                            silhouette=True)
        info["eloi"] = eloi
        # foreground dark leaf shapes framing and partly overlapping the small figure
        leaf_m = ep04_util.fm(bgm, "#0f1d18", "glow")
        leaf_m2 = ep04_util.fm(bgm, "#1a2f24", "glow")
        specs = [(-0.60, 0.22, 0.46, 0.18, 0.22, leaf_m), (0.62, 0.26, 0.44, -0.22, 0.26, leaf_m2),
                 (-0.34, 0.18, 0.80, 0.72, 0.16, leaf_m2), (0.36, 0.18, 0.84, -0.78, 0.15, leaf_m),
                 (-0.56, 0.20, 0.10, 0.45, 0.17, leaf_m), (0.58, 0.20, 0.08, -0.40, 0.16, leaf_m2),
                 (-0.10, 0.15, 1.25, 1.02, 0.11, leaf_m), (0.14, 0.15, 1.28, -1.04, 0.10, leaf_m2),
                 (-0.22, 0.30, 0.22, 0.85, 0.14, leaf_m), (0.24, 0.30, 0.18, -0.72, 0.13, leaf_m2)]
        for i, (lx, ly, lz, ang, sz, mat) in enumerate(specs):
            out = [(-0.50, -0.10), (-0.28, 0.17), (0.0, 0.10), (0.26, 0.20), (0.50, 0.04),
                   (0.34, -0.12), (0.06, -0.20), (-0.30, -0.16)]
            out = [(x * sz * 2.2, z * sz * 2.2) for x, z in out]
            lf = bgm.prism(f"fg_leaf_{i}", out, ly, 0.04, mat, None)
            lf.location = (lx, ly, lz)
            lf.rotation_euler = (0.0, ang, 0.0)
        return info

    raise RuntimeError(f"unknown env kind: {kind}")


# ------------------------------------------------------------------ cast
def load_cast(bgm, scene, cast_specs):
    cast_meshes = []
    rigs = {}
    glasses = {}
    per_cast = {}
    for spec in cast_specs:
        cid = spec["id"]
        preset_name = sp.PRESET_DIR_NAME[cid]
        adir = CHAR_EP04 / preset_name
        bi = json.loads((adir / "build_info.json").read_text(encoding="utf-8"))
        preset = params.validate_preset(bi["preset"])
        blend = adir / f"{preset_name}.blend"
        if not blend.is_file():
            raise RuntimeError(f"missing Ep04 character blend: {blend}")
        coll, new_colls, _ = sp.append_character(blend)
        if coll.name not in {c.name for c in scene.collection.children}:
            scene.collection.children.link(coll)
        # tt_rig weights meshes by plain object name (Boots, Head, ...), so strip
        # Blender's .001 suffixes before rigging, then prefix with the cast id.
        import re as _re
        for o in list(coll.all_objects):
            plain = _re.sub(r"\.\d+$", "", o.name)
            if plain != o.name:
                o.name = plain
        rig, _info = tt_rig.rig_character(f"{cid}_Rig", preset, coll.name, top_z=bi["top_z_m"])
        sp.update()
        apply_look_overrides(bgm, cid, coll, spec)

        mode = spec.get("mode", "seated")
        if mode == "seated":
            chair_id = PLACEMENTS[cid]["chair_id"]
            chair = bpy.data.objects[chair_id]
            variant = sp.SEATED_VARIANTS[cid]
            pose = default_seated_pose(cid, spec.get("pose"))
            sp.apply_pose(rig, pose)
            shift = variant.get("seat_shift_local_m", (0.0, 0.0))
            yaw_offset = variant.get("root_yaw_offset_deg", 0.0)
            seat = chair.matrix_world @ Vector((shift[0], sp.HIP_LOCAL_Y + shift[1], 0.0))
            rig.location = (seat.x, seat.y, sp.START_ROOT_Z)
            rig.rotation_euler = (0.0, 0.0, chair.rotation_euler.z + math.radians(yaw_offset))
            scene.frame_set(1)
            sp.update()
            boots = next(o for o in coll.all_objects if o.type == "MESH" and "Boots" in o.name)
            boot_lo, _ = sp.z_bounds(sp.world_verts(boots))
            rig.location.z += sp.GROUND_Z - boot_lo
            sp.update()
            # default right/left hand glasses
            hold = variant["hold"]
            g_r = sp.make_glass_prop(bgm, f"{cid}__GlassPropR")
            g_l = sp.make_glass_prop(bgm, f"{cid}__GlassPropL")
            for hand_letter, g in (("R", g_r), ("L", g_l)):
                pb = rig.pose.bones["hand." + hand_letter]
                palm = sp.bone_point(rig, "hand." + hand_letter, along=0.42)
                off_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0)))
                if hand_letter == "L":
                    off_local.x = -off_local.x
                off_world = pb.matrix.to_3x3() @ off_local
                attach_prop(g, rig, "hand." + hand_letter, palm, off_world,
                            grip_z=hold.get("grip_z_m", sp.GLASS_STEM_GRIP_Z),
                            tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))
            glasses[cid] = (g_r, g_l)
            cast_meshes += [g_r, g_l]
        else:
            pose = add_deltas({}, spec.get("pose"))
            sp.apply_pose(rig, pose)
            rig.rotation_mode = "XYZ"
            yaw = math.radians(float(spec.get("yaw", 0.0)))
            tilt = spec.get("tilt") or [0.0, 0.0]
            rig.rotation_euler = (math.radians(float(tilt[0])), math.radians(float(tilt[1])), yaw)
            loc = spec.get("loc", (0.0, 0.0, 0.0))
            rig.location = (loc[0], loc[1], 0.0)
            sp.update()
            ground_z = float(spec.get("ground_z", 0.02))
            if abs(float(tilt[0])) > 1.0 or abs(float(tilt[1])) > 1.0:
                zs = []
                for o in coll.all_objects:
                    if o.type == "MESH":
                        zs += [v.z for v in sp.world_verts(o)]
                lo = min(zs)
            else:
                boots = next(o for o in coll.all_objects if o.type == "MESH" and "Boots" in o.name)
                lo, _ = sp.z_bounds(sp.world_verts(boots))
            rig.location.z += ground_z - lo
            sp.update()

        if spec.get("chin_cut"):
            head_p = sp.bone_point(rig, "head", along=0.86)
            cut = bgm.box(f"{cid}_ChinCut", (0.0, 0.0, 0.0), (0.042, 0.012, 0.013),
                          ep04_util.fm(bgm, "#7c211d", "form"))
            # place on the chin, just in front of the face (-Y world for a forward-facing head)
            p = head_p + Vector((0.012, -0.105, -0.03))
            attach_prop(cut, rig, "head", p, (0.0, 0.0, 0.0), grip_z=0.0, tilt_deg=(0.0, 18.0, 0.0))
            cast_meshes.append(cut)

        for o in coll.all_objects:
            if o.type == "MESH":
                cast_meshes.append(o)
        # free the plain names for the next appended character
        for o in list(coll.all_objects):
            if not o.name.startswith(cid + "__"):
                o.name = f"{cid}__{o.name}"
        if not rig.name.startswith(cid + "__"):
            rig.name = f"{cid}__{rig.name}"
        per_cast[cid] = {"coll": coll, "rig": rig, "spec": spec, "preset": preset_name, "bi": bi}
        rigs[cid] = rig
        sp.update()
        print(f"EP04_CAST {cid} mode={mode} head={[round(v, 3) for v in sp.bone_point(rig, 'head', along=0.55)]}", flush=True)
    return cast_meshes, per_cast


def setup_shot_props(bgm, shot, per_cast, cast_meshes, glasses):
    spec = shot.get("props") or {}
    glass_hand = shot.get("glass_hand") or {}
    glass_hidden = set(shot.get("glass_hidden") or [])
    prop_objs = []
    for cid, entry in per_cast.items():
        rig = entry["rig"]
        items = spec.get(cid) or []
        if isinstance(items, dict):
            items = [items]
        for item in items:
            kind = item["kind"]
            hand = item.get("hand", "R")
            if kind == "spoon":
                obj = ep04_props.make_spoon_obj(bgm, f"{cid}__SpoonProp")
            elif kind == "fork":
                obj = ep04_props.make_fork_obj(bgm, f"{cid}__ForkProp")
            elif kind == "glass":
                obj = sp.make_glass_prop(bgm, f"{cid}__GlassHandProp")
            else:
                raise RuntimeError(f"unknown prop kind {kind}")
            palm = sp.bone_point(rig, "hand." + hand, along=0.42)
            attach_prop(obj, rig, "hand." + hand, palm, item.get("offset", (0.0, 0.0, 0.0)),
                        grip_z=float(item.get("grip_z", 0.055)),
                        tilt_deg=tuple(item.get("tilt_deg", (0.0, 0.0, 0.0))))
            prop_objs.append(obj)
            cast_meshes.append(obj)
            entry.setdefault("props", []).append(obj)
    # hide/show default seated glasses
    for cid, (g_r, g_l) in glasses.items():
        hand = glass_hand.get(cid, "R")
        has_own = bool(spec.get(cid))
        hide_r = (hand == "L") or has_own or (cid in glass_hidden)
        g_r.hide_render = hide_r
        g_r.hide_viewport = hide_r
        hide_l = hand != "L"
        g_l.hide_render = hide_l
        g_l.hide_viewport = hide_l
        if hand == "L":
            # already attached to the left hand at build time
            pass
    return prop_objs


# ------------------------------------------------------------------ ink
def finalize_ink(scene, bgm, cast_meshes, width):
    bgm.setup_outlines()
    cast_names = {o.name for o in cast_meshes}
    set_coll = bpy.data.collections.new("EP04_SET_INK")
    cast_coll = bpy.data.collections.new("EP04_CAST_INK")
    scene.collection.children.link(set_coll)
    scene.collection.children.link(cast_coll)
    for o in list(scene.objects):
        if o.type != "MESH" or o.get("ep04_noink"):
            continue
        if o.name in cast_names:
            cast_coll.objects.link(o)
        else:
            set_coll.objects.link(o)
    fs = scene.view_layers[0].freestyle_settings
    ls0 = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("AMS Set Ink")
    ls0.name = "AMS Set Ink"
    ls0.collection = set_coll
    ls0.select_by_collection = True
    ls0.collection_negation = "INCLUSIVE"
    ls1 = fs.linesets.new("AMS Cast Ink")
    ls1.select_by_collection = True
    ls1.collection = cast_coll
    ls1.collection_negation = "INCLUSIVE"
    for attr in ("select_silhouette", "select_border", "select_crease", "select_contour", "select_external_contour"):
        setattr(ls1, attr, True)
    for attr in ("select_suggestive_contour", "select_ridge_valley", "select_material_boundary", "select_edge_mark"):
        setattr(ls1, attr, False)
    ls1.linestyle = bpy.data.linestyles.new("AMS Cast Ink Line")
    ls1.linestyle.color = bgm.linear("#1c1420")
    ls1.linestyle.thickness = max(0.8, 1.9 * width / 720.0)
    ls1.linestyle.caps = "ROUND"


# ------------------------------------------------------------------ main per shot
def render_shot(sid, shot, args, bgm, raw_dir):
    scene = bpy.context.scene
    env_info = build_environment(bgm, shot["env"], shot)
    # the room builder recreates scene objects, so fetch the camera after the set exists
    cam = bpy.data.objects.get("MainCam")
    if cam is None:
        bgm.setup_camera()
        cam = bpy.data.objects["MainCam"]
    scene.camera = cam
    cam.data.animation_data_clear()
    cam.animation_data_clear()

    cast_meshes, per_cast = load_cast(bgm, scene, shot["cast"])
    glasses = {}
    for cid, e in per_cast.items():
        g_r = bpy.data.objects.get(f"{cid}__GlassPropR")
        g_l = bpy.data.objects.get(f"{cid}__GlassPropL")
        if g_r is not None:
            glasses[cid] = (g_r, g_l)
    prop_objs = setup_shot_props(bgm, shot, per_cast, cast_meshes, glasses)
    # characters not listed? none are loaded; make sure every cast mesh is visible
    for o in cast_meshes:
        if not o.get("keep_hidden"):
            o.hide_render = False
            o.hide_viewport = False

    finalize_ink(scene, bgm, cast_meshes, args.width)

    c = shot["camera"]
    pos, target = Vector(c["pos"]), Vector(c["target"])
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    cam.data.shift_x = 0.0
    cam.data.shift_y = 0.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 200.0
    sp.look_at(cam, pos, target)
    if c.get("roll"):
        cam.rotation_euler.rotate_axis("Z", math.radians(float(c["roll"])))
    cam.data.lens = float(c["lens"])

    bgm.setup_render("preview", str(raw_dir / "_preview.png"))
    scene.render.resolution_x = args.width
    scene.render.resolution_y = args.height
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.adaptive_min_samples = min(8, args.samples)
    scene.cycles.device = "CPU"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_freestyle = True
    scene.view_layers[0].use_freestyle = True

    measurements = {}
    for cid, e in per_cast.items():
        rig = e["rig"]
        measurements[cid] = {
            "head_world_m": [round(v, 3) for v in sp.bone_point(rig, "head", along=0.55)],
            "palm_R_world_m": [round(v, 3) for v in sp.bone_point(rig, "hand.R", along=0.42)],
            "palm_L_world_m": [round(v, 3) for v in sp.bone_point(rig, "hand.L", along=0.42)],
        }
        print(f"EP04_POSE {sid} {cid} head={measurements[cid]['head_world_m']} palmR={measurements[cid]['palm_R_world_m']} "
              f"palmL={measurements[cid]['palm_L_world_m']}", flush=True)

    rec = {
        "shot_id": sid,
        "file": sid + ".png",
        "env": shot["env"],
        "cast": [s["id"] for s in shot["cast"]],
        "props": shot.get("props") or {},
        "glass_hand": shot.get("glass_hand") or {},
        "glass_hidden": shot.get("glass_hidden") or [],
        "camera": {"pos": [round(v, 3) for v in pos], "target": [round(v, 3) for v in target],
                   "lens_mm": round(float(c["lens"]), 2), "roll_deg": float(c.get("roll", 0.0)),
                   "sensor_fit": "HORIZONTAL", "sensor_width_mm": 36.0},
        "measurements": measurements,
        "note": shot.get("note", ""),
        "object_count": len(scene.objects),
        "mesh_count": sum(1 for o in scene.objects if o.type == "MESH"),
    }
    if not args.probe:
        path = raw_dir / (sid + ".png")
        tmp = raw_dir / (sid + ".__rendering.png")
        if tmp.exists():
            tmp.unlink()
        scene.render.filepath = str(tmp)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t
        if not tmp.is_file():
            raise RuntimeError(f"render produced no file: {tmp}")
        os.replace(tmp, path)
        try:
            rec["raw_file"] = str(path.relative_to(REPO)).replace("\\", "/")
        except ValueError:
            rec["raw_file"] = str(path).replace("\\", "/")
        rec["render_seconds"] = round(dt, 2)
        rec["raw_bytes"] = path.stat().st_size
        print(f"EP04_RENDER {sid} {dt:.1f}s bytes={path.stat().st_size}", flush=True)
    else:
        print(f"EP04_PROBE {sid} objects={rec['object_count']} meshes={rec['mesh_count']}", flush=True)
    return rec


def reset_scene(bgm):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if hasattr(bgm, "MATS"):
        bgm.MATS.clear()
    bgm.CFG.update(bgm.load_config(sp.BG_DIR / "scene_config.json"))
    bgm.CFG["visibility"]["side_tables"] = False
    scene = bpy.context.scene
    scene.name = "Ep04_FullPlates"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30
    return scene


def main():
    global BASE_POSE, GLASS_DELTA
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default="", help="comma list; default all 58")
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--raw-out", default=str(EP04 / "art3d" / "tests" / "full" / "raw"))
    ap.add_argument("--report", default=str(EP04 / "art3d" / "tests" / "full" / "stage_report.json"))
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--batch", default="full")
    args = ap.parse_args(argv)

    t0 = time.time()
    args.width, args.height = (int(x) for x in args.res.lower().split("x"))
    raw_dir = Path(args.raw_out).resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path(args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    ids_all = validate_shotlist()
    shot_ids = [s.strip().upper() for s in args.shots.split(",") if s.strip()] if args.shots.strip() else ids_all
    for sid in shot_ids:
        if sid not in SHOTS:
            raise SystemExit(f"unknown shot id: {sid}")

    tm_before = sha_tree(TM)
    plates_before = sha_tree(PLATES_2D)

    global CHAIRS, PLACEMENTS
    place = json.loads((TM / "production" / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((TM / "production" / "animation_cues.json").read_text(encoding="utf-8"))
    profiles = cues["pose_profiles"]
    BASE_POSE = {b: list(v) for b, v in profiles["seated_base"].items() if isinstance(v, list)}
    GLASS_DELTA = profiles["seated_glass_R"]["delta_from_seated_base"]
    CHAIRS = {c["id"]: c for c in place["chairs"]}
    PLACEMENTS = {p["cast_id"]: p for p in place["placements"]}

    bgm = sp.load_background_module()
    ep04_util.register_palette(bgm)

    records = []
    for sid in shot_ids:
        shot = SHOTS[sid]
        if args.skip_existing and not args.probe and (raw_dir / (sid + ".png")).is_file():
            print(f"EP04_SKIP {sid} existing raw", flush=True)
            continue
        scene = reset_scene(bgm)
        t = time.time()
        rec = render_shot(sid, shot, args, bgm, raw_dir)
        rec["wall_seconds"] = round(time.time() - t, 2)
        records.append(rec)

    tm_after = sha_tree(TM)
    plates_after = sha_tree(PLATES_2D)
    report = {
        "schema": 1,
        "step": "Ep04 full 58-shot local 3D plates",
        "batch": args.batch,
        "status": "probe" if args.probe else "rendered_for_review",
        "blender": bpy.app.version_string,
        "character_assets_source": "projects/abundance_future_ep04/art3d/characters (approved Step 2 assets)",
        "render": {"engine": "CYCLES", "device": "CPU", "resolution": [args.width, args.height],
                   "samples": args.samples, "use_freestyle": True, "view_transform": "Standard"},
        "shot_ids": shot_ids,
        "shots": records,
        "input_hashes": {
            "time_machine_ch1_files": len(tm_before),
            "time_machine_ch1_unchanged": tm_before == tm_after,
            "ep04_art_plates_files": len(plates_before),
            "ep04_art_plates_unchanged": plates_before == plates_after,
        },
        "wall_seconds": round(time.time() - t0, 2),
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("EP04_FULL_DONE " + json.dumps({"shots": len(records), "status": report["status"],
                                          "plates_unchanged": report["input_hashes"]["ep04_art_plates_unchanged"],
                                          "tm_unchanged": report["input_hashes"]["time_machine_ch1_unchanged"],
                                          "wall_s": report["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
