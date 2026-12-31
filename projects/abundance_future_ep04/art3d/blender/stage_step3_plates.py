"""Episode 04 - Step 3: local 16:9 3D shot plates (batch renderer).

Uses the approved Ep04 character assets (art3d/characters/<preset>/) built with the
local compatibility fork art3d/generator_ep04, staged in the read-only time_machine_ch1
drawing room. projects/time_machine_ch1 and the original 2D plates (art/plates) are
only read and hash-checked; they are never modified.

New 3D plates are written by grade_step3.py to art/plates_3d/<shot_id>.png.
This script writes only RGB raws + a stage report under --raw-out / --report.

Run inside Blender 4.2.18 LTS headless (CPU):
  blender -b --factory-startup --python-exit-code 1 -P art3d/blender/stage_step3_plates.py -- --shots S03_01,S03_03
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

for _p in (TM / "production" / "tools", TM / "integration", TM / "characters" / "generator"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import params  # noqa: E402
import tt_rig  # noqa: E402
import build_seated_previz as sp  # noqa: E402

BATCHES = {
    "1": ["S03_01", "S03_03", "S03_04", "S03_06", "S03_07"],
}

# Ep04 shot definitions. pose = per-cast bone deltas in degrees added on top of the
# calibrated seated idle variant from time_machine_ch1 animation_cues.json.
SHOTS = {
    "S03_01": {
        "title": "Wide establishing - five guests, mantel fire, host's chair empty (front right)",
        "cast": ["filby", "psychologist", "narrator", "editor", "medical_man"],
        "camera": {"pos": [0.0, -3.45, 1.55], "target": [0.0, 2.25, 0.94], "lens": 26.5},
    },
    "S03_03": {
        "title": "Medium two-shot - Filby (spoon lifted in right hand) and Psychologist",
        "cast": ["filby", "psychologist"],
        "props": {"filby": "spoon"},
        "pose": {
            "filby": {
                "neck": [0.0, -2.0, 0.0], "head": [1.0, -8.0, 0.0],
                "upper_arm.R": [-2.0, 0.0, 1.0],
            },
        },
        "camera": {"pos": [-0.35, -1.45, 1.55], "target": [-0.82, 1.45, 1.30], "lens": 42.0},
    },
    "S03_04": {
        "title": "Over-the-shoulder from Filby to Editor - sceptical Editor, fork laid down",
        "cast": ["filby", "editor"],
        "pose": {
            "filby": {"spine": [2.0, 0.0, 0.0], "head": [2.0, -8.0, 0.0]},
            "editor": {"spine": [2.0, 0.0, 0.0], "head": [1.0, -4.0, 0.0]},
        },
        "camera": {"pos": [-1.00, 0.05, 1.58], "target": [-1.08, 2.42, 1.27], "lens": 42.0},
    },
    "S03_06": {
        "title": "Reverse medium - Filby raises a glass to the host's empty chair",
        "cast": ["filby"],
        "glass_hand": {"filby": "L"},
        "pose": {
            "filby": {
                "upper_arm.L": [-48.0, 0.0, -10.0],
                "forearm.L": [6.0, 0.0, 0.0],
                "hand.L": [-4.0, 0.0, 0.0],
                "spine": [-2.0, 0.0, 0.0],
                "neck": [0.0, 10.0, 0.0],
                "head": [-2.0, 12.0, 2.0],
            },
        },
        "camera": {"pos": [0.0, -1.25, 1.52], "target": [-0.95, 1.10, 1.18], "lens": 40.0},
    },
    "S03_07": {
        "title": "Close-up - Narrator, not laughing, looking off toward the dark passage (screen-left)",
        "cast": ["narrator"],
        "glass_hidden": ["narrator"],
        "pose": {
            "narrator": {
                "spine": [-2.0, 0.0, 0.0],
                "chest": [-1.0, 0.0, 0.0],
                "neck": [0.0, -20.0, 0.0],
                "head": [0.0, -34.0, -2.0],
            },
        },
        "camera": {"pos": [-0.35, 0.35, 1.42], "target": [0.28, 2.02, 1.33], "lens": 60.0},
    },
}


def sha_tree(root: Path) -> dict:
    out = {}
    root = Path(root)
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        out[p.relative_to(REPO).as_posix()] = h.hexdigest()
    return out


def head_pos(rig, along=0.55):
    return sp.bone_point(rig, "head", along=along)


def attach_prop(obj, rig, bone, palm_world, offset_world=Vector((0.0, 0.0, 0.0)),
                grip_z=0.055, tilt_deg=(0.0, 0.0, 0.0)):
    """Bone-parent a rigid prop so it sits upright (or tilted) in world space at rest."""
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


def build_prop_mesh(bgm, parts, name):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = parts[0]
    obj.name = name
    obj.data.name = name
    return obj


def make_spoon_prop(bgm, name):
    """Silver spoon with local +Z along the handle, bowl at the top (metres)."""
    root = bgm.group("__ams_spoon_tmp", (0.0, 0.0, 0.0), 0.0)
    silver = bgm.material("silver")
    handle = bgm.box("spoon_handle", (0.0, 0.0, 0.085), (0.009, 0.005, 0.17), silver, root)
    bowl = bgm.lathe("spoon_bowl", [(0.004, 0.0), (0.020, 0.007), (0.022, 0.016),
                                    (0.016, 0.026), (0.004, 0.032)],
                     (0.0, 0.0, 0.162), silver, root, segments=14)
    bowl.scale = (0.88, 0.34, 1.30)
    obj = build_prop_mesh(bgm, [handle, bowl], name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def default_pose(base_pose, glass_delta, variant):
    pose = {b: list(v) for b, v in base_pose.items()}
    for bone, delta in glass_delta.items():
        pose[bone] = [pose[bone][i] + delta[i] for i in range(3)]
    for bone, delta in variant.get("pose_delta", {}).items():
        bv = pose.get(bone, [0.0, 0.0, 0.0])
        pose[bone] = [bv[i] + delta[i] for i in range(3)]
    for bone, deg in variant.get("legs", {}).items():
        pose[bone] = [deg, 0.0, 0.0]
    return pose


def add_deltas(pose, deltas):
    for bone, delta in (deltas or {}).items():
        bv = pose.get(bone, [0.0, 0.0, 0.0])
        pose[bone] = [bv[i] + delta[i] for i in range(3)]
    return pose


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", default="1")
    ap.add_argument("--shots", default="", help="comma list of shot ids; default = whole batch")
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--raw-out", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "raw"))
    ap.add_argument("--report", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "stage_report.json"))
    ap.add_argument("--probe", action="store_true", help="poses + cameras + measurements only, no render")
    ap.add_argument("--keep-cane", action="store_true")
    ap.add_argument("--save-blend", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    raw_dir = Path(args.raw_out).resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path(args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    width, height = (int(x) for x in args.res.lower().split("x"))

    if args.shots.strip():
        shot_ids = [s.strip().upper() for s in args.shots.split(",") if s.strip()]
    else:
        shot_ids = list(BATCHES[args.batch])
    for sid in shot_ids:
        if sid not in SHOTS:
            raise SystemExit(f"unknown shot id: {sid}")

    tm_before = sha_tree(TM)
    plates_before = sha_tree(PLATES_2D)

    place = json.loads((TM / "production" / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((TM / "production" / "animation_cues.json").read_text(encoding="utf-8"))
    profiles = cues["pose_profiles"]
    base_pose = {b: list(v) for b, v in profiles["seated_base"].items() if isinstance(v, list)}
    glass_delta = profiles["seated_glass_R"]["delta_from_seated_base"]
    chairs = {c["id"]: c for c in place["chairs"]}
    placements = {p["cast_id"]: p for p in place["placements"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Ep04_Step3_PlatesStage"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24

    # ---- approved drawing room (in-memory overlay only, same as Ep01 seated previz)
    bgm = sp.load_background_module()
    bgm.CFG.update(bgm.load_config(sp.BG_DIR / "scene_config.json"))
    bgm.CFG["visibility"]["side_tables"] = False
    bgm.build()
    for cid in ("chair_center_left", "chair_center_right"):
        ch = chairs[cid]
        bgm.build_chair(cid, ch["location_m"][0], ch["location_m"][1], math.radians(ch["yaw_deg"]))
    room_coll = bpy.data.collections.new("ROOM")
    scene.collection.children.link(room_coll)
    for o in list(bpy.data.objects):
        room_coll.objects.link(o)
        for c in list(o.users_collection):
            if c != room_coll:
                c.objects.unlink(o)

    bgm.setup_render("preview", str(raw_dir / "_preview.png"))
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.cycles.samples = int(args.samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.adaptive_min_samples = min(8, int(args.samples))
    scene.cycles.device = "CPU"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    bgm.setup_outlines()
    fs = scene.view_layers[0].freestyle_settings
    room_lineset = fs.linesets[0]
    room_lineset.name = "AMS Room Ink"
    room_lineset.collection = room_coll
    room_lineset.select_by_collection = True
    room_lineset.collection_negation = "INCLUSIVE"

    cast_coll = bpy.data.collections.new("AMS_CAST")
    ink_coll_all = bpy.data.collections.new("AMS_CAST_INK")
    scene.collection.children.link(cast_coll)
    scene.collection.children.link(ink_coll_all)
    char_lineset = fs.linesets.new("AMS Character Ink")
    char_lineset.select_by_collection = True
    char_lineset.collection = ink_coll_all
    char_lineset.collection_negation = "INCLUSIVE"
    for attr in ("select_silhouette", "select_border", "select_crease", "select_contour",
                 "select_external_contour"):
        setattr(char_lineset, attr, True)
    for attr in ("select_suggestive_contour", "select_ridge_valley", "select_material_boundary",
                 "select_edge_mark"):
        setattr(char_lineset, attr, False)
    char_lineset.linestyle = bpy.data.linestyles.new("AMS Cast Ink Line")
    char_lineset.linestyle.color = bgm.linear("#1c1420")
    char_lineset.linestyle.thickness = max(0.8, 1.9 * width / 720.0)
    char_lineset.linestyle.caps = "ROUND"

    cam = bpy.data.objects["MainCam"]
    cam.animation_data_clear()
    cam.data.animation_data_clear()

    cast_objs, rigs, assets, poses, glass_r, glass_l, props = {}, {}, {}, {}, {}, {}, {}
    for cid in sp.CAST_ORDER:
        p = placements[cid]
        preset_name = sp.PRESET_DIR_NAME[cid]
        adir = CHAR_EP04 / preset_name
        bi = json.loads((adir / "build_info.json").read_text(encoding="utf-8"))
        preset = params.validate_preset(bi["preset"])
        blend = adir / f"{preset_name}.blend"
        if not blend.is_file():
            raise RuntimeError(f"missing Ep04 character blend: {blend}")
        chair = bpy.data.objects[p["chair_id"]]

        coll, new_colls, _ = sp.append_character(blend)
        if coll.name not in {c.name for c in scene.collection.children}:
            scene.collection.children.link(coll)
        rig, info = tt_rig.rig_character(f"{cid}_Rig", preset, coll.name, top_z=bi["top_z_m"])
        sp.update()

        variant = sp.SEATED_VARIANTS[cid]
        hold = variant["hold"]
        pose = default_pose(base_pose, glass_delta, variant)
        poses[cid] = pose
        sp.apply_pose(rig, pose)

        shift = variant.get("seat_shift_local_m", (0.0, 0.0))
        yaw_offset = variant.get("root_yaw_offset_deg", 0.0)
        seat = chair.matrix_world @ Vector((shift[0], sp.HIP_LOCAL_Y + shift[1], 0.0))
        rig.location = (seat.x, seat.y, sp.START_ROOT_Z)
        rig.rotation_euler = (0.0, 0.0, chair.rotation_euler.z + math.radians(yaw_offset))
        scene.frame_set(1)
        sp.update()
        boots = bpy.data.objects["Boots"]
        boot_lo, _ = sp.z_bounds(sp.world_verts(boots))
        rig.location.z += sp.GROUND_Z - boot_lo
        sp.update()
        boot_lo, boot_hi = sp.z_bounds(sp.world_verts(boots))

        # default right-hand glass (approved side-table glass geometry)
        g_r = sp.make_glass_prop(bgm, f"{cid}__GlassProp")
        g_l = sp.make_glass_prop(bgm, f"{cid}__GlassPropL")
        pb_hand = rig.pose.bones["hand.R"]
        palm_world = sp.bone_point(rig, "hand.R", along=0.42)
        offset_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0)))
        offset_world = pb_hand.matrix.to_3x3() @ offset_local
        attach_prop(g_r, rig, "hand.R", palm_world, offset_world,
                    grip_z=hold.get("grip_z_m", sp.GLASS_STEM_GRIP_Z),
                    tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))
        glass_r[cid] = g_r
        glass_l[cid] = g_l

        ink = next(c for c in new_colls if c.name.startswith("Character_INK"))
        noink = next(c for c in new_colls if c.name.startswith("Character_NOINK"))
        coll.name = f"CAST_{cid}"
        ink.name = f"CAST_{cid}_INK"
        noink.name = f"CAST_{cid}_NOINK"
        g_r.name = f"{cid}__GlassProp"
        g_l.name = f"{cid}__GlassPropL"
        for o in list(coll.all_objects):
            if o.name not in (g_r.name, g_l.name):
                o.name = f"{cid}__{o.name}"
        rig.name = f"{cid}__Rig"
        if ink.name not in {c.name for c in ink_coll_all.children}:
            ink_coll_all.children.link(ink)
        for g in (g_r, g_l):
            for c in list(g.users_collection):
                c.objects.unlink(g)
            ink.objects.link(g)
        if coll.name in {c.name for c in scene.collection.children}:
            scene.collection.children.unlink(coll)
        cast_coll.children.link(coll)
        cane = bpy.data.objects.get(f"{cid}__Cane")
        if cane is not None and not args.keep_cane:
            cane.hide_render = True
            cane.hide_viewport = True
        cast_objs[cid] = [o for o in coll.all_objects] + [rig, g_r, g_l]
        rigs[cid] = rig
        sp.update()
        hp = head_pos(rig)
        assets[cid] = {
            "role": cid,
            "preset": preset_name,
            "asset_blend": str(blend.relative_to(REPO)).replace("\\", "/"),
            "asset_build_info": str((adir / "build_info.json").relative_to(REPO)).replace("\\", "/"),
            "top_z_m": bi["top_z_m"],
            "total_verts": bi.get("total_verts"),
            "object_count": bi.get("object_count"),
            "shape_key_total": bi.get("shape_key_total"),
            "root_location_m": [round(v, 4) for v in rig.location],
            "root_yaw_deg": round(math.degrees(rig.rotation_euler.z), 2),
            "head_world_m": [round(v, 4) for v in hp],
            "boot_min_z_m": round(boot_lo, 5),
            "boot_min_minus_rug_top_m": round(boot_lo - sp.GROUND_Z, 5),
            "variant": variant["label"],
        }
        print(f"EP04_CAST {cid} preset={preset_name} root_z={rig.location.z:.4f} head={[round(v, 3) for v in hp]}", flush=True)

    def cam_setup(pos, target, lens):
        cam.data.sensor_fit = "HORIZONTAL"
        cam.data.sensor_width = 36.0
        cam.data.shift_x = 0.0
        cam.data.shift_y = 0.0
        sp.look_at(cam, pos, target)
        cam.data.lens = float(lens)

    def ensure_prop(cid, kind, ink_coll_name, cast_list_ref):
        key = (cid, kind)
        if key in props:
            return props[key]
        if kind == "spoon":
            obj = make_spoon_prop(bgm, f"{cid}__SpoonProp")
        else:
            raise RuntimeError(f"unknown prop kind: {kind}")
        ink = bpy.data.collections[f"CAST_{cid}_INK"]
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        ink.objects.link(obj)
        props[key] = obj
        cast_list_ref[cid].append(obj)
        return obj

    def set_cast_pose(cid, deltas):
        pose = default_pose(base_pose, glass_delta, sp.SEATED_VARIANTS[cid])
        add_deltas(pose, deltas)
        poses[cid] = pose
        sp.apply_pose(rigs[cid], pose)
        sp.update()

    shot_records = []
    render_log = {}
    for sid in shot_ids:
        sh = SHOTS[sid]
        cast = list(sh["cast"])
        # reset every rig to its shot pose
        for cid in sp.CAST_ORDER:
            set_cast_pose(cid, (sh.get("pose") or {}).get(cid))

        glass_hand = sh.get("glass_hand") or {}
        props_spec = sh.get("props") or {}
        glass_hidden = set(sh.get("glass_hidden") or [])

        # visibility of characters / default props
        for cid in sp.CAST_ORDER:
            hidden = cid not in cast
            for o in cast_objs[cid]:
                o.hide_render = hidden

        # shot-specific props and glass hand
        for cid in cast:
            hand = glass_hand.get(cid, "R")
            prop_kind = props_spec.get(cid)
            hide_r_glass = (hand == "L") or (prop_kind is not None) or (cid in glass_hidden)
            glass_r[cid].hide_render = hide_r_glass
            glass_l[cid].hide_render = hand != "L"

            if hand == "L":
                variant = sp.SEATED_VARIANTS[cid]
                hold = variant["hold"]
                pb = rigs[cid].pose.bones["hand.L"]
                palm = sp.bone_point(rigs[cid], "hand.L", along=0.42)
                off_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0)))
                off_local.x = -off_local.x
                off_world = pb.matrix.to_3x3() @ off_local
                attach_prop(glass_l[cid], rigs[cid], "hand.L", palm, off_world,
                            grip_z=hold.get("grip_z_m", sp.GLASS_STEM_GRIP_Z),
                            tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))

            if prop_kind:
                obj = ensure_prop(cid, prop_kind, f"CAST_{cid}_INK", cast_objs)
                obj.hide_render = False
                palm = sp.bone_point(rigs[cid], "hand.R", along=0.42)
                attach_prop(obj, rigs[cid], "hand.R", palm, Vector((0.0, 0.0, 0.0)),
                            grip_z=0.055, tilt_deg=(0.0, 0.0, 0.0))

        # hide props that belong to other shots
        for (cid, kind), obj in props.items():
            if cid in cast and props_spec.get(cid) != kind:
                obj.hide_render = True

        c = sh["camera"]
        pos, target, lens = Vector(c["pos"]), Vector(c["target"]), float(c["lens"])
        cam_setup(pos, target, lens)

        # measurements for camera/pose tuning
        info = {}
        for cid in cast:
            rig = rigs[cid]
            pb = rig.pose.bones["hand.R"]
            palm = sp.bone_point(rig, "hand.R", along=0.42)
            palm_l = sp.bone_point(rig, "hand.L", along=0.42)
            hd = head_pos(rig)
            info[cid] = {
                "head_world_m": [round(v, 3) for v in hd],
                "palm_R_world_m": [round(v, 3) for v in palm],
                "palm_L_world_m": [round(v, 3) for v in palm_l],
                "glass_R_world_m": [round(v, 3) for v in glass_r[cid].matrix_world.translation],
                "glass_L_world_m": [round(v, 3) for v in glass_l[cid].matrix_world.translation],
            }
            print(f"EP04_POSE {sid} {cid} head={info[cid]['head_world_m']} palmR={info[cid]['palm_R_world_m']} "
                  f"palmL={info[cid]['palm_L_world_m']} glassR={info[cid]['glass_R_world_m']} "
                  f"glassL={info[cid]['glass_L_world_m']}", flush=True)

        rec = {
            "shot_id": sid,
            "file": sid + ".png",
            "title": sh["title"],
            "cast": cast,
            "hidden_cast": [x for x in sp.CAST_ORDER if x not in cast],
            "props": props_spec,
            "glass_hand": glass_hand,
            "glass_hidden": sorted(glass_hidden),
            "pose_deltas_deg": (sh.get("pose") or {}),
            "camera": {"pos": [round(v, 3) for v in pos], "target": [round(v, 3) for v in target],
                       "lens_mm": round(lens, 2), "sensor_fit": "HORIZONTAL", "sensor_width_mm": 36.0},
            "measurements": info,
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
            print(f"EP04_RENDER {sid} {dt:.1f}s", flush=True)
        render_log[sid] = rec
        shot_records.append(rec)

    # restore visibility, neutral camera
    for cid in sp.CAST_ORDER:
        for o in cast_objs[cid]:
            o.hide_render = False
        glass_r[cid].hide_render = False
        glass_l[cid].hide_render = True
    for obj in props.values():
        obj.hide_render = True

    if args.save_blend:
        first = SHOTS[shot_ids[0]]["camera"]
        cam_setup(Vector(first["pos"]), Vector(first["target"]), first["lens"])
        blend_path = raw_dir.parent / ("step3_batch%s.blend" % args.batch)
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        print(f"EP04_BLEND {blend_path.name}", flush=True)

    tm_after = sha_tree(TM)
    plates_after = sha_tree(PLATES_2D)
    report = {
        "schema": 1,
        "step": "Ep04 Step 3 - local 3D shot plates",
        "batch": args.batch,
        "status": "probe" if args.probe else "rendered_for_review",
        "blender": bpy.app.version_string,
        "character_assets_source": "projects/abundance_future_ep04/art3d/characters (Step 2 approved assets from generator_ep04 fork)",
        "render": {
            "engine": scene.render.engine, "device": "CPU",
            "resolution": [width, height], "samples": int(args.samples),
            "denoise": bool(scene.cycles.use_denoising), "use_freestyle": bool(scene.render.use_freestyle),
            "view_transform": scene.view_settings.view_transform,
            "seconds": {k: v.get("render_seconds") for k, v in render_log.items()},
        },
        "character_assets": assets,
        "shots": shot_records,
        "input_hashes": {
            "time_machine_ch1_files": len(tm_before),
            "time_machine_ch1_unchanged": tm_before == tm_after,
            "ep04_art_plates_files": len(plates_before),
            "ep04_art_plates_unchanged": plates_before == plates_after,
        },
        "wall_seconds": round(time.time() - t0, 2),
    }
    if not args.probe:
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("EP04_STEP3_DONE " + json.dumps({
        "batch": args.batch, "shots": shot_ids, "status": report["status"],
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
