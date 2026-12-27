"""The Time Machine, Chapter 1: Victorian after-dinner room (empty background plate).

Blender 4.2 LTS, headless, no external assets:

    blender -b --factory-startup --python-exit-code 1 -P build_scene.py -- \
        --config scene_config.json --mode preview

Look: flat emission materials with exactly two tones per material (lit and
shadow) plus Freestyle ink lines. No Blender lamps are used; the tone is decided
in the shader, so colours match the config and renders are noise-free.

Axes: +X right, +Y away from the camera, +Z up. Units are metres.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # must precede bmesh when run as a Python module
import bmesh
from mathutils import Vector

WALL_Y = 4.0                      # back wall plane [pared]
FIRE_POS = (0.0, 3.3, 0.55)       # centre of the warm light pool
KEY_POS = (0.0, -0.3, 3.0)        # decides lit/shadow sides of furniture
LAMPS = [(-1.78, 3.72, 2.32), (1.78, 3.72, 2.32),
         (-1.02, 3.42, 1.90), (1.02, 3.42, 1.90)]

CFG = {}
MATS = {}


# ---------------------------------------------------------------- materials
def linear(hex_colour):
    """'#rrggbb' (sRGB) to linear RGB."""
    h = hex_colour.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def shadow_of(rgb):
    tint = linear(CFG["palette"]["shadow_tint"])
    k = CFG["lighting"]["shadow_strength"]
    return [c * (1 - k + k * t * 1.6) for c, t in zip(rgb, tint)]


def material(key, mode="form"):
    """mode: 'form' (tone by surface direction), 'pool' (tone by distance to
    fire and lamps), 'glow' (single bright tone)."""
    name = f"{key}_{mode}"
    if name in MATS:
        return MATS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    out = new("ShaderNodeOutputMaterial")
    emit = new("ShaderNodeEmission")
    link(emit.outputs["Emission"], out.inputs["Surface"])
    lit = linear(CFG["palette"][key])
    if mode == "glow":
        emit.inputs["Color"].default_value = (*lit, 1)
        MATS[name] = mat
        return mat

    def math_node(op, a, b):
        n = new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs["Value"]

    def vector_node(op, a, b=None):
        n = new("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs["Value" if op in {"DOT_PRODUCT", "DISTANCE"} else "Vector"]

    geo = new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    if mode == "form":
        to_key = vector_node("NORMALIZE", vector_node("SUBTRACT", KEY_POS, pos))
        is_lit = math_node("GREATER_THAN",
                           vector_node("DOT_PRODUCT", geo.outputs["Normal"], to_key), 0.32)
    else:
        light = CFG["lighting"]
        is_lit = math_node("LESS_THAN", vector_node("DISTANCE", pos, FIRE_POS),
                           light["fire_pool_radius"])
        if CFG["visibility"]["lamps"]:
            for lamp in LAMPS:
                near = math_node("LESS_THAN", vector_node("DISTANCE", pos, lamp),
                                 light["lamp_pool_radius"])
                is_lit = math_node("MAXIMUM", is_lit, near)

    mix = new("ShaderNodeMix")
    mix.data_type = "RGBA"
    colour_in = [s for s in mix.inputs if s.type == "RGBA"]   # sockets A, B
    link(is_lit, mix.inputs[0])
    colour_in[0].default_value = (*shadow_of(lit), 1)
    colour_in[1].default_value = (*lit, 1)
    link(next(s for s in mix.outputs if s.type == "RGBA"), emit.inputs["Color"])
    MATS[name] = mat
    return mat


# ---------------------------------------------------------------- geometry
def make(name, verts, faces, mat, parent=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


def box(name, centre, size, mat, parent=None, bevel=0.0):
    cx, cy, cz = centre
    hx, hy, hz = (s / 2 for s in size)
    v = [(cx + x * hx, cy + y * hy, cz + z * hz)
         for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4),
         (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    obj = make(name, v, f, mat, parent)
    if bevel:
        mod = obj.modifiers.new("soft", "BEVEL")
        mod.width, mod.segments = bevel, 4
    return obj


def prism(name, outline_xz, y, depth, mat, parent=None):
    """Extrude a polygon drawn in the X/Z plane towards +Y."""
    n = len(outline_xz)
    v = [(x, y, z) for x, z in outline_xz] + [(x, y + depth, z) for x, z in outline_xz]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    f += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return make(name, v, f, mat, parent)


def lathe(name, profile, centre, mat, parent=None, segments=24, wave=0.0, lobes=6):
    """Spin an (radius, height) profile. 'wave' scallops the last ring (petals)."""
    cx, cy, cz = centre
    v, f = [], []
    for k, (r, z) in enumerate(profile):
        tip = wave if k == len(profile) - 1 else 0.0
        for i in range(segments):
            a = 2 * math.pi * i / segments
            petal = abs(math.cos(a * lobes / 2)) ** 3
            rr = r * (1 + tip * petal)
            v.append((cx + rr * math.cos(a), cy + rr * math.sin(a), cz + z + tip * petal * 0.08))
    for k in range(len(profile) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            f.append((k * segments + i, k * segments + j,
                      (k + 1) * segments + j, (k + 1) * segments + i))
    return make(name, v, f, mat, parent)


def tube(name, points, radius, mat, parent=None):
    """Thin square-section bar through a list of points."""
    pts = [Vector(p) for p in points]
    v, f = [], []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.orthogonal().normalized()
        up = d.cross(side)
        v += [p + side * radius, p + up * radius, p - side * radius, p - up * radius]
    for i in range(len(pts) - 1):
        for j in range(4):
            a, b = i * 4 + j, i * 4 + (j + 1) % 4
            f.append((a, b, b + 4, a + 4))
    return make(name, v, f, mat, parent)


def group(name, location=(0, 0, 0), turn=0.0):
    obj = bpy.data.objects.new(name, None)
    obj.location = location
    obj.rotation_euler.z = turn
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------- room
def build_room():
    wall = material("wallpaper", "pool")
    motif = material("wallpaper_motif", "pool")
    wood = material("wood", "pool")
    raised = material("wood_light", "pool")

    box("back_wall", (0, WALL_Y + 0.1, 2.2), (8, 0.2, 4.4), wall)
    # wallpaper: narrow stripes and small diamonds [rombos]
    for i in range(-8, 9):
        x = i * 0.36
        box("stripe", (x, WALL_Y - 0.003, 2.45), (0.025, 0.006, 2.5), motif)
        for row in range(8):
            z = 1.4 + row * 0.3 + (0.15 if i % 2 else 0)
            prism("diamond", [(x + 0.18, z - 0.06), (x + 0.22, z),
                              (x + 0.18, z + 0.06), (x + 0.14, z)],
                  WALL_Y - 0.006, 0.004, motif)
    # wainscot, rails and cornice
    box("wainscot", (0, WALL_Y - 0.04, 0.55), (8, 0.08, 1.1), wood)
    for i in range(-5, 6):
        box("panel_frame", (i * 0.56, WALL_Y - 0.095, 0.56), (0.42, 0.03, 0.72), raised)
        box("panel_inset", (i * 0.56, WALL_Y - 0.115, 0.56), (0.28, 0.02, 0.56), wood)
    box("skirting", (0, WALL_Y - 0.11, 0.08), (8, 0.06, 0.16), raised)
    box("dado_rail", (0, WALL_Y - 0.11, 1.13), (8, 0.07, 0.08), raised)
    box("picture_rail", (0, WALL_Y - 0.04, 3.55), (8, 0.06, 0.06), raised)
    box("cornice", (0, WALL_Y - 0.12, 3.93), (8, 0.24, 0.14), raised)
    box("cornice_cap", (0, WALL_Y - 0.17, 4.05), (8, 0.34, 0.1), wood)

    ceiling = material("ceiling", "pool")
    box("ceiling", (0, 1.0, 4.2), (8, 6.2, 0.2), ceiling)
    for y in (3.0, 1.8, 0.6):
        box("beam", (0, y, 4.04), (8, 0.14, 0.12), wood)

    floor = material("floor", "pool")
    for i in range(-10, 11):
        box("plank", (i * 0.3, 0.4, -0.05), (0.294, 7.2, 0.1), floor)


def build_rug():
    base = material("rug", "pool")
    accent = material("rug_accent", "pool")
    wood = material("wood", "pool")
    y0 = 0.9
    for n, (w, d, mat) in enumerate([(3.1, 3.9, base), (2.8, 3.6, accent), (2.68, 3.48, wood),
                                     (2.3, 3.1, accent), (2.2, 3.0, base)]):
        box("rug_band", (0, y0, 0.006 + n * 0.003), (w, d, 0.004), mat)
    for n, (r, mat) in enumerate([(0.7, accent), (0.55, wood), (0.3, accent), (0.18, base)]):
        pts = []
        for i in range(32):
            a = 2 * math.pi * i / 32
            rr = r * (1 + 0.12 * math.cos(8 * a))
            pts.append((rr * math.cos(a), y0 + rr * math.sin(a), 0.024 + n * 0.003))
        make("rug_medallion", pts, [tuple(range(32))], mat)


def build_fireplace():
    root = group("fireplace")
    stone = material("stone", "pool")
    wood = material("wood", "pool")
    raised = material("wood_light", "pool")
    dark = material("firebox", "glow")
    front = WALL_Y - 0.42

    box("hearth", (0, front - 0.28, 0.05), (2.35, 0.9, 0.1), stone, root)
    box("chimney_breast", (0, WALL_Y - 0.19, 0.85), (2.1, 0.3, 1.5), wood, root)
    box("stone_surround", (0, front + 0.04, 0.72), (1.66, 0.12, 1.24), stone, root)
    # arched opening drawn just in front of the stone
    arch = [(-0.6, 0.1), (0.6, 0.1)]
    arch += [(0.6 * math.cos(a), 0.78 + 0.36 * math.sin(a))
             for a in (math.pi * i / 16 for i in range(17))]
    prism("firebox", arch, front - 0.03, 0.02, dark, root)
    for side in (-1, 1):
        x = side * 0.99
        box("pilaster", (x, front, 0.76), (0.3, 0.2, 1.42), raised, root)
        box("pilaster_inset", (x, front - 0.11, 0.74), (0.14, 0.03, 0.96), wood, root)
        box("pilaster_foot", (x, front - 0.02, 0.19), (0.36, 0.26, 0.18), wood, root)
        box("corbel", (x, front - 0.08, 1.4), (0.2, 0.3, 0.16), wood, root, bevel=0.05)
    box("frieze", (0, front, 1.44), (1.7, 0.18, 0.2), raised, root)
    box("mantel_shelf", (0, front - 0.08, 1.56), (2.44, 0.42, 0.09), raised, root)

    # flames [llamas]: three nested flat shapes
    shape = [(-0.42, 0.24), (-0.46, 0.5), (-0.27, 0.42), (-0.2, 0.82), (-0.05, 0.56),
             (0.06, 0.96), (0.17, 0.55), (0.3, 0.74), (0.3, 0.46), (0.45, 0.54), (0.4, 0.24)]
    for n, (key, s) in enumerate([("flame_outer", 1.0), ("flame_mid", 0.72), ("flame_core", 0.44)]):
        prism(key, [(x * s, 0.24 + (z - 0.24) * s) for x, z in shape],
              front - 0.05 - n * 0.02, 0.01, material(key, "glow"), root)
    iron = material("firebox", "glow")
    for z, w in ((0.21, 0.98), (0.14, 0.86)):
        box("log", (0, front - 0.11, z), (w, 0.08, 0.075), wood, root, bevel=0.03)
    for i in range(-3, 4):
        box("grate_bar", (i * 0.15, front - 0.17, 0.2), (0.025, 0.025, 0.2), iron, root)
    box("fender", (0, front - 0.68, 0.19), (2.2, 0.05, 0.05), raised, root)
    for side in (-1.08, 1.08):
        box("fender_post", (side, front - 0.68, 0.14), (0.08, 0.08, 0.2), raised, root)

    # plain framed landscape above the mantel (no portraits, no mirror)
    y = WALL_Y - 0.09
    box("frame_outer", (0, y, 2.42), (1.42, 0.09, 1.16), raised, root)
    box("frame_inner", (0, y - 0.05, 2.42), (1.24, 0.02, 0.98), wood, root)
    box("sky", (0, y - 0.065, 2.42), (1.12, 0.01, 0.86), material("rug_accent", "glow"), root)
    prism("far_hill", [(-0.56, 1.99), (0.56, 1.99), (0.56, 2.3), (0.2, 2.46), (-0.15, 2.22),
                       (-0.4, 2.36), (-0.56, 2.28)], y - 0.08, 0.008,
          material("wallpaper_motif", "glow"), root)
    prism("near_hill", [(-0.56, 1.99), (0.56, 1.99), (0.56, 2.08), (0.1, 2.14), (-0.3, 2.22),
                        (-0.56, 2.12)], y - 0.092, 0.008, material("wood", "glow"), root)
    for x, w, h, key in [(-0.82, 0.06, 0.2, "curtain"), (-0.75, 0.05, 0.17, "chair"),
                         (-0.68, 0.07, 0.19, "wood_light"), (0.72, 0.2, 0.06, "curtain")]:
        box("book", (x, front - 0.1, 1.605 + h / 2), (w, 0.14, h), material(key), root)


def build_lily(position, anchor, root):
    """One silver lily lamp: curved stem, scalloped cup, small bulb."""
    silver = material("silver")
    x, y, z = position
    ax, ay, az = anchor
    mid = ((ax + x) / 2, (ay + y) / 2, min(az, z - 0.08) - 0.1)
    curve = []
    for i in range(9):
        t = i / 8
        curve.append(tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * m + t * t * b
                           for a, m, b in zip(anchor, mid, (x, y, z - 0.08))))
    tube("lily_stem", curve, 0.014, silver, root)
    lathe("lily_cup", [(0.018, -0.08), (0.05, -0.05), (0.07, 0.02), (0.085, 0.08)],
          (x, y, z), silver, root, wave=0.55)
    lathe("bulb", [(0.012, 0.0), (0.045, 0.06), (0.048, 0.1), (0.03, 0.15), (0.002, 0.175)],
          (x, y, z), material("bulb", "glow"), root, segments=16)


def build_lamps():
    root = group("lamps")
    silver = material("silver")
    for side in (-1, 1):
        x = side * 1.78
        anchor = (x, WALL_Y - 0.05, 2.0)
        lathe("sconce_boss", [(0.002, -0.14), (0.085, -0.05), (0.085, 0.05), (0.002, 0.14)],
              anchor, silver, root, segments=8)
        build_lily((x - 0.17, 3.72, 2.32), anchor, root)
        build_lily((x + 0.17, 3.72, 2.32), anchor, root)
        # mantel lamp
        mx = side * 1.02
        lathe("lamp_foot", [(0.002, 0), (0.1, 0.0), (0.035, 0.04), (0.02, 0.09)],
              (mx, 3.42, 1.605), silver, root)
        build_lily((mx, 3.42, 1.90), (mx, 3.42, 1.68), root)


def build_curtains():
    root = group("curtains")
    cloth = material("curtain")
    raised = material("wood_light", "pool")
    for side in (-1, 1):
        cols, rows = 48, 24
        v, f = [], []
        for r in range(rows + 1):
            z = 3.72 * r / rows
            pinch = math.exp(-((z - 1.25) / 0.55) ** 2)     # tie-back waist
            inner = 2.05 + 0.3 * pinch
            for c in range(cols + 1):
                u = c / cols
                x = inner + (3.05 - inner) * u
                y = WALL_Y - 0.3 + 0.09 * math.sin(u * math.pi * 11)
                v.append((side * x, y, z))
        for r in range(rows):
            for c in range(cols):
                a = r * (cols + 1) + c
                f.append((a, a + 1, a + cols + 2, a + cols + 1))
        make("curtain", v, f, cloth, root)
        box("tie_back", (side * 2.68, WALL_Y - 0.43, 1.25), (0.74, 0.04, 0.09),
            material("rug_accent"), root)
        box("pelmet", (side * 2.52, WALL_Y - 0.36, 3.72), (1.1, 0.2, 0.3), cloth, root)
        box("pelmet_trim", (side * 2.52, WALL_Y - 0.47, 3.56), (1.1, 0.03, 0.05), raised, root)


def build_chair(name, x, y, turn):
    """Deep adjustable armchair; front faces local -Y. All parts share one parent."""
    root = group(name, (x, y, 0), turn)
    root.scale = (0.85, 0.85, 0.85)
    fabric = material("chair")
    wood = material("wood_light")
    brass = material("rug_accent")
    for lx in (-0.33, 0.33):
        for ly in (-0.3, 0.3):
            lathe("leg", [(0.028, 0.02), (0.045, 0.14), (0.035, 0.2), (0.055, 0.27)],
                  (lx, ly, 0), wood, root, segments=10)
    box("seat_frame", (0, 0, 0.31), (0.8, 0.74, 0.1), wood, root, bevel=0.02)
    box("cushion", (0, -0.03, 0.43), (0.6, 0.68, 0.17), fabric, root, bevel=0.07)
    # reclined, buttoned back with a rounded crest
    lean = 0.2
    back = [(-0.34, 0.36), (0.34, 0.36), (0.37, 0.9)]
    back += [(0.37 * math.cos(a), 0.96 + 0.2 * math.sin(a))
             for a in (math.pi * i / 14 for i in range(15))]
    back += [(-0.37, 0.9)]
    n = len(back)
    verts = [(bx, 0.24 + (bz - 0.36) * lean + d, bz) for d in (0, 0.15) for bx, bz in back]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    make("backrest", verts, faces, fabric, root)
    for bz, xs in ((0.66, (-0.16, 0.16)), (0.82, (0.0,)), (0.98, (-0.16, 0.16))):
        for bx in xs:
            box("button", (bx, 0.232 + (bz - 0.36) * lean, bz), (0.035, 0.02, 0.035), wood, root)
    for side in (-0.39, 0.39):
        for ly in (-0.27, 0.22):
            box("arm_post", (side, ly, 0.5), (0.07, 0.07, 0.34), wood, root)
        box("arm_rail", (side, -0.02, 0.68), (0.11, 0.7, 0.06), wood, root, bevel=0.02)
        box("arm_pad", (side, 0.0, 0.73), (0.13, 0.5, 0.08), fabric, root, bevel=0.035)
        # ratchet disc: the "adjustable" mechanism
        lathe("knob", [(0.002, -0.03), (0.055, -0.02), (0.055, 0.02), (0.002, 0.03)],
              (side * 1.12, 0.27, 0.56), brass, root, segments=12)


def build_side_table(name, x, y):
    root = group(name, (x, y, 0))
    wood = material("wood_light")
    lathe("table", [(0.002, 0.02), (0.19, 0.02), (0.05, 0.08), (0.03, 0.3), (0.055, 0.4),
                    (0.028, 0.55), (0.04, 0.66), (0.25, 0.67), (0.25, 0.71), (0.002, 0.712)],
          (0, 0, 0), wood, root)
    for gx, gy in ((-0.08, -0.04), (0.09, 0.07)):
        c = (gx, gy, 0.714)
        glass, drink = material("glass"), material("drink", "glow")
        lathe("glass_foot", [(0.002, 0), (0.045, 0.002), (0.008, 0.012), (0.007, 0.08)],
              c, glass, root, segments=16)
        lathe("drink", [(0.008, 0.08), (0.04, 0.11), (0.05, 0.16)], c, drink, root, segments=16)
        lathe("bowl_top", [(0.05, 0.16), (0.048, 0.215)], c, glass, root, segments=16)
        for bx, bz in ((-0.012, 0.12), (0.014, 0.138), (0.0, 0.152)):
            box("bubble", (gx + bx, gy - 0.052, 0.714 + bz), (0.008, 0.004, 0.008),
                material("bulb", "glow"), root)


# ---------------------------------------------------------------- camera, render
def setup_camera():
    cam = bpy.data.cameras.new("MainCam")
    cam.lens = 31
    cam.sensor_fit = "VERTICAL"
    cam.sensor_height = 36
    cam.shift_y = 0.012          # level camera keeps verticals upright
    obj = bpy.data.objects.new("MainCam", cam)
    obj.location = (0, -4.5, 1.3)   # seated eye level
    obj.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = obj


def setup_render(mode, out_path):
    scene = bpy.context.scene
    settings = CFG["modes"][mode]
    scene.render.resolution_x, scene.render.resolution_y = settings["resolution"]
    scene.render.resolution_percentage = 100
    if CFG["engine"] == "CYCLES":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = settings["samples"]
        scene.cycles.use_denoising = False
        scene.cycles.use_adaptive_sampling = True   # "samples" is the ceiling
        scene.cycles.adaptive_threshold = 0.01
        scene.cycles.adaptive_min_samples = 8
        scene.cycles.device = "CPU"
    else:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = settings["samples"]
    scene.view_settings.view_transform = "Standard"   # exact config colours
    scene.view_settings.look = "None"
    scene.render.dither_intensity = 0.0
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(out_path)


def setup_outlines():
    scene = bpy.context.scene
    opts = CFG["outlines"]
    scene.render.use_freestyle = opts["enabled"]
    layer = scene.view_layers[0]
    layer.use_freestyle = opts["enabled"]
    if not opts["enabled"]:
        return
    fs = layer.freestyle_settings
    fs.crease_angle = math.radians(120)
    lineset = fs.linesets[0] if len(fs.linesets) else fs.linesets.new("ink")
    lineset.select_silhouette = True
    lineset.select_border = True
    lineset.select_crease = True
    lineset.select_contour = True
    lineset.select_external_contour = True
    lineset.select_material_boundary = True
    if lineset.linestyle is None:
        lineset.linestyle = bpy.data.linestyles.new("ink")
    lineset.linestyle.color = linear(opts["color"])
    width = opts["width_px_at_2160"] * scene.render.resolution_x / 2160
    lineset.linestyle.thickness = max(width, 0.8)


# ---------------------------------------------------------------- config, CLI
def load_config(path):
    cfg = json.loads(path.read_text(encoding="utf-8"))
    template = {
        "engine": None, "modes": {"preview": None, "final": None},
        "output": {"directory", "preview_name", "final_name", "save_blend"},
        "visibility": {"fireplace", "chairs", "side_tables", "curtains", "lamps", "rug"},
        "outlines": {"enabled", "width_px_at_2160", "color"},
        "lighting": {"fire_pool_radius", "lamp_pool_radius", "shadow_strength"},
        "palette": {"wallpaper", "wallpaper_motif", "wood", "wood_light", "floor", "ceiling",
                    "stone", "firebox", "chair", "curtain", "rug", "rug_accent", "silver",
                    "bulb", "flame_outer", "flame_mid", "flame_core", "drink", "glass",
                    "shadow_tint"},
    }
    if set(cfg) != set(template):
        raise SystemExit(f"Config keys differ: {sorted(set(cfg) ^ set(template))}")
    for section in ("output", "visibility", "outlines", "lighting", "palette"):
        diff = set(cfg[section]) ^ template[section]
        if diff:
            raise SystemExit(f"Config '{section}' keys differ: {sorted(diff)}")
    for mode in ("preview", "final"):
        if set(cfg["modes"].get(mode, {})) != {"resolution", "samples"}:
            raise SystemExit(f"modes.{mode} needs exactly 'resolution' and 'samples'")
    if cfg["engine"] not in ("CYCLES", "EEVEE"):
        raise SystemExit("engine must be CYCLES or EEVEE")
    if cfg["output"]["preview_name"].lower() == cfg["output"]["final_name"].lower():
        raise SystemExit("preview_name and final_name must differ")
    return cfg


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description="Victorian after-dinner room builder")
    p.add_argument("--config", type=Path, default=here / "scene_config.json")
    p.add_argument("--mode", choices=["preview", "final"], default="preview")
    p.add_argument("--out", type=Path, help="override the output PNG path")
    return p.parse_args(argv)


def build():
    MATS.clear()
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    show = CFG["visibility"]
    build_room()
    if show["rug"]:
        build_rug()
    if show["fireplace"]:
        build_fireplace()
    if show["lamps"]:
        build_lamps()
    if show["curtains"]:
        build_curtains()
    if show["chairs"]:
        for name, x, y, deg in [("chair_front_left", -1.23, 0.95, 52),
                                ("chair_front_right", 1.23, 0.95, -52),
                                ("chair_rear_left", -1.12, 2.7, 22),
                                ("chair_rear_right", 1.12, 2.7, -22)]:
            build_chair(name, x, y, math.radians(deg))
    if show["side_tables"]:
        build_side_table("table_left", -0.86, 1.45)
        build_side_table("table_right", 0.86, 1.45)
    setup_camera()


def main():
    args = parse_args()
    config_path = args.config.resolve()
    CFG.update(load_config(config_path))
    out = CFG["output"]
    out_dir = Path(out["directory"])
    if not out_dir.is_absolute():
        out_dir = config_path.parent / out_dir
    target = (args.out or out_dir / out[f"{args.mode}_name"]).resolve()
    if args.mode == "preview" and target.name.lower() == out["final_name"].lower():
        raise SystemExit("Preview may not use the final image's file name")
    target.parent.mkdir(parents=True, exist_ok=True)

    build()
    setup_render(args.mode, target)
    setup_outlines()
    if out["save_blend"]:
        blend = target.with_suffix(".blend")
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.render.render(write_still=True)
    if not target.is_file():
        raise SystemExit(f"Render finished but no file at {target}")
    print(f"OK {args.mode}: {target} ({len(bpy.data.objects)} objects)")


if __name__ == "__main__":
    main()
