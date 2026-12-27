"""Miniature Time Machine demonstration previz (beats B1-B7, shots S01-S07).

Run inside Blender 4.2.18 LTS headless:

    blender -b --factory-startup --python-exit-code 1 -P build_demo_previz.py -- ^
        --mode solve            # contact-calibrate the Psychologist (writes demo/pose_calibration.json)
        --mode render [--samples 6 --res 360x640 --only S06,S07]

What it does (nothing approved is written):
  1. Builds the approved Drawing Room + six seated, calibrated characters
     (same helpers as build_seated_previz.py) and adds the demonstration props
     from demo_props.py (table, miniature Time Machine, static glass twin).
  2. Evaluates the approved animation cues A01-A07 continuously from the idle
     poses (per-cast variants, held glasses, breathing) and the S01-S07 camera
     keys from camera_timeline.json.
  3. --mode solve: coordinate-descent calibration of the Psychologist's arm /
     torso so the glass foot lands on the table spot upright and the fingertip
     lands on the white lever before and after the press.  Writes
     demo/pose_calibration.json (replaces the Psychologist's A06/A07 keys).
  4. --mode render: renders low-resolution review stills (one per listed time)
     into demo/stills, then bakes the full 1-1109 frame previz animation
     (rigs, camera, lever, spin, ghost fade, glass hand-off) into
     demo/demo_previz.blend and writes demo/demo_report.json.

Not in this tool: audio, lab scene, shots S08-S11, final-quality rendering.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE.parent
DEMO = PROD / "demo"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import build_seated_previz as sp  # noqa: E402
import demo_props as dp  # noqa: E402

FPS = 24
END_S = 46.2
END_FRAME = round(END_S * FPS)            # 1109
SHOT_IDS = ["S01", "S02", "S03", "S04", "S05", "S06", "S07"]

# per-cast breathing phase (radians) so the group does not move in unison
PHASE = {"time_traveller": 0.0, "filby": 1.1, "psychologist": 2.3, "narrator": 3.4,
         "editor": 4.2, "medical_man": 5.3}

STILLS = [
    ("S01", 1.50, "tableau: six seated guests, model on the table, Narrator V.O. running"),
    ("S01", 5.20, "end of Narrator line; room still"),
    ("S02", 7.30, "TT opens left hand toward the model ('only a model')"),
    ("S02", 10.20, "TT presents the machine; guests lean in"),
    ("S02", 12.60, "TT lifts the open hand ('travel through time')"),
    ("S03", 15.40, "insert: model, tilt begins on saddle and twisted bar"),
    ("S03", 19.20, "tilt up: two white levers, TT hand settles near them"),
    ("S04", 21.60, "TT marks the first white lever with his left hand"),
    ("S04", 25.20, "TT marks the reverse lever"),
    ("S05", 28.60, "Filby straightens at the warning"),
    ("S05", 31.50, "track passes the Editor / Medical Man"),
    ("S05", 34.20, "pan lands on the Psychologist"),
    ("S06", 35.80, "TT offers his open hand ('Lend me your hand')"),
    ("S06", 37.50, "Psychologist lowers his glass to the table spot"),
    ("S06", 38.30, "glass set down; hand releases and hovers"),
    ("S06", 40.30, "forefinger on the white lever"),
    ("S07", 41.20, "contact: fingertip on the future lever"),
    ("S07", 41.40, "lever tipping over"),
    ("S07", 41.80, "model starts to swing round"),
    ("S07", 42.50, "spinning, becoming a ghost"),
    ("S07", 42.95, "almost gone"),
    ("S07", 43.30, "phantom frame: model just gone"),
    ("S07", 43.85, "bare tabletop, finger pointing at nothing"),
    ("S07", 44.80, "silence hold on the empty table"),
    ("S07", 45.70, "tilt up to the stunned guests"),
    ("S07", 46.10, "stunned faces, end of the demonstration"),
]

# ---------------------------------------------------------------- solver setup
SOLVE_CHANNELS = ["spine_rx", "chest_rx", "neck_rx", "neck_ry", "head_rx", "head_ry", "head_rz",
                  "upper_arm.R_rx", "upper_arm.R_ry", "upper_arm.R_rz", "forearm.R_rx", "forearm.R_ry",
                  "hand.R_rx", "hand.R_ry", "hand.R_rz"]
BOUNDS = {"spine_rx": (-8, 26), "chest_rx": (-6, 18), "neck_rx": (-8, 14), "neck_ry": (-12, 14),
          "head_rx": (-10, 22), "head_ry": (-12, 20), "head_rz": (-14, 14),
          "upper_arm.R_rx": (-110, 20), "upper_arm.R_ry": (-60, 60), "upper_arm.R_rz": (-40, 70),
          "forearm.R_rx": (-80, 80), "forearm.R_ry": (-40, 40),
          "hand.R_rx": (-35, 35), "hand.R_ry": (-35, 35), "hand.R_rz": (-40, 15)}
# The glass is rigid to hand.R, so "glass upright" == "hand.R keeps its idle orientation".
# PRIOR_GLASS = idle (all deltas zero): the natural stem hold with the torso/arm doing the reach.
PRIOR_GLASS = {k: 0.0 for k in SOLVE_CHANNELS}
# glass solve: torso + arm place the palm; the wrist (hand.R) orientation is derived
# analytically so the hand keeps its idle world orientation and the glass stays upright.
GLASS_CHANNELS = [c for c in SOLVE_CHANNELS if not c.startswith("hand.R_")]
PRIOR_REACH = {"spine_rx": 15, "chest_rx": 8, "neck_rx": 0, "neck_ry": 0, "head_rx": 8,
               "head_ry": 6, "head_rz": 0, "upper_arm.R_rx": -60, "upper_arm.R_ry": 10, "upper_arm.R_rz": 20,
               "forearm.R_rx": 20, "forearm.R_ry": 0, "hand.R_rx": 0, "hand.R_ry": 0, "hand.R_rz": 0}
PRIOR_PRESS = dict(PRIOR_REACH)


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def frame_time(frame):
    return (frame - 1) / float(FPS)


def time_frame(t_s):
    return round(t_s * FPS) + 1


def lerp(a, b, u):
    return a + (b - a) * u


def blend_vals(a, b, u):
    return {k: lerp(a.get(k, 0.0), b.get(k, 0.0), u) for k in set(a) | set(b)}


# ---------------------------------------------------------------- cue evaluator
class CueEvaluator:
    def __init__(self, cues, cast_ids, calibration=None):
        self.cast_ids = list(cast_ids)
        profiles = cues["pose_profiles"]
        self.base_pose = {b: list(v) for b, v in profiles["seated_base"].items() if isinstance(v, list)}
        self.glass_delta = profiles["seated_glass_R"]["delta_from_seated_base"]
        self.variants = profiles["per_cast_variants"]
        self.idle = {}
        for cid in self.cast_ids:
            pose = {b: list(v) for b, v in self.base_pose.items()}
            for bone, d in self.glass_delta.items():
                pose[bone] = [pose[bone][i] + d[i] for i in range(3)]
            var = self.variants[cid]
            for bone, d in var.get("pose_delta", {}).items():
                bv = pose.get(bone, [0.0, 0.0, 0.0])
                pose[bone] = [bv[i] + d[i] for i in range(3)]
            for bone, deg in var.get("legs_deg", {}).items():
                pose[bone] = [deg, 0.0, 0.0]
            self.idle[cid] = pose
        replaced = set((calibration or {}).get("replaced_cues", []))
        self.timeline = {cid: {} for cid in self.cast_ids}     # (bone, axis) -> [(t, val, ease)]
        for cue in cues["cues"]:
            for k in cue.get("keys", []):
                targets = self.cast_ids if k["target"] == "all" else [k["target"]]
                for cid in targets:
                    if cid not in self.timeline:
                        continue
                    if calibration and cid == "psychologist" and cue["id"] in replaced:
                        continue
                    for ch, val in k.get("delta", {}).items():
                        self.timeline[cid].setdefault(ch, []).append((k["t_s"], float(val), float(k.get("ease_s", 0.4))))
        if calibration:
            for k in calibration.get("psychologist_keys", []):
                for ch, val in k["delta"].items():
                    self.timeline["psychologist"].setdefault(ch, []).append(
                        (k["t_s"], float(val), float(k.get("ease_s", 0.4))))
        for cid in self.cast_ids:
            for ch in self.timeline[cid]:
                self.timeline[cid][ch].sort(key=lambda x: x[0])

    @staticmethod
    def _channel(keys, t):
        val = 0.0
        prev_t = -1e9
        for kt, kv, ke in keys:
            if t >= kt:
                val, prev_t = kv, kt
                continue
            start = max(prev_t, kt - max(ke, 1e-6))
            if t <= start:
                return val
            return val + (kv - val) * smooth((t - start) / (kt - start))
        return val

    def pose(self, cid, t, override=None):
        """Final bone eulers (degrees) at time t; override replaces channel deltas."""
        pose = {b: list(v) for b, v in self.idle[cid].items()}
        channels = set(self.timeline[cid]) | set((override or {}).keys())
        for ch in channels:
            val = override[ch] if (override and ch in override) else self._channel(self.timeline[cid].get(ch, []), t)
            bone, axis = ch.rsplit("_", 1)          # e.g. 'upper_arm.R_rx' -> ('upper_arm.R', 'rx')
            if bone not in pose:
                pose[bone] = [0.0, 0.0, 0.0]
            pose[bone]["xyz".index(axis[-1])] += val
        b = math.sin(2.0 * math.pi * t / 3.6 + PHASE[cid])
        for bone, axis, amp in (("chest", 0, 0.7), ("spine", 0, 0.3), ("shoulder.L", 2, 0.6), ("shoulder.R", 2, -0.6)):
            if bone not in pose:
                pose[bone] = [0.0, 0.0, 0.0]
            pose[bone][axis] += amp * b
        return pose


def set_pose(rig, pose_deg):
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
    for bone, deg in pose_deg.items():
        if bone in rig.pose.bones:
            rig.pose.bones[bone].rotation_euler = tuple(math.radians(v) for v in deg)


# ---------------------------------------------------------------- camera
class CameraPlan:
    def __init__(self, camera_json):
        self.shots = [s for s in camera_json["shots"] if s["id"] in SHOT_IDS]

    def shot_at(self, t):
        for s in self.shots:
            if s["start_s"] <= t < s["end_s"] or s is self.shots[-1]:
                if s["end_s"] > t or s["id"] == "S07":
                    return s
        return self.shots[-1]

    def state(self, t):
        s = self.shot_at(t)
        keys = s["keys"]
        loc, look = keys[0]["location_m"], keys[0]["look_at_m"]
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            if t >= b["t_s"]:
                loc, look = b["location_m"], b["look_at_m"]
                continue
            u = smooth((t - a["t_s"]) / max(b["t_s"] - a["t_s"], 1e-9)) if b["ease"] != "hold" else 0.0
            if b["ease"] == "hold":
                loc, look = a["location_m"], a["look_at_m"]
            else:
                loc = [lerp(a["location_m"][j], b["location_m"][j], u) for j in range(3)]
                look = [lerp(a["look_at_m"][j], b["look_at_m"][j], u) for j in range(3)]
        return s["id"], list(loc), list(look), float(s["lens_mm"])


# ---------------------------------------------------------------- scene build
def build_world(args):
    t0 = time.time()
    hashes_before = sp.protected_hashes()
    place = json.loads((PROD / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((PROD / "animation_cues.json").read_text(encoding="utf-8"))
    camera_json = json.loads((PROD / "camera_timeline.json").read_text(encoding="utf-8"))
    chairs = {c["id"]: c for c in place["chairs"]}
    placements = {p["cast_id"]: p for p in place["placements"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "TimeMachine_DemoPreviz"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = END_FRAME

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

    width, height = (int(x) for x in args.res.lower().split("x"))
    bgm.setup_render("preview", DEMO / "stills" / "_tmp.png")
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
    for attr in ("select_silhouette", "select_border", "select_crease", "select_contour", "select_external_contour"):
        setattr(char_lineset, attr, True)
    for attr in ("select_suggestive_contour", "select_ridge_valley", "select_material_boundary", "select_edge_mark"):
        setattr(char_lineset, attr, False)
    char_lineset.linestyle = bpy.data.linestyles.new("AMS Cast Ink Line")
    char_lineset.linestyle.color = bgm.linear("#1c1420")
    char_lineset.linestyle.thickness = max(0.8, 1.9 * width / 720.0)
    char_lineset.linestyle.caps = "ROUND"

    cam = bpy.data.objects["MainCam"]
    master_pos = tuple(cam.location)
    master_rot = tuple(cam.rotation_euler)

    rigs, glasses, cast_objs = {}, {}, {}
    ev_idle = CueEvaluator(cues, sp.CAST_ORDER, calibration=None)      # idle poses only (for glass parenting)
    for cid in sp.CAST_ORDER:
        p = placements[cid]
        preset_name = sp.PRESET_DIR_NAME[cid]
        preset = sp.params.load_preset(sp.CHAR_DIR / "presets" / f"{preset_name}.json")
        build_info = json.loads((sp.CHAR_DIR / "assets" / preset_name / "build_info.json").read_text(encoding="utf-8"))
        coll, new_colls, _ = sp.append_character(sp.CHAR_DIR / "assets" / preset_name / f"{preset_name}.blend")
        if coll.name not in {c.name for c in scene.collection.children}:
            scene.collection.children.link(coll)
        rig, info = sp.tt_rig.rig_character(f"{cid}_Rig", preset, coll.name, top_z=build_info["top_z_m"])
        sp.update()
        rig.location = (p["root_xy_m"][0], p["root_xy_m"][1], p["root_z_m"])
        rig.rotation_euler = (0.0, 0.0, math.radians(p["root_yaw_deg"]))
        # same order as the approved seated previz: idle pose first, then parent the glass upright
        set_pose(rig, ev_idle.idle[cid])
        sp.update()
        hold = sp.SEATED_VARIANTS[cid]["hold"]
        glass = sp.make_glass_prop(bgm, f"__glass_{cid}")
        pb_hand = rig.pose.bones["hand.R"]
        palm_world = sp.bone_point(rig, "hand.R", along=0.42)
        offset_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0)))
        offset_world = pb_hand.matrix.to_3x3() @ offset_local
        sp.parent_glass_to_hand(glass, rig, palm_world, offset_world,
                                grip_z=hold.get("grip_z_m", sp.GLASS_STEM_GRIP_Z),
                                tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))
        if "Cane" in bpy.data.objects:
            bpy.data.objects["Cane"].hide_render = True
            bpy.data.objects["Cane"].hide_viewport = True
        ink = next(c for c in new_colls if c.name.startswith("Character_INK"))
        noink = next(c for c in new_colls if c.name.startswith("Character_NOINK"))
        coll.name = f"CAST_{cid}"
        ink.name = f"CAST_{cid}_INK"
        noink.name = f"CAST_{cid}_NOINK"
        for o in list(coll.all_objects):
            o.name = f"{cid}__{o.name}"
        rig.name = f"{cid}__Rig"
        glass.name = f"{cid}__GlassProp"
        glass.data.name = glass.name
        if ink.name not in {c.name for c in ink_coll_all.children}:
            ink_coll_all.children.link(ink)
        for c in list(glass.users_collection):
            c.objects.unlink(glass)
        ink.objects.link(glass)
        if coll.name in {c.name for c in scene.collection.children}:
            scene.collection.children.unlink(coll)
        cast_coll.children.link(coll)
        rigs[cid] = rig
        glasses[cid] = glass
        cast_objs[cid] = [o for o in coll.all_objects] + [rig, glass]

    # ---- demonstration props (new collection, own ink lineset)
    props_coll = bpy.data.collections.new("DEMO_PROPS")
    scene.collection.children.link(props_coll)
    dp.register_palette(bgm)
    table = dp.build_demo_table(bgm)
    model = dp.build_miniature(bgm)
    glass_table = dp.build_static_glass(bgm, glasses["psychologist"])
    for c in list(glass_table.users_collection):
        c.objects.unlink(glass_table)
    props_objs = list(dict.fromkeys([table["root"]] + table["parts"] + [model["root"], model["lever_future"],
                                           model["lever_reverse"]] + model["parts"] + [glass_table]))
    for o in props_objs:
        if props_coll in o.users_collection:
            continue
        props_coll.objects.link(o)
        for c in list(o.users_collection):
            if c != props_coll:
                c.objects.unlink(o)
    props_lineset = fs.linesets.new("AMS Props Ink")
    props_lineset.select_by_collection = True
    props_lineset.collection = props_coll
    props_lineset.collection_negation = "INCLUSIVE"
    for attr in ("select_silhouette", "select_border", "select_crease", "select_contour", "select_external_contour"):
        setattr(props_lineset, attr, True)
    for attr in ("select_suggestive_contour", "select_ridge_valley", "select_material_boundary", "select_edge_mark"):
        setattr(props_lineset, attr, False)
    props_lineset.linestyle = bpy.data.linestyles.new("AMS Props Ink Line")
    props_lineset.linestyle.color = bgm.linear("#1c1420")
    props_lineset.linestyle.thickness = max(0.7, 1.5 * width / 720.0)
    props_lineset.linestyle.caps = "ROUND"

    scene.frame_set(1)
    sp.update()
    return {
        "scene": scene, "bgm": bgm, "cam": cam, "master_pos": master_pos, "master_rot": master_rot,
        "rigs": rigs, "glasses": glasses, "cast_objs": cast_objs, "table": table, "model": model,
        "glass_table": glass_table, "props_objs": props_objs, "props_coll": props_coll,
        "camera_plan": CameraPlan(camera_json), "cues": cues, "placements": placements,
        "hashes_before": hashes_before, "width": width, "height": height, "build_seconds": None,
        "t0": t0, "glass_grip": sp.SEATED_VARIANTS["psychologist"]["hold"]["grip_z_m"],
    }


# ---------------------------------------------------------------- prop / camera state
def set_prop_state(world, frame, manual=True):
    """Apply lever, spin, ghost alpha and visibility for a frame (no rig poses)."""
    t = frame_time(frame)
    model = world["model"]
    model["lever_future"].rotation_euler = (math.radians(dp.lever_future_rotation_deg(t)), 0.0, 0.0)
    model["root"].rotation_euler = (0.0, 0.0, math.radians(dp.spin_deg(t)))
    for mat in model["ghost_materials"]:
        node = mat.node_tree.nodes.get("GhostAlpha")
        base = 0.82 if mat.name.startswith("demo_crystal") else 1.0
        node.outputs[0].default_value = dp.ghost_alpha(t, base)
    gone = t >= dp.GONE_S - 1e-9
    for o in [model["root"], model["lever_future"], model["lever_reverse"]] + model["parts"]:
        o.hide_render = gone
        o.hide_viewport = gone
    on_table = t >= dp.SETDOWN_S - 1e-9
    held = world["glasses"]["psychologist"]
    held.hide_render = on_table
    held.hide_viewport = on_table
    world["glass_table"].hide_render = not on_table
    world["glass_table"].hide_viewport = not on_table


def set_camera(world, t):
    shot_id, loc, look, lens = world["camera_plan"].state(t)
    cam = world["cam"]
    cam.data.lens = lens
    sp.look_at(cam, loc, look)
    return shot_id


def apply_time(world, ev, frame, manual=True):
    t = frame_time(frame)
    for cid in sp.CAST_ORDER:
        set_pose(world["rigs"][cid], ev.pose(cid, t))
    if manual:
        set_camera(world, t)
        set_prop_state(world, frame, manual=True)
    sp.update()
    return t


# ---------------------------------------------------------------- solver
def make_measure(world, ev):
    psy = world["rigs"]["psychologist"]
    glass = world["glasses"]["psychologist"]
    grip_z = world["glass_grip"]

    def measure(vals, t):
        set_pose(psy, ev.pose("psychologist", t, override=vals))
        sp.update()
        g = glass.matrix_world
        up = (g.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        finger = sp.bone_point(psy, "hand.R", 1.0, tail=True)
        return {
            "glass_origin": g.translation.copy(), "glass_up": up,
            "fingertip": finger.copy(),
            "wrist": sp.bone_point(psy, "hand.R", 0.0),
            "palm": sp.bone_point(psy, "hand.R", 0.42),
            "hand_mid": sp.bone_point(psy, "hand.R", 0.72),
            "elbow": sp.bone_point(psy, "forearm.R", 0.0),
            "forearm_mid": sp.bone_point(psy, "forearm.R", 0.5),
            "shoulder": sp.bone_point(psy, "upper_arm.R", 0.0),
        }
    return measure


def _table_penalty(p, margin):
    d = math.hypot(p.x - dp.TABLE["x"], p.y - dp.TABLE["y"])
    top = dp.TABLE["top_z"]
    if d < dp.TABLE["radius"] + 0.025 and p.z < top + margin:
        return (top + margin - p.z) ** 2 * 2500.0
    return 0.0


def model_bvh(world):
    """World-space BVH of the miniature's body (future lever excluded: hand touches it)."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    lever_objs = set(world["model"]["lever_chains"][:2])       # future lever rod + grip
    verts, polys = [], []
    for o in world["model"]["parts"]:
        if o.type != "MESH" or o in lever_objs:
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        mw = eo.matrix_world.copy()
        base = len(verts)
        verts.extend([mw @ v.co for v in me.vertices])
        polys.extend([tuple(base + i for i in p.vertices) for p in me.polygons])
        eo.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys, all_triangles=False)


def _collision_cost(m, margins, bvh):
    c = 0.0
    for name, clearance in margins:
        p = m[name]
        c += _table_penalty(p, min(clearance, 0.03))
        if bvh is not None:
            hit = bvh.find_nearest(p)
            if hit and hit[0] is not None and hit[3] < clearance:
                c += ((clearance - hit[3]) ** 2) * 40000.0
    return c


def solve_cd(cost_fn, starts, budget=6000, steps=(8.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.12, 0.06), channels=None):
    channels = channels or SOLVE_CHANNELS
    lo = [BOUNDS[k][0] for k in channels]
    hi = [BOUNDS[k][1] for k in channels]
    best_x, best, evals = None, float("inf"), 0
    for start in starts:
        x = [max(lo[i], min(hi[i], float(start.get(k, 0.0)))) for i, k in enumerate(channels)]
        cur = cost_fn(dict(zip(channels, x)))[0]
        evals += 1
        for step in steps:
            improved = True
            while improved and evals < budget:
                improved = False
                for i in range(len(x)):
                    for sgn in (1.0, -1.0):
                        y = list(x)
                        y[i] = max(lo[i], min(hi[i], y[i] + sgn * step))
                        if y[i] == x[i]:
                            continue
                        cost = cost_fn(dict(zip(channels, y)))[0]
                        evals += 1
                        if cost < cur - 1e-12:
                            x, cur, improved = y, cost, True
                            break
                        if evals >= budget:
                            break
                    if evals >= budget:
                        break
                if evals >= budget:
                    break
        if cur < best:
            best_x, best = list(x), cur
    return dict(zip(channels, best_x)), best, evals


def _round_vals(v):
    return {k: round(float(v[k]), 2) for k in SOLVE_CHANNELS}


def _reg(vals, prior, w=0.0025):
    return w * sum(((vals[k] - prior[k]) / 15.0) ** 2 for k in SOLVE_CHANNELS)


def clearance_report(m, bvh, margins):
    out = {}
    for name, clearance in margins:
        hit = bvh.find_nearest(m[name])
        out[name] = {"bvh_min_m": round(hit[3], 4) if hit and hit[0] is not None else None,
                     "clearance": clearance, "table_pen": round(_table_penalty(m[name], min(clearance, 0.03)), 5)}
    return out


def run_solver(world, ev, out_path, keep=None):
    measure = make_measure(world, ev)
    spot = Vector(dp.GLASS_SPOT)
    bvh = model_bvh(world)
    margins_glass = (("elbow", 0.045), ("forearm_mid", 0.035), ("wrist", 0.028), ("palm", 0.026), ("hand_mid", 0.014),
                     ("fingertip", 0.012))
    margins_reach = (("elbow", 0.05), ("forearm_mid", 0.04), ("wrist", 0.030), ("palm", 0.020), ("hand_mid", 0.018))

    # Glass is rigid to hand.R: keep the hand's world rotation equal to its idle
    # (upright-glass) orientation by solving hand.R analytically from the forearm.
    psy = world["rigs"]["psychologist"]
    set_pose(psy, ev.pose("psychologist", dp.SETDOWN_S, override={k: 0.0 for k in SOLVE_CHANNELS}))
    sp.update()
    w_hand_idle = psy.pose.bones["hand.R"].matrix.to_3x3().copy()
    rel_rest = (psy.data.bones["forearm.R"].matrix_local.inverted()
                @ psy.data.bones["hand.R"].matrix_local).to_3x3()
    idle_hand = ev.idle["psychologist"].get("hand.R", [0.0, 0.0, 0.0])

    def upright_wrist(arm):
        test = {k: 0.0 for k in SOLVE_CHANNELS}
        test.update(arm)
        for k in ("hand.R_rx", "hand.R_ry", "hand.R_rz"):
            test[k] = 0.0
        set_pose(psy, ev.pose("psychologist", dp.SETDOWN_S, override=test))
        sp.update()
        w_forearm = psy.pose.bones["forearm.R"].matrix.to_3x3()
        e = ((w_forearm @ rel_rest).inverted() @ w_hand_idle).to_euler("XYZ")
        return {k: round((math.degrees(e[i]) - idle_hand[i] + 180.0) % 360.0 - 180.0, 4)
                for i, k in enumerate(("hand.R_rx", "hand.R_ry", "hand.R_rz"))}

    def full_glass(arm):
        full = {k: 0.0 for k in SOLVE_CHANNELS}
        full.update(arm)
        full.update(upright_wrist(arm))
        return full

    def cost_glass(arm):
        vals = full_glass(arm)
        m = measure(vals, dp.SETDOWN_S)
        e = (m["glass_origin"] - spot).length
        up_z = m["glass_up"].z
        c = e * e * 1500.0 + (1.0 - up_z) * 10.0 + _collision_cost(m, margins_glass, bvh) + _reg(vals, PRIOR_GLASS)
        # the glass body must stay clear of the model footprint (radius 0.05 around its axis)
        dx = max(dp.MODEL["centre_x"] - 0.14 - dp.GLASS_SPOT[0], 0.0)
        dy = max(dp.MODEL["centre_y"] - 0.07 - dp.GLASS_SPOT[1], 0.0)
        gap = math.hypot(dx, dy) - 0.05
        if gap < 0.012:
            c += (0.012 - gap) ** 2 * 5000.0
        return c, {"glass_err": e, "up_z": up_z}

    def cost_reach(vals, t, prior, lock=None):
        m = measure(vals, t)
        target = dp.contact_world(dp.lever_future_rotation_deg(t), pad=True)
        e = (m["fingertip"] - target).length
        c = e * e * 2000.0 + _collision_cost(m, margins_reach, bvh) + _reg(vals, prior)
        if lock:
            c += 60.0 * sum((vals[k] - lock[k]) ** 2 for k in lock)
        return c, {"finger_err": e}

    arm_start, c_glass, n_glass = solve_cd(
        cost_glass, [PRIOR_GLASS,
                     {"spine_rx": 12, "chest_rx": 6, "upper_arm.R_rx": -20, "forearm.R_rx": 10},
                     {"spine_rx": 20, "chest_rx": 8, "upper_arm.R_rx": -35, "upper_arm.R_rz": 5, "forearm.R_rx": 20}],
        budget=7000, steps=(8.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.12, 0.06, 0.03, 0.015), channels=GLASS_CHANNELS)
    v_glass = _round_vals(full_glass(arm_start))
    t_reach = dp.LEVER["press_start_s"]
    # press: hand follows the lever arc; torso locked to the reach pose, arm re-solved every ~0.035 s
    torso = ("spine_rx", "chest_rx", "neck_rx", "neck_ry", "head_rx", "head_ry", "head_rz")
    press_times = [dp.LEVER["press_start_s"], 41.34, 41.375, 41.41, dp.LEVER["press_end_s"]]
    if keep is not None:
        # only the glass pose was re-solved: reuse the arm solutions from the previous calibration
        v_reach = keep["solved"]["reach"]
        v_press = keep["solved"]["press"]
        press_chain = keep["solved"]["press_chain"]
        c_reach = keep["solver"]["cost"]["reach"]
        press_cost = keep["solver"]["cost"]["press_chain"]
        c_press = press_cost[-1]
        n_reach, n_press = 0, 0
        print("AMS_SOLVED keeping reach/press from previous calibration", flush=True)
    else:
        v_reach, c_reach, n_reach = solve_cd(
            lambda v: cost_reach(v, t_reach, PRIOR_REACH),
            [blend_vals(v_glass, PRIOR_REACH, 0.6), PRIOR_REACH, v_glass], budget=9000,
            steps=(8.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.12, 0.06, 0.03, 0.015))
        v_reach = _round_vals(v_reach)
        press_chain = [{"t_s": press_times[0], "delta": dict(v_reach)}]
        prev = dict(v_reach)
        press_cost = [c_reach]
        press_evals = [n_reach]
        for tp in press_times[1:]:
            lock = {k: v_reach[k] for k in torso}
            sol, cp, np_ = solve_cd(lambda v, tp=tp, lock=lock: cost_reach(v, tp, PRIOR_PRESS, lock=lock),
                                    [prev, v_reach], budget=3500, steps=(6.0, 3.0, 1.5, 0.75, 0.4, 0.2, 0.1, 0.05, 0.025))
            sol = _round_vals(sol)
            for k in torso:
                sol[k] = v_reach[k]
            press_chain.append({"t_s": tp, "delta": sol})
            prev = sol
            press_cost.append(cp)
            press_evals.append(np_)
        v_press = {k: press_chain[-1]["delta"][k] for k in SOLVE_CHANNELS}
        c_press, n_press = press_cost[-1], sum(press_evals)
    print("AMS_SOLVED " + json.dumps({"glass": v_glass, "reach": v_reach, "press": v_press,
                                      "cost": [round(c_glass, 5), round(c_reach, 5), round(c_press, 5)]}), flush=True)
    press_angles = [(p["t_s"], round(dp.lever_future_rotation_deg(p["t_s"]), 2)) for p in press_chain]
    print("AMS_PRESS_ARC " + json.dumps(press_angles), flush=True)

    # ---- calibrated key list for the Psychologist (replaces A06/A07 psychologist keys)
    glass = v_glass
    v_start = _round_vals(blend_vals({k: 0.0 for k in SOLVE_CHANNELS}, v_glass, 0.30))
    v_release = dict(v_glass)
    v_release["forearm.R_rx"] = round(v_glass["forearm.R_rx"] + 5.0, 2)
    v_release["hand.R_rx"] = round(v_glass["hand.R_rx"] - 7.0, 2)
    arm_ch = ["upper_arm.R_rx", "upper_arm.R_ry", "upper_arm.R_rz", "forearm.R_rx", "hand.R_rx", "hand.R_ry", "hand.R_rz"]

    def with_offsets(base, offs):
        d = dict(base)
        for k, v in offs.items():
            d[k] = round(base.get(k, 0.0) + v, 2)
        return d

    flinch = with_offsets(v_press, {"spine_rx": -3.0, "chest_rx": -1.0, "neck_rx": -2.0,
                                    "head_rx": -5.0, "head_ry": 0.0, "head_rz": 0.0})
    watch = with_offsets(flinch, {"head_ry": 2.0, "head_rx": 1.0})
    withdraw = {k: round(0.40 * v_press[k], 2) for k in SOLVE_CHANNELS}
    withdraw.update({"spine_rx": round(0.40 * v_press["spine_rx"] + 3.0, 2),
                     "chest_rx": round(0.40 * v_press["chest_rx"] + 1.0, 2), "neck_rx": 0.0, "neck_ry": 0.0,
                     "head_rx": round(0.40 * v_press["head_rx"] - 2.0, 2), "head_ry": 1.0, "head_rz": -1.0})
    for k in arm_ch:
        withdraw[k] = round(0.40 * v_press[k], 2)
    peer = {k: 0.0 for k in SOLVE_CHANNELS}
    peer.update({"spine_rx": 9.0, "chest_rx": 3.0, "neck_rx": 4.0, "neck_ry": 0.0,
                 "head_rx": 13.0, "head_ry": 1.0, "head_rz": -4.0})
    for k in arm_ch:
        peer[k] = round(0.08 * v_press[k], 2)
    rest = {k: 0.0 for k in SOLVE_CHANNELS}
    rest.update({"spine_rx": 2.0, "head_rx": 4.0, "head_ry": 2.0})

    keys = [
        {"cue": "A06", "t_s": 35.10, "ease_s": 0.5, "delta": {"head_ry": 3.0, "head_rx": -2.0}},
        {"cue": "A06", "t_s": 37.00, "ease_s": 0.3, "delta": {"head_ry": 0.0, "head_rx": 3.0}},
        {"cue": "A06", "t_s": 37.35, "ease_s": 0.45, "delta": v_start},
        {"cue": "A06", "t_s": 38.15, "ease_s": 0.80, "delta": glass},
        {"cue": "A06", "t_s": 38.60, "ease_s": 0.35, "delta": v_release},
        {"cue": "A06", "t_s": 39.70, "ease_s": 1.00, "delta": v_reach},
        {"cue": "A06", "t_s": 40.40, "ease_s": 0.30, "delta": v_reach},
        {"cue": "A06", "t_s": 40.90, "ease_s": 0.25, "delta": v_reach},
        {"cue": "A07", "t_s": 41.00, "ease_s": 0.15, "delta": v_reach},
        {"cue": "A07", "t_s": 41.22, "ease_s": 0.15, "delta": v_reach},
        {"cue": "A07", "t_s": 41.30, "ease_s": 0.08, "delta": v_reach},
    ]
    prev_t = 41.30
    for p in press_chain[1:]:
        keys.append({"cue": "A07", "t_s": p["t_s"], "ease_s": round(p["t_s"] - prev_t, 4), "delta": p["delta"]})
        prev_t = p["t_s"]
    keys += [
        {"cue": "A07", "t_s": 41.65, "ease_s": 0.20, "delta": flinch},
        {"cue": "A07", "t_s": 42.30, "ease_s": 0.50, "delta": watch},
        {"cue": "A07", "t_s": 44.30, "ease_s": 0.40, "delta": watch},
        {"cue": "A07", "t_s": 44.90, "ease_s": 0.60, "delta": withdraw},
        {"cue": "A07", "t_s": 45.40, "ease_s": 0.55, "delta": peer},
        {"cue": "A07", "t_s": 46.00, "ease_s": 0.45, "delta": rest},
        {"cue": "A07", "t_s": 46.20, "ease_s": 0.20, "delta": rest},
    ]
    data = {
        "schema": 1, "test": "psychologist_glass_setdown_and_lever_contact_calibration",
        "replaced_cues": ["A06", "A07"], "replaced_target": "psychologist",
        "targets": {
            "glass_spot_m": list(dp.GLASS_SPOT), "glass_grip_z_m": world["glass_grip"],
            "lever_pivot_future_local_m": list(dp.LEVER["pivot_future"]),
            "press_s": [dp.LEVER["press_start_s"], dp.LEVER["press_end_s"]], "press_deg": dp.LEVER["press_deg"],
            "pad_offset": list(dp.PAD_OFFSET),
        },
        "solved": {"glass_down": glass, "reach": v_reach, "press": v_press, "press_chain": press_chain,
                   "press_angles_deg": [a for _, a in press_angles]},
        "solver": {"cost": {"glass": round(c_glass, 5), "reach": round(c_reach, 5), "press_end": round(c_press, 5),
                            "press_chain": [round(c, 5) for c in press_cost]},
                   "evals": [n_glass, n_reach, n_press]},
        "psychologist_keys": keys,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


# ---------------------------------------------------------------- contact metrics
def contact_metrics(world, ev):
    t_check = [36.5, 37.2, 37.6, 37.95, 38.15, 38.5, 39.2, 39.7, 40.4, 40.9, 41.10, 41.22, 41.32, 41.34, 41.375,
               41.41, 41.45, 41.60, 42.30, 44.30, 44.90, 45.40, 46.10]
    rows = []
    psy = world["rigs"]["psychologist"]
    glass = world["glasses"]["psychologist"]
    spot = Vector(dp.GLASS_SPOT)
    for t in t_check:
        f = time_frame(t)
        tt = frame_time(f)
        set_pose(psy, ev.pose("psychologist", tt))
        sp.update()
        g = glass.matrix_world
        up = (g.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        finger = sp.bone_point(psy, "hand.R", 1.0, tail=True)
        ang = dp.lever_future_rotation_deg(tt)
        target = dp.contact_world(ang, pad=True)
        rows.append({
            "t_s": round(tt, 3), "frame": f, "glass_in_hand": tt < dp.SETDOWN_S,
            "glass_origin_m": [round(v, 4) for v in g.translation],
            "glass_foot_minus_table_m": round(g.translation.z - dp.TABLE["top_z"], 4),
            "glass_xy_err_vs_spot_m": round(math.hypot(g.translation.x - spot.x, g.translation.y - spot.y), 4),
            "glass_up_z": round(up.z, 4),
            "lever_deg": round(ang, 2),
            "fingertip_m": [round(v, 4) for v in finger],
            "finger_to_handle_m": round((finger - target).length, 4),
        })
    return rows


def prop_metrics(world):
    """Measured geometry of the new props (world space, rest pose at frame 1)."""
    dg = bpy.context.evaluated_depsgraph_get()

    def bbox(objs):
        lo = [1e9] * 3
        hi = [-1e9] * 3
        n = 0
        for o in objs:
            if o.type != "MESH":
                continue
            eo = o.evaluated_get(dg)
            me = eo.to_mesh()
            mw = eo.matrix_world
            for v in me.vertices:
                p = mw @ v.co
                for i in range(3):
                    lo[i] = min(lo[i], p[i])
                    hi[i] = max(hi[i], p[i])
                n += 1
            eo.to_mesh_clear()
        return {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi],
                "size": [round(hi[i] - lo[i], 4) for i in range(3)], "verts": n}

    model_mesh = [o for o in world["model"]["parts"] if o.type == "MESH"]
    table_mesh = [o for o in world["table"]["parts"] if o.type == "MESH"]
    lever_only = list(world["model"]["lever_chains"])
    mb = bbox(model_mesh)
    tb = bbox(table_mesh)
    lb = bbox(lever_only)
    rest = dp.contact_world(0.0, pad=True)
    pressed = dp.contact_world(dp.LEVER["press_deg"], pad=True)
    return {
        "model": {"bbox": mb, "mesh_parts": len(model_mesh),
                  "part_names": sorted({o.name.split(".")[0] for o in model_mesh}),
                  "materials": sorted({m.name for o in model_mesh for m in o.data.materials if m}),
                  "sits_on_table_gap_m": round(mb["min"][2] - dp.TABLE["top_z"], 4)},
        "table": {"bbox": tb, "mesh_parts": len(table_mesh), "top_z_m": dp.TABLE["top_z"],
                  "top_radius_m": dp.TABLE["radius"], "baize_radius_m": dp.TABLE["baize_radius"]},
        "lever": {"bbox": lb, "pivot_local_m": list(dp.LEVER["pivot_future"]),
                  "arm_length_m": round(math.sqrt(sum(v * v for v in dp.LEVER["arm_vec"])), 4),
                  "press_deg": dp.LEVER["press_deg"], "press_window_s": [dp.LEVER["press_start_s"], dp.LEVER["press_end_s"]],
                  "contact_rest_world_m": [round(v, 4) for v in rest],
                  "contact_pressed_world_m": [round(v, 4) for v in pressed],
                  "pad_travel_m": round((pressed - rest).length, 4)},
        "spin": dict(dp.SPIN, total_deg=round(360.0 * dp.SPIN["turns"], 1)),
        "ghost_alpha_samples": {f"{t:.2f}": round(dp.ghost_alpha(t), 3) for t in (41.4, 42.3, 42.6, 42.9, 43.1, 43.3, 43.5)},
    }


GLASS_PROFILE = [  # (z above glass foot, radius) matching the approved lathe glass in build_seated_previz.py
    (0.0, 0.002), (0.004, 0.045), (0.012, 0.008), (0.08, 0.008), (0.11, 0.040), (0.16, 0.050), (0.215, 0.048),
]


def glass_radius(dz):
    if dz <= 0.0 or dz >= 0.215:
        return 0.0
    for (z0, r0), (z1, r1) in zip(GLASS_PROFILE, GLASS_PROFILE[1:]):
        if dz <= z1:
            return r0 + (r1 - r0) * (dz - z0) / (z1 - z0)
    return 0.05


def glass_clearance(p, gx, gy, top):
    """Signed clearance of a point to the standing glass surface (lathe profile)."""
    dz = p.z - top
    r = math.hypot(p.x - gx, p.y - gy)
    if dz < 0.0:
        return -math.hypot(max(r - 0.045, 0.0), dz)
    if dz > 0.215:
        return math.hypot(max(r - 0.05, 0.0), dz - 0.215)
    return r - glass_radius(dz)


def trajectory_metrics(world, ev):
    """Frame-by-frame hand checks 38.2-41.45 s (release -> reach -> press)."""
    bvh = model_bvh(world)
    measure = make_measure(world, ev)
    gx, gy = dp.GLASS_SPOT[0], dp.GLASS_SPOT[1]
    top = dp.TABLE["top_z"]
    samples = ("elbow", "forearm_mid", "wrist", "palm", "hand_mid", "fingertip")
    f0, f1 = time_frame(38.2), time_frame(41.45)
    f_release = time_frame(38.70)            # glass released, hand lifting away
    worst = {"model": (1e9, None, None), "glass": (1e9, None, None), "table": (1e9, None, None),
             "finger": (0.0, None, None), "hold_table": (1e9, None, None), "hold_glass": (1e9, None, None)}
    for f in range(f0, f1 + 1):
        t = frame_time(f)
        m = measure({}, t)
        for name in samples:
            p = m[name]
            hit = bvh.find_nearest(p)                       # model body (future lever excluded)
            if hit and hit[0] is not None and hit[3] < worst["model"][0]:
                worst["model"] = (hit[3], t, name)
            gc = glass_clearance(p, gx, gy, top)
            if f >= f_release:
                if gc < worst["glass"][0]:
                    worst["glass"] = (gc, t, name)
            elif gc < worst["hold_glass"][0]:
                worst["hold_glass"] = (gc, t, name)
            if math.hypot(p.x - dp.TABLE["x"], p.y - dp.TABLE["y"]) < dp.TABLE["radius"] + 0.02:
                dz = p.z - top
                if f >= f_release:
                    if dz < worst["table"][0]:
                        worst["table"] = (dz, t, name)
                elif dz < worst["hold_table"][0]:
                    worst["hold_table"] = (dz, t, name)
        if t >= 40.9:
            err = (m["fingertip"] - dp.contact_world(dp.lever_future_rotation_deg(t), pad=True)).length
            if err > worst["finger"][0]:
                worst["finger"] = (err, t, "fingertip")
    return {
        "window_s": [round(frame_time(f0), 3), round(frame_time(f1), 3)],
        "release_complete_s": round(frame_time(f_release), 3),
        "samples": list(samples),
        "min_hand_to_model_body_clearance_m": round(worst["model"][0], 4),
        "min_hand_to_model_at_s": round(worst["model"][1] or 0, 3), "min_hand_to_model_part": worst["model"][2],
        "min_hand_to_static_glass_clearance_m_after_release": round(worst["glass"][0], 4),
        "min_hand_to_glass_at_s": round(worst["glass"][1] or 0, 3), "min_hand_to_glass_part": worst["glass"][2],
        "min_hand_height_above_table_top_m_after_release": round(worst["table"][0], 4),
        "min_hand_height_at_s": round(worst["table"][1] or 0, 3), "min_hand_height_part": worst["table"][2],
        "hold_phase_min_height_above_table_top_m": round(worst["hold_table"][0], 4),
        "hold_phase_min_height_at_s": round(worst["hold_table"][1] or 0, 3),
        "hold_phase_min_glass_clearance_m": round(worst["hold_glass"][0], 4),
        "max_fingertip_to_handle_error_m_during_press": round(worst["finger"][0], 4),
        "max_finger_error_at_s": round(worst["finger"][1] or 0, 3),
    }


# ---------------------------------------------------------------- baking
def write_action(id_block, name, channels, frames, interp=1):
    ad = id_block.animation_data_create()
    act = ad.action
    if act is None:
        act = bpy.data.actions.new(name)
        ad.action = act
    for (data_path, index), values in channels.items():
        old = act.fcurves.find(data_path, index=index)
        if old is not None:
            act.fcurves.remove(old)          # re-bake replaces, never duplicates
        fc = act.fcurves.new(data_path, index=index)
        n = len(frames)
        fc.keyframe_points.add(n)
        co = [0.0] * (2 * n)
        co[0::2] = [float(f) for f in frames]
        co[1::2] = [float(v) for v in values]
        fc.keyframe_points.foreach_set("co", co)
        fc.keyframe_points.foreach_set("interpolation", [interp] * n)
        fc.update()
    return act


def bake_animation(world, ev):
    frames = list(range(1, END_FRAME + 1))
    times = [frame_time(f) for f in frames]
    baked = {}
    for cid in sp.CAST_ORDER:
        rig = world["rigs"][cid]
        samples = [ev.pose(cid, t) for t in times]
        bones = sorted({b for s in samples for b in s})
        channels = {}
        for bone in bones:
            for axis in range(3):
                vals = [math.radians(s.get(bone, [0.0, 0.0, 0.0])[axis]) for s in samples]
                if max(vals) - min(vals) > 1e-7:
                    channels[(f'pose.bones["{bone}"].rotation_euler', axis)] = vals
        write_action(rig, f"{cid}_DemoAction", channels, frames)
        baked[cid] = len(channels)
    cam = world["cam"]
    cam_samples = [world["camera_plan"].state(t) for t in times]
    cam_loc, cam_rot, cam_lens = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}, []
    for t, (sid, loc, look, lens) in zip(times, cam_samples):
        world["cam"].data.lens = lens
        sp.look_at(cam, loc, look)
        for j in range(3):
            cam_loc[j].append(float(cam.location[j]))
            cam_rot[j].append(float(cam.rotation_euler[j]))
        cam_lens.append(lens)
    write_action(cam, "MainCam_DemoAction",
                 {("location", j): cam_loc[j] for j in range(3)} |
                 {("rotation_euler", j): cam_rot[j] for j in range(3)}, frames)
    write_action(cam.data, "MainCamData_DemoAction", {("lens", 0): cam_lens}, frames)

    # props
    write_action(world["model"]["lever_future"], "LeverFuture_Action",
                 {("rotation_euler", 0): [math.radians(dp.lever_future_rotation_deg(t)) for t in times]}, frames)
    write_action(world["model"]["root"], "ModelSpin_Action",
                 {("rotation_euler", 2): [math.radians(dp.spin_deg(t)) for t in times]}, frames)
    for mat in world["model"]["ghost_materials"]:
        base = 0.82 if mat.name.startswith("demo_crystal") else 1.0
        vals = [dp.ghost_alpha(t, base) for t in times]
        write_action(mat.node_tree, f"{mat.name}_GhostAction",
                     {(f'nodes["GhostAlpha"].outputs[0].default_value', 0): vals}, frames)

    # visibility switches (constant)
    def hide_curve(objs, visible_until_inclusive):
        f_last = visible_until_inclusive
        fr = [1, f_last, f_last + 1, END_FRAME]
        for o in objs:
            vals = [0.0, 0.0, 1.0, 1.0]
            write_action(o, f"{o.name}_HideAction", {("hide_render", 0): vals, ("hide_viewport", 0): vals}, fr, interp=0)

    gone_start_frame = time_frame(dp.GONE_S)          # first frame with t >= GONE_S
    hide_curve([world["model"]["root"], world["model"]["lever_future"], world["model"]["lever_reverse"]]
               + world["model"]["parts"], gone_start_frame - 1)
    swap_frame = time_frame(dp.SETDOWN_S)
    for o in (world["glasses"]["psychologist"], world["glass_table"]):
        fr = [1, swap_frame - 1, swap_frame, END_FRAME]
        first_visible = o is world["glass_table"]
        vals = [1.0, 1.0, 0.0, 0.0] if first_visible else [0.0, 0.0, 1.0, 1.0]
        write_action(o, f"{o.name}_SwapAction", {("hide_render", 0): vals, ("hide_viewport", 0): vals}, fr, interp=0)
    world["scene"].frame_set(1)
    sp.update()
    return {"frames": END_FRAME, "rig_channels": baked, "gone_from_frame": gone_start_frame,
            "glass_swap_frame": swap_frame}


# ---------------------------------------------------------------- rendering
def render_stills(world, ev, stills, out_dir, report_log):
    scene = world["scene"]
    cam = world["cam"]
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for shot, t_req, label in stills:
        frame = time_frame(t_req)
        t = apply_time(world, ev, frame, manual=True)
        shot_now = world["camera_plan"].state(t)[0]
        path = out_dir / f"{shot}_{t:05.2f}.png"
        tmp = path.with_name(path.stem + ".__rendering.png")
        if tmp.exists():
            tmp.unlink()
        scene.render.filepath = str(tmp)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = round(time.time() - t0, 2)
        if not tmp.is_file():
            raise RuntimeError(f"render produced no file: {tmp}")
        os.replace(tmp, path)
        print(f"AMS_RENDER {path.name} {dt}s", flush=True)
        manifest.append({"shot": shot, "shot_at_frame": shot_now, "t_s": round(t, 4), "frame": frame,
                         "file": path.name, "label": label, "seconds": dt})
    return manifest


# ---------------------------------------------------------------- main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["solve", "probe", "diag", "render"], default="render")
    ap.add_argument("--samples", type=int, default=6)
    ap.add_argument("--res", default="360x640")
    ap.add_argument("--only", default="", help="comma list of shot ids to render (default all in STILLS)")
    ap.add_argument("--out", default=str(DEMO))
    ap.add_argument("--no-calibration", action="store_true")
    ap.add_argument("--no-bake", action="store_true")
    ap.add_argument("--cal", default="", help="calibration json (default: <out>/pose_calibration.json)")
    ap.add_argument("--still-dir", default="", help="stills directory (default: <out>/stills)")
    ap.add_argument("--times", default="", help="comma list of times (s) to render instead of STILLS (debug)")
    ap.add_argument("--resolve", choices=["all", "glass"], default="all",
                    help="solve: 'glass' re-solves only the glass set-down and keeps reach/press from the existing calibration")
    args = ap.parse_args(argv)
    out_dir = Path(args.out).resolve()
    cal_path = Path(args.cal).resolve() if args.cal else out_dir / "pose_calibration.json"
    still_dir = Path(args.still_dir).resolve() if args.still_dir else out_dir / "stills"

    world = build_world(args)
    world["build_seconds"] = round(time.time() - world["t0"], 2)
    print(f"AMS_DEMO built room+cast+props in {world['build_seconds']}s", flush=True)

    cal = None
    if not args.no_calibration and cal_path.is_file():
        cal = json.loads(cal_path.read_text(encoding="utf-8"))
    if args.mode == "solve":
        ev0 = CueEvaluator(world["cues"], sp.CAST_ORDER, calibration=None)
        keep = None
        if args.resolve == "glass" and cal_path.is_file():
            keep = json.loads(cal_path.read_text(encoding="utf-8"))
        cal = run_solver(world, ev0, cal_path, keep=keep)
        print("AMS_DEMO solved " + json.dumps(cal["solver"]), flush=True)
        ev = CueEvaluator(world["cues"], sp.CAST_ORDER, calibration=cal)
        rows = contact_metrics(world, ev)
        cal["contact_metrics"] = rows
        cal_path.write_text(json.dumps(cal, indent=2) + "\n", encoding="utf-8")
        for r in rows:
            print(f"AMS_CONTACT t={r['t_s']:.2f} f={r['frame']} glass_xy_err={r['glass_xy_err_vs_spot_m']} "
                  f"foot_z={r['glass_foot_minus_table_m']} up_z={r['glass_up_z']} lever={r['lever_deg']} "
                  f"finger_err={r['finger_to_handle_m']}", flush=True)
        return

    ev = CueEvaluator(world["cues"], sp.CAST_ORDER, calibration=cal)
    if args.mode == "diag":
        bvh = model_bvh(world)
        measure = make_measure(world, ev)
        margins = (("elbow", 0.05), ("forearm_mid", 0.04), ("wrist", 0.032), ("palm", 0.028), ("hand_mid", 0.024),
                   ("fingertip", 0.012))
        for label, t in (("glass", dp.SETDOWN_S), ("reach", dp.LEVER["press_start_s"] - 0.10),
                         ("press", dp.LEVER["press_end_s"])):
            vals = cal["solved"]["glass_down" if label == "glass" else label]
            m = measure(vals, t)
            d = {"label": label, "clearance": clearance_report(m, bvh, margins)}
            if label == "glass":
                d.update({"origin": [round(v, 4) for v in m["glass_origin"]],
                          "err": round((m["glass_origin"] - Vector(dp.GLASS_SPOT)).length, 4),
                          "up_z": round(m["glass_up"].z, 4)})
            else:
                tgt = dp.contact_world(dp.lever_future_rotation_deg(t), pad=True)
                d.update({"fingertip": [round(v, 4) for v in m["fingertip"]],
                          "target": [round(v, 4) for v in tgt],
                          "err": round((m["fingertip"] - tgt).length, 4)})
            print("AMS_DIAG " + json.dumps(d), flush=True)
        return
    rows = contact_metrics(world, ev)
    worst = max(r["finger_to_handle_m"] for r in rows if 41.1 <= r["t_s"] <= 41.6)
    glass_row = next(r for r in rows if abs(r["t_s"] - 38.15) < 0.03)

    report = {
        "schema": 1, "test": "miniature_time_machine_demo_previz",
        "status": "probe" if args.mode == "probe" else "rendered_for_review",
        "blender": bpy.app.version_string,
        "shots_in_scope": SHOT_IDS, "time_range_s": [0.0, END_S], "frames": [1, END_FRAME], "fps": FPS,
        "calibration_used": bool(cal),
        "props": {
            "table": dp.TABLE, "model": dp.MODEL, "lever": dp.LEVER, "pad_offset": dp.PAD_OFFSET,
            "spin": dp.SPIN, "ghost": dp.GHOST, "glass_spot": list(dp.GLASS_SPOT), "setdown_s": dp.SETDOWN_S,
        },
        "contact_metrics": rows,
        "contact_summary": {
            "press_window_max_finger_error_m": worst,
            "glass_down_xy_err_m": glass_row["glass_xy_err_vs_spot_m"],
            "glass_down_foot_minus_table_m": glass_row["glass_foot_minus_table_m"],
            "glass_down_up_z": glass_row["glass_up_z"],
        },
        "props_measured": prop_metrics(world),
        "trajectory": trajectory_metrics(world, ev),
    }
    if args.mode == "probe":
        (out_dir / "demo_report_probe.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("AMS_DEMO_PROBE " + json.dumps({"contact": report["contact_summary"], "trajectory": report["trajectory"]}),
              flush=True)
        return

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    if args.times:
        stills = []
        for txt in args.times.split(","):
            tt = float(txt)
            sid = world["camera_plan"].state(tt)[0]
            stills.append((sid, tt, f"quick check t={tt:.2f}"))
    else:
        stills = [s for s in STILLS if not only or s[0] in only]
    manifest = render_stills(world, ev, stills, still_dir, {})
    report["stills"] = manifest
    if not args.no_bake:
        report["bake"] = bake_animation(world, ev)
        blend_path = out_dir / "demo_previz.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        report["blend"] = {"path": str(blend_path).replace("\\", "/"), "bytes": blend_path.stat().st_size}
    hashes_after = sp.protected_hashes()
    report["protected_files_unchanged"] = world["hashes_before"] == hashes_after
    report["protected_file_count"] = len(hashes_after)
    report["render"] = {"samples": args.samples, "resolution": [world["width"], world["height"]],
                        "engine": world["scene"].render.engine}
    report["build_seconds"] = world["build_seconds"]
    report["wall_seconds"] = round(time.time() - world["t0"], 2)
    (out_dir / "demo_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("AMS_DEMO_DONE " + json.dumps({"stills": len(manifest), "bake": report.get("bake", {}).get("frames"),
                                        "protected_unchanged": report["protected_files_unchanged"],
                                        "wall_s": report["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
