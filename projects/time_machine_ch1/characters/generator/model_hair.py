"""Modular hairstyles and facial hair built from the shared head profile."""
from __future__ import annotations

import math

from geom_utils import (
    Part, clamp, ellipsoid, gauss, lerp, loft, smoothstep, tube_loft,
)
from model_head import HEAD_SEGS, to_world

HAIR_ANGLE_STEPS = 36


def _ang_diff(a, b):
    d = (a - b + math.pi) % (2.0 * math.pi) - math.pi
    return d


def _style_setup(style, info):
    lift = info["hairline_lift"]
    setup = {
        "victorian": {"t_front": 0.385 + lift, "vol": 0.013, "wave": 0.0022, "lobes": 5, "phase": 0.5,
                      "quiff": 0.005, "front_lift": 0.0, "lumpy": 0.0},
        "side_part": {"t_front": 0.380 + lift, "vol": 0.010, "wave": 0.0012, "lobes": 4, "phase": 0.2,
                      "quiff": 0.004, "front_lift": 0.0, "lumpy": 0.0},
        "slick_back": {"t_front": 0.450 + lift, "vol": 0.012, "wave": 0.0016, "lobes": 5, "phase": 1.0,
                       "quiff": 0.008, "front_lift": 0.018, "lumpy": 0.0},
        "tousled": {"t_front": 0.360 + lift, "vol": 0.015, "wave": 0.0050, "lobes": 7, "phase": 0.5,
                    "quiff": 0.004, "front_lift": 0.006, "lumpy": 0.003},
        "receding": {"t_front": 0.520 + lift, "vol": 0.005, "wave": 0.0012, "lobes": 4, "phase": 0.3,
                     "quiff": 0.0, "front_lift": 0.0, "lumpy": 0.0},
    }[style]
    return setup


def _hairline(phi, style, info):
    st = _style_setup(style, info)
    c, sn = math.cos(phi), math.sin(phi)
    front = max(0.0, c)
    back = max(0.0, -c)
    side = 1.0 - front - back
    t_front, t_side, t_back = st["t_front"], 0.15, -0.42
    tl = t_front * (front ** 0.8) + t_side * side + t_back * (back ** 0.55)
    # Sideburns in front of each ear.
    for sb in (math.pi * 0.5 - 0.35, math.pi * 1.5 + 0.35):
        tl -= 0.120 * math.exp(-0.5 * (_ang_diff(phi, sb) / 0.15) ** 2)
    if style in ("side_part", "victorian"):
        # Part on the character's left (+X, viewer right); fringe sweeps across
        # to the viewer's left and lowers the hairline on that side.
        part = 0.42
        tl += 0.105 * math.exp(-0.5 * (_ang_diff(phi, part) / 0.105) ** 2) * front
        tl -= 0.115 * (max(0.0, -sn) ** 1.25) * front
        if style == "victorian":
            tl -= 0.018 * math.exp(-0.5 * (_ang_diff(phi, -0.55) / 0.30) ** 2) * front
    elif style == "slick_back":
        tl += 0.045 * (abs(sn) ** 1.3) * front
    elif style == "tousled":
        tl += 0.030 * math.sin(5.0 * phi + 0.6) * front
    elif style == "receding":
        for a in (-0.82, 0.82):
            tl += 0.125 * math.exp(-0.5 * (_ang_diff(phi, a) / 0.27) ** 2) * front
    return tl


def _scalp_point(info, phi, t, thick, lift=0.0, quiff_shift=0.0):
    """A point on (or above) the hair shell at azimuth phi and height t."""
    p = info["prof"]
    t = clamp(t, -0.995, 0.995)
    r = p["ring_at_t"](t)
    c, sn = math.cos(phi), math.sin(phi)
    rx, ryf, ryb, power = r["rx"] + thick, r["ryf"] + thick, r["ryb"] + thick, r["p"]
    sx = (1.0 if sn >= 0 else -1.0) * (abs(sn) ** (2.0 / power)) * rx
    if c >= 0:
        sy = -(abs(c) ** (2.0 / power)) * ryf   # phi=0 is the front (-Y)
    else:
        sy = (abs(c) ** (2.0 / power)) * ryb    # phi=pi is the back (+Y)
    y = r["cy"] + sy
    front = max(0.0, c)
    y -= quiff_shift * front
    return (sx, y, r["z"] + lift)


def make_hair(info, preset):
    style = preset["appearance"]["hair"]
    st = _style_setup(style, info)
    A = HAIR_ANGLE_STEPS
    phis = [-math.pi + 2.0 * math.pi * i / A for i in range(A)]
    rows_s = (0.0, 0.13, 0.27, 0.43, 0.59, 0.73, 0.85, 0.94)
    rings = []
    for s in rows_s:
        ring = []
        for phi in phis:
            tl = _hairline(phi, style, info)
            t = tl + (0.972 - tl) * (s ** 0.92)
            c = math.cos(phi)
            front = max(0.0, c)
            thick = lerp(0.0022, 0.0085 + st["vol"], smoothstep(0.0, 0.42, s))
            thick += st["wave"] * (0.5 + 0.5 * math.cos(st["lobes"] * phi + st["phase"] * 3.2 * s)) * s
            if st["lumpy"]:
                thick += st["lumpy"] * s * math.sin(3.0 * phi + 5.0 * s + 0.4) * front
            lift = (0.005 + 0.30 * st["vol"]) * smoothstep(0.08, 0.92, s)
            lift += (st["front_lift"] + st["quiff"]) * front * smoothstep(0.02, 0.58, s)
            point = _scalp_point(info, phi, t, thick, lift, quiff_shift=st["quiff"] * 0.45 * smoothstep(0.0, 0.55, s))
            ring.append(point)
        rings.append(ring)
    # Top pole closes the cap.
    top_z = info["prof"]["z_at_t"](0.985) + 0.006 + 0.30 * st["vol"] + st["quiff"] * 0.7
    top_y = info["prof"]["ring_at_t"](0.985)["cy"] - st["quiff"] * 0.5
    # Convert local coords to world first by temporarily building with offset.
    hs, cz = info["hs"], info["cz"]
    verts = [(x * hs, y * hs, cz + z * hs) for ring in rings for (x, y, z) in ring]
    faces = []
    n = A
    for r in range(len(rings) - 1):
        a, b = r * n, (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    pole = len(verts)
    verts.append((0.0, top_y * hs, cz + top_z * hs))
    base = (len(rings) - 1) * n
    for i in range(n):
        j = (i + 1) % n
        faces.append((pole, base + i, base + j))
    part = Part("Hair", verts, faces, "hair")

    # Sculpted locks / curls that give each style its silhouette.
    def add_lock(points, radii, depth_k=0.82, material="hair", sides=10):
        v, f = tube_loft(points, radii, [r * depth_k for r in radii], sides)
        part.extend(to_world(info, v), f, material)

    def profile(rs, peak, end_scale=0.25):
        n = len(rs)
        return [lerp(rs, peak * math.sin(math.pi * (i / (n - 1)) ** 0.8) + rs * 0.35, math.sin(math.pi * i / (n - 1)) ** 0.7)
                + (end_scale - 1.0) * (rs * ((i / (n - 1)) ** 2)) for i in range(n)]

    def lock_path(phi0, t0, phi1, t1, t_bulge, thick, lift, steps=9, quiff_shift=0.0):
        pts = []
        for k in range(steps):
            u = k / (steps - 1)
            phi = lerp(phi0, phi1, smoothstep(0.0, 1.0, u))
            t = lerp(t0, t1, u) + t_bulge * math.sin(math.pi * u)
            l = lift * math.sin(math.pi * u)
            pts.append(_scalp_point(info, phi, t, thick + 0.004 * math.sin(math.pi * u), l, quiff_shift))
        return pts

    if style in ("victorian", "side_part"):
        peak = 0.015 if style == "victorian" else 0.012
        specs = [
            (0.42, 0.58, -0.72, 0.34, 0.20, 0.028, 0.006, "hair", 0.3),
            (0.46, 0.70, -0.40, 0.48, 0.16, 0.027, 0.009, "hair", 0.2),
            (0.36, 0.52, -1.02, 0.20, 0.18, 0.024, 0.005, "hair", 0.2),
        ]
        for phi0, t0, phi1, t1, bulge, thick, lift, mat, peak_k in specs:
            pts = lock_path(phi0, t0, phi1, t1, bulge, thick, lift)
            rs = [lerp(0.005, peak * peak_k * 1.6, math.sin(math.pi * i / 8.0) ** 0.7) for i in range(9)]
            rs[0] *= 0.7
            rs[-1] *= 0.55
            add_lock(pts, rs, material=mat)
        # One contrasting wave highlight.
        pts = lock_path(0.40, 0.63, -0.50, 0.43, 0.17, 0.032, 0.012, quiff_shift=0.002)
        rs = [0.0025, 0.006, 0.008, 0.0085, 0.008, 0.007, 0.0055, 0.004, 0.002]
        add_lock(pts, rs, material="hair_hi")
    elif style == "slick_back":
        for phi in (-0.55, -0.19, 0.17, 0.53):
            pts = lock_path(phi, 0.49, phi * 0.45, 0.90, 0.015, 0.025, 0.010, quiff_shift=0.012)
            rs = [0.004, 0.008, 0.011, 0.012, 0.012, 0.011, 0.009, 0.006, 0.003]
            add_lock(pts, rs, material="hair")
        # Rolled front quiff.
        pts = lock_path(-0.78, 0.56, 0.78, 0.56, 0.045, 0.038, 0.010, steps=11, quiff_shift=0.014)
        rs = [0.004, 0.009, 0.013, 0.016, 0.017, 0.017, 0.017, 0.016, 0.013, 0.009, 0.004]
        add_lock(pts, rs, material="hair")
        pts = lock_path(-0.55, 0.60, 0.50, 0.60, 0.040, 0.040, 0.014, steps=9, quiff_shift=0.016)
        rs = [0.0025, 0.005, 0.007, 0.008, 0.008, 0.008, 0.007, 0.005, 0.0025]
        add_lock(pts, rs, material="hair_hi")
    elif style == "tousled":
        specs = [
            (0.15, 0.56, 0.48, 0.90, 0.10, 0.030, 0.020), (-0.35, 0.58, -0.85, 0.84, 0.08, 0.030, 0.018),
            (0.75, 0.44, 0.30, 0.92, 0.06, 0.028, 0.022), (-1.15, 0.38, -0.55, 0.90, 0.07, 0.030, 0.018),
            (-0.72, 0.62, -0.20, 0.94, 0.05, 0.026, 0.016), (1.15, 0.40, 0.95, 0.88, 0.10, 0.028, 0.015),
        ]
        for phi0, t0, phi1, t1, bulge, thick, lift in specs:
            pts = lock_path(phi0, t0, phi1, t1, bulge, thick, lift, steps=8)
            rs = [0.007, 0.013, 0.016, 0.015, 0.012, 0.008, 0.005, 0.002]
            add_lock(pts, rs, material="hair")
        # Curl lumps around the crown for a hand-sculpted silhouette.
        for phi, t, thick, lift, rad in (
            (-0.15, 0.84, 0.036, 0.020, 0.026), (0.55, 0.78, 0.038, 0.016, 0.025),
            (-0.75, 0.76, 0.036, 0.014, 0.024), (1.25, 0.60, 0.038, 0.010, 0.024),
            (-1.45, 0.55, 0.036, 0.008, 0.022), (0.25, 0.66, 0.034, 0.014, 0.020),
        ):
            x, y, z = _scalp_point(info, phi, t, thick, lift)
            v, f = ellipsoid((x, y, z), (rad, rad * 0.85, rad * 0.82), 12, 6,
                             (0.0, 0.0, phi * 0.4))
            part.extend(to_world(info, v), f, "hair")
    elif style == "receding":
        for side in (-1, 1):
            pts = lock_path(side * 0.45, 0.64, side * 1.45, 0.28, 0.06, 0.019, 0.003, steps=9)
            rs = [0.004, 0.007, 0.009, 0.010, 0.010, 0.009, 0.008, 0.006, 0.003]
            add_lock(pts, rs, material="hair")
        pts = lock_path(0.52, 0.70, -0.78, 0.55, 0.12, 0.018, 0.005, steps=9, quiff_shift=0.004)
        rs = [0.0025, 0.005, 0.007, 0.008, 0.008, 0.007, 0.006, 0.0045, 0.002]
        add_lock(pts, rs, material="hair_hi")
    return part


def _moustache_tube(info, kind):
    face = info["face"]
    mw = info["mouth_half_w"]
    z0 = info["nose_base_z"] - 0.0085
    steps = 12
    verts, faces = [], []
    for side in (-1, 1):
        pts, ra, rb = [], [], []
        for i in range(steps):
            u = i / (steps - 1.0)
            x = side * (0.0015 + (mw * (1.30 if kind == "handlebar" else 1.22) - 0.0015) * u)
            if kind == "handlebar":
                z = z0 - 0.003 * u - 0.007 * math.sin(math.pi * u) + 0.019 * (max(0.0, u - 0.66) / 0.34) ** 1.7
            else:
                z = z0 - 0.003 * u - 0.009 * (u ** 2)
            y = info["prof"]["surface_y"](x, z) - 0.0060 - 0.0035 * math.sin(math.pi * u)
            pts.append((x, y, z))
            r = 0.0032 + 0.0068 * math.sin(math.pi * (u ** 0.75))
            r *= 1.0 - 0.52 * smoothstep(0.72, 1.0, u)
            ra.append(r)
            rb.append(r * (0.78 + 0.12 * math.sin(math.pi * u)))
        v, f = tube_loft(pts, ra, rb, 10)
        off = len(verts)
        verts.extend(v)
        faces.extend(tuple(idx + off for idx in fc) for fc in f)
    return verts, faces


def _beard_patch(info, phi_max, t_top_fn, t_bottom=-1.04, cols=25, rows=7, extra=0.012):
    """Shell hugging the lower face between a column-dependent top and chin."""
    verts, faces = [], []
    for c in range(cols):
        a = -phi_max + 2.0 * phi_max * c / (cols - 1.0)
        t_top = t_top_fn(abs(a))
        for r in range(rows):
            u = r / (rows - 1.0)
            t = lerp(t_bottom, t_top, u)
            bulge = extra * (0.55 + 0.65 * math.sin(math.pi * clamp(u * 0.92 + 0.04)))
            # Tufted lower edge.
            if u < 0.25:
                bulge += 0.004 * math.cos(9.0 * a + 1.3) * (1.0 - u / 0.25)
            tt = clamp(t, -0.997, 0.997)
            x, y, z = _scalp_point(info, a, tt, bulge, 0.0)
            if t < -0.997:
                z += (t + 0.997) * (info["rz"] + 0.012)
                x *= 0.72
            verts.append((x, y, z))
    for c in range(cols - 1):
        for r in range(rows - 1):
            i0 = c * rows + r
            i1 = (c + 1) * rows + r
            faces.append((i0, i1, i1 + 1, i0 + 1))
    return verts, faces


def make_facial_hair(info, preset):
    kind = preset["appearance"]["facial_hair"]
    if kind == "none":
        return None
    face = info["face"]
    verts, faces = [], []
    if kind in ("moustache", "handlebar"):
        verts, faces = _moustache_tube(info, kind)
    elif kind == "full_beard":
        def top(a):
            return -0.625 + 0.20 * smoothstep(0.14, 0.55, a) + 0.40 * smoothstep(0.55, 1.48, a)
        verts, faces = _beard_patch(info, 1.80, top, -1.045, 27, 8, 0.013)
        mv, mf = _moustache_tube(info, "moustache")
        off = len(verts)
        verts.extend(mv)
        faces.extend(tuple(i + off for i in fc) for fc in mf)
    elif kind == "goatee":
        def top(a):
            return -0.60 + 0.04 * smoothstep(0.0, 0.62, a)
        verts, faces = _beard_patch(info, 0.64, top, -1.045, 13, 7, 0.011)
        mv, mf = _moustache_tube(info, "moustache")
        off = len(verts)
        verts.extend(mv)
        faces.extend(tuple(i + off for i in fc) for fc in mf)
    elif kind == "mutton_chops":
        for side in (-1, 1):
            pts, ra, rb = [], [], []
            keys = ((1.28, 0.18), (1.20, -0.10), (1.05, -0.32), (0.83, -0.48), (0.60, -0.50))
            thick = 0.022
            for i in range(15):
                u = i / 14.0
                k = u * (len(keys) - 1)
                j = min(int(k), len(keys) - 2)
                f = k - j
                a = lerp(keys[j][0], keys[j + 1][0], smoothstep(0.0, 1.0, f))
                t = lerp(keys[j][1], keys[j + 1][1], f)
                x, y, z = _scalp_point(info, side * a, t, thick * (0.78 + 0.30 * math.sin(math.pi * u)))
                y -= 0.006 * side * 0.0
                pts.append((x, y, z))
                r = 0.010 + 0.015 * math.sin(math.pi * (u ** 0.8))
                ra.append(r)
                rb.append(r * 0.85)
            v, f = tube_loft(pts, ra, rb, 12)
            off = len(verts)
            verts.extend(v)
            faces.extend(tuple(i + off for i in fc) for fc in f)
        mv, mf = _moustache_tube(info, "moustache")
        off = len(verts)
        verts.extend(mv)
        faces.extend(tuple(i + off for i in fc) for fc in mf)
    if not verts:
        return None
    return Part("FacialHair", to_world(info, verts), faces, "hair", ink=True)
