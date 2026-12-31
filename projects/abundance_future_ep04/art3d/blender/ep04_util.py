"""Episode 04 local 3D asset helpers (sets, props, Eloi, stage dressing).

All of this is Ep04-local. The read-only time_machine_ch1 room builder (bgm) is
used for its geometry/material primitives; nothing in time_machine_ch1 or the
original 2D plates (art/plates) is modified.
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Euler, Matrix, Vector

# ---------------------------------------------------------------- palette
EXTRA_PALETTE = {
    # shared prop colours
    "brass": "#c28d3f", "brass_dark": "#8a6633", "nickel": "#a4a9ae",
    "ivory": "#f1e6cd", "saddle": "#6b3a22", "crystal": "#bfe2e8",
    "lever_white": "#f7f2e6", "iron_dark": "#2c3037", "steel": "#7d858d",
    "cloth_cream": "#e8dac0", "cloth_shadow": "#b9a88c", "runner_red": "#8c2f26",
    "plate_white": "#f2ead9", "plate_shade": "#c9bfa9", "food_roast": "#8a4c2c",
    "food_potato": "#d9a44c", "food_green": "#5f8a45", "gravy": "#5c3320",
    "wine_red": "#7a1f2b", "bottle_green": "#2f4a34", "paper_cream": "#efe2c8",
    "paper_line": "#cdbb9c", "leaf_green": "#4f8a3f", "leaf_dark": "#2f5a30",
    "leaf_lime": "#86b25a", "flower_white": "#f6f1e4", "flower_centre": "#e2b34a",
    "flower_pink": "#e9a7b4", "cut_red": "#9a2d26", "smear_green": "#4f7a3a",
    "dust": "#b6a48c", "passage_dark": "#141a26", "passage_blue": "#3f6f9c",
    "passage_blue_dark": "#1a2b44", "night_blue": "#2a3550",
    # lab
    "lab_wall": "#62798f", "lab_wall_dark": "#3f5065", "lab_floor_a": "#5c4a3c",
    "lab_floor_b": "#4e3e33", "lab_sky": "#cfe9f4", "lab_sky_hi": "#eaf6fb",
    "lab_frame": "#2f3742", "bench_wood": "#8a5a36", "bench_edge": "#5f3c24",
    "jar_red": "#b5533c", "jar_amber": "#c98f3f", "jar_green": "#5d7f52",
    "jar_blue": "#4f6f8f", "jar_cream": "#d9c9a4", "oil_can": "#c1923f",
    "paper_blue": "#b9c9d6", "chalk_white": "#e8e4d8", "dial_face": "#f1e7d0",
    # time stream
    "stream_cream": "#ffe7b4", "stream_gold": "#ffd98a", "stream_blue": "#b9dcec",
    "stream_deep": "#2c4a66", "tower_dark": "#283653", "tower_mid": "#3c4f7a",
    "tower_light": "#6f86ad", "tower_window": "#ffd98a", "future_green": "#a9c777",
    "future_green_dark": "#6f9655", "future_tower": "#cdd6bd", "future_tower_sh": "#8f9c88",
    "streak_grey": "#b6c3cf", "stone_brick": "#8d8a84", "stone_brick_d": "#696661",
    "stone_mortar": "#4a4844", "ghost_dark": "#1c1f28",
    # lawn / sphinx / Eloi
    "grass": "#6f9a4e", "grass_dark": "#4a7038", "grass_light": "#95b862",
    "bush": "#33562f", "bush_dark": "#223a28", "bush_hi": "#4b7a45",
    "statue": "#efe8d6", "statue_shade": "#b9b2a2", "statue_line": "#6f6a5c",
    "plinth": "#cbbfa6", "plinth_dark": "#9d927c", "hail": "#eef4f6",
    "sky_gold_top": "#bcd3d6", "sky_gold_bottom": "#f6e6b4",
    "sky_hail_top": "#8e9aa3", "sky_hail_bottom": "#c3cacb",
    "sky_dusk_top": "#2c2450", "sky_dusk_mid": "#7a4a78", "sky_dusk_bottom": "#e09866",
    "dusk_grass": "#3f5a44", "dusk_grass_dark": "#26382f", "dusk_bush": "#22382f",
    "dusk_bush_hi": "#3b5747", "dusk_statue": "#b0a2b8", "dusk_statue_sh": "#6e6480",
    "dusk_rim": "#f0a878", "dusk_leaf": "#1a2a24", "dusk_leaf_hi": "#43604a",
    "eloi_skin": "#dcd6e8", "eloi_skin_sh": "#9a94b6", "eloi_hair": "#3a3348",
    "eloi_hair_hi": "#5a5270", "eloi_tunic": "#c9c2dc", "eloi_tunic_sh": "#8983a6",
    "eloi_eye": "#f6f2ff", "eloi_iris": "#5a4b7a", "eloi_pupil": "#1c1726",
    "dusk_eloi_skin": "#a99fc4", "dusk_eloi_skin_sh": "#5a5278",
    "dusk_eloi_tunic": "#8c86a8", "dusk_eloi_tunic_sh": "#4a4560",
    "dusk_eloi_eye": "#fbf8ff", "dusk_eloi_iris": "#8f7fc0",
    # branded dark cards
    "espresso": "#1e1b17", "brand_gold": "#d6a454", "brand_cream": "#f4eee3",
    "gold": "#d4af37",
}


def register_palette(bgm):
    pal = bgm.CFG.setdefault("palette", {})
    for k, v in EXTRA_PALETTE.items():
        pal.setdefault(k, v)


def fm(bgm, hexv, mode="glow"):
    """Material for an ad-hoc hex colour (registered into the in-memory palette)."""
    register_palette(bgm)
    key = "c_" + hexv.lstrip("#").lower()
    bgm.CFG["palette"].setdefault(key, "#" + hexv.lstrip("#"))
    return bgm.material(key, mode)


def km(bgm, key, mode="form"):
    register_palette(bgm)
    return bgm.material(key, mode)


def linear(hexv):
    h = hexv.lstrip("#")[:6]
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def gradient_mat(name, bottom_hex, top_hex, axis="Z", mid_hex=None, mid_pos=0.5, interp="LINEAR"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = interp
    nt.links.new(sep.outputs[axis], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position = 0.0
    e[0].color = (*linear(bottom_hex), 1.0)
    e[1].position = 1.0
    e[1].color = (*linear(top_hex), 1.0)
    if mid_hex:
        m = ramp.color_ramp.elements.new(mid_pos)
        m.color = (*linear(mid_hex), 1.0)
    nt.links.new(ramp.outputs[0], emit.inputs["Color"])
    return mat


def alpha_mat(bgm, name, hexv, alpha=0.4):
    """Transparent-mix emission material (ghosts / speed blurs / hail veil)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*linear(hexv), 1.0)
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 1.0 - alpha
    nt.links.new(emit.outputs[0], mix.inputs[1])
    nt.links.new(trans.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def mark_bg(*objs):
    for o in objs:
        if o is not None:
            o["ep04_noink"] = 1
    return objs[0] if objs else None


def mark_flat(*objs):
    """tag objects that should also stay out of ink (aliases)."""
    return mark_bg(*objs)


def G(bgm, name, loc=(0.0, 0.0, 0.0), turn=0.0, parent=None, scale=None):
    root = bgm.group(name, loc, turn)
    if parent is not None:
        root.parent = parent
    if scale is not None:
        root.scale = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    return root


def ring_yz(bgm, name, centre, ry, rz, radius, mat, parent, n=28):
    cx, cy, cz = centre
    pts = [(cx, cy + ry * math.cos(2 * math.pi * i / n), cz + rz * math.sin(2 * math.pi * i / n))
           for i in range(n + 1)]
    return bgm.tube(name, pts, radius, mat, parent)


def ring_xz(bgm, name, centre, rx, rz, radius, mat, parent, n=24):
    cx, cy, cz = centre
    pts = [(cx + rx * math.cos(2 * math.pi * i / n), cy, cz + rz * math.sin(2 * math.pi * i / n))
           for i in range(n + 1)]
    return bgm.tube(name, pts, radius, mat, parent)


def ring_xy(bgm, name, centre, rx, ry, radius, mat, parent, n=24):
    cx, cy, cz = centre
    pts = [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n), cz)
           for i in range(n + 1)]
    return bgm.tube(name, pts, radius, mat, parent)


def helix(bgm, name, p0, p1, coil_r, turns, phase, radius, mat, parent, n=64):
    """Helix around the straight axis p0 -> p1."""
    a, b = Vector(p0), Vector(p1)
    d = b - a
    L = d.length
    d.normalize()
    side = d.orthogonal().normalized()
    up = d.cross(side)
    pts = []
    for i in range(n + 1):
        u = i / n
        ang = phase + 2 * math.pi * turns * u
        p = a + d * (L * u) + side * (coil_r * math.cos(ang)) + up * (coil_r * math.sin(ang))
        pts.append(tuple(p))
    return bgm.tube(name, pts, radius, mat, parent)


def disc(bgm, name, centre, r, thick, mat, parent, axis="-Y", seg=24, profile=None):
    """Lathe disc whose axis points along the given world axis."""
    prof = profile or [(max(r * 0.03, 0.0005), -thick / 2), (r, -thick / 2), (r, thick / 2),
                       (max(r * 0.03, 0.0005), thick / 2)]
    obj = bgm.lathe(name, prof, (0.0, 0.0, 0.0), mat, parent, segments=seg)
    obj.location = centre
    if axis == "-Y":
        obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    elif axis == "+Y":
        obj.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    elif axis == "+X":
        obj.rotation_euler = (0.0, math.radians(90.0), 0.0)
    elif axis == "-X":
        obj.rotation_euler = (0.0, math.radians(-90.0), 0.0)
    return obj


def sphere(bgm, name, centre, r, mat, parent, seg=14, rings=7, squash=(1.0, 1.0, 1.0)):
    """Lathe sphere (axis Z) with optional non-uniform scale."""
    prof = []
    for i in range(rings + 1):
        a = -math.pi / 2 + math.pi * i / rings
        prof.append((max(0.0005, r * math.cos(a)), r * math.sin(a)))
    obj = bgm.lathe(name, prof, centre, mat, parent, segments=seg)
    obj.scale = squash
    return obj


def prism_xz(bgm, name, pts, y, depth, mat, parent=None):
    return bgm.prism(name, pts, y, depth, mat, parent)


def tube_path(bgm, name, pts, radius, mat, parent=None):
    return bgm.tube(name, pts, radius, mat, parent)


def rot_pts_about(pts, origin, deg_xyz):
    """Rotate local points (about origin) by XYZ euler degrees, then offset."""
    M = Euler([math.radians(a) for a in deg_xyz], "XYZ").to_matrix()
    o = Vector(origin)
    return [tuple(o + M @ Vector(p)) for p in pts]


def linear_gradient_bg(bgm, name, width, height, y, bottom_hex, top_hex, axis="Z",
                       x=0.0, z_center=2.5, mid_hex=None, mid_pos=0.5, thick=0.04):
    """Large vertical gradient backdrop plane (faces -Y by default) with no ink."""
    mat = gradient_mat("grad_" + name, bottom_hex, top_hex, axis=axis, mid_hex=mid_hex, mid_pos=mid_pos)
    o = bgm.box(name, (x, y, z_center), (width, thick, height), mat)
    mark_bg(o)
    return o


# ---------------------------------------------------------------- clocks
def make_clock(bgm, name, radius, hour_deg, minute_deg, parent=None, loc=(0, 0, 0),
               bezel_mat=None, face_mat=None, tick_mat=None, hand_mat=None,
               bezel_w=0.16, second_deg=None, ticks=12, numerals=False):
    """Clock in the local XZ plane facing local -Y. Angles clockwise from 12."""
    register_palette(bgm)
    root = G(bgm, name, loc, 0.0, parent=parent)
    r = radius
    bezel = bezel_mat or km(bgm, "brass_dark", "form")
    face = face_mat or km(bgm, "dial_face", "glow")
    tick = tick_mat or km(bgm, "passage_dark", "glow")
    hand = hand_mat or km(bgm, "passage_dark", "glow")
    # outer bezel + inner dark ring + face
    disc(bgm, name + "_bezel", (0, 0.0, 0), r, 0.07, bezel, root, "-Y", seg=36)
    disc(bgm, name + "_bezel_in", (0, -0.045, 0), r * (1 - bezel_w * 0.55), 0.03, tick, root, "-Y", seg=36)
    disc(bgm, name + "_face", (0, -0.065, 0), r * (1 - bezel_w), 0.02, face, root, "-Y", seg=36)
    rr = r * (1 - bezel_w) * 0.80
    for i in range(ticks):
        a = 2 * math.pi * i / ticks
        big = (i % 3 == 0)
        ln = r * (0.17 if big else 0.10) * (1 - bezel_w)
        w = r * (0.045 if big else 0.028)
        tk = bgm.box(name + "_tick", (math.sin(a) * rr, -0.082, math.cos(a) * rr),
                     (w, 0.012, ln), tick, root)
        tk.rotation_euler = (0.0, a, 0.0)
    # hands: hinge groups
    for hn, ang, ln, wd, yoff in (("hour", hour_deg, r * 0.44, r * 0.075, -0.098),
                                  ("minute", minute_deg, r * 0.64, r * 0.055, -0.108)):
        piv = G(bgm, name + "_" + hn, (0, yoff, 0), 0.0, parent=root)
        piv.rotation_euler = (0.0, math.radians(ang), 0.0)
        bgm.box(name + "_" + hn + "_bar", (0, 0, ln * 0.5), (wd, 0.016, ln), hand, piv, bevel=wd * 0.25)
    if second_deg is not None:
        piv = G(bgm, name + "_sec", (0, -0.118, 0), 0.0, parent=root)
        piv.rotation_euler = (0.0, math.radians(second_deg), 0.0)
        bgm.box(name + "_sec_bar", (0, 0, r * 0.30), (r * 0.025, 0.012, r * 0.66),
                fm(bgm, "#b64a36", "glow"), piv)
    disc(bgm, name + "_hub", (0, -0.122, 0), r * 0.085, 0.03, bezel, root, "-Y", seg=14)
    return root


def hhmm_angles(hour, minute):
    h = (hour % 12) * 30.0 + minute * 0.5
    m = minute * 6.0
    return h, m


def build_streaks(bgm, name, parent, count, seed, xr, yr, zr, len_rng, h_rng, colours,
                  depth_rng=(0.0, 0.12), dir_x=1.0, y_spread=None, yaw_jitter=0.0):
    """Horizontal speed-light dashes (boxes). Random but deterministic."""
    rng = random.Random(seed)
    objs = []
    for i in range(count):
        col = colours[i % len(colours)]
        L = rng.uniform(*len_rng)
        h = rng.uniform(*h_rng)
        x = rng.uniform(*xr)
        y = rng.uniform(*(y_spread or yr))
        z = rng.uniform(*zr)
        mat = fm(bgm, col, "glow")
        o = bgm.box(f"{name}_{i}", (x, y, z), (L, rng.uniform(*depth_rng), h), mat, parent)
        o["ep04_noink"] = 1
        if yaw_jitter:
            o.rotation_euler = (0.0, math.radians(rng.uniform(-yaw_jitter, yaw_jitter)), 0.0)
        objs.append(o)
    return objs


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)
