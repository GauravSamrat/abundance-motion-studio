"""Six-character seated previz + held-glass calibration (Time Machine Ch1).

Run inside Blender 4.2.18 LTS headless:

    blender -b --factory-startup --python-exit-code 1 -P build_seated_previz.py -- ^
        --out <dir> [--probe] [--samples 8]

What it does (nothing approved is written):
  1. Builds the approved Drawing Room with assets/background/build_scene.py +
     scene_config.json, overriding visibility.side_tables=false in memory only,
     then calls the approved build_chair() twice for chair_center_left and
     chair_center_right (character_placements.json).
  2. Appends the six saved CHARACTER collections (read-only), rigs each with the
     existing integration/tt_rig.py armature + weights, applies seated_base plus
     the seated_glass_R hold, and calibrates each root Z so the boots rest on
     the rug top (z = 0.020 m).
  3. Builds one rigid glass prop per sitter from the approved side-table glass
     geometry (lathe/box calls only, new code lives here) and bone-parents it to
     hand.R.  No approved file is edited.
  4. Measures placement, grounding, hand/glass position and glass-to-torso
     clearance for every sitter; optionally renders the master silhouette and
     one isolated close-up per sitter into <out>/stills.
  5. Writes <out>/calibration.json and saves <out>/seated_previz.blend.

Options: --out DIR, --probe (no renders / no .blend), --samples N, --res WxH,
--keep-cane (leave Filby's Cane accessory visible; default hidden, see report).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE.parent
PROJ = PROD.parent
REPO = PROJ.parents[2]
CHAR_DIR = PROJ / "characters"
BG_DIR = PROJ / "assets" / "background"
INTEG = PROJ / "integration"
for _p in (INTEG, CHAR_DIR / "generator"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import bpy  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

import params  # noqa: E402
import tt_rig  # noqa: E402

GROUND_Z = 0.020            # rug top, same as the feasibility test
HIP_LOCAL_Y = 0.085         # rig root offset from chair origin (pre-scale)
START_ROOT_Z = -0.386       # same starting height as the feasibility test
SEAT_TOP_LOCAL = 0.43 + 0.17 / 2.0
GLASS_HEIGHT = 0.215
GLASS_BOWL_RADIUS = 0.05
GLASS_STEM_GRIP_Z = 0.055   # stem height where the palm closes on the glass

CAST_ORDER = ["time_traveller", "filby", "psychologist", "narrator", "editor", "medical_man"]
PRESET_DIR_NAME = {
    "time_traveller": "time_traveller",
    "filby": "shorter_adult_male",
    "psychologist": "thin_adult_male",
    "narrator": "master_human",
    "editor": "heart_face_inventor",
    "medical_man": "heavy_adult_male",
}

# Planned seated_glass_R deltas (animation_cues.json); per-cast calibration
# adjustments found from the probe measurements are listed here as extra deltas
# on top of them: {bone: [dx, dy, dz]} in degrees, plus glass grip offsets.
HOLD_TUNING = {}

# Per-cast seated variants so the six guests do not sit in one identical pose.
#   pose_delta  : degrees added to seated_base + seated_glass_R (bones absent from
#                 the base pose start at 0, so entries there are absolute)
#   legs        : absolute thigh/shin flexion; shin = -thigh keeps the sole flat
#   root_yaw_offset_deg, seat_shift_local_m : small turn / shift on the chair
#   hold        : how the right hand carries the glass (grip height on the glass
#                 axis, palm offset in hand-local metres, world tilt at rest)
SEATED_VARIANTS = {
    "time_traveller": {
        "label": "host_leaning_in_open_hand",
        "pose_delta": {
            "spine": [7.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0],
            "neck": [2.0, -4.0, 0.0], "head": [3.0, -10.0, 2.0],
            "upper_arm.L": [-16.0, 0.0, 12.0], "forearm.L": [-8.0, 0.0, 0.0], "hand.L": [-10.0, 0.0, 0.0],
            "upper_arm.R": [-4.0, 0.0, 2.0], "forearm.R": [-10.0, 0.0, 0.0], "hand.R": [-4.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -84.0, "thigh.R": -84.0, "shin.L": 84.0, "shin.R": 84.0},
        "root_yaw_offset_deg": -4.0, "seat_shift_local_m": [-0.02, -0.02],
        "hold": {"type": "stem_high", "grip_z_m": 0.055, "palm_offset_local_m": [0.0, 0.0, 0.0], "tilt_deg": [0.0, 0.0, 0.0]},
    },
    "filby": {
        "label": "sceptic_leaning_back_armrest",
        "pose_delta": {
            "spine": [-5.0, 0.0, 0.0], "chest": [-2.0, 0.0, 0.0],
            "neck": [-1.0, 6.0, 0.0], "head": [-3.0, 16.0, 3.0],
            "upper_arm.L": [4.0, 0.0, 6.0], "forearm.L": [18.0, 0.0, 0.0], "hand.L": [4.0, 0.0, 0.0],
            "upper_arm.R": [-4.0, 0.0, 3.0], "forearm.R": [-16.0, 0.0, 0.0], "hand.R": [-6.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -86.0, "thigh.R": -86.0, "shin.L": 86.0, "shin.R": 86.0},
        "root_yaw_offset_deg": 6.0, "seat_shift_local_m": [0.02, 0.02],
        "hold": {"type": "bowl_side", "grip_z_m": 0.110, "palm_offset_local_m": [0.030, 0.0, 0.0], "tilt_deg": [0.0, 0.0, 0.0]},
    },
    "psychologist": {
        "label": "eager_leaning_forward_stem_low",
        "pose_delta": {
            "spine": [6.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0],
            "neck": [2.0, 5.0, 0.0], "head": [4.0, 12.0, -2.0],
            "upper_arm.L": [-2.0, 0.0, 8.0], "forearm.L": [-4.0, 0.0, 0.0], "hand.L": [2.0, 0.0, 0.0],
            "upper_arm.R": [2.0, 0.0, 0.0], "forearm.R": [12.0, 0.0, 0.0], "hand.R": [2.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -88.0, "thigh.R": -88.0, "shin.L": 88.0, "shin.R": 88.0},
        "root_yaw_offset_deg": 4.0, "seat_shift_local_m": [0.015, -0.025],
        "hold": {"type": "stem_low", "grip_z_m": 0.055, "palm_offset_local_m": [0.0, 0.0, 0.0], "tilt_deg": [0.0, 0.0, 0.0]},
    },
    "narrator": {
        "label": "observer_relaxed_base_cradle",
        "pose_delta": {
            "spine": [-4.0, 0.0, 0.0], "chest": [-2.0, 0.0, 0.0],
            "neck": [1.0, 6.0, 0.0], "head": [1.0, 14.0, -3.0],
            "upper_arm.L": [4.0, 0.0, 8.0], "forearm.L": [16.0, 0.0, 0.0], "hand.L": [4.0, 0.0, 0.0],
            "upper_arm.R": [3.0, 0.0, 0.0], "forearm.R": [14.0, 0.0, 0.0], "hand.R": [0.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -87.0, "thigh.R": -87.0, "shin.L": 87.0, "shin.R": 87.0},
        "root_yaw_offset_deg": 5.0, "seat_shift_local_m": [-0.015, 0.015],
        "hold": {"type": "base_cradle", "grip_z_m": 0.006, "palm_offset_local_m": [0.0, 0.0, 0.0], "tilt_deg": [2.0, 0.0, 0.0]},
    },
    "editor": {
        "label": "elder_peering_bowl_side_low_tilted",
        "pose_delta": {
            "spine": [8.0, 0.0, 0.0], "chest": [4.0, 0.0, 0.0],
            "neck": [2.0, 4.0, 0.0], "head": [3.0, 10.0, -4.0],
            "upper_arm.L": [-6.0, 0.0, 12.0], "forearm.L": [-10.0, 0.0, 0.0], "hand.L": [-4.0, 0.0, 0.0],
            "upper_arm.R": [-2.0, 0.0, 1.0], "forearm.R": [-12.0, 0.0, 0.0], "hand.R": [-4.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -86.0, "thigh.R": -86.0, "shin.L": 86.0, "shin.R": 86.0},
        "root_yaw_offset_deg": 4.0, "seat_shift_local_m": [0.0, -0.02],
        "hold": {"type": "bowl_side", "grip_z_m": 0.105, "palm_offset_local_m": [0.028, 0.0, 0.0], "tilt_deg": [-5.0, 0.0, 0.0]},
    },
    "medical_man": {
        "label": "stout_upright_stem_high",
        "pose_delta": {
            "spine": [-2.0, 0.0, 0.0], "chest": [0.0, 0.0, 0.0],
            "neck": [0.0, -6.0, 0.0], "head": [-1.0, -14.0, -2.0],
            "upper_arm.L": [2.0, 0.0, 12.0], "forearm.L": [4.0, 0.0, 0.0], "hand.L": [2.0, 0.0, 0.0],
            "upper_arm.R": [-6.0, 0.0, 2.0], "forearm.R": [-20.0, 0.0, 0.0], "hand.R": [-6.0, 0.0, 0.0],
        },
        "legs": {"thigh.L": -85.0, "thigh.R": -85.0, "shin.L": 85.0, "shin.R": 85.0},
        "root_yaw_offset_deg": -5.0, "seat_shift_local_m": [-0.01, 0.01],
        "hold": {"type": "stem_high", "grip_z_m": 0.055, "palm_offset_local_m": [0.0, 0.0, 0.0], "tilt_deg": [0.0, 0.0, 0.0]},
    },
}

# Isolated close-up camera per sitter: (view_yaw_deg, distance_m, dz_m, lens_mm).
# The camera stands on the sitter's facing side; rear sitters are viewed from a
# little higher so the inner-arc chairs never block the sightline.
CLOSEUP = {
    "time_traveller": (-52.0, 1.85, 0.10, 50.0),
    "filby": (52.0, 1.85, 0.10, 50.0),
    "psychologist": (14.0, 1.85, 0.10, 50.0),
    "narrator": (-14.0, 1.85, 0.10, 50.0),
    "editor": (6.0, 1.70, 0.72, 50.0),
    "medical_man": (0.0, 1.60, 0.58, 50.0),
}
CLOSEUP_LENS_FALLBACK = 50.0


def rel(path):
    path = Path(path).resolve()
    try:
        return str(path.relative_to(REPO)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def protected_hashes():
    files = []
    for preset in sorted(set(PRESET_DIR_NAME.values())):
        base = CHAR_DIR / "assets" / preset
        files += [base / f"{preset}.blend", base / f"{preset}.glb", base / "build_info.json"]
        files.append(CHAR_DIR / "presets" / f"{preset}.json")
    files += sorted((CHAR_DIR / "generator").glob("*.py"))
    files += [
        BG_DIR / "build_scene.py", BG_DIR / "scene_config.json", BG_DIR / "README.md",
        INTEG / "tt_rig.py", INTEG / "tt_motion.py", INTEG / "build_integration.py",
        INTEG / "output" / "time_traveller_room_test.blend",
        PROD / "feasibility" / "sitting_feasibility.json",
        PROD / "feasibility" / "time_traveller_sitting_front_right.png",
    ]
    return {rel(p): sha256(p) for p in files if p.is_file()}


def load_background_module():
    spec = importlib.util.spec_from_file_location("ams_bg_build_scene_previz", BG_DIR / "build_scene.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def update():
    bpy.context.view_layer.update()


def world_verts(obj, evaluated=True):
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world.copy()
        vs = [mw @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        return vs
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def z_bounds(vs):
    zs = [v.z for v in vs]
    return min(zs), max(zs)


def bone_point(rig, name, along=0.0, tail=False):
    pb = rig.pose.bones[name]
    if tail:
        return rig.matrix_world @ pb.tail
    return rig.matrix_world @ (pb.matrix @ Vector((0.0, along * pb.length, 0.0)))


def point_segment_distance(p, a, b):
    ab = b - a
    denom = ab.length_squared
    t = 0.0 if denom <= 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / denom))
    return (p - (a + ab * t)).length


def look_at(cam_obj, pos, target):
    pos, target = Vector(pos), Vector(target)
    d = target - pos
    yaw = -math.atan2(d.x, d.y)
    pitch = math.atan2(d.z, math.hypot(d.x, d.y))
    cam_obj.rotation_mode = "XYZ"
    cam_obj.location = pos
    cam_obj.rotation_euler = (math.radians(90.0) + pitch, 0.0, yaw)


# ---------------------------------------------------------------- scene build
def append_character(blend):
    before_o = set(bpy.data.objects)
    before_c = set(bpy.data.collections)
    with bpy.data.libraries.load(str(blend), link=False) as (src, dst):
        if "CHARACTER" not in src.collections:
            raise RuntimeError(f"CHARACTER collection missing from {blend}")
        dst.collections = ["CHARACTER"]
    new_colls = [c for c in bpy.data.collections if c not in before_c]
    new_objs = [o for o in bpy.data.objects if o not in before_o]
    coll = next(c for c in new_colls if c.name.startswith("CHARACTER") and "INK" not in c.name)
    return coll, new_colls, new_objs


def apply_pose(rig, pose_deg):
    rig.animation_data_clear()
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    for bone, deg in pose_deg.items():
        rig.pose.bones[bone].rotation_euler = tuple(math.radians(v) for v in deg)


def make_glass_prop(bgm, name):
    """Join approved side-table glass parts (same lathe/box calls) into one rigid prop."""
    tmp_root = bgm.group("__ams_glass_tmp", (0.0, 0.0, 0.0), 0.0)
    c = (0.0, 0.0, 0.0)
    glass = bgm.material("glass")
    drink = bgm.material("drink", "glow")
    bulb = bgm.material("bulb", "glow")
    parts = [
        bgm.lathe("glass_foot", [(0.002, 0), (0.045, 0.002), (0.008, 0.012), (0.007, 0.08)],
                  c, glass, tmp_root, segments=16),
        bgm.lathe("drink", [(0.008, 0.08), (0.04, 0.11), (0.05, 0.16)], c, drink, tmp_root, segments=16),
        bgm.lathe("bowl_top", [(0.05, 0.16), (0.048, 0.215)], c, glass, tmp_root, segments=16),
    ]
    for bx, bz in ((-0.012, 0.12), (0.014, 0.138), (0.0, 0.152)):
        parts.append(bgm.box("bubble", (bx, -0.052, bz), (0.008, 0.004, 0.008), bulb, tmp_root))
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = parts[0]
    obj.name = name
    obj.data.name = name
    bpy.data.objects.remove(tmp_root, do_unlink=True)
    return obj


def parent_glass_to_hand(obj, rig, palm_world, grip_along_offset=Vector((0.0, 0.0, 0.0)),
                         grip_z=GLASS_STEM_GRIP_Z, tilt_deg=(0.0, 0.0, 0.0)):
    """Bone-parent obj to hand.R, upright (or tilted) in world space at rest."""
    origin = Vector(palm_world) + Vector(grip_along_offset) - Vector((0.0, 0.0, grip_z))
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = "hand.R"
    obj.matrix_parent_inverse = Matrix.Identity(4)
    update()
    obj.rotation_mode = "XYZ"
    obj.matrix_world = Matrix.Translation(origin) @ Euler([math.radians(a) for a in tilt_deg], "XYZ").to_matrix().to_4x4()
    update()
    return origin


def torso_clearance(rig, glass_origin, part_objs, limb_points):
    """Nearest non-arm torso vertex to the glass axis, and counts inside the glass radius."""
    axis_x, axis_y, axis_z0 = glass_origin
    axis_z1 = axis_z0 + GLASS_HEIGHT
    nearest = None
    inside = 0
    inside_bowl_band = 0
    for obj in part_objs:
        for v in world_verts(obj, evaluated=True):
            if v.z < axis_z0 - 0.01 or v.z > axis_z1 + 0.01:
                continue
            if any(point_segment_distance(v, a, b) < 0.13 for a, b in limb_points):
                continue
            d = math.hypot(v.x - axis_x, v.y - axis_y)
            if nearest is None or d < nearest:
                nearest = d
            if d < GLASS_BOWL_RADIUS:
                inside += 1
                if v.z > axis_z0 + 0.08:
                    inside_bowl_band += 1
    return nearest, inside, inside_bowl_band


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROD / "previz"))
    ap.add_argument("--probe", action="store_true", help="measure only; no renders, no .blend")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--res", default="540x960")
    ap.add_argument("--keep-cane", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = Path(args.out).resolve()
    stills_dir = out_dir / "stills"
    stills_dir.mkdir(parents=True, exist_ok=True)
    width, height = (int(x) for x in args.res.lower().split("x"))

    hashes_before = protected_hashes()
    place = json.loads((PROD / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((PROD / "animation_cues.json").read_text(encoding="utf-8"))
    profiles = cues["pose_profiles"]
    base_pose = {b: list(v) for b, v in profiles["seated_base"].items() if isinstance(v, list)}
    glass_delta = profiles["seated_glass_R"]["delta_from_seated_base"]
    chairs = {c["id"]: c for c in place["chairs"]}
    placements = {p["cast_id"]: p for p in place["placements"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "TimeMachine_SeatedPreviz"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 24

    # ---- 1. approved room (in-memory overlay only)
    bgm = load_background_module()
    bgm.CFG.update(bgm.load_config(BG_DIR / "scene_config.json"))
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
    room_objects = set(room_coll.objects)

    bgm.setup_render("preview", stills_dir / "master_wide.png")
    if os_res := args.res:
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
    master_pos = tuple(cam.location)
    master_rot = tuple(cam.rotation_euler)

    cast_objs = {}
    results = {}
    render_log = {}

    for cid in CAST_ORDER:
        p = placements[cid]
        preset_name = PRESET_DIR_NAME[cid]
        preset = params.load_preset(CHAR_DIR / "presets" / f"{preset_name}.json")
        build_info = json.loads((CHAR_DIR / "assets" / preset_name / "build_info.json").read_text(encoding="utf-8"))
        chair = bpy.data.objects[p["chair_id"]]

        coll, new_colls, _ = append_character(CHAR_DIR / "assets" / preset_name / f"{preset_name}.blend")
        if coll.name not in {c.name for c in scene.collection.children}:
            scene.collection.children.link(coll)
        rig, info = tt_rig.rig_character(f"{cid}_Rig", preset, coll.name, top_z=build_info["top_z_m"])
        update()

        # ---- pose (seated_base + held-glass delta + per-cast variant)
        variant = SEATED_VARIANTS[cid]
        hold = variant["hold"]
        pose = {b: list(v) for b, v in base_pose.items()}
        for bone, delta in glass_delta.items():
            pose[bone] = [pose[bone][i] + delta[i] for i in range(3)]
        for bone, delta in variant.get("pose_delta", {}).items():
            base_v = pose.get(bone, [0.0, 0.0, 0.0])
            pose[bone] = [base_v[i] + delta[i] for i in range(3)]
        for bone, deg in variant.get("legs", {}).items():
            pose[bone] = [deg, 0.0, 0.0]
        tuning = HOLD_TUNING.get(cid, {})
        for bone, delta in tuning.get("pose_delta", {}).items():
            base_v = pose.get(bone, [0.0, 0.0, 0.0])
            pose[bone] = [base_v[i] + delta[i] for i in range(3)]
        apply_pose(rig, pose)

        shift = variant.get("seat_shift_local_m", (0.0, 0.0))
        yaw_offset = variant.get("root_yaw_offset_deg", 0.0)
        seat = chair.matrix_world @ Vector((shift[0], HIP_LOCAL_Y + shift[1], 0.0))
        rig.location = (seat.x, seat.y, START_ROOT_Z)
        rig.rotation_euler = (0.0, 0.0, chair.rotation_euler.z + math.radians(yaw_offset))
        scene.frame_set(1)
        update()
        boots = bpy.data.objects["Boots"]
        boot_lo, _ = z_bounds(world_verts(boots))
        rig.location.z += GROUND_Z - boot_lo
        update()
        boot_lo, boot_hi = z_bounds(world_verts(boots))

        # ---- held-glass prop (approved side-table glass geometry)
        glass = make_glass_prop(bgm, f"GlassProp_{cid}")
        pb_hand = rig.pose.bones["hand.R"]
        palm_world = bone_point(rig, "hand.R", along=0.42)
        offset_local = Vector(hold.get("palm_offset_local_m", (0.0, 0.0, 0.0))) + Vector(tuning.get("grip_offset_local_m", (0.0, 0.0, 0.0)))
        offset_world = (pb_hand.matrix.to_3x3() @ offset_local)
        glass_origin = parent_glass_to_hand(glass, rig, palm_world, offset_world,
                                            grip_z=hold.get("grip_z_m", GLASS_STEM_GRIP_Z),
                                            tilt_deg=hold.get("tilt_deg", (0.0, 0.0, 0.0)))
        glass_world_after = glass.matrix_world.translation.copy()

        # glass follows hand when the arm moves? (sanity: rotate elbow 5 deg in memory)
        old = rig.pose.bones["forearm.R"].rotation_euler.x
        rig.pose.bones["forearm.R"].rotation_euler.x = old - math.radians(5.0)
        update()
        moved = (glass.matrix_world.translation - glass_world_after).length
        rig.pose.bones["forearm.R"].rotation_euler.x = old
        update()

        # ---- measurements
        limb_points = [
            (bone_point(rig, "forearm.R", 0.0), bone_point(rig, "forearm.R", 1.0, tail=True)),
            (bone_point(rig, "hand.R", 0.0), bone_point(rig, "hand.R", 1.0, tail=True)),
        ]
        torso_names = ("Coat", "Body", "Neckwear", "Trousers", "PocketWatch", "CravatPin", "Sleeves", "Cuffs")
        torso_objs = [bpy.data.objects[n] for n in torso_names if n in bpy.data.objects]
        nearest, inside, inside_bowl = torso_clearance(rig, glass_origin, torso_objs, limb_points)
        hip = bone_point(rig, "thigh.L")
        shoulder_r = bone_point(rig, "upper_arm.R", 0.0)
        wrist_r = bone_point(rig, "hand.R", 0.0)
        fingertip_r = bone_point(rig, "hand.R", 1.0, tail=True)
        elbow_r = bone_point(rig, "forearm.R", 0.0)
        seat_top = SEAT_TOP_LOCAL * chair.scale.z
        coat_lo, coat_hi = z_bounds(world_verts(bpy.data.objects["Coat"]))

        results[cid] = {
            "cast_id": cid,
            "display_name": p["display_name"],
            "preset": preset_name,
            "chair_id": p["chair_id"],
            "rig": rig.name,
            "pose_profile": f"seated_glass_R+{variant['label']}",
            "variant": {
                "label": variant["label"],
                "pose_delta_deg": variant.get("pose_delta", {}),
                "legs_deg": variant.get("legs", {}),
                "root_yaw_offset_deg": yaw_offset,
                "seat_shift_local_m": list(shift),
                "hold": hold,
            },
            "pose_deg": {k: [round(x, 3) for x in v] for k, v in pose.items()},
            "hold_tuning": tuning,
            "placement": {
                "root_location_m": [round(v, 4) for v in rig.location],
                "root_yaw_deg": round(math.degrees(rig.rotation_euler.z), 3),
                "seat_top_z_m": round(seat_top, 4),
                "hip_joint_world_m": [round(v, 4) for v in hip],
                "hip_above_seat_m": round(hip.z - seat_top, 4),
            },
            "grounding": {
                "boot_min_z_m": round(boot_lo, 5),
                "boot_min_minus_rug_top_m": round(boot_lo - GROUND_Z, 5),
                "boot_max_z_m": round(boot_hi, 5),
                "coat_min_z_m": round(coat_lo, 4),
            },
            "glass": {
                "prop": glass.name,
                "parent_bone": "hand.R",
                "follows_forearm_test_moved_m": round(moved, 5),
                "origin_world_m": [round(v, 4) for v in glass_origin],
                "top_world_z_m": round(glass_origin.z + GLASS_HEIGHT, 4),
                "palm_world_m": [round(v, 4) for v in palm_world],
                "wrist_world_m": [round(v, 4) for v in wrist_r],
                "fingertip_world_m": [round(v, 4) for v in fingertip_r],
                "elbow_world_m": [round(v, 4) for v in elbow_r],
                "shoulder_world_m": [round(v, 4) for v in shoulder_r],
                "torso_axis_clearance_m": None if nearest is None else round(nearest, 4),
                "torso_verts_inside_glass_radius": inside,
                "torso_verts_inside_bowl_band": inside_bowl,
            },
            "parts": sorted(o.name for o in coll.all_objects if o.type == "MESH"),
        }

        # hidden cane note (Filby): accessory weighted to chest by tt_rig fallback
        if "Cane" in bpy.data.objects and not args.keep_cane:
            cane = bpy.data.objects["Cane"]
            cane.hide_render = True
            cane.hide_viewport = True
            results[cid]["accessory_note"] = ("Cane hidden: tt_rig has no seated hand/floor weight for it "
                                              "(generic fallback binds it to the chest).")

        # ---- rename so the next append gets clean part names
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
        results[cid]["rig"] = rig.name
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
        cast_objs[cid] = [o for o in coll.all_objects] + [rig, glass]
        print(f"AMS_CAST {cid} root_z={rig.location.z:.4f} boot_rel={results[cid]['grounding']['boot_min_minus_rug_top_m']:.5f} "
              f"palm={[round(v, 3) for v in palm_world]} clearance={results[cid]['glass']['torso_axis_clearance_m']} "
              f"inside={inside}", flush=True)

    # ---- colours / render checks
    for cid in CAST_ORDER:
        g = results[cid]["glass"]
        g["clearance_ok"] = bool(g["torso_axis_clearance_m"] is not None and g["torso_axis_clearance_m"] >= 0.045
                                 and g["torso_verts_inside_glass_radius"] <= 2)
    results["time_traveller"]["rig_name"] = results["time_traveller"]["rig"]

    render = {"performed": False}
    if not args.probe:
        def render_to(path):
            import os
            tmp = path.with_name(path.stem + ".__rendering.png")
            if tmp.exists():
                tmp.unlink()
            scene.render.filepath = str(tmp)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            dt = round(time.time() - t, 2)
            if not tmp.is_file():
                raise RuntimeError(f"render produced no file: {tmp}")
            try:
                os.replace(tmp, path)
            except OSError as exc:
                print(f"AMS_RENDER_NOTE could not replace {path.name} ({exc}); kept {tmp.name}", flush=True)
                path = tmp
            print(f"AMS_RENDER {path.name} {dt}s", flush=True)
            return dt

        # master wide: approved camera, all six visible
        look_at(cam, master_pos, (master_pos[0], master_pos[1] + 5.0, master_pos[2]))
        cam.rotation_euler = master_rot
        cam.data.lens = 31.0
        render_log["master_wide"] = render_to(stills_dir / "master_wide.png")

        for cid in CAST_ORDER:
            for other in CAST_ORDER:
                hide = other != cid
                for o in cast_objs[other]:
                    o.hide_render = hide
            r = results[cid]
            yaw_deg, dist, dz, lens = CLOSEUP.get(cid, (r["placement"]["root_yaw_deg"], 1.85, 0.10, CLOSEUP_LENS_FALLBACK))
            g = r["glass"]
            head_top = r["grounding"]["boot_max_z_m"] if False else None
            glass_mid = Vector((g["origin_world_m"][0], g["origin_world_m"][1], g["origin_world_m"][2] + 0.17))
            # target: between the head (above the chest bone) and the glass
            rig_obj = bpy.data.objects[r["rig"]]
            head_c = bone_point(rig_obj, "head", along=0.55)
            target = (Vector(head_c) + glass_mid) * 0.5
            yaw = math.radians(yaw_deg)
            facing = Vector((math.sin(yaw), -math.cos(yaw), 0.0))
            cam_pos = Vector((target.x, target.y, target.z + dz)) + facing * dist
            cam.data.lens = lens
            look_at(cam, cam_pos, target)
            r["closeup_camera"] = {"location_m": [round(v, 3) for v in cam_pos],
                                   "target_m": [round(v, 3) for v in target],
                                   "lens_mm": lens, "view_yaw_deg": yaw_deg,
                                   "rotation_euler_deg": [round(math.degrees(v), 3) for v in cam.rotation_euler]}
            render_log[f"cast_{cid}"] = render_to(stills_dir / f"cast_{cid}.png")
        for cid in CAST_ORDER:
            for o in cast_objs[cid]:
                o.hide_render = False
        # restore approved camera and save
        cam.data.lens = 31.0
        cam.location = master_pos
        cam.rotation_euler = master_rot
        scene.frame_set(1)
        blend_path = out_dir / "seated_previz.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        render = {"performed": True, "samples": int(args.samples), "resolution": [width, height],
                  "engine": scene.render.engine, "stills_seconds": render_log,
                  "blend": rel(blend_path), "blend_bytes": blend_path.stat().st_size}

    hashes_after = protected_hashes()
    report = {
        "schema": 1,
        "test": "six_character_seated_previz_and_held_glass_calibration",
        "status": "measured" if args.probe else "rendered_for_review",
        "blender": bpy.app.version_string,
        "input": {
            "room_builder": rel(BG_DIR / "build_scene.py"),
            "room_config": rel(BG_DIR / "scene_config.json"),
            "rig_module": rel(INTEG / "tt_rig.py"),
            "placements": "projects/time_machine_ch1/production/character_placements.json",
            "pose_profiles": "projects/time_machine_ch1/production/animation_cues.json",
        },
        "in_memory_overlay": {
            "visibility.side_tables": False,
            "added_chairs": ["chair_center_left", "chair_center_right"],
            "held_glass": "one rigid prop per sitter, joined from approved side-table glass parts, bone-parented to hand.R",
            "cane": "visible" if args.keep_cane else "hidden (Filby)",
        },
        "constants": {"ground_z_m": GROUND_Z, "hip_local_y_m": HIP_LOCAL_Y, "seat_top_local_m": SEAT_TOP_LOCAL,
                      "glass_height_m": GLASS_HEIGHT, "glass_bowl_radius_m": GLASS_BOWL_RADIUS,
                      "glass_stem_grip_z_m": GLASS_STEM_GRIP_Z},
        "cast": results,
        "render": render,
        "protected_files_unchanged": hashes_before == hashes_after,
        "protected_file_count": len(hashes_after),
        "protected_hashes_sha256": hashes_after,
        "wall_seconds": round(time.time() - t0, 2),
    }
    (out_dir / "calibration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = {cid: {"root_z": results[cid]["placement"]["root_location_m"][2],
                     "root_xy": results[cid]["placement"]["root_location_m"][:2],
                     "hip_above_seat": results[cid]["placement"]["hip_above_seat_m"],
                     "boot_rel": results[cid]["grounding"]["boot_min_minus_rug_top_m"],
                     "clearance": results[cid]["glass"]["torso_axis_clearance_m"],
                     "inside": results[cid]["glass"]["torso_verts_inside_glass_radius"],
                     "glass_z": [round(results[cid]["glass"]["origin_world_m"][2], 3), results[cid]["glass"]["top_world_z_m"]],
                     "palm": results[cid]["glass"]["palm_world_m"]} for cid in CAST_ORDER}
    print("AMS_PREVIZ_SUMMARY " + json.dumps({"status": report["status"], "cast": summary,
                                             "protected_unchanged": report["protected_files_unchanged"],
                                             "wall_s": report["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
