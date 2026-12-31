"""Blender 4.2 LTS builder for AMS procedural human characters.

Run inside Blender:
    blender -b --factory-startup --python-exit-code 1 -P human_generator.py -- \
        --preset ../../presets/time_traveller.json --out-dir ../../assets/time_traveller

Writes a reusable .blend, a .glb with flat glTF materials, transparent preview
renders and build_info.json.  All geometry comes from the pure-Python modules
in this folder; Blender only turns them into objects, shape keys and images.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

import params  # noqa: E402
from model import build_parts  # noqa: E402
from shapekeys import compute_shape_keys  # noqa: E402

LIGHT_DIR = Vector((-0.52, -0.66, 0.54)).normalized()
SHADOW_TINT = "#6c68ae"
INK_HEX = "#1c1420"


def hex_srgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear(hex_colour):
    return tuple(srgb_linear(c) for c in hex_srgb(hex_colour))


def mix_hex(a, b, k):
    ca, cb = hex_srgb(a), hex_srgb(b)
    return "#" + "".join(f"{round(255 * (ca[i] * (1 - k) + cb[i] * k)):02x}" for i in range(3))


def shadow_of(lit_hex):
    return mix_hex(lit_hex, SHADOW_TINT, 0.42)


def resolve_palette(preset):
    app = preset["appearance"]
    outfit = params.outfit_colours(preset)
    skin = app["skin_tone"]
    hair = app["hair_colour"]
    age = app["age"]
    # Age greys the hair gradually unless it is already grey/silver/white.
    if hair not in ("#716e76", "#c2beb8", "#e7e0d4"):
        k = max(0.0, (age - 0.45) / 0.55) * 0.55
        hair = mix_hex(hair, "#8d8992", k)
    palette = {
        "skin": skin,
        "skin_line": mix_hex(skin, "#6b3b3a", 0.48),
        "lip": mix_hex(skin, "#8f3542", 0.46),
        "ear_inner": mix_hex(skin, "#7d3d3c", 0.40),
        "nostril": "#3a2020",
        "mouth_line": "#2b171b",
        "hair": hair,
        "hair_hi": mix_hex(hair, "#d9b27a", 0.26),
        "eye_white": "#f6efe2",
        "iris": app["eye_colour"],
        "pupil": "#1e171d",
        "highlight": "#fff9ee",
        "ink": INK_HEX,
        "gold": "#d8a54c",
        "sole": "#21171b",
        "cane": "#3a241b",
    }
    for key in params.PALETTE_KEYS:
        palette[key] = outfit[key]
    return palette


FLAT_MATERIALS = {"nostril", "mouth_line", "eye_white", "iris", "pupil", "highlight",
                  "skin_line", "ink"}
METALLIC = {"gold": 0.65, "accent": 0.35}


def make_materials(preset):
    palette = resolve_palette(preset)
    mats, defs = {}, {}
    for key, lit in palette.items():
        mat = bpy.data.materials.new("AMS_" + key)
        mat.use_nodes = True
        mat["ams_key"] = key
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        is_flat = key in FLAT_MATERIALS
        if is_flat:
            emit.inputs["Color"].default_value = (*linear(lit), 1.0)
        else:
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            dot = nt.nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = LIGHT_DIR
            nt.links.new(geo.outputs["Normal"], dot.inputs[0])
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.07
            nt.links.new(dot.outputs["Value"], gt.inputs[0])
            mix = nt.nodes.new("ShaderNodeMixRGB")
            mix.inputs[1].default_value = (*linear(shadow_of(lit)), 1.0)
            mix.inputs[2].default_value = (*linear(lit), 1.0)
            nt.links.new(gt.outputs["Value"], mix.inputs[0])
            nt.links.new(mix.outputs["Color"], emit.inputs["Color"])
        mats[key] = mat
        defs[key] = {"lit": lit, "flat": is_flat, "metallic": METALLIC.get(key, 0.0)}
    return mats, defs, palette


def make_mesh_object(part, mats, ink_coll, noink_coll, root):
    mesh = bpy.data.meshes.new(part.name + "_mesh")
    mesh.from_pydata(part.verts, [], part.faces)
    mesh.update()
    slot_index = {name: i for i, name in enumerate(part.materials)}
    for name in part.materials:
        mesh.materials.append(mats[name])
    for poly, mat_name in zip(mesh.polygons, part.face_materials):
        poly.material_index = slot_index[mat_name]
        poly.use_smooth = part.smooth
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(verbose=False)
    mesh.update()
    obj = bpy.data.objects.new(part.name, mesh)
    (ink_coll if part.ink else noink_coll).objects.link(obj)
    obj.parent = root
    obj["ams_part"] = part.name
    return obj


def add_shape_keys(obj, keys):
    obj.shape_key_add(name="Basis", from_mix=False)
    for name, delta in keys:
        kb = obj.shape_key_add(name=name, from_mix=False)
        for i, d in enumerate(delta):
            co = kb.data[i].co
            kb.data[i].co = (co.x + d[0], co.y + d[1], co.z + d[2])
        kb.value = 0.0
    obj["ams_shape_keys"] = ", ".join(name for name, _ in keys)


def setup_freestyle(scene, ink_coll, line_px=1.9):
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = 1.0
    fs = scene.view_layers[0].freestyle_settings
    fs.use_culling = False
    fs.crease_angle = 2.35
    lineset = fs.linesets.new("AMS Ink") if not fs.linesets else fs.linesets[0]
    if lineset.linestyle is None:
        lineset.linestyle = bpy.data.linestyles.new("AMS Ink Line")
    ls = lineset.linestyle
    ls.color = linear(INK_HEX)
    ls.thickness = line_px
    ls.caps = "ROUND"
    lineset.select_by_collection = True
    lineset.collection = ink_coll
    lineset.collection_negation = "INCLUSIVE"
    for attr, val in (
        ("select_silhouette", True), ("select_border", True), ("select_crease", True),
        ("select_contour", True), ("select_external_contour", True),
        ("select_suggestive_contour", False), ("select_ridge_valley", False),
        ("select_material_boundary", False), ("select_edge_mark", False),
    ):
        if hasattr(lineset, attr):
            setattr(lineset, attr, val)


def aim_camera(cam, target, ortho_scale, azimuth_deg):
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho_scale
    cam.data.clip_start = 0.1
    cam.data.clip_end = 50.0
    t = Vector(target)
    a = azimuth_deg * 3.141592653589793 / 180.0
    loc = Vector((t.x + 6.0 * __import__("math").sin(a), t.y - 6.0 * __import__("math").cos(a), t.z))
    cam.location = loc
    cam.rotation_euler = (t - loc).to_track_quat("-Z", "Y").to_euler()


def render_still(scene, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def export_glb(root, character_objs, glb_path, mat_defs, mats):
    gltf_mats = {}
    for key, d in mat_defs.items():
        mat = bpy.data.materials.new("GLTF_" + key)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*linear(d["lit"]), 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72 if d["metallic"] else 0.90
        bsdf.inputs["Metallic"].default_value = d["metallic"]
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25
        gltf_mats[key] = mat
    original = {}
    for obj in character_objs:
        if obj.type != "MESH":
            continue
        original[obj.name] = [slot.material for slot in obj.material_slots]
        for slot in obj.material_slots:
            key = slot.material.get("ams_key") if slot.material else None
            if key in gltf_mats:
                slot.material = gltf_mats[key]
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in character_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    kwargs = dict(filepath=str(glb_path), export_format="GLB", use_selection=True,
                  export_cameras=False, export_lights=False, export_extras=True)
    try:
        bpy.ops.export_scene.gltf(**kwargs, export_morph=True, export_yup=True)
    except TypeError:
        bpy.ops.export_scene.gltf(**kwargs)
    for obj in character_objs:
        if obj.type == "MESH" and obj.name in original:
            for i, mat in enumerate(original[obj.name]):
                obj.material_slots[i].material = mat
    bpy.ops.object.select_all(action="DESELECT")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default=None)
    ap.add_argument("--master", action="store_true")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-glb", action="store_true")
    ap.add_argument("--no-portrait", action="store_true")
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--preview-width", type=int, default=720)
    ap.add_argument("--preview-height", type=int, default=960)
    ap.add_argument("--portrait-size", type=int, default=720)
    return ap.parse_args(argv)


def build(args):
    t0 = time.time()
    preset = params.validate_preset(params.DEFAULT_PRESET) if args.master else params.load_preset(args.preset)
    if args.master:
        preset["name"] = "master_human"
    name = preset["name"]
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["ams_generator"] = "projects/abundance_future_ep04/art3d/generator_ep04 (Ep04 compatibility fork of time_machine_ch1 generator; shoulder-cap WIP reverted)"
    scene["ams_character"] = name

    parts, meta = build_parts(preset)
    shape_keys = compute_shape_keys(preset, parts, build_parts)
    mats, mat_defs, palette = make_materials(preset)
    all_z = [v[2] for part in parts.values() for v in part.verts]
    actual_height = max(all_z) - min(all_z)
    actual_top = max(all_z)

    coll_root = bpy.data.collections.new("CHARACTER")
    scene.collection.children.link(coll_root)
    ink_coll = bpy.data.collections.new("Character_INK")
    noink_coll = bpy.data.collections.new("Character_NOINK")
    coll_root.children.link(ink_coll)
    coll_root.children.link(noink_coll)
    root = bpy.data.objects.new("CharacterRoot", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.25
    coll_root.objects.link(root)
    root["character_name"] = name
    root["label"] = preset["label"]
    root["preset_json"] = json.dumps(preset, separators=(",", ":"))
    root["height_m"] = round(actual_height, 4)
    root["generator"] = "ams_procedural_human_v1"

    studio = bpy.data.collections.new("STUDIO")
    scene.collection.children.link(studio)
    cam_data = bpy.data.cameras.new("StudioCamera")
    cam = bpy.data.objects.new("StudioCamera", cam_data)
    studio.objects.link(cam)
    scene.camera = cam

    character_objs = [root]
    shape_key_report = {}
    for pname, part in parts.items():
        obj = make_mesh_object(part, mats, ink_coll, noink_coll, root)
        character_objs.append(obj)
        if pname in shape_keys:
            add_shape_keys(obj, shape_keys[pname])
            shape_key_report[pname] = [k for k, _ in shape_keys[pname]]

    # Store preset + docs inside the .blend for later reopening.
    txt = bpy.data.texts.new("preset.json")
    txt.write(json.dumps(preset, indent=2) + "\n")
    note = bpy.data.texts.new("README_AMS_CHARACTER")
    note.write(
        f"AMS procedural character: {name}\n"
        f"Generator: projects/time_machine_ch1/characters/generator\n"
        f"CharacterRoot is the asset root. StudioCamera, Freestyle and render settings are in STUDIO.\n"
        f"Shape keys are refinement sliders around this generated character; regenerate from JSON for large changes.\n"
        f"GLB export uses flat glTF materials; the .blend keeps the two-tone ink shaders.\n"
    )

    # Render configuration (Cycles, emission shaders, transparent film).
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = max(4, args.samples)
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 0
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.transparent_max_bounces = 4
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 30
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.display_settings.display_device = "sRGB"
    world = bpy.data.worlds.new("AMS_World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*linear("#e7d6bd"), 1.0)
    scene.world = world
    setup_freestyle(scene, ink_coll, line_px=1.9)

    renders = {}
    if not args.no_render:
        scene.render.resolution_x = args.preview_width
        scene.render.resolution_y = args.preview_height
        aim_camera(cam, (0.0, 0.0, 1.04), 2.18, -20.0)
        render_still(scene, out_dir / "preview.png")
        renders["preview"] = "preview.png"
        if not args.no_portrait:
            scene.render.resolution_x = args.portrait_size
            scene.render.resolution_y = args.portrait_size
            aim_camera(cam, (0.0, 0.0, meta["info"]["cz"] - 0.004), 0.56, 0.0)
            render_still(scene, out_dir / "portrait.png")
            renders["portrait"] = "portrait.png"
            # Restore the full-body camera as the saved .blend default.
            scene.render.resolution_x = args.preview_width
            scene.render.resolution_y = args.preview_height
            aim_camera(cam, (0.0, 0.0, 1.04), 2.18, -20.0)

    glb_path = out_dir / f"{name}.glb"
    glb_ok = False
    if not args.no_glb:
        export_glb(root, character_objs, glb_path, mat_defs, mats)
        glb_ok = glb_path.is_file()

    blend_path = out_dir / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

    info = {
        "name": name,
        "label": preset["label"],
        "blender_version": bpy.app.version_string,
        "preset": preset,
        "height_m": round(actual_height, 4),
        "top_z_m": round(actual_top, 4),
        "nominal_height_m": round(meta["metrics"]["height_m"], 4),
        "parts": {
            p: {"verts": len(part.verts), "faces": len(part.faces), "materials": part.materials}
            for p, part in parts.items()
        },
        "object_count": len(character_objs) - 1,
        "total_verts": sum(len(p.verts) for p in parts.values()),
        "total_faces": sum(len(p.faces) for p in parts.values()),
        "shape_keys": shape_key_report,
        "shape_key_total": sum(len(v) for v in shape_key_report.values()),
        "palette": palette,
        "renders": renders,
        "files": {
            "blend": blend_path.name, "glb": glb_path.name if glb_ok else None,
            "glb_bytes": glb_path.stat().st_size if glb_ok else 0,
        },
        "seconds": round(time.time() - t0, 2),
    }
    (out_dir / "build_info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("AMS_BUILD_RESULT " + json.dumps({
        "name": name, "out_dir": str(out_dir), "blender": bpy.app.version_string,
        "objects": info["object_count"], "shape_keys": info["shape_key_total"],
        "seconds": info["seconds"], "renders": renders, "glb": info["files"]["glb"],
    }))


if __name__ == "__main__":
    try:
        build(parse_args())
    except Exception:
        traceback.print_exc()
        sys.exit(1)
