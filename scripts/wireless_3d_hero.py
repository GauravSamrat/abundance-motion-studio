"""Blender 3D hero for the FLUXPOP 'Wireless Charging' Short (S1 hook + S9 vote).

This is the first real 3D asset in the wireless cut: instead of flat top-view
sprites, the charging stack is modelled, lit and rendered in Blender (Cycles):

    * a navy puck pad with a glossy glass top, cyan LED rim, inlaid gold
      spiral coil, status LED and a blue USB-C cable,
    * a hovering, tilted phone: metal frame, glass bezel, lit screen texture
      (blue flux gradient + glass battery widget with a charged green battery)
      and side buttons,
    * a paper slip resting on the pad and sliding into the air gap under the
      phone, with the gold highlight bar / pale text lines / blue dot.

It renders three camera-matched RGBA layers (same square canvas, same camera,
transparent film) that ``build_wireless.py`` stacks like a parallax cut-out:

    hero3d_pad.png     pad + coil + rim + cable   (phone/paper cast shadows only)
    hero3d_paper.png   paper slip, the sliding layer (phone casts its shadow)
    hero3d_phone.png   the hovering phone

Layers use Cycles light-path visibility: objects hidden from the camera still
cast shadows and show up in reflections, so the phone's shadow lands on the
pad and paper even though each layer is rendered on its own.

Textures come from ``scripts/make_wireless_hero_textures.py``
(assets/images/wireless/hero3d_tex/hero3d_screen.png, hero3d_paper.png --
kept in their own folder so the rendered paper layer never overwrites its
texture).

Run on Colab (Blender 4.2 LTS, CPU or CUDA/OPTIX GPU):
    blender -b --factory-startup -P scripts/wireless_3d_hero.py -- \
        --out assets/images/wireless --size 1440 --samples 96 --device auto

or locally with the `bpy` wheel / any Blender:
    python scripts/wireless_3d_hero.py --size 720 --samples 24 --device cpu --suffix _test
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "images" / "wireless"

# ------------------------------------------------------------------ dimensions
PAD_R = 0.62            # puck radius
PAD_H = 0.13            # puck thickness
TOP_R = 0.535           # glass top radius
TOP_Z = 0.148           # top of the glass surface
COIL_R0, COIL_R1, COIL_TURNS = 0.048, 0.345, 5.2

PHONE_LOC = Vector((0.00, 0.34, 0.98))
PHONE_TILT = math.radians(26.0)     # top edge lifts, screen tips to camera
PHONE_YAW = math.radians(-6.0)
PAPER_LOC = Vector((-0.035, -0.30, TOP_Z + 0.013))
PAPER_YAW = math.radians(7.0)
PAPER_W, PAPER_H = 0.74, 0.46

CAM_ELEV = math.radians(38.0)
CAM_AZIM = math.radians(6.0)
CAM_DIST = 4.75
CAM_LENS = 62.0
CAM_TARGET = Vector((0.04, 0.26, 0.62))


# --------------------------------------------------------------------- helpers
def hex_lin(value: str):
    """sRGB hex -> linear RGB tuple (what Principled sockets expect)."""
    value = value.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=str(ASSETS))
    p.add_argument("--size", type=int, default=1440)
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--device", choices=("auto", "cpu", "cuda", "optix"), default="auto")
    p.add_argument("--layers", default="pad,paper,phone")
    p.add_argument("--suffix", default="")
    p.add_argument("--save-blend", default="")
    return p.parse_args(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def setup_device(scene, want: str) -> str:
    if want == "cpu":
        scene.cycles.device = "CPU"
        return "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception as exc:                                    # pragma: no cover
        print("[hero3d] no cycles addon prefs:", exc, flush=True)
        scene.cycles.device = "CPU"
        return "CPU"
    order = ["OPTIX", "CUDA"] if want == "auto" else [want.upper()]
    for kind in order:
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if not gpus:
                continue
            for d in prefs.devices:
                d.use = (d.type == kind)
            scene.cycles.device = "GPU"
            print(f"[hero3d] device {kind}: {[d.name for d in gpus]}", flush=True)
            return kind
        except Exception as exc:                                # pragma: no cover
            print(f"[hero3d] {kind} unavailable: {exc}", flush=True)
    scene.cycles.device = "CPU"
    print("[hero3d] device CPU (no GPU backend)", flush=True)
    return "CPU"


def make_material(name, colour=None, metallic=0.0, roughness=0.5, emission=None,
                  strength=0.0, coat=0.0, coat_rough=0.03, sheen=0.0,
                  image=None, emission_image=None, emission_strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def setv(key, value):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value

    if colour is not None:
        setv("Base Color", (*colour, 1.0))
    setv("Metallic", metallic)
    setv("Roughness", roughness)
    setv("Coat Weight", coat)
    setv("Coat Roughness", coat_rough)
    setv("Sheen Weight", sheen)
    if image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.interpolation = "Cubic"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission_image is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = emission_image
        tex.interpolation = "Cubic"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        setv("Emission Strength", emission_strength)
    elif emission is not None:
        setv("Emission Color", (*emission, 1.0))
        setv("Emission Strength", strength)
    return mat


def rounded_rect_outline(w, h, r, seg=10):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0.0), (-w / 2 + r, h / 2 - r, 90.0),
                       (-w / 2 + r, -h / 2 + r, 180.0), (w / 2 - r, -h / 2 + r, 270.0)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def smooth(obj, sharp_angle=None):
    for p in obj.data.polygons:
        p.use_smooth = True
    if sharp_angle is not None:
        try:
            obj.data.set_sharp_from_angle(angle=math.radians(sharp_angle))
        except Exception:
            pass


def add_bevel(obj, width, segments=3, angle=35.0):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = True
    m.miter_outer = "MITER_ARC"
    return m


def mesh_object(name, verts, faces, coll, mat=None, uvs=None, smooth_angle=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = uvs[me.loops[li].vertex_index]
    me.update()
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    if mat is not None:
        me.materials.append(mat)
    if smooth_angle is not None:
        smooth(obj, smooth_angle)
    return obj


def move_to(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def add_cylinder(coll, name, radius, depth, location, mat, verts=128,
                 bevel=0.0, bevel_seg=4):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=location)
    obj = bpy.context.object
    obj.name = name
    move_to(obj, coll)
    obj.data.materials.append(mat)
    smooth(obj, 50.0)
    if bevel > 0:
        add_bevel(obj, bevel, bevel_seg, 40.0)
    return obj


def add_torus(coll, name, major, minor, location, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=128, minor_segments=20,
                                     location=location)
    obj = bpy.context.object
    obj.name = name
    move_to(obj, coll)
    obj.data.materials.append(mat)
    smooth(obj)
    return obj


def add_sphere(coll, name, radius, location, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius,
                                         location=location)
    obj = bpy.context.object
    obj.name = name
    move_to(obj, coll)
    obj.data.materials.append(mat)
    smooth(obj)
    return obj


def add_poly_curve(coll, name, pts, bevel_depth, mat, bevel_res=8):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel_depth
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    cu.resolution_u = 12
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y, z) in zip(sp.points, pts):
        p.co = (x, y, z, 1.0)
    obj = bpy.data.objects.new(name, cu)
    coll.objects.link(obj)
    cu.materials.append(mat)
    return obj


def add_bezier_curve(coll, name, pts, bevel_depth, mat, bevel_res=12):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel_depth
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    cu.resolution_u = 24
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y, z) in zip(sp.bezier_points, pts):
        bp.co = (x, y, z)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, cu)
    coll.objects.link(obj)
    cu.materials.append(mat)
    return obj


def rr_prism(coll, name, w, h, t, r, mat, seg=10, bevel=0.0, bevel_seg=3,
             location=(0.0, 0.0, 0.0)):
    out = rounded_rect_outline(w, h, r, seg)
    n = len(out)
    verts = ([(x, y, -t / 2) for x, y in out] + [(x, y, t / 2) for x, y in out]
             + [(0.0, 0.0, -t / 2), (0.0, 0.0, t / 2)])
    cb, ct = 2 * n, 2 * n + 1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((cb, j, i))
        faces.append((ct, n + i, n + j))
        faces.append((i, j, n + j, n + i))
    obj = mesh_object(name, verts, faces, coll, mat, smooth_angle=50.0)
    obj.location = location
    if bevel > 0:
        add_bevel(obj, bevel, bevel_seg, 35.0)
    return obj


def rr_plane(coll, name, w, h, r, mat, seg=14, location=(0.0, 0.0, 0.0)):
    """Flat rounded rectangle in local XY facing +Z, with 0..1 bounding-box UVs."""
    out = rounded_rect_outline(w, h, r, seg)
    n = len(out)
    verts = [(x, y, 0.0) for x, y in out] + [(0.0, 0.0, 0.0)]
    uvs = [((x + w / 2) / w, (y + h / 2) / h) for x, y in out] + [(0.5, 0.5)]
    faces = [(n, i, (i + 1) % n) for i in range(n)]
    obj = mesh_object(name, verts, faces, coll, mat, uvs=uvs)
    obj.location = location
    return obj


# ----------------------------------------------------------------------- build
def build_pad(coll, img):
    m_metal = make_material("pad_metal", hex_lin("#16295C"), metallic=1.0, roughness=0.30, coat=0.25)
    m_glass = make_material("pad_glass", hex_lin("#0D2254"), roughness=0.08, coat=1.0, coat_rough=0.025)
    m_rim = make_material("rim_emit", hex_lin("#061018"), roughness=0.4,
                          emission=hex_lin("#39DFFF"), strength=5.0)
    m_gold = make_material("coil_gold", hex_lin("#FFC24A"), metallic=1.0, roughness=0.25,
                           emission=hex_lin("#FFB52E"), strength=1.25)
    m_cable = make_material("cable_blue", hex_lin("#1F6BFF"), roughness=0.36, coat=0.6, coat_rough=0.05)
    m_led = make_material("led_gold", hex_lin("#1A1305"), roughness=0.3,
                          emission=hex_lin("#FFD35A"), strength=12.0)

    add_cylinder(coll, "pad_body", PAD_R, PAD_H, (0, 0, PAD_H / 2), m_metal, bevel=0.032, bevel_seg=4)
    add_cylinder(coll, "pad_glass", TOP_R, 0.020, (0, 0, TOP_Z - 0.010), m_glass, bevel=0.005, bevel_seg=3)
    add_torus(coll, "pad_rim", 0.549, 0.0115, (0, 0, 0.137), m_rim)

    # inlaid gold coil: 5.2-turn Archimedean spiral slightly sunk into the glass
    pts = []
    n = 340
    for i in range(n + 1):
        u = i / n
        a = 2 * math.pi * COIL_TURNS * u - math.pi / 2
        r = COIL_R0 + (COIL_R1 - COIL_R0) * u
        pts.append((r * math.cos(a), r * math.sin(a), TOP_Z + 0.0045))
    add_poly_curve(coll, "pad_coil", pts, 0.0105, m_gold, bevel_res=8)
    add_sphere(coll, "pad_coil_dot", 0.022, (0, 0, TOP_Z + 0.006), m_gold)
    add_sphere(coll, "pad_led", 0.016, (0.372, -0.290, TOP_Z + 0.004), m_led)

    # cable leaving the puck toward the front-right
    cable = [(0.47, -0.155, 0.050), (0.655, -0.265, 0.036), (0.84, -0.365, 0.030),
             (1.00, -0.395, 0.028), (1.14, -0.375, 0.028), (1.24, -0.31, 0.028)]
    add_bezier_curve(coll, "pad_cable", cable, 0.023, m_cable, bevel_res=10)
    # strain-relief collar where the cable leaves the puck
    add_bezier_curve(coll, "pad_cable_collar",
                     [(0.600, -0.205, 0.040), (0.640, -0.240, 0.037)], 0.032, m_metal, bevel_res=8)


def build_phone(coll, img_screen):
    rig = bpy.data.objects.new("PhoneRig", None)
    coll.objects.link(rig)
    rig.empty_display_size = 0.2
    rig.location = PHONE_LOC
    rig.rotation_euler = (PHONE_TILT, 0.0, PHONE_YAW)

    m_frame = make_material("phone_frame", hex_lin("#8EA9DC"), metallic=1.0, roughness=0.22, coat=0.3)
    m_bezel = make_material("phone_bezel", hex_lin("#050A18"), metallic=0.2, roughness=0.18,
                            coat=0.7, coat_rough=0.03)
    m_screen = make_material("phone_screen", hex_lin("#040919"), roughness=0.25, coat=0.30,
                             coat_rough=0.06, emission_image=img_screen, emission_strength=1.0)

    parts = [
        rr_prism(coll, "phone_frame", 0.816, 1.636, 0.050, 0.128, m_frame, seg=12,
                 bevel=0.016, bevel_seg=3),
        rr_prism(coll, "phone_body", 0.800, 1.620, 0.078, 0.122, m_bezel, seg=12,
                 bevel=0.020, bevel_seg=4),
        rr_plane(coll, "phone_screen", 0.742, 1.546, 0.088, m_screen, seg=14,
                 location=(0.0, 0.0, 0.0396)),
        # side buttons (right power, left volume rocker)
        rr_prism(coll, "phone_btn_power", 0.024, 0.170, 0.034, 0.011, m_frame, seg=6,
                 bevel=0.005, bevel_seg=2, location=(0.408, 0.20, 0.0)),
        rr_prism(coll, "phone_btn_vol1", 0.022, 0.115, 0.034, 0.010, m_frame, seg=6,
                 bevel=0.005, bevel_seg=2, location=(-0.408, 0.33, 0.0)),
        rr_prism(coll, "phone_btn_vol2", 0.022, 0.115, 0.034, 0.010, m_frame, seg=6,
                 bevel=0.005, bevel_seg=2, location=(-0.408, 0.19, 0.0)),
    ]
    for p in parts:
        p.parent = rig
    return rig


def build_paper(coll, img_paper):
    m_paper = make_material("paper", hex_lin("#FFFFFF"), roughness=0.58, sheen=0.25, image=img_paper)
    nx, ny = 30, 20
    w, h = PAPER_W, PAPER_H
    verts, uvs = [], []
    for j in range(ny + 1):
        v = j / ny
        y = -h / 2 + h * v
        for i in range(nx + 1):
            u = i / nx
            x = -w / 2 + w * u
            # gentle arch along the slip + a small droop on the left end
            arch = 0.012 * math.sin(math.pi * v) * (0.5 + 0.5 * math.cos(math.pi * u))
            droop = -0.020 * max(0.0, (-x - 0.16) / 0.21) ** 2
            verts.append((x, y, arch + droop))
            uvs.append((u, v))
    faces = []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    obj = mesh_object("paper_slip", verts, faces, coll, m_paper, uvs=uvs, smooth_angle=80.0)
    obj.location = PAPER_LOC
    obj.rotation_euler = (0.0, 0.0, PAPER_YAW)
    solid = obj.modifiers.new("Solidify", "SOLIDIFY")
    solid.thickness = 0.005
    solid.offset = -1.0
    return obj


def build_lights(scene, coll):
    world = bpy.data.worlds.new("FLUXPOP dark navy world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*hex_lin("#0B1F4B"), 1.0)
    bg.inputs["Strength"].default_value = 0.45
    scene.world = world

    def area(name, loc, target, size, energy, colour, shape="DISK"):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = shape
        li.size = size
        li.energy = energy
        li.color = colour
        ob = bpy.data.objects.new(name, li)
        coll.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    key = (math.cos(CAM_ELEV) * math.sin(CAM_AZIM - math.radians(48)),
           -math.cos(CAM_ELEV) * math.cos(CAM_AZIM - math.radians(48)), math.sin(CAM_ELEV))
    area("key_softbox", Vector((0.0, 0.0, 0.45)) + Vector(key) * 4.4, (0.0, 0.0, 0.45),
         3.4, 460.0, (1.0, 0.93, 0.84))
    area("fill_cyan", (3.0, -2.9, 1.7), (0.0, 0.1, 0.45), 2.8, 200.0, (0.58, 0.78, 1.0))
    area("rim_blue", (-2.1, 2.6, 2.7), (0.0, 0.15, 0.5), 1.6, 520.0, (0.42, 0.62, 1.0))
    area("rim_gold", (2.4, 2.2, 2.4), (0.0, 0.15, 0.5), 1.3, 380.0, (1.0, 0.78, 0.42))
    area("top_softbox", (0.0, 0.5, 4.4), (0.0, 0.0, 0.3), 3.6, 110.0, (0.86, 0.93, 1.0))

    pt = bpy.data.lights.new("coil_glow", "POINT")
    pt.energy = 3.2
    pt.color = (1.0, 0.58, 0.16)
    pt.shadow_soft_size = 0.14
    ob = bpy.data.objects.new("coil_glow", pt)
    coll.objects.link(ob)
    ob.location = (0.0, -0.06, TOP_Z + 0.085)

    # thin gold kicker just above the glass to make the coil inlay pop
    area("coil_kicker", (-0.55, -0.75, 0.62), (0.0, 0.0, TOP_Z), 0.55, 26.0, (1.0, 0.72, 0.32))


def build_camera(scene, coll):
    cam_data = bpy.data.cameras.new("HeroCam")
    cam_data.lens = CAM_LENS
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "AUTO"
    cam = bpy.data.objects.new("HeroCam", cam_data)
    coll.objects.link(cam)
    offset = Vector((math.sin(CAM_AZIM) * math.cos(CAM_ELEV),
                     -math.cos(CAM_AZIM) * math.cos(CAM_ELEV),
                     math.sin(CAM_ELEV))) * CAM_DIST
    cam.location = CAM_TARGET + offset
    cam.rotation_euler = (CAM_TARGET - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return cam


def layer_bbox(path: Path, size: int):
    """Alpha bbox (left, top, right, bottom) in image pixels, top-left origin."""
    img = bpy.data.images.load(str(path))
    pixels = list(img.pixels)
    bpy.data.images.remove(img)
    alpha = pixels[3::4]                      # bottom-up rows
    xs0, xs1, ys0, ys1 = size, -1, size, -1
    for row in range(size):
        base = row * size
        line = alpha[base:base + size]
        if max(line) > 0.02:
            if row < ys0:
                ys0 = row
            ys1 = row
            for col in range(size):
                if line[col] > 0.02:
                    if col < xs0:
                        xs0 = col
                    if col > xs1:
                        xs1 = col
    if xs1 < 0:
        return None
    return [xs0, size - 1 - ys1, xs1 + 1, size - ys0]


# ------------------------------------------------------------------------ main
def main():
    args = parse_args()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = (ROOT / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_screen = out_dir / "hero3d_tex" / "hero3d_screen.png"
    tex_paper = out_dir / "hero3d_tex" / "hero3d_paper.png"
    for tex in (tex_screen, tex_paper):
        if not tex.exists():
            raise SystemExit(f"missing texture {tex}; run scripts/make_wireless_hero_textures.py first")

    started = time.time()
    scene = reset_scene()
    device = setup_device(scene, args.device)

    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception as exc:                                    # pragma: no cover
        print("[hero3d] denoiser fallback:", exc, flush=True)
    scene.cycles.max_bounces = 8
    scene.cycles.glossy_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.film_transparent = True
    scene.render.resolution_x = args.size
    scene.render.resolution_y = args.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 35
    scene.render.use_persistent_data = True
    # Khronos PBR Neutral keeps brand colours (blue screen, gold coil, cyan
    # rim) saturated like the 2D FLUXPOP plates; older builds fall back to AgX.
    try:
        scene.view_settings.view_transform = "Khronos PBR Neutral"
        scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Punchy"
        except Exception:
            pass
    scene.view_settings.exposure = 0.0

    img_screen = bpy.data.images.load(str(tex_screen))
    img_screen.colorspace_settings.name = "sRGB"
    img_paper = bpy.data.images.load(str(tex_paper))
    img_paper.colorspace_settings.name = "sRGB"

    c_pad = bpy.data.collections.new("Pad")
    c_paper = bpy.data.collections.new("Paper")
    c_phone = bpy.data.collections.new("Phone")
    c_lights = bpy.data.collections.new("Lights")
    for c in (c_pad, c_paper, c_phone, c_lights):
        scene.collection.children.link(c)

    build_pad(c_pad, None)
    build_paper(c_paper, img_paper)
    build_phone(c_phone, img_screen)
    build_lights(scene, c_lights)
    cam = build_camera(scene, c_lights)
    bpy.context.view_layer.update()

    for obj in c_lights.all_objects:
        obj.visible_camera = False

    layer_colls = {"pad": c_pad, "paper": c_paper, "phone": c_phone}
    meta = {
        "blender": bpy.app.version_string,
        "device": device,
        "samples": args.samples,
        "size": args.size,
        "camera": {"lens": CAM_LENS, "dist": CAM_DIST, "elev_deg": round(math.degrees(CAM_ELEV), 2),
                   "azim_deg": round(math.degrees(CAM_AZIM), 2),
                   "target": [round(v, 3) for v in CAM_TARGET]},
        "layers": {},
    }

    for layer in [s.strip() for s in args.layers.split(",") if s.strip()]:
        for name, coll in layer_colls.items():
            for obj in coll.all_objects:
                obj.visible_camera = (name == layer)
                obj.visible_shadow = True
                obj.visible_diffuse = True
                obj.visible_glossy = True
                obj.visible_transmission = True
        path = out_dir / f"hero3d_{layer}{args.suffix}.png"
        scene.render.filepath = str(path)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        meta["layers"][layer] = {"file": path.name, "seconds": round(dt, 2),
                                 "bbox": layer_bbox(path, args.size)}
        print(f"[hero3d] {layer}: {dt:.1f}s -> {path.name} bbox={meta['layers'][layer]['bbox']}",
              flush=True)

    if args.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save_blend).resolve()))

    if not args.suffix:
        (out_dir / "hero3d_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[hero3d] done in {time.time() - started:.1f}s on {device}", flush=True)


if __name__ == "__main__":
    main()
