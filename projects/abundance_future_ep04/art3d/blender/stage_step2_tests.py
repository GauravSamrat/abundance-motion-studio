"""Episode 04 - Step 2: local 16:9 test renders of the six Ep04 character assets.

Runs inside Blender 4.2.18 LTS headless (CPU Cycles + Freestyle ink, same look as the Ep01 previz).

Model continuity note:
  The established Ep01/Ep02 cast comes from the older modular generator look kept in
  projects/time_machine_ch1/characters/assets/time_traveller/preview.png. The WIP generator
  added boxy shoulder-cap rings, a deltoid ellipsoid and a raised trapezius shelf, and
  double-transformed the Filby flat cap. Ep04 therefore builds its six assets with the
  local compatibility fork art3d/generator_ep04/ (plain sleeves/arms, natural shoulder
  line, flat cap on the head); projects/time_machine_ch1 is never edited (hash-checked).

Read-only reuse from projects/time_machine_ch1:
  assets/background/build_scene.py + scene_config.json   (approved drawing room)
  integration/tt_rig.py                                  (reusable rig + skinning)
  production/tools/build_seated_previz.py                (helpers, calibrated seated variants, held glasses)
  production/character_placements.json, production/animation_cues.json
Characters are appended from projects/abundance_future_ep04/art3d/characters/<preset>/ (Step 1 outputs).

Writes only under the --out directory (default art3d/tests/step2/ inside this project):
  raw/<shot>.png  (ungraded 16:9 render) + T*.png (Ep01-style graded via grade_step2.py) + stage_report.json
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

for _p in (TM / "production" / "tools", TM / "integration", TM / "characters" / "generator"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import params  # noqa: E402
import tt_rig  # noqa: E402
import build_seated_previz as sp  # noqa: E402


def sha_tree(root: Path) -> dict:
    out = {}
    root = Path(root)
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts:
            continue
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        out[p.relative_to(REPO).as_posix()] = h.hexdigest()
    return out


def head_pos(rig, along=0.55):
    return sp.bone_point(rig, "head", along=along)


def facing(rig):
    yaw = rig.rotation_euler.z
    return Vector((math.sin(yaw), -math.cos(yaw), 0.0))


def pair_camera(rigs, cast_ids, dist=2.2, dz=0.05, margin=0.55, min_half=1.0, lens_scale=1.0):
    a, b = cast_ids
    ha, hb = head_pos(rigs[a]), head_pos(rigs[b])
    mid = (ha + hb) * 0.5
    f = (facing(rigs[a]) + facing(rigs[b])).normalized()
    cam_pos = mid + f * dist + Vector((0.0, 0.0, dz))
    view = (mid - cam_pos)
    view.z = 0.0
    view.normalize()
    right = view.cross(Vector((0.0, 0.0, 1.0))).normalized()
    lat = max(abs((ha - mid).dot(right)), abs((hb - mid).dot(right)))
    half_w = max(lat + margin, min_half)
    lens = 18.0 * dist / half_w * lens_scale
    target = mid + Vector((0.0, 0.0, -0.04))
    return cam_pos, target, lens


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(EP04 / "art3d" / "tests" / "step2"))
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--only", default="")
    ap.add_argument("--probe", action="store_true", help="build + compute cameras only, no render / no blend")
    ap.add_argument("--keep-cane", action="store_true")
    ap.add_argument("--save-blend", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    width, height = (int(x) for x in args.res.lower().split("x"))
    only = {s.strip().upper() for s in args.only.split(",") if s.strip()}

    tm_before = sha_tree(TM)
    plates_dir = EP04 / "art" / "plates"
    plates_before = sha_tree(plates_dir)

    place = json.loads((TM / "production" / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((TM / "production" / "animation_cues.json").read_text(encoding="utf-8"))
    profiles = cues["pose_profiles"]
    base_pose = {b: list(v) for b, v in profiles["seated_base"].items() if isinstance(v, list)}
    glass_delta = profiles["seated_glass_R"]["delta_from_seated_base"]
    chairs = {c["id"]: c for c in place["chairs"]}
    placements = {p["cast_id"]: p for p in place["placements"]}
    variant_info = {p["cast_id"]: p.get("variant", {}) for p in place["placements"]}
    _ = variant_info  # documented reference only

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Ep04_Step2_TestStage"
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

    bgm.setup_render("preview", str(out_dir / "T1_wide_all_six.png"))
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.cycles.samples = int(args.samples)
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

    cast_objs = {}
    rigs = {}
    assets = {}
    for cid in sp.CAST_ORDER:
        p = placements[cid]
        preset_name = sp.PRESET_DIR_NAME[cid]
        adir = CHAR_EP04 / preset_name
        bi = json.loads((adir / "build_info.json").read_text(encoding="utf-8"))
        preset = params.validate_preset(bi["preset"])
        blend = adir / f"{preset_name}.blend"
        if not blend.is_file():
            raise RuntimeError(f"missing Step 1 character blend: {blend}")
        chair = bpy.data.objects[p["chair_id"]]

        coll, new_colls, _ = sp.append_character(blend)
        if coll.name not in {c.name for c in scene.collection.children}:
            scene.collection.children.link(coll)
        rig, info = tt_rig.rig_character(f"{cid}_Rig", preset, coll.name, top_z=bi["top_z_m"])
        sp.update()

        variant = sp.SEATED_VARIANTS[cid]
        hold = variant["hold"]
        pose = {b: list(v) for b, v in base_pose.items()}
        for bone, delta in glass_delta.items():
            pose[bone] = [pose[bone][i] + delta[i] for i in range(3)]
        for bone, delta in variant.get("pose_delta", {}).items():
            bv = pose.get(bone, [0.0, 0.0, 0.0])
            pose[bone] = [bv[i] + delta[i] for i in range(3)]
        for bone, deg in variant.get("legs", {}).items():
            pose[bone] = [deg, 0.0, 0.0]
        tuning = sp.HOLD_TUNING.get(cid, {})
        for bone, delta in tuning.get("pose_delta", {}).items():
            bv = pose.get(bone, [0.0, 0.0, 0.0])
            pose[bone] = [bv[i] + delta[i] for i in range(3)]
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

        glass = sp.make_glass_prop(bgm, f"GlassProp_{cid}")
        pb_hand = rig.pose.bones["hand.R"]
        palm_world = sp.bone_point(rig, "hand.R", along=0.42)
        offset_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0))) + Vector(tuning.get("grip_offset_local_m", (0.0, 0.0, 0.0)))
        offset_world = pb_hand.matrix.to_3x3() @ offset_local
        sp.parent_glass_to_hand(glass, rig, palm_world, offset_world,
                                grip_z=hold.get("grip_z_m", sp.GLASS_STEM_GRIP_Z),
                                tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))

        ink = next(c for c in new_colls if c.name.startswith("Character_INK"))
        noink = next(c for c in new_colls if c.name.startswith("Character_NOINK"))
        coll.name = f"CAST_{cid}"
        ink.name = f"CAST_{cid}_INK"
        noink.name = f"CAST_{cid}_NOINK"
        glass.name = f"{cid}__GlassProp"
        for o in list(coll.all_objects):
            if o.name != glass.name:
                o.name = f"{cid}__{o.name}"
        rig.name = f"{cid}__Rig"
        if ink.name not in {c.name for c in ink_coll_all.children}:
            ink_coll_all.children.link(ink)
        if glass.name in {o.name for o in ink.objects}:
            ink.objects.unlink(glass)
        for c in list(glass.users_collection):
            c.objects.unlink(glass)
        ink.objects.link(glass)
        if coll.name in {c.name for c in scene.collection.children}:
            scene.collection.children.unlink(coll)
        cast_coll.children.link(coll)
        cane = bpy.data.objects.get(f"{cid}__Cane")
        if cane is not None and not args.keep_cane:
            cane.hide_render = True
            cane.hide_viewport = True
        cast_objs[cid] = [o for o in coll.all_objects] + [rig, glass]
        rigs[cid] = rig
        sp.update()
        hp = head_pos(rig)
        assets[cid] = {
            "role": cid,
            "display_name": p.get("display_name"),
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
        print(f"EP04_CAST {cid} preset={preset_name} root_z={rig.location.z:.4f} top_z={bi['top_z_m']} head={[round(v, 3) for v in hp]}", flush=True)

    shots = [
        {
            "key": "T1", "file": "T1_wide_all_six.png",
            "title": "Wide - all six seated in the drawing room (ref Ep04 S05_06 / S10_01)",
            "ep04_refs": ["S05_06", "S10_01"],
            "cast": list(sp.CAST_ORDER),
            "camera": {"mode": "explicit", "pos": [0.0, -3.45, 1.55], "target": [0.0, 2.25, 0.94], "lens": 26.5},
        },
        {
            "key": "T2", "file": "T2_tt_medium_closeup.png",
            "title": "Medium close-up - Time Traveller: fixed shoulders, glass + open hand, coat/waistcoat/pocket-watch detail (ref Ep01 n08 / Ep04 S05_01)",
            "ep04_refs": ["S05_01", "S05_03"],
            "cast": ["time_traveller"],
            "camera": {"mode": "explicit", "pos": [0.20, -0.92, 1.36], "target": [1.07, 0.94, 1.15], "lens": 42.0},
        },
        {
            "key": "T3", "file": "T3_twoshot_filby_psychologist.png",
            "title": "Medium two-shot - Filby (flat cap restored) / Psychologist (spectacles, tweed suit; ref Ep01 d07/d08 / Ep04 S03_03)",
            "ep04_refs": ["S03_03"],
            "cast": ["filby", "psychologist"],
            "camera": {"mode": "explicit", "pos": [-1.55, -0.85, 1.52], "target": [-0.92, 1.50, 1.36], "lens": 38.0},
        },
    ]

    def cam_setup(pos, target, lens):
        cam.data.sensor_fit = "HORIZONTAL"
        cam.data.sensor_width = 36.0
        cam.data.shift_x = 0.0
        cam.data.shift_y = 0.0
        sp.look_at(cam, pos, target)
        cam.data.lens = float(lens)

    render_log = {}
    shot_records = []
    for sh in shots:
        if only and sh["key"] not in only:
            continue
        for cid in sp.CAST_ORDER:
            hide = cid not in sh["cast"]
            for o in cast_objs[cid]:
                o.hide_render = hide
        c = sh["camera"]
        if c["mode"] == "explicit":
            pos, target, lens = Vector(c["pos"]), Vector(c["target"]), float(c["lens"])
        else:
            pos, target, lens = pair_camera(rigs, sh["cast"], dist=c["dist"], dz=c["dz"],
                                            margin=c["margin"], min_half=c["min_half"], lens_scale=c.get("lens_scale", 1.0))
        cam_setup(pos, target, lens)
        rec = {
            "key": sh["key"], "file": sh["file"], "title": sh["title"], "ep04_refs": sh["ep04_refs"],
            "cast": sh["cast"],
            "hidden_cast": [x for x in sp.CAST_ORDER if x not in sh["cast"]],
            "camera": {"pos": [round(v, 3) for v in pos], "target": [round(v, 3) for v in target],
                       "lens_mm": round(lens, 2), "sensor_fit": "HORIZONTAL", "sensor_width_mm": 36.0},
        }
        if not args.probe:
            raw_dir = out_dir / "raw"
            raw_dir.mkdir(parents=True, exist_ok=True)
            path = raw_dir / sh["file"]
            tmp = raw_dir / (path.stem + ".__rendering.png")
            if tmp.exists():
                tmp.unlink()
            scene.render.filepath = str(tmp)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            dt = time.time() - t
            if not tmp.is_file():
                raise RuntimeError(f"render produced no file: {tmp}")
            os.replace(tmp, path)
            rec["raw_file"] = "raw/" + sh["file"]
            rec["render_seconds"] = round(dt, 2)
            rec["raw_bytes"] = path.stat().st_size
            print(f"EP04_RENDER raw/{sh['file']} {dt:.1f}s", flush=True)
        render_log[sh["key"]] = rec
        shot_records.append(rec)

    # restore visibility and a neutral camera, optionally save the Ep04 stage blend
    for cid in sp.CAST_ORDER:
        for o in cast_objs[cid]:
            o.hide_render = False
    if args.save_blend:
        first = shots[0]["camera"]
        cam_setup(Vector(first["pos"]), Vector(first["target"]), first["lens"])
        blend_path = out_dir / "step2_stage.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        print(f"EP04_BLEND {blend_path.name}", flush=True)

    tm_after = sha_tree(TM)
    plates_after = sha_tree(plates_dir)
    report = {
        "schema": 1,
        "step": "Ep04 Step 2 - local 3D test renders (2-3 representative plates)",
        "status": "probe" if args.probe else "rendered_for_review",
        "blender": bpy.app.version_string,
        "character_generator": {
            "source": "projects/time_machine_ch1/characters/generator (read-only reference)",
            "build_fork": "projects/abundance_future_ep04/art3d/generator_ep04",
            "changes_vs_wip_generator": [
                "Sleeves: plain tube loft, removed shoulder-cap pre-rings and deltoid ellipsoid (boxy shoulders)",
                "Body: plain arm tube (no pre-rings), shoulder rings on natural torso line (no trapezius dz lift)",
                "Accessories: FlatCap built head-local before to_world (fixes double transform that floated Filby's cap at ~2.98 m)",
            ],
            "unchanged_modular_parts": "Head, Nose, Nostrils, Eye_L/R, Lash_L/R, Brow_L/R, Ear_L/R, Mouth, Hair, FacialHair, Neckwear, Coat panels/lapels/buttons/pockets, Cuffs, Trousers, Boots, hands/fingers/thumb, PocketWatch, CravatPin, Spectacles/Cane/FlatCap/AgeLines; presets untouched",
        },
        "grade": "grade_step2.py applies Ep01 post_plates.py grade (warm amber highlights, umber/teal shadows, soft bloom, vignette, grain) to raw/ -> T*.png; raw renders kept",
        "cane_kept": bool(args.keep_cane),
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
    (out_dir / "stage_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("EP04_STEP2_DONE " + json.dumps({"status": report["status"], "plates_unchanged": report["input_hashes"]["ep04_art_plates_unchanged"],
                                           "tm_unchanged": report["input_hashes"]["time_machine_ch1_unchanged"],
                                           "wall_s": report["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
