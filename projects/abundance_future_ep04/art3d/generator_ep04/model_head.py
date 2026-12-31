"""Parametric head, nose, eyes and eyebrows.

The head is ONE continuous quad grid whose ring profile is shaped by face
shape and numeric face parameters.  Features are modular meshes placed by
sampling that same surface, so they follow every face shape automatically.
"""
from __future__ import annotations

import math

from geom_utils import (
    Part, clamp, ellipsoid, gauss, lerp, loft, ribbon_along, ring_xy, smoothstep, tube_loft,
)
from model_body import body_metrics

HEAD_ROWS = 28
HEAD_SEGS = 40


def _eval_ring(face, t):
    """Cross-section at normalised height t (-1 chin .. +1 crown), local metres."""
    shape = face["shape"]
    rx0, rz, ryf0, ryb0 = 0.092, 0.123, 0.100, 0.108
    if shape == "round":
        rz *= 0.95
        rx0 *= 1.06
        ryf0 *= 1.03
        ryb0 *= 1.02
    elif shape == "square":
        rx0 *= 1.01
    elif shape == "long":
        rz *= 1.085
        rx0 *= 0.92
        ryf0 *= 0.98
    e = math.sqrt(max(1e-6, 1.0 - t * t))
    W = 1.0
    F = 1.0
    B = 1.0
    p = 2.0
    dz = 0.0
    extra_x = 0.0
    cy = 0.0
    if shape == "round":
        W += 0.075 * gauss(t, -0.18, 0.42) + 0.055 * gauss(t, -0.55, 0.25)
        F += 0.045 * gauss(t, -0.15, 0.40)
        p += 0.25 * gauss(t, -0.50, 0.35)
    elif shape == "square":
        W += 0.080 * gauss(t, -0.42, 0.32) + 0.030 * gauss(t, 0.35, 0.30)
        F += 0.018 * gauss(t, 0.30, 0.35)
        p += 1.10 * gauss(t, -0.48, 0.34)
    elif shape == "long":
        W -= 0.035 * gauss(t, -0.35, 0.35)
        F -= 0.030 * gauss(t, -0.20, 0.35)
    elif shape == "heart":
        W += 0.085 * gauss(t, 0.38, 0.30) - 0.160 * gauss(t, -0.80, 0.26) - 0.035 * gauss(t, -0.48, 0.25)
        p -= 0.25 * gauss(t, -0.70, 0.30)
        F += 0.025 * gauss(t, -0.88, 0.20)
    elif shape == "oval":
        W += 0.015 * gauss(t, -0.10, 0.40)

    qfh = 2.0 * (face["forehead_height"] - 0.5)
    qfw = 2.0 * (face["forehead_width"] - 0.5)
    qjw = 2.0 * (face["jaw_width"] - 0.5)
    qjs = 2.0 * (face["jaw_shape"] - 0.5)
    qcs = 2.0 * (face["chin_size"] - 0.5)
    qch = 2.0 * (face["chin_shape"] - 0.5)
    qcp = 2.0 * (face["cheekbone_prominence"] - 0.5)
    age = face.get("_age", 0.35)

    dz += 0.024 * qfh * gauss(t, 0.75, 0.30)
    W += 0.20 * qfw * gauss(t, 0.48, 0.28)
    W += 0.26 * qjw * gauss(t, -0.58, 0.30)
    p += 0.95 * qjs * gauss(t, -0.55, 0.35)
    W += 0.10 * qjs * gauss(t, -0.74, 0.22)
    dz -= 0.016 * qcs * gauss(t, -0.85, 0.22)
    W += 0.14 * qcs * gauss(t, -0.90, 0.20)
    F += 0.08 * qcs * gauss(t, -0.86, 0.22)
    cy -= 0.014 * qcs * gauss(t, -0.84, 0.20)
    p += 1.00 * qch * gauss(t, -0.88, 0.22)
    W += 0.16 * qch * gauss(t, -0.90, 0.18)
    extra_x += 0.017 * qch * gauss(t, -0.95, 0.12)
    extra_x += 0.010 * qcs * gauss(t, -0.95, 0.13)
    extra_x += 0.010 * qjs * gauss(t, -0.88, 0.18)
    if qch < 0:
        F += 0.04 * (-qch) * gauss(t, -0.92, 0.16)
    W += 0.13 * qcp * gauss(t, 0.02, 0.17)
    F += 0.055 * qcp * gauss(t, 0.02, 0.17)
    W -= 0.045 * age * gauss(t, -0.25, 0.18)
    F -= 0.025 * age * gauss(t, -0.25, 0.18)
    W += 0.025 * age * gauss(t, -0.70, 0.20)
    dz -= 0.004 * age * gauss(t, -0.85, 0.25)

    rx = rx0 * e * max(0.35, W) + extra_x
    rx = max(0.0035, rx)
    ryf = max(0.0035, ryf0 * e * max(0.40, F))
    ryb = max(0.0035, ryb0 * e * max(0.45, B))
    p = clamp(p, 1.75, 3.8)
    z = rz * t + dz
    return {"t": t, "rx": rx, "ryf": ryf, "ryb": ryb, "cy": cy, "z": z, "p": p}


def _profile_from_samples(face, samples):
    ts = [s["t"] for s in samples]

    def lookup(t, key):
        t = clamp(t, ts[0], ts[-1])
        lo, hi = 0, len(ts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ts[mid] <= t:
                lo = mid
            else:
                hi = mid
        k = (t - ts[lo]) / (ts[hi] - ts[lo] or 1.0)
        return lerp(samples[lo][key], samples[hi][key], k)

    def ring_at_t(t):
        return {key: lookup(t, key) for key in ("t", "rx", "ryf", "ryb", "cy", "z", "p")}

    def z_at_t(t):
        return lookup(t, "z")

    def t_at_z(z):
        if z <= samples[0]["z"]:
            return samples[0]["t"]
        if z >= samples[-1]["z"]:
            return samples[-1]["t"]
        lo, hi = 0, len(samples) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if samples[mid]["z"] <= z:
                lo = mid
            else:
                hi = mid
        k = (z - samples[lo]["z"]) / (samples[hi]["z"] - samples[lo]["z"] or 1.0)
        return lerp(samples[lo]["t"], samples[hi]["t"], k)

    def surface_y(x, z):
        """Front (-Y) face surface in local head metres."""
        r = ring_at_t(t_at_z(z))
        q = abs(x) / max(r["rx"], 1e-5)
        if q >= 1.0:
            return r["cy"]
        return r["cy"] - r["ryf"] * ((1.0 - q ** r["p"]) ** (1.0 / r["p"]))

    return {"ring_at_t": ring_at_t, "z_at_t": z_at_t, "t_at_z": t_at_z, "surface_y": surface_y}


def head_profile(preset):
    """Return the shaped head profile plus all derived feature landmarks."""
    m = body_metrics(preset)
    face = dict(preset["face"])
    face["_age"] = preset["appearance"]["age"]
    ts = [-math.cos(math.pi * (k + 0.5) / HEAD_ROWS) for k in range(HEAD_ROWS)]
    samples = [_eval_ring(face, t) for t in ts]
    prof = _profile_from_samples(face, samples)
    hs = m["s"]
    rz = 0.123
    if face["shape"] == "round":
        rz *= 0.95
    elif face["shape"] == "long":
        rz *= 1.085
    t_eye = 0.085 + 0.075 * (0.5 - face["forehead_height"])
    eye_z = prof["z_at_t"](t_eye) + 0.012 * 2.0 * (face["eye_position"] - 0.5)
    eye_size_f = 0.84 + 0.32 * face["eye_size"]
    eye_half_w = 0.020 * eye_size_f
    eye_shape = face["eye_shape"]
    eye_half_h = 0.0105 * eye_size_f * (1.05 - 0.5 * eye_shape)
    eye_x = 0.038 * (0.82 + 0.36 * face["eye_spacing"])
    nose_top_z = eye_z + 0.018
    nose_base_z = eye_z - 0.045 - 0.015 * 2.0 * (face["nose_length"] - 0.5)
    mouth_z = nose_base_z - 0.024
    mouth_half_w = 0.0275 * (0.78 + 0.44 * face["mouth_width"])
    ear_z = eye_z - 0.004 + 0.016 * 2.0 * (face["ear_position"] - 0.5)
    ear_size = 0.028 * (0.72 + 0.56 * face["ear_size"])
    info = {
        "m": m, "hs": hs, "cz": m["head_center_z"], "face": face,
        "prof": prof, "samples": samples, "rz": rz,
        "eye_z": eye_z, "eye_x": eye_x, "eye_half_w": eye_half_w, "eye_half_h": eye_half_h,
        "eye_size_f": eye_size_f, "eye_shape": eye_shape,
        "nose_top_z": nose_top_z, "nose_base_z": nose_base_z, "mouth_z": mouth_z,
        "mouth_half_w": mouth_half_w, "ear_z": ear_z, "ear_size": ear_size,
        "hairline_lift": 0.20 * (0.5 - face["forehead_height"]),
    }
    return info


def make_head(info):
    """The master Head mesh: 28 rings x 40 segments, closed with two poles."""
    hs, cz = info["hs"], info["cz"]
    rings = []
    for s in info["samples"]:
        rings.append([
            v for v in ring_xy(0.0, s["cy"], cz + s["z"] * hs, s["rx"] * hs, s["ryf"] * hs, s["ryb"] * hs, HEAD_SEGS, s["p"])
        ])
    # Custom caps that sit exactly on the top/bottom pole, not at ring centroid.
    n = HEAD_SEGS
    verts = [v for ring in rings for v in ring]
    faces = []
    for r in range(len(rings) - 1):
        a, b = r * n, (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    bottom = info["samples"][0]
    top = info["samples"][-1]
    bi = len(verts)
    verts.append((0.0, bottom["cy"] * hs, cz + (bottom["z"] - 0.008) * hs))
    ti = len(verts)
    verts.append((0.0, top["cy"] * hs, cz + (top["z"] + 0.008) * hs))
    for i in range(n):
        j = (i + 1) % n
        faces.append((bi, j, i))
        base = (len(rings) - 1) * n
        faces.append((ti, base + i, base + j))
    return Part("Head", verts, faces, "skin")


def to_world(info, verts):
    hs, cz = info["hs"], info["cz"]
    return [(x * hs, y * hs, cz + z * hs) for x, y, z in verts]


def _surface(info, x, z):
    return info["prof"]["surface_y"](x, z)


def make_nose(info):
    face, hs = info["face"], info["hs"]
    top, base = info["nose_top_z"], info["nose_base_z"]
    nb, nt, nw = face["nose_bridge"], face["nose_tip"], face["nose_width"]
    tip_bulb = 2.0 * (nt - 0.5)
    base_w = 0.0135 * (0.75 + 0.50 * nw)
    bridge_w = 0.0088 * (0.80 + 0.40 * nb)
    proj_bridge = 0.008 + 0.011 * nb
    proj_tip = 0.016 + 0.015 * nb + 0.006 * nt
    stops = (0.0, 0.18, 0.48, 0.78, 0.93, 1.0, 1.07)
    rx_s = (0.50 * bridge_w, 0.66 * bridge_w, 0.88 * bridge_w + 0.10 * base_w,
            1.14 * base_w, (1.30 + 0.14 * tip_bulb) * base_w,
            (1.16 + 0.10 * tip_bulb) * base_w, 0.80 * base_w)
    pr_s = (0.0006, 0.34 * proj_bridge, proj_bridge,
            proj_bridge + 0.62 * (proj_tip - proj_bridge), proj_tip,
            0.86 * proj_tip, 0.42 * proj_tip)
    length = top - base
    rings = []
    for t, rx, pr in zip(stops, rx_s, pr_s):
        z = top - t * length if t <= 1.0 else base - (t - 1.0) * length
        y_face = _surface(info, 0.0, z)
        cy = y_face - pr * 0.30
        ry = pr * 0.74 + 0.0012
        rings.append(ring_xy(0.0, cy, z, rx, ry, ry, 12, 2.25))
    v, f = loft(rings, True, True)
    return Part("Nose", to_world(info, v), f, "skin")


def make_nostrils(info):
    face = info["face"]
    nb, nt, nw = face["nose_bridge"], face["nose_tip"], face["nose_width"]
    base_w = 0.0135 * (0.75 + 0.50 * nw)
    proj_tip = 0.016 + 0.015 * nb + 0.006 * nt
    base = info["nose_base_z"]
    verts, faces = [], []
    for side in (-1, 1):
        x = side * 0.58 * base_w
        y = _surface(info, x, base + 0.001) - proj_tip * 0.52
        v, f = ellipsoid((x, y, base - 0.002), (0.0031, 0.0024, 0.0017), 10, 5)
        off = len(verts)
        verts.extend(v)
        faces.extend(tuple(i + off for i in fc) for fc in f)
    return Part("Nostrils", to_world(info, verts), faces, "nostril", ink=False)


def make_eye(info, side):
    hs = info["hs"]
    cx, czc = side * info["eye_x"], info["eye_z"]
    hw, hh, shape = info["eye_half_w"], info["eye_half_h"], info["eye_shape"]
    exp_top = 0.52 + 0.34 * shape
    exp_bot = 0.52 + 0.30 * shape
    bot_f = lerp(1.0, 0.72, clamp(shape * 2.0))
    cols = [-1.0, -0.82, -0.58, -0.28, 0.0, 0.28, 0.58, 0.82, 1.0]

    def edge(u):
        outer = 1.0 if u * side > 0 else -1.0
        tilt = 0.0018 * (abs(u) ** 2.0) * outer
        x = cx + u * hw
        top = (hh * ((1.0 - u * u) ** exp_top) + tilt) if abs(u) < 0.999 else 0.0
        bot = (-hh * bot_f * ((1.0 - u * u) ** exp_bot) + tilt) if abs(u) < 0.999 else 0.0
        return x, top, bot

    verts = []
    # Boundary order: top edge (left -> right), then bottom edge (right -> left).
    boundary_xz = []
    for u in cols:
        x, top, _ = edge(u)
        boundary_xz.append((x, czc + top))
    for u in reversed(cols[1:-1]):
        x, _, bot = edge(u)
        boundary_xz.append((x, czc + bot))
    for x, z in boundary_xz:
        verts.append((x, _surface(info, x, z) - 0.0028, z))
    center_y = _surface(info, cx, czc) - 0.0060
    verts.append((cx, center_y, czc))
    ci = len(verts) - 1
    faces = []
    nb = len(boundary_xz)
    for i in range(nb):
        j = (i + 1) % nb
        faces.append((ci, i, j))
        faces.append((ci, j, i))
    # Keep only one consistent half; bmesh recalculates normals later.
    faces = faces[0::2]
    face_mats = ["eye_white"] * len(faces)

    ix = cx - side * 0.0015
    iz = czc + 0.0006
    ir = min(hw * 0.56, hh * 0.84)
    iy = _surface(info, ix, iz) - 0.0068
    iris_v, iris_f = [], []
    for k in range(16):
        a = 2.0 * math.pi * k / 16
        iris_v.append((ix + ir * math.cos(a), iy, iz + ir * math.sin(a)))
    iris_v.append((ix, iy, iz))
    for k in range(16):
        iris_f.append((16, k, (k + 1) % 16))
        face_mats.append("iris")
    off = len(verts)
    verts.extend(iris_v)
    faces.extend(tuple(i + off for i in f) for f in iris_f)

    pr = ir * 0.52
    py = iy - 0.0007
    pupil_v, pupil_f = [], []
    for k in range(14):
        a = 2.0 * math.pi * k / 14
        pupil_v.append((ix + pr * math.cos(a), py, iz + pr * math.sin(a)))
    pupil_v.append((ix, py, iz))
    pf = [(14, k, (k + 1) % 14) for k in range(14)]
    face_mats.extend(["pupil"] * len(pf))
    off = len(verts)
    verts.extend(pupil_v)
    faces.extend(tuple(i + off for i in f) for f in pf)

    hr = ir * 0.23
    hx, hz, hy = ix + ir * 0.28, iz + ir * 0.33, py - 0.0008
    hv, hf = [], []
    for k in range(10):
        a = 2.0 * math.pi * k / 10
        hv.append((hx + hr * math.cos(a), hy, hz + hr * math.sin(a)))
    hv.append((hx, hy, hz))
    hfc = [(10, k, (k + 1) % 10) for k in range(10)]
    face_mats.extend(["highlight"] * len(hfc))
    off = len(verts)
    verts.extend(hv)
    faces.extend(tuple(i + off for i in f) for f in hfc)
    return Part("Eye_L" if side < 0 else "Eye_R", to_world(info, verts), faces, "eye_white",
                face_materials=face_mats, ink=False)


def make_lash(info, side):
    cx, czc = side * info["eye_x"], info["eye_z"]
    hw, hh, shape = info["eye_half_w"], info["eye_half_h"], info["eye_shape"]
    exp_top = 0.52 + 0.34 * shape
    pts, rad = [], []
    for i in range(11):
        u = -1.04 + 2.08 * i / 10.0
        uc = clamp(u, -1.0, 1.0)
        outer = 1.0 if u * side > 0 else -1.0
        tilt = 0.0018 * (abs(uc) ** 2.0) * outer
        top = hh * ((max(0.0, 1.0 - uc * uc)) ** exp_top) + tilt
        x = cx + u * hw
        z = czc + top + 0.0003
        y = _surface(info, clamp(x, cx - hw, cx + hw), clamp(z, czc - 2 * hh, czc + 2 * hh)) - 0.0052
        pts.append((x, y, z))
        rad.append(0.00135 * (0.75 + 0.55 * (u + 1.04) / 2.08))
    v, f = tube_loft(pts, rad, [r * 0.80 for r in rad], 6)
    return Part("Lash_L" if side < 0 else "Lash_R", to_world(info, v), f, "ink")


def make_brow(info, side):
    face = info["face"]
    cx, czc = side * info["eye_x"], info["eye_z"]
    hw, hh = info["eye_half_w"], info["eye_half_h"]
    bs = face["eyebrow_shape"]
    age = face.get("_age", 0.35)
    thick_f = 1.0 + 0.18 * max(0.0, age - 0.55)
    pts, widths = [], []
    for i in range(9):
        u = i / 8.0
        x = cx + side * (lerp(-0.92, 1.22, u)) * hw
        arch = 0.002 + 0.009 * bs
        z = czc + hh + 0.013 - 0.0015 * u + arch * math.sin(math.pi * (u ** 0.9)) - 0.0045 * bs * u * u
        y = _surface(info, x, z) - 0.0022
        pts.append((x, y, z))
        taper = 0.80 + 0.25 * math.sin(math.pi * clamp(u * 0.9 + 0.08)) - 0.36 * (u ** 2)
        widths.append(0.0060 * thick_f * taper)
    v, f = ribbon_along(pts, widths)
    return Part("Brow_L" if side < 0 else "Brow_R", to_world(info, v), f, "hair", ink=False)


def make_face_core(preset):
    """Head, Nose, Nostrils, Eyes, Lashes and Brows keyed by object name."""
    info = head_profile(preset)
    parts = {
        "Head": make_head(info),
        "Nose": make_nose(info),
        "Nostrils": make_nostrils(info),
    }
    for side, suffix in ((-1, "L"), (1, "R")):
        parts[f"Eye_{suffix}"] = make_eye(info, side)
        parts[f"Lash_{suffix}"] = make_lash(info, side)
        parts[f"Brow_{suffix}"] = make_brow(info, side)
    return info, parts
