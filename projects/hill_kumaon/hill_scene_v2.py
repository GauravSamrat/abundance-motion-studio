"""Kumaon hero hill. Blender 4.x, headless, pure bpy.
blender -b --factory-startup -P hill_scene.py -- --timeline timeline.json --out frames --engine EEVEE
Optional: --seed 7  --frame 140 (single still)  --blend scene.blend
1 unit is about 100 m (stylised: trees are oversized so they read)."""
import bpy, bmesh, sys, os, json, math, random, argparse, time
from mathutils import Vector, noise

R = 10.0          # hill radius
TREELINE = 2.45   # z of the upper forest limit [bosque = forest]
HAZE = (0.28, 0.42, 0.66)
FALL_TH = 2 * math.pi * 0.79   # waterfall angle (south rim) [cascada = waterfall]
SUN_AZ, SUN_EL = -65.0, 19.0   # same azimuth convention as the camera [sol = sun]

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--timeline", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--engine", default=None)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--frame", type=int, default=None)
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

def rim_radius(th):
    c, s = math.cos(th), math.sin(th)
    jag = 0.035 * fbm(c * 9.0, s * 9.0, 7.0)
    return R * (1.0 + 0.30 * fbm(c * 1.7, s * 1.7, 5.0) + jag - 0.12 * s * s)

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
    step = 0.62
    q = (d + fold) / step
    k = math.floor(q)
    terr = (k + smooth(0.55, 1.0, q - k)) * step - fold   # folded ledges
    patch = clamp(0.5 + 1.6 * fbm(x * 0.4, y * 0.4, 17.0))
    d = d + (terr - d) * 0.6 * patch * smooth(0.0, 0.2, 1 - t)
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
    # light snow dusting: high ground, a little more on north faces [nieve = snow]
    sm = math_(nt, "ADD", z, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", big, 0.5), 2.4))
    sm = math_(nt, "ADD", sm, math_(nt, "MULTIPLY", sn.outputs["Y"], 0.7))
    snow = math_(nt, "MULTIPLY", ramp01(nt, sm, 3.4, 5.4), ramp01(nt, slope, 0.28, 0.6))
    patchy = math_(nt, "ADD", fine, math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", grain, 0.5), 0.8))
    snow = math_(nt, "MULTIPLY", snow, ramp01(nt, patchy, 0.42, 0.66))
    col = mix(nt, snow, col, (0.74, 0.80, 0.90))
    h = math_(nt, "ADD", fine, math_(nt, "MULTIPLY", grain, 0.35))
    bsdf_out(nt, col, 0.9, bump(nt, h, 0.7, 0.18))
    return m

def under_material():
    m, nt = new_mat("strata")
    pos = node(nt, "ShaderNodeNewGeometry").outputs["Position"]
    sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], pos)
    x, y, z = sp.outputs["X"], sp.outputs["Y"], sp.outputs["Z"]
    # tilted, warped bedding so bands never close into contour rings
    s = math_(nt, "ADD", z, math_(nt, "MULTIPLY", x, 0.42))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", y, 0.17))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", noise_tex(nt, pos, 0.25, 2.0), 2.0))
    s = math_(nt, "ADD", s, math_(nt, "MULTIPLY", math_(nt, "SINE", math_(nt, "MULTIPLY", x, 0.55)), 0.15))
    cv = node(nt, "ShaderNodeCombineXYZ"); put(nt, cv.inputs["X"], s)
    put(nt, cv.inputs["Y"], math_(nt, "MULTIPLY", x, 0.12))   # thickness varies sideways
    band = noise_tex(nt, cv.outputs[0], 1.1, 3.0)
    dark, light = (0.025, 0.030, 0.035), (0.16, 0.17, 0.18)
    banded = mix(nt, ramp01(nt, band, 0.38, 0.64), dark, light)
    mottled = mix(nt, ramp01(nt, noise_tex(nt, pos, 1.8, 9.0), 0.35, 0.68), dark, (0.11, 0.12, 0.13))
    col = mix(nt, ramp01(nt, noise_tex(nt, pos, 0.55, 3.0), 0.34, 0.50), mottled, banded)
    vein = math_(nt, "MULTIPLY", ramp01(nt, band, 0.565, 0.578), ramp01(nt, band, 0.600, 0.587))
    vein = math_(nt, "MULTIPLY", vein, ramp01(nt, noise_tex(nt, pos, 0.8, 2.0), 0.52, 0.62))
    col = mix(nt, vein, col, (0.20, 0.14, 0.08))
    crack = ramp01(nt, noise_tex(nt, scaled(nt, pos, (2.2, 2.2, 0.18)), 1.0, 5.0), 0.53, 0.62)
    col = mix(nt, math_(nt, "MULTIPLY", crack, 0.75), col, (0.008, 0.010, 0.013))
    # dark soil just under the turf lip, ragged lower edge [suelo = soil]
    at = node(nt, "ShaderNodeAttribute"); at.attribute_name = "below"
    depth = math_(nt, "ADD", at.outputs["Fac"],
                  math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", noise_tex(nt, pos, 2.6, 5.0), 0.5), 1.1))
    earth = mix(nt, ramp01(nt, noise_tex(nt, pos, 7.0), 0.4, 0.65), (0.010, 0.006, 0.004), (0.055, 0.034, 0.018))
    col = mix(nt, ramp01(nt, depth, 0.62, 0.36), col, earth)
    h = math_(nt, "ADD", band, math_(nt, "MULTIPLY", noise_tex(nt, pos, 4.0), 0.6))
    h = math_(nt, "SUBTRACT", h, math_(nt, "MULTIPLY", crack, 0.6))
    bsdf_out(nt, col, 0.82, bump(nt, h, 0.55, 0.3))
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
    for co, n in samples(60000):                       # forest [arboles = trees]
        lim = TREELINE + 1.1 * fbm(co.x * 0.6, co.y * 0.6, 51.0)
        if co.z > lim or n.z < 0.60: continue
        patch = fbm(co.x * 0.55, co.y * 0.55, 61.0)
        if patch < -0.10 or rng.random() > 0.55: continue
        stunt = 1.0 - 0.65 * smooth(lim - 1.1, lim, co.z)
        kind = "deodar"
        if fbm(co.x * 0.4, co.y * 0.4, 71.0) > 0.04:
            kind = "burans" if rng.random() < 0.09 else "oak"
        pts[kind].append((co - Vector((0, 0, 0.04)), stunt * rng.uniform(0.6, 1.1), rng.uniform(0, 6.283)))
    for co, n in samples(110000):                      # meadow tufts
        if n.z > 0.76 and co.z > TREELINE - 0.8 and not (co.z > 3.7 + 0.5 * noise.noise(co * 3.0)):
            pts["tuft"].append((co.copy(), rng.uniform(0.55, 1.15), rng.uniform(0, 6.283)))
    for co, n in samples(2500):
        if 0.55 < n.z < 0.85 or rng.random() < 0.03:
            pts["boulder"].append((co - Vector((0, 0, 0.03)), rng.uniform(0.25, 1.0) ** 2 * 1.4, rng.uniform(0, 6.283)))
    for kind, count, lo, hi in (("tuft", 3200, 0.6, 1.5), ("boulder", 170, 0.3, 1.3)):   # rim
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
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("fall%d" % k, me))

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

def far_range(sun):
    BASE = -42.0
    def peaks_color(nt, g):
        sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], g.outputs["Position"])
        dot = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
        put(nt, dot.inputs[0], g.outputs["True Normal"]); dot.inputs[1].default_value = sun
        lit = ramp01(nt, dot.outputs["Value"], 0.0, 0.45)
        n = noise_tex(nt, g.outputs["Position"], 0.09, 8.0)
        zz = math_(nt, "ADD", sp.outputs["Z"], math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", n, 0.5), 20))
        snow = ramp01(nt, zz, -25, -21)
        snowc = mix(nt, lit, (0.20, 0.32, 0.66), (1.35, 0.86, 0.56))
        rockc = mix(nt, lit, (0.045, 0.085, 0.19), (0.20, 0.17, 0.19))
        col = mix(nt, snow, rockc, snowc)
        fog = math_(nt, "ADD", 0.08, math_(nt, "MULTIPLY", ramp01(nt, sp.outputs["Z"], -20, -38), 0.47))
        return mix(nt, fog, col, HAZE)
    mat = emit_mat("far_peaks", peaks_color)
    NA, NR = 720, 24
    # (azimuth of the camera that looks straight at it, height, half-width in deg) [montana = mountain]
    hero = [(-9, 41, 8.0), (-3, 36, 6.0),                    # Nanda Devi twin summit
            (11, 27, 5.8), (16, 33, 5.8), (21, 27, 5.8),     # Trishul, three points
            (-19, 25, 4.5), (-23.5, 29, 4.5), (-28, 33, 4.8), (-32.5, 28, 4.5), (-37, 24, 4.5)]  # Panchachuli
    verts, faces = [], []
    for j in range(NR + 1):
        t = j / NR
        r = 150 + 55 * t
        for i in range(NA):
            az = 360.0 * i / NA
            d = direction(az + 180, 0)        # peak seen by camera at az sits opposite it
            h = 8 + 11 * ridged(d.x * 4, d.y * 4)
            sharp = 0.0
            for c, ph, w in hero:
                diff = (az - c + 180) % 360 - 180
                k = max(0.0, 1 - abs(diff) / w)
                if k > 0:
                    sharp = max(sharp, min(1.0, k * 2))
                    h = max(h, 14 + (ph - 14) * k ** 1.25)
            prof = max(0.0, 1 - abs(t - 0.6) / 0.6)
            rough = (ridged(d.x * r * 0.09, d.y * r * 0.09) - 0.45) * (11 - 7 * sharp)
            z = BASE + h * prof ** 1.2 + rough * prof
            verts.append((d.x * r, d.y * r, z))
    for j in range(NR):
        for i in range(NA):
            a, b = j * NA + i, j * NA + (i + 1) % NA
            faces.append((a, a + NA, b + NA, b))
    me = bpy.data.meshes.new("range"); me.from_pydata(verts, [], faces); me.materials.append(mat)
    ob = bpy.data.objects.new("FarRange", me); bpy.context.scene.collection.objects.link(ob)
    if hasattr(ob, "visible_shadow"): ob.visible_shadow = False

def cloud_sea(z):
    for k, (dz, cover) in enumerate(((0.0, 0.40), (1.6, 0.50))):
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
        if hasattr(ob, "visible_shadow"): ob.visible_shadow = False

def billows(z, sun, rng):
    """Soft cumulus far outside the camera orbit, to break the flat horizon."""
    def col(nt, g):
        dot = node(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
        put(nt, dot.inputs[0], g.outputs["Normal"]); dot.inputs[1].default_value = sun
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
            if hasattr(ob, "visible_shadow"): ob.visible_shadow = False

def sky_and_sun():
    w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    tc = node(nt, "ShaderNodeTexCoord")
    sp = node(nt, "ShaderNodeSeparateXYZ"); put(nt, sp.inputs[0], tc.outputs["Generated"])
    z = sp.outputs["Z"]
    col = mix(nt, ramp01(nt, z, 0.0, 0.22), (0.52, 0.64, 0.80), (0.14, 0.32, 0.68))
    col = mix(nt, ramp01(nt, z, 0.15, 0.85), col, (0.012, 0.065, 0.27))
    col = mix(nt, ramp01(nt, z, -0.02, -0.35), col, HAZE)
    # thin high cirrus: gives the look-up shot atmosphere without occluding anything
    wisp = noise_tex(nt, scaled(nt, tc.outputs["Generated"], (1.2, 4.5, 5.0)), 1.4, 9.0)
    wisp = math_(nt, "MULTIPLY", ramp01(nt, wisp, 0.50, 0.75), ramp01(nt, z, 0.02, 0.3))
    col = mix(nt, math_(nt, "MULTIPLY", wisp, 0.55), col, (0.66, 0.62, 0.64))
    bg = node(nt, "ShaderNodeBackground"); put(nt, bg.inputs["Color"], col)
    bg.inputs["Strength"].default_value = 0.55
    o = node(nt, "ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], o.inputs[0])
    def sun(name, vec, energy, color, shadow):
        l = bpy.data.lights.new(name, "SUN"); l.energy = energy; l.color = color
        l.angle = math.radians(0.53); l.use_shadow = shadow
        ob = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(ob)
        ob.rotation_euler = (-vec).to_track_quat("-Z", "Y").to_euler()
    s = direction(SUN_AZ, SUN_EL)
    sun("sun", s, 6.0, (1.0, 0.66, 0.40), True)
    # fake cloud-sea bounce so the underside is readable [luz = light]
    sun("bounce", Vector((0.4, -0.3, -0.85)).normalized(), 2.7, (0.70, 0.78, 1.0), False)
    return s

# ---------------- camera [camara] ----------------
def interp(keys, f):
    """Monotone cubic (no overshoot) through (frame, value) pairs."""
    if f <= keys[0][0]: return keys[0][1]
    if f >= keys[-1][0]: return keys[-1][1]
    sl = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    m = [sl[0]] + [0.0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(sl, sl[1:])] + [sl[-1]]
    i = next(i for i in range(len(keys) - 1) if keys[i][0] <= f <= keys[i + 1][0])
    (x0, y0), (x1, y1) = keys[i], keys[i + 1]
    h = x1 - x0; t = (f - x0) / h
    return ((2*t**3 - 3*t*t + 1) * y0 + (t**3 - 2*t*t + t) * h * m[i]
            + (-2*t**3 + 3*t*t) * y1 + (t**3 - t*t) * h * m[i + 1])

def camera_path(tl, seed):
    keys = sorted(tl["camera_keys"], key=lambda k: k["f"])
    base = tl.get("target", [0, 0, 1])
    ch = {n: [(k["f"], k[n]) for k in keys] for n in ("az", "el", "dist")}
    tg = [[(k["f"], k.get("target", base)[i]) for k in keys] for i in range(3)]
    drift = tl.get("drift", 1.0); fps = tl["fps"]
    path = []
    for f in range(tl["frames"]):
        s = f / fps + seed * 0.37
        az = interp(ch["az"], f) + drift * 0.35 * math.sin(s * 1.3)
        el = interp(ch["el"], f) + drift * 0.30 * math.sin(s * 1.9 + 1.0)
        d = interp(ch["dist"], f)
        t = Vector([interp(c, f) for c in tg])
        path.append((t + direction(az, el) * d, t))
    return path

def build_camera(tl, path):
    cam = bpy.data.cameras.new("cam"); ob = bpy.data.objects.new("cam", cam)
    sc = bpy.context.scene; sc.collection.objects.link(ob); sc.camera = ob
    cam.sensor_width = 36
    cam.lens = 18 / math.tan(math.radians(tl.get("fov", 36)) / 2)   # fov = horizontal degrees
    cam.clip_end = 1000
    cam.dof.use_dof = tl.get("dof", True)
    cam.dof.aperture_fstop = tl.get("fstop", 0.5)    # tiny number because 1 unit = 100 m
    for f, (p, t) in enumerate(path):
        ob.location = p
        ob.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
        ob.keyframe_insert("location", frame=f); ob.keyframe_insert("rotation_euler", frame=f)
        cam.dof.focus_distance = (t - p).length - 3.0
        cam.dof.keyframe_insert("focus_distance", frame=f)

# ---------------- render ----------------
def try_set(obj, attr, *values):
    for v in values:
        try:
            setattr(obj, attr, v); return True
        except (TypeError, AttributeError):
            pass
    return False

def setup_render(tl, engine):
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
    if tl.get("motion_blur", False):
        sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.35
    vs = sc.view_settings
    try_set(vs, "view_transform", "AgX", "Filmic")
    try_set(vs, "look", "AgX - Medium High Contrast", "Medium High Contrast")
    vs.exposure = tl.get("exposure", 0.2)

def main():
    global OFF
    t0 = time.time()
    a = args()
    with open(a.timeline, encoding="utf-8-sig") as fh: tl = json.load(fh)
    rng = random.Random(a.seed)   # [semilla = seed]
    OFF = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    path = camera_path(tl, a.seed)
    cloud_z = min(-20.0, min(p.z for p, _ in path) - 5.0)   # always below the camera
    fall = tl.get("waterfall", False)
    hill, rim, lip, bottom, surf = build_hill([top_material(), under_material()], fall)
    scatter(hill, rng, rim, lip)
    roots(lip, rng)
    if fall: waterfall(surf, max(cloud_z, bottom + 1.0), rng)   # never hangs below the island
    sun = sky_and_sun()
    far_range(sun)
    cloud_sea(cloud_z)
    billows(cloud_z, sun, rng)
    build_camera(tl, path)
    setup_render(tl, a.engine or tl.get("engine", "EEVEE"))
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    if a.blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    sc = bpy.context.scene
    print("BUILD seconds %.1f" % (time.time() - t0))
    if a.frame is not None:
        sc.frame_set(a.frame)
        sc.render.filepath = os.path.join(out, "frame_%04d.png" % a.frame)
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.filepath = os.path.join(out, "frame_")
        bpy.ops.render.render(animation=True)

if __name__ == "__main__":
    main()
