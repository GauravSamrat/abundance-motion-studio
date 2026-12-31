"""Episode 04 drawing-room add-ons (in-memory overlay on the read-only room):
left-curtain control, doorway + dark passage, dinner table with settings,
side table, mantel clock."""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

from ep04_props import (make_bottle_obj, make_candle_obj, make_fork_obj, make_glass_obj, make_knife_obj,
                        make_plate_obj, make_spoon_obj, add_food_to_plate)
from ep04_util import (G, alpha_mat, fm, gradient_mat, hhmm_angles, km, make_clock, mark_bg, register_palette)


def remove_left_curtain(bgm):
    """Delete (in memory) the left-hand curtain / pelmet / tie-back objects."""
    root = bpy.data.objects.get("curtains")
    if root is None:
        return 0
    n = 0
    for ch in list(root.children):
        bb = [ch.matrix_world @ Vector(c) for c in ch.bound_box]
        cx = sum(v.x for v in bb) / 8.0
        if cx < 0.0:
            bpy.data.objects.remove(ch, do_unlink=True)
            n += 1
    return n


def build_doorway(bgm, name, xc, width, height, hinge="left", open_deg=78.0,
                  corridor="cold", frame_key="wood_light", door_key="wood", y_wall=3.885):
    """Open doorway + door leaf + corridor glow + floor light spill.
    The back wall stays untouched in time_machine_ch1; this is an overlay in front of it."""
    register_palette(bgm)
    frame = km(bgm, frame_key, "form")
    door_m = km(bgm, door_key, "form")
    door_hi = km(bgm, frame_key, "form")
    brass = km(bgm, "brass", "form")
    root = G(bgm, name, (0.0, 0.0, 0.0))

    # corridor gradient (dark depth with a cold / teal glow low in the opening)
    if corridor == "cold":
        bot, top, mid = "#223c5c", "#0d1522", "#3d6f9e"
    elif corridor == "teal":
        bot, top, mid = "#16303a", "#080d14", "#2f6c78"
    else:  # dark passage
        bot, top, mid = "#070b12", "#05070c", "#141c2c"
    gmat = gradient_mat(f"grad_{name}_corridor", bot, top, axis="Z", mid_hex=mid, mid_pos=0.42)
    recess = bgm.box(name + "_recess", (xc, y_wall, height / 2.0), (width, 0.012, height), gmat, root)
    mark_bg(recess)
    # inner side reveals (thin boxes) to fake depth
    rev_m = km(bgm, "passage_dark", "glow")
    for sx in (-1, 1):
        bgm.box(name + "_reveal", (xc + sx * (width / 2.0 - 0.012), y_wall - 0.035, height / 2.0),
                (0.024, 0.07, height), rev_m, root)

    # architrave frame
    fw, fd = 0.085, 0.10
    for sx in (-1, 1):
        bgm.box(name + "_jamb", (xc + sx * (width / 2.0 + fw / 2.0 - 0.01), y_wall - fd / 2.0 + 0.02,
                                 height / 2.0), (fw, fd, height + 0.10), frame, root, bevel=0.012)
    bgm.box(name + "_lintel", (xc, y_wall - fd / 2.0 + 0.02, height + 0.055), (width + 2 * fw, fd + 0.02, 0.11),
            frame, root, bevel=0.014)
    bgm.box(name + "_cornice", (xc, y_wall - fd - 0.015, height + 0.125), (width + 2 * fw + 0.14, 0.16, 0.055),
            frame, root, bevel=0.014)
    # threshold
    bgm.box(name + "_sill", (xc, y_wall - 0.045, 0.022), (width + 0.04, 0.10, 0.028), door_hi, root)

    # door leaf: hinged at the left or right jamb, swung into the room
    lw = width - 0.035
    hinge_x = xc - width / 2.0 if hinge == "left" else xc + width / 2.0
    sgn = 1.0 if hinge == "left" else -1.0
    leaf = G(bgm, name + "_leaf", (hinge_x, y_wall - 0.045, 0.0), 0.0)
    leaf.parent = root
    sign_open = -1.0 if hinge == "left" else 1.0
    leaf.rotation_euler = (0.0, 0.0, math.radians(sign_open * open_deg))
    lh = height - 0.03
    bgm.box(name + "_door", (sgn * lw / 2.0, 0.0, lh / 2.0 + 0.012), (lw, 0.045, lh), door_m, leaf, bevel=0.010)
    # door panels (both faces)
    for face, yy in (("front", -0.026), ("back", 0.026)):
        for pz, ph in ((lh * 0.72, lh * 0.36), (lh * 0.27, lh * 0.30)):
            bgm.box(name + "_panel", (sgn * lw / 2.0, yy, pz), (lw * 0.68, 0.012, ph), door_hi, leaf, bevel=0.010)
            bgm.box(name + "_panel_in", (sgn * lw / 2.0, yy + (0.008 if yy < 0 else -0.008), pz),
                    (lw * 0.52, 0.010, ph * 0.72), door_m, leaf, bevel=0.008)
    # brass knob + escutcheon
    knob = bgm.lathe(name + "_knob", [(0.002, 0.0), (0.030, 0.002), (0.034, 0.014), (0.022, 0.030),
                                      (0.010, 0.034), (0.002, 0.036)], (0, 0, 0), brass, leaf, segments=12)
    knob.location = (sgn * (lw - 0.075), -0.035, 1.00)
    knob.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    knob2 = bgm.lathe(name + "_knob2", [(0.002, 0.0), (0.030, 0.002), (0.034, 0.014), (0.022, 0.030),
                                        (0.010, 0.034), (0.002, 0.036)], (0, 0, 0), brass, leaf, segments=12)
    knob2.location = (sgn * (lw - 0.075), 0.035, 1.00)
    knob2.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    bgm.box(name + "_escutcheon", (sgn * (lw - 0.075), -0.026, 0.93), (0.045, 0.012, 0.11), brass, leaf, bevel=0.008)

    # cold / dim light spill on the floor just inside the room (trapezoid plane)
    if corridor == "cold":
        spill_col, alpha = "#6f9ccf", 0.34
    elif corridor == "teal":
        spill_col, alpha = "#4f95a0", 0.28
    else:
        spill_col, alpha = "#161c28", 0.42
    sp_mat = alpha_mat(bgm, f"{name}_spill", spill_col, alpha)
    x0, x1 = xc - width * 0.48, xc + width * 0.48
    xb0, xb1 = xc - width * 1.45, xc + width * 1.45
    y0, y1 = y_wall - 0.05, y_wall - 2.05
    z = 0.034
    verts = [(x0, y0, z), (x1, y0, z), (xb1, y1, z), (xb0, y1, z)]
    o = bgm.make(name + "_spill", verts, [(0, 1, 2, 3)], sp_mat, root)
    mark_bg(o)
    # tall soft glow card standing in the opening for a little bloom
    gcard = bgm.box(name + "_glow", (xc, y_wall - 0.020, height * 0.46), (width * 0.72, 0.004, height * 0.72),
                    alpha_mat(bgm, f"{name}_glowmat", spill_col, 0.20), root)
    mark_bg(gcard)
    return root


def build_dinner_table(bgm, name="dinner_table", center=(0.0, 0.20, 0.0), length=3.5, depth=0.95,
                       height=0.765, clutter=True):
    """Long dinner table with cloth, red runner, plates, cutlery, glasses, candles, fruit bowl."""
    register_palette(bgm)
    root = G(bgm, name, center)
    wood = km(bgm, "wood_light", "form")
    wood_d = km(bgm, "wood", "form")
    cream = km(bgm, "cloth_cream", "form")
    cream_sh = km(bgm, "cloth_shadow", "form")
    red = km(bgm, "runner_red", "form")
    gold = km(bgm, "brass", "form")

    # legs + apron + top
    for lx in (-(length / 2 - 0.22), (length / 2 - 0.22)):
        for ly in (-(depth / 2 - 0.14), (depth / 2 - 0.14)):
            bgm.lathe(name + "_leg", [(0.020, 0.0), (0.042, 0.02), (0.050, 0.12), (0.036, 0.30),
                                      (0.050, 0.50), (0.040, height - 0.06), (0.020, height - 0.05)],
                      (lx, ly, 0.0), wood, root, segments=10)
    bgm.box(name + "_apron", (0, 0, height - 0.075), (length - 0.12, depth - 0.12, 0.09), wood_d, root, bevel=0.01)
    bgm.box(name + "_top", (0, 0, height - 0.02), (length, depth, 0.04), wood, root, bevel=0.012)

    # tablecloth + front/side drapes
    top_z = height
    bgm.box(name + "_cloth", (0, 0, top_z + 0.005), (length + 0.07, depth + 0.07, 0.012), cream, root, bevel=0.008)
    bgm.box(name + "_drape_f", (0, -depth / 2.0 - 0.038, top_z - 0.075), (length + 0.07, 0.014, 0.15), cream_sh,
            root, bevel=0.006)
    for sx in (-1, 1):
        bgm.box(name + "_drape_s", (sx * (length / 2.0 + 0.038), 0, top_z - 0.075), (0.014, depth + 0.07, 0.15),
                cream_sh, root, bevel=0.006)
    # red runner + gold edging
    bgm.box(name + "_runner", (0, 0, top_z + 0.013), (length + 0.03, 0.42, 0.008), red, root, bevel=0.004)
    bgm.box(name + "_runner_drape", (0, -depth / 2.0 - 0.047, top_z - 0.065), (length + 0.03, 0.010, 0.13), red, root)
    for sy in (-0.195, 0.195):
        bgm.box(name + "_runner_edge", (0, sy, top_z + 0.0185), (length + 0.03, 0.018, 0.004), gold, root)

    if not clutter:
        return {"root": root, "top_z": top_z, "length": length, "depth": depth}

    zt = top_z + 0.022
    plate = make_plate_obj(bgm, name + "_plate_geo", r=0.118)
    fork = make_fork_obj(bgm, name + "_fork_geo")
    knife = make_knife_obj(bgm, name + "_knife_geo")
    spoon = make_spoon_obj(bgm, name + "_spoon_geo")
    glass = make_glass_obj(bgm, name + "_glass_geo", fill=0.72)
    napkin_m = km(bgm, "cloth_shadow", "form")

    def setting(sx, sy, small=False, glass_on=True):
        # plate
        p = bpy.data.objects.new(name + "_plate", plate.data)
        p.location = (sx, sy, zt)
        root.users_collection[0].objects.link(p) if False else bpy.context.scene.collection.objects.link(p)
        p.parent = root
        # fork (left) / knife (right) / spoon (dessert)
        f = bpy.data.objects.new(name + "_fork", fork.data)
        f.parent = root
        f.location = (sx - 0.155, sy + 0.085, zt + 0.010)
        f.rotation_euler = (math.radians(90.0), 0.0, math.radians(-4.0))
        bpy.context.scene.collection.objects.link(f)
        k = bpy.data.objects.new(name + "_knife", knife.data)
        k.parent = root
        k.location = (sx + 0.155, sy + 0.095, zt + 0.010)
        k.rotation_euler = (math.radians(90.0), 0.0, math.radians(4.0))
        bpy.context.scene.collection.objects.link(k)
        if not small:
            s = bpy.data.objects.new(name + "_spoon", spoon.data)
            s.parent = root
            s.location = (sx + 0.115, sy - 0.135, zt + 0.010)
            s.rotation_euler = (math.radians(90.0), 0.0, math.radians(65.0))
            s.scale = (0.82, 0.82, 0.82)
            bpy.context.scene.collection.objects.link(s)
        # napkin
        bgm.box(name + "_napkin", (sx - 0.155, sy + 0.015, zt + 0.006), (0.07, 0.095, 0.012), napkin_m, root,
                bevel=0.005)
        if glass_on:
            g = bpy.data.objects.new(name + "_glass", glass.data)
            g.parent = root
            g.location = (sx + 0.215, sy - 0.095, zt)
            g.scale = (0.86, 0.86, 0.86)
            bpy.context.scene.collection.objects.link(g)

    near_y, far_y = -0.245, 0.265
    for i, sx in enumerate((-1.38, -0.72, -0.06, 0.60, 1.26)):
        setting(sx, near_y, glass_on=(i % 2 == 0))
    for i, sx in enumerate((-1.10, -0.38, 0.34, 1.08)):
        setting(sx, far_y, small=True, glass_on=(i % 2 == 1))

    # centrepiece fruit bowl
    bowl = bgm.lathe(name + "_bowl", [(0.002, 0.0), (0.085, 0.0), (0.090, 0.012), (0.145, 0.055),
                                      (0.150, 0.072), (0.138, 0.072), (0.080, 0.028), (0.002, 0.026)],
                     (0.0, 0.02, zt), km(bgm, "brass_dark", "form"), root, segments=22)
    fruit_cols = ["#d98a3a", "#b64a3c", "#8fae4e", "#d9a44c", "#c9643a", "#9fbf58"]
    for i, (fx, fy, fz, fr, hexv) in enumerate([(-0.06, 0.02, 0.09, 0.045, 0), (0.01, 0.06, 0.10, 0.048, 1),
                                                (0.065, 0.015, 0.085, 0.043, 2), (-0.015, -0.04, 0.088, 0.045, 3),
                                                (0.04, -0.045, 0.075, 0.038, 4), (-0.04, 0.075, 0.07, 0.036, 5)]):
        from ep04_util import sphere
        sphere(bgm, name + "_fruit", (fx, 0.02 + fy, zt + fz), fr, fm(bgm, fruit_cols[hexv], "form"), root,
               seg=10, rings=6)

    # candlesticks (two) + pair of bottles
    for cx, cy, ch, hh in ((-0.92, 0.06, 0.24, 0.20), (0.92, 0.06, 0.24, 0.20)):
        c = make_candle_obj(bgm, name + "_candle_geo", height=ch, holder=True, flame=True)
        c2 = bpy.data.objects.new(name + "_candle", c.data)
        c2.parent = root
        c2.location = (cx, cy, zt)
        bpy.context.scene.collection.objects.link(c2)
        bpy.data.objects.remove(c, do_unlink=True)
    b = make_bottle_obj(bgm, name + "_bottle_geo", h=0.30)
    for bx, by, sc in ((-0.45, 0.03, 1.0), (0.50, -0.02, 0.96)):
        bb = bpy.data.objects.new(name + "_bottle", b.data)
        bb.parent = root
        bb.location = (bx, by, zt)
        bb.scale = (sc, sc, sc)
        bpy.context.scene.collection.objects.link(bb)
    bpy.data.objects.remove(b, do_unlink=True)
    # remove builder template objects (unlinked helpers)
    for tmpl in (plate, fork, knife, spoon, glass):
        bpy.data.objects.remove(tmpl, do_unlink=True)
    return {"root": root, "top_z": top_z, "length": length, "depth": depth, "zt": zt, "near_y": near_y}


def build_side_table_ext(bgm, name, loc, top_z=0.655, radius=0.27, setting="plain"):
    """Small round pedestal table; optional plate/fork/glass setting."""
    register_palette(bgm)
    root = G(bgm, name, loc)
    wood = km(bgm, "wood_light", "form")
    wood_d = km(bgm, "wood", "form")
    prof = [(0.002, 0.012), (radius * 0.72, 0.014), (radius * 0.66, 0.03), (0.075, 0.06), (0.045, 0.10),
            (0.04, 0.30), (0.062, 0.44), (0.045, 0.52), (0.06, 0.58), (radius * 0.55, 0.60),
            (radius, 0.625), (radius, top_z - 0.008), (radius - 0.012, top_z), (0.002, top_z)]
    bgm.lathe(name + "_pedestal", prof, (0, 0, 0), wood, root, segments=26)
    bgm.lathe(name + "_apron", [(radius * 0.80, top_z - 0.045), (radius - 0.004, top_z - 0.036),
                                (radius - 0.004, top_z - 0.016), (radius * 0.78, top_z - 0.02)],
              (0, 0, 0), wood_d, root, segments=26)
    zt = top_z + 0.004
    if setting in ("plate_fork", "plate_fork_glass"):
        plate = make_plate_obj(bgm, name + "_plate_geo", r=0.125)
        plate.location = (0.0, 0.0, zt)
        plate.parent = root
        fork = make_fork_obj(bgm, name + "_fork_geo")
        fork.parent = root
        fork.location = (-0.175, 0.055, zt + 0.010)
        fork.rotation_euler = (math.radians(90.0), 0.0, math.radians(-12.0))
        if setting == "plate_fork_glass":
            glass = make_glass_obj(bgm, name + "_glass_geo", fill=0.6)
            glass.parent = root
            glass.location = (0.16, -0.08, zt)
    return {"root": root, "top_z": zt}


def build_mantel_clock(bgm, hour=7, minute=30, radius=0.145):
    register_palette(bgm)
    root = G(bgm, "mantel_clock_root", (0.0, 3.42, 1.605))
    # little stepped plinth on the mantel shelf
    wood_d = km(bgm, "wood", "form")
    wood_l = km(bgm, "wood_light", "form")
    bgm.box("mantel_clock_base", (0.0, 0.0, 0.025), (0.40, 0.15, 0.05), wood_d, root, bevel=0.012)
    bgm.box("mantel_clock_base2", (0.0, -0.005, 0.062), (0.34, 0.12, 0.028), wood_l, root, bevel=0.010)
    hd, md = hhmm_angles(hour, minute)
    make_clock(bgm, "mantel_clock", radius, hd, md, parent=root, loc=(0.0, -0.02, 0.075 + radius + 0.012),
               bezel_mat=wood_l, face_mat=km(bgm, "dial_face", "glow"), tick_mat=km(bgm, "passage_dark", "glow"),
               hand_mat=km(bgm, "passage_dark", "glow"), bezel_w=0.15)
    # two small brass finials on the base corners
    for sx in (-0.17, 0.17):
        from ep04_util import sphere
        sphere(bgm, "mantel_finial", (sx, 0.0, 0.095), 0.022, km(bgm, "brass", "form"), root, seg=10, rings=5)
    return root
