"""Parametric body metrics and the master Body mesh (torso, limbs, hands, feet).

The whole generator reads every dimension from body_metrics(), so clothing,
hands, boots and the body itself always share one proportion system.
"""
from __future__ import annotations

import math

from geom_utils import (
    Part, clamp, ellipsoid, gauss, lerp, loft, ring_xy, smoothstep, tube_loft,
)

TORSO_U = (0.0, 0.09, 0.19, 0.31, 0.43, 0.55, 0.67, 0.78, 0.87, 0.94, 1.0)
ARM_V = (0.0, 0.08, 0.22, 0.40, 0.52, 0.64, 0.80, 0.94, 1.0)
ARM_R = (0.056, 0.062, 0.059, 0.052, 0.046, 0.048, 0.043, 0.035, 0.031)
LEG_U = (0.0, 0.07, 0.22, 0.38, 0.50, 0.58, 0.72, 0.88, 1.0)
LEG_R = (0.086, 0.084, 0.078, 0.064, 0.057, 0.052, 0.058, 0.048, 0.036)


def body_metrics(preset):
    """Physical dimensions in metres (and dimensionless factors) for a preset."""
    b = preset["body"]
    height = 1.52 + 0.48 * b["height"]
    s = height / 1.76
    leg_f = 0.86 + 0.28 * b["leg_length"]
    arm_f = 0.86 + 0.28 * b["arm_length"]
    width_f = 0.86 + 0.28 * b["width"]
    weight_f = 0.78 + 0.44 * b["weight"]
    shoulder_f = 0.80 + 0.40 * b["shoulder_width"]
    chest_f = 0.82 + 0.36 * b["chest_size"]
    waist_f = 0.78 + 0.44 * b["waist_size"]
    hand_f = 0.80 + 0.40 * b["hand_size"]
    foot_f = 0.82 + 0.36 * b["foot_size"]
    neck_f = 0.80 + 0.40 * b["neck_thickness"]

    hip_z = 0.88 * s * leg_f
    crotch_z = hip_z - 0.075 * s
    shoulder_z = 1.415 * s
    torso_bottom_z = hip_z - 0.060 * s
    torso_top_z = shoulder_z + 0.040 * s
    head_center_z = shoulder_z + 0.232 * s

    shoulder_x = 0.207 * width_f * shoulder_f
    chestW = 0.170 * width_f * chest_f * (0.86 + 0.14 * shoulder_f) * (0.94 + 0.08 * weight_f)
    chestD = 0.120 * weight_f * chest_f * (0.92 + 0.08 * waist_f)
    waistW = 0.138 * width_f * waist_f * (0.94 + 0.10 * weight_f)
    waistD = 0.102 * weight_f * waist_f
    hipW = 0.158 * width_f * (0.86 + 0.14 * waist_f) * (0.94 + 0.06 * weight_f)
    hipD = 0.108 * weight_f * (0.86 + 0.14 * waist_f)
    belly = (0.160 * max(0.0, weight_f - 0.94) * (0.55 + 0.90 * b["waist_size"])
             + 0.035 * max(0.0, b["weight"] - 0.5))
    return {
        "height_m": height, "s": s, "leg_f": leg_f, "arm_f": arm_f,
        "width_f": width_f, "weight_f": weight_f, "shoulder_f": shoulder_f,
        "chest_f": chest_f, "waist_f": waist_f, "hand_f": hand_f, "foot_f": foot_f,
        "neck_f": neck_f, "hip_z": hip_z, "crotch_z": crotch_z,
        "shoulder_z": shoulder_z, "torso_bottom_z": torso_bottom_z,
        "torso_top_z": torso_top_z, "head_center_z": head_center_z,
        "shoulder_x": shoulder_x, "chestW": chestW, "chestD": chestD,
        "waistW": waistW, "waistD": waistD, "hipW": hipW, "hipD": hipD,
        "belly": belly, "ankle_z": 0.085 * s,
    }


def torso_ring_specs(m, ease_x=0.0, ease_y=0.0):
    """Eleven torso cross-sections from pelvis up through sloped shoulders to the neck base."""
    s = m["s"]
    z0, z1 = m["torso_bottom_z"], m["torso_top_z"]
    hipW, hipD, waistW, waistD = m["hipW"], m["hipD"], m["waistW"], m["waistD"]
    chestW, chestD, shx, belly = m["chestW"], m["chestD"], m["shoulder_x"], m["belly"]
    # (rx, ry, cy, dz): dz lifts the shoulder/trapezius rings so the silhouette slopes
    # smoothly from the deltoids into the neck instead of forming a flat shelf.
    raw = [
        (hipW * 0.86, hipD * 0.88, 0.004 * s, 0.0),
        (hipW, hipD, 0.004 * s, 0.0),
        (hipW * 0.95 + 0.22 * belly, hipD * 0.98 + 0.45 * belly, -0.55 * belly, 0.0),
        (waistW + 0.30 * belly, waistD + 0.45 * belly, -0.82 * belly, 0.0),
        (waistW * 0.97 + 0.22 * belly, waistD * 0.95 + 0.30 * belly, -0.65 * belly, 0.0),
        (waistW * 1.02 + (chestW - waistW) * 0.62,
         waistD * 0.99 + (chestD - waistD) * 0.62, -0.20 * belly, 0.0),
        (chestW, chestD, -0.008 * s, 0.0),
        (max(chestW * 1.01, shx * 0.985), chestD * 0.96, 0.000, 0.006 * s),
        (max(chestW * 0.86, shx * 0.86), chestD * 0.90, 0.004 * s, 0.020 * s),
        (max(chestW * 0.60, shx * 0.58), chestD * 0.82, 0.006 * s, 0.034 * s),
        (max(chestW * 0.44, shx * 0.42), chestD * 0.72, 0.008 * s, 0.046 * s),
    ]
    specs = []
    for u, (rx, ry, cy, dz) in zip(TORSO_U, raw):
        specs.append({
            "u": u, "z": lerp(z0, z1, u) + dz, "rx": rx + ease_x, "ry": ry + ease_y, "cy": cy,
        })
    return specs


def torso_at_z(m, z, ease_x=0.0, ease_y=0.0):
    """Interpolated torso cross-section at height z (clamped to the torso)."""
    specs = torso_ring_specs(m, ease_x, ease_y)
    if z <= specs[0]["z"]:
        return dict(specs[0], z=z)
    if z >= specs[-1]["z"]:
        return dict(specs[-1], z=z)
    for a, b in zip(specs, specs[1:]):
        if a["z"] <= z <= b["z"]:
            t = (z - a["z"]) / (b["z"] - a["z"])
            return {
                "z": z, "rx": lerp(a["rx"], b["rx"], t), "ry": lerp(a["ry"], b["ry"], t),
                "cy": lerp(a["cy"], b["cy"], t),
            }
    return dict(specs[-1], z=z)


def torso_front_y(m, x, z, ease_x=0.0, ease_y=0.0):
    """Front (-Y) surface of the torso/cloth at world x and z."""
    ring = torso_at_z(m, z, ease_x, ease_y)
    q = clamp(abs(x) / max(ring["rx"], 1e-4), 0.0, 0.985)
    return ring["cy"] - ring["ry"] * math.sqrt(max(0.0, 1.0 - q * q))


def torso_rings_3d(m, ease_x=0.0, ease_y=0.0, segments=32):
    return [
        ring_xy(0.0, sp["cy"], sp["z"], sp["rx"], sp["ry"], sp["ry"], segments, 2.0)
        for sp in torso_ring_specs(m, ease_x, ease_y)
    ]


def arm_centerline(m, side):
    """Arm path (shoulder to wrist) and radii, identical for skin and sleeves."""
    s, arm_f = m["s"], m["arm_f"]
    sh_x, sh_z = m["shoulder_x"], m["shoulder_z"]
    length = 0.550 * s * arm_f
    drift = 0.042 + 0.45 * m["belly"] + 0.030 * max(0.0, m["width_f"] - 1.0)
    girth = (m["width_f"] ** 0.5) * (0.72 + 0.34 * m["weight_f"]) * (0.95 + 0.06 * m["chest_f"])
    pts, radii = [], []
    for v, r in zip(ARM_V, ARM_R):
        x = sh_x - 0.012 + (drift + 0.012) * (v ** 1.15)
        z = sh_z - 0.042 * s - v * length
        if v <= 0.52:
            y = 0.010 * s + 0.020 * s * smoothstep(0.0, 0.52, v)
        else:
            y = 0.030 * s - 0.050 * s * smoothstep(0.52, 1.0, v)
        pts.append((side * x, y, z))
        radii.append(r * girth)
    return {"points": pts, "radii": radii, "wrist": pts[-1], "length": length, "girth": girth}


def leg_centerline(m, side):
    """Leg path from hip joint to ankle and radii, identical for skin/trousers."""
    s = m["s"]
    hip_x = 0.088 * m["width_f"] * (0.86 + 0.18 * m["weight_f"])
    ankle_x = hip_x * 1.10
    hip_z, ankle_z = m["hip_z"], m["ankle_z"]
    girth = (m["width_f"] ** 0.55) * (0.76 + 0.30 * m["weight_f"]) * (0.97 + 0.04 * m["waist_f"])
    pts, radii = [], []
    for u, r in zip(LEG_U, LEG_R):
        x = lerp(hip_x, ankle_x, u)
        z = lerp(hip_z, ankle_z, u)
        y = 0.012 * s * (1.0 - u) - 0.014 * s * math.sin(math.pi * u) + 0.018 * s * smoothstep(0.45, 1.0, u)
        pts.append((side * x, y, z))
        radii.append(r * girth)
    return {"points": pts, "radii": radii, "ankle_x": ankle_x, "girth": girth}


def hand_geometry(m, side, arm):
    """Palm, four fingers and thumb, returned as (verts, faces) islands."""
    hf = m["hand_f"]
    wx, wy, wz = arm["wrist"]
    cx = wx + side * 0.003
    islands = []
    palm_rings = []
    stations = (0.014, -0.010, -0.036, -0.062, -0.078)
    rxs = (0.026, 0.033, 0.039, 0.037, 0.031)
    rys = (0.020, 0.022, 0.021, 0.017, 0.011)
    for v, rx, ry in zip(stations, rxs, rys):
        t = (0.014 - v) / 0.092
        scale = hf * (m["width_f"] ** 0.3)
        palm_rings.append(ring_xy(
            cx + side * 0.004 * smoothstep(0.0, 0.6, t),
            wy - 0.004 * m["s"] - 0.014 * m["s"] * smoothstep(0.0, 1.0, t),
            wz + v * hf * m["s"], rx * scale, ry * scale, ry * scale, 14, 2.8,
        ))
    islands.append(loft(palm_rings, True, True))

    base_y = wy - 0.016 * m["s"]
    base_z = wz - 0.074 * hf * m["s"]
    offsets = (-0.0250, -0.0083, 0.0083, 0.0245)
    lengths = (0.054, 0.066, 0.062, 0.049)
    fradii = (0.0080, 0.0086, 0.0083, 0.0073)
    for off, length, fr in zip(offsets, lengths, fradii):
        L = length * hf * m["s"]
        bx = cx + off * hf
        tipx = bx + off * 0.16
        pts = [
            (bx, base_y, base_z + 0.008),
            (lerp(bx, tipx, 0.35), base_y - 0.004 * m["s"], base_z - L * 0.40),
            (lerp(bx, tipx, 0.75), base_y - 0.011 * m["s"], base_z - L * 0.78),
            (tipx, base_y - 0.017 * m["s"], base_z - L),
        ]
        rr = [fr * hf * m["s"] * k for k in (1.0, 0.96, 0.88, 0.72)]
        islands.append(tube_loft(pts, rr, [r * 0.95 for r in rr], 8))
    tb_x = cx - side * 0.029 * hf
    tb_z = wz - 0.030 * hf * m["s"]
    tpts = [
        (tb_x, wy - 0.010 * m["s"], tb_z),
        (tb_x - side * 0.016 * hf, wy - 0.021 * m["s"], tb_z - 0.025 * hf * m["s"]),
        (tb_x - side * 0.020 * hf, wy - 0.030 * m["s"], tb_z - 0.053 * hf * m["s"]),
        (tb_x - side * 0.017 * hf, wy - 0.033 * m["s"], tb_z - 0.066 * hf * m["s"]),
    ]
    tr = [k * hf * m["s"] for k in (0.0125, 0.0115, 0.0095, 0.0075)]
    islands.append(tube_loft(tpts, tr, tr, 8))
    return islands


def make_body(preset):
    """Build the one-piece master Body object (multiple anatomical islands)."""
    m = body_metrics(preset)
    body = Part("Body", [], [], "skin")
    # Torso
    v, f = loft(torso_rings_3d(m), True, True)
    body.extend(v, f, "skin")
    # Neck
    s, nc = m["s"], m["head_center_z"]
    nz0 = m["torso_top_z"] - 0.030 * s
    nz1 = nc - 0.088 * s
    nrx = 0.052 * m["neck_f"] * (m["width_f"] ** 0.25)
    nry = 0.050 * m["neck_f"]
    neck_rings = []
    for t in (0.0, 0.25, 0.6, 1.0):
        k = 1.0 + 0.10 * (1.0 - t) - 0.04 * t
        neck_rings.append(ring_xy(0.0, 0.006 * s, lerp(nz0, nz1, t), nrx * k, nry * k, nry * k, 16, 2.2))
    v, f = loft(neck_rings, True, True)
    body.extend(v, f, "skin")
    # Arms + hands
    for side in (-1, 1):
        arm = arm_centerline(m, side)
        pts = arm["points"]
        rad = arm["radii"]
        # Rounded deltoid cap: two extra rings tucked up/inward of the first arm ring.
        d = [pts[1][k] - pts[0][k] for k in range(3)]
        dl = math.sqrt(sum(c * c for c in d)) or 1.0
        d = [c / dl for c in d]
        pre_pts = [
            tuple(pts[0][k] - d[k] * rad[0] * 0.62 for k in range(3)),
            tuple(pts[0][k] - d[k] * rad[0] * 0.34 for k in range(3)),
        ]
        all_pts = pre_pts + list(pts)
        all_rad = [rad[0] * 0.52, rad[0] * 0.88] + list(rad)
        v, f = tube_loft(all_pts, all_rad, [r * 1.02 for r in all_rad], 12)
        body.extend(v, f, "skin")
        for hv, hf in hand_geometry(m, side, arm):
            body.extend(hv, hf, "skin")
    # Legs + feet
    for side in (-1, 1):
        leg = leg_centerline(m, side)
        v, f = tube_loft(leg["points"], leg["radii"], [r * 1.04 for r in leg["radii"]], 12)
        body.extend(v, f, "skin")
        ax = leg["ankle_x"]
        ff = m["foot_f"]
        fv, ffcs = ellipsoid(
            (side * ax, -0.045 * ff * s, 0.046 * s),
            (0.050 * m["width_f"] * (0.90 + 0.20 * ff), 0.112 * ff * s, 0.046 * s), 14, 7,
        )
        body.extend(fv, ffcs, "skin")
    return body
