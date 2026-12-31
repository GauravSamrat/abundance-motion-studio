"""Episode 04 local set builders: laboratory, time stream, sphinx lawn, cards and inserts.

Everything here is procedural and Ep04-local. Materials reuse the read-only
drawing-room builder (bgm) so the flat-shaded, outlined look matches Ep01/Ep02
and the Batch 1 plates.
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from ep04_util import (G, alpha_mat, build_streaks, disc, ease, fm, gradient_mat, helix, hhmm_angles,
                       km, linear, linear_gradient_bg, make_clock, mark_bg, prism_xz, register_palette,
                       ring_xy, ring_xz, ring_yz, sphere, tube_path)
from ep04_props import (add_food_to_plate, make_bottle_obj, make_candle_obj, make_fork_obj,
                        make_glass_obj, make_hand_prop, make_knife_obj, make_leaf_fragment_obj,
                        make_note_card_obj, make_plate_obj, make_spoon_obj, make_watch_obj,
                        make_white_flower_obj, cut_flowers_ground)


def _ink_tree(obj, value=0):
    """Set ep04_noink recursively on obj and its children."""
    obj["ep04_noink"] = value
    for ch in obj.children:
        _ink_tree(ch, value)


# ====================================================================== machine
def build_time_machine(bgm, name="time_machine", loc=(0.0, 0.0, 0.0), S=6.8, yaw=0.0,
                       lever_angle=0.0, dial_hour=10.0, dial_minute=1.0, full_levers=True):
    """Large brass/nickel Time Machine on a `loc` ground point.

    Model-space units are the approved miniature's proportions multiplied by S
    (S=6.8 gives roughly 2.5 m tall, 1.9 m wide). Faces -Y.
    Returns dict(root, lever_l, lever_r, console, top_z, saddle_z).
    """
    register_palette(bgm)
    root = G(bgm, name, loc, math.radians(yaw))
    brass = km(bgm, "brass", "form")
    brass_d = km(bgm, "brass_dark", "form")
    nickel = km(bgm, "nickel", "form")
    ivory = km(bgm, "ivory", "form")
    saddle = km(bgm, "saddle", "form")
    crystal = km(bgm, "crystal", "glow")
    white = km(bgm, "lever_white", "form")
    dark = km(bgm, "passage_dark", "form")

    def P(x, y, z):
        return (x * S, y * S, z * S)

    parts = []

    # feet + deck
    for fx in (-0.095, 0.095):
        for fy in (-0.045, 0.045):
            parts.append(bgm.lathe(name + "_foot", [(0.002, 0.0), (0.017, 0.0), (0.020, 0.006),
                                                    (0.012, 0.016), (0.002, 0.020)],
                                   P(fx, fy, 0.0), brass, root, segments=12))
    parts.append(bgm.box(name + "_deck", P(0.0, 0.0, 0.030), (0.235 * S, 0.096 * S, 0.018 * S),
                         brass_d, root, bevel=0.03))
    parts.append(bgm.box(name + "_deck_top", P(0.0, 0.0, 0.041), (0.190 * S, 0.070 * S, 0.008 * S),
                         nickel, root, bevel=0.015))
    for fy in (-0.052, 0.052):
        parts.append(bgm.tube(name + "_runner", [P(-0.118, fy, 0.046), P(0.118, fy, 0.046)],
                              0.0042 * S, brass, root))
    # skirt plinth under the deck
    parts.append(bgm.box(name + "_plinth", P(0.0, 0.0, 0.014), (0.27 * S, 0.14 * S, 0.028 * S),
                         brass_d, root, bevel=0.02))
    parts.append(bgm.box(name + "_plinth_trim", P(0.0, -0.072 * S / S, 0.016),
                         (0.29 * S, 0.012 * S, 0.012 * S), brass, root, bevel=0.01))

    # two big side rings, inner ivory hoops, crystal discs, hubs
    for sx in (-0.082, 0.082):
        c = P(sx, 0.0, 0.112)
        parts.append(ring_yz(bgm, name + "_ring", c, 0.050 * S, 0.072 * S, 0.0075 * S, brass, root, n=34))
        parts.append(ring_yz(bgm, name + "_hoop", c, 0.034 * S, 0.050 * S, 0.0042 * S, ivory, root, n=28))
        parts.append(disc(bgm, name + "_crystal", (sx * S * 0.96, 0.0, 0.112 * S), 0.030 * S, 0.012 * S,
                          crystal, root, "X" if sx > 0 else "-X", seg=26))
        parts.append(disc(bgm, name + "_hub", (sx * S, 0.0, 0.112 * S), 0.014 * S, 0.040 * S, brass, root,
                          "X" if sx > 0 else "-X", seg=14))
        # brass spokes from hub to ring
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            y1, z1 = 0.047 * S * math.cos(a), 0.112 * S + 0.068 * S * math.sin(a)
            parts.append(tube_path(bgm, name + "_spoke", [(sx * S, 0.0, 0.112 * S), (sx * S, y1, z1)],
                                   0.0035 * S, brass_d, root))

    # central twisted bar + axle
    z_ax = 0.112 * S
    parts.append(bgm.tube(name + "_axle", [(-0.128 * S, 0, z_ax), (0.128 * S, 0, z_ax)], 0.004 * S, nickel, root))
    parts.append(helix(bgm, name + "_twist_brass", (-0.126 * S, 0, z_ax), (0.126 * S, 0, z_ax),
                       0.011 * S, 4.0, 0.0, 0.0052 * S, brass, root, n=72))
    parts.append(helix(bgm, name + "_twist_ivory", (-0.126 * S, 0, z_ax), (0.126 * S, 0, z_ax),
                       0.011 * S, 4.0, math.pi, 0.0052 * S, ivory, root, n=72))

    # spine rails, cross ties
    for fy in (-0.030, 0.030):
        parts.append(bgm.tube(name + "_spine", [(-0.115 * S, fy * S, 0.158 * S), (0.115 * S, fy * S, 0.158 * S)],
                              0.006 * S, brass, root))
    for sx in (-0.105, -0.035, 0.035, 0.105):
        parts.append(bgm.box(name + "_tie", (sx * S, 0.0, 0.158 * S), (0.012 * S, 0.080 * S, 0.010 * S),
                             brass_d, root, bevel=0.012))

    # saddle
    parts.append(bgm.box(name + "_saddle", (0.0, 0.0, 0.186 * S), (0.118 * S, 0.080 * S, 0.028 * S),
                         saddle, root, bevel=0.03))
    parts.append(bgm.box(name + "_cantle", (-0.050 * S, 0.0, 0.205 * S), (0.028 * S, 0.082 * S, 0.050 * S),
                         saddle, root, bevel=0.02))
    parts.append(bgm.box(name + "_pommel", (0.050 * S, 0.0, 0.202 * S), (0.024 * S, 0.066 * S, 0.036 * S),
                         saddle, root, bevel=0.02))
    # back upright + cross handle behind the saddle (does not hide the rider)
    parts.append(tube_path(bgm, name + "_backpost", [(0, 0.060 * S, 0.17 * S), (0, 0.070 * S, 0.30 * S),
                                                      (0, 0.055 * S, 0.365 * S)], 0.008 * S, brass, root))
    parts.append(bgm.tube(name + "_backbar", [(-0.07 * S, 0.055 * S, 0.365 * S), (0.07 * S, 0.055 * S, 0.365 * S)],
                          0.007 * S, ivory, root))
    parts.append(ring_yz(bgm, name + "_backring", (0.0, 0.070 * S, 0.30 * S), 0.036 * S, 0.042 * S,
                         0.0055 * S, brass_d, root, n=22))

    # front console/control pedestal (covers rider's lap when viewed from front)
    con_y = -0.058 * S - 0.035 * S
    con_z = 0.105 * S + 0.030 * S
    parts.append(bgm.box(name + "_console", (0.0, con_y, con_z), (0.198 * S, 0.050 * S, 0.110 * S),
                         brass_d, root, bevel=0.022))
    parts.append(bgm.box(name + "_console_face", (0.0, con_y - 0.028 * S, con_z + 0.006 * S),
                         (0.170 * S, 0.012 * S, 0.078 * S), brass, root, bevel=0.018))
    parts.append(bgm.box(name + "_console_sill", (0.0, con_y - 0.012 * S, con_z + 0.060 * S),
                         (0.205 * S, 0.070 * S, 0.012 * S), nickel, root, bevel=0.008))
    parts.append(bgm.box(name + "_console_base", (0.0, con_y + 0.004 * S, con_z - 0.050 * S),
                         (0.180 * S, 0.070 * S, 0.024 * S), brass, root, bevel=0.010))
    # dials on console front
    for i, dx in enumerate((-0.054, -0.018, 0.018, 0.054)):
        dc = (dx * S, con_y - 0.036 * S, con_z + 0.010 * S)
        parts.append(disc(bgm, name + "_cdial_bezel", dc, 0.0145 * S, 0.010 * S, brass_d, root, "-Y", seg=22))
        parts.append(disc(bgm, name + "_cdial_face", (dc[0], dc[1] - 0.006 * S, dc[2]), 0.0115 * S,
                          0.004 * S, km(bgm, "dial_face", "glow"), root, "-Y", seg=22))
        ha = (i * 37.0 + dial_hour * 30) % 360
        hand_pts = [(dc[0], dc[1] - 0.010 * S, dc[2]),
                    (dc[0] + 0.008 * S * math.sin(math.radians(ha)), dc[1] - 0.010 * S,
                     dc[2] + 0.008 * S * math.cos(math.radians(ha)))]
        parts.append(tube_path(bgm, name + "_cdial_hand", hand_pts, 0.0018 * S, dark, root))

    # twin tall control levers on the console
    lever_objs = []
    if full_levers:
        for side, lx in (("L", -0.052), ("R", 0.052)):
            piv = G(bgm, name + "_lever_" + side, (lx * S, con_y - 0.005 * S, con_z + 0.058 * S), 0.0, parent=root)
            piv.rotation_euler = (math.radians(lever_angle), 0.0, 0.0)
            rod_top = (0.0, -0.028 * S, 0.088 * S)
            parts.append(bgm.tube(name + "_lever_rod", [(0.0, 0.0, 0.0), rod_top], 0.0065 * S, brass, piv))
            parts.append(bgm.box(name + "_lever_mount", (0.0, 0.004 * S, 0.0), (0.030 * S, 0.028 * S, 0.020 * S),
                                 brass_d, piv, bevel=0.010))
            grip = bgm.lathe(name + "_lever_grip", [(0.002, 0.0), (0.010 * S, 0.004 * S), (0.013 * S, 0.020 * S),
                                                    (0.011 * S, 0.036 * S), (0.002, 0.040 * S)],
                             rod_top, white, piv, segments=14)
            grip.rotation_euler = (math.radians(-14.0), 0.0, 0.0)
            parts.append(grip)
            lever_objs.append(piv)
    return {"root": root, "parts": parts, "levers": lever_objs, "top_z": 0.37 * S, "console_z": con_z + 0.060 * S,
            "saddle_z": 0.20 * S}


# ====================================================================== lab
def build_lab(bgm, name="lab", machine_pos=(1.45, 1.55, 0.0), machine_scale=6.8, workbench=True,
              tipped=False, tipped_axis="Y", clock=True, birds=False):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    wall = km(bgm, "lab_wall", "form")
    wall_d = km(bgm, "lab_wall_dark", "form")
    floor_a = km(bgm, "lab_floor_a", "form")
    floor_b = km(bgm, "lab_floor_b", "form")
    sky = km(bgm, "lab_sky", "glow")
    sky_hi = km(bgm, "lab_sky_hi", "glow")
    frame = km(bgm, "lab_frame", "form")
    wood = km(bgm, "bench_wood", "form")
    wood_d = km(bgm, "bench_edge", "form")
    brass = km(bgm, "brass", "form")
    iron = km(bgm, "iron_dark", "form")

    # floor: checker tiles, slightly varied
    bgm.box(name + "_floor", (0, 0, -0.12), (16.0, 14.0, 0.24), floor_b, root)
    for ix in range(-5, 5):
        for iy in range(-4, 4):
            if (ix + iy) % 2 == 0:
                bgm.box(name + "_tile", (ix * 1.6, iy * 1.6, -0.02), (1.56, 1.56, 0.06), floor_a, root)
    # back + side walls
    bgm.box(name + "_backwall", (0.0, 6.35, 2.9), (16.0, 0.30, 5.8), wall_d, root)
    bgm.box(name + "_backwall_hi", (0.0, 6.16, 3.35), (15.6, 0.10, 4.7), wall, root)
    bgm.box(name + "_wainscot", (0.0, 6.04, 0.80), (15.6, 0.18, 1.6), wood_d, root)
    bgm.box(name + "_rail", (0.0, 5.96, 1.60), (15.6, 0.10, 0.10), wood, root)
    bgm.box(name + "_skirting", (0.0, 5.93, 0.11), (15.6, 0.16, 0.22), frame, root)
    for sx in (-7.9, 7.9):
        bgm.box(name + "_sidewall", (sx, 0.0, 2.9), (0.30, 13.0, 5.8), wall_d, root)
    bgm.box(name + "_ceiling", (0.0, 0.0, 5.75), (16.0, 13.0, 0.25), wood_d, root)
    for bx in (-5.2, -2.6, 0.0, 2.6, 5.2):
        bgm.box(name + "_beam", (bx, 0.0, 5.52), (0.22, 12.6, 0.24), wood, root, bevel=0.02)

    # high workshop windows on the back wall
    for i, wx in enumerate((-4.6, -2.75, 3.05, 4.9)):
        ww, wh = 1.45, 2.15
        wz = 3.72
        bgm.box(name + "_win_outer", (wx, 6.09, wz), (ww + 0.24, 0.12, wh + 0.24), frame, root, bevel=0.03)
        bgm.box(name + "_win_sky", (wx, 6.00, wz), (ww, 0.08, wh), sky, root)
        bgm.box(name + "_win_hi", (wx, 5.95, wz + wh * 0.22), (ww * 0.92, 0.04, wh * 0.42), sky_hi, root)
        for bx in (-ww / 2, 0.0, ww / 2):
            bgm.box(name + "_win_v", (wx + bx, 5.92, wz), (0.065, 0.07, wh), frame, root)
        for bz in (-wh / 2, -wh / 6, wh / 6, wh / 2):
            bgm.box(name + "_win_h", (wx, 5.91, wz + bz), (ww, 0.07, 0.065), frame, root)
        bgm.box(name + "_win_sill", (wx, 5.86, wz - wh / 2 - 0.10), (ww + 0.38, 0.24, 0.10), wood, root, bevel=0.02)

    # wall clock on the back wall (small in wide shot; insert uses its own big clock)
    if clock:
        bgm.box(name + "_clock_frame", (-6.10, 6.02, 3.95), (0.92, 0.10, 0.92), wood_d, root, bevel=0.08)
        make_clock(bgm, name + "_clock", 0.36, 10.0 * 30 + 1.0 * 0.5, 6.0, parent=root,
                   loc=(-6.10, 5.94, 3.95), bezel_mat=brass, face_mat=km(bgm, "dial_face", "glow"),
                   tick_mat=km(bgm, "passage_dark", "glow"), hand_mat=km(bgm, "passage_dark", "glow"))

    # shelves with jars on both sides of the back wall
    jar_cols = ["jar_red", "jar_amber", "jar_green", "jar_blue", "jar_cream"]
    rng = random.Random(41)
    for sx0, n in ((-6.65, 5), (6.55, 3)):
        for row, sz in enumerate((1.95, 2.58, 3.20)):
            bgm.box(name + "_shelf", (sx0 if sx0 < 0 else 6.75, 5.72, sz), (1.75 if sx0 < 0 else 1.25, 0.34, 0.06),
                    wood, root, bevel=0.015)
            for j in range(n):
                jx = (sx0 - 0.66 + j * 0.33) if sx0 < 0 else (6.28 + j * 0.38)
                jh = rng.uniform(0.19, 0.32)
                bgm.lathe(name + "_jar", [(0.002, 0.0), (0.085, 0.0), (0.095, 0.03), (0.09, jh * 0.72),
                                          (0.060, jh * 0.86), (0.062, jh), (0.002, jh)],
                          (jx, 5.68, sz + 0.035), km(bgm, jar_cols[(row + j) % 5], "form"), root, segments=12)
                bgm.lathe(name + "_jar_lid", [(0.002, 0.0), (0.068, 0.0), (0.068, 0.025), (0.002, 0.03)],
                          (jx, 5.68, sz + 0.035 + jh), brass, root, segments=12)

    # wooden workbench at left foreground with tools, jars, oil can
    bench = None
    if workbench:
        bx, by, bz = -4.4, -1.15, 0.96
        bgm.box(name + "_bench_top", (bx, by, bz), (4.9, 1.45, 0.13), wood, root, bevel=0.03)
        bgm.box(name + "_bench_edge", (bx, by - 0.72, bz - 0.02), (4.9, 0.08, 0.16), wood_d, root, bevel=0.02)
        for lx in (-2.20, 2.20):
            for ly in (-0.55, 0.55):
                bgm.box(name + "_bench_leg", (bx + lx, by + ly, bz / 2 - 0.05), (0.16, 0.16, bz - 0.08), wood_d, root,
                        bevel=0.025)
        bgm.box(name + "_bench_stretcher", (bx, by + 0.48, 0.28), (4.5, 0.09, 0.12), wood, root)
        # drawers
        for dx in (-1.25, 0.0, 1.25):
            bgm.box(name + "_drawer", (bx + dx, by - 0.68, bz - 0.23), (1.05, 0.06, 0.19), wood, root, bevel=0.02)
            sphere(bgm, name + "_knob", (bx + dx, by - 0.725, bz - 0.23), 0.035, brass, root, seg=8, rings=4)
        zt = bz + 0.07
        # bench vise
        bgm.box(name + "_vise", (bx - 1.95, by - 0.25, zt + 0.10), (0.34, 0.26, 0.20), iron, root, bevel=0.03)
        bgm.box(name + "_vise_jaw", (bx - 1.78, by - 0.25, zt + 0.22), (0.10, 0.30, 0.18), brass, root, bevel=0.02)
        # oil can
        bgm.lathe("lab_oil_can", [(0.002, 0.0), (0.095, 0.0), (0.10, 0.03), (0.095, 0.15), (0.055, 0.19),
                                  (0.032, 0.21), (0.028, 0.26), (0.014, 0.30), (0.002, 0.31)],
                  (bx + 0.45, by + 0.10, zt), km(bgm, "oil_can", "form"), root, segments=18)
        bgm.tube("lab_oil_spout", [(bx + 0.45, by + 0.10, zt + 0.28), (bx + 0.56, by - 0.02, zt + 0.36),
                                   (bx + 0.68, by - 0.08, zt + 0.34)], 0.018, brass, root)
        # scattered tools and small jars
        for i, (tx, ty, ang) in enumerate([(-1.15, -0.15, 15), (-0.82, -0.30, -25), (-0.35, -0.05, 60),
                                           (0.12, -0.35, 5), (0.95, 0.15, -40), (1.35, -0.28, 80)]):
            t = bgm.box(name + "_tool", (bx + tx, by + ty, zt + 0.03), (0.42, 0.05, 0.045), brass if i % 2 else iron,
                        root, bevel=0.018)
            t.rotation_euler = (0.0, 0.0, math.radians(ang))
        for i, (jx, jy) in enumerate([(-1.55, 0.30), (1.65, 0.34), (1.85, -0.15)]):
            bgm.lathe(name + "_bjar", [(0.002, 0.0), (0.07, 0.0), (0.08, 0.03), (0.075, 0.20), (0.05, 0.24),
                                       (0.055, 0.27), (0.002, 0.28)],
                      (bx + jx, by + jy, zt), km(bgm, jar_cols[(i + 1) % 5], "form"), root, segments=14)
        bench = {"top": (bx, by, zt), "z": zt}

    # machine
    mach = build_time_machine(bgm, name + "_machine", loc=machine_pos, S=machine_scale)
    if tipped:
        if tipped_axis == "Y":
            mach["root"].rotation_euler = (0.0, math.radians(62.0), math.radians(8.0))
        else:
            mach["root"].rotation_euler = (math.radians(24.0), math.radians(-68.0), math.radians(18.0))
    return {"root": root, "machine": mach, "bench": bench,
            "machine_pos": machine_pos, "machine_scale": machine_scale}


# ====================================================================== time stream
def build_stream(bgm, name="stream", variant="gold", machine_pos=(0.0, 1.2, 0.0), S=6.8,
                 with_machine=True, horizon_z=0.0):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    rng = random.Random(77)
    if variant in ("gold", "streaks"):
        top, bottom, mid = "#67808e", "#f8dc9f", "#d9b777"
        linear_gradient_bg(bgm, name + "_sky", 150, 52, 28.0, bottom, top, axis="Z", z_center=18.0,
                           mid_hex=mid, mid_pos=0.55)
        # horizon floor band
        bgm.box(name + "_horizon", (0, 20.0, -0.35), (150, 14, 0.7), fm(bgm, "#e9bf78", "glow"))
        cols = ["#ffe7b4", "#ffd98a", "#fff2cf", "#e9c37a", "#f6b96a"]
        build_streaks(bgm, name + "_streak_far", None, 26, 11, (-16, 16), (8, 11), (0.8, 7.5),
                      (1.2, 4.0), (0.035, 0.08), cols, dir_x=1.0)
        build_streaks(bgm, name + "_streak_mid", None, 22, 12, (-9, 9), (3.8, 6.5), (0.3, 5.2),
                      (0.7, 2.8), (0.045, 0.10), cols)
        if with_machine:
            mach = build_time_machine(bgm, name + "_machine", loc=machine_pos, S=S)
        else:
            mach = None
        return {"root": root, "machine": mach}

    if variant == "green":
        linear_gradient_bg(bgm, name + "_sky", 150, 52, 30.0, "#e6e7ba", "#8fb7cc", axis="Z", z_center=18.0,
                           mid_hex="#c7dcbd", mid_pos=0.48)
        # rolling hills
        for i, (hx, hy, rz, rx, col) in enumerate([(-18, 26, 1.5, 18, "#9cc07a"), (12, 24, 1.8, 16, "#86af6d"),
                                                   (0, 21, 1.2, 14, "#a8c982")]):
            o = sphere(bgm, name + "_hill", (hx, hy, -rz * 0.35), rz, fm(bgm, col, "glow"), root,
                       seg=32, rings=12, squash=(rx / rz, 1.4, 1.0))
            mark_bg(o)
        # broad meadow
        bgm.box(name + "_meadow", (0, 12, -0.10), (120, 70, 0.20), fm(bgm, "#8db56a", "glow"))
        # huge strange far buildings (pale green-white towers, spheres, spires)
        for i, (bx, by, bh, br, kind) in enumerate([(-13, 21, 7.5, 1.7, "tower"), (-8.5, 23, 10.0, 1.25, "spire"),
                                                    (9.5, 22, 8.5, 1.5, "dome"), (14.0, 20.5, 6.5, 2.0, "tower"),
                                                    (2.0, 24, 11.0, 0.95, "spire")]):
            pale = "#d7dfca" if i % 2 == 0 else "#c2ceb8"
            shade = "#9aaa95"
            if kind == "spire":
                bgm.lathe(name + "_far_tower", [(0.002, 0.0), (br, 0.0), (br * 0.86, bh * 0.62),
                                                (br * 0.45, bh * 0.84), (0.02, bh)],
                          (bx, by, 0.0), fm(bgm, pale, "glow"), root, segments=16)
            elif kind == "dome":
                bgm.lathe(name + "_far_tower", [(0.002, 0.0), (br, 0.0), (br, bh * 0.55),
                                                (br * 0.82, bh * 0.72), (0.01, bh)],
                          (bx, by, 0.0), fm(bgm, pale, "glow"), root, segments=18)
            else:
                bgm.box(name + "_far_tower", (bx, by, bh / 2), (br * 1.5, br * 1.5, bh),
                        fm(bgm, pale, "glow"), root, bevel=0.4)
                bgm.lathe(name + "_far_cap", [(0.002, 0.0), (br * 0.80, 0.0), (br * 0.65, 0.9), (0.002, 1.4)],
                          (bx, by, bh), fm(bgm, pale, "glow"), root, segments=14)
            # dark window slits
            for k in range(4):
                w = bgm.box(name + "_far_win", (bx, by - br * 0.86, 1.2 + k * bh * 0.18),
                            (br * 0.34, 0.05, bh * 0.055), fm(bgm, shade, "glow"), root)
                w["ep04_noink"] = 1
        # distant flock accents
        for i in range(10):
            fx, fy, fz = rng.uniform(-22, 22), rng.uniform(20, 27), rng.uniform(5.5, 11.0)
            s = rng.uniform(0.25, 0.65)
            for sgn in (-1, 1):
                w = bgm.box(name + "_bird", (fx + sgn * s * 0.6, fy, fz + s * 0.22),
                            (s, 0.05, 0.08), fm(bgm, "#4f6a65", "glow"), root)
                w.rotation_euler = (0.0, math.radians(sgn * 28), 0.0)
                mark_bg(w)
        if with_machine:
            mach = build_time_machine(bgm, name + "_machine", loc=machine_pos, S=S)
        else:
            mach = None
        # patches of foreground grass
        for i in range(18):
            gx, gy = rng.uniform(-16, 16), rng.uniform(-1, 16)
            sphere(bgm, name + "_tuft", (gx, gy, 0.05), rng.uniform(0.25, 0.7), fm(bgm, "#6f9655", "glow"), root,
                   seg=8, rings=4, squash=(1.6, 1.0, 0.25))
        return {"root": root, "machine": mach}

    # sky variant: sun arc + moon
    linear_gradient_bg(bgm, name + "_sky", 160, 70, 34.0, "#f5d38a", "#57739c", axis="Z", z_center=24.0,
                       mid_hex="#b8cfd4", mid_pos=0.50)
    # sun as a glowing arc + disc
    sun_c = (-7.5, 31.0, 18.0)
    sphere(bgm, name + "_sun", sun_c, 3.8, fm(bgm, "#ffe6a0", "glow"), None, seg=28, rings=12)
    sphere(bgm, name + "_sun_halo", (sun_c[0], 31.4, sun_c[2]), 5.3, alpha_mat(bgm, name + "_halo", "#ffe6a0", 0.22),
           None, seg=28, rings=12)
    arc_pts = []
    for i in range(41):
        t = i / 40.0
        ang = math.radians(205 + 130 * t)
        arc_pts.append((-2.0 + 21.0 * math.cos(ang), 30.2, -6.0 + 23.0 * math.sin(ang)))
    bgm.tube(name + "_sun_arc", arc_pts, 0.085, fm(bgm, "#ffe2a0", "glow"), root)
    # moon
    sphere(bgm, name + "_moon", (8.6, 30.5, 16.5), 1.45, fm(bgm, "#f1ead6", "glow"), None, seg=24, rings=10)
    sphere(bgm, name + "_moon_shade", (9.05, 29.9, 16.75), 1.30, fm(bgm, "#d9d2c2", "glow"), None, seg=24, rings=10)
    # horizon low hills
    for i, (hx, rz, rx, col) in enumerate([(-16, 2.0, 20, "#8aa47a"), (8, 1.6, 18, "#738f6c"), (20, 2.2, 18, "#93ad80")]):
        o = sphere(bgm, name + "_horizon_hill", (hx, 26, -rz * 0.35), rz, fm(bgm, col, "glow"), None,
                   seg=28, rings=10, squash=(rx / rz, 1.2, 1.0))
        mark_bg(o)
    bgm.box(name + "_ground", (0, 12, -1.4), (160, 40, 2.8), fm(bgm, "#6f8a62", "glow"))
    return {"root": root, "machine": None}


def build_skyline(bgm, name="skyline"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    rng = random.Random(123)
    linear_gradient_bg(bgm, name + "_sky", 180, 70, 36.0, "#f2b769", "#4d5f8c", axis="Z", z_center=22.0,
                       mid_hex="#c98878", mid_pos=0.46)
    # distant orange hills / horizon glow
    sphere(bgm, name + "_sunset", (0, 33, 5.0), 12.0, fm(bgm, "#ffd790", "glow"), None, seg=28, rings=10,
           squash=(2.0, 0.4, 0.55))
    # three skyline layers (far, mid, near)
    layers = [
        {"y": 23.0, "z": 3.2, "hmax": 10.0, "cols": ["#71809f", "#7d8aa8"], "win": "#f6d690", "n": 22,
         "base": "#b7a89a"},
        {"y": 17.5, "z": 1.4, "hmax": 9.0, "cols": ["#3e507a", "#475a86"], "win": "#ffd98a", "n": 17, "base": "#8d827e"},
        {"y": 11.5, "z": 0.5, "hmax": 8.2, "cols": ["#263653", "#2d3f60"], "win": "#ffd98a", "n": 13, "base": "#55505c"},
    ]
    for li, L in enumerate(layers):
        for i in range(L["n"]):
            x = -24.0 + i * (48.0 / (L["n"] - 1)) + rng.uniform(-0.6, 0.6)
            h = L["hmax"] * rng.uniform(0.35, 1.0) * (0.75 + 0.25 * math.exp(-abs(x) / 12.0))
            w = rng.uniform(1.2, 2.5)
            col = L["cols"][i % len(L["cols"])]
            base_z = 0.0
            top_kind = rng.choice(["flat", "step", "spire", "dome"])
            bgm.box(f"{name}_tower", (x, L["y"], base_z + h / 2), (w, w, h), fm(bgm, col, "glow"), root, bevel=0.06)
            if top_kind == "step":
                bgm.box(f"{name}_step", (x, L["y"], base_z + h + 0.35), (w * 0.62, w * 0.62, 0.7),
                        fm(bgm, col, "glow"), root, bevel=0.05)
            elif top_kind == "spire":
                bgm.tube(f"{name}_spire", [(x, L["y"], base_z + h), (x, L["y"], base_z + h + 1.8)], 0.07,
                         fm(bgm, col, "glow"), root)
            elif top_kind == "dome":
                sphere(bgm, f"{name}_dome", (x, L["y"], base_z + h), w * 0.42, fm(bgm, col, "glow"), root,
                       seg=14, rings=7, squash=(1.0, 1.0, 0.8))
            # windows grid
            rows = max(2, int(h / 0.72))
            cols_n = max(2, int(w / 0.42))
            for r in range(rows):
                for c in range(cols_n):
                    if rng.random() < 0.48:
                        wx = x - w * 0.36 + c * (w * 0.72 / max(1, cols_n - 1))
                        wz = base_z + 0.5 + r * 0.68
                        bgm.box(f"{name}_win", (wx, L["y"] - w * 0.505, wz), (0.14, 0.04, 0.25),
                                fm(bgm, L["win"], "glow"), root)
    # foreground water/ground band
    bgm.box(name + "_ground", (0, 8, -0.5), (120, 30, 1.0), fm(bgm, "#1d2a42", "glow"), root)
    build_streaks(bgm, name + "_glint", None, 18, 7, (-16, 16), (6, 9), (0.1, 1.1), (0.8, 2.6),
                  (0.025, 0.06), ["#ffd98a", "#f6b96a", "#e9c37a"])
    return {"root": root}


# ====================================================================== dials / cards / inserts
def build_dial_panel(bgm, name="dial_panel", year_blank=True, mode="race"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    brass = km(bgm, "brass", "form")
    brass_d = km(bgm, "brass_dark", "form")
    dark = km(bgm, "passage_dark", "glow")
    face = km(bgm, "dial_face", "glow")
    # deep blue-black backing
    bgm.box(name + "_back", (0, 0.55, 1.85), (7.4, 0.25, 4.4), fm(bgm, "#17243a", "form"), root)
    # brass plate, riveted
    bgm.box(name + "_plate", (0, 0.38, 1.85), (6.2, 0.18, 3.3), brass, root, bevel=0.10)
    bgm.box(name + "_inset", (0, 0.275, 1.85), (5.8, 0.04, 2.9), brass_d, root, bevel=0.07)
    # rivets
    for rx in (-2.75, 2.75):
        for rz in (0.52, 1.85, 3.18):
            sphere(bgm, name + "_rivet", (rx, 0.24, rz), 0.055, brass, root, seg=8, rings=4)
    # four dials centered at z = 2.18
    angles = [(300, 120), (35, 250), (160, 70), (250, 320)] if mode == "race" else [(300, 240), (0, 0), (30, 180), (270, 60)]
    for i, dx in enumerate((-1.95, -0.65, 0.65, 1.95)):
        c = (dx, 0.20, 2.20)
        disc(bgm, name + "_bezel", c, 0.48, 0.10, brass, root, "-Y", seg=38)
        disc(bgm, name + "_bezel_in", (dx, 0.145, 2.20), 0.405, 0.05, dark, root, "-Y", seg=36)
        disc(bgm, name + "_face", (dx, 0.115, 2.20), 0.36, 0.035, face, root, "-Y", seg=36)
        for k in range(12):
            a = 2 * math.pi * k / 12
            big = k % 3 == 0
            tk = bgm.box(name + "_tick", (dx + math.sin(a) * 0.275, 0.088, 2.20 + math.cos(a) * 0.275),
                         (0.024 if big else 0.015, 0.012, 0.085 if big else 0.050), dark, root)
            tk.rotation_euler = (0.0, a, 0.0)
        ha, ma = angles[i]
        for ang, ln, wd, yy in ((ha, 0.19, 0.032, 0.078), (ma, 0.28, 0.024, 0.070)):
            piv = G(bgm, name + "_hand", (dx, yy, 2.20), 0.0, parent=root)
            piv.rotation_euler = (0.0, math.radians(ang), 0.0)
            bgm.box(name + "_handbar", (0, 0, ln / 2), (wd, 0.016, ln), dark, piv, bevel=0.006)
        disc(bgm, name + "_hub", (dx, 0.062, 2.20), 0.055, 0.025, brass, root, "-Y", seg=14)
    # blank year strip where the overlay sprite lands (screen ~70% from top)
    bgm.box(name + "_year_plate", (0.0, 0.268, 1.285), (4.4, 0.035, 0.50), brass, root, bevel=0.035)
    bgm.box(name + "_year_inset", (0.0, 0.244, 1.285), (4.1, 0.02, 0.36), fm(bgm, "#efe6d2", "glow"), root,
            bevel=0.025)
    for sx in (-2.15, 2.15):
        sphere(bgm, name + "_year_stud", (sx, 0.225, 1.285), 0.045, brass, root, seg=8, rings=4)
    return {"root": root}


def big_clock_scene(bgm, name="big_clock", hour=10, minute=1):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # warm dim wall backdrop
    linear_gradient_bg(bgm, name + "_wall", 20, 12, 2.4, "#3a211c", "#160f12", axis="Z", z_center=1.5)
    # wooden clock surround, centre high enough that the label sits at 70% height
    bgm.box(name + "_case", (0, 0.6, 1.55), (2.55, 0.22, 2.48), km(bgm, "wood", "form"), root, bevel=0.10)
    bgm.box(name + "_case_in", (0, 0.47, 1.55), (2.32, 0.10, 2.24), km(bgm, "wood_light", "form"), root, bevel=0.08)
    bgm.box(name + "_pediment", (0, 0.46, 2.86), (2.1, 0.24, 0.18), km(bgm, "wood", "form"), root, bevel=0.05)
    sphere(bgm, name + "_finial", (0, 0.46, 3.04), 0.11, km(bgm, "brass", "form"), root, seg=10, rings=5)
    make_clock(bgm, name + "_clock", 0.80, hour * 30.0 + minute * 0.5, minute * 6.0, parent=root,
               loc=(0.0, 0.39, 1.86), bezel_mat=km(bgm, "brass", "form"), face_mat=km(bgm, "dial_face", "glow"),
               tick_mat=km(bgm, "passage_dark", "glow"), hand_mat=km(bgm, "passage_dark", "glow"),
               bezel_w=0.12)
    # blank brass label plaque around z=1.08 (lands about 70% from top at camera below)
    bgm.box(name + "_plaque", (0.0, 0.34, 0.98), (1.25, 0.05, 0.36), km(bgm, "brass_dark", "form"), root, bevel=0.04)
    bgm.box(name + "_plaque_in", (0.0, 0.305, 0.98), (1.10, 0.02, 0.26), fm(bgm, "#efe6d2", "glow"), root, bevel=0.025)
    # soft bokeh discs in foreground/background
    for i, (bx, bz, br, col, a) in enumerate([(-1.35, 1.45, 0.075, "#ffcf7a", 0.34), (-1.55, 2.35, 0.05, "#ffd98a", 0.30),
                                              (1.48, 1.75, 0.09, "#ffca74", 0.28), (1.25, 0.68, 0.055, "#ffd98a", 0.34),
                                              (-0.88, 0.56, 0.04, "#fff1c2", 0.30), (0.92, 2.62, 0.045, "#ffcf7a", 0.26)]):
        o = sphere(bgm, name + "_bokeh", (bx, 0.20, bz), br, alpha_mat(bgm, name + f"_bok{i}", col, a), root,
                   seg=14, rings=7)
        mark_bg(o)
    return {"root": root}


def build_brand_bg(bgm, name="brand_bg"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # espresso gradient card
    linear_gradient_bg(bgm, name + "_bg", 18, 11, 4.0, "#54422f", "#2b211b", axis="Z", z_center=1.4,
                       mid_hex="#3d3025", mid_pos=0.45)
    # gold rule + small diamond ornament (brand text overlays around the 70% anchor below it)
    gold = fm(bgm, "#e8b866", "glow")
    bgm.box(name + "_rule", (0.0, 3.05, 1.56), (1.45, 0.03, 0.036), gold, root)
    dia = bgm.box(name + "_dia", (0.0, 3.02, 1.56), (0.090, 0.03, 0.090), gold, root)
    dia.rotation_euler = (0.0, math.radians(45), 0.0)
    for sx in (-0.78, 0.78):
        e = bgm.box(name + "_rule_end", (sx, 3.05, 1.56), (0.075, 0.03, 0.075), gold, root)
        e.rotation_euler = (0.0, math.radians(45), 0.0)
        bgm.box(name + "_rule_tick", (sx * 0.93, 3.05, 1.56), (0.055, 0.03, 0.055), gold, root).rotation_euler = (
            0.0, math.radians(45), 0.0)
    # faint bokeh
    for i, (bx, bz, br, a) in enumerate([(-1.45, 2.55, 0.055, 0.10), (1.42, 2.30, 0.045, 0.09),
                                         (-1.12, 0.85, 0.035, 0.08), (1.55, 1.05, 0.05, 0.08)]):
        o = sphere(bgm, name + "_bokeh", (bx, 3.2, bz), br, alpha_mat(bgm, name + f"_bok{i}", "#e0aa5b", a), root,
                   seg=14, rings=7)
        mark_bg(o)
    return {"root": root}


def build_glass_closeup(bgm, name="glass_closeup"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # warm dark backdrop with bokeh + table edge
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 4.2, "#5a2c1d", "#1a0e0d", axis="Z", z_center=1.5,
                       mid_hex="#3a1a14", mid_pos=0.5)
    bgm.box(name + "_table", (0, 1.7, 0.42), (9.0, 4.0, 0.22), fm(bgm, "#4a2a1d", "form"), root, bevel=0.03)
    bgm.box(name + "_table_edge", (0, 0.15, 0.40), (9.0, 0.14, 0.24), fm(bgm, "#2c1812", "form"), root, bevel=0.02)
    # big glass with wine
    glass = make_glass_obj(bgm, name + "_glass", fill=0.82, drink_hex="#8f1f2c")
    glass.parent = root
    glass.location = (0.0, 0.0, 0.53)
    glass.scale = (3.05, 3.05, 3.05)
    # extra rim highlight ring
    ring_xy(bgm, name + "_rim", (0.0, 0.0, 0.53 + 0.215 * 3.05), 0.05 * 3.05, 0.05 * 3.05, 0.010,
            fm(bgm, "#f0dca6", "glow"), root, n=32)
    # golden bokeh spheres
    rng = random.Random(8)
    for i in range(22):
        bx, by, bz = rng.uniform(-4.5, 4.5), rng.uniform(2.4, 3.8), rng.uniform(0.9, 3.8)
        br = rng.uniform(0.05, 0.19)
        col = rng.choice(["#ffd98a", "#ffbf72", "#ffe7b4", "#e6a15c"])
        o = sphere(bgm, name + "_bokeh", (bx, by, bz), br, alpha_mat(bgm, name + f"_bok{i}", col, rng.uniform(0.16, 0.38)),
                   root, seg=14, rings=7)
        mark_bg(o)
    return {"root": root, "glass": glass}


def build_note_scene(bgm, name="note_scene"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 4.0, "#55352a", "#1c1312", axis="Z", z_center=1.5)
    # blurred dark room props behind
    for bx, bz, bw, bh, col in [(-1.9, 1.2, 0.6, 2.8, "#3c2a23"), (1.9, 0.9, 0.72, 2.4, "#33231e"),
                                (-0.9, 2.8, 1.0, 0.35, "#5e4030"), (1.1, 2.75, 1.2, 0.32, "#5a3c2e")]:
        bgm.box(name + "_bgprop", (bx, 3.3, bz), (bw, 0.4, bh), fm(bgm, col, "form"), root, bevel=0.08)
    # warm bokeh
    rng = random.Random(21)
    for i in range(16):
        o = sphere(bgm, name + "_bokeh", (rng.uniform(-2.0, 2.0), 3.0, rng.uniform(1.0, 2.9)),
                   rng.uniform(0.04, 0.12), alpha_mat(bgm, name + f"_bok{i}", "#ffcd7a", rng.uniform(0.20, 0.42)),
                   root, seg=12, rings=6)
        mark_bg(o)
    # note card, square-on to camera (no in-plane roll) so the overlay text lands cleanly at 70%
    note = make_note_card_obj(bgm, name + "_note", w=0.90, h=1.02)
    note.parent = root
    note.location = (0.0, 1.40, 1.25)
    note.rotation_euler = (math.radians(4.0), math.radians(0.0), math.radians(0.0))
    mark_bg  # note is inkable
    # hand + sleeve entering from the right, holding the lower-right edge
    hand = make_hand_prop(bgm, name + "_hand", sleeve_hex="#5d4734", cuff_hex="#e9dcc3", skin_hex="#c98f66",
                          pose="grip", side="R", scale=2.6, sleeve_len=0.55)
    hand.parent = root
    hand.location = (0.72, 1.12, 1.02)
    hand.rotation_euler = (math.radians(-4.0), math.radians(6.0), math.radians(-76.0))
    # thumb over the card edge
    return {"root": root, "note": note, "hand": hand}


def build_pocket_scene(bgm, name="pocket_scene"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 4.0, "#54301f", "#1a1010", axis="Z", z_center=1.5)
    # tabletop, tilted diagonal composition
    bgm.box(name + "_table", (0, 1.5, 0.62), (8.0, 4.0, 0.25), fm(bgm, "#6c3d24", "form"), root, bevel=0.03)
    bgm.box(name + "_table_trim", (0, -0.38, 0.60), (8.0, 0.16, 0.34), fm(bgm, "#3e2217", "form"), root, bevel=0.03)
    # pocket watch tilted up toward camera on the table, left (dial readable)
    w = make_watch_obj(bgm, name + "_watch", radius=0.31)
    w.parent = root
    w.location = (-0.64, 0.84, 1.01)
    w.rotation_euler = (math.radians(74.0), 0.0, math.radians(-6.0))
    # chain trailing from the crown of the watch across the table to the right
    pts = []
    for i in range(17):
        t = i / 16.0
        pts.append((-0.50 + 0.92 * t + 0.09 * math.sin(t * 7.0), 0.84 + 0.18 * t,
                    0.80 + 0.045 * math.sin(t * 14.0) * (1.0 - 0.5 * t) - 0.02 * t))
    bgm.tube(name + "_chain", pts, 0.019, km(bgm, "gold", "form"), root)
    # TT sleeve (dusty grey-brown) entering from right, fingers extended toward the watch
    sleeve = make_hand_prop(bgm, name + "_sleeve", sleeve_hex="#5c392f", cuff_hex="#e6d8bd", skin_hex="#c99773",
                            pose="flat", side="R", scale=2.25, sleeve_len=1.05, fingers=True)
    sleeve.parent = root
    sleeve.location = (0.74, 0.86, 0.89)
    sleeve.rotation_euler = (math.radians(-4.0), math.radians(7.0), math.radians(95.0))
    # green smear patch on the sleeve (a tilted diamond like the old plate)
    pch = bgm.box(name + "_smear", (0.40, 0.855, 1.002), (0.36, 0.30, 0.022), fm(bgm, "#4f8a3f", "glow"), root,
                  bevel=0.02)
    pch.rotation_euler = (math.radians(-4.0), math.radians(7.0), math.radians(50.0))
    pchi = bgm.box(name + "_smear_in", (0.40, 0.830, 1.012), (0.17, 0.15, 0.022), fm(bgm, "#6aa84f", "glow"), root,
                   bevel=0.014)
    pchi.rotation_euler = (math.radians(-4.0), math.radians(7.0), math.radians(50.0))
    # strange leaf fragment resting on the sleeve near the cuff
    leaf = make_leaf_fragment_obj(bgm, name + "_leaf", scale=2.1)
    leaf.parent = root
    leaf.location = (0.19, 0.83, 1.005)
    leaf.rotation_euler = (math.radians(4.0), math.radians(10.0), math.radians(14.0))
    # tiny stopped dial detail near watch
    # bokeh
    rng = random.Random(31)
    for i in range(11):
        o = sphere(bgm, name + "_bokeh", (rng.uniform(-2.0, 2.0), 3.2, rng.uniform(1.5, 2.9)),
                   rng.uniform(0.04, 0.10), alpha_mat(bgm, name + f"_bok{i}", "#ffca78", rng.uniform(0.18, 0.36)),
                   root, seg=12, rings=6)
        mark_bg(o)
    return {"root": root, "watch": w, "sleeve": sleeve, "leaf": leaf}


def build_pulse_scene(bgm, name="pulse_scene"):
    """Close insert: Doctor's fingers on the Time Traveller's wrist."""
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 4.0, "#492b26", "#170e10", axis="Z", z_center=1.5)
    bgm.box(name + "_table", (0, 1.4, 0.62), (8.0, 4.2, 0.24), fm(bgm, "#633725", "form"), root, bevel=0.03)
    bgm.box(name + "_edge", (0, -0.45, 0.60), (8.0, 0.14, 0.34), fm(bgm, "#3c2117", "form"), root, bevel=0.03)
    # TT forearm, palm-up, dusty grey sleeve/hand entering from screen-right
    arm = make_hand_prop(bgm, name + "_tt_arm", sleeve_hex="#6d655c", cuff_hex="#d5ccbb", skin_hex="#c99a7e",
                         pose="flat", side="R", scale=3.0, sleeve_len=0.95, fingers=True)
    arm.parent = root
    arm.location = (0.66, 0.86, 0.93)
    arm.rotation_euler = (math.radians(8.0), 0.0, math.radians(-98.0))
    # medical man's hand, fingers pressing the wrist, blue-grey sleeve
    doc = make_hand_prop(bgm, name + "_doc_hand", sleeve_hex="#3c4d6b", cuff_hex="#e7ddc8", skin_hex="#b97c56",
                         pose="grip", side="L", scale=2.7, sleeve_len=0.85, fingers=True)
    doc.parent = root
    doc.location = (0.06, 0.72, 1.12)
    doc.rotation_euler = (math.radians(22.0), math.radians(10.0), math.radians(-128.0))
    # pulse beats as small soft rings/glow dots near the wrist
    for i, (px, py, pr) in enumerate([(-0.12, 0.54, 0.030), (-0.20, 0.48, 0.022), (-0.27, 0.43, 0.016)]):
        sphere(bgm, name + "_pulse", (px, py, 1.01), pr, alpha_mat(bgm, name + f"_pulse{i}", "#f6d58a", 0.55 - i * 0.12),
               root, seg=10, rings=5)
    # warm bokeh + dark room shapes
    rng = random.Random(37)
    for i in range(12):
        o = sphere(bgm, name + "_bokeh", (rng.uniform(-2.0, 2.0), 3.2, rng.uniform(1.4, 2.9)),
                   rng.uniform(0.04, 0.11), alpha_mat(bgm, name + f"_bok{i}", "#ffca78", rng.uniform(0.18, 0.38)),
                   root, seg=12, rings=6)
        mark_bg(o)
    return {"root": root}


def build_bench_insert(bgm, name="bench_insert", variant="screw_oil"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 3.3, "#4e5964", "#1d2028", axis="Z", z_center=1.4)
    # window panes in soft background
    for wx in (-1.8, 1.65):
        bgm.box(name + "_win", (wx, 3.0, 2.15), (1.1, 0.08, 1.45), fm(bgm, "#cfe9f4", "glow"), root)
        for bz in (-0.72, 0, 0.72):
            bgm.box(name + "_winbar", (wx, 2.94, 2.15 + bz), (1.1, 0.06, 0.055), fm(bgm, "#2f3742", "form"), root)
        bgm.box(name + "_winbarv", (wx, 2.93, 2.15), (0.055, 0.06, 1.45), fm(bgm, "#2f3742", "form"), root)
    # workbench top at z=1.0
    zt = 1.0
    bgm.box(name + "_top", (0, 0.9, zt - 0.10), (5.4, 2.2, 0.20), km(bgm, "bench_wood", "form"), root, bevel=0.04)
    bgm.box(name + "_edge", (0, -0.25, zt - 0.10), (5.4, 0.10, 0.24), km(bgm, "bench_edge", "form"), root, bevel=0.03)
    # brass machine plate being adjusted
    bgm.box(name + "_plate", (0.0, 0.70, zt + 0.06), (1.9, 0.85, 0.12), km(bgm, "brass", "form"), root, bevel=0.05)
    bgm.box(name + "_plate_in", (0.0, 0.70, zt + 0.126), (1.55, 0.62, 0.035), km(bgm, "brass_dark", "form"), root,
            bevel=0.025)
    for sx, sy in ((-0.78, 0.36), (0.78, 0.36), (-0.78, 1.04), (0.78, 1.04)):
        bgm.lathe(name + "_screw", [(0.002, 0.0), (0.070, 0.0), (0.080, 0.020), (0.070, 0.040), (0.002, 0.040)],
                  (sx, sy, zt + 0.14), km(bgm, "nickel", "form"), root, segments=14)
        bgm.box(name + "_slot", (sx, sy, zt + 0.184), (0.105, 0.018, 0.008), km(bgm, "iron_dark", "form"), root)
    # central screw being tightened with screwdriver
    bgm.lathe(name + "_cscrew", [(0.002, 0.0), (0.11, 0.0), (0.125, 0.035), (0.11, 0.065), (0.002, 0.065)],
              (0.04, 0.68, zt + 0.14), km(bgm, "nickel", "form"), root, segments=18)
    bgm.box(name + "_cslot", (0.04, 0.68, zt + 0.212), (0.17, 0.026, 0.012), km(bgm, "iron_dark", "form"), root).rotation_euler = (0.0, 0.0, math.radians(25))
    # oil can at right
    around = G(bgm, name + "_oilcan", (1.18, 0.55, zt), 0.0, parent=root)
    bgm.lathe(name + "_oil_body", [(0.002, 0.0), (0.20, 0.0), (0.21, 0.05), (0.20, 0.30), (0.11, 0.38),
                                   (0.065, 0.42), (0.058, 0.52), (0.035, 0.58), (0.002, 0.60)],
              (0, 0, 0), km(bgm, "oil_can", "form"), around, segments=20)
    bgm.tube(name + "_oil_spout", [(0.0, 0.0, 0.52), (-0.16, -0.10, 0.72), (-0.36, -0.18, 0.63)], 0.028,
             km(bgm, "brass", "form"), around)
    # oil droplets (one falling)
    for dz in (0.50, 0.30, 0.06):
        sphere(bgm, name + "_drop", (0.49, 0.34, zt + dz), 0.032, km(bgm, "jar_amber", "glow"), root, seg=8, rings=4,
               squash=(1.0, 1.0, 1.35))
    # two working hands: left steadies the plate, right turns the screwdriver
    h1 = make_hand_prop(bgm, name + "_hand_l", sleeve_hex="#7b2f2e", cuff_hex="#e6d5ba", skin_hex="#b97c56",
                        pose="flat", side="L", scale=1.9, sleeve_len=0.85)
    h1.parent = root
    h1.location = (-0.78, 0.30, zt + 0.20)
    h1.rotation_euler = (math.radians(-4.0), 0.0, math.radians(-58.0))
    h2 = make_hand_prop(bgm, name + "_hand_r", sleeve_hex="#7b2f2e", cuff_hex="#e6d5ba", skin_hex="#b97c56",
                        pose="grip", side="R", scale=1.9, sleeve_len=0.85)
    h2.parent = root
    h2.location = (0.48, 0.10, zt + 0.34)
    h2.rotation_euler = (math.radians(-38.0), 0.0, math.radians(-118.0))
    # screwdriver blade to the screw head
    bgm.tube(name + "_driver", [(0.70, 0.33, zt + 0.48), (0.38, 0.57, zt + 0.26), (0.05, 0.68, zt + 0.22)], 0.026,
             km(bgm, "nickel", "form"), root)
    bgm.box(name + "_driver_grip", (0.74, 0.30, zt + 0.51), (0.26, 0.10, 0.10), km(bgm, "saddle", "form"), root,
            bevel=0.045).rotation_euler = (math.radians(30.0), math.radians(32.0), math.radians(-30.0))
    # small loose screws / nut
    for i, (sx, sy) in enumerate([(-0.90, 0.58), (-0.70, 0.48), (-0.52, 0.84)]):
        bgm.lathe(name + "_loose", [(0.002, 0.0), (0.032, 0.0), (0.040, 0.018), (0.032, 0.040), (0.002, 0.040)],
                  (sx, sy, zt + 0.005), km(bgm, "nickel", "form"), root, segments=10)
    return {"root": root, "zt": zt}


def build_flower_rug(bgm, name="flower_rug"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # deep warm room backdrop low behind
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 4.0, "#3b231e", "#140e10", axis="Z", z_center=1.4)
    # red patterned rug filling lower two thirds
    bgm.box(name + "_rug", (0, 1.2, 0.72), (8.0, 4.8, 0.12), km(bgm, "runner_red", "form"), root, bevel=0.02)
    for i in range(5):
        bgm.box(name + "_rug_border", (0, -0.95 + i * 0.48, 0.70 + 0.065), (8.0, 0.045, 0.012),
                fm(bgm, "#c18a45" if i % 2 == 0 else "#5f1f1b", "glow"), root)
    for sx in (-2.5, -1.25, 0.0, 1.25, 2.5):
        bgm.box(name + "_rug_pattern", (sx, 1.05, 0.792), (0.34, 0.34, 0.012), fm(bgm, "#6d1f1f", "glow"), root).rotation_euler = (0.0, math.radians(45.0), 0.0)
    # white flower, tilted/wilted, centre-left hero: origin is the stem base, so the
    # bloom sits at local (+0.032, +0.105, +0.026)*scale -> offset the base to centre the bloom
    flower = make_white_flower_obj(bgm, name + "_flower", scale=3.9, wilted=True)
    flower.parent = root
    flower.location = (-0.22, 0.66, 0.795)
    flower.rotation_euler = (math.radians(6.0), math.radians(-14.0), math.radians(20.0))
    # scattered petals
    cut_flowers_ground(bgm, name + "_petals", root, count=12, seed=19, xr=(-1.1, 0.9), yr=(0.55, 1.55), z=0.805,
                       scale_rng=(0.7, 1.15), petals=6, petal_hex="#f6f1e4")
    # narrator's older hand + dark teal sleeve entering from right, fingers reaching toward the flower
    hand = make_hand_prop(bgm, name + "_hand", sleeve_hex="#4a5e62", cuff_hex="#f0e6d0", skin_hex="#cf9d7b",
                          pose="flat", side="L", scale=2.20, sleeve_len=0.80, fingers=True)
    hand.parent = root
    hand.location = (0.50, 0.98, 0.885)
    hand.rotation_euler = (math.radians(-5.0), math.radians(4.0), math.radians(97.0))
    # soft bokeh
    rng = random.Random(51)
    for i in range(10):
        o = sphere(bgm, name + "_bokeh", (rng.uniform(-2.2, 2.2), 3.15, rng.uniform(1.55, 2.8)),
                   rng.uniform(0.04, 0.10), alpha_mat(bgm, name + f"_bok{i}", "#ffca78", rng.uniform(0.18, 0.38)),
                   root, seg=12, rings=6)
        mark_bg(o)
    return {"root": root, "flower": flower, "hand": hand}


# ====================================================================== sphinx lawn
def build_sphinx_statue(bgm, name="sphinx", loc=(0.0, 11.5, 0.0), dusk=False, scale=1.0):
    """Huge winged sphinx statue: paws, stepped pedestal, wings, serene face. Faces -Y."""
    register_palette(bgm)
    root = G(bgm, name, loc, 0.0, scale=scale)
    stone = km(bgm, "dusk_statue", "glow") if dusk else km(bgm, "statue", "form")
    stone_sh = km(bgm, "dusk_statue_sh", "glow") if dusk else km(bgm, "statue_shade", "form")
    line_m = km(bgm, "dusk_statue_sh", "glow") if dusk else km(bgm, "statue_line", "glow")
    plinth = km(bgm, "plinth", "form")
    plinth_d = km(bgm, "plinth_dark", "form")

    # stepped pedestal
    bgm.box(name + "_ped0", (0, 0, 0.35), (8.4, 5.4, 0.7), plinth_d, root, bevel=0.06)
    bgm.box(name + "_ped1", (0, 0, 0.92), (7.6, 4.7, 0.52), plinth, root, bevel=0.07)
    bgm.box(name + "_ped_band", (0, -2.36, 0.92), (7.2, 0.10, 0.20), line_m, root, bevel=0.04)
    bgm.box(name + "_ped2", (0, 0, 1.36), (6.9, 4.1, 0.34), stone_sh, root, bevel=0.08)
    # carved step lines
    for i in range(5):
        bgm.box(name + "_step", (0, -2.75 + i * 0.24, 0.70 + i * 0.12), (8.2 - i * 0.22, 0.30, 0.11),
                stone_sh if i % 2 else plinth, root, bevel=0.03)

    # lion body (long along Y)
    body = sphere(bgm, name + "_body", (0, 0.35, 2.55), 1.55, stone, root, seg=28, rings=14,
                  squash=(1.65, 2.15, 1.08))
    # haunches
    for sx in (-1, 1):
        sphere(bgm, name + "_haunch", (sx * 1.55, 1.35, 2.25), 1.05, stone, root, seg=20, rings=10,
               squash=(0.95, 1.25, 1.05))
    # chest
    sphere(bgm, name + "_chest", (0, -1.05, 2.55), 1.38, stone, root, seg=24, rings=12, squash=(1.25, 1.05, 1.28))
    # front legs + paws (towards camera)
    for sx in (-1, 1):
        bgm.box(name + "_foreleg", (sx * 0.82, -2.25, 1.95), (0.62, 2.0, 0.62), stone, root, bevel=0.28)
        paw = sphere(bgm, name + "_paw", (sx * 0.84, -3.02, 1.74), 0.48, stone, root, seg=20, rings=10,
                     squash=(1.05, 1.45, 0.72))
        # toes
        for k in (-1, 0, 1):
            sphere(bgm, name + "_toe", (sx * 0.84 + k * 0.23, -3.42, 1.70), 0.17, stone_sh, root, seg=12, rings=6,
                   squash=(1.0, 1.1, 0.8))
        # claw lines
        bgm.box(name + "_claw", (sx * 0.84, -3.60, 1.62), (0.48, 0.06, 0.045), line_m, root, bevel=0.02)
    # rear legs tucked
    for sx in (-1, 1):
        sphere(bgm, name + "_hindpaw", (sx * 1.5, -0.9, 1.72), 0.50, stone, root, seg=16, rings=8,
               squash=(1.0, 1.5, 0.72))

    # wings: two big scalloped plumes rising behind the body
    for side in (-1, 1):
        pts = [(side * 1.28, 4.45), (side * 1.55, 5.55), (side * 1.85, 6.40), (side * 2.25, 6.90),
               (side * 2.65, 7.62), (side * 3.00, 6.50), (side * 3.14, 5.35), (side * 2.92, 4.30),
               (side * 2.52, 4.85), (side * 2.22, 3.80), (side * 1.78, 4.42), (side * 1.52, 3.55),
               (side * 1.22, 4.15)]
        pts = [(x, z) for x, z in pts]
        wing = prism_xz(bgm, name + "_wing", pts, 1.05, 0.42, stone, root)
        wing.location = (0.0, 0.0, 0.0)
        # wing ridge feathers (inner shaded plumes)
        for k, (ox, oz, lx, lz) in enumerate([(1.78, 5.15, 0.80, 2.35), (2.25, 5.35, 0.70, 2.15),
                                              (2.72, 5.05, 0.36, 1.95)]):
            p = [(side * ox - side * 0.16, 0.0), (side * ox + side * 0.16, 0.0),
                 (side * (ox + 0.10), lz / 2), (side * (ox - 0.10), lz)]
            w2 = prism_xz(bgm, name + "_wing_feather", [(x, z) for x, z in p], 0.86, 0.14, stone_sh, root)
            w2.location = (0, 0, oz - 0.55)

    # neck + head
    sphere(bgm, name + "_neck", (0, -1.25, 3.55), 1.15, stone, root, seg=24, rings=12, squash=(1.0, 0.92, 1.18))
    head_c = (0.0, -1.75, 4.95)
    sphere(bgm, name + "_head", head_c, 1.22, stone, root, seg=28, rings=14, squash=(1.05, 0.96, 1.10))
    # serene weathered face: deeply lidded almond eyes, soft brow ridges, broad nose, faint half smile
    for sx in (-1, 1):
        # shallow eye socket shadow
        sphere(bgm, name + "_socket", (sx * 0.46, -2.82, 5.10), 0.30, stone_sh, root, seg=16, rings=8,
               squash=(1.15, 0.30, 0.62))
        # carved upper eyelid ridge (stone) with a thin dark lash line below it
        sphere(bgm, name + "_lid_ridge", (sx * 0.46, -2.90, 5.13), 0.235, stone, root, seg=16, rings=8,
               squash=(1.18, 0.34, 0.42))
        lash = bgm.box(name + "_lash", (sx * 0.46, -2.985, 5.085), (0.44, 0.045, 0.042), line_m, root, bevel=0.018)
        lash.rotation_euler = (0.0, math.radians(sx * -7.0), 0.0)
        low = bgm.box(name + "_lash_low", (sx * 0.46, -2.975, 5.045), (0.30, 0.035, 0.026), stone_sh, root, bevel=0.012)
        low.rotation_euler = (0.0, math.radians(sx * 6.0), 0.0)
        # brow ridge: soft stone arc above
        br = sphere(bgm, name + "_brow", (sx * 0.47, -2.84, 5.40), 0.30, stone_sh, root, seg=14, rings=7,
                    squash=(1.18, 0.34, 0.24))
        br.rotation_euler = (0.0, math.radians(sx * -6.0), 0.0)
    # nose: broad weathered bridge, rounded tip, soft nostril wings
    prism_xz(bgm, name + "_nose", [(-0.13, 5.08), (0.13, 5.08), (0.115, 4.76), (0.0, 4.66), (-0.115, 4.76)],
             -3.10, 0.26, stone_sh, root)
    sphere(bgm, name + "_nose_tip", (0.0, -3.0, 4.74), 0.155, stone, root, seg=14, rings=7, squash=(1.05, 0.74, 0.78))
    for sx in (-1, 1):
        sphere(bgm, name + "_nostril", (sx * 0.115, -2.99, 4.70), 0.075, stone, root, seg=10, rings=5,
               squash=(1.0, 0.8, 0.8))
    # mouth: faint half smile — upper lip, fuller lower lip, thin dark line with upturned corners
    bgm.box(name + "_lip_up", (0.0, -3.03, 4.435), (0.50, 0.09, 0.070), stone_sh, root, bevel=0.034)
    bgm.box(name + "_lip_low", (0.0, -3.02, 4.36), (0.42, 0.09, 0.075), stone, root, bevel=0.034)
    for sx in (-1, 1):
        c = bgm.box(name + "_lip_corner", (sx * 0.275, -3.02, 4.46), (0.20, 0.08, 0.050), stone_sh, root, bevel=0.024)
        c.rotation_euler = (0.0, math.radians(sx * -24.0), 0.0)
    bgm.box(name + "_mouth_line", (0.0, -3.088, 4.40), (0.52, 0.025, 0.026), line_m, root, bevel=0.013)
    for sx in (-1, 1):
        m = bgm.box(name + "_mouth_corner", (sx * 0.285, -3.07, 4.425), (0.10, 0.025, 0.022), line_m, root, bevel=0.010)
        m.rotation_euler = (0.0, math.radians(sx * -32.0), 0.0)
    # philtrum shadow + chin
    bgm.box(name + "_philtrum", (0.0, -3.075, 4.55), (0.05, 0.03, 0.11), stone_sh, root, bevel=0.02)
    sphere(bgm, name + "_chin", (0, -2.95, 4.12), 0.34, stone, root, seg=16, rings=8, squash=(1.25, 0.82, 0.72))
    # cheeks
    for sx in (-1, 1):
        sphere(bgm, name + "_cheek", (sx * 0.60, -2.72, 4.76), 0.42, stone, root, seg=16, rings=8,
               squash=(1.0, 0.8, 0.82))

    # headdress: striped nemes-like flared crown + side lappets
    bgm.box(name + "_crown_top", (0, -1.65, 6.22), (2.35, 1.9, 0.42), stone_sh, root, bevel=0.16)
    bgm.box(name + "_crown_band", (0, -2.55, 5.86), (2.10, 0.34, 0.26), stone, root, bevel=0.10)
    # central uraeus / sun disc ornament
    disc(bgm, name + "_sun_disc", (0.0, -2.78, 6.22), 0.36, 0.15, stone_sh, root, "-Y", seg=24)
    ring_xz(bgm, name + "_sun_ring", (0.0, -2.86, 6.22), 0.44, 0.44, 0.055, line_m, root, n=28)
    # side lappets framing face
    for sx in (-1, 1):
        lap = bgm.box(name + "_lappet", (sx * 1.14, -2.08, 4.74), (0.58, 0.52, 1.98), stone_sh, root, bevel=0.18)
        lap.rotation_euler = (0.0, math.radians(sx * -5.0), 0.0)
        # single broad inlay band down each lappet (no ladder stripes)
        bgm.box(name + "_lappet_band", (sx * 1.15, -2.33, 4.72), (0.26, 0.05, 1.30), stone, root, bevel=0.11)

    # weather cracks
    for (cx, cz, ln, ang) in [(-0.72, 5.62, 0.45, 22), (0.86, 4.45, 0.37, -26), (-0.30, 4.14, 0.30, 12),
                              (1.82, 2.90, 0.72, 18), (-1.92, 2.50, 0.60, -14)]:
        c = bgm.box(name + "_crack", (cx, -3.055 if abs(cx) < 1.1 else -1.45, cz), (0.035, 0.03, ln), line_m, root)
        c.rotation_euler = (0.0, math.radians(ang), 0.0)
    return {"root": root, "head_centre": (0.0, -1.75, 4.95)}


def build_lawn(bgm, name="lawn", dusk=False, hail=0.0, sphinx_pos=(0.0, 11.5, 0.0), sphinx_scale=1.0,
               bushes=True, sky=True, machine_pos=(-3.6, 1.0, 0.0), S=6.8, with_machine=True,
               with_sphinx=True, close_bushes=False):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    rng = random.Random(101)
    grass = km(bgm, "dusk_grass", "form") if dusk else km(bgm, "grass", "form")
    grass_d = km(bgm, "dusk_grass_dark", "form") if dusk else km(bgm, "grass_dark", "form")
    grass_l = fm(bgm, "#5f7f58", "glow") if dusk else km(bgm, "grass_light", "glow")
    bush = km(bgm, "dusk_bush", "form") if dusk else km(bgm, "bush", "form")
    bush_d = km(bgm, "dusk_bush_hi", "form") if dusk else km(bgm, "bush_hi", "form")

    if sky:
        if dusk:
            linear_gradient_bg(bgm, name + "_sky", 200, 90, 42.0, "#d98f5a", "#141a3c", axis="Z", z_center=20.0,
                               mid_hex="#4a3f6e", mid_pos=0.40)
            # dusk stars
            for i in range(34):
                sx, sz = rng.uniform(-45, 45), rng.uniform(22, 50)
                o = sphere(bgm, name + "_star", (sx, 41.0, sz), rng.uniform(0.07, 0.16), fm(bgm, "#f6e6c8", "glow"),
                           None, seg=6, rings=3)
                mark_bg(o)
            sphere(bgm, name + "_moon", (16, 40.5, 34), 2.5, fm(bgm, "#f3e9cf", "glow"), None, seg=24, rings=10)
        else:
            linear_gradient_bg(bgm, name + "_sky", 200, 90, 42.0, "#f6e6b4", "#bcd3d6", axis="Z", z_center=24.0,
                               mid_hex="#dfe6c2", mid_pos=0.5)
            # soft sunlit cloud bands
            for i in range(8):
                cx, cz = rng.uniform(-36, 36), rng.uniform(18, 40)
                sphere(bgm, name + "_cloud", (cx, 39.0, cz), rng.uniform(1.6, 2.8), alpha_mat(bgm, name + f"_cloud{i}", "#fff8e0", 0.30),
                       None, seg=20, rings=8, squash=(2.6, 0.08, 0.62))

    # meadow ground with soft rolling variations
    bgm.box(name + "_ground", (0, 9.0, -0.50), (160, 100, 1.0), grass, root)
    for i in range(10):
        hx, hy, hr = rng.uniform(-30, 30), rng.uniform(10, 35), rng.uniform(2.0, 4.0)
        sphere(bgm, name + "_mound", (hx, hy, -hr * 0.72), hr, grass if i % 2 else grass_d, root, seg=18, rings=8,
               squash=(1.8, 1.2, 0.42))
    # grass tufts near foreground
    for i in range(50):
        gx, gy = rng.uniform(-12, 12), rng.uniform(-1, 10)
        # keep clear zone around the machine camera path
        if abs(gx - machine_pos[0]) < 1.3 and -0.5 < gy < 1.8:
            continue
        s = rng.uniform(0.14, 0.38)
        t = bgm.lathe(name + "_tuft", [(0.002, 0.0), (s * 0.55, 0.0), (s * 0.30, s * 1.8), (0.002, s * 2.3)],
                      (gx, gy, 0.0), grass_d if i % 3 else grass_l, root, segments=7)
        t["ep04_noink"] = 1

    # clipped hedge rows and flowering bushes at the statue's feet / behind TT
    if bushes:
        row_y = 5.6 if not close_bushes else 4.6
        for side in range(-9, 10):
            bx = side * 2.25 + (0.5 if side % 2 else 0.0)
            if abs(bx) < 3.8 and abs(row_y - 5.6) < 0.1:
                continue
            br = rng.uniform(1.25, 1.75)
            bz = 0.65 + rng.uniform(0.0, 0.35)
            sphere(bgm, name + "_hedge", (bx, row_y + rng.uniform(-0.3, 0.3), bz), br, bush if side % 2 else bush_d,
                   root, seg=16, rings=8, squash=(1.05, 0.9, 0.85))
            for k in range(3):
                bx2 = bx + rng.uniform(-0.7, 0.7)
                sphere(bgm, name + "_hedge_top", (bx2, row_y - 0.2, bz + br * 0.62), br * 0.55,
                       bush_d if k % 2 else bush, root, seg=12, rings=6, squash=(1.0, 0.9, 0.8))
            # blossom dots
            for k in range(2):
                sphere(bgm, name + "_blossom", (bx + rng.uniform(-0.8, 0.8), row_y - 0.95, bz + rng.uniform(0.1, 0.9)),
                       0.075, km(bgm, "flower_white", "glow"), root, seg=6, rings=3)
        # closer individual flowering bushes left/right
        for (bx, by, br) in ([(-5.4, 2.0, 1.1), (5.6, 2.8, 1.25), (-6.8, 4.2, 1.5), (6.9, 4.6, 1.45)] if not close_bushes else
                             [(-3.6, 2.4, 1.15), (3.4, 2.0, 1.2), (-4.5, 3.9, 1.45), (4.4, 4.2, 1.4)]):
            sphere(bgm, name + "_bush", (bx, by, br * 0.72), br, bush, root, seg=18, rings=9, squash=(1.1, 0.95, 0.88))
            for k in range(5):
                sphere(bgm, name + "_bush_top", (bx + rng.uniform(-br * 0.5, br * 0.5), by - rng.uniform(0.1, br * 0.5),
                                                 br * (0.95 + rng.uniform(0.0, 0.45))), br * 0.42, bush_d, root,
                       seg=12, rings=6, squash=(1.0, 0.9, 0.82))
            for k in range(6):
                sphere(bgm, name + "_bush_flower", (bx + rng.uniform(-br * 0.75, br * 0.75), by - rng.uniform(0.55, br * 0.95),
                                                    br * (0.45 + rng.uniform(0.0, 0.75))), 0.085,
                       km(bgm, "flower_white" if k % 3 else "flower_pink", "glow"), root, seg=6, rings=3)

    # distant trees on horizon
    for i in range(10):
        tx, ty = rng.uniform(-34, 34), rng.uniform(24, 36)
        if abs(tx) < 7:
            continue
        th = rng.uniform(3.0, 5.5)
        bgm.tube(name + "_tree_trunk", [(tx, ty, 0), (tx, ty, th * 0.55)], 0.22, grass_d if dusk else km(bgm, "bush_dark", "form"), root)
        sphere(bgm, name + "_tree_crown", (tx, ty, th * 0.78), th * 0.42, bush_d if i % 2 else bush, root, seg=14, rings=7,
               squash=(1.2, 1.0, 1.1))

    if with_sphinx:
        statue = build_sphinx_statue(bgm, name + "_sphinx", loc=sphinx_pos, dusk=dusk, scale=sphinx_scale)
    else:
        statue = None
    if with_machine:
        mach = build_time_machine(bgm, name + "_machine", loc=machine_pos, S=S)
    else:
        mach = None

    # hailstones on the ground and suspended
    if hail > 0:
        for i in range(int(80 + 260 * hail)):
            hx, hy = rng.uniform(-9, 9), rng.uniform(-2.5, 9.5)
            # more density near camera / action area
            if i < 90:
                hx = rng.uniform(-4.5, 4.5)
                hy = rng.uniform(-2.2, 3.8)
            hr = rng.uniform(0.022, 0.070)
            hz = hr if i < 90 else rng.uniform(0.05, 4.6)
            sphere(bgm, name + "_hail", (hx, hy, hz), hr, km(bgm, "hail", "glow"), root, seg=6, rings=3)
    return {"root": root, "statue": statue, "machine": mach}


# ====================================================================== end card
def build_end_card(bgm, name="end_card"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # dusk backdrop, dimmed on the left third for text
    linear_gradient_bg(bgm, name + "_bg", 20, 12, 5.0, "#2a1c2e", "#0d0b12", axis="Z", z_center=2.0,
                       mid_hex="#1c1424", mid_pos=0.45)
    # right-side sphinx silhouette emerging from darkness (non-inked, dimmed dusk palette)
    pal = bgm.CFG["palette"]
    old_pal = {k: pal.get(k) for k in ("dusk_statue", "dusk_statue_sh")}
    pal["dusk_statue"] = "#4b4459"
    pal["dusk_statue_sh"] = "#2f2a40"
    st = build_sphinx_statue(bgm, name + "_sphinx", loc=(3.05, 3.55, -0.55), dusk=True, scale=0.50)
    for k, v in old_pal.items():
        if v is None:
            pal.pop(k, None)
        else:
            pal[k] = v
    # darken: overlay translucent dark veil on left / full
    veil = bgm.box(name + "_veil", (0.0, 4.2, 1.8), (18.0, 0.04, 11.0), alpha_mat(bgm, name + "_veil_mat", "#120d16", 0.32),
                   root)
    mark_bg(veil)
    for o in bpy.data.objects:
        if o.name.startswith(name + "_sphinx"):
            _ink_tree(o, 1)
    # faint gold horizon line behind
    bgm.box(name + "_hline", (0.0, 4.9, 0.72), (14.0, 0.03, 0.012), km(bgm, "brand_gold", "glow"), root)
    # sparse stars
    rng = random.Random(61)
    for i in range(20):
        o = sphere(bgm, name + "_star", (rng.uniform(-4.4, 4.4), 4.8, rng.uniform(1.5, 3.6)), rng.uniform(0.008, 0.018),
                   fm(bgm, "#e9d7bf", "glow"), root, seg=6, rings=3)
        mark_bg(o)
    return {"root": root, "sphinx": st}


def build_ghost_wall(bgm, name="ghost_wall"):
    register_palette(bgm)
    root = G(bgm, name, (0, 0, 0))
    # dark blue void behind
    linear_gradient_bg(bgm, name + "_bg", 16, 10, 5.0, "#172030", "#070a10", axis="Z", z_center=1.6)
    # brick wall with a slight perspective tilt
    wall_root = G(bgm, name + "_wall", (0.0, 2.2, 0.0), 0.0)
    base = fm(bgm, "#57565b", "form")
    rng = random.Random(71)
    cols = ["#77767d", "#6d6c74", "#63626b", "#7e7d83", "#595861", "#85848a"]
    bw, bh = 1.16, 0.47
    for row in range(-1, 12):
        off = 0.58 if row % 2 else 0.0
        for cix in range(-5, 6):
            x = cix * bw + off + rng.uniform(-0.02, 0.02)
            z = row * bh + 0.08
            col = fm(bgm, cols[(cix + row * 3) % len(cols)], "form")
            bgm.box(name + "_brick", (x, 2.2 + rng.uniform(-0.02, 0.02), z), (bw - 0.055, 0.22, bh - 0.055),
                    col, wall_root, bevel=0.055)
    # ghost silhouette of the machine occupying the same place (translucent, offset like a dissolve)
    mach = build_time_machine(bgm, name + "_ghost_machine", loc=(-0.25, 1.55, -0.38), S=3.6)
    gm = alpha_mat(bgm, name + "_ghostmat", "#12151c", 0.72)
    for o in [mach["root"]] + list(mach["root"].children_recursive):
        if o.type == "MESH":
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(gm)
            o["ep04_noink"] = 1
    # second fainter ghost offset right (dissolve pair)
    mach2 = build_time_machine(bgm, name + "_ghost_machine2", loc=(0.55, 1.60, -0.38), S=3.4)
    gm2 = alpha_mat(bgm, name + "_ghostmat2", "#8f9bb0", 0.24)
    for o in [mach2["root"]] + list(mach2["root"].children_recursive):
        if o.type == "MESH":
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(gm2)
            o["ep04_noink"] = 1
    # cold floor
    bgm.box(name + "_floor", (0, 1.0, -0.62), (16, 6, 0.25), fm(bgm, "#1a2230", "form"), root)
    return {"root": root, "machine": mach, "ghost": mach2}
