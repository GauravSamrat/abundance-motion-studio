"""Episode 04 prop builders: tableware, cutlery, pocket watch, note, flower,
hand props, housekeeper speed blur and the Eloi (small figure + pale hand)."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from ep04_util import (G, alpha_mat, disc, fm, helix, km, linear, mark_bg, register_palette,
                       ring_xy, ring_xz, ring_yz, sphere, tube_path)

SILVER = "#cfccc6"


def _join(bgm, parts, name):
    bpy.ops.object.select_all(action="DESELECT")
    parts = [p for p in parts if p is not None]
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    obj = parts[0]
    obj.name = name
    obj.data.name = name
    return obj


# ---------------------------------------------------------------- cutlery
def make_spoon_obj(bgm, name="SpoonProp", mat=None):
    """Silver spoon. Origin at the grip, local +Z runs up the handle to the bowl."""
    register_palette(bgm)
    silver = mat or km(bgm, "silver", "form")
    root = G(bgm, "__spoon_tmp", (0, 0, 0))
    parts = []
    # handle: slim stem ending in a rounded paddle
    parts.append(bgm.lathe("sp_handle", [(0.002, -0.105), (0.010, -0.10), (0.008, -0.06), (0.0055, 0.0),
                                         (0.005, 0.06), (0.008, 0.10), (0.006, 0.135), (0.002, 0.14)],
                           (0, 0, 0), silver, root, segments=10))
    parts[-1].scale = (1.0, 0.45, 1.0)
    # neck + oval bowl (shallow lathe, scaled thin)
    parts.append(bgm.tube("sp_neck", [(0.0, 0.0, 0.135), (0.0, -0.004, 0.155), (0.0, -0.010, 0.172)],
                          0.0035, silver, root))
    bowl = bgm.lathe("sp_bowl", [(0.003, 0.0), (0.016, 0.004), (0.024, 0.013), (0.022, 0.026),
                                 (0.012, 0.036), (0.002, 0.039)], (0.0, -0.012, 0.168), silver, root, segments=16)
    bowl.scale = (0.82, 1.0, 1.15)
    bowl.rotation_euler = (math.radians(-18.0), 0.0, 0.0)
    parts.append(bowl)
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_fork_obj(bgm, name="ForkProp", mat=None):
    register_palette(bgm)
    silver = mat or km(bgm, "silver", "form")
    root = G(bgm, "__fork_tmp", (0, 0, 0))
    parts = []
    parts.append(bgm.lathe("fk_handle", [(0.002, -0.10), (0.011, -0.095), (0.009, -0.05), (0.006, 0.0),
                                         (0.006, 0.05), (0.009, 0.085), (0.004, 0.10)],
                           (0, 0, 0), silver, root, segments=10))
    parts[-1].scale = (1.0, 0.42, 1.0)
    parts.append(bgm.box("fk_head", (0.0, -0.002, 0.118), (0.026, 0.006, 0.036), silver, root, bevel=0.002))
    for i, tx in enumerate((-0.0105, -0.0035, 0.0035, 0.0105)):
        parts.append(bgm.box("fk_tine", (tx, -0.006, 0.158), (0.005, 0.005, 0.055), silver, root, bevel=0.0015))
        parts[-1].rotation_euler = (math.radians(-10.0), 0.0, 0.0)
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_knife_obj(bgm, name="KnifeProp", mat=None):
    register_palette(bgm)
    silver = mat or km(bgm, "silver", "form")
    root = G(bgm, "__knife_tmp", (0, 0, 0))
    parts = [bgm.box("kn_handle", (0, 0, -0.045), (0.02, 0.012, 0.095), silver, root, bevel=0.005),
             bgm.box("kn_blade", (0.004, 0, 0.065), (0.022, 0.005, 0.135), silver, root, bevel=0.004)]
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


# ---------------------------------------------------------------- tableware
def make_plate_obj(bgm, name="PlateProp", r=0.13, rim=True, mat=None):
    register_palette(bgm)
    white = mat or km(bgm, "plate_white", "form")
    shade = km(bgm, "plate_shade", "form")
    prof = [(0.002, 0.0), (r * 0.62, 0.0), (r * 0.66, 0.010), (r * 0.90, 0.016), (r, 0.026),
            (r * 0.985, 0.032), (r * 0.86, 0.024), (r * 0.60, 0.016), (0.002, 0.014)]
    p = bgm.lathe(name + "_dish", prof, (0, 0, 0), white, None, segments=28)
    inner = bgm.lathe(name + "_in", [(0.002, 0.016), (r * 0.56, 0.018), (r * 0.58, 0.020), (0.002, 0.019)],
                      (0, 0, 0), shade, None, segments=24)
    return _join(bgm, [p, inner], name)


def add_food_to_plate(bgm, parent, r=0.13, kind="roast"):
    """Stylised food on a plate (parent origin at plate base)."""
    register_palette(bgm)
    parts = []
    if kind == "roast":
        roast = km(bgm, "food_roast", "form")
        potato = km(bgm, "food_potato", "form")
        greens = km(bgm, "food_green", "form")
        gravy = km(bgm, "gravy", "form")
        for i, (x, y, a) in enumerate([(-0.028, 0.012, 20), (0.0, -0.006, -10), (0.026, 0.018, 35),
                                       (0.008, 0.032, 60)]):
            s = bgm.box("food_slice", (x, y, 0.048 + i * 0.004), (0.085, 0.045, 0.022), roast, parent, bevel=0.008)
            s.rotation_euler = (math.radians(8 * i - 5), 0.0, math.radians(a))
            parts.append(s)
        bgm.lathe("food_gravy", [(0.002, 0.0), (0.07, 0.0), (0.074, 0.004), (0.002, 0.006)],
                  (0.01, -0.012, 0.030), gravy, parent, segments=18)
        for x, y in ((-0.07, 0.03), (-0.055, -0.035), (0.072, -0.03)):
            p = sphere(bgm, "food_potato", (x, y, 0.058), 0.026, potato, parent, seg=10, rings=5,
                       squash=(1.15, 0.95, 0.85))
            parts.append(p)
        for x, y, a in ((-0.03, -0.065, 25), (0.03, -0.07, -20), (-0.085, -0.005, 70)):
            g = bgm.box("food_greens", (x, y, 0.050), (0.06, 0.035, 0.016), greens, parent, bevel=0.006)
            g.rotation_euler = (0.0, 0.0, math.radians(a))
            parts.append(g)
    return parts


def make_glass_obj(bgm, name, drink_key="drink", fill=0.8, drink_hex=None, empty=False):
    """Stemmed wine glass. Origin at the foot centre; height 0.215 m."""
    register_palette(bgm)
    glass = km(bgm, "glass", "form")
    parts = [bgm.lathe("gl_foot", [(0.002, 0), (0.045, 0.002), (0.008, 0.012), (0.007, 0.08)],
                       (0, 0, 0), glass, None, segments=16),
             bgm.lathe("gl_bowl", [(0.008, 0.075), (0.026, 0.098), (0.047, 0.128), (0.050, 0.16), (0.047, 0.215)],
                       (0, 0, 0), glass, None, segments=18)]
    if not empty:
        if drink_hex:
            dmat = fm(bgm, drink_hex, "glow")
        else:
            dmat = km(bgm, drink_key, "glow")
        top = 0.10 + 0.07 * fill
        parts.append(bgm.lathe("gl_drink", [(0.008, 0.080), (max(0.03, 0.036 + 0.012 * fill), top - 0.035),
                                            (max(0.02, 0.026 + 0.02 * fill), top)], (0, 0, 0), dmat, None, segments=18))
    obj = _join(bgm, parts, name)
    return obj


def make_bottle_obj(bgm, name="WineBottle", h=0.30):
    register_palette(bgm)
    glass = km(bgm, "bottle_green", "form")
    root = G(bgm, "__bottle_tmp", (0, 0, 0))
    parts = [
        bgm.lathe("bt_body", [(0.002, 0.0), (0.043, 0.0), (0.046, 0.02), (0.046, 0.17), (0.034, 0.215),
                              (0.016, 0.24), (0.015, 0.30), (0.017, 0.305), (0.002, 0.305)],
                  (0, 0, 0), glass, root, segments=16),
        bgm.lathe("bt_label", [(0.002, 0.085), (0.0475, 0.085), (0.0475, 0.155), (0.002, 0.155)],
                  (0, 0, 0), km(bgm, "paper_cream", "form"), root, segments=16),
        bgm.lathe("bt_foil", [(0.002, 0.268), (0.0175, 0.268), (0.0175, 0.305), (0.002, 0.305)],
                  (0, 0, 0), km(bgm, "runner_red", "form"), root, segments=12),
    ]
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_candle_obj(bgm, name="Candle", height=0.26, holder=True, flame=True):
    register_palette(bgm)
    brass = km(bgm, "brass", "form")
    ivory = km(bgm, "ivory", "form")
    root = G(bgm, "__candle_tmp", (0, 0, 0))
    parts = []
    if holder:
        parts.append(bgm.lathe("cd_stand", [(0.002, 0.0), (0.050, 0.0), (0.054, 0.010), (0.020, 0.022),
                                            (0.012, 0.05), (0.016, 0.075), (0.034, 0.088), (0.036, 0.10),
                                            (0.020, 0.094), (0.002, 0.090)], (0, 0, 0), brass, root, segments=14))
        base_z = 0.088
    else:
        base_z = 0.0
    parts.append(bgm.lathe("cd_wax", [(0.002, base_z), (0.016, base_z), (0.017, base_z + height - 0.01),
                                      (0.012, base_z + height), (0.002, base_z + height - 0.004)],
                           (0, 0, 0), ivory, root, segments=12))
    if flame:
        parts.append(bgm.lathe("cd_flame", [(0.002, base_z + height + 0.005), (0.012, base_z + height + 0.022),
                                            (0.011, base_z + height + 0.040), (0.003, base_z + height + 0.062)],
                               (0, 0, 0), fm(bgm, "#ffd878", "glow"), root, segments=8))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_watch_obj(bgm, name="PocketWatch", radius=0.046, hour=10.16, minute=9.3, open_lid=True):
    """Gold pocket watch lying flat (face up, +Z normal). Origin at case centre bottom."""
    register_palette(bgm)
    gold = km(bgm, "gold", "form")
    gold_d = km(bgm, "brass_dark", "form")
    face = km(bgm, "dial_face", "glow")
    dark = km(bgm, "passage_dark", "glow")
    root = G(bgm, "__watch_tmp", (0, 0, 0))
    parts = []
    # case (disc axis +Z): lathe naturally has Z axis
    parts.append(bgm.lathe("wt_case", [(0.002, 0.0), (radius, 0.0), (radius, 0.010), (radius * 0.94, 0.014),
                                       (radius * 0.86, 0.012), (0.002, 0.012)], (0, 0, 0), gold, root, segments=28))
    parts.append(bgm.lathe("wt_face", [(0.002, 0.012), (radius * 0.85, 0.012), (radius * 0.85, 0.016),
                                       (0.002, 0.016)], (0, 0, 0), face, root, segments=28))
    for i in range(12):
        a = 2 * math.pi * i / 12
        rr = radius * 0.70
        big = (i % 3 == 0)
        t = bgm.box("wt_tick", (math.sin(a) * rr, math.cos(a) * rr, 0.018),
                    (radius * (0.055 if big else 0.035), radius * (0.17 if big else 0.10), 0.003), dark, root)
        t.rotation_euler = (0.0, 0.0, -a)
        parts.append(t)
    h_deg, m_deg = hour * 30.0, minute * 6.0
    for ang, ln, wd, zz in ((h_deg, radius * 0.42, radius * 0.11, 0.020), (m_deg, radius * 0.60, radius * 0.085, 0.023)):
        piv = G(bgm, "wt_hand_piv", (0, 0, zz), -math.radians(ang), parent=root)
        parts.append(bgm.box("wt_hand", (0, ln * 0.5, 0), (wd, ln, 0.004), dark, piv, bevel=wd * 0.2))
    parts.append(bgm.lathe("wt_hub", [(0.002, 0.020), (radius * 0.10, 0.020), (radius * 0.10, 0.028),
                                      (0.002, 0.028)], (0, 0, 0), gold, root, segments=10))
    # crown + bow at 12 o'clock (+Y)
    crown = G(bgm, "wt_crown", (0, radius + 0.008, 0.008), 0.0)
    parts.append(bgm.lathe("wt_crown_b", [(0.002, -0.006), (0.008, -0.006), (0.008, 0.006), (0.002, 0.006)],
                           (0, 0, 0), gold, crown, segments=10))
    parts[-1].rotation_euler = (math.radians(90), 0, 0)
    parts.append(ring_xz(bgm, "wt_bow", (0, radius + 0.024, 0.008), 0.014, 0.014, 0.0035, gold, crown, n=16))
    if open_lid:
        lid = G(bgm, "wt_lid", (0, radius + 0.004, 0.012), 0.0, parent=root)
        lid.rotation_euler = (0.0, 0.0, math.radians(-65.0))
        # lid is a disc hinged near the crown: build in local coords extending -Y
        parts.append(bgm.lathe("wt_lid_disc", [(0.002, 0.0), (radius, 0.0), (radius, 0.007), (radius * 0.9, 0.010),
                                               (0.002, 0.010)], (0, -(radius + 0.008), 0), gold, lid, segments=28))
        parts.append(bgm.lathe("wt_lid_in", [(0.002, 0.010), (radius * 0.80, 0.010), (radius * 0.80, 0.012),
                                             (0.002, 0.012)], (0, -(radius + 0.008), 0), gold_d, lid, segments=24))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_note_card_obj(bgm, name="NoteCard", w=0.185, h=0.235):
    """Folded cream note, blank (Devanagari text is a separate overlay sprite)."""
    register_palette(bgm)
    paper = km(bgm, "paper_cream", "form")
    line = km(bgm, "paper_line", "form")
    root = G(bgm, "__note_tmp", (0, 0, 0))
    parts = [bgm.box("nt_paper", (0, 0, 0), (w, 0.004, h), paper, root, bevel=0.002),
             bgm.box("nt_fold", (0, -0.003, -h * 0.12), (w * 0.985, 0.0015, 0.0022), line, root),
             bgm.box("nt_edge", (0, -0.0026, h * 0.30), (w * 0.985, 0.0015, 0.0018), line, root),
             bgm.box("nt_edge2", (0, -0.0026, h * 0.39), (w * 0.80, 0.0015, 0.0014), line, root)]
    # blank ruled lines on the upper page where the overlay text will sit
    for i in range(3):
        parts.append(bgm.box("nt_rule", (-w * 0.04, -0.0026, h * 0.16 - i * 0.055), (w * 0.72, 0.0012, 0.0010),
                             line, root))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_leaf_fragment_obj(bgm, name="LeafFragment", scale=1.0):
    """Jagged green leaf fragment with a vein; lies in the XZ plane, normal +Y."""
    register_palette(bgm)
    root = G(bgm, "__leaf_tmp", (0, 0, 0))
    outline = [(-0.055, 0.0), (-0.03, 0.022), (-0.008, 0.012), (0.015, 0.03), (0.034, 0.014), (0.062, 0.02),
               (0.048, -0.006), (0.066, -0.022), (0.03, -0.02), (0.012, -0.034), (-0.012, -0.018),
               (-0.036, -0.03)]
    outline = [(x * scale, z * scale) for x, z in outline]
    leaf = bgm.prism("lf_blade", outline, -0.002, 0.004, fm(bgm, "#4f8a3f", "glow"), root)
    vein = bgm.tube("lf_vein", [(-0.05 * scale, -0.004, 0.0), (0.0, -0.004, 0.002 * scale),
                                (0.06 * scale, -0.004, 0.004)], 0.0022 * scale, fm(bgm, "#2f5a30", "glow"), root)
    obj = _join(bgm, [leaf, vein], name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def make_white_flower_obj(bgm, name="WhiteFlower", scale=1.0, wilted=True, petals=6):
    """Wilted white flower on a green stem, lying roughly along +Y with petals facing up."""
    register_palette(bgm)
    white = km(bgm, "flower_white", "form")
    centre = km(bgm, "flower_centre", "glow")
    green = km(bgm, "leaf_green", "form")
    root = G(bgm, "__flower_tmp", (0, 0, 0))
    parts = []
    # stem curving along +Y, drooping near the bloom
    stem_pts = [(0.0, -0.10 * scale, 0.0), (0.006 * scale, -0.02 * scale, 0.004 * scale),
                (0.018 * scale, 0.055 * scale, 0.012 * scale), (0.030 * scale, 0.10 * scale, 0.020 * scale)]
    parts.append(bgm.tube("fl_stem", stem_pts, 0.0045 * scale, green, root))
    parts.append(bgm.prism("fl_leaf1", [(-0.012, -0.03), (-0.07, -0.055), (-0.085, -0.02), (-0.04, 0.0)],
                           0.0, 0.003, green, root))
    parts.append(bgm.prism("fl_leaf2", [(0.014, 0.02), (0.065, 0.0), (0.08, 0.035), (0.035, 0.05)],
                           0.0, 0.003, green, root))
    # flower head: petals arranged around centre, drooping slightly outward
    cx, cy, cz = 0.032 * scale, 0.105 * scale, 0.026 * scale
    root_f = G(bgm, "fl_head", (cx, cy, cz), 0.0, parent=root)
    root_f.rotation_euler = (math.radians(-22.0 if wilted else -8.0), 0.0, 0.0)
    for i in range(petals):
        a = 2 * math.pi * i / petals + 0.25
        pr = 0.056 * scale
        px, py = pr * 0.55 * math.cos(a), pr * 0.55 * math.sin(a)
        petal = sphere(bgm, "fl_petal", (px, py, 0.006 * scale), pr * 0.52, white, root_f, seg=10, rings=5,
                       squash=(1.0, 0.62, 0.14))
        petal.rotation_euler = (math.radians(8.0 if not wilted else 20.0), 0.0, a)
        parts.append(petal)
    parts.append(sphere(bgm, "fl_centre", (0, 0, 0.012 * scale), 0.018 * scale, centre, root_f, seg=10, rings=5,
                        squash=(1.0, 1.0, 0.7)))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def cut_flowers_ground(bgm, name, parent, count=26, seed=7, xr=(-0.5, 0.6), yr=(0.2, 1.4), z=0.02,
                       scale_rng=(0.7, 1.2), petals=6, petal_hex="#f5efe2"):
    """Scattered crushed petals / small flowers on the ground."""
    rng = random.Random(seed)
    parts = []
    for i in range(count):
        a = rng.uniform(0, 2 * math.pi)
        pr = rng.uniform(0.02, 0.045) * rng.uniform(*scale_rng)
        x, y = rng.uniform(*xr), rng.uniform(*yr)
        petal = sphere(bgm, f"{name}_p{i}", (x, y, z + rng.uniform(0.0, 0.012)), pr,
                       fm(bgm, petal_hex, "glow"), parent, seg=8, rings=4,
                       squash=(rng.uniform(0.8, 1.4), rng.uniform(0.5, 1.0), 0.16))
        petal.rotation_euler = (math.radians(rng.uniform(-18, 18)), math.radians(rng.uniform(-18, 18)), a)
        parts.append(petal)
        if i % 3 == 0:
            c = sphere(bgm, f"{name}_c{i}", (x, y, z + 0.012), pr * 0.32, km(bgm, "flower_centre", "glow"),
                       parent, seg=8, rings=4, squash=(1, 1, 0.6))
            parts.append(c)
    return parts


# ---------------------------------------------------------------- stylised hands
def make_hand_prop(bgm, name, sleeve_key="eloi_tunic", cuff_key="ivory", skin_key="eloi_skin",
                   pose="flat", side="R", scale=1.0, sleeve_len=0.52, sleeve_hex=None,
                   cuff_hex=None, skin_hex=None, fingers=True):
    """Stylised hand + forearm. Fingers extend along +Y, palm faces down (-Z).
    Origin is at the wrist, palm plane around z=0.02 (flat pose)."""
    register_palette(bgm)
    sleeve = fm(bgm, sleeve_hex, "glow") if sleeve_hex else km(bgm, sleeve_key, "form")
    cuff = fm(bgm, cuff_hex, "glow") if cuff_hex else km(bgm, cuff_key, "glow")
    skin = fm(bgm, skin_hex, "glow") if skin_hex else km(bgm, skin_key, "form")
    s = scale
    root = G(bgm, "__hand_" + name, (0, 0, 0))
    sgn = 1.0 if side == "R" else -1.0
    parts = []
    # sleeve
    parts.append(bgm.box("hd_sleeve", (0, -0.05 - sleeve_len / 2, 0.012), (0.125 * s, sleeve_len, 0.085 * s),
                         sleeve, root, bevel=0.022 * s))
    parts.append(bgm.box("hd_cuff", (0, -0.035, 0.012), (0.112 * s, 0.045 * s, 0.070 * s), cuff, root,
                         bevel=0.012 * s))
    # palm
    palm = bgm.box("hd_palm", (0, 0.052 * s, 0.020 * s), (0.094 * s, 0.108 * s, 0.040 * s), skin, root,
                   bevel=0.016 * s)
    parts.append(palm)
    # four fingers
    if fingers:
        xs = [-0.034, -0.0115, 0.0115, 0.034]
        lens = [0.058, 0.070, 0.066, 0.052]
        for i, (fx, fl) in enumerate(zip(xs, lens)):
            fl *= s
            curl = 0.0 if pose == "flat" else (-62.0 if pose == "grip" else -20.0)
            base_y = 0.104 * s
            # knuckle pivot
            kn = G(bgm, f"hd_kn{i}", (fx * s * sgn, base_y, 0.022 * s), 0.0, parent=root)
            kn.rotation_euler = (math.radians(curl * 0.45), 0.0, math.radians(-4.0 * sgn * (1.5 - abs(i - 1.5)) * (1 if pose == "flat" else 0)))
            p1 = bgm.box("hd_f1", (0, fl * 0.30, 0.001), (0.0195 * s, fl * 0.62, 0.022 * s), skin, kn, bevel=0.008 * s)
            parts.append(p1)
            kn2 = G(bgm, "hd_kn2", (0, fl * 0.60, 0.0), 0.0, parent=kn)
            kn2.rotation_euler = (math.radians(curl * 0.75 if pose != "flat" else (7.0 if i in (1, 2) else 14.0)),
                                  0.0, 0.0)
            p2 = bgm.box("hd_f2", (0, fl * 0.25, 0.0), (0.0175 * s, fl * 0.52, 0.019 * s), skin, kn2, bevel=0.007 * s)
            parts.append(p2)
        # thumb on the -X side for a right hand
        th = G(bgm, "hd_thumb", (-0.046 * s * sgn, 0.048 * s, 0.020 * s), 0.0, parent=root)
        th.rotation_euler = (math.radians(-10.0 if pose == "flat" else -45.0),
                             math.radians(-18.0 * sgn if pose == "flat" else 8.0 * sgn),
                             math.radians(38.0 * sgn))
        parts.append(bgm.box("hd_th1", (0, 0.03 * s, 0), (0.024 * s, 0.062 * s, 0.024 * s), skin, th, bevel=0.009 * s))
        parts.append(bgm.box("hd_th2", (0, 0.066 * s, -0.002 * s), (0.021 * s, 0.040 * s, 0.021 * s), skin, th,
                             bevel=0.008 * s))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


# ---------------------------------------------------------------- housekeeper speed blur
def build_housekeeper_streak(bgm, name, start, end, count=7, scale=1.0, light="#c8d8e2", accent="#f4eee3",
                             base_alpha=0.55, z=0.0):
    """A ghosted housekeeper rushing from start to end (arrow-like speed smear).
    Returns the root empty. start/end are (x, y) world points; root at z."""
    register_palette(bgm)
    root = G(bgm, name, (0.0, 0.0, z))
    sx, sy = start
    ex, ey = end
    dx, dy = ex - sx, ey - sy
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    ang = -math.atan2(uy, ux)
    for i in range(count):
        t = i / max(1, count - 1)
        px, py = sx + dx * t, sy + dy * t
        a = base_alpha * (1.0 - 0.72 * t)
        mat_body = alpha_mat(bgm, f"{name}_body{i}", light, max(0.03, a))
        mat_apron = alpha_mat(bgm, f"{name}_apron{i}", accent, max(0.03, a * 0.9))
        mat_skin = alpha_mat(bgm, f"{name}_skin{i}", "#e3c2a5", max(0.03, a))
        fig = G(bgm, f"{name}_fig{i}", (px, py, 0.0), ang + math.radians(8.0), parent=root,
                scale=scale * (1.0 + 0.10 * t))
        # leaning-forward running pose
        fig.rotation_euler = (math.radians(14.0), 0.0, ang + math.radians(8.0))
        # long skirt
        sk = bgm.lathe("hk_skirt", [(0.001, 0.0), (0.34, 0.0), (0.30, 0.20), (0.22, 0.55), (0.16, 0.80),
                                    (0.13, 0.90), (0.001, 0.90)], (0, 0, 0), mat_body, fig, segments=12)
        # torso + apron
        bgm.box("hk_torso", (0, 0, 1.02), (0.34, 0.24, 0.42), mat_body, fig, bevel=0.08)
        bgm.box("hk_apron", (0, -0.125, 0.72), (0.28, 0.03, 0.58), mat_apron, fig, bevel=0.02)
        bgm.box("hk_bib", (0, -0.125, 1.05), (0.22, 0.03, 0.28), mat_apron, fig, bevel=0.02)
        # head + bun
        sphere(bgm, "hk_head", (0.02, -0.06, 1.38), 0.125, mat_skin, fig, seg=10, rings=5)
        sphere(bgm, "hk_bun", (-0.13, 0.05, 1.47), 0.07, mat_body, fig, seg=8, rings=4)
        sphere(bgm, "hk_cap", (-0.01, 0.01, 1.44), 0.115, mat_apron, fig, seg=10, rings=4, squash=(1.0, 0.9, 0.55))
        # outstretched arm holding a duster
        bgm.tube("hk_arm", [(0.10, -0.10, 1.12), (0.42, -0.28, 1.26), (0.70, -0.40, 1.16)], 0.045, mat_body, fig)
        bgm.box("hk_duster", (0.80, -0.45, 1.18), (0.20, 0.07, 0.10), mat_apron, fig, bevel=0.03)
    # speed lines behind the figure
    for k in range(7):
        t = k / 6.0
        a = 0.42 * (1.0 - 0.6 * t)
        m = alpha_mat(bgm, f"{name}_ln{k}", "#eef6fb", a)
        off = (0.10 * math.sin(k * 2.1), 0.55 + 0.42 * t)
        cx = sx + dx * t
        cy = sy + dy * t
        o = bgm.box(f"{name}_line{k}", (cx, cy + off[1] * 0.25, 0.95 + off[0]), (0.8 + 1.8 * t, 0.02, 0.035),
                    m, root)
        o.rotation_euler = (0.0, 0.0, ang)
        o["ep04_noink"] = 1
    return root


# ---------------------------------------------------------------- Eloi
def make_eloi_hand(bgm, name="EloiHand", scale=1.0, pose="reach", dusk=False):
    """Small pale Eloi hand + slender forearm. Fingers along +Y, palm down (-Z).
    Origin at wrist."""
    register_palette(bgm)
    s = scale
    root = G(bgm, "__eloi_hand", (0, 0, 0))
    skin = km(bgm, "eloi_skin", "form")
    skin_sh = km(bgm, "eloi_skin_sh", "form")
    tunic = km(bgm, "eloi_tunic", "form")
    parts = []
    # slender forearm (slightly tapered) ending in a thin cuff
    parts.append(bgm.tube("eh_forearm", [(0.0, -0.40 * s, 0.0), (0.0, -0.20 * s, 0.006 * s), (0.0, -0.02 * s, 0.004 * s)],
                          0.032 * s, skin, root))
    parts.append(bgm.tube("eh_cuff", [(0.0, -0.33 * s, 0.0), (0.0, -0.24 * s, 0.0)], 0.042 * s, tunic, root))
    if pose == "grip":
        # slim rounded palm wedge (no hard box edges) for the lever-grip close-up
        parts.append(bgm.box("eh_palm", (0, 0.056 * s, 0.0), (0.086 * s, 0.128 * s, 0.038 * s), skin, root, bevel=0.019 * s))
        parts.append(sphere(bgm, "eh_palm_heel", (0, 0.012 * s, -0.004 * s), 0.044 * s, skin, root, seg=14, rings=8,
                            squash=(1.0, 0.85, 0.80)))
        # forearm: shorter, tapering cleanly into the frame
        parts.append(bgm.tube("eh_wrist", [(0.0, -0.10 * s, 0.0), (0.0, 0.0, 0.0), (0.0, 0.03 * s, 0.0)],
                              0.034 * s, skin, root))
    else:
        # slim palm
        parts.append(bgm.box("eh_palm", (0, 0.052 * s, 0.0), (0.078 * s, 0.112 * s, 0.032 * s), skin, root, bevel=0.014 * s))
    # long slender fingers
    xs = [-0.029, -0.010, 0.010, 0.029]
    lens = [0.088, 0.108, 0.102, 0.082]
    grip = (pose == "grip")
    for i, (fx, fl) in enumerate(zip(xs, lens)):
        fl *= s
        kn = G(bgm, "eh_kn", (fx * s, (0.108 if grip else 0.104) * s, 0.0), 0.0, parent=root)
        if grip:
            # wrap around the vertical ivory grip: strong relaxed curl about the (now vertical) X axis
            kn.rotation_euler = (math.radians(-46.0 - 5.0 * abs(i - 1.5)), 0.0, math.radians(-5.0 * (i - 1.5)))
        elif pose == "reach":
            kn.rotation_euler = (math.radians(-8.0 - 3.0 * abs(i - 1.5)), 0.0, math.radians(-3.5 * (i - 1.5)))
        else:  # resting on lever / flower: relaxed downward curl
            kn.rotation_euler = (math.radians(-16.0 - 4.0 * abs(i - 1.5)), 0.0, math.radians(-4.0 * (i - 1.5)))
        parts.append(bgm.box("eh_f1", (0, fl * 0.30, 0.0), ((0.020 if grip else 0.0165) * s, fl * 0.62, (0.021 if grip else 0.018) * s), skin, kn, bevel=0.008 * s))
        kn2 = G(bgm, "eh_kn2", (0, fl * 0.60, 0.0), 0.0, parent=kn)
        kn2.rotation_euler = (math.radians((-56.0 if grip else -14.0) if pose in ("reach", "grip") else -26.0), 0.0, 0.0)
        parts.append(bgm.box("eh_f2", (0, fl * 0.24, 0.0), ((0.018 if grip else 0.0145) * s, fl * 0.50, (0.019 if grip else 0.016) * s), skin, kn2, bevel=0.007 * s))
        kn3 = G(bgm, "eh_kn3", (0, fl * 0.48, 0.0), 0.0, parent=kn2)
        kn3.rotation_euler = (math.radians(-38.0 if grip else -12.0), 0.0, 0.0)
        parts.append(bgm.box("eh_f3", (0, fl * 0.15, 0.0), ((0.016 if grip else 0.0125) * s, fl * 0.30, (0.017 if grip else 0.0135) * s), skin, kn3, bevel=0.006 * s))
    # thumb (opposes the fingers across the grip)
    th = G(bgm, "eh_thumb", (-0.044 * s, 0.050 * s, 0.0), 0.0, parent=root)
    if grip:
        th.rotation_euler = (math.radians(-34.0), math.radians(14.0), math.radians(58.0))
    else:
        th.rotation_euler = (math.radians(-6.0), math.radians(10.0), math.radians(42.0))
    parts.append(bgm.box("eh_th1", (0, 0.036 * s, 0), ((0.022 if grip else 0.019) * s, 0.072 * s, (0.023 if grip else 0.020) * s), skin, th, bevel=0.009 * s))
    parts.append(bgm.box("eh_th2", (0, 0.080 * s, 0), ((0.019 if grip else 0.016) * s, 0.045 * s, (0.020 if grip else 0.017) * s), skin, th, bevel=0.008 * s))
    # tiny garland/bracelet on the wrist
    parts.append(ring_xy(bgm, "eh_brace", (0, -0.035 * s, 0.002 * s), 0.036 * s, 0.036 * s, 0.006 * s,
                         km(bgm, "eloi_tunic_sh", "form"), root, n=14))
    obj = _join(bgm, parts, name)
    bpy.data.objects.remove(root, do_unlink=True)
    return obj


def build_eloi_figure(bgm, name, loc, yaw_deg=0.0, scale=1.0, silhouette=False, garland=True,
                      head_tilt_deg=0.0, arm_reach=None):
    """The unseen Eloi: a small, slender, child-like figure (about 1.18 m tall).
    Pale lavender skin, large luminous eyes, chin-length dark bob, flower garland,
    simple pale tunic. Faces local -Y. Returns dict(root, head, eyes, parts)."""
    register_palette(bgm)
    root = G(bgm, name, loc, math.radians(yaw_deg), scale=scale)
    if silhouette:
        # near-black figure against the dusk garden: only eyes + garland catch the light
        skin = fm(bgm, "#2a2233", "glow")
        skin_hi = fm(bgm, "#4a3b50", "glow")
        tunic = fm(bgm, "#1d1826", "glow")
        tunic_hi = fm(bgm, "#3a2f47", "glow")
        hair = fm(bgm, "#100d18", "glow")
        eye_w = fm(bgm, "#fff7e2", "glow")
        iris = fm(bgm, "#b9a6e8", "glow")
        if "dusk_eloi_eye" in bgm.CFG["palette"]:
            bgm.CFG["palette"]["dusk_eloi_eye"] = "#ffffff"
    else:
        skin = km(bgm, "dusk_eloi_skin", "glow") if False else km(bgm, "eloi_skin", "form")
        skin_hi = skin
        tunic = km(bgm, "eloi_tunic", "form")
        tunic_hi = tunic
        hair = km(bgm, "eloi_hair", "form")
        eye_w = km(bgm, "eloi_eye", "glow")
        iris = km(bgm, "eloi_iris", "glow")
    pupil = km(bgm, "eloi_pupil", "glow")
    white = km(bgm, "flower_white", "glow")
    centre = km(bgm, "flower_centre", "glow")
    leaf = km(bgm, "leaf_green", "form")
    parts = []

    # legs (slender) and small feet
    for sx in (-0.062, 0.062):
        parts.append(bgm.tube("el_leg", [(sx, 0.0, 0.38), (sx * 1.05, -0.008, 0.22), (sx * 1.05, 0.0, 0.05)],
                              0.030, skin, root))
        parts.append(bgm.box("el_foot", (sx * 1.05, -0.035, 0.035), (0.062, 0.125, 0.055), skin, root, bevel=0.022))
    # tunic: flared short dress
    tunic_obj = bgm.lathe("el_tunic", [(0.001, 0.34), (0.205, 0.34), (0.195, 0.40), (0.155, 0.55),
                                       (0.135, 0.70), (0.125, 0.82), (0.075, 0.875), (0.036, 0.885), (0.001, 0.885)],
                          (0, 0, 0), tunic, root, segments=18)
    parts.append(tunic_obj)
    # hem trim + belt
    parts.append(ring_xy(bgm, "el_hem", (0, 0, 0.345), 0.200, 0.200, 0.011, tunic_hi, root, n=20))
    parts.append(ring_xy(bgm, "el_belt", (0, 0, 0.60), 0.148, 0.148, 0.010, tunic_hi, root, n=18))
    parts.append(sphere(bgm, "el_belt_flower", (0.0, -0.150, 0.60), 0.022, white, root, seg=8, rings=4,
                        squash=(1.0, 0.6, 1.0)))
    # neck
    parts.append(bgm.tube("el_neck", [(0, 0, 0.875), (0, 0, 0.955)], 0.030, skin, root))

    # head group (for tilt)
    head = G(bgm, name + "_head", (0.0, 0.0, 0.955), 0.0, parent=root)
    head.rotation_euler = (0.0, math.radians(head_tilt_deg), 0.0)
    # skull
    parts.append(sphere(bgm, "el_head", (0, 0, 0.115), 0.132, skin, head, seg=18, rings=10, squash=(1.0, 0.96, 1.04)))
    # ears (slightly pointed)
    for sx in (-1, 1):
        ear = sphere(bgm, "el_ear", (sx * 0.138, 0.008, 0.105), 0.030, skin, head, seg=8, rings=4,
                     squash=(0.55, 0.75, 1.25))
        ear.rotation_euler = (0.0, math.radians(sx * 18), 0.0)
        parts.append(ear)
    # large luminous eyes
    eyes = []
    for sx in (-1, 1):
        ex = sx * 0.052
        es = 1.42 if silhouette else 1.0
        ew = 0.036 * es
        w = sphere(bgm, "el_eye_white", (ex, -0.112, 0.118), ew, eye_w, head, seg=14, rings=6,
                   squash=(0.95, 0.55, 0.80))
        eyes.append(w)
        parts.append(w)
        mark_bg(w)                       # keep the small luminous eye free of ink blobs
        r = 0.0225 * es
        yf = -0.112 - 0.55 * ew          # front pole of the eye dome
        ir = disc(bgm, "el_iris", (ex, yf - 0.001, 0.118), r, 0.004, iris, head, "-Y", seg=16)
        parts.append(ir)
        mark_bg(ir)
        pu = disc(bgm, "el_pupil", (ex, yf - 0.004, 0.118), r * 0.50, 0.004, pupil, head, "-Y", seg=12)
        parts.append(pu)
        mark_bg(pu)
        gl = sphere(bgm, "el_eye_glint", (ex - 0.008 * es, yf - 0.007, 0.128 + 0.004 * es), 0.006 * es, eye_w, head,
                    seg=8, rings=4)
        parts.append(gl)
        mark_bg(gl)
        # brow: soft dark stroke above the eye
        br = bgm.box("el_brow", (ex, -0.122, 0.168 + 0.012 * (es - 1.0)), (0.058 * es, 0.010, 0.010), hair, head, bevel=0.004)
        br.rotation_euler = (0.0, math.radians(sx * -8.0), 0.0)
        parts.append(br)
        mark_bg(br)
    # tiny nose
    nose = bgm.prism("el_nose", [(-0.012, 0.098), (0.012, 0.098), (0.0, 0.070)], -0.128, 0.030, skin, head)
    parts.append(nose)
    mark_bg(nose)
    # small smile
    mo = bgm.box("el_mouth", (0.0, -0.126, 0.052), (0.040, 0.010, 0.010), km(bgm, "eloi_iris", "glow"),
                 head, bevel=0.004)
    parts.append(mo)
    mark_bg(mo)
    for sx in (-1, 1):
        m = bgm.box("el_mouth_up", (sx * 0.022, -0.124, 0.057), (0.018, 0.009, 0.008),
                    km(bgm, "eloi_iris", "glow"), head, bevel=0.003)
        m.rotation_euler = (0.0, math.radians(sx * 35.0), 0.0)
        parts.append(m)
        mark_bg(m)
    # hair: bob cap, fringe, side locks, back
    cap = sphere(bgm, "el_hair_cap", (0, 0.020, 0.140), 0.148, hair, head, seg=16, rings=8, squash=(1.03, 1.0, 0.98))
    parts.append(cap)
    parts.append(bgm.box("el_fringe", (0, -0.112, 0.196), (0.215, 0.050, 0.070), hair, head, bevel=0.024))
    for sx in (-1, 1):
        parts.append(bgm.box("el_side_lock", (sx * 0.140, -0.010, 0.075), (0.055, 0.125, 0.225), hair, head,
                             bevel=0.026))
    parts.append(bgm.box("el_hair_back", (0, 0.108, 0.075), (0.245, 0.085, 0.245), hair, head, bevel=0.030))
    # flower garland across the crown
    if garland:
        n = 9
        for i in range(n):
            a = math.radians(-78 + 156 * i / (n - 1))
            gx = 0.152 * math.sin(a)
            gz = 0.146 + 0.095 * math.cos(a * 0.82)
            gy = -0.094 * math.cos(a * 0.72) - 0.038
            gf = sphere(bgm, "el_garland_f", (gx, gy, gz), 0.026, white, head, seg=10, rings=5,
                        squash=(1.0, 0.55, 1.0))
            parts.append(gf)
            mark_bg(gf)
            gc = sphere(bgm, "el_garland_c", (gx, gy - 0.010, gz), 0.010, centre, head, seg=8, rings=4)
            parts.append(gc)
            mark_bg(gc)
            if i % 2 == 0:
                lf = bgm.prism("el_garland_leaf", [(-0.03, 0.0), (0.0, 0.02), (0.03, 0.0), (0.0, -0.012)],
                               -0.004, 0.004, leaf, head)
                lf.location = (gx, gy + 0.004, gz - 0.022)
                lf.rotation_euler = (0.0, math.radians(-40 + 20 * i), 0.0)
                parts.append(lf)
                mark_bg(lf)
    # arms
    for sx, side in ((-1, "L"), (1, "R")):
        sh = (sx * 0.125, 0.0, 0.82)
        if arm_reach and side == arm_reach.get("side"):
            el = (sx * 0.20, -0.12, 0.72)
            hand = (sx * 0.22, -0.44, 0.78)
        else:
            el = (sx * 0.175, 0.005, 0.66)
            hand = (sx * 0.185, -0.03, 0.50)
        parts.append(bgm.tube("el_arm", [sh, el, hand], 0.024, skin, root))
        parts.append(sphere(bgm, "el_hand", hand, 0.034, skin, root, seg=8, rings=4, squash=(0.8, 0.65, 1.2)))
        parts.append(ring_xy(bgm, "el_sleeve", (sh[0] * 0.96, 0.0, 0.775), 0.050, 0.050, 0.012, tunic_hi, root, n=12))
    # rim highlight for silhouette look
    if silhouette:
        rim = fm(bgm, "#f6c9a0", "glow")
        parts.append(tube_path(bgm, "el_rim_head", [(-0.11, 0.07, 0.235), (0.0, 0.10, 0.27), (0.11, 0.07, 0.235)],
                               0.007, rim, head))
        parts.append(tube_path(bgm, "el_rim_sh", [(-0.12, 0.06, 0.86), (0.0, 0.08, 0.87), (0.12, 0.06, 0.86)],
                               0.008, rim, root))
    return {"root": root, "head": head, "eyes": eyes, "parts": parts}
