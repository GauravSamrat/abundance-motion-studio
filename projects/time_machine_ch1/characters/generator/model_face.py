"""Modular ears, mouth and age lines built on the shaped head profile."""
from __future__ import annotations

import math

from geom_utils import (
    Part, clamp, ellipsoid, gauss, lerp, ribbon_along, tube_loft,
)
from model_head import head_profile, to_world


def make_ear(info, side):
    hs = info["hs"]
    p = info["prof"]
    z = info["ear_z"]
    ring = p["ring_at_t"](p["t_at_z"](z))
    size_k = info["ear_size"] / 0.028
    xc = side * (ring["rx"] * 0.95 + 0.0030)
    yc = ring["cy"] + 0.006
    rot = (0.10, side * 0.20, side * 0.05)
    v, f = ellipsoid((xc + side * 0.003, yc, z), (0.0072, 0.0165 * size_k, info["ear_size"]), 14, 7, rot)
    fm = ["skin"] * len(f)
    vi, fi = ellipsoid(
        (xc + side * 0.0082, yc - 0.0025, z - 0.0015),
        (0.0034, 0.0102 * size_k, 0.0180 * size_k), 12, 6, rot,
    )
    verts = list(v) + list(vi)
    off = len(v)
    faces = list(f) + [tuple(i + off for i in fc) for fc in fi]
    fm += ["ear_inner"] * len(fi)
    return Part("Ear_L" if side < 0 else "Ear_R", to_world(info, verts), faces, "skin",
                face_materials=fm, ink=True)


def make_mouth(info):
    face = info["face"]
    hs = info["hs"]
    mw = info["mouth_half_w"]
    zm = info["mouth_z"]
    lf = 0.60 + 0.80 * face["lip_fullness"]
    ls = face["lip_shape"]
    upper_t = 0.0046 * lf * (1.10 - 0.30 * ls)
    lower_t = 0.0062 * lf * (0.90 + 0.25 * ls)
    bow = 1.0 - ls
    cols = [-1.0 + 2.0 * i / 12.0 for i in range(13)]

    def z_line(u):
        return zm - 0.0012 * (u * u)

    def z_top(u, zl):
        base = (max(0.0, 1.0 - abs(u) ** 1.5) ** 0.80)
        bump = bow * (0.0017 * gauss(abs(u), 0.36, 0.20) - 0.0008 * gauss(u, 0.0, 0.14)) * (1.0 - u * u)
        return zl + upper_t * base + bump

    def z_bot(u, zl):
        return zl - lower_t * (max(0.0, 1.0 - abs(u) ** 1.6) ** 0.85)

    verts, faces, fm = [], [], []
    grid = []
    for u in cols:
        x = u * mw
        zl = z_line(u)
        zt, zb = z_top(u, zl), z_bot(u, zl)
        yt = info["prof"]["surface_y"](x, zt) - 0.0024
        yl = info["prof"]["surface_y"](x, zl) - 0.0042
        yb = info["prof"]["surface_y"](x, zb) - 0.0026
        grid.append((len(verts), len(verts) + 1, len(verts) + 2))
        verts.extend([(x, yt, zt), (x, yl, zl), (x, yb, zb)])
    for i in range(len(cols) - 1):
        t0, l0, b0 = grid[i]
        t1, l1, b1 = grid[i + 1]
        faces.append((t0, t1, l1, l0))
        fm.append("lip")
        faces.append((l0, l1, b1, b0))
        fm.append("lip")

    # Dark mouth line as a slim ribbon over the lip seam.
    pts, widths = [], []
    for i, u in enumerate(cols):
        x = u * mw
        zl = z_line(u)
        y = info["prof"]["surface_y"](x, zl) - 0.0048
        pts.append((x, y, zl))
        widths.append(0.0019 * (0.35 + 0.65 * math.sqrt(max(0.0, 1.0 - u * u))))
    lv, lfcs = ribbon_along(pts, widths)
    off = len(verts)
    verts.extend(lv)
    faces.extend(tuple(i + off for i in fc) for fc in lfcs)
    fm.extend(["mouth_line"] * len(lfcs))
    return Part("Mouth", to_world(info, verts), faces, "lip", face_materials=fm, ink=True)


def make_age_lines(info):
    face = info["face"]
    age = face.get("_age", 0.35)
    if age < 0.48:
        return None
    verts, faces = [], []
    surf = info["prof"]["surface_y"]
    # Forehead creases.
    n_lines = 2 if age < 0.72 else 3
    for k in range(n_lines):
        zc = info["eye_z"] + 0.043 + 0.0125 * k
        half = 0.034 - 0.004 * k + 0.005 * (age - 0.5)
        pts, widths = [], []
        for i in range(7):
            u = -1.0 + 2.0 * i / 6.0
            x = u * half
            z = zc + 0.0022 * (u * u)
            pts.append((x, surf(x, z) - 0.0012, z))
            widths.append(0.0016 * (0.55 + 0.45 * (1.0 - u * u)))
        v, f = ribbon_along(pts, widths)
        off = len(verts)
        verts.extend(v)
        faces.extend(tuple(i + off for i in fc) for fc in f)
    if age >= 0.58:
        # Nasolabial folds from nose wings toward mouth corners.
        nw = 0.0125 * (0.75 + 0.50 * face["nose_width"])
        for side in (-1, 1):
            p0 = (side * nw * 1.05, info["nose_base_z"] + 0.004)
            p1 = (side * (info["mouth_half_w"] + 0.010), info["mouth_z"] - 0.010)
            pts, widths = [], []
            for i in range(6):
                t = i / 5.0
                x = lerp(p0[0], p1[0], t) + side * 0.003 * math.sin(math.pi * t)
                z = lerp(p0[1], p1[1], t)
                pts.append((x, surf(x, z) - 0.0011, z))
                widths.append(0.0016 * (0.50 + 0.50 * math.sin(math.pi * (0.15 + 0.85 * t))))
            v, f = ribbon_along(pts, widths)
            off = len(verts)
            verts.extend(v)
            faces.extend(tuple(i + off for i in fc) for fc in f)
    if age >= 0.66:
        # Crow's feet at the outer eye corners.
        cx, cz = info["eye_x"] + info["eye_half_w"] + 0.003, info["eye_z"]
        for side in (-1, 1):
            for ang in (-0.35, 0.0, 0.35):
                pts, widths = [], []
                for i in range(4):
                    t = i / 3.0
                    x = side * (cx + 0.011 * t)
                    z = cz + 0.011 * t * math.sin(ang) * 1.6
                    pts.append((x, surf(x, z) - 0.0010, z))
                    widths.append(0.0012 * (1.0 - 0.5 * t))
                v, f = ribbon_along(pts, widths)
                off = len(verts)
                verts.extend(v)
                faces.extend(tuple(i + off for i in fc) for fc in f)
    if not verts:
        return None
    return Part("AgeLines", to_world(info, verts), faces, "skin_line", ink=False)
