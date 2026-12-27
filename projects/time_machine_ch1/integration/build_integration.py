"""AMS Time Traveller x approved Victorian room: integration + motion test.

Run inside Blender 4.2.18 LTS (headless):

    blender -b --factory-startup --python-exit-code 1 -P build_integration.py -- ^
        --out output --frames 1,52,84,128,172 --samples 8

What it does
  1. Appends the saved Time Traveller (characters/assets/time_traveller/
     time_traveller.blend, collection CHARACTER) into an empty scene.
  2. Adds the reusable procedural armature + skin weights (tt_rig.py); the
     saved character files and generator are never modified.
  3. Builds the approved Victorian room by importing the existing background
     builder (assets/background/build_scene.py + scene_config.json) and
     calling its own build()/setup_camera()/setup_render()/setup_outlines(),
     so the room geometry, materials, camera and ink lines are the approved
     ones.  The room files and approved output folder are not touched.
  4. Bakes the 8 s motion test (tt_motion.py) and saves a separate .blend.
  5. Validates ground contact frame by frame from the evaluated meshes.
  6. Renders stills and/or the full 192-frame preview (540x960, Cycles CPU,
     8 samples) into this integration folder only, then optionally encodes
     an MP4 with ffmpeg.

Everything this script writes goes under --out (default: ./output next to
this file).  Nothing under characters/ or assets/background/ is written.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
CHAR_DIR = PROJ / "characters"
BG_DIR = PROJ / "assets" / "background"
RIG_BLEND = CHAR_DIR / "assets" / "time_traveller" / "time_traveller.blend"
PRESET_JSON = CHAR_DIR / "presets" / "time_traveller.json"
BUILD_INFO = CHAR_DIR / "assets" / "time_traveller" / "build_info.json"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(CHAR_DIR / "generator") not in sys.path:
    sys.path.insert(0, str(CHAR_DIR / "generator"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import params  # noqa: E402
import tt_motion  # noqa: E402
import tt_rig  # noqa: E402

RIG_NAME = "TimeTraveller_Rig"
ACTION_NAME = "TT_Test_WalkLookGesture"


# ----------------------------------------------------------------- helpers
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def protected_hashes():
    files = [
        RIG_BLEND, PRESET_JSON, BUILD_INFO,
        CHAR_DIR / "assets" / "time_traveller" / "time_traveller.glb",
        CHAR_DIR / "generator" / "human_generator.py",
        BG_DIR / "build_scene.py", BG_DIR / "scene_config.json", BG_DIR / "README.md",
    ]
    return {str(p.relative_to(PROJ)).replace("\\", "/"): sha256(p) for p in files}


def load_background_module():
    spec = importlib.util.spec_from_file_location("ams_bg_build_scene", BG_DIR / "build_scene.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def append_character(scene):
    """Append the saved CHARACTER collection from the character .blend."""
    before = set(bpy.data.objects)
    with bpy.data.libraries.load(str(RIG_BLEND), link=False) as (src, dst):
        if "CHARACTER" not in src.collections:
            raise RuntimeError("CHARACTER collection missing from " + str(RIG_BLEND))
        dst.collections = ["CHARACTER"]
    coll = bpy.data.collections.get("CHARACTER")
    if coll is None:
        raise RuntimeError("append failed: CHARACTER collection not created")
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    new_objs = [o for o in bpy.data.objects if o not in before]
    # the appended sub-collections (Character_INK / Character_NOINK) must be
    # reachable from the scene through CHARACTER; libraries.load links only
    # the requested collection, which already contains both.
    return coll, new_objs


def setup_character_ink(bgm, scene, width, line_px=None):
    """Second Freestyle line set for the character, same recipe as the generator."""
    ink_coll = bpy.data.collections["Character_INK"]
    fs = scene.view_layers[0].freestyle_settings
    ls = fs.linesets.new("AMS Character Ink")
    ls.select_by_collection = True
    ls.collection = ink_coll
    ls.collection_negation = "INCLUSIVE"
    for attr, val in (
        ("select_silhouette", True), ("select_border", True), ("select_crease", True),
        ("select_contour", True), ("select_external_contour", True),
        ("select_suggestive_contour", False), ("select_ridge_valley", False),
        ("select_material_boundary", False), ("select_edge_mark", False),
    ):
        setattr(ls, attr, val)
    ls.linestyle = bpy.data.linestyles.new("AMS Ink Line")
    ls.linestyle.color = bgm.linear("#1c1420")
    ls.linestyle.thickness = float(line_px) if line_px else max(0.8, 1.9 * width / 720.0)
    ls.linestyle.caps = "ROUND"
    return ls


def ground_contact_stats(scene, frames, ground_z, boots_name="Boots"):
    """Per-frame evaluated minimum Z of the boots (whole character too)."""
    rows = []
    boots = bpy.data.objects[boots_name]
    char_meshes = [o for o in bpy.data.collections["CHARACTER"].all_objects if o.type == "MESH"]
    for f in frames:
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = boots.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        zs = [(mw @ v.co).z for v in me.vertices]
        bmin, bmax = min(zs), max(zs)
        ev.to_mesh_clear()
        allmin, allmax = 1e9, -1e9
        for o in char_meshes:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world
            for v in me.vertices:
                z = (mw @ v.co).z
                if z < allmin:
                    allmin = z
                if z > allmax:
                    allmax = z
            ev.to_mesh_clear()
        rows.append({"frame": f, "boot_min_z": round(bmin, 5), "boot_max_z": round(bmax, 5),
                     "char_min_z": round(allmin, 5), "char_max_z": round(allmax, 5)})
    rel = [r["boot_min_z"] - ground_z for r in rows]
    return {
        "ground_z": ground_z,
        "boot_min_rel_min_m": round(min(rel), 5),
        "boot_min_rel_max_m": round(max(rel), 5),
        "boot_min_rel_avg_m": round(sum(rel) / len(rel), 5),
        "char_top_max_z_m": round(max(r["char_max_z"] for r in rows), 5),
        "frames_sampled": len(rows),
        "sample_rows": rows[::max(1, len(rows) // 16)],
    }


def render_frames(scene, frames, out_dir, prefix="frame"):
    out_dir.mkdir(parents=True, exist_ok=True)
    timings = []
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = str(out_dir / f"{prefix}_{f:04d}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        timings.append(round(dt, 2))
        if not Path(scene.render.filepath).is_file():
            raise RuntimeError("render produced no file for frame %d" % f)
        print(f"AMS_FRAME {f} {dt:.2f}s -> {scene.render.filepath}", flush=True)
    return timings


# ----------------------------------------------------------------- main
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "output"))
    ap.add_argument("--frames", default="", help="comma separated still frames")
    ap.add_argument("--render-anim", action="store_true", help="render every frame to frames/")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--encode", action="store_true", help="ffmpeg frames/ -> preview mp4")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--res", default=None, help="WxH override, default = approved preview 540x960")
    ap.add_argument("--line-px", type=float, default=None, help="character Freestyle line px")
    ap.add_argument("--end-x", type=float, default=-0.10)
    ap.add_argument("--end-y", type=float, default=0.86)
    ap.add_argument("--heading", type=float, default=-5.5)
    args = ap.parse_args(argv)

    t_start = time.time()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    hashes_before = protected_hashes()

    preset = params.load_preset(PRESET_JSON)
    build_info = json.loads(BUILD_INFO.read_text(encoding="utf-8"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "TimeMachine_Integration"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    # ---- 1. approved room via its own builder (its build() clears all objects,
    #         so the room is constructed first, in an empty scene)
    bgm = load_background_module()
    bgm.CFG.update(bgm.load_config(BG_DIR / "scene_config.json"))
    bgm.build()                       # room geometry + MainCam (approved camera)
    room_objs = list(bpy.data.objects)

    # move room objects into their own ROOM collection (geometry untouched)
    room_coll = bpy.data.collections.new("ROOM")
    scene.collection.children.link(room_coll)
    for o in room_objs:
        if room_coll not in o.users_collection:
            room_coll.objects.link(o)
        for c in list(o.users_collection):
            if c != room_coll:
                c.objects.unlink(o)

    # ---- 2. character: append saved asset, then build rig + weights
    char_coll, char_new = append_character(scene)
    apparm = [o for o in char_coll.all_objects if o.type == "ARMATURE"]
    had_rig_before = len(apparm) > 0
    had_vgroups_before = any(len(o.vertex_groups) > 0 for o in char_coll.all_objects if o.type == "MESH")
    nmesh = sum(1 for o in char_coll.all_objects if o.type == "MESH")
    rig, info = tt_rig.rig_character(RIG_NAME, preset, "CHARACTER", top_z=build_info["top_z_m"])

    bgm.setup_render("preview", out_dir / "_render_target.png")
    bgm.setup_outlines()
    fs = scene.view_layers[0].freestyle_settings
    room_lineset = fs.linesets[0]
    room_lineset.name = "AMS Room Ink"
    room_lineset.select_by_collection = True
    room_lineset.collection = room_coll
    room_lineset.collection_negation = "INCLUSIVE"

    # ---- 4. motion
    P = dict(tt_motion.DEFAULTS)
    total, geo = tt_motion.total_distance(info, P)
    motion = tt_motion.bake_animation(rig, info, P, args.heading, (args.end_x, args.end_y),
                                      name=ACTION_NAME)

    # ---- 5. render setup
    if args.res:
        w, h = (int(x) for x in args.res.lower().split("x"))
        scene.render.resolution_x, scene.render.resolution_y = w, h
    if args.samples:
        scene.cycles.samples = int(args.samples)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 30
    scene.render.use_file_extension = True
    char_lineset = setup_character_ink(bgm, scene, scene.render.resolution_x, args.line_px)

    # video-ready frame range from the motion
    all_frames = list(range(int(P["frame_start"]), int(P["frame_end"]) + 1))

    # ---- 6. validation before saving
    contact = ground_contact_stats(scene, all_frames, P["ground_z"])
    xs, ys = [], []
    for f in all_frames:
        scene.frame_set(f)
        xs.append(rig.matrix_world.translation.x)
        ys.append(rig.matrix_world.translation.y)
    corridor = {"x_min": round(min(xs), 4), "x_max": round(max(xs), 4),
                "y_min": round(min(ys), 4), "y_max": round(max(ys), 4)}
    scene.frame_set(int(P["frame_start"]))

    weight_stats = {}
    for o in char_coll.all_objects:
        if o.type != "MESH":
            continue
        sums = [sum(g.weight for g in v.groups) for v in o.data.vertices]
        weight_stats[o.name] = {"groups": [g.name for g in o.vertex_groups],
                                "min_sum": round(min(sums), 5), "max_sum": round(max(sums), 5)}

    report = {
        "blender": bpy.app.version_string,
        "runtime_python": sys.version.split()[0],
        "character_asset": str(RIG_BLEND.relative_to(PROJ)).replace("\\", "/"),
        "character_on_disk": {
            "armatures_in_saved_blend": len(apparm),
            "vertex_groups_in_saved_blend": had_vgroups_before,
            "meshes": nmesh,
            "height_m": build_info["height_m"],
        },
        "rig": {
            "name": RIG_NAME, "bones_total": len(rig.data.bones),
            "deform_bones": len(info["deform_bones"]), "bones_used_by_weights": info["used_bones"],
            "rest": {k: round(v, 5) for k, v in info["rest"].items()},
            "weights": weight_stats,
        },
        "scene": {
            "room_source": str((BG_DIR / "build_scene.py").relative_to(PROJ)).replace("\\", "/"),
            "room_objects": len(room_coll.objects),
            "camera": {"name": scene.camera.name, "lens": scene.camera.data.lens,
                       "sensor_fit": scene.camera.data.sensor_fit,
                       "sensor_height": scene.camera.data.sensor_height,
                       "shift_y": round(scene.camera.data.shift_y, 5),
                       "location": [round(v, 4) for v in scene.camera.location],
                       "rotation_euler_deg": [round(math.degrees(v), 3) for v in scene.camera.rotation_euler]},
            "engine": scene.render.engine, "samples": scene.cycles.samples,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "fps": scene.render.fps, "view_transform": scene.view_settings.view_transform,
            "freestyle_linesets": [
                {"name": ls.name, "thickness_px": round(ls.linestyle.thickness, 3),
                 "collection": ls.collection.name if ls.collection else None,
                 "negation": ls.collection_negation,
                 "silhouette": ls.select_silhouette, "crease": ls.select_crease,
                 "material_boundary": ls.select_material_boundary}
                for ls in fs.linesets],
            "room_geometry_sha": hashlib.sha256(json.dumps(sorted(
                (o.name, tuple(round(c, 5) for c in o.dimensions)) for o in room_coll.objects)).encode()).hexdigest()[:16],
        },
        "motion": motion,
        "placement": {"heading_deg": args.heading, "start_xy": motion["start_xy"],
                      "end_xy": motion["end_xy"], "travel_m": motion["distance_m"],
                      "character_extent": corridor, "ground_z": P["ground_z"]},
        "ground_contact": contact,
    }

    blend_path = out_dir / "time_traveller_room_test.blend"
    scene.frame_set(int(P["frame_start"]))
    scene.render.filepath = str(out_dir / "frames" / "frame_0001.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    print("AMS_SAVED", blend_path, flush=True)

    # ---- 7. renders
    still_frames = [int(x) for x in args.frames.split(",") if x.strip()]
    timings = {}
    if not args.no_render:
        if still_frames:
            timings["stills"] = render_frames(scene, still_frames, out_dir / "stills")
        if args.render_anim:
            timings["anim"] = render_frames(scene, all_frames, out_dir / "frames")
    if args.encode:
        ffmpeg = shutil.which("ffmpeg")
        frames_dir = out_dir / "frames"
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        if not (frames_dir / f"frame_{all_frames[0]:04d}.png").is_file():
            raise RuntimeError("cannot encode: frames/ is empty")
        prev_dir = out_dir / "preview"
        prev_dir.mkdir(exist_ok=True)
        mp4 = prev_dir / "time_traveller_room_test_preview.mp4"
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-framerate", str(int(P["fps"])),
               "-start_number", str(all_frames[0]), "-i", str(frames_dir / "frame_%04d.png"),
               "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(mp4)]
        subprocess.run(cmd, check=True)
        report["preview_video"] = {"path": str(mp4.relative_to(HERE)).replace("\\", "/"),
                                   "bytes": mp4.stat().st_size}

    # ---- 8. final report + integrity
    hashes_after = protected_hashes()
    report["protected_files_unchanged"] = hashes_before == hashes_after
    report["protected_hashes_sha256"] = hashes_after
    report["render"] = {
        "stills": still_frames, "render_anim": bool(args.render_anim),
        "frame_timings_s": timings, "blend": str(blend_path.relative_to(HERE)).replace("\\", "/"),
        "blend_bytes": blend_path.stat().st_size,
        "frames_dir": str((out_dir / "frames").relative_to(HERE)).replace("\\", "/"),
    }
    report["wall_seconds"] = round(time.time() - t_start, 2)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("AMS_INTEGRATION_RESULT " + json.dumps({
        "ok": True, "blend": str(blend_path), "report": str(out_dir / "report.json"),
        "frames_rendered": len(timings.get("anim", [])) + len(timings.get("stills", [])),
        "ground_contact": {k: contact[k] for k in ("boot_min_rel_min_m", "boot_min_rel_max_m", "boot_min_rel_avg_m")},
        "protected_unchanged": report["protected_files_unchanged"],
        "wall_seconds": report["wall_seconds"],
    }), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
