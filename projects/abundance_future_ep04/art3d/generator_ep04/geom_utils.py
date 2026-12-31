"""Small dependency-free geometry toolkit used by the character generator."""
from __future__ import annotations

import math


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smoothstep(e0, e1, x):
    if e0 == e1:
        return 0.0 if x < e0 else 1.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def gauss(x, mu, sigma):
    return math.exp(-0.5 * ((x - mu) / sigma) ** 2)


def sign(x):
    return -1.0 if x < 0 else 1.0


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vmul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    n = vlen(a)
    if n < 1e-12:
        return (0.0, 0.0, 1.0)
    return (a[0] / n, a[1] / n, a[2] / n)


def vlerp(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def polyline_sample(points, t):
    """Sample a polyline of 3D points at normalised arclength t in 0..1."""
    pts = [points[0]]
    for p in points[1:]:
        pts.append(p)
    segs = [vlen(vsub(pts[i + 1], pts[i])) for i in range(len(pts) - 1)]
    total = sum(segs) or 1.0
    target = clamp(t) * total
    acc = 0.0
    for i, seg in enumerate(segs):
        if target <= acc + seg or i == len(segs) - 1:
            return vlerp(pts[i], pts[i + 1], clamp((target - acc) / (seg or 1.0)))
        acc += seg
    return pts[-1]


class Part:
    """One reusable mesh module.  Faces may use several material names."""

    def __init__(self, name, verts, faces, material, *, face_materials=None,
                 ink=True, smooth=True, group="character"):
        self.name = name
        self.verts = [tuple(float(c) for c in v) for v in verts]
        self.faces = [tuple(int(i) for i in f) for f in faces]
        self.materials = [material] if face_materials is None else list(dict.fromkeys(face_materials))
        if face_materials is None:
            self.face_materials = [material] * len(self.faces)
        else:
            self.face_materials = list(face_materials)
            if len(self.face_materials) != len(self.faces):
                raise ValueError(f"{name}: face_materials length does not match faces")
        self.ink = bool(ink)
        self.smooth = bool(smooth)
        self.group = group

    def extend(self, verts, faces, material=None, face_materials=None):
        offset = len(self.verts)
        self.verts.extend(tuple(float(c) for c in v) for v in verts)
        self.faces.extend(tuple(int(i) + offset for i in f) for f in faces)
        if face_materials is not None:
            for m in face_materials:
                if m not in self.materials:
                    self.materials.append(m)
            self.face_materials.extend(face_materials)
        else:
            mat = material or self.materials[0]
            if mat not in self.materials:
                self.materials.append(mat)
            self.face_materials.extend([mat] * len(faces))
        return self

    def bbox(self):
        if not self.verts:
            return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def ring_xy(cx, cy, z, rx, ry_front, ry_back, segments=24, power=2.0, phase=0.0):
    """Horizontal superellipse ring; -Y is the front of the character."""
    pts = []
    for i in range(segments):
        a = 2.0 * math.pi * i / segments + phase
        ca, sa = math.cos(a), math.sin(a)
        x = sign(ca) * (abs(ca) ** (2.0 / power)) * rx
        s = sign(sa) * (abs(sa) ** (2.0 / power))
        y = cy + s * (ry_back if s >= 0 else ry_front)
        pts.append((cx + x, y, z))
    return pts


def loft(rings, close_start=True, close_end=True):
    """Bridge equally sized rings into a tube; optionally cap both ends."""
    if not rings:
        return [], []
    n = len(rings[0])
    verts = [tuple(v) for ring in rings for v in ring]
    faces = []
    for r in range(len(rings) - 1):
        a, b = r * n, (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    for flag, r in ((close_start, 0), (close_end, len(rings) - 1)):
        if not flag:
            continue
        ring = rings[r]
        cx = sum(v[0] for v in ring) / n
        cy = sum(v[1] for v in ring) / n
        cz = sum(v[2] for v in ring) / n
        c = len(verts)
        verts.append((cx, cy, cz))
        base = r * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((c, base + j, base + i) if r == 0 else (c, base + i, base + j))
    return verts, faces


def tube_loft(points, radii_a, radii_b, sides=10, hint=(0.0, 1.0, 0.0),
              close_start=True, close_end=True):
    """Sweep an ellipse along a 3D polyline.  radii_a is side, radii_b depth."""
    pts = [tuple(p) for p in points]
    if isinstance(radii_a, (int, float)):
        radii_a = [radii_a] * len(pts)
    if isinstance(radii_b, (int, float)):
        radii_b = [radii_b] * len(pts)
    rings = []
    for i, p in enumerate(pts):
        prev = pts[max(0, i - 1)]
        nxt = pts[min(len(pts) - 1, i + 1)]
        t = vnorm(vsub(nxt, prev))
        d = vsub(hint, vmul(t, vdot(hint, t)))
        if vlen(d) < 1e-6:
            d = vsub((1.0, 0.0, 0.0), vmul(t, t[0]))
        d = vnorm(d)
        s = vnorm(vcross(t, d))
        ring = []
        for k in range(sides):
            a = 2.0 * math.pi * k / sides
            v = vadd(p, vadd(vmul(s, radii_a[i] * math.cos(a)), vmul(d, radii_b[i] * math.sin(a))))
            ring.append(v)
        rings.append(ring)
    return loft(rings, close_start, close_end)


def ellipse_ring(center, ax, ay, az, ux, uy, n=12):
    """Ring around `center` spanned by unit axes ux, uy with radii ax, ay, az ignored."""
    cx, cy, cz = center
    ring = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        ring.append((
            cx + ux[0] * ax * math.cos(a) + uy[0] * ay * math.sin(a),
            cy + ux[1] * ax * math.cos(a) + uy[1] * ay * math.sin(a),
            cz + ux[2] * ax * math.cos(a) + uy[2] * ay * math.sin(a),
        ))
    return ring


def ellipsoid(center, radii, segs=14, rings=7, rot=(0.0, 0.0, 0.0)):
    """UV ellipsoid with Euler XYZ rotation (radians)."""
    rx, ry, rz = radii
    eax, eay, eaz = rot
    cx, cy, cz = center
    ca, sa = math.cos(eax), math.sin(eax)
    cb, sb = math.cos(eay), math.sin(eay)
    cg, sg = math.cos(eaz), math.sin(eaz)

    def xf(x, y, z):
        y, z = y * ca - z * sa, y * sa + z * ca
        x, z = x * cb + z * sb, -x * sb + z * cb
        x, y = x * cg - y * sg, x * sg + y * cg
        return (cx + x, cy + y, cz + z)

    lat_rings = []
    for r in range(1, rings):
        lat = -0.5 * math.pi + math.pi * r / rings
        cl, sl = math.cos(lat), math.sin(lat)
        lat_rings.append([
            xf(rx * cl * math.cos(2.0 * math.pi * i / segs),
               ry * cl * math.sin(2.0 * math.pi * i / segs), rz * sl)
            for i in range(segs)
        ])
    bverts, bfaces = loft(lat_rings, close_start=False, close_end=False)
    # Replace cap fan centres with true poles.
    south = len(bverts)
    bverts.append(xf(0.0, 0.0, -rz))
    north = len(bverts)
    bverts.append(xf(0.0, 0.0, rz))
    # loft() appended two cap centre vertices; strip them and rebuild fans.
    bverts = bverts[:len(lat_rings) * segs] + [xf(0.0, 0.0, -rz), xf(0.0, 0.0, rz)]
    south, north = len(bverts) - 2, len(bverts) - 1
    bfaces = [f for f in bfaces if max(f) < len(lat_rings) * segs]
    for i in range(segs):
        j = (i + 1) % segs
        bfaces.append((south, j, i))
        top = (len(lat_rings) - 1) * segs
        bfaces.append((north, top + i, top + j))
    return bverts, bfaces


def torus(center, radius, tube, segs=24, sides=8, normal="y", arc=2.0 * math.pi, start=0.0):
    """Torus (or arc of one) lying in the XZ plane when normal='y'."""
    cx, cy, cz = center
    rings = []
    closed = abs(arc - 2.0 * math.pi) < 1e-6
    count = segs if closed else segs + 1
    for i in range(count):
        a = start + arc * i / segs
        if normal == "y":
            c = (cx + radius * math.cos(a), cy, cz + radius * math.sin(a))
            radial = (math.cos(a), 0.0, math.sin(a))
            axis = (0.0, 1.0, 0.0)
        else:
            c = (cx + radius * math.cos(a), cy + radius * math.sin(a), cz)
            radial = (math.cos(a), math.sin(a), 0.0)
            axis = (0.0, 0.0, 1.0)
        ring = []
        for k in range(sides):
            b = 2.0 * math.pi * k / sides
            ring.append(vadd(c, vadd(vmul(radial, tube * math.cos(b)), vmul(axis, tube * math.sin(b)))))
        rings.append(ring)
    if closed:
        # Bridge last ring back to the first and skip generic caps.
        n = sides
        verts = [v for ring in rings for v in ring]
        faces = []
        for r in range(len(rings)):
            a, b = r * n, ((r + 1) % len(rings)) * n
            for i in range(n):
                j = (i + 1) % n
                faces.append((a + i, a + j, b + j, b + i))
        return verts, faces
    return loft(rings, True, True)


def ribbon_along(points, widths, y_fn=None, offset=0.0, thickness=0.0):
    """Quad strip following a 3D polyline.  If y_fn(x,z) is given, each edge is
    projected onto that front surface minus `offset`."""
    pts = [tuple(p) for p in points]
    if isinstance(widths, (int, float)):
        widths = [widths] * len(pts)
    left, right = [], []
    for i, p in enumerate(pts):
        prev = pts[max(0, i - 1)]
        nxt = pts[min(len(pts) - 1, i + 1)]
        t = vnorm(vsub(nxt, prev))
        # For mostly planar XZ paths use horizontal perpendicular; otherwise a
        # stable world-up based perpendicular.
        s = vnorm(vcross((0.0, 1.0, 0.0), t))
        if vlen(s) < 1e-4:
            s = (1.0, 0.0, 0.0)
        w = widths[i] * 0.5
        l = (p[0] + s[0] * w, p[1] + s[1] * w, p[2] + s[2] * w)
        r = (p[0] - s[0] * w, p[1] - s[1] * w, p[2] - s[2] * w)
        if y_fn is not None:
            l = (l[0], y_fn(l[0], l[2]) - offset, l[2])
            r = (r[0], y_fn(r[0], r[2]) - offset, r[2])
        left.append(l)
        right.append(r)
    verts = left + right
    n = len(pts)
    faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    return verts, faces
