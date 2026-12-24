"""Procedural editorial beauty plates for the fictional salon "Abundance Makeover".

Pillow + NumPy only. Deterministic. Writes five 1080x1920 PNGs to assets/ad_scene/.

Pipeline: supersampled masks -> distance-field / height-field normals -> lighting in
linear light -> alpha compositing -> bloom, tone curve, grade, vignette, grain.
"""
from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SS = 2  # supersampling for edges and strands
OUT = Path(__file__).resolve().parents[1] / "assets" / "ad_scene"
F32 = np.float32
YY, XX = np.mgrid[0:H, 0:W].astype(F32)


# ---------------------------------------------------------------- colour / maths
def lin(h):
    """sRGB hex -> linear RGB."""
    h = h.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], F32)
    return c ** 2.2


ESPRESSO, ESPRESSO2 = lin("#120C0A"), lin("#241713")
RUST, TERRA = lin("#8E4A33"), lin("#B5603F")
CREAM, IVORY = lin("#EAD9C2"), lin("#F5EEDD")
GOLD, GOLDL = lin("#D6A84E"), lin("#F3D28A")
OLIVE, SAGE = lin("#4E5B45"), lin("#7C8C6A")


def clip01(a):
    return np.clip(a, 0.0, 1.0)


def smooth(a, b, x):
    t = clip01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t, F32)
    if t.ndim == 2:
        t = t[..., None]
    return a + (b - a) * t


def fill(c):
    return np.ones((H, W, 3), F32) * np.asarray(c, F32)


def over(dst, col, a):
    """Alpha-composite colour (array or constant) over dst, in place."""
    dst += (col - dst) * clip01(a)[..., None]
    return dst


def add(dst, col, a):
    dst += np.asarray(col, F32) * a[..., None]
    return dst


def mul(dst, col, a):
    """Multiply-darken dst toward col by amount a."""
    dst *= 1 - clip01(a)[..., None] * (1 - np.asarray(col, F32))
    return dst


# ---------------------------------------------------------------- resampling / blur
def resize(a, w, h, mode=Image.BILINEAR):
    return np.asarray(Image.fromarray(np.ascontiguousarray(a, F32), "F").resize((w, h), mode), F32)


def _box(a, r, axis):
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    k = 2 * r + 1
    if axis == 0:
        return ((c[k:k + n] - c[:n]) / k).astype(F32)
    return ((c[:, k:k + n] - c[:, :n]) / k).astype(F32)


def blur(a, sigma):
    """Fast gaussian approximation (3 box passes, downsampled for large radii)."""
    if sigma < 0.4:
        return a
    if a.ndim == 3:
        return np.dstack([blur(a[..., i], sigma) for i in range(a.shape[2])])
    h, w = a.shape
    f = max(1, int(sigma // 3))
    s = resize(a, max(1, w // f), max(1, h // f), Image.BOX) if f > 1 else a.astype(F32)
    r = max(1, int(round((math.sqrt(4 * (sigma / f) ** 2 + 1) - 1) / 2)))
    for _ in range(3):
        s = _box(_box(s, r, 0), r, 1)
    return resize(s, w, h, Image.BICUBIC) if f > 1 else s


def shift(a, dx, dy):
    """Translate with edge clamping."""
    dx, dy = int(round(dx)), int(round(dy))
    ys = np.clip(np.arange(a.shape[0]) - dy, 0, a.shape[0] - 1)
    xs = np.clip(np.arange(a.shape[1]) - dx, 0, a.shape[1] - 1)
    return a[ys][:, xs]


# ---------------------------------------------------------------- noise
def noise(seed, cell, cellx=None, w=W, h=H):
    """Smooth value noise in [0,1]; cell = feature size in px (cellx for anisotropy)."""
    cx = cellx or cell
    rng = np.random.default_rng(seed)
    gw, gh = int(w / cx) + 4, int(h / cell) + 4
    g = rng.random((gh, gw)).astype(F32)
    big = resize(g, max(w, int(gw * cx)), max(h, int(gh * cell)), Image.BICUBIC)
    return big[:h, :w]


def fbm(seed, cell, octaves=4, cellx=None):
    out, amp, tot = 0, 1.0, 0.0
    for i in range(octaves):
        out = out + amp * noise(seed + i * 31, max(1.0, cell / 2 ** i),
                                max(1.0, cellx / 2 ** i) if cellx else None)
        tot += amp
        amp *= 0.55
    return out / tot


# ---------------------------------------------------------------- shapes
def spline(pts, closed=True, n=16):
    """Catmull-Rom spline through control points."""
    p = np.array(pts, F32)
    if closed:
        p = np.vstack([p[-1], p, p[0], p[1]])
    else:
        p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False, dtype=F32)[:, None]
    seg = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        seg.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                          + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        seg.append(p[-2][None])
    return np.vstack(seg)


def mask(pts, soft=0.0):
    im = Image.new("L", (W * SS, H * SS), 0)
    ImageDraw.Draw(im).polygon([(float(x) * SS, float(y) * SS) for x, y in pts], fill=255)
    m = np.asarray(im.resize((W, H), Image.BOX), F32) / 255
    return blur(m, soft) if soft else m


def blob(pts, soft=0.0):
    return mask(spline(pts), soft)


def stroke(pts, width, soft=0.0, taper=False):
    im = Image.new("L", (W * SS, H * SS), 0)
    d = ImageDraw.Draw(im)
    n = len(pts) - 1
    for i in range(n):
        k = math.sin(math.pi * (i + 0.5) / n) ** 0.6 if taper else 1.0
        a, b = pts[i], pts[i + 1]
        d.line([(a[0] * SS, a[1] * SS), (b[0] * SS, b[1] * SS)], fill=255,
               width=max(1, int(round(width * SS * k))))
    m = np.asarray(im.resize((W, H), Image.BOX), F32) / 255
    return blur(m, soft) if soft else m


def ell(cx, cy, rx, ry, ang=0.0, soft=1.0):
    """Anti-aliased ellipse mask, soft = edge width in px."""
    c, s = math.cos(ang), math.sin(ang)
    x, y = XX - cx, YY - cy
    u, v = (x * c + y * s) / rx, (-x * s + y * c) / ry
    d = (np.sqrt(u * u + v * v) - 1) * min(rx, ry)
    return clip01(0.5 - d / max(soft, 1e-3))


def gauss(cx, cy, rx, ry, ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    x, y = XX - cx, YY - cy
    u, v = (x * c + y * s) / rx, (-x * s + y * c) / ry
    return np.exp(-(u * u + v * v)).astype(F32)


def sdf_inside(pts, m, step=3):
    """Inward distance (px) from a polygon boundary, computed on a coarse grid."""
    p = np.asarray(pts, F32)
    q = np.roll(p, -1, axis=0)
    x0, y0 = np.maximum(p.min(0) - 4, 0)
    x1, y1 = np.minimum(p.max(0) + 4, [W - 1, H - 1])
    gx, gy = np.arange(x0, x1 + step, step, dtype=F32), np.arange(y0, y1 + step, step, dtype=F32)
    X, Y = np.meshgrid(gx, gy)
    d2 = np.full(X.shape, 1e12, F32)
    for (ax, ay), (bx, by) in zip(p, q):
        # edges lying on the frame border are not real silhouette edges
        if (ay >= H - 2 and by >= H - 2) or (ax >= W - 2 and bx >= W - 2) or (ax <= 1 and bx <= 1):
            continue
        ex, ey = bx - ax, by - ay
        t = clip01(((X - ax) * ex + (Y - ay) * ey) / (ex * ex + ey * ey + 1e-6))
        d2 = np.minimum(d2, (X - ax - t * ex) ** 2 + (Y - ay - t * ey) ** 2)
    d = np.sqrt(d2)
    big = resize(d, len(gx) * step, len(gy) * step, Image.BICUBIC)
    out = np.zeros((H, W), F32)
    ix, iy = int(x0), int(y0)
    h, w = min(big.shape[0], H - iy), min(big.shape[1], W - ix)
    out[iy:iy + h, ix:ix + w] = big[:h, :w]
    return out * (m > 0.01)


def dome(d, radius, depth=1.0):
    """Turn a distance field into a rounded height field."""
    t = clip01(d / radius)
    return np.sqrt(clip01(1 - (1 - t) ** 2)) * radius * depth


# ---------------------------------------------------------------- lighting
def normals(height, k=1.0):
    gy, gx = np.gradient(height)
    n = np.dstack([-gx * k, -gy * k, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n.astype(F32)


def unit(v):
    v = np.array(v, F32)
    return v / np.linalg.norm(v)


def ndl(n, l, wrap=0.0):
    return clip01((n @ unit(l) + wrap) / (1 + wrap))


def spec(n, l, power):
    half = unit(unit(l) + np.array([0, 0, 1], F32))
    return clip01(n @ half) ** power


KEY = (-0.75, -0.55, 0.45)   # window: upper left, toward viewer


def lit(albedo, n, key=1.3, amb=0.25, keycol=(1.0, 0.84, 0.66), fillcol=(0.55, 0.42, 0.38),
        l=KEY, wrap=0.15):
    light = (ndl(n, l, wrap)[..., None] * np.array(keycol, F32) * key
             + (ndl(n, (0.8, 0.1, 0.6), 0.3)[..., None] + 0.6) * np.array(fillcol, F32) * amb)
    return albedo * light


def environment(rx, ry):
    """Studio environment sampled by reflection direction: window left, warm room, dark floor."""
    base = mix(lin("#8a6a50") * 0.9, lin("#140c09"), smooth(-0.15, 0.55, ry))
    base = mix(base, lin("#f3dcb8") * 1.1, smooth(0.2, 0.9, -ry))
    win = smooth(-0.95, -0.8, rx) * smooth(-0.42, -0.55, rx) * smooth(0.55, 0.2, ry)
    strip = np.exp(-((rx - 0.62) / 0.08) ** 2) * smooth(0.5, 0.0, ry)
    return (base + win[..., None] * np.array([2.8, 2.3, 1.7], F32)
            + strip[..., None] * np.array([1.1, 0.8, 0.5], F32)).astype(F32)


def metal(n, tint):
    rx, ry = 2 * n[..., 2] * n[..., 0], 2 * n[..., 2] * n[..., 1]
    return environment(rx, ry) * tint + (spec(n, KEY, 90) * 1.6)[..., None] * GOLDL


# ---------------------------------------------------------------- surfaces of revolution
def revolve(cx, profile, base_k=0.22):
    """profile = [(y, radius), ...] top to bottom. Returns mask, u, v-normal."""
    ys, rs = zip(*profile)
    r = np.interp(YY[:, 0], ys, rs).astype(F32)
    dr = np.gradient(r).astype(F32)
    r2, dr2 = r[:, None], dr[:, None]
    u = (XX - cx) / np.maximum(r2, 1e-3)
    m = clip01(r2 - np.abs(XX - cx) + 0.5) * ((YY >= ys[0]) & (YY <= ys[-1]))
    # rounded (elliptical) bottom edge
    rb = rs[-1]
    low = ell(cx, ys[-1], rb, max(1.0, rb * base_k)) * (YY > ys[-1])
    m = np.maximum(m, low)
    uu = np.clip(u, -0.999, 0.999)
    nz = np.sqrt(1 - uu * uu)
    ny = np.broadcast_to(-np.clip(dr2, -3, 3), uu.shape)
    n = np.dstack([uu, ny * nz, nz])
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-6
    return m.astype(F32), uu, n.astype(F32)


def cast_shadow(img, m, base_y, kx=0.9, ky=-0.28, strength=0.7):
    """Project a silhouette onto the ground away from the window; softens with distance."""
    # inverse map output (x,y) -> source: source height h = (y-base)/ky
    im = Image.fromarray((clip01(m) * 255).astype(np.uint8))
    a, b, c = 1, -kx / ky, kx / ky * base_y
    d, e, f = 0, -1 / ky, base_y * (1 + 1 / ky)
    s = np.asarray(im.transform((W, H), Image.AFFINE, (a, b, c, d, e, f), Image.BILINEAR), F32) / 255
    s *= (ky * (YY - base_y) >= 0)
    far = clip01(np.abs(YY - base_y) / 260)
    s = mix(blur(s, 5)[..., None], blur(s, 28)[..., None], far)[..., 0]
    mul(img, lin("#4a2a1e"), s * strength * (1 - far * 0.35))
    contact = blur(m * smooth(base_y - 45, base_y, YY), 12)
    mul(img, lin("#24130c"), clip01(shift(contact, 6, 14) * 1.3))


# ---------------------------------------------------------------- hair
def catmull_resample(pts, k):
    s = spline(pts, closed=False, n=24)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]
    t = np.linspace(0, d[-1], k)
    return np.c_[np.interp(t, d, s[:, 0]), np.interp(t, d, s[:, 1])].astype(F32)


def hair(img, guide_pairs, seed, count, light=(-0.7, -0.7), base="#2a1710", shine="#c9874a",
         amp=13.0, waves=3.2, width=1.4, alpha=0.85, glow=0.0, clumps=26):
    """Draw strands interpolated between pairs of guide curves, with a wavy sheen."""
    rng = np.random.default_rng(seed)
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    k = 56
    t = np.linspace(0, 1, k, dtype=F32)
    cb = np.array([int(base[i:i + 2], 16) for i in (1, 3, 5)], F32)
    cs = np.array([int(shine[i:i + 2], 16) for i in (1, 3, 5)], F32)
    L = unit((light[0], light[1], 0))[:2]
    for gi, (ga, gb) in enumerate(guide_pairs):
        A, B = catmull_resample(ga, k), catmull_resample(gb, k)
        # clump parameters make neighbouring strands move together
        cph = rng.uniform(-0.7, 0.7, clumps)
        cbr = rng.uniform(0.55, 1.45, clumps)
        for _ in range(count):
            w = rng.random()
            c = min(clumps - 1, int(w * clumps))
            cen = (c + 0.5) / clumps
            wk = (w + (cen - w) * t * 0.55)[:, None]
            P = A + (B - A) * wk
            tan = np.gradient(P, axis=0)
            tan /= np.linalg.norm(tan, axis=1, keepdims=True) + 1e-6
            nor = np.c_[-tan[:, 1], tan[:, 0]]
            phase = t * waves * 2 * math.pi + cph[c] + w * 2.2 + gi + rng.normal(0, 0.12)
            off = np.sin(phase) * amp * smooth(0.0, 0.3, t) + rng.normal(0, 2.0) * (0.3 + t)
            P = P + nor * off[:, None]
            # anisotropic sheen: bright where the wave faces the light
            face = np.abs(nor @ L)
            band = np.clip(np.cos(phase - 0.9), 0, 1) ** 4 * (0.35 + 0.65 * face)
            br = cbr[c] * rng.uniform(0.75, 1.25)
            col = cb * br + (cs - cb) * np.clip(band * br * rng.uniform(0.2, 0.95) + glow, 0, 1)[:, None]
            col = np.clip(col, 0, 255).astype(np.uint8)
            fl = rng.random() < 0.025  # fly-away strands
            if fl:
                P = P + nor * (np.sin(phase * 1.7) * amp * 1.6 * t)[:, None]
            a = int(255 * alpha * (0.45 if fl else rng.uniform(0.55, 1.0)))
            wd = max(1, int(round(width * SS * rng.uniform(0.5, 1.2))))
            Q = P * SS
            for i in range(0, k - 1):
                tip = 1.0 if i < k * 0.8 else max(0.15, (k - 1 - i) / (k * 0.2))
                d.line([(float(Q[i, 0]), float(Q[i, 1])), (float(Q[i + 1, 0]), float(Q[i + 1, 1]))],
                       fill=(int(col[i, 0]), int(col[i, 1]), int(col[i, 2]), int(a * tip)), width=wd)
    arr = np.asarray(layer.convert("RGBa").resize((W, H), Image.BOX), F32) / 255
    al = arr[..., 3]
    rgb = clip01(arr[..., :3] / np.maximum(al, 1e-4)[..., None]) ** 2.2
    over(img, rgb, al)
    return al


# ---------------------------------------------------------------- materials
def cloth(img, m, color, folds, seed, sheen=0.25, weave=0.07, bulk=None):
    """folds: list of (control points, width, height). Negative height = crease."""
    h = np.zeros((H, W), F32)
    for pts, wd, ht in folds:
        r = stroke(spline(pts, closed=False), wd, soft=wd * 0.42, taper=True)
        h += r * ht / max(r.max(), 1e-3)
    h += (fbm(seed, 130, 3) - 0.5) * 16
    if bulk is not None:
        h += bulk
    n = normals(h, 1.25)
    ao = clip01(1 - (blur(h, 22) - h) / 45)
    c = lit(np.asarray(color, F32), n, key=1.25, amb=0.32) * (0.45 + 0.55 * ao)[..., None]
    c += (spec(n, KEY, 16) * sheen)[..., None] * mix(np.asarray(color, F32), IVORY, 0.55)
    if weave:
        g = (noise(seed + 7, 2.4, 14) + noise(seed + 8, 14, 2.4) - 1) * weave
        c *= (1 + g)[..., None]
    over(img, c, m)


def travertine(seed):
    """Albedo + pore map of honed travertine with horizontal bedding."""
    bed = fbm(seed, 34, 5, cellx=170)
    cloud = fbm(seed + 50, 210, 4)
    col = mix(lin("#c4a988"), lin("#e0ccae"), smooth(0.28, 0.74, bed))
    col = mix(col, lin("#a57c5c"), smooth(0.56, 0.74, cloud) * 0.55)
    pores = smooth(0.73, 0.83, fbm(seed + 90, 7, 3, cellx=13)) * smooth(0.4, 0.65, bed)
    col = mix(col, lin("#6e4c35"), pores * 0.8)
    col *= (1 + (noise(seed + 3, 2) - 0.5) * 0.12)[..., None]
    col = mix(col, col * 0.78, np.clip(1 - np.abs(fbm(seed + 70, 110, 5, cellx=190) - 0.5) * 34, 0, 1) * 0.4)
    col += clip01(shift(pores, 0, 2) - pores)[..., None] * 0.18
    return col.astype(F32)


def leaf(img, bx, by, ang, ln, wd, color, seed, soft=0.6):
    c, s = math.cos(ang), math.sin(ang)

    def tr(u, v):
        return (bx + u * c - v * s, by + u * s + v * c)

    pts = [tr(0, 0), tr(ln * .2, -wd * .8), tr(ln * .55, -wd), tr(ln * .85, -wd * .6),
           tr(ln * 1.04, 0), tr(ln * .82, wd * .65), tr(ln * .5, wd), tr(ln * .18, wd * .7)]
    m = mask(spline(pts, n=8), soft)
    x, y = XX - bx, YY - by
    v = (-x * s + y * c) / max(wd, 1)
    u = (x * c + y * s) / max(ln, 1)
    cup = np.clip(v, -1.2, 1.2) * 0.55
    n = np.dstack([-s * cup, c * cup, np.ones_like(cup)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rng = np.random.default_rng(seed)
    base = np.asarray(color, F32) * rng.uniform(0.75, 1.25)
    col = lit(base, n.astype(F32), key=1.35, amb=0.45)
    col += (spec(n, KEY, 14) * 0.10)[..., None]
    rib = np.exp(-(v * 11) ** 2) * (u < 0.92)
    veins = np.exp(-((((u - np.abs(v) * 0.22) * 6) % 1 - 0.5) * 9) ** 2) * (np.abs(v) < 0.8) * 0.35
    col = mix(col, col * 1.7 + 0.02, clip01(rib * 0.8 + veins * 0.5))
    over(img, col, m)
    return m


def sprig(img, stem, seed, size=60, shadow=True):
    """Eucalyptus sprig: curved stem with paired round leaves."""
    rng = np.random.default_rng(seed)
    s = catmull_resample(stem, 60)
    sm = stroke(s, size * 0.09, 0.5)
    leaves = []
    for i, k in enumerate(range(6, 60, 6)):
        t = s[min(k + 1, 59)] - s[k - 1]
        a = math.atan2(t[1], t[0])
        sz = size * (1.0 - 0.45 * k / 60) * rng.uniform(0.85, 1.15)
        for side in (-1, 1):
            leaves.append((s[k][0], s[k][1], a + side * rng.uniform(0.7, 1.35), sz * 1.3, sz * 0.55))
    if shadow:
        sh = sm.copy()
        for x, y, a, ln, wd in leaves:
            sh = np.maximum(sh, ell(x + math.cos(a) * ln / 2, y + math.sin(a) * ln / 2, ln / 2, wd, a))
        mul(img, lin("#4a2a1e"), blur(shift(sh, size * .55, size * .35), 9) * 0.65)
    over(img, fill(lin("#5a4a30")), sm)
    cols = [lin("#7C8C6A"), lin("#4E5B45"), lin("#66795c")]
    for i, (x, y, a, ln, wd) in enumerate(leaves):
        leaf(img, x, y, a, ln, wd, cols[rng.integers(3)], seed + i)


def brass_dish(img, cx, cy, rx, ry, depth, oil=True, ceramic=None):
    """Bowl seen from above at an angle: outer body, rim, inner wall, liquid."""
    ys = np.linspace(cy, cy + depth, 14)
    prof = [(y, rx * math.sqrt(max(0.14, 1 - 0.86 * ((y - cy) / depth) ** 2))) for y in ys]
    body, _, n = revolve(cx, prof, base_k=ry / rx)
    body = np.maximum(body * (YY >= cy), ell(cx, cy, rx, ry))
    cast_shadow(img, body, cy + depth + ry * 0.3)
    if ceramic is None:
        outer = metal(n, GOLD)
    else:
        outer = lit(ceramic, n, amb=0.35) + (spec(n, KEY, 60) * 0.7)[..., None]
        outer *= (1 + (noise(41, 3) - .5) * .18)[..., None]
    over(img, outer, body)
    top = ell(cx, cy, rx, ry)
    rim = metal(n, GOLDL) if ceramic is None else lit(ceramic * 1.35, n, amb=0.5)
    u, v = (XX - cx) / rx, (YY - cy) / ry
    rimcol = rim * 0.4 + environment(u * 0.9, v * 0.7 - 0.3) * (GOLDL if ceramic is None else ceramic * 1.4) * 0.6
    over(img, rimcol, top)
    inner = ell(cx, cy + ry * 0.03, rx * 0.91, ry * 0.88)
    ni = np.dstack([-np.clip(u, -1, 1) * 0.8, -np.clip(v, -1, 1) * 0.6, np.ones_like(u) * 0.6])
    ni = (ni / np.linalg.norm(ni, axis=2, keepdims=True)).astype(F32)
    wall = metal(ni, GOLD * 0.8) if ceramic is None else lit(ceramic, ni, amb=0.3)
    over(img, wall, inner)
    if oil:
        liq = ell(cx, cy + ry * 0.2, rx * 0.8, ry * 0.68) * inner
        g = gauss(cx + rx * 0.3, cy + ry * 0.4, rx * 0.45, ry * 0.45)
        col = mix(lin("#6a3608"), lin("#f0a82c"), g)
        col += (environment(u * 0.7 - 0.1, v * 0.8 - 0.35) * 0.12)
        col += (gauss(cx - rx * 0.34, cy + ry * 0.02, rx * 0.16, ry * 0.07, -0.2) * 1.3)[..., None] * IVORY
        over(img, col, liq)
    add(img, GOLDL * 1.3, clip01(top - ell(cx, cy - 2.5, rx - 3, ry - 2)) * 0.55)
    return body


def drop(img, x, y, r):
    """Oil bead: shadow, amber lens, caustic on the far side, specular point."""
    mul(img, lin("#3a1f10"), blur(ell(x + r * .45, y + r * .4, r * 1.05, r * .85), r * .25) * .75)
    m = ell(x, y, r, r * 0.86)
    caustic = gauss(x + r * .35, y + r * .35, r * .5, r * .4)
    col = mix(lin("#7a3f0a"), lin("#ffc24a") * 1.3, caustic)
    over(img, col, m * 0.94)
    add(img, IVORY * 2.0, gauss(x - r * .38, y - r * .38, r * .17, r * .13) * m)


# ---------------------------------------------------------------- atmosphere / post
def bokeh(img, seed, n, box, radius, colors, strength=0.4, soft=4):
    rng = np.random.default_rng(seed)
    layer = np.zeros_like(img)
    for _ in range(n):
        x, y = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
        r = rng.uniform(*radius)
        d = ell(x, y, r, r, soft=soft)
        layer += d[..., None] * np.asarray(colors[rng.integers(len(colors))], F32) * rng.uniform(.3, 1)
    img += layer * strength


def steam(img, x, y0, height, seed, strength=0.2):
    rise = clip01((y0 - YY) / height)
    wob = (fbm(seed, 150, 3) - 0.5) * 230
    acc = np.zeros((H, W), F32)
    for i, off in enumerate((-55, 0, 48)):
        cx = x + off + wob * rise * 1.6 + np.sin(rise * 7 + i * 2) * 35 * rise
        acc += np.exp(-((XX - cx) / (10 + 55 * rise)) ** 2)
    acc *= smooth(0.0, 0.2, rise) * smooth(1.0, 0.35, rise) * smooth(0.3, 0.75, fbm(seed + 9, 70, 4))
    add(img, IVORY, blur(acc, 4) * strength)


def shafts(img, seed, angle, strength, origin_x=0):
    """Volumetric window light: streaks along one direction."""
    c, s = math.cos(angle), math.sin(angle)
    u = (XX - origin_x) * s - YY * c
    rng = np.random.default_rng(seed)
    acc = np.zeros((H, W), F32)
    for _ in range(9):
        cen, wd = rng.uniform(-900, 900), rng.uniform(18, 110)
        acc += np.exp(-((u - cen) / wd) ** 2) * rng.uniform(.25, 1)
    acc *= smooth(1500, 0, XX + YY * 0.4) * (0.7 + 0.6 * fbm(seed + 1, 240, 3))
    add(img, lin("#ffd9a0"), blur(acc, 9) * strength)


def finish(img, seed, bloom=0.22, vig=0.42, grain=0.022, exposure=1.0):
    img = np.maximum(img * exposure, 0)
    hi = np.maximum(img - 0.62, 0)
    img += blur(hi, 14) * bloom + blur(hi, 48) * bloom * np.array([1.0, 0.55, 0.3], F32)
    # filmic shoulder: linear below the knee, soft roll-off above
    k = 0.6
    img = np.where(img < k, img, k + (1 - k) * (1 - np.exp(-(img - k) / (1 - k))))
    s = clip01(img) ** (1 / 2.2)
    s = s + 0.22 * (s * s * (3 - 2 * s) - s)  # gentle S-curve
    lum = (s @ np.array([0.2126, 0.7152, 0.0722], F32))[..., None]
    s += (1 - lum) ** 3 * np.array([0.016, 0.004, -0.004], F32)   # warm-brown shadows
    s += lum ** 2 * np.array([0.012, 0.004, -0.018], F32)         # golden highlights
    s = lum * 0.04 + s * 0.96
    r = np.sqrt(((XX - W / 2) / (W * 0.78)) ** 2 + ((YY - H / 2) / (H * 0.68)) ** 2)
    s *= (1 - vig * smooth(0.45, 1.25, r))[..., None]
    for ch, z in ((0, 1.0032), (1, 1.0016)):  # subtle lateral chromatic aberration
        im = Image.fromarray(np.ascontiguousarray(s[..., ch]), "F")
        s[..., ch] = np.asarray(im.transform((W, H), Image.AFFINE,
                                             (1 / z, 0, W / 2 * (1 - 1 / z), 0, 1 / z, H / 2 * (1 - 1 / z)),
                                             Image.BILINEAR), F32)
    rng = np.random.default_rng(seed)
    g = rng.standard_normal((H, W)).astype(F32)
    g = 0.6 * g + 0.8 * resize(rng.standard_normal((H // 2, W // 2)).astype(F32), W, H)
    s += (g * grain * (1.1 - lum[..., 0] * 0.7))[..., None]
    s += rng.random((H, W, 1)).astype(F32) / 255 - 0.5 / 255  # dither
    return Image.fromarray((clip01(s) * 255 + 0.5).astype(np.uint8), "RGB")


# ================================================================ SCENE 1
def hero_portrait():
    img = fill(ESPRESSO)
    add(img, lin("#5a2c18"), gauss(250, 780, 520, 700) * 0.55)
    add(img, lin("#3a2015"), gauss(950, 1500, 420, 520) * 0.45)
    img *= (0.82 + 0.36 * blur(fbm(3, 260, 3), 8))[..., None]

    # back hair mass behind the head
    back = [(470, 590), (610, 500), (800, 525), (945, 660), (975, 850), (940, 1010),
            (1020, 1190), (1060, 1420), (940, 1590), (720, 1450), (660, 1200), (620, 800)]
    over(img, fill(lin("#160b07")), blob(back, 14))
    hair(img, [([(600, 560), (850, 650), (870, 900), (880, 1150), (1000, 1420), (920, 1640)],
                [(640, 640), (740, 800), (730, 1000), (780, 1200), (740, 1380), (780, 1600)]),
               ([(560, 545), (780, 540), (940, 700), (940, 940), (1000, 1180), (1040, 1420), (960, 1640)],
                [(620, 600), (800, 660), (860, 880), (850, 1100), (920, 1300), (880, 1500), (900, 1650)])],
         11, 1500, amp=34, waves=2.6, clumps=16, base="#24130c", shine="#8a5230")

    # ---- skin: head, neck, shoulder in one silhouette (profile facing the window)
    pts = [(585, 565), (500, 610), (444, 682), (423, 750), (418, 800), (432, 833), (415, 868),
           (385, 915), (362, 950), (366, 968), (388, 977), (413, 984), (409, 1003), (398, 1022),
           (415, 1041), (404, 1062), (410, 1078), (429, 1094), (428, 1108), (415, 1138), (420, 1166),
           (447, 1188), (505, 1201), (557, 1217), (578, 1256), (584, 1320), (566, 1390),
           (510, 1460), (430, 1545), (360, 1660), (320, 1800), (300, 1919), (1079, 1919),
           (1079, 1600), (1000, 1520), (870, 1440), (790, 1350), (765, 1220), (800, 1080),
           (850, 920), (835, 720), (730, 590)]
    sil = spline(pts, n=5)
    m = mask(sil)
    d = sdf_inside(sil, m)
    h = blur(dome(d, 170, 0.85), 7)

    def bump(cx, cy, rx, ry, a, ang=0.0):
        nonlocal h
        h = h + gauss(cx, cy, rx, ry, ang) * a

    bump(550, 965, 88, 76, 34, -0.4)    # cheekbone
    bump(500, 1070, 60, 55, -9)         # under-cheek
    bump(478, 852, 48, 34, -25)         # eye socket
    bump(482, 858, 34, 17, 14, -0.08)   # closed eyeball
    bump(476, 800, 75, 24, 13, -0.15)   # brow ridge
    bump(392, 945, 34, 17, 17, -0.6)    # nose tip
    bump(425, 898, 20, 55, 13, 0.6)     # nose bridge
    bump(421, 960, 17, 13, 11)          # nostril wing
    bump(455, 978, 12, 42, -7, 0.7)     # nasolabial fold
    bump(421, 1023, 27, 13, 13, -0.3)   # upper lip
    bump(427, 1062, 28, 15, 14)         # lower lip
    bump(440, 1098, 34, 11, -9)         # under lip
    bump(450, 1148, 40, 34, 15)         # chin
    bump(585, 1228, 130, 30, -36, -0.12)  # jaw shadow crease
    bump(665, 1310, 34, 150, 14, -0.4)  # neck tendon
    bump(585, 1520, 160, 17, 15, -0.55)  # clavicle
    bump(590, 1565, 170, 28, -9, -0.55)
    n = normals(h, 1.0)
    n_soft = normals(blur(h, 9), 1.0)    # subsurface: red light scatters further

    skin = fill(lin("#a9745a"))
    skin = mix(skin, lin("#9c5a4a"), clip01(gauss(535, 985, 90, 70) * .55 + gauss(388, 950, 34, 28) * .6))
    skin = mix(skin, lin("#8a5038"), clip01(gauss(480, 850, 55, 33) * .5 + gauss(760, 1500, 300, 400) * .25))
    mott = (fbm(5, 34, 3) - .5) * .17 + (noise(6, 3) - .5) * .09
    skin *= (1 + mott)[..., None]
    L = (-0.85, -0.38, 0.36)
    diff = np.dstack([ndl(n_soft, L, .42), ndl(n, L, .24), ndl(n, L, .18)])
    col = skin * (diff * np.array([1.22, 1.08, .92], F32) + np.array([.13, .095, .09], F32))
    col += skin * (ndl(n, (0.9, 0.2, 0.25))[..., None] * np.array([.30, .14, .08], F32))
    terminator = np.exp(-((n_soft @ unit(L) - .02) / .24) ** 2)
    col += (terminator * .045)[..., None] * np.array([1.0, .18, .08], F32)
    sheen = spec(n, L, 24) * .055 + spec(n, L, 80) * .035
    col += (sheen * (0.7 + 0.6 * noise(8, 3)))[..., None] * lin("#ffd8b0")
    # soft shading toward the back of the head / lower body
    col *= mix(1.0, 0.45, smooth(600, 930, XX + (YY - 900) * 0.1))
    col *= mix(1.0, 0.55, smooth(1450, 1900, YY))
    mul(col, lin("#5a2a1c"), blur(stroke(spline([(452, 1192), (530, 1214), (620, 1180), (720, 1070)], False), 48), 20) * .85)
    over(img, col, m)

    # ---- lips
    up = blob([(411, 1002), (400, 1018), (399, 1027), (414, 1039), (452, 1043), (440, 1030), (424, 1018), (420, 1006)], 1.6) * m
    lo = blob([(414, 1043), (405, 1055), (405, 1068), (414, 1079), (433, 1077), (449, 1056), (455, 1045), (434, 1045)], 2.0) * m
    lum = (col @ np.array([.3, .6, .1], F32))[..., None]
    lipc = lin("#9a3f36")
    over(img, lipc * (lum / 0.22) * 0.85, up * .82)
    over(img, mix(lipc, lin("#b85c4e"), .5) * (lum / 0.21), lo * .78)
    add(img, lin("#ffd0c0"), gauss(415, 1055, 6, 4) * lo * .35 + gauss(408, 1019, 4, 3) * up * .25)
    seam = stroke(spline([(411, 1041), (424, 1043), (438, 1043), (455, 1045), (461, 1042)], False), 3.4, 1.0, True)
    mul(img, lin("#4a1a14"), seam * .95)

    # ---- nose and eye details
    mul(img, lin("#3c160e"), ell(403, 975, 10, 3.6, 0.22, 3) * .85)
    mul(img, lin("#8a4a34"), stroke(spline([(423, 940), (437, 949), (440, 964), (431, 975)], False), 4, 2.2, True) * .7)
    mul(img, lin("#7a4030"), stroke(spline([(441, 846), (466, 833), (498, 836), (527, 850)], False), 4, 2.0, True) * .65)
    lid = spline([(441, 862), (458, 872), (480, 874), (506, 866), (529, 854)], False)
    mul(img, lin("#1c0a06"), stroke(lid, 4.2, 0.6, True) * .95)
    rng = np.random.default_rng(21)
    lashes = Image.new("L", (W * SS, H * SS), 0)
    ld = ImageDraw.Draw(lashes)
    for i in range(95):
        u = rng.random() ** 1.15
        p = lid[int(u * (len(lid) - 1))]
        ln = (25 - 14 * u) * rng.uniform(.6, 1.1)
        cur = spline([p, p + [-ln * .35, ln * .55], p + [-ln * .9, ln * .78]], False, 6)
        ld.line([(float(x) * SS, float(y) * SS) for x, y in cur], fill=int(rng.uniform(150, 245)), width=2)
    over(img, fill(lin("#120705")), np.asarray(lashes.resize((W, H), Image.BOX), F32) / 255)
    # brow hairs
    brow = catmull_resample([(429, 812), (447, 795), (478, 787), (512, 791), (548, 806)], 100)
    bim = Image.new("L", (W * SS, H * SS), 0)
    bd = ImageDraw.Draw(bim)
    for i in range(620):
        u = rng.random()
        p = brow[int(u * 99)] + rng.normal(0, [2.0, 4.6 * (1 - .65 * u)])
        ang = -1.0 + 1.25 * u + rng.normal(0, .14)
        q = p + np.array([math.cos(ang), math.sin(ang)]) * rng.uniform(9, 19)
        bd.line([(p[0] * SS, p[1] * SS), (q[0] * SS, q[1] * SS)], fill=int(rng.uniform(130, 240)), width=2)
    over(img, fill(lin("#1f0e08")), np.asarray(bim.resize((W, H), Image.BOX), F32) / 255 * .92)

    # ---- golden rim light along the profile
    rim = clip01(m - shift(m, 9, 3)) * smooth(1750, 1100, YY)
    add(img, lin("#ffc27a"), blur(rim, 1.6) * .8)
    add(img, lin("#d9782c"), blur(rim, 14) * .8 * m)
    add(img, lin("#a35420"), blur(rim, 22) * .35 * (1 - m))
    peach = clip01(blur(m, 1) - blur(shift(m, 3, 0), 1)) * (noise(13, 2) > .55)
    add(img, lin("#ffd9a0"), shift(peach, -2, 0) * .5)

    # ---- silk drape over the shoulder
    silk = [(622, 1555), (700, 1515), (800, 1470), (900, 1455), (1000, 1490), (1110, 1570),
            (1110, 1960), (250, 1960), (330, 1800), (420, 1720), (520, 1660)]
    sm = blob(silk)
    mul(img, lin("#4a2015"), blur(shift(sm, -10, -20), 16) * m * .7)
    folds = [([(640, 1560), (600, 1700), (460, 1800), (300, 1900)], 46, 42),
             ([(720, 1540), (700, 1690), (600, 1800), (520, 1960)], 62, 55),
             ([(840, 1480), (800, 1620), (760, 1780), (700, 1960)], 40, 38),
             ([(900, 1500), (920, 1660), (890, 1800), (900, 1960)], 80, 60),
             ([(970, 1500), (1040, 1650), (1090, 1800)], 46, 36),
             ([(640, 1590), (780, 1520), (920, 1490), (1080, 1600)], 24, 24),
             ([(560, 1700), (520, 1810), (400, 1920)], 20, -22),
             ([(790, 1600), (780, 1720), (720, 1900)], 24, -26)]
    cloth(img, sm, lin("#80341f"), folds, 17, sheen=.28, weave=.03, bulk=blur(sm, 40) * 70)
    edge = clip01(sm - shift(sm, 2, 6)) * smooth(1960, 1500, YY)
    add(img, lin("#e8895a"), blur(edge, 1.2) * .35)

    # ---- front hair: crown, swept back past the ear, falling on the shoulder
    crown = [(440, 690), (480, 575), (610, 505), (790, 535), (910, 670), (930, 860), (890, 1040),
             (760, 1050), (690, 940), (640, 800), (550, 690), (470, 690)]
    over(img, fill(lin("#1a0c07")), blob(crown, 7) * .97)
    a1 = [(448, 672), (515, 555), (660, 500), (850, 570), (940, 780), (900, 1000), (960, 1200)]
    a2 = [(448, 684), (545, 672), (640, 760), (690, 900), (700, 1030), (690, 1180), (740, 1330)]
    hair(img, [(a1, a2)], 12, 1900, amp=11, waves=2.2, base="#25130b", shine="#b0713f", width=1.1)
    b1 = [(505, 620), (680, 640), (760, 820), (720, 1040), (680, 1200), (700, 1380), (640, 1520), (680, 1700)]
    b2 = [(560, 590), (820, 640), (870, 900), (830, 1090), (880, 1280), (850, 1450), (930, 1580), (880, 1760)]
    hair(img, [(b1, b2)], 13, 1500, amp=36, waves=2.8, clumps=14, base="#25130b", shine="#a7663a", width=1.3)
    hair(img, [([(455, 675), (560, 640), (640, 720), (670, 880), (640, 1010), (665, 1150)],
                [(470, 668), (600, 660), (690, 780), (700, 920), (690, 1060), (720, 1210)])],
         14, 130, amp=11, waves=2.3, base="#341b0f", shine="#d99a55", width=.9, alpha=.75)
    # backlit fly-aways on the lit edge
    hair(img, [([(446, 682), (505, 575), (650, 510), (820, 550)], [(446, 690), (500, 590), (645, 522), (800, 560)])],
         15, 22, amp=4, waves=2.4, base="#4a2814", shine="#d9a066", width=.5, alpha=.5)

    shafts(img, 4, 1.05, .010, 200)
    return finish(img, 101, bloom=.3, vig=.45)


# ================================================================ SCENE 2
def hair_ritual():
    # defocused salon behind
    bg = mix(lin("#7a543c"), lin("#2b1a13"), smooth(0, 900, YY))
    add(bg, lin("#ffe3b8"), blur(mask([(40, 0), (360, 0), (400, 620), (60, 660)]), 45) * .85)
    over(bg, fill(lin("#5a3a28")), blur(stroke([(200, 0), (225, 650)], 26), 18))
    over(bg, fill(lin("#c49a72")), blur(mask([(620, 120), (900, 120), (900, 650), (620, 650)]), 30) * .5)
    add(bg, GOLD, blur(stroke(spline([(620, 650), (640, 210), (760, 110), (880, 210), (900, 650)], False), 12), 13) * .7)
    over(bg, fill(lin("#33301f")), blur(blob([(930, 300), (1100, 250), (1100, 700), (950, 640)]), 40) * .8)
    bokeh(bg, 31, 34, (0, 40, 1080, 640), (16, 52), [GOLDL, CREAM, TERRA], .16, soft=14)
    img = blur(bg, 7)

    # linen towel
    towel = [(-60, 700), (200, 640), (520, 690), (820, 610), (1140, 650), (1140, 1980), (-60, 1980)]
    tm = blob(towel, 2.5)
    mul(img, lin("#3a2014"), blur(shift(tm, 0, -26), 24) * .6)
    folds = [([(-40, 830), (300, 760), (600, 860), (1100, 740)], 90, 58),
             ([(-40, 1050), (250, 1000), (520, 1150), (1100, 980)], 46, -34),
             ([(-40, 1220), (400, 1330), (700, 1500), (1100, 1420)], 120, 72),
             ([(-40, 1640), (300, 1560), (700, 1760), (1100, 1640)], 80, 55),
             ([(-40, 1780), (400, 1810), (800, 1960)], 40, -32),
             ([(700, 700), (900, 900), (1100, 1150)], 36, 30)]
    cloth(img, tm, lin("#dfcbab"), folds, 33, sheen=.05, weave=.2)

    # flowing hair
    core = [(-80, 610), (250, 700), (520, 960), (600, 1220), (860, 1420), (1150, 1500),
            (1150, 1700), (760, 1650), (430, 1430), (330, 1150), (180, 920), (-80, 860)]
    cm = blob(core, 22)
    mul(img, lin("#4a2a1a"), blur(shift(cm, 36, 55), 30) * .75)
    over(img, fill(lin("#1d0e08")), blob(core, 14) * .9)
    top = [(-80, 570), (240, 640), (540, 900), (640, 1180), (880, 1340), (1150, 1400)]
    mid = [(-80, 730), (200, 830), (400, 1070), (500, 1330), (780, 1520), (1150, 1610)]
    bot = [(-80, 900), (130, 950), (290, 1160), (380, 1470), (700, 1710), (1150, 1760)]
    hair(img, [(top, mid)], 34, 1700, amp=30, waves=2.3, base="#2b150b", shine="#c98a50", width=1.5)
    hair(img, [(mid, bot)], 35, 1500, amp=34, waves=2.5, base="#261209", shine="#b5743f", width=1.5)
    hair(img, [(top, bot)], 36, 260, amp=38, waves=2.6, base="#4a2a16", shine="#f0bd78", width=.8, alpha=.7)

    # wooden comb
    ang = -0.42
    c, s = math.cos(ang), math.sin(ang)
    cx, cy = 650, 1010

    def tr(u, v):
        return (cx + u * c - v * s, cy + u * s + v * c)

    body = [(-270, -50), (-240, -82), (0, -92), (240, -80), (272, -48), (268, 8), (-266, 8)]
    comb = mask([tr(*p) for p in spline(body, n=6)])
    for i in range(27):
        u = -250 + i * 19.2
        comb = np.maximum(comb, mask([tr(u, 0), tr(u + 11, 0), tr(u + 8, 118), tr(u + 5.5, 128), tr(u + 3, 118)]))
    mul(img, lin("#3a1c0e"), blur(shift(comb, 26, 34), 10) * .75)
    u = (XX - cx) * c + (YY - cy) * s
    v = -(XX - cx) * s + (YY - cy) * c
    grain = fbm(37, 46, 3, cellx=380)
    warp = (fbm(38, 90, 3) - .5) * 38
    ring = .5 + .5 * np.sin((v + warp + u * .06) * .30)
    wood = mix(lin("#7d4420"), lin("#b2743e"), ring * .35 + .3 + (grain - .5) * .9)
    wood *= (1 + (noise(39, 2, 9) - .5) * .28)[..., None]
    hb = blur(comb, 4) * 14 + gauss(*tr(0, -40), 270, 40, ang) * 16
    nn = normals(hb, 1.1)
    over(img, lit(wood, nn, key=1.3, amb=.35) + (spec(nn, KEY, 30) * .22)[..., None], comb)

    sprig(img, [(1090, 660), (930, 760), (820, 860), (690, 800)], 40, size=70)
    for x, y, r in [(250, 1540, 26), (335, 1615, 15), (195, 1650, 11), (905, 1155, 18),
                    (960, 1210, 9), (150, 1470, 8), (420, 1665, 7)]:
        drop(img, x, y, r)

    # depth of field: sharp band across the comb and upper hair
    soft = blur(img, 7)
    amt = smooth(160, 520, np.abs(YY - 1100 + (XX - 540) * .2))
    img = mix(img, soft, amt)
    shafts(img, 41, 0.95, .028, 0)
    return finish(img, 102, bloom=.2, vig=.4)


# ================================================================ SCENE 3
def skin_ritual():
    wall = mix(lin("#9b6a4c"), lin("#2c1a12"), smooth(100, 1000, XX + YY * .35))
    wall *= (0.8 + 0.4 * fbm(51, 190, 4))[..., None]
    add(wall, lin("#ffdba8"), blur(mask([(0, 40), (420, 0), (620, 620), (90, 800)]), 55) * .3)
    img = blur(wall, 6)
    # travertine table top
    table = travertine(52)
    light = 1.3 - .75 * smooth(200, 1500, XX * .7 + (YY - 700) * .55)
    table = table * light[..., None] * np.array([1.0, .93, .84], F32) * .82
    tm = clip01(YY - 690)
    over(img, table, tm)
    add(img, IVORY, np.exp(-((YY - 692) / 2.5) ** 2) * .3)
    mul(img, lin("#5a3420"), np.exp(-((YY - 672) / 18) ** 2) * (1 - tm) * .6)
    # soft focus background sprig
    back = img.copy()
    sprig(back, [(1060, 730), (900, 640), (860, 500), (760, 390)], 53, size=82, shadow=False)
    img = blur(back, 5) * (1 - tm[..., None]) + img * tm[..., None]

    # linen cloth, folded
    cl = [(330, 1220), (700, 1120), (1140, 1190), (1140, 1780), (820, 1880), (560, 1700), (360, 1500)]
    m = blob(cl, 1.2)
    cast_shadow(img, m * smooth(1500, 1880, YY), 1860, strength=.3)
    mul(img, lin("#4a2a18"), blur(shift(m, 26, 30), 18) * .65)
    folds = [([(380, 1290), (650, 1240), (900, 1350), (1120, 1280)], 62, 52),
             ([(420, 1420), (640, 1500), (900, 1520), (1120, 1650)], 80, 62),
             ([(520, 1330), (780, 1420), (1100, 1450)], 30, -30),
             ([(600, 1620), (800, 1720), (1000, 1710)], 50, 40),
             ([(700, 1150), (760, 1300), (720, 1500)], 30, 26)]
    cloth(img, m, lin("#e0ccae"), folds, 54, sheen=.04, weave=.22, bulk=blur(m, 22) * 40)

    for x, y, a, ln in [(210, 1530, 0.5, 200), (300, 1650, -0.35, 150), (120, 1400, 1.2, 130)]:
        sh = ell(x + math.cos(a) * ln / 2 + 20, y + math.sin(a) * ln / 2 + 18, ln * .5, ln * .24, a)
        mul(img, lin("#4a2a18"), blur(sh, 10) * .7)
        leaf(img, x, y, a, ln, ln * .29, SAGE, int(x))

    brass_dish(img, 410, 1020, 250, 94, 190)

    # glass dropper resting on the cloth
    ax, ay, bx, by = 600, 1610, 930, 1330
    dx, dy = bx - ax, by - ay
    ln = math.hypot(dx, dy)
    ux, uy = dx / ln, dy / ln
    s = (XX - ax) * ux + (YY - ay) * uy
    t = -(XX - ax) * uy + (YY - ay) * ux

    def tube(s0, s1, r0, r1):
        r = np.interp(s, [s0, s1], [r0, r1]).astype(F32)
        cap = np.sqrt((s - np.clip(s, s0, s1)) ** 2 + t * t)
        mk = clip01(r - cap + .5)
        k = np.clip(t / r, -.999, .999)
        nz = np.sqrt(1 - k * k)
        nn = np.dstack([-uy * k, ux * k, nz]).astype(F32)
        return mk.astype(F32), k, nn

    glass, k, nn = tube(0, ln * .76, 8, 21)
    bulb, _, nb = tube(ln * .79, ln, 34, 30)
    collar, _, nc = tube(ln * .72, ln * .80, 28, 28)
    mul(img, lin("#4a2a18"), blur(shift(np.maximum(glass, bulb), 22, 30), 9) * .65)
    add(img, lin("#a06010"), blur(shift(glass, 16, 24), 6) * .2)
    inside = glass * smooth(ln * .5, ln * .46, s) * clip01((.72 - np.abs(k)) * 14)
    over(img, img * np.array([.93, .95, .93], F32) + .02, glass * .6)
    over(img, mix(lin("#8a4704"), lin("#ffbd3c"), smooth(-.4, .7, k)), inside * .92)
    rx_, ry_ = 2 * nn[..., 2] * nn[..., 0], 2 * nn[..., 2] * nn[..., 1]
    fres = (.05 + .9 * (1 - nn[..., 2]) ** 3)
    img += environment(rx_, ry_) * (fres * glass)[..., None] * .5
    add(img, IVORY * 1.8, np.exp(-((k + .5) / .09) ** 2) * glass * .8)
    over(img, metal(nc, GOLD), collar)
    over(img, lit(lin("#3a2219"), nb, amb=.5) + (spec(nb, KEY, 24) * .35)[..., None], bulb)
    drop(img, 575, 1634, 17)
    for x, y, r in [(700, 1045, 13), (745, 1090, 7)]:
        drop(img, x, y, r)

    steam(img, 400, 990, 720, 55, .2)
    soft = blur(img, 8)
    amt = np.maximum(smooth(880, 660, YY), smooth(1640, 1900, YY))
    img = mix(img, soft, amt)
    shafts(img, 56, 0.85, .03, 0)
    return finish(img, 103, bloom=.24, vig=.42)


# ================================================================ SCENE 4
HORIZON, FLOOR_Y, FOCAL, CAM_H = 900.0, 1330, 1300.0, 1.45


def arch_sdf(cx, top, w, bottom):
    """Signed distance (negative inside) to a round-headed arch."""
    r = w / 2
    cyc = top + r
    dx = np.abs(XX - cx)
    upper = np.hypot(dx, YY - cyc) - r
    lower = np.maximum(dx - r, YY - bottom)
    return np.where(YY < cyc, upper, lower).astype(F32)


def interior_room():
    wall = fill(lin("#c59a78"))
    wall *= (0.86 + 0.28 * fbm(61, 230, 5))[..., None]
    wall *= (1 + (fbm(62, 16, 3, cellx=44) - .5) * .13)[..., None]
    wall *= (1.05 - .5 * smooth(250, 1150, XX) - .28 * smooth(600, 0, YY))[..., None]
    img = wall

    # mirrors
    for i, (cx, top, w) in enumerate([(200, 560, 270), (540, 500, 310), (880, 560, 270)]):
        bottom = 1150
        sd = arch_sdf(cx, top, w, bottom)
        outer = clip01(.5 - sd)
        mul(img, lin("#5a3522"), blur(shift(outer, 22, 26), 16) * .55)
        glass = clip01(.5 - (sd + 14))
        refl = mix(lin("#c9a488"), lin("#4a2d20"), smooth(600, 1150, YY + (XX - cx) * .5))
        add(refl, lin("#fff0d0"), blur(mask([(cx - 80 + i * 40, top + 90), (cx + 5 + i * 20, top + 80), (cx + 5 + i * 20, 930 - i * 60), (cx - 80 + i * 40, 940 - i * 60)]), 7) * (.55 - .18 * i))
        over(refl, fill(lin("#6a4434")), blur(stroke([(cx - 38 + i * 30, top + 80), (cx - 38 + i * 30, 935 - i * 60)], 7), 4) * .8)
        over(refl, fill(lin("#2c3322")), blur(ell(cx + 75, 900, 45, 110, .2), 16) * .75)
        over(refl, fill(lin("#3a2318")), smooth(1045, 1075, YY) * .7)
        streak = np.exp(-(((XX - cx) * .8 + (YY - 800) * .45 - 60) / 26) ** 2)
        add(refl, IVORY, streak * .12)
        refl *= (1 - .4 * smooth(-60, -10, sd))[..., None]
        over(img, refl * (.9 - .1 * i), glass)
        # rounded gold frame with normals from the distance field
        t = clip01((sd + 14) / 14)
        frame = clip01(outer - glass)
        hb = np.sqrt(clip01(1 - (2 * t - 1) ** 2)) * 8
        nf = normals(hb, 1.2)
        over(img, metal(nf, GOLD) * (1.05 - .12 * i), frame)

    # window light falling across the wall
    patch = np.zeros((H, W), F32)
    for k in range(3):
        x = 10 + k * 165
        patch = np.maximum(patch, mask([(x, 300 + k * 55), (x + 135, 345 + k * 55), (x + 420, 1190), (x + 285, 1150)]))
    img *= (1 + blur(patch, 20) * .42)[..., None] * 1.0
    add(img, lin("#ffd29a"), blur(patch, 24) * .04)

    # floating shelf line
    shelf = mask([(40, 1188), (1040, 1188), (1040, 1212), (40, 1212)])
    mul(img, lin("#5a3522"), blur(shift(shelf, 14, 30), 12) * .6)
    over(img, travertine(63) * .85, shelf)
    add(img, IVORY, np.exp(-((YY - 1189) / 1.6) ** 2) * shelf * .5)
    for x, hgt, r, col in [(135, 80, 20, "#7a3d12"), (184, 54, 25, "#e0d0b4"), (905, 92, 18, "#4E5B45"), (952, 60, 23, "#B5603F")]:
        bm, _, nb = revolve(x, [(1188 - hgt, r * .35), (1188 - hgt + 14, r * .4), (1188 - hgt + 26, r), (1185, r)])
        over(img, lit(lin(col), nb, amb=.4) + (spec(nb, KEY, 50) * .6)[..., None], bm)
    return img


def interior_floor(img):
    fm = clip01(YY - FLOOR_Y)
    z = FOCAL * CAM_H / np.maximum(YY - HORIZON, 1)
    x = (XX - W / 2) * z / FOCAL
    tex = travertine(64)
    tx = ((x * 330) % W).astype(np.int32)
    ty = ((z * 420) % H).astype(np.int32)
    stone = tex[ty, tx] * .8
    size = .62
    ix, iz = np.floor(x / size), np.floor(z / size)
    stone *= (0.88 + 0.24 * np.mod(np.sin(ix * 12.9898 + iz * 78.233) * 43758.5453, 1))[..., None]
    dx = np.abs(x / size - np.round(x / size)) * size * FOCAL / z
    dz = np.abs(z / size - np.round(z / size)) * size * FOCAL * CAM_H / (z * z)
    grout = np.maximum(clip01(2.8 - dx), clip01(2.4 - dz))
    stone = mix(stone, stone * .38, grout * .9)
    refl = blur(img[np.clip((2 * FLOOR_Y - YY).astype(np.int32), 0, H - 1), XX.astype(np.int32)], 9)
    stone = stone * .9 + refl * .11
    stone *= (1.0 - .35 * smooth(300, 1100, XX) - .25 * smooth(1650, 1920, YY))[..., None]
    pool = np.zeros((H, W), F32)
    for k in range(3):
        x0 = 120 + k * 230
        pool = np.maximum(pool, mask([(x0, 1345), (x0 + 130, 1345), (x0 + 520, 1900), (x0 + 270, 1900)]))
    stone *= (1 + blur(pool, 22) * .65)[..., None]
    over(img, stone, fm)
    mul(img, lin("#4a2c1c"), np.exp(-((YY - FLOOR_Y - 6) / 14) ** 2) * fm * .8)
    over(img, fill(lin("#8a604a")), np.exp(-((YY - FLOOR_Y + 9) / 9) ** 6))


def velvet(img, pts, depth, radius, color, seed):
    sil = spline(pts, n=10)
    m = mask(sil)
    h = blur(dome(sdf_inside(sil, m, 2), radius, depth), 4)
    n = normals(h)
    base = np.asarray(color, F32) * (0.85 + 0.3 * noise(seed, 3))[..., None]
    base *= (0.9 + 0.2 * blur(noise(seed + 1, 40), 4))[..., None]
    c = lit(base, n, key=.95, amb=.35)
    graze = (1 - n[..., 2]) ** 1.6 * (0.35 + 0.65 * ndl(n, KEY, .5))
    c += graze[..., None] * lin("#e08860") * .55
    mul(img, lin("#3a1a0e"), blur(shift(m, 7, 9), 6) * .5)
    over(img, c, m)


def chair(img, cx, flip, seed):
    f = flip

    def P(lst):
        return [(cx + f * x, y) for x, y in lst]

    floor = 1640
    sh = np.maximum(ell(cx + 70, floor + 8, 190, 36, 0.1, 8), ell(cx + 25, floor, 110, 30, 0, 4))
    mul(img, lin("#3a2014"), blur(sh, 16) * .8)
    # pedestal
    for prof in ([(1600, 40), (1615, 62), (1630, 116), (1642, 116)], [(1455, 20), (1600, 20)],
                 [(1450, 60), (1468, 46), (1478, 24)]):
        bm, _, nb = revolve(cx, prof, base_k=.2)
        over(img, metal(nb, GOLD), bm)
    velvet(img, P([(-128, 1140), (-60, 1108), (50, 1110), (112, 1150), (128, 1300), (108, 1400),
                   (-112, 1400), (-134, 1290)]), .75, 75, TERRA * .9, seed)
    velvet(img, P([(-150, 1370), (0, 1352), (150, 1370), (168, 1420), (145, 1460), (0, 1472),
                   (-145, 1460), (-168, 1420)]), .8, 48, TERRA, seed + 1)
    for side in (-1, 1):
        x = side * 160
        velvet(img, P([(x - 28, 1295), (x, 1278), (x + 28, 1295), (x + 27, 1430), (x, 1452), (x - 27, 1430)]),
               .95, 28, RUST * 1.15, seed + 2)
    seam = stroke(spline(P([(-140, 1432), (0, 1446), (140, 1432)]), False), 3, .8)
    mul(img, lin("#5a2a1a"), seam * .8)


def pendant(img, cx, y, seed):
    cord = stroke([(cx, -5), (cx, y)], 4)
    over(img, fill(lin("#2a1a10")), cord)
    # light cone and wall pool
    t = clip01((YY - y - 75) / 720)
    half = 62 + t * 250
    cone = clip01(1 - np.abs(XX - cx) / half) ** 1.3 * (YY > y + 75) * (1 - t) ** 1.6
    add(img, lin("#ffc070"), blur(cone, 16) * .23)
    add(img, lin("#ff9c48"), gauss(cx, y + 90, 150, 110) * .2)
    sm, _, n = revolve(cx, [(y - 14, 10), (y, 18), (y + 12, 46), (y + 34, 74), (y + 62, 88), (y + 72, 92)], base_k=.16)
    sm = sm * (YY <= y + 72)
    mul(img, lin("#6a4028"), blur(shift(sm, 34, 44), 20) * .4)
    over(img, metal(n, GOLD), sm)
    under = ell(cx, y + 73, 90, 13)
    over(img, mix(lin("#7a4a18"), lin("#fff0c8") * 1.6, gauss(cx, y + 73, 55, 9)), under)
    bulb = ell(cx, y + 86, 27, 23) * (YY > y + 73)
    over(img, fill(lin("#fff4d8") * 2.4), bulb)


def plant(img, cx, seed):
    rng = np.random.default_rng(seed)
    base = 1660
    sh = ell(cx - 10, base + 12, 130, 30, 0, 6)
    mul(img, lin("#3a2014"), blur(sh, 14) * .8)
    stems = []
    for i in range(13):
        ex = cx + rng.uniform(-150, 70)
        ey = rng.uniform(930, 1350)
        st = spline([(cx + rng.uniform(-30, 30), 1500), (cx + (ex - cx) * .3, (1500 + ey) / 2), (ex, ey)], False, 14)
        over(img, fill(lin("#2c2a18")), stroke(st, 5, .5))
        stems.append(st)
    for i, st in enumerate(stems):
        for k in range(6, len(st), 5):
            p = st[k]
            a = rng.uniform(-math.pi, .25)
            leaf(img, p[0], p[1], a, rng.uniform(52, 94), rng.uniform(17, 29),
                 [OLIVE, SAGE * .75, OLIVE * .7][rng.integers(3)], seed + i * 10 + k)
    pm, _, n = revolve(cx, [(1470, 100), (1484, 104), (1500, 94), (1590, 84), (base, 66)], base_k=.2)
    col = lit(lin("#a86a48") * (0.8 + .4 * fbm(seed, 24, 4))[..., None], n, amb=.4)
    over(img, col, pm)
    over(img, fill(lin("#1c100a")), ell(cx, 1471, 92, 12))


def interior():
    img = interior_room()
    interior_floor(img)
    chair(img, 300, 1, 70)
    chair(img, 725, -1, 75)
    plant(img, 1000, 80)
    pendant(img, 370, 330, 90)
    pendant(img, 710, 330, 91)
    soft = blur(img, 3)
    img = mix(img, soft, np.maximum(smooth(1720, 1900, YY), smooth(260, 0, YY)))
    shafts(img, 66, 1.0, .030, 0)
    return finish(img, 104, bloom=.35, vig=.36, grain=.018)


# ================================================================ SCENE 5
def find_font(names, size):
    roots = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
             Path("/usr/share/fonts/truetype/dejavu"), Path("/System/Library/Fonts/Supplemental")]
    for r in roots:
        for n in names:
            if (r / n).exists():
                return ImageFont.truetype(str(r / n), size)
    try:
        return ImageFont.load_default(size)  # Pillow 10.1+
    except TypeError:
        return ImageFont.load_default()


def label_art(lw, lh):
    s = 3
    im = Image.new("L", (lw * s, lh * s), 0)
    d = ImageDraw.Draw(im)

    def center(text, y, font, track=0):
        widths = [d.textlength(ch, font=font) for ch in text]
        x = (lw * s - sum(widths) - track * s * (len(text) - 1)) / 2
        for ch, w in zip(text, widths):
            d.text((x, y * s), ch, font=font, fill=255)
            x += w + track * s

    serif = ["georgia.ttf", "Georgia.ttf", "DejaVuSerif.ttf"]
    center("AM", lh * .13, find_font(serif, 100 * s), 4)
    d.line([(lw * s * .38, lh * s * .60), (lw * s * .62, lh * s * .60)], fill=255, width=2 * s)
    center("GOLDEN HAIR OIL", lh * .68, find_font(serif, 25 * s), 3)
    d.rectangle([12 * s, 12 * s, (lw - 12) * s, (lh - 12) * s], outline=150, width=2 * s)
    return np.asarray(im.resize((lw, lh), Image.LANCZOS), F32) / 255


def product_still():
    wall = mix(lin("#c48b66"), lin("#4a2a1c"), smooth(150, 1350, XX + YY * .4))
    wall *= (0.84 + 0.32 * fbm(71, 200, 5))[..., None]
    patch = mask([(90, -20), (520, -20), (860, 1100), (400, 1150)])
    frame = stroke([(300, -20), (640, 1140)], 30) + stroke([(170, 420), (700, 330)], 22)
    wall *= (1 + .48 * blur(clip01(patch - frame), 22))[..., None]
    img = wall

    # travertine slab: top face and front edge
    stone = travertine(72)
    top_y, edge_y = 1190, 1630
    light = (1.18 - .55 * smooth(350, 1250, XX + (YY - 1200) * .35))[..., None]
    warm = np.array([1.0, .93, .83], F32)
    over(img, stone * light * warm * .88, clip01(YY - top_y))
    add(img, IVORY, np.exp(-((YY - top_y - 1) / 2) ** 2) * .28)
    front = travertine(73)
    rough = (fbm(74, 14, 3) - .5) * 14
    fm = clip01(YY - edge_y - rough)
    over(img, front * light * warm * .36, fm)
    add(img, IVORY, np.exp(-((YY - edge_y - rough - 3) / 3.5) ** 2) * .42 * light[..., 0])
    over(img, fill(ESPRESSO2), clip01(YY - 1850))
    mul(img, lin("#2a160e"), np.exp(-((YY - 1868) / 26) ** 2) * .7)

    # linen draped over the front edge
    cl = [(560, 1330), (840, 1280), (1140, 1330), (1140, 1720), (990, 1860), (880, 1790), (780, 1640), (640, 1560), (520, 1440)]
    m = blob(cl, 1)
    mul(img, lin("#4a2a18"), blur(shift(m, 24, 28), 18) * .6)
    folds = [([(600, 1380), (820, 1360), (1100, 1440)], 56, 46),
             ([(660, 1470), (880, 1530), (980, 1680), (980, 1840)], 66, 55),
             ([(860, 1330), (1010, 1500), (1080, 1760)], 46, 42),
             ([(700, 1430), (880, 1450), (1120, 1560)], 26, -28)]
    cloth(img, m, lin("#dcc7a8"), folds, 75, sheen=.04, weave=.22, bulk=blur(m, 20) * 36)

    sprig(img, [(40, 1570), (170, 1470), (230, 1360), (210, 1240)], 76, size=66)

    # ---- amber bottle
    cx, base = 500, 1420
    R = 172
    prof = [(722, 66), (770, 66), (786, 86), (830, R - 14), (868, R), (base - 30, R), (base, R - 14)]
    bm, u, n = revolve(cx, prof, base_k=.17)
    capm, cu, cn = revolve(cx, [(600, 70), (610, 77), (712, 77), (722, 72)], base_k=.16)
    sil = np.maximum(bm, capm)
    cast_shadow(img, sil, base + 16, kx=1.05, ky=-.27, strength=.72)
    # amber light transmitted into the shadow
    add(img, lin("#c8660c"), gauss(cx + 235, base - 10, 120, 26, -.18) * .32)

    behind = blur(img, 9)[YY.astype(np.int32), np.clip(cx - (XX - cx) * .55, 0, W - 1).astype(np.int32)]
    thick = np.sqrt(clip01(1 - u * u))
    absorb = np.exp(-np.dstack([thick * 1.1 + .25, thick * 2.5 + .6, thick * 4.2 + 1.2])).astype(F32)
    glass = behind * absorb * 1.15
    # light gathered on the side opposite the window
    glow = np.exp(-((u - .56) / .23) ** 2) * smooth(830, 1000, YY)
    glass += glow[..., None] * lin("#e8780c") * .75
    glass += (np.exp(-((u + .1) / .7) ** 2) * .5)[..., None] * lin("#3a1402")
    level = 900 + 9 * (1 - u * u)
    glass = mix(glass, glass * .62, smooth(level - 3, level + 3, YY) * .55)
    add(glass, lin("#ffa832"), np.exp(-((YY - level) / 2.2) ** 2) * .28)
    glass *= (1 - .72 * np.abs(u) ** 7)[..., None]
    base_glow = np.exp(-((YY - (base - 6 + 24 * np.sqrt(clip01(1 - u * u)))) / 7) ** 2)
    add(glass, lin("#ffb040"), base_glow * .55)
    over(img, glass, bm)
    fres = .03 + .8 * (1 - n[..., 2]) ** 4
    env = environment(2 * n[..., 2] * n[..., 0], 2 * n[..., 2] * n[..., 1])
    img += env * (fres * bm)[..., None] * .55
    vert = smooth(806, 880, YY) * smooth(base - 8, base - 60, YY)
    add(img, IVORY * 1.3, np.exp(-((u + .63) / .045) ** 2) * bm * vert * .85)
    add(img, IVORY, np.exp(-((u + .46) / .09) ** 2) * bm * vert * .12)
    add(img, lin("#ffc070"), np.exp(-((u - .86) / .03) ** 2) * bm * vert * .5)
    add(img, IVORY * 1.4, gauss(cx - 112, 838, 24, 9, -.55) * bm)
    # neck lip
    lip, _, ln_ = revolve(cx, [(720, 72), (728, 75), (738, 70)], base_k=.16)
    over(img, env * .15 + lin("#4a2004") + (spec(ln_, KEY, 40))[..., None], lip * .9)
    # ribbed brass cap
    ribs = np.arcsin(cu) * 38
    cn2 = cn.copy()
    cn2[..., 0] += np.cos(ribs) * .28 * (YY > 616)
    cn2 /= np.linalg.norm(cn2, axis=2, keepdims=True)
    over(img, metal(cn2, GOLD), capm)
    captop = ell(cx, 601, 70, 12)
    over(img, mix(GOLD * .5, GOLDL * 1.1, smooth(cx + 60, cx - 60, XX)), captop)
    add(img, IVORY, clip01(captop - ell(cx, 603, 68, 10.5)) * .7)

    # ---- paper label wrapped around the cylinder
    lw, lh = 400, 290
    art = label_art(lw, lh)
    wrap = 1.12  # half-angle of the label in radians
    theta = np.arcsin(u)
    sag = 26 * np.sqrt(clip01(1 - u * u))
    lv = YY - 952 - sag
    lx = np.clip(((theta / wrap + 1) / 2 * (lw - 1)), 0, lw - 1).astype(np.int32)
    ly = np.clip(lv, 0, lh - 1).astype(np.int32)
    lm = bm * clip01((wrap - np.abs(theta)) * R * thick + .5) * clip01(lv + .5) * clip01(lh - lv + .5)
    ink = art[ly, lx]
    paper = lin("#EAD9C2") * (1 + (noise(77, 2.5) - .5) * .14 + (fbm(78, 30, 3) - .5) * .08)[..., None]
    paper = mix(paper, lin("#3a2014"), ink * .95)
    shade = ndl(n, KEY, .5) * 1.15 + .2
    over(img, paper * shade[..., None] * np.array([1.0, .95, .88], F32), lm)
    add(img, IVORY, np.exp(-((u + .63) / .05) ** 2) * lm * .1)

    # ---- ceramic bowl and brass spoon
    brass_dish(img, 800, 1270, 136, 49, 112, ceramic=lin("#d8c3a2"))
    handle = spline([(420, 1565), (520, 1540), (610, 1515), (690, 1486)], False)
    hm = np.maximum(stroke(handle, 19), ell(420, 1566, 24, 16, -.25))
    bowl = ell(742, 1470, 74, 45, -.32)
    sp = np.maximum(hm, bowl)
    mul(img, lin("#3a2012"), blur(shift(sp, 24, 24), 8) * .7)
    nh = normals(blur(hm, 4) * 17, 1.1)
    over(img, metal(nh, GOLD), hm)
    c, s = math.cos(-.32), math.sin(-.32)
    su = ((XX - 742) * c + (YY - 1470) * s) / 74
    sv = (-(XX - 742) * s + (YY - 1470) * c) / 45
    nz = np.sqrt(clip01(1 - .65 * (su * su + sv * sv))) + .05
    ns = np.dstack([-(su * c - sv * s) * .75, -(su * s + sv * c) * .75, nz]).astype(F32)  # concave
    ns /= np.linalg.norm(ns, axis=2, keepdims=True)
    over(img, metal(ns, GOLD), bowl)
    rim = clip01(bowl - ell(742, 1470, 68, 39.5, -.32))
    over(img, mix(GOLD * .7, GOLDL * 1.4, smooth(1.0, -1.0, su + sv)), rim)
    oil = ell(750, 1476, 48, 27, -.32)
    over(img, mix(lin("#8a4606"), lin("#f4ae30"), gauss(766, 1484, 30, 18)), oil * .9)
    add(img, IVORY * 1.5, gauss(730, 1464, 10, 4, -.3) * oil)
    for x, y, r in [(352, 1520, 14), (318, 1545, 7), (655, 1575, 10)]:
        drop(img, x, y, r)

    soft = blur(img, 7)
    amt = np.maximum(smooth(980, 520, YY) * (1 - sil), smooth(1680, 1900, YY))
    img = mix(img, soft, amt)
    shafts(img, 79, 0.95, .022, 0)
    return finish(img, 105, bloom=.22, vig=.38, grain=.019)


# ================================================================ main
SCENES = [("salon_hero_portrait", hero_portrait), ("salon_hair_ritual", hair_ritual),
          ("salon_skin_ritual", skin_ritual), ("salon_interior", interior),
          ("salon_product_still", product_still)]


def main(argv=None):
    wanted = (sys.argv[1:] if argv is None else argv)
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.time()
    for name, fn in SCENES:
        if wanted and not any(w in name for w in wanted):
            continue
        t = time.time()
        fn().save(OUT / f"{name}.png", optimize=False, compress_level=6)
        print(f"{name}.png  {time.time() - t:5.1f}s", flush=True)
    print(f"done in {time.time() - start:.1f}s -> {OUT}")


if __name__ == "__main__":
    main()
