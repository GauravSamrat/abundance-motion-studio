"""Kumaon hero hill. Blender 4.x, headless, pure bpy.
blender -b --factory-startup -P hill_scene.py -- --timeline timeline.json --out frames --engine EEVEE
Optional: --seed 7  --frame 140 (single still)  --blend scene.blend
          --start 0 --end 239 (frame range)  --overwrite (re-render existing PNGs)
          --samples 24 --scale 0.5 (override timeline values)
1 unit is about 100 m (stylised: trees are oversized so they read)."""
import bpy, bmesh, sys, os, json, math, random, argparse, time
from mathutils import Vector, Quaternion, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motion as HM   # shared deterministic motion evaluator (same formulas as motion.js)
from cabin import build_cabin

R = 10.0          # hill radius
TREELINE = 2.45   # z of the upper forest limit [bosque = forest]
HAZE = (0.28, 0.42, 0.66)
FALL_TH = 2 * math.pi * 0.79   # waterfall angle (south rim) [cascada = waterfall]
SUN_AZ, SUN_EL = -65.0, 19.0   # same azimuth convention as the camera [sol = sun]
SUN_SOCKETS = []      # material sockets whose vector follows the sun (far peaks, billows)
SKY_SUN_SOCKETS = []  # world sky azimuth sockets

# All look knobs live here. A timeline may override any of them with a "hill": {...} block
# (the Studio sliders map 1:1 to these keys). Defaults = look-dev v3.
PARAMS = {
    "seed": 7,
    "radius": 10.0,             # hill radius R
    "treeline": 2.45,           # z of the upper forest limit
    "snowline": 3.4,            # snow starts above this (height + noise units)
    "snow_amount": 1.0,         # 0 = none, 1 = default dusting, 2 = heavy
    "sun_az": -65.0, "sun_el": 19.0, "sun_energy": 6.0,
    "world_strength": 0.55, "exposure": 0.2,
    "cloud_cover": 0.5,         # 0 = few clouds, 0.5 = default, 1 = thick cloud sea
    "waterfall": False,
    "far_peaks": True,
    "forest_density": 1.0, "meadow_density": 1.0, "rim_tuft_density": 1.0,
    "species": {"deodar": 1.0, "oak": 1.0, "burans": 1.0},   # relative weights
    "fov": 36.0, "drift": 1.0,
}
P = dict(PARAMS)

# Ownership: the top-level timeline owns camera/render/exposure (fov, drift, exposure,
# fstop, dof, motion_blur, cloud_level); the "hill" block owns the world (seed, radius,
# sun_*, snow, densities, waterfall). Old top-level world copies are read only as fallback.
CAMERA_OWNED = ("fov", "drift", "exposure", "fstop", "dof", "motion_blur", "cloud_level")
LEGACY_FALLBACK = ("exposure", "waterfall", "fov", "drift", "fstop", "cloud_level")

def apply_params(tl, cli_seed=None):
    """Merge timeline 'hill' block over PARAMS, then top-level camera/render keys win."""
    global P, R, TREELINE, SUN_AZ, SUN_EL
    P = dict(PARAMS)
    hill = dict(tl.get("hill") or {})
    for k in LEGACY_FALLBACK:             # legacy top-level world copies: fallback only
        if k in tl and k not in hill:
            hill[k] = tl[k]
    P.update(hill)
    for k in CAMERA_OWNED:                # camera / render / exposure owned by top level
        if k in tl:
            P[k] = tl[k]
    sp = dict(PARAMS["species"]); sp.update(P.get("species") or {}); P["species"] = sp
    if cli_seed is not None: P["seed"] = cli_seed
    R = float(P["radius"]); TREELINE = float(P["treeline"])
    SUN_AZ, SUN_EL = float(P["sun_az"]), float(P["sun_el"])
    return P

def motion_timeline(tl):
    """Timeline as the shared evaluator sees it (CLI/merged params folded into 'hill')."""
    mtl = dict(tl)
    hill = dict(tl.get("hill") or {})
    hill.update(seed=int(P["seed"]), radius=float(P["radius"]),
                sun_az=float(P["sun_az"]), sun_el=float(P["sun_el"]),
                sun_energy=float(P["sun_energy"]), waterfall=bool(P["waterfall"]))
    mtl["hill"] = hill
    return mtl

def motion_states(tl):
    """Evaluate every frame once; everything animated in the scene comes from here."""
    mtl = motion_timeline(tl)
    n = max(1, int(tl.get("frames", 240)))
    states = [HM.evaluate(f, mtl) for f in range(n)]
    seen = []
    for w in states[0].get("warnings", []):
        if w not in seen:
            seen.append(w); print("MOTION WARNING:", w)
    return states

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--timeline", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--engine", default=None)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--frame", type=int, default=None)
    p.add_argument("--start", type=int, default=None)
    p.add_argument("--end", type=int, default=None)
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--scale", type=float, default=None)
    p.add_argument("--blend", default=None)
    return p.parse_args(a)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)
def direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))

# ---------------- terrain [terreno] ----------------
OFF = Vector((0, 0, 0))
def fbm(x, y, z=0.0, oct=5):
    v, amp, f = 0.0, 0.5, 1.0
    for _ in range(oct):
        v += amp * noise.noise(Vector((x * f, y * f, z * f)) + OFF)
        amp *= 0.5; f *= 2.03
    return v
def ridged(x, y, oct=5):
    v, amp, f, w = 0.0, 0.5, 1.0, 1.0
    for _ in range(oct):
        n = (1.0 - abs(noise.noise(Vector((x * f, y * f, 3.1)) + OFF))) ** 2 * w
        v += n * amp
        w = clamp(n * 1.6); amp *= 0.5; f *= 2.07
    return v

# three asymmetric bites in the rim outline: (angle rad, depth fraction, gaussian width rad)
RIM_BITES = ((0.55, 0.36, 0.17), (2.62, 0.21, 0.10), (4.25, 0.30, 0.20))

def rim_radius(th):
    c, s = math.cos(th), math.sin(th)
    jag = 0.035 * fbm(c * 9.0, s * 9.0, 7.0)
    r = R * (1.0 + 0.30 * fbm(c * 1.7, s * 1.7, 5.0) + jag - 0.12 * s * s)
    for a0, depth, w in RIM_BITES:
        d = (th - a0 + math.pi) % (2 * math.pi) - math.pi
        r *= 1.0 - depth * math.exp(-0.5 * (d / w) ** 2)
    return r

def top_height(x, y, t):
    wx = x + 1.3 * fbm(x * 0.22, y * 0.22, 1.0)      # domain warp
    wy = y + 1.3 * fbm(x * 0.22, y * 0.22, 9.0)
    d = wy - (0.9 * math.sin(wx * 0.38) + 0.3)       # distance across the crest
    crest = (2.2 + 4.2 * math.exp(-((wx + 1.8) / 3.4) ** 2)     # main summit
                 + 2.3 * math.exp(-((wx - 4.6) / 2.0) ** 2))    # shoulder
    if d > 0:   # north: steep scarp
        side = 1.0 - smooth(0.0, 3.6, d) * 0.88
    else:       # south: gentle bugyal flank
        side = 1.0 / (1.0 + (abs(d) / 5.8) ** 2.4)
    h = crest * side
    h -= 2.3 * math.exp(-(((wx + 0.4) / 1.7) ** 2 + ((wy - 2.6) / 1.4) ** 2))  # cirque
    gull = abs(noise.noise(Vector((wx * 0.85, wy * 0.16, 0.0)) + OFF))
    h -= (0.18 + 0.5 * smooth(-0.3, 1.2, d)) * (1 - smooth(0.0, 0.22, gull)) * smooth(0.3, 2.5, abs(d))
    rock = smooth(-0.3, 1.2, d)
    h += (ridged(wx * 0.42, wy * 0.42) - 0.45) * (0.35 + 1.85 * rock)
    h += fbm(x * 1.6, y * 1.6, 2.0) * (0.12 + 0.3 * rock)
    env = 1.0 - smooth(0.62, 1.0, t)
    return h * env + 0.25 * fbm(x * 0.6, y * 0.6, 4.0)

def under_depth(x, y, t):
    body = (1.0 - t ** 3) ** 0.75
    d = -5.3 * body * (1.0 + 0.55 * fbm(x * 0.25, y * 0.25, 11.0))
    d -= 1.8 * ridged(x * 0.55, y * 0.55) * body
    fold = (0.15 * math.sin(x * 0.55 + 1.5 * fbm(x * 0.2, y * 0.2)) + 0.22 * x + 0.10 * y
            + 0.9 * fbm(x * 0.5, y * 0.5, 13.0))
    step = 1.25                                   # big folded ledges (was 0.62)
    q = (d + fold) / step
    k = math.floor(q)
    terr = (k + smooth(0.50, 1.0, q - k)) * step - fold
    patch = clamp(0.46 + 1.5 * fbm(x * 0.4, y * 0.4, 17.0))
    d = d + (terr - d) * 0.62 * patch * smooth(0.0, 0.2, 1 - t)
    # three large fault planes: stepped vertical offsets across straight planes
    for ang, off, drop in ((0.60, 0.9, -0.95), (2.45, -0.4, 0.80), (4.15, 0.3, -0.70)):
        side = x * math.cos(ang) + y * math.sin(ang) - off
        d += drop * smooth(-0.16, 0.16, side) * body
    return d

def build_hill(mats, notch):
    NA, NT, NB = 384, 170, 70
    verts, faces, fmat, below = [], [], [], []
    def add(p, b=0.0):
        verts.append(p); below.append(b); return len(verts) - 1
    th = [2 * math.pi * i / NA for i in range(NA)]
    rr = [rim_radius(a) for a in th]
    nr = rim_radius(FALL_TH) - 0.2
    nx, ny = nr * math.cos(FALL_TH), nr * math.sin(FALL_TH)
    def surf(x, y, t):
        z = top_height(x, y, t)
        if notch:   # small channel for the waterfall
            z -= 0.35 * math.exp(-(((x - nx) ** 2 + (y - ny) ** 2) / 0.12))
        return z
    rimz = [surf(rr[i] * math.cos(a), rr[i] * math.sin(a), 1.0) for i, a in enumerate(th)]
    def top_ring(j):
        t = j / NT
        out = []
        for i, a in enumerate(th):
            x, y = t * rr[i] * math.cos(a), t * rr[i] * math.sin(a)
            z = surf(x, y, t)
            # horizontal crag displacement so scarps are not a plain heightfield
            k = smooth(0.2, 1.6, y) * smooth(1.0, 0.85, t) * min(1.0, t * 5)
            y += 0.55 * k * fbm(x * 0.9, z * 1.4, 21.0)
            x += 0.35 * k * fbm(y * 0.9, z * 1.4, 31.0)
            out.append(add((x, y, z)))
        return out
    c_top = add((0, 0, surf(0, 0, 0)))
    rings = [top_ring(j) for j in range(1, NT + 1)]
    for i in range(NA):
        faces.append((c_top, rings[0][i], rings[0][(i + 1) % NA])); fmat.append(0)
    def bridge(a, b, m):
        for i in range(NA):
            n = (i + 1) % NA
            faces.append((a[i], b[i], b[n], a[n])); fmat.append(m)
    for j in range(len(rings) - 1):
        bridge(rings[j], rings[j + 1], 0)
    # broken turf lip: an overhanging ring, then a ragged soil ring under it
    lip, soil, lip_pts = [], [], []
    for i, a in enumerate(th):
        c, s = math.cos(a), math.sin(a)
        ov = 0.1 + 0.3 * clamp(0.5 + 1.3 * fbm(c * 16, s * 16, 81.0))
        drop = 0.06 + 0.3 * clamp(0.5 + 1.4 * fbm(c * 23, s * 23, 83.0))
        p = ((rr[i] + ov) * c, (rr[i] + ov) * s, rimz[i] - drop * 0.6)
        lip.append(add(p)); lip_pts.append(Vector(p))
        q = rr[i] + ov * 0.45
        soil.append(add((q * c, q * s, rimz[i] - drop - 0.22), drop + 0.22))
    bridge(rings[-1], lip, 0)
    bridge(lip, soil, 1)
    prev = soil
    for j in range(NB - 1, 0, -1):
        t = j / NB
        ring = []
        for i, a in enumerate(th):
            x0, y0 = t * rr[i] * math.cos(a), t * rr[i] * math.sin(a)
            r = t * rr[i] * (1.0 + (0.34 * fbm(x0 * 0.45, y0 * 0.45, 41.0) + 0.14 * fbm(x0 * 1.5, y0 * 1.5, 43.0)) * (1 - t ** 8))
            x, y = r * math.cos(a), r * math.sin(a)
            z = rimz[i] * t ** 4 + under_depth(x, y, t)
            ring.append(add((x, y, z), rimz[i] - z))
        bridge(prev, ring, 1)
        prev = ring
    zb = under_depth(0, 0, 0) - 0.5
    c_bot = add((0, 0, zb), -zb)
    for i in range(NA):
        faces.append((prev[i], c_bot, prev[(i + 1) % NA])); fmat.append(1)
    me = bpy.data.meshes.new("hill")
    me.from_pydata(verts, [], faces)
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set("material_index", fmat)
    me.attributes.new("below", "FLOAT", "POINT").data.foreach_set("value", below)
    me.update()
    ob = bpy.data.objects.new("Hill", me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    print("HILL verts", len(verts), "non-manifold edges", bad)
    rim = [Vector((rr[i] * math.cos(a), rr[i] * math.sin(a), rimz[i])) for i, a in enumerate(th)]
    return ob, rim, lip_pts, zb, surf

# ---------------- materials ----------------
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree

def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items(): setattr(n, k, v)
    return n

def put(nt, sock, v):
    if isinstance(v, bpy.types.NodeSocket): nt.links.new(v, sock)
    else: sock.default_value = v

def math_(nt, op, a, b=0.0):
    n = node(nt, "ShaderNodeMath", operation=op)
    put(nt, n.inputs[0], a); put(nt, n.inputs[1], b)
    return n.outputs[0]

def ramp01(nt, x, lo, hi):
    n = node(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    put(nt, n.inputs[0], x); n.inputs[1].default_value = lo; n.inputs[2].default_value = hi
    return n.outputs[0]

def mix(nt, fac, a, b):
    n = node(nt, "ShaderNodeMix", data_type="RGBA")
    put(nt, n.inputs[0], fac)
    put(nt, n.inputs[6], a if not isinstance(a, tuple) else (*a, 1))
    put(nt, n.inputs[7], b if not isinstance(b, tuple) else (*b, 1))
    return n.outputs[2]

def noise_tex(nt, vec, scale, detail=6.0):
    n = node(nt, "ShaderNodeTexNoise")
    put(nt, n.inputs["Vector"], vec)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    return n.outputs["Fac"]

def scaled(nt, vec, s):
    n = node(nt, "ShaderNodeVectorMath", operation="MULTIPLY")
    put(nt, n.inputs[0], vec); n.inputs[1].default_value = s
    return n.outputs[0]

def bsdf_out(nt, color, rough, normal=None):
    b = node(nt, "ShaderNodeBsdfPrincipled")
    put(nt, b.inputs["Base Color"], color if not isinstance(color, tuple) else (*color, 1))
    b.inputs["Roughness"].default_value = rough
    for name in ("Specular IOR Level", "Specular"):   # renamed in 4.0
        if name in b.inputs: b.inputs[name].default_value = 0.2; break
    if normal is not None: put(nt, b.inputs["Normal"], normal)
    o = node(nt, "ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], o.inputs["Surface"])

def bump(nt, height, strength, dist):
    n = node(nt, "ShaderNodeBump")
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = dist
    put(nt, n.inputs["Height"], height)
    return n.outputs[0]

def top_material():
    m, nt = new_mat("bugyal_rock")
    g = node(nt, "ShaderNodeNewGeometry")
    pos = g.outputs["Position"]
    sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], pos)
    sn = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sn.inputs[0], g.outputs["True Normal"])
    up, z = sn.outputs["Z"], sp.outputs["Z"]
    big = noise_tex(nt, pos, 0.55); fine = noise_tex(nt, pos, 3.5); grain = noise_tex(nt, pos, 14.0)
    # gneiss/schist: grey-green, quartz bands, lichen, wet streaks [roca = rock]
    rock = mix(nt, ramp01(nt, fine, 0.35, 0.68), (0.028, 0.040, 0.036), (0.105, 0.118, 0.105))
    band = noise_tex(nt, scaled(nt, pos, (0.25, 0.25, 2.6)), 1.6, 3.0)
    quartz = math_(nt, "MULTIPLY", ramp01(nt, band, 0.60, 0.64), ramp01(nt, band, 0.70, 0.66))
    rock = mix(nt, quartz, rock, (0.21, 0.22, 0.20))
    lich = ramp01(nt, noise_tex(nt, pos, 2.1, 9.0), 0.60, 0.68)
    rock = mix(nt, math_(nt, "MULTIPLY", lich, 0.7), rock, (0.20, 0.10, 0.03))
    wet = ramp01(nt, noise_tex(nt, scaled(nt, pos, (3.0, 3.0, 0.22)), 1.0), 0.54, 0.66)
    north = ramp01(nt, sn.outputs["Y"], 0.1, 0.6)
    rock = mix(nt, math_(nt, "MULTIPLY", wet, north), rock, (0.018, 0.022, 0.022))
    # bugyal grass, darker forest floor below the treeline [hierba = grass]
    grass = mix(nt, ramp01(nt, big, 0.38, 0.62), (0.045, 0.10, 0.012), (0.16, 0.19, 0.035))
    grass = mix(nt, ramp01(nt, fine, 0.55, 0.72), grass, (0.24, 0.17, 0.05))
    low = ramp01(nt, z, TREELINE + 0.4, TREELINE - 1.0)
    grass = mix(nt, low, grass, (0.018, 0.038, 0.014))
    scree = mix(nt, grain, (0.045, 0.045, 0.040), (0.135, 0.128, 0.11))
    slope = math_(nt, "ADD", up, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", fine, 0.5), 0.5))
    col = mix(nt, ramp01(nt, slope, 0.55, 0.68), rock, scree)
    col = mix(nt, ramp01(nt, slope, 0.66, 0.80), col, grass)
    # snow: narrow summit cap + streaks running down the gullies, more on north faces [nieve = snow]
    amt = clamp(float(P["snow_amount"]), 0.0, 2.0)
    lo = float(P["snowline"]) - 0.7 * (amt - 1.0)
    sm = math_(nt, "ADD", z, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", big, 0.5), 2.0))
    sm = math_(nt, "ADD", sm, math_(nt, "MULTIPLY", sn.outputs["Y"], 0.95))
    cap = math_(nt, "MULTIPLY", ramp01(nt, sm, lo, lo + 1.9), ramp01(nt, slope, 0.30, 0.62))
    patchy = math_(nt, "ADD", fine, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", grain, 0.5), 0.8))
    cap = math_(nt, "MULTIPLY", cap, ramp01(nt, patchy, 0.50, 0.64))          # narrow patch mask
    cap = math_(nt, "MULTIPLY", cap, 0.85)
    gl = noise_tex(nt, scaled(nt, pos, (0.85, 0.16, 0.0)), 1.0, 1.0)           # same gully field as top_height
    gl = math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", gl, 0.5))
    gully = ramp01(nt, gl, 0.11, 0.02)
    streak = math_(nt, "MULTIPLY", ramp01(nt, sm, lo - 0.9, lo + 1.1), gully)
    streak = math_(nt, "MULTIPLY", streak, ramp01(nt, slope, 0.28, 0.56))
    snow = math_(nt, "MAXIMUM", cap, streak)
    if amt <= 1.0:
        snow = math_(nt, "MULTIPLY", snow, amt)
    col = mix(nt, snow, col, (0.74, 0.80, 0.90))
    h = math_(nt, "ADD", fine, math_(nt, "MULTIPLY", grain, 0.35))
    bsdf_out(nt, col, 0.9, bump(nt, h, 0.7, 0.18))
    return m

def under_material():
    m, nt = new_mat("strata")
    pos = node(nt, "ShaderNodeNewGeometry").outputs["Position"]
    sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], pos)
    x, y, z = sp.outputs["X"], sp.outputs["Y"], sp.outputs["Z"]
    # tilted, gently warped bedding so bands never close into contour rings
    s = math_(nt, "ADD", z, math_(nt, "MULTIPLY", x, 0.42))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", y, 0.17))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", noise_tex(nt, pos, 0.16, 1.5), 1.7))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", math_(nt, "SINE", math_(nt, "MULTIPLY", x, 0.42)), 0.12))
    # three fault planes: strata jump sideways across each plane (stepped blocks)
    def gt(a, b): return math_(nt, "GREATER_THAN", a, b)
    f1 = gt(math_(nt, "ADD", x, math_(nt, "MULTIPLY", y, 0.35)), 1.0)       # x + 0.35 y > 1.0
    f2 = gt(math_(nt, "SUBTRACT", y, math_(nt, "MULTIPLY", x, 0.45)), 0.5)   # y - 0.45 x > 0.5
    f3 = gt(math_(nt, "ADD", z, math_(nt, "MULTIPLY", x, 0.30)), -3.2)       # z + 0.30 x > -3.2
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", f1, 1.35))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", f2, -1.05))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", f3, 0.70))
    cv = node(nt, "ShaderNodeCombineXYZ"); put(nt, cv.inputs["X"], s)
    put(nt, cv.inputs["Y"], math_(nt, "MULTIPLY", x, 0.07))   # thickness varies sideways
    band = noise_tex(nt, cv.outputs[0], 0.46, 2.0)            # ~2.4x larger bands than v2
    dark, mid, light = (0.050, 0.056, 0.064), (0.125, 0.132, 0.140), (0.30, 0.31, 0.32)
    banded = mix(nt, ramp01(nt, band, 0.34, 0.62), dark, mid)
    banded = mix(nt, ramp01(nt, band, 0.56, 0.74), banded, light)
    mottled = mix(nt, ramp01(nt, noise_tex(nt, pos, 0.8, 3.0), 0.36, 0.66), dark, mid)
    col = mix(nt, ramp01(nt, noise_tex(nt, pos, 0.5, 2.0), 0.30, 0.56), mottled, banded)
    vein = math_(nt, "MULTIPLY", ramp01(nt, band, 0.405, 0.418), ramp01(nt, band, 0.440, 0.427))
    vein = math_(nt, "MULTIPLY", vein, ramp01(nt, noise_tex(nt, pos, 0.7, 2.0), 0.48, 0.60))
    col = mix(nt, vein, col, (0.26, 0.19, 0.10))
    # horizontal cracks (kept, but coarser and sparser)
    crack = ramp01(nt, noise_tex(nt, scaled(nt, pos, (1.3, 1.3, 0.12)), 1.0, 3.0), 0.585, 0.635)
    col = mix(nt, math_(nt, "MULTIPLY", crack, 0.8), col, (0.010, 0.012, 0.015))
    # dark soil just under the turf lip, ragged lower edge [suelo = soil]
    at = node(nt, "ShaderNodeAttribute"); at.attribute_name = "below"
    depth = math_(nt, "ADD", at.outputs["Fac"],
                  math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", noise_tex(nt, pos, 1.6, 3.0), 0.5), 1.0))
    earth = mix(nt, ramp01(nt, noise_tex(nt, pos, 4.0, 2.0), 0.4, 0.65), (0.014, 0.009, 0.006), (0.06, 0.038, 0.02))
    col = mix(nt, ramp01(nt, depth, 0.62, 0.36), col, earth)
    h = math_(nt, "ADD", band, math_(nt, "MULTIPLY", noise_tex(nt, pos, 1.6, 2.0), 0.35))
    h = math_(nt, "SUBTRACT", h, math_(nt, "MULTIPLY", crack, 0.45))
    bsdf_out(nt, col, 0.78, bump(nt, h, 0.5, 0.28))
    return m

def flat_mat(name, a, b, rough=0.85, scale=9.0):
    m, nt = new_mat(name)
    pos = node(nt, "ShaderNodeNewGeometry").outputs["Position"]
    bsdf_out(nt, mix(nt, ramp01(nt, noise_tex(nt, pos, scale, 2.0), 0.35, 0.65), a, b), rough)
    return m

# ---------------- vegetation ----------------
def mesh_from_bm(bm, name, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return bpy.data.objects.new(name, me)   # not linked: used only as an instance source

def cone(bm, z, r1, r2, h, seg, mat, rng, jit=0.0):
    a = [bm.verts.new((r1 * math.cos(6.2832 * i / seg) * (1 + rng.uniform(-jit, jit)),
                       r1 * math.sin(6.2832 * i / seg) * (1 + rng.uniform(-jit, jit)),
                       z + rng.uniform(-jit, jit) * h)) for i in range(seg)]
    b = [bm.verts.new((r2 * math.cos(6.2832 * i / seg), r2 * math.sin(6.2832 * i / seg), z + h)) for i in range(seg)]
    for i in range(seg):
        n = (i + 1) % seg
        bm.faces.new((a[i], a[n], b[n], b[i])).material_index = mat

def blob(bm, c, r, sz, mat, rng):
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in res["verts"]:
        k = r * (1 + rng.uniform(-0.3, 0.3))
        v.co = Vector((v.co.x * k, v.co.y * k, v.co.z * k * sz)) + Vector(c)
        for f in v.link_faces: f.material_index = mat

def deodar(rng, mats):
    bm = bmesh.new()
    cone(bm, 0, 0.035, 0.02, 0.2, 6, 1, rng)
    for i in range(6):
        cone(bm, 0.1 + i * 0.13, 0.27 * (1 - i / 7.5), 0.012, 0.2, 9, 0, rng, 0.22)
    return mesh_from_bm(bm, "deodar", mats)

def broadleaf(rng, mats, name):
    bm = bmesh.new()
    cone(bm, 0, 0.04, 0.025, 0.25, 6, 1, rng)
    for c, r in (((0, 0, 0.36), 0.2), ((0.12, 0.05, 0.29), 0.13), ((-0.1, -0.08, 0.31), 0.14)):
        blob(bm, c, r, 0.8, 0, rng)
    if name == "burans":
        for _ in range(14):
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(0, 1)))).normalized()
            blob(bm, Vector((0, 0, 0.36)) + d * 0.2, 0.035, 0.8, 2, rng)
    return mesh_from_bm(bm, name, mats)

def tuft(rng, mats):
    bm = bmesh.new()
    for _ in range(9):
        a, r = rng.uniform(0, 6.283), rng.uniform(0, 0.07)
        b = Vector((r * math.cos(a), r * math.sin(a), -0.01))
        s = Vector((-math.sin(a), math.cos(a), 0)) * 0.012
        tip = b + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, rng.uniform(0.07, 0.14)))
        bm.faces.new([bm.verts.new(b - s), bm.verts.new(b + s), bm.verts.new(tip)])
    return mesh_from_bm(bm, "tuft", mats)

def rock(rng, mats):
    bm = bmesh.new()
    blob(bm, (0, 0, 0.04), 0.14, 0.65, 0, rng)
    return mesh_from_bm(bm, "boulder", mats)

def instancer(name, proto, pts):
    """pts: list of (position, scale, yaw). One Geometry Nodes object per prototype."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([p[0] for p in pts], [], [])
    for an, data in (("scl", [(s, s, s) for _, s, _ in pts]), ("rot", [(0, 0, y) for _, _, y in pts])):
        at = me.attributes.new(an, "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", [c for v in data for c in v])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints")
    info = ng.nodes.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = proto
    ng.links.new(gi.outputs[0], iop.inputs["Points"])
    ng.links.new(info.outputs["Geometry"], iop.inputs["Instance"])
    for an, sock in (("scl", "Scale"), ("rot", "Rotation")):
        na = ng.nodes.new("GeometryNodeInputNamedAttribute"); na.data_type = "FLOAT_VECTOR"
        na.inputs["Name"].default_value = an
        out = next(o for o in na.outputs if o.enabled and o.name == "Attribute")
        ng.links.new(out, iop.inputs[sock])
    ng.links.new(iop.outputs[0], go.inputs[0])
    ob.modifiers.new("scatter", "NODES").node_group = ng

def scatter(hill, rng, rim, lip):
    me = hill.data
    tops = [p for p in me.polygons if p.material_index == 0]
    cum, tot = [], 0.0
    for p in tops:
        tot += p.area; cum.append(tot)
    def samples(n):
        for p in rng.choices(tops, cum_weights=cum, k=n):
            vs = [me.vertices[i].co for i in p.vertices]
            if len(vs) == 4 and rng.random() < 0.5: vs = [vs[0], vs[2], vs[3]]
            u, v = rng.random(), rng.random()
            if u + v > 1: u, v = 1 - u, 1 - v
            yield vs[0] + (vs[1] - vs[0]) * u + (vs[2] - vs[0]) * v, p.normal
    bark = flat_mat("bark", (0.05, 0.03, 0.018), (0.09, 0.055, 0.03))
    dleaf = flat_mat("deodar_leaf", (0.008, 0.035, 0.022), (0.03, 0.075, 0.04))
    oleaf = flat_mat("oak_leaf", (0.03, 0.065, 0.012), (0.09, 0.12, 0.025))
    red = flat_mat("burans_red", (0.35, 0.004, 0.006), (0.55, 0.025, 0.04))
    blade = flat_mat("blade", (0.10, 0.17, 0.02), (0.30, 0.27, 0.07), 0.9, 1.3)
    stone = flat_mat("stone", (0.09, 0.09, 0.08), (0.25, 0.24, 0.21))
    protos = {"deodar": deodar(rng, [dleaf, bark]), "oak": broadleaf(rng, [oleaf, bark], "oak"),
              "burans": broadleaf(rng, [oleaf, bark, red], "burans"),
              "tuft": tuft(rng, [blade]), "boulder": rock(rng, [stone])}
    pts = {k: [] for k in protos}
    nf = max(0, int(round(60000 * float(P.get("forest_density", 1.0)))))
    nm = max(0, int(round(110000 * float(P.get("meadow_density", 1.0)))))
    nrt = max(0, int(round(3200 * float(P.get("rim_tuft_density", 1.0)))))
    sp = P.get("species") or {}
    wd, wo, wb = float(sp.get("deodar", 1.0)), float(sp.get("oak", 1.0)), float(sp.get("burans", 1.0))
    for co, n in samples(nf):                          # forest [arboles = trees]
        lim = TREELINE + 1.1 * fbm(co.x * 0.6, co.y * 0.6, 51.0)
        if co.z > lim or n.z < 0.60: continue
        patch = fbm(co.x * 0.55, co.y * 0.55, 61.0)
        if patch < -0.10 or rng.random() > 0.55: continue
        stunt = 1.0 - 0.65 * smooth(lim - 1.1, lim, co.z)
        kind = "deodar"
        if fbm(co.x * 0.4, co.y * 0.4, 71.0) > 0.04:
            bw, ow = 0.09 * max(0.0, wb), 0.91 * max(0.0, wo)
            kind = "burans" if (bw + ow) > 0 and rng.random() * (bw + ow) < bw else "oak"
        elif wd < 1.0 and rng.random() > max(0.0, wd):
            kind = "oak"
        pts[kind].append((co - Vector((0, 0, 0.04)), stunt * rng.uniform(0.6, 1.1), rng.uniform(0, 6.283)))
    for co, n in samples(nm):                          # meadow tufts
        if n.z > 0.76 and co.z > TREELINE - 0.8 and not (co.z > 3.7 + 0.5 * noise.noise(co * 3.0)):
            pts["tuft"].append((co.copy(), rng.uniform(0.55, 1.15), rng.uniform(0, 6.283)))
    for co, n in samples(2500):
        if 0.55 < n.z < 0.85 or rng.random() < 0.03:
            pts["boulder"].append((co - Vector((0, 0, 0.03)), rng.uniform(0.25, 1.0) ** 2 * 1.4, rng.uniform(0, 6.283)))
    for kind, count, lo, hi in (("tuft", nrt, 0.6, 1.5), ("boulder", 170, 0.3, 1.3)):   # rim
        for _ in range(count):
            i = rng.randrange(len(rim))
            co = rim[i].lerp(lip[i], rng.uniform(-0.6, 0.95))
            pts[kind].append((co - Vector((0, 0, 0.03)), rng.uniform(lo, hi), rng.uniform(0, 6.283)))
    total = 0
    for k, v in pts.items():
        n = len(protos[k].data.vertices) * len(v)
        total += n
        print("SCATTER", k, len(v), "instances", n, "verts")
        if v: instancer("sc_" + k, protos[k], v)
    print("TOTAL instanced vertices", total)

# ---------------- underside details ----------------
def tube(name, points, radius, mat, taper=True):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = radius; cu.bevel_resolution = 1; cu.use_fill_caps = True
    sp = cu.splines.new("POLY"); sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
        sp.points[i].radius = 1.0 - 0.9 * i / (len(points) - 1) if taper else 1.0
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob)

def roots(lip, rng):
    root = flat_mat("root", (0.030, 0.020, 0.012), (0.09, 0.06, 0.035))
    for k in range(230):
        i = rng.randrange(len(lip))
        out = Vector((lip[i].x, lip[i].y, 0)).normalized()
        p = lip[i] - out * 0.1 - Vector((0, 0, 0.08))
        L = rng.uniform(0.25, 1.0) if k < 170 else rng.uniform(1.0, 2.4)
        pts = [p + out * (0.12 * math.sin(s * 0.5)) + Vector((noise.noise(p + Vector((s, 0, 0))) * 0.25,
               noise.noise(p + Vector((0, s, 0))) * 0.25, -L * s / 8)) for s in range(9)]
        tube("root%d" % k, pts, rng.uniform(0.012, 0.045), root)

def waterfall(surf, z_end, rng):
    out = Vector((math.cos(FALL_TH), math.sin(FALL_TH), 0))
    side = Vector((-out.y, out.x, 0))
    edge = rim_radius(FALL_TH)
    water, nt = new_mat("water")   # [agua = water]
    pos = node(nt, "ShaderNodeNewGeometry").outputs["Position"]
    b = node(nt, "ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.72, 0.84, 0.92, 1)
    b.inputs["Roughness"].default_value = 0.3
    at = node(nt, "ShaderNodeAttribute"); at.attribute_name = "fade"
    streak = noise_tex(nt, scaled(nt, pos, (7, 7, 0.5)), 1.0, 3.0)
    put(nt, b.inputs["Alpha"], math_(nt, "MULTIPLY", ramp01(nt, streak, 0.35, 0.65), at.outputs["Fac"]))
    o = node(nt, "ShaderNodeOutputMaterial"); nt.links.new(b.outputs[0], o.inputs[0])
    if hasattr(water, "blend_method"): water.blend_method = "BLEND"
    objs = []
    for k in range(5):
        off = side * rng.uniform(-0.14, 0.14)
        w = rng.uniform(0.018, 0.045)
        line = []
        for j in range(6):   # lip run: from 0.4 inside the rim to past the overhang
            d = edge - 0.4 + 0.9 * j / 5
            p = out * d + off
            p.z = surf(out.x * min(d, edge), out.y * min(d, edge), min(d / edge, 1.0)) + 0.05
            line.append((p, 1.0))
        top = line[-1][0]
        for j in range(1, 25):
            u = j / 24
            p = top + out * (1.6 * math.sqrt(u))
            p.z = top.z + (z_end - top.z) * u ** 1.5
            line.append((p, 1.0 - smooth(0.35, 1.0, u)))
        verts, faces, fade = [], [], []
        for j, (p, f) in enumerate(line):
            wj = w * (1.0 + 3.0 * j / len(line))   # spreads into mist
            verts += [p - side * wj, p + side * wj]; fade += [f, f]
        for j in range(len(line) - 1):
            faces.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
        me = bpy.data.meshes.new("fall"); me.from_pydata(verts, [], faces); me.materials.append(water)
        me.attributes.new("fade", "FLOAT", "POINT").data.foreach_set("value", fade)
        ob = bpy.data.objects.new("fall%d" % k, me)
        bpy.context.scene.collection.objects.link(ob)
        objs.append(ob)
    return objs

# ---------------- backdrop, cloud sea, sky, light ----------------
def emit_mat(name, color_fn, alpha_fn=None):
    m, nt = new_mat(name)
    g = node(nt, "ShaderNodeNewGeometry")
    em = node(nt, "ShaderNodeEmission")
    put(nt, em.inputs["Color"], color_fn(nt, g))
    out = em.outputs[0]
    if alpha_fn:
        tr = node(nt, "ShaderNodeBsdfTransparent")
        ms = node(nt, "ShaderNodeMixShader")
        put(nt, ms.inputs[0], alpha_fn(nt, g))
        nt.links.new(tr.outputs[0], ms.inputs[1]); nt.links.new(out, ms.inputs[2])
        out = ms.outputs[0]
        if hasattr(m, "blend_method"): m.blend_method = "BLEND"
    o = node(nt, "ShaderNodeOutputMaterial"); nt.links.new(out, o.inputs[0])
    return m

# Far mountain silhouettes: control points (azimuth offset deg, height). Ends = 0 anchors,
# inner points zig-zag between sharp summits (cusps) and saddles. [montana = mountain]
HERO_NEAR = (
    # Nanda Devi twin summit: two sharp tops, saddle between
    {"c": -6.0, "pts": [(-14.5, 0), (-12.0, 14), (-10.8, 34), (-9.3, 42.5), (-8.2, 38.0), (-7.2, 36.0),
                        (-6.0, 33.4), (-4.8, 36.4), (-3.6, 39.2), (-2.5, 35.5), (-1.2, 30.0), (1.0, 19.0), (4.5, 0)]},
    # Trishul: three points, centre highest
    {"c": 16.0, "pts": [(-11.0, 0), (-8.5, 15), (-5.4, 29.6), (-4.0, 25.0), (-2.2, 25.4), (0.0, 36.4),
                        (2.1, 25.8), (3.7, 24.6), (5.2, 29.2), (8.0, 16.0), (10.5, 0)]},
    # Panchachuli: five points in a row
    {"c": -28.0, "pts": [(-13.0, 0), (-11.6, 15), (-9.0, 24.6), (-7.9, 22.6), (-6.75, 20.2), (-5.6, 23.0),
                         (-4.5, 28.8), (-3.4, 24.8), (-2.25, 23.2), (-1.1, 27.6), (0.0, 34.2), (1.1, 28.0),
                         (2.25, 23.8), (3.4, 25.2), (4.5, 29.0), (5.6, 23.8), (6.75, 20.4), (7.9, 22.2),
                         (9.0, 24.4), (10.7, 15.5), (12.5, 0)]},
)
HERO_FAR = (
    {"c": -44.0, "pts": [(-8.0, 0), (-4.5, 24), (-2.0, 40), (0.0, 34), (2.4, 33), (5.0, 27), (8.0, 0)]},
    {"c": -16.0, "pts": [(-7.0, 0), (-3.0, 28), (0.0, 41.5), (3.0, 29), (6.5, 0)]},
    {"c": 2.0, "pts": [(-7.0, 0), (-4.0, 26), (-1.2, 43), (0.8, 36), (2.6, 38.5), (5.0, 26), (7.5, 0)]},
    {"c": 34.0, "pts": [(-9.0, 0), (-5.0, 22), (-2.4, 37), (0.0, 30), (2.6, 34.5), (5.0, 25), (8.5, 0)]},
)

def massif_h(az, massifs):
    """Piecewise-linear silhouette height at azimuth az (max over all massifs)."""
    best = 0.0
    for m in massifs:
        x = (az - m["c"] + 180.0) % 360.0 - 180.0
        pts = m["pts"]
        if x <= pts[0][0] or x >= pts[-1][0]: continue
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                y = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
                if y > best: best = y
                break
    return best

def far_range(sun):
    BASE = -42.0
    def peaks_mat(name, fog_base, fog_h, snow_lo, snow_hi, wobble, lit_snow, lit_rock):
        def fn(nt, g):
            sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], g.outputs["Position"])
            dot = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
            put(nt, dot.inputs[0], g.outputs["True Normal"]); dot.inputs[1].default_value = sun
            SUN_SOCKETS.append(dot.inputs[1])
            lit = ramp01(nt, dot.outputs["Value"], 0.0, 0.45)
            n = noise_tex(nt, g.outputs["Position"], 0.09, 8.0)
            zz = math_(nt, "ADD", sp.outputs["Z"], math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", n, 0.5), wobble))
            snow = ramp01(nt, zz, snow_lo, snow_hi)
            snowc = mix(nt, lit, (0.20, 0.32, 0.66), lit_snow)
            rockc = mix(nt, lit, (0.045, 0.085, 0.19), lit_rock)
            col = mix(nt, snow, rockc, snowc)
            fog = math_(nt, "ADD", fog_base, math_(nt, "MULTIPLY", ramp01(nt, sp.outputs["Z"], -20, -38), fog_h))
            return mix(nt, fog, col, HAZE)
        return emit_mat(name, fn)

    def build(name, ring, mat, NA, NR, bg_fn, massifs, sharp_k):
        verts, faces = [], []
        for j in range(NR + 1):
            t = j / NR
            r = ring[0] + (ring[1] - ring[0]) * t
            for i in range(NA):
                az = 360.0 * i / NA
                d = direction(az + 180, 0)        # peak seen by camera at az sits opposite it
                bg = bg_fn(d)
                hero = massif_h(az, massifs)
                h = max(bg, hero)
                sharp = clamp((hero - bg) / 10.0) if hero > bg else 0.0
                prof = max(0.0, 1 - abs(t - 0.6) / 0.6)
                rough = (ridged(d.x * r * 0.09, d.y * r * 0.09) - 0.45) * (11 - 7 * sharp * sharp_k)
                z = BASE + h * prof ** 1.2 + rough * prof
                verts.append((d.x * r, d.y * r, z))
        for j in range(NR):
            for i in range(NA):
                a, b = j * NA + i, j * NA + (i + 1) % NA
                faces.append((a, a + NA, b + NA, b))
        me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat)
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        if hasattr(ob, "visible_shadow"): ob.visible_shadow = False

    m_near = peaks_mat("far_near", 0.08, 0.47, -25, -21, 20, (1.35, 0.86, 0.56), (0.20, 0.17, 0.19))
    build("FarRange", (150, 205), m_near, 720, 24,
          lambda d: 8 + 11 * ridged(d.x * 4, d.y * 4), HERO_NEAR, 1.0)
    # second, fainter range further back: peeks above the saddles, fades into haze
    m_far = peaks_mat("far_far", 0.34, 0.42, -17, -12, 14, (1.10, 0.78, 0.58), (0.16, 0.16, 0.19))
    build("FarRange2", (240, 300), m_far, 360, 8,
          lambda d: 20 + 9 * ridged(d.x * 2.3 + 5, d.y * 2.3), HERO_FAR, 0.6)

def cloud_sea(z):
    cc = float(P.get("cloud_cover", 0.5))
    shift = (0.5 - cc) * 0.45            # more cover => lower noise threshold
    root = bpy.data.objects.new("cloud_drift", None)
    bpy.context.scene.collection.objects.link(root)
    for k, (dz, cover) in enumerate(((0.0, 0.40), (1.6, 0.50))):
        cover = clamp(cover + shift, 0.05, 0.95)
        def col(nt, g):
            n = noise_tex(nt, g.outputs["Position"], 0.11, 7.0)   # [nube = cloud]
            return mix(nt, ramp01(nt, n, 0.45, 0.70), (0.22, 0.32, 0.52), (0.72, 0.58, 0.50))
        def alpha(nt, g, cover=cover):
            n = noise_tex(nt, scaled(nt, g.outputs["Position"], (1, 1.6, 1)), 0.055, 9.0)
            d = node(nt, "ShaderNodeVectorMath", operation="LENGTH"); put(nt, d.inputs[0], g.outputs["Position"])
            edge = ramp01(nt, d.outputs["Value"], 160, 100)
            return math_(nt, "MULTIPLY", ramp01(nt, n, cover, cover + 0.17), edge)
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=170, segments=64)
        ob = mesh_from_bm(bm, "cloud%d" % k, [emit_mat("cloud%d" % k, col, alpha)])
        ob.location.z = z + dz
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = root
        if hasattr(ob, "visible_shadow"): ob.visible_shadow = False
    return root

def billows(z, sun, rng):
    """Soft cumulus far outside the camera orbit, to break the flat horizon."""
    def col(nt, g):
        dot = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
        put(nt, dot.inputs[0], g.outputs["Normal"]); dot.inputs[1].default_value = sun
        SUN_SOCKETS.append(dot.inputs[1])
        return mix(nt, ramp01(nt, dot.outputs["Value"], -0.3, 0.8), (0.25, 0.35, 0.57), (0.90, 0.68, 0.54))
    def alpha(nt, g):
        lw = node(nt, "ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
        soft = ramp01(nt, lw.outputs["Facing"], 0.85, 0.15)
        n = ramp01(nt, noise_tex(nt, g.outputs["Position"], 0.3, 6.0), 0.32, 0.66)
        return math_(nt, "MULTIPLY", soft, n)
    mat = emit_mat("billow", col, alpha)
    protos = []
    for k in range(4):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        for v in bm.verts:
            v.co *= 1.0 + 0.6 * noise.noise(v.co * 2.1 + Vector((k * 7.0, 0, 0)))
        for f in bm.faces: f.smooth = True
        protos.append(mesh_from_bm(bm, "billow%d" % k, [mat]).data)
    root = bpy.data.objects.new("billow_root", None)
    bpy.context.scene.collection.objects.link(root)
    for c in range(34):
        a, rad = rng.uniform(0, 6.283), rng.uniform(80, 145)
        size = rng.uniform(4, 10)
        for p in range(4):
            ob = bpy.data.objects.new("billow", protos[rng.randrange(4)])
            s = size * rng.uniform(0.55, 1.0)
            ob.location = (rad * math.cos(a) + rng.uniform(-1, 1) * size,
                           rad * math.sin(a) + rng.uniform(-1, 1) * size, z + s * 0.25)
            ob.scale = (s, s, s * rng.uniform(0.38, 0.6))
            bpy.context.scene.collection.objects.link(ob)
            ob.parent = root
            if hasattr(ob, "visible_shadow"): ob.visible_shadow = False
    return root

def sky_and_sun(states):
    su0 = states[0]["sun"]
    az0, el0 = float(su0["az"]), float(su0["el"])
    w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    tc = node(nt, "ShaderNodeTexCoord")
    gen = tc.outputs["Generated"]
    sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], gen)
    z = sp.outputs["Z"]
    # 1 = looking toward the sun azimuth, 0 = looking away from it
    sun_h = Vector((math.sin(math.radians(az0)), -math.cos(math.radians(az0)), 0.0))
    dot = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
    put(nt, dot.inputs[0], gen); dot.inputs[1].default_value = sun_h
    SKY_SUN_SOCKETS.append(dot.inputs[1])
    sunw = ramp01(nt, dot.outputs["Value"], -0.25, 1.0)
    # warm golden horizon toward the sun, cool blue-grey away from it; fades to blue zenith
    horizon = mix(nt, sunw, (0.36, 0.50, 0.74), (1.05, 0.60, 0.27))
    col = mix(nt, ramp01(nt, z, 0.30, 0.0), (0.14, 0.32, 0.68), horizon)
    col = mix(nt, ramp01(nt, z, 0.12, 0.85), col, (0.012, 0.065, 0.27))
    # extra sun glow hugging the horizon near the sun azimuth
    glow = math_(nt, "MULTIPLY", ramp01(nt, dot.outputs["Value"], 0.35, 1.0), ramp01(nt, z, 0.42, 0.0))
    col = mix(nt, math_(nt, "MULTIPLY", glow, 0.85), col, (1.30, 0.80, 0.38))
    col = mix(nt, ramp01(nt, z, -0.02, -0.35), col, HAZE)
    # thin high cirrus: gives the look-up shot atmosphere without occluding anything
    wisp = noise_tex(nt, scaled(nt, tc.outputs["Generated"], (1.2, 4.5, 5.0)), 1.4, 9.0)
    wisp = math_(nt, "MULTIPLY", ramp01(nt, wisp, 0.50, 0.75), ramp01(nt, z, 0.02, 0.3))
    wcol = mix(nt, sunw, (0.62, 0.62, 0.68), (1.00, 0.74, 0.55))
    col = mix(nt, math_(nt, "MULTIPLY", wisp, 0.55), col, wcol)
    bg = node(nt, "ShaderNodeBackground"); put(nt, bg.inputs["Color"], col)
    bg.inputs["Strength"].default_value = float(P.get("world_strength", 0.55))
    o = node(nt, "ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], o.inputs[0])
    def sun(name, vec, energy, color, shadow):
        l = bpy.data.lights.new(name, "SUN"); l.energy = energy; l.color = color
        l.angle = math.radians(0.53); l.use_shadow = shadow
        ob = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(ob)
        ob.rotation_euler = (-vec).to_track_quat("-Z", "Y").to_euler()
    s = Vector(su0["direction"])
    sun("sun", s, float(su0["energy"]), tuple(su0["color"]), True)
    # fake cloud-sea bounce so the underside is readable [luz = light]
    sun("bounce", Vector((0.4, -0.3, -0.85)).normalized(), 2.7, (0.70, 0.78, 1.0), False)
    return s

def perched_ledge(rng):
    """One small detached rock ledge floating just outside the rim (near the first bite)."""
    stone = flat_mat("ledge_stone", (0.075, 0.075, 0.07), (0.21, 0.20, 0.18))
    moss = flat_mat("ledge_moss", (0.05, 0.09, 0.02), (0.14, 0.17, 0.04))
    a = 0.95
    rr = rim_radius(a)
    zr = top_height(rr * math.cos(a), rr * math.sin(a), 1.0)
    dist = rr + 2.1
    c = Vector((dist * math.cos(a), dist * math.sin(a), zr - 0.9))
    parts = (((0.0, 0.0, 0.0), 1.35, 0.42, stone), ((0.95, 0.55, 0.25), 0.55, 0.70, stone),
             ((-0.85, -0.45, -0.10), 0.45, 0.60, stone), ((-0.15, 0.10, 0.42), 0.82, 0.20, moss))
    for k, (off, rad, sz, mat) in enumerate(parts):
        bm = bmesh.new()
        blob(bm, (0, 0, 0), rad, sz, 0, rng)
        me = bpy.data.meshes.new("ledge%d" % k); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        ob = bpy.data.objects.new("ledge%d" % k, me)
        ob.location = (c.x + off[0], c.y + off[1], c.z + off[2])
        bpy.context.scene.collection.objects.link(ob)

# ---------------- camera [camara] ----------------
def build_camera(states, tl):
    """Camera from the shared evaluator: position, continuous Euler, lens, focus, fstop."""
    cam = bpy.data.cameras.new("cam"); ob = bpy.data.objects.new("cam", cam)
    sc = bpy.context.scene; sc.collection.objects.link(ob); sc.camera = ob
    cam.sensor_width = 36
    cam.clip_end = 1000
    cam.dof.use_dof = bool(tl.get("dof", True))
    prev_euler = None
    for f, st in enumerate(states):
        c = st["camera"]
        ob.location = c["position"]
        qx, qy, qz, qw = c["quaternion"]          # evaluator [x,y,z,w] -> Blender (w,x,y,z)
        q = Quaternion((qw, qx, qy, qz))
        e = q.to_euler("XYZ", prev_euler) if prev_euler is not None else q.to_euler("XYZ")
        prev_euler = e.copy()
        ob.rotation_euler = e
        ob.keyframe_insert("location", frame=f); ob.keyframe_insert("rotation_euler", frame=f)
        cam.lens = 18.0 / math.tan(math.radians(c["fov"]) / 2.0)   # fov = horizontal degrees
        cam.keyframe_insert("lens", frame=f)
        cam.clip_start = c["near_clip"]
        cam.dof.aperture_fstop = c["fstop"]
        cam.dof.keyframe_insert("aperture_fstop", frame=f)
        cam.dof.focus_distance = c["focus_distance"]
        cam.dof.keyframe_insert("focus_distance", frame=f)
    return ob

def animate_sun(states):
    """Keyframe sun light + sky azimuth + far-peak/billow lighting when sun keys animate."""
    first = states[0]["sun"]
    varies = any(abs(s["sun"]["az"] - first["az"]) > 1e-6 or abs(s["sun"]["el"] - first["el"]) > 1e-6
                 or abs(s["sun"]["energy"] - first["energy"]) > 1e-6 for s in states)
    if not varies:
        return
    sun_ob = bpy.data.objects.get("sun")
    for f, st in enumerate(states):
        su = st["sun"]
        d = Vector(su["direction"])
        if sun_ob is not None:
            sun_ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            sun_ob.keyframe_insert("rotation_euler", frame=f)
            sun_ob.data.energy = float(su["energy"]); sun_ob.data.color = tuple(su["color"])
            sun_ob.data.keyframe_insert("energy", frame=f); sun_ob.data.keyframe_insert("color", frame=f)
        hv = Vector((math.sin(math.radians(su["az"])), -math.cos(math.radians(su["az"])), 0.0))
        for sock in SKY_SUN_SOCKETS:
            sock.default_value = hv; sock.keyframe_insert("default_value", frame=f)
        for sock in SUN_SOCKETS:
            sock.default_value = d; sock.keyframe_insert("default_value", frame=f)

def animate_env(states, cloud_root=None, billow_root=None, fall_objs=None):
    """Cloud drift offset, billows go-and-return turn, waterfall scroll from evaluator."""
    fall_root = None
    if fall_objs:
        fall_root = bpy.data.objects.new("waterfall_scroll", None)
        bpy.context.scene.collection.objects.link(fall_root)
        for ob in fall_objs:
            ob.parent = fall_root
    for f, st in enumerate(states):
        c = st["env"]["clouds"]
        if cloud_root is not None:
            cloud_root.location = (c["offset"][0], c["offset"][1], 0.0)
            cloud_root.keyframe_insert("location", frame=f)
        b = st["env"]["billows"]
        if billow_root is not None:
            billow_root.rotation_euler = (0.0, 0.0, math.radians(b["rotation_deg"]))
            billow_root.keyframe_insert("rotation_euler", frame=f)
        if fall_root is not None:
            fall_root.location = (0.0, 0.0, st["env"]["waterfall"]["scroll_z"])
            fall_root.keyframe_insert("location", frame=f)

# ---------------- optional motion objects (birds, prayer flags) ----------------
def _emit_color(name, color):
    m, nt = new_mat(name)
    em = node(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = (float(color[0]), float(color[1]), float(color[2]), 1.0)
    o = node(nt, "ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], o.inputs[0])
    return m

def _mesh_obj(name, verts, faces, mat, parent):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob

def _box_verts(sx, sy, sz):
    x, y, z = sx * 0.5, sy * 0.5, sz * 0.5
    return [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
            (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]

BOX_FACES = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]

def build_motion_objects(states):
    """Birds (orbit/bob + two flapping wings) and flag strings (hinged flags), from state."""
    sc = bpy.context.scene
    first = states[0]["objects"]
    for oi, o0 in enumerate(first):
        otype = o0.get("type")
        if otype == "bird":
            root = bpy.data.objects.new("bird%s" % o0["id"], None); sc.collection.objects.link(root)
            root.empty_display_size = 0.3
            mat = _emit_color("bird_mat", (0.045, 0.045, 0.05))
            _mesh_obj("bird%s_body" % o0["id"], _box_verts(0.55, 0.10, 0.08), BOX_FACES, mat, root)
            wings = []
            for sgn in (1.0, -1.0):
                wv = [(0.16, 0.0, 0.0), (-0.22, sgn * 0.62, 0.0), (-0.05, sgn * 0.50, 0.0),
                      (-0.30, sgn * 0.42, 0.0), (-0.20, 0.0, 0.0)]
                wf = [(0, 1, 2), (0, 2, 4), (4, 2, 3)]
                wings.append((sgn, _mesh_obj("bird%s_wing%s" % (o0["id"], "L" if sgn > 0 else "R"),
                                             wv, wf, mat, root)))
            for f, st in enumerate(states):
                o = st["objects"][oi]
                root.location = o["location"]; root.scale = o["scale"]
                root.rotation_euler = tuple(math.radians(v) for v in o["rotation_deg"])
                root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
                root.keyframe_insert("scale", frame=f)
                flap = math.radians(o.get("flap_deg", 0.0))
                for sgn, w in wings:
                    w.rotation_euler = (sgn * flap, 0.0, 0.0)
                    w.keyframe_insert("rotation_euler", frame=f)
        elif otype in ("flags", "flag_string", "prayer_flags"):
            root = bpy.data.objects.new("flags%s" % o0["id"], None); sc.collection.objects.link(root)
            root.empty_display_size = 0.3
            count = len(o0.get("flags") or [])
            spacing = float(o0.get("spacing", 0.3))
            hinges, mats = [], {}
            for i in range(count):
                col = o0["flags"][i]["color"]
                key = tuple(round(c, 4) for c in col)
                if key not in mats:
                    mats[key] = _emit_color("flag_%s_%d" % (o0["id"], len(mats)), col)
                h = bpy.data.objects.new("flags%s_hinge%d" % (o0["id"], i), None)
                sc.collection.objects.link(h); h.parent = root
                h.location = (0.0, i * spacing, 0.0)
                fv = [(0.0, -0.11, 0.0), (0.0, 0.11, 0.0), (0.0, 0.11, -0.30), (0.0, -0.11, -0.30)]
                _mesh_obj("flags%s_cloth%d" % (o0["id"], i), fv, [(0, 1, 2, 3)], mats[key], h)
                hinges.append(h)
            for f, st in enumerate(states):
                o = st["objects"][oi]
                root.location = o["location"]; root.scale = o["scale"]
                root.rotation_euler = tuple(math.radians(v) for v in o["rotation_deg"])
                root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
                root.keyframe_insert("scale", frame=f)
                for h, fl in zip(hinges, o.get("flags") or []):
                    h.rotation_euler = (0.0, math.radians(fl["hinge_deg"]), 0.0)
                    h.keyframe_insert("rotation_euler", frame=f)

# ---------------- render ----------------
def try_set(obj, attr, *values):
    for v in values:
        try:
            setattr(obj, attr, v); return True
        except (TypeError, AttributeError):
            pass
    return False

def setup_render(tl, engine, states):
    sc = bpy.context.scene
    res = tl.get("resolution", [1280, 720])
    if isinstance(res, str): res = [int(v) for v in res.lower().split("x")]
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = int(round(100 * tl.get("scale", 1.0)))
    sc.render.fps = tl["fps"]
    sc.frame_start, sc.frame_end = 0, tl["frames"] - 1
    sc.render.image_settings.file_format = "PNG"
    if engine.upper() == "CYCLES":
        sc.render.engine = "CYCLES"
        c = sc.cycles
        c.samples = tl.get("samples", 128)
        c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02
        c.use_denoising = True
        try_set(c, "denoiser", "OPENIMAGEDENOISE")
        c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 2
        c.transparent_max_bounces = 32; c.sample_clamp_indirect = 8.0
        c.caustics_reflective = False; c.caustics_refractive = False
        sc.render.use_persistent_data = True
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                if not try_set(prefs, "compute_device_type", kind): continue
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == kind]
                if gpus:
                    for d in prefs.devices: d.use = d.type == kind
                    c.device = "GPU"; print("GPU", kind); break
        except Exception as e:
            print("GPU setup failed, using CPU:", e)
    else:
        try_set(sc.render, "engine", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE")
        ee = sc.eevee
        ee.taa_render_samples = tl.get("eevee_samples", 16)
        for attr, v in (("use_gtao", True), ("use_soft_shadows", True), ("shadow_cascade_size", "2048")):
            if hasattr(ee, attr): try_set(ee, attr, v)
    vs = sc.view_settings
    try_set(vs, "view_transform", "AgX", "Filmic")
    try_set(vs, "look", "AgX - Medium High Contrast", "Medium High Contrast")
    sc.render.motion_blur_shutter = 0.35
    sc.render.use_motion_blur = any(bool(st["camera"]["motion_blur"]) for st in states)
    for f, st in enumerate(states):        # exposure follows the evaluator
        vs.exposure = st["camera"]["exposure"]
        vs.keyframe_insert("exposure", frame=f)

def main():
    global OFF
    t0 = time.time()
    a = args()
    with open(a.timeline, encoding="utf-8-sig") as fh: tl = json.load(fh)
    if a.samples is not None: tl["samples"] = a.samples
    if a.scale is not None: tl["scale"] = a.scale
    P = apply_params(tl, a.seed)
    seed = int(P["seed"])
    rng = random.Random(seed)   # [semilla = seed]
    OFF = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    SUN_SOCKETS.clear(); SKY_SUN_SOCKETS.clear()
    states = motion_states(tl)                          # one pure evaluation per frame
    cloud_z = float(states[0]["env"]["clouds"]["level"])
    fall = bool(P.get("waterfall", False))
    hill, rim, lip, bottom, surf = build_hill([top_material(), under_material()], fall)
    build_cabin(surf)
    scatter(hill, rng, rim, lip)
    roots(lip, rng)
    fall_objs = waterfall(surf, max(cloud_z, bottom + 1.0), rng) if fall else []   # never below island
    sun = sky_and_sun(states)
    if P.get("far_peaks", True): far_range(sun)
    cloud_root = cloud_sea(cloud_z)
    billow_root = billows(cloud_z, sun, rng)
    perched_ledge(rng)
    build_camera(states, tl)
    animate_sun(states)
    animate_env(states, cloud_root, billow_root, fall_objs)
    build_motion_objects(states)
    setup_render(tl, a.engine or tl.get("engine", "EEVEE"), states)
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    sc = bpy.context.scene
    print("BUILD seconds %.1f" % (time.time() - t0))
    if a.frame is not None:                 # single still
        fn = os.path.join(out, "frame_%04d.png" % a.frame)
        if a.overwrite or not os.path.exists(fn):
            sc.frame_set(a.frame)
            sc.render.filepath = fn
            bpy.ops.render.render(write_still=True)
        else:
            print("SKIP exists", fn)
    else:                                   # resumable frame range (--start/--end inclusive)
        n = tl["frames"]
        s = 0 if a.start is None else max(0, a.start)
        e = n - 1 if a.end is None else min(n - 1, a.end)
        for f in range(s, e + 1):
            fn = os.path.join(out, "frame_%04d.png" % f)
            if not a.overwrite and os.path.exists(fn):
                print("SKIP exists", fn); continue
            t1 = time.time()
            sc.frame_set(f)
            sc.render.filepath = fn
            bpy.ops.render.render(write_still=True)
            print("FRAME %d done %.1fs" % (f, time.time() - t1))

if __name__ == "__main__":
    main()
