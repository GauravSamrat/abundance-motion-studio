"""Modular Victorian clothes: coat, waistcoat panels, sleeves, trousers, boots."""
from __future__ import annotations

import math

from geom_utils import (
    Part, clamp, ellipsoid, lerp, loft, ribbon_along, ring_xy, smoothstep, tube_loft,
)
from model_body import (
    ARM_V, arm_centerline, leg_centerline, torso_front_y, torso_ring_specs, torso_at_z,
)

# Rolled shirt sleeves for the waistcoat-only look; everyone else gets full sleeves.
CRAVAT_STYLE = {
    "frock_coat": "ascot", "tweed_suit": "bow",
    "waistcoat_shirt": "bow", "overcoat": "scarf",
}
COAT_HEM = {"frock_coat": 0.23, "tweed_suit": 0.060, "waistcoat_shirt": 0.055, "overcoat": 0.37}


def _ring_xz(cx, y, cz, rx, rz, segs=16, power=2.4):
    pts = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        x = (1.0 if ca >= 0 else -1.0) * (abs(ca) ** (2.0 / power)) * rx
        z = (1.0 if sa >= 0 else -1.0) * (abs(sa) ** (2.0 / power)) * rz
        pts.append((cx + x, y, cz + z))
    return pts


def arm_at_v(arm, v):
    """Interpolate the arm centreline and radius at fractional station v."""
    vs, pts, rad = ARM_V, arm["points"], arm["radii"]
    if v <= vs[0]:
        return pts[0], rad[0]
    for i in range(len(vs) - 1):
        if vs[i] <= v <= vs[i + 1]:
            t = (v - vs[i]) / (vs[i + 1] - vs[i])
            p = tuple(lerp(pts[i][k], pts[i + 1][k], t) for k in range(3))
            return p, lerp(rad[i], rad[i + 1], t)
    return pts[-1], rad[-1]


def _coat_specs(m, style):
    """Torso rings plus two extra hem rings below the pelvis."""
    ex, ey = 0.022, 0.024
    specs = torso_ring_specs(m, ex, ey)
    s = m["s"]
    hem_z = m["hip_z"] - COAT_HEM[style] * s
    bottom = specs[0]
    hem_rx = m["hipW"] * (1.01 + 0.05 * COAT_HEM[style]) + ex
    hem_ry = m["hipD"] * 1.02 + ey
    hem = {"u": -1.0, "z": hem_z, "rx": hem_rx, "ry": hem_ry, "cy": 0.002 * s}
    mid = {
        "u": -0.5, "z": lerp(hem_z, bottom["z"], 0.5) + 0.014 * s,
        "rx": lerp(hem_rx, bottom["rx"], 0.5), "ry": lerp(hem_ry, bottom["ry"], 0.5),
        "cy": lerp(hem["cy"], bottom["cy"], 0.5),
    }
    return [hem, mid] + specs, ex, ey


def _front_panel(m, zs, half_fn, offset, ex, ey, cols=6):
    verts, faces = [], []
    ncol = cols + 1
    for z in zs:
        hw = max(0.0012, half_fn(z))
        for c in range(ncol):
            x = lerp(-hw, hw, c / cols)
            y = torso_front_y(m, x, z, ex, ey) - offset
            verts.append((x, y, z))
    for r in range(len(zs) - 1):
        a, b = r * ncol, (r + 1) * ncol
        for c in range(ncol - 1):
            faces.append((a + c, a + c + 1, b + c + 1, b + c))
    return verts, faces


def _clip_panel_between(m, zs, left_fn, right_fn, offset, ex, ey, cols=6):
    """Curved front panel clipped between two x boundaries (used for lapels)."""
    verts, faces = [], []
    ncol = cols + 1
    for z in zs:
        xl, xr = left_fn(z), right_fn(z)
        for c in range(ncol):
            x = lerp(xl, xr, c / cols)
            y = torso_front_y(m, x, z, ex, ey) - offset
            verts.append((x, y, z))
    for r in range(len(zs) - 1):
        a, b = r * ncol, (r + 1) * ncol
        for c in range(ncol - 1):
            faces.append((a + c, a + c + 1, b + c + 1, b + c))
    return verts, faces


def _button(center, radius, depth=None):
    return ellipsoid(center, (radius, depth or radius * 0.55, radius), 10, 5)


def make_coat(m, style, preset, colours):
    """Coat/waistcoat shell, V-opening, lapels, buttons, pockets and belt."""
    s, wf = m["s"], m["width_f"]
    specs, ex, ey = _coat_specs(m, style)
    segs = 36
    coat_mat = "waistcoat" if style == "waistcoat_shirt" else "jacket"
    parts = []
    # Main shell.
    rings = [ring_xy(0.0, sp["cy"], sp["z"], sp["rx"], sp["ry"], sp["ry"], segs, 2.0) for sp in specs]
    v, f = loft(rings, True, True)
    shell = Part("Coat", v, f, coat_mat)
    # Build front layers in the same Part (multi-material).
    torso_bottom, torso_top = specs[2]["z"], specs[-1]["z"]
    top_z = torso_top - 0.055 * s
    v_bottom = lerp(torso_bottom, torso_top, 0.60)
    shirt_cols, wc_cols = [], []

    if style == "overcoat":
        # Double-breasted: diagonal overlap seam, two button columns, belt.
        z0, z1 = v_bottom + 0.06 * s, top_z
        zs = [lerp(z1, z0, i / 8.0) for i in range(9)]
        lv, lf = _clip_panel_between(
            m, zs, lambda z: -0.078 * wf, lambda z: 0.085 * wf, 0.006, ex, ey, 8,
        )
        shell.extend(lv, lf, "lapel")
        for col in (-0.044, 0.044):
            for k in range(4):
                z = lerp(v_bottom + 0.15 * s, specs[-1]["z"] - 0.14 * s, k / 3.0)
                x = col * wf
                y = torso_front_y(m, x, z, ex, ey) - 0.017
                bv, bf = _button((x, y, z), 0.0095 * s)
                shell.extend(bv, bf, "accent")
        # Belt band around the waist (ribs level, slightly under the chest).
        belt_z = torso_at_z(m, lerp(torso_bottom, torso_top, 0.43), ex, ey)
        bz = belt_z["z"]
        bh = 0.024 * s
        belt_rings = []
        for dz, grow in ((-bh, 0.004), (-bh * 0.4, 0.011), (bh * 0.4, 0.011), (bh, 0.004)):
            r = torso_at_z(m, bz + dz, ex, ey)
            belt_rings.append(ring_xy(0.0, r["cy"], r["z"], r["rx"] + grow, r["ry"] + grow, r["ry"] + grow, segs, 2.0))
        bv, bf = loft(belt_rings, False, False)
        shell.extend(bv, bf, "lapel")
        by = torso_front_y(m, 0.0, bz, ex, ey) - 0.018
        kv, kf = ellipsoid((0.0, by, bz), (0.022 * s, 0.008, 0.018 * s), 12, 6)
        shell.extend(kv, kf, "accent")
        kv, kf = ellipsoid((0.0, by - 0.007, bz), (0.011 * s, 0.005, 0.009 * s), 10, 5)
        shell.extend(kv, kf, "jacket")
        # Wide shawl-style lapels.
        zl_top, zl_bot = top_z + 0.005 * s, v_bottom - 0.01 * s
        for side in (-1, 1):
            pts, widths = [], []
            for i in range(7):
                t = i / 6.0
                z = lerp(zl_top, zl_bot, t)
                xc = side * lerp(0.072 * wf, 0.020, smoothstep(0.0, 1.0, t))
                y = torso_front_y(m, xc, z, ex, ey) - 0.011
                pts.append((xc, y, z))
                widths.append(lerp(0.056 * s, 0.024 * s, t))
            lv, lf = ribbon_along(pts, widths)
            shell.extend(lv, lf, "lapel")
    else:
        # Tailored V opening: shirt bib above, waistcoat panel below, two lapels.
        wide = 1.0 if style != "waistcoat_shirt" else 0.82
        z_v = v_bottom + (0.020 * s if style == "waistcoat_shirt" else 0.0)
        w_top = 0.050 * wf * wide

        def shirt_half(z):
            t = clamp((z - z_v) / max(1e-4, top_z - z_v))
            return 0.004 + w_top * (t ** 0.92)

        zs = [lerp(top_z, z_v, i / 7.0) for i in range(8)]
        lv, lf = _front_panel(m, zs, shirt_half, 0.008, ex, ey, 6)
        shell.extend(lv, lf, "shirt")
        shirt_cols.append((zs, shirt_half, 0.008))

        wc_bottom = torso_bottom + 0.010 * s
        wzs = [lerp(z_v, wc_bottom, i / 9.0) for i in range(10)]

        def wc_half(z):
            t = clamp((z_v - z) / max(1e-4, z_v - wc_bottom))
            base = 0.038 * wf if style != "waistcoat_shirt" else 0.050 * wf
            return 0.004 + base * smoothstep(0.0, 0.28, t) - 0.004 * smoothstep(0.65, 1.0, t) * wf

        lv, lf = _front_panel(m, wzs, wc_half, 0.0075, ex, ey, 6)
        shell.extend(lv, lf, "waistcoat")
        wc_cols.append((wzs, wc_half, 0.0075))

        # Lapels (tailored notch look) or narrow waistcoat neckline binding.
        if style == "waistcoat_shirt":
            for side in (-1, 1):
                pts, widths = [], []
                for i in range(8):
                    t = i / 7.0
                    z = lerp(top_z + 0.005 * s, z_v - 0.006 * s, t)
                    xc = side * (shirt_half(z) + 0.004 * s)
                    y = torso_front_y(m, xc, z, ex, ey) - 0.013
                    pts.append((xc, y, z))
                    widths.append(0.012 * s)
                lv, lf = ribbon_along(pts, widths)
                shell.extend(lv, lf, "lapel")
        else:
            for side in (-1, 1):
                pts, widths = [], []
                for i in range(8):
                    t = i / 7.0
                    z = lerp(top_z + 0.008 * s, z_v - 0.012 * s, t)
                    xc = side * lerp(0.076 * wf, 0.019, smoothstep(0.0, 1.0, t) ** 0.85)
                    y = torso_front_y(m, xc, z, ex, ey) - 0.011
                    pts.append((xc, y, z))
                    widths.append(lerp(0.046 * s, 0.020 * s, t))
                lv, lf = ribbon_along(pts, widths)
                shell.extend(lv, lf, "lapel")

        # Waistcoat buttons.
        n_buttons = 5 if style == "waistcoat_shirt" else 4
        for k in range(n_buttons):
            z = lerp(z_v - 0.030 * s, wc_bottom + 0.045 * s, k / (n_buttons - 1))
            y = torso_front_y(m, 0.0, z, ex, ey) - 0.004 - 0.009
            bv, bf = _button((0.0, y, z), 0.0068 * s, 0.005 * s)
            shell.extend(bv, bf, "accent")
        # Optional jacket pocket flaps on hip-level coats.
        if style in ("frock_coat", "tweed_suit"):
            depth = COAT_HEM[style]
            z_pf = lerp(torso_bottom, torso_top, 0.18 if depth > 0.15 else 0.27)
            for side in (-1, 1):
                x0, x1 = side * 0.068 * wf, side * 0.132 * wf
                if x0 > x1:
                    x0, x1 = x1, x0
                pts, widths = [], []
                for i in range(5):
                    u = i / 4.0
                    x = lerp(x0, x1, u)
                    zz = z_pf - 0.008 * s * math.sin(math.pi * u)
                    y = torso_front_y(m, x, zz, ex, ey) - 0.009
                    pts.append((x, y, zz))
                    widths.append(0.023 * s)
                # ribbon_along's perpendicular is vertical for an X-directed path.
                lv, lf = ribbon_along(pts, widths)
                shell.extend(lv, lf, "lapel")
    return shell, {"top_z": top_z, "v_bottom": v_bottom, "ex": ex, "ey": ey,
                   "torso_bottom": torso_bottom, "torso_top": torso_top}


def make_sleeves(m, style, preset):
    s = m["s"]
    rolled = style == "waistcoat_shirt"
    sleeve_mat = "shirt" if rolled else ("waistcoat" if style == "waistcoat_shirt" else "jacket")
    parts = []
    sleeve = Part("Sleeves", [], [], sleeve_mat)
    cuffs = Part("Cuffs", [], [], "shirt")
    def rounded_top(arm, pts, rad, ease0):
        """Prepend two shoulder-cap rings so the sleeve dome merges into the torso."""
        p0, p1 = pts[0], pts[1]
        d = [p1[k] - p0[k] for k in range(3)]
        dl = math.sqrt(sum(c * c for c in d)) or 1.0
        d = [c / dl for c in d]
        r0 = rad[0]
        pre_pts = [tuple(p0[k] - d[k] * (r0 + ease0) * k for k in range(3)) for k in (0.62, 0.34)]
        return pre_pts + list(pts), [r0 * 0.52, r0 * 0.88] + list(rad)

    for side in (-1, 1):
        arm = arm_centerline(m, side)
        shx, shz = m["shoulder_x"], m["shoulder_z"]
        if rolled:
            stations = (0.0, 0.08, 0.22, 0.40, 0.52, 0.62, 0.70)
            pts, rad = [], []
            for v in stations:
                p, r = arm_at_v(arm, v)
                ease = lerp(0.018, 0.016, v)
                pts.append(p)
                rad.append(r + ease)
            pts, rad = rounded_top(arm, pts, rad, 0.018)
            v, f = tube_loft(pts, rad, [r * 1.03 for r in rad], 12)
            sleeve.extend(v, f, "shirt")
            # Rounded deltoid mass for the shoulder.
            drad = (arm["radii"][0] + 0.018) * 1.16
            dv, df = ellipsoid((side * (shx - 0.010 * s), 0.008 * s, shz - 0.046 * s), (drad, drad * 1.06, drad * 1.04), 16, 8)
            sleeve.extend(dv, df, "shirt")
            # Rolled cuff band at the elbow.
            p0, r0 = arm_at_v(arm, 0.635)
            p1, r1 = arm_at_v(arm, 0.715)
            band = tube_loft(
                [tuple(lerp(p0[k], p1[k], t) for k in range(3)) for t in (0.0, 0.25, 0.55, 0.80)],
                [r0 + 0.026, r0 + 0.031, r1 + 0.031, r1 + 0.022],
                [(r0 + 0.026) * 1.03, (r0 + 0.031) * 1.03, (r1 + 0.031) * 1.03, (r1 + 0.022) * 1.03], 12,
            )
            cuffs.extend(band[0], band[1], "shirt")
        else:
            stations = (0.0, 0.08, 0.22, 0.40, 0.52, 0.64, 0.80, 0.925, 0.975)
            pts, rad = [], []
            for v in stations:
                p, r = arm_at_v(arm, v)
                ease = lerp(0.015, 0.013, v)
                pts.append(p)
                rad.append(r + ease)
            pts, rad = rounded_top(arm, pts, rad, 0.015)
            v, f = tube_loft(pts, rad, [r * 1.03 for r in rad], 12)
            sleeve.extend(v, f, "jacket")
            # Rounded deltoid mass covers the shoulder joint like a tailored sleeve head.
            drad = (arm["radii"][0] + 0.015) * 1.17
            dv, df = ellipsoid((side * (shx - 0.008 * s), 0.008 * s, shz - 0.046 * s),
                               (drad, drad * 1.08, drad * 1.06), 16, 8)
            sleeve.extend(dv, df, "jacket")
            # Shirt cuff peeking out between sleeve and hand.
            pts2, ra, rb = [], [], []
            for v in (0.925, 0.965, 1.0, 1.012):
                p, r = arm_at_v(arm, min(v, 1.0))
                pts2.append(p)
                ra.append(r + 0.014)
                rb.append((r + 0.014) * 1.03)
            cv, cf = tube_loft(pts2, ra, rb, 12)
            cuffs.extend(cv, cf, "shirt")
    parts.extend([sleeve, cuffs])
    return parts


def make_trousers(m):
    s = m["s"]
    part = Part("Trousers", [], [], "trousers")
    ease_list = (0.022, 0.022, 0.020, 0.018, 0.017, 0.016, 0.014, 0.012, 0.011)
    for side in (-1, 1):
        leg = leg_centerline(m, side)
        radii = [r + e * s for r, e in zip(leg["radii"], ease_list)]
        pts = list(leg["points"])
        # Extend the waistband slightly above the hip joint so it tucks under coats.
        top = pts[0]
        top_ring_pt = (top[0] * 0.96, top[1] + 0.002 * s, top[2] + 0.045 * s)
        pts = [top_ring_pt] + pts
        radii = [radii[0] - 0.004 * s] + radii
        v, f = tube_loft(pts, radii, [r * 1.04 for r in radii], 14)
        part.extend(v, f, "trousers")
    return part


def make_boots(m):
    s, ff = m["s"], m["foot_f"]
    part = Part("Boots", [], [], "boots")
    sole_h = 0.013 * s
    for side in (-1, 1):
        leg = leg_centerline(m, side)
        ax, ay, az = leg["ankle_x"], leg["points"][-1][1], leg["points"][-1][2]
        # Shaft from below the ankle up the lower calf.
        shaft_defs = (
            (az + 0.165 * s, 0.060, 0.061, 0.018 * s),
            (az + 0.105 * s, 0.056, 0.058, 0.017 * s),
            (az + 0.045 * s, 0.052, 0.056, 0.012 * s),
            (az - 0.015 * s, 0.051, 0.058, 0.000),
        )
        rings = []
        for z, rx, ry, oy in shaft_defs:
            k = s * (m["width_f"] ** 0.35) * (0.92 + 0.12 * ff)
            rings.append(ring_xy(side * ax, ay + oy, z, rx * k, ry * k, ry * k, 16, 2.2))
        v, f = loft(rings, True, True)
        part.extend(v, f, "boots")
        # Foot: swept rounded wedge from heel to toe, pointing -Y.
        cx = side * (ax + 0.004 * s)
        heel_y = 0.064 * ff * s + ay * 0.25
        toe_y = -0.176 * ff * s
        stations = (0.0, 0.16, 0.34, 0.55, 0.75, 0.90, 1.0)
        wprof = (0.036, 0.045, 0.052, 0.056, 0.054, 0.046, 0.028)
        hprof = (0.054, 0.062, 0.060, 0.052, 0.043, 0.033, 0.021)
        wk = s * (0.86 + 0.16 * m["width_f"]) * (0.90 + 0.18 * ff)
        hk = s * (0.92 + 0.10 * ff)
        frings = []
        for t, w, h in zip(stations, wprof, hprof):
            y = lerp(heel_y, toe_y, t)
            rz = h * hk
            # Raise the toe box slightly and keep the sole flat.
            lift = 0.004 * s * smoothstep(0.72, 1.0, t)
            frings.append(_ring_xz(cx, y, sole_h + rz + lift, w * wk, rz, 16, 2.5))
        v, f = loft(frings, True, True)
        part.extend(v, f, "boots")
        # Sole slab.
        srings = []
        for t in stations:
            y = lerp(heel_y + 0.004 * s, toe_y - 0.004 * s, t)
            w = lerp(0.036, 0.028, t) if t < 0.5 else lerp(0.056, 0.028, (t - 0.55) / 0.45)
            w = w * wk + 0.005 * s
            srings.append(_ring_xz(cx, y, sole_h, w, sole_h, 16, 3.5))
        v, f = loft(srings, True, True)
        part.extend(v, f, "sole")
    return part


def _neck_radii(m):
    s = m["s"]
    nrx = 0.052 * m["neck_f"] * (m["width_f"] ** 0.25)
    nry = 0.050 * m["neck_f"]
    return nrx, nry, s


def make_neckwear(m, style, colours):
    s = m["s"]
    nrx, nry, _ = _neck_radii(m)
    z_top = m["torso_top_z"]
    yc = 0.006 * s
    part = Part("Neckwear", [], [], "shirt")
    # Shirt collar band.
    crings = []
    for dz, grow in ((-0.020, 0.011), (0.000, 0.016), (0.015, 0.014), (0.027, 0.009)):
        k = 1.0 + 0.12 * smoothstep(0.0, 0.027, dz)
        crings.append(ring_xy(0.0, yc, z_top + dz * s, nrx * k + grow * s, nry * k + grow * s,
                              nry * k + grow * s, 18, 2.2))
    v, f = loft(crings, False, False)
    part.extend(v, f, "shirt")
    cravat = CRAVAT_STYLE[style]
    z0 = z_top + 0.010 * s
    y_front = yc - (nry + 0.022 * s)
    if cravat == "bow":
        kv, kf = ellipsoid((0.0, y_front - 0.008 * s, z0), (0.013 * s, 0.011 * s, 0.012 * s), 12, 6)
        part.extend(kv, kf, "cravat")
        for side in (-1, 1):
            wv, wf = ellipsoid((side * 0.031 * s, y_front - 0.002 * s, z0), (0.027 * s, 0.009 * s, 0.016 * s),
                               12, 6, (0.0, side * 0.16, side * 0.10))
            part.extend(wv, wf, "cravat")
    elif cravat == "ascot":
        kv, kf = ellipsoid((0.0, y_front - 0.010 * s, z0 + 0.001 * s), (0.018 * s, 0.012 * s, 0.015 * s), 12, 6)
        part.extend(kv, kf, "cravat")
        # Silk puff hanging into the shirt V.
        stations = ((z0 - 0.004 * s, 0.014, 0.011), (z0 - 0.026 * s, 0.026, 0.011),
                    (z0 - 0.050 * s, 0.022, 0.009), (z0 - 0.074 * s, 0.009, 0.005))
        rings = []
        for z, rx, ry in stations:
            y = torso_front_y(m, 0.0, z, 0.022, 0.024) - 0.024 - 0.010
            rings.append(ring_xy(0.0, y, z, rx * s, ry * s, ry * s, 12, 2.0))
        v, f = loft(rings, True, True)
        part.extend(v, f, "cravat")
    else:  # scarf
        zc = z_top + 0.020 * s
        srings = []
        for dz, grow in ((-0.030, 0.020), (-0.010, 0.034), (0.018, 0.036), (0.040, 0.024)):
            k = 1.0 + 0.10 * smoothstep(-0.030, 0.040, dz)
            srings.append(ring_xy(0.0, yc, zc + dz * s, nrx * k + grow * s, nry * k + grow * s,
                                  nry * k + grow * s, 18, 2.15))
        v, f = loft(srings, True, True)
        part.extend(v, f, "cravat")
        # Hanging tail on the chest.
        tail = []
        for i in range(6):
            t = i / 5.0
            z = lerp(z_top - 0.040 * s, z_top - 0.200 * s, t)
            y = torso_front_y(m, 0.032 * s, z, 0.022, 0.024) - 0.024
            tail.append((0.032 * s - 0.010 * s * t, y, z))
        v, f = ribbon_along(tail, [0.050 * s] * 6)
        part.extend(v, f, "cravat")
    return part
