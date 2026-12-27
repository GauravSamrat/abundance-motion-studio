"""Modular accessories: flat cap, round spectacles, watch chain, pin and cane."""
from __future__ import annotations

import math

from geom_utils import Part, ellipsoid, lerp, torus, tube_loft
from model_body import ARM_V, arm_centerline, torso_at_z, torso_front_y, torso_ring_specs
from model_clothes import COAT_HEM, _coat_specs
from model_head import to_world


def make_flat_cap(info):
    hs, cz = info["hs"], info["cz"]
    crown_c = (0.0, -0.006 * hs, cz + 0.102 * hs)
    v, f = ellipsoid(crown_c, (0.110 * hs, 0.124 * hs, 0.047 * hs), 24, 11, (0.10, 0.0, 0.0))
    fm = ["hat"] * len(f)
    # Thick rim band gives the cap its flat-cap silhouette.
    rv, rf = ellipsoid((0.0, -0.005 * hs, cz + 0.083 * hs), (0.115 * hs, 0.129 * hs, 0.014 * hs), 24, 7, (0.10, 0.0, 0.0))
    off = len(v)
    v = list(v) + list(rv)
    f = list(f) + [tuple(i + off for i in fc) for fc in rf]
    fm += ["lapel"] * len(rf)
    # Visor / peak.
    vv, vf = ellipsoid((0.0, -0.100 * hs, cz + 0.071 * hs), (0.076 * hs, 0.052 * hs, 0.008 * hs), 20, 7, (0.22, 0.0, 0.0))
    off = len(v)
    v = v + list(vv)
    f = f + [tuple(i + off for i in fc) for fc in vf]
    fm += ["sole"] * len(vf)
    # Top button.
    bv, bf = ellipsoid((0.0, -0.008 * hs, cz + 0.148 * hs), (0.012 * hs, 0.012 * hs, 0.006 * hs), 10, 5)
    off = len(v)
    v = v + list(bv)
    f = f + [tuple(i + off for i in fc) for fc in bf]
    fm += ["hat"] * len(bf)
    return Part("FlatCap", to_world(info, v), f, "hat", face_materials=fm, ink=True)


def make_spectacles(info):
    hs = info["hs"]
    hs_z = info["hs"]
    ex, ez = info["eye_x"], info["eye_z"]
    hw = info["eye_half_w"]
    R = (hw + 0.0075)
    verts, faces = [], []

    def add(v, f, off):
        verts.extend(v)
        faces.extend(tuple(i + off for i in fc) for fc in f)

    rim_y = {}
    for side in (-1, 1):
        cx = side * ex
        zc = ez + 0.001
        yc = info["prof"]["surface_y"](cx, zc) - 0.0125
        rim_y[side] = yc
        v, f = torus((cx, yc, zc), R, 0.0024, 28, 6, "y")
        add(v, f, len(verts))
        # Temple arm from the outer rim back towards the ear.
        outer_x = cx + side * (R + 0.001)
        pts = [
            (outer_x, yc + 0.001, zc + 0.002),
            (outer_x + side * 0.004, yc + 0.030, zc + 0.004),
            (outer_x + side * 0.008, yc + 0.070, zc + 0.011),
            (outer_x + side * 0.006, yc + 0.096, zc + 0.010),
        ]
        v, f = tube_loft(pts, [0.0019] * 4, [0.0022] * 4, 6)
        add(v, f, len(verts))
    # Bridge arc between the two inner rims, lifted slightly over the nose.
    yb = (rim_y[-1] + rim_y[1]) * 0.5 - 0.0025
    inner = ex - R * 0.94
    bpts = []
    for i in range(7):
        u = -1.0 + 2.0 * i / 6.0
        bpts.append((u * inner, yb - 0.003 * (1.0 - u * u), ez + 0.006 + 0.006 * (1.0 - u * u)))
    v, f = tube_loft(bpts, 0.0022, 0.0022, 6)
    add(v, f, len(verts))
    return Part("Spectacles", to_world(info, verts), faces, "gold", ink=True)


def make_pocket_watch(m, style, info):
    s, wf = m["s"], m["width_f"]
    specs, ex, ey = _coat_specs(m, style)
    torso_bottom, torso_top = specs[2]["z"], specs[-1]["z"]
    v_bottom = lerp(torso_bottom, torso_top, 0.60)
    z_start = v_bottom - 0.036 * s
    z_end = lerp(torso_bottom, torso_top, 0.23)
    pts, rad = [], []
    for i in range(13):
        t = i / 12.0
        x = lerp(0.012 * wf, 0.090 * wf, t)
        z = lerp(z_start, z_end, t) - 0.026 * s * math.sin(math.pi * t)
        y = torso_front_y(m, x, z, ex, ey) - 0.019
        pts.append((x, y, z))
        rad.append(0.0026 * s)
    verts, faces = tube_loft(pts, rad, rad, 6)
    fm = ["gold"] * len(faces)
    end = pts[-1]
    fv, ff = ellipsoid((end[0] + 0.004 * s, end[1] - 0.002, end[2] - 0.012 * s),
                       (0.010 * s, 0.006 * s, 0.014 * s), 12, 6)
    off = len(verts)
    verts = list(verts) + list(fv)
    faces = list(faces) + [tuple(i + off for i in fc) for fc in ff]
    fm += ["gold"] * len(ff)
    return Part("PocketWatch", verts, faces, "gold", face_materials=fm, ink=True)


def make_cravat_pin(m, info, style):
    from model_clothes import CRAVAT_STYLE
    s = m["s"]
    nrx = 0.052 * m["neck_f"] * (m["width_f"] ** 0.25)
    nry = 0.050 * m["neck_f"]
    yc = 0.006 * s
    z_top = m["torso_top_z"]
    kind = CRAVAT_STYLE[style]
    z = z_top + 0.010 * s + (0.002 * s if kind == "bow" else 0.0)
    if kind == "scarf":
        z = z_top + 0.020 * s
        y = yc - (nry + 0.038 * s)
    else:
        y = yc - (nry + 0.035 * s)
    v, f = ellipsoid((0.0, y - 0.007 * s, z), (0.0068 * s, 0.0045 * s, 0.0068 * s), 10, 5)
    return Part("CravatPin", v, f, "gold", ink=True)


def make_cane(m):
    s = m["s"]
    arm = arm_centerline(m, 1)
    wx, wy, wz = arm["wrist"]
    top = (wx + 0.024 * s, wy - 0.030 * s, wz - 0.052 * s)
    mid = (top[0] + 0.012 * s, top[1] - 0.022 * s, lerp(top[2], 0.014 * s, 0.5))
    bot = (top[0] + 0.020 * s, top[1] - 0.055 * s, 0.012 * s)
    pts = [top, (lerp(top[0], mid[0], 0.5), lerp(top[1], mid[1], 0.5), lerp(top[2], mid[2], 0.5)), mid,
           (lerp(mid[0], bot[0], 0.5), lerp(mid[1], bot[1], 0.5), lerp(mid[2], bot[2], 0.5)), bot]
    rad = [0.0080 * s, 0.0085 * s, 0.0090 * s, 0.0095 * s, 0.0100 * s]
    v, f = tube_loft(pts, rad, rad, 10)
    fm = ["cane"] * len(f)
    verts, faces = list(v), list(f)
    # Brass knob and ferrule.
    kv, kf = ellipsoid((top[0], top[1], top[2] + 0.006 * s), (0.019 * s, 0.018 * s, 0.016 * s), 14, 7)
    off = len(verts)
    verts += list(kv)
    faces += [tuple(i + off for i in fc) for fc in kf]
    fm += ["accent"] * len(kf)
    fv, ff = ellipsoid((bot[0], bot[1], bot[2] + 0.005 * s), (0.0115 * s, 0.0115 * s, 0.010 * s), 10, 5)
    off = len(verts)
    verts += list(fv)
    faces += [tuple(i + off for i in fc) for fc in ff]
    fm += ["accent"] * len(ff)
    return Part("Cane", verts, faces, "cane", face_materials=fm, ink=True)


def make_accessories(preset, info):
    m = info["m"]
    style = preset["appearance"]["clothing"]
    parts = {}
    for acc in preset["appearance"]["accessories"]:
        if acc == "flat_cap":
            parts["FlatCap"] = make_flat_cap(info)
        elif acc == "round_spectacles":
            parts["Spectacles"] = make_spectacles(info)
        elif acc == "pocket_watch":
            parts["PocketWatch"] = make_pocket_watch(m, style, info)
        elif acc == "cravat_pin":
            parts["CravatPin"] = make_cravat_pin(m, info, style)
        elif acc == "cane":
            parts["Cane"] = make_cane(m)
    return parts
