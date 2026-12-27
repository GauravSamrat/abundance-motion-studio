"""Procedural demonstration props for the miniature Time Machine sequence.

Reusable builders that sit on top of the approved room builder
(assets/background/build_scene.py) WITHOUT modifying it:

  * build_demo_table(bgm)          - turned pedestal demonstration table with a
                                     baize top, brass gallery ring and pad feet.
  * build_miniature(bgm)           - H. G. Wells' Chapter II miniature: brass /
                                     nickel frame, ivory and crystal details, a
                                     twisted brass-and-ivory bar, a leather
                                     saddle and two white levers.  The "future"
                                     lever is a child of its own pivot empty so it
                                     can be tipped over; the model's own
                                     materials fade to transparent (ghost fade).
  * build_static_glass(bgm, src)   - copy of the Psychologist's glass that sits
                                     on the table after the set-down.

All sizes are metres.  Local model space: +X along the long axis, -Y front (to
the camera), +Z up, origin on the table top under the centre of the machine.
Palette keys are added to bgm.CFG["palette"] in memory only.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

# ------------------------------------------------------------------ constants
TABLE = {
    "x": 0.0, "y": 1.48, "top_z": 0.713, "radius": 0.28, "baize_radius": 0.25,
    "pedestal_radius": 0.20,
}
MODEL = {
    "centre_x": 0.03, "centre_y": 1.48, "base_z": TABLE["top_z"],
    "length": 0.28, "width": 0.14, "height": 0.24,
}
LEVER = {
    # pivot and arm are in model-local metres
    "pivot_future": (-0.045, -0.058, 0.030),
    "pivot_reverse": (0.058, -0.058, 0.030),
    "arm_vec": (0.0, -0.020, 0.045),      # pivot -> rod end (forward and up)
    "handle_len": 0.040,                  # ivory grip beyond the rod end
    "contact_along": 0.0672,              # finger-pad point, distance along arm dir
    "press_deg": 55.0,                    # rotation about +X at "pressed over"
    "press_start_s": 41.30,
    "press_end_s": 41.45,
}
# Rest-pose offset from the grip axis to the finger pad: along the grip's back-top
# normal (perpendicular to the arm direction), 0.0125 m = grip radius + 0.0007.
PAD_OFFSET = (0.0, 0.0114, 0.0051)
SPIN = {"start_s": 41.45, "end_s": 43.30, "turns": 4.25}   # ~1530 deg, accelerating
GHOST = {"start_s": 42.30, "end_s": 43.30}                  # fill fades 1 -> 0
GONE_S = GHOST["end_s"]
GLASS_SPOT = (-0.19, 1.37, TABLE["top_z"])   # Psychologist's glass set-down point
GLASS_GRIP_Z = 0.055
SETDOWN_S = 38.15                             # hand-parent -> table-parent switch

EXTRA_PALETTE = {
    "brass": "#c28d3f",
    "brass_dark": "#8a6633",
    "nickel": "#a4a9ae",
    "ivory": "#f1e6cd",
    "saddle": "#6b3a22",
    "baize": "#2f4a3a",
    "crystal": "#bfe2e8",
    "lever_white": "#f7f2e6",
}


def register_palette(bgm):
    for key, value in EXTRA_PALETTE.items():
        bgm.CFG["palette"].setdefault(key, value)


def _seed():
    return 0.0


# ------------------------------------------------------------------ materials
def ghost_material(bgm, key, mode="form", base_alpha=1.0):
    """Two-tone emission material (same look as the room) that can fade out.

    A Value node named 'GhostAlpha' drives an Emission -> Transparent mix, so
    animating its default_value from base_alpha to 0 turns the surface into a
    ghost.  Materials are private to the miniature (not shared with the room).
    """
    name = f"demo_{key}_{mode}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    register_palette(bgm)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    out = new("ShaderNodeOutputMaterial")
    emit = new("ShaderNodeEmission")
    trans = new("ShaderNodeBsdfTransparent")
    mix = new("ShaderNodeMixShader")
    alpha = new("ShaderNodeValue")
    alpha.name = "GhostAlpha"
    alpha.label = "GhostAlpha"
    alpha.outputs[0].default_value = base_alpha
    inv = new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    link(alpha.outputs[0], inv.inputs[1])
    link(inv.outputs[0], mix.inputs[0])       # Fac=0 -> emission, Fac=1 -> transparent
    link(emit.outputs["Emission"], mix.inputs[1])
    link(trans.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs["Surface"])

    lit = bgm.linear(EXTRA_PALETTE.get(key, "#ff00ff"))
    if mode == "glow":
        emit.inputs["Color"].default_value = (*lit, 1.0)
        return mat

    geo = new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]

    def vec(op, a, b=None):
        n = new("ShaderNodeVectorMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs["Value" if op in {"DOT_PRODUCT", "DISTANCE"} else "Vector"]

    to_key = vec("NORMALIZE", vec("SUBTRACT", bgm.KEY_POS, pos))
    gt = new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    link(vec("DOT_PRODUCT", geo.outputs["Normal"], to_key), gt.inputs[0])
    gt.inputs[1].default_value = 0.32

    cmix = new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    colours = [s for s in cmix.inputs if s.type == "RGBA"]
    link(gt.outputs[0], cmix.inputs[0])
    colours[0].default_value = (*bgm.shadow_of(lit), 1.0)
    colours[1].default_value = (*lit, 1.0)
    link(next(s for s in cmix.outputs if s.type == "RGBA"), emit.inputs["Color"])
    return mat


# ------------------------------------------------------------------ geometry helpers
def _ring_yz(bgm, name, centre, ry, rz, radius, mat, parent, n=28):
    cx, cy, cz = centre
    pts = [(cx, cy + ry * math.cos(2 * math.pi * i / n), cz + rz * math.sin(2 * math.pi * i / n))
           for i in range(n + 1)]
    return bgm.tube(name, pts, radius, mat, parent)


def _ring_xz(bgm, name, centre, rx, rz, radius, mat, parent, n=24):
    cx, cy, cz = centre
    pts = [(cx + rx * math.cos(2 * math.pi * i / n), cy, cz + rz * math.sin(2 * math.pi * i / n))
           for i in range(n + 1)]
    return bgm.tube(name, pts, radius, mat, parent)


def _helix_x(bgm, name, x0, x1, cy, cz, coil_r, turns, phase, radius, mat, parent, n=72):
    pts = []
    for i in range(n + 1):
        u = i / n
        a = phase + 2 * math.pi * turns * u
        pts.append((x0 + (x1 - x0) * u, cy + coil_r * math.cos(a), cz + coil_r * math.sin(a)))
    return bgm.tube(name, pts, radius, mat, parent)


def _disc_x(bgm, name, centre, r, thick, mat, parent, seg=24, profile=None):
    prof = profile or [(max(r * 0.03, 0.0006), -thick / 2), (r, -thick / 2), (r, thick / 2),
                       (max(r * 0.03, 0.0006), thick / 2)]
    obj = bgm.lathe(name, prof, (0, 0, 0), mat, parent, segments=seg)
    obj.location = centre
    obj.rotation_euler = (0.0, math.radians(90.0), 0.0)   # local Z -> world X
    return obj


def _disc_y(bgm, name, centre, r, thick, mat, parent, seg=24, profile=None):
    prof = profile or [(max(r * 0.03, 0.0006), -thick / 2), (r, -thick / 2), (r, thick / 2),
                       (max(r * 0.03, 0.0006), thick / 2)]
    obj = bgm.lathe(name, prof, (0, 0, 0), mat, parent, segments=seg)
    obj.location = centre
    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)   # local Z -> -Y (front)
    return obj


def _lever_angle_deg(t_s):
    a, b = LEVER["press_start_s"], LEVER["press_end_s"]
    if t_s <= a:
        return 0.0
    if t_s >= b:
        return LEVER["press_deg"]
    u = (t_s - a) / (b - a)
    return LEVER["press_deg"] * (u * u * (3.0 - 2.0 * u))


def lever_future_rotation_deg(t_s):
    return _lever_angle_deg(t_s)


def lever_contact_local(angle_deg=0.0):
    """Contact point (model-local) on the future lever grip at a lever angle."""
    px, py, pz = LEVER["pivot_future"]
    ax, ay, az = LEVER["arm_vec"]
    length = math.sqrt(ax * ax + ay * ay + az * az)
    d = Vector((ax / length, ay / length, az / length))
    rx = Vector((0.0, -d.z, d.y))   # d rotated +90 deg about X
    c = LEVER["contact_along"]
    rel = d * (c * math.cos(math.radians(angle_deg))) + rx * (c * math.sin(math.radians(angle_deg)))
    return Vector((px + rel.x, py + rel.y, pz + rel.z))


def contact_world(angle_deg=0.0, pad=True, model_centre=None):
    cx, cy, base = model_centre or (MODEL["centre_x"], MODEL["centre_y"], MODEL["base_z"])
    p = lever_contact_local(angle_deg) + Vector((cx, cy, base))
    if pad:
        a = math.radians(angle_deg)             # pad normal tips over with the lever
        oy, oz = PAD_OFFSET[1], PAD_OFFSET[2]
        p += Vector((PAD_OFFSET[0], oy * math.cos(a) - oz * math.sin(a), oy * math.sin(a) + oz * math.cos(a)))
    return p


def spin_deg(t_s):
    a, b = SPIN["start_s"], SPIN["end_s"]
    if t_s <= a:
        return 0.0
    u = min(1.0, (t_s - a) / (b - a))
    return 360.0 * SPIN["turns"] * (u ** 2.2)


def ghost_alpha(t_s, base_alpha=1.0):
    a, b = GHOST["start_s"], GHOST["end_s"]
    if t_s <= a:
        return base_alpha
    if t_s >= b:
        return 0.0
    u = (t_s - a) / (b - a)
    return base_alpha * (1.0 - (u * u * (3.0 - 2.0 * u)))


# ------------------------------------------------------------------ table
def build_demo_table(bgm, name="demo_table"):
    """Round pedestal demonstration table (reuses approved side-table silhouette)."""
    register_palette(bgm)
    x, y, top_z, r = TABLE["x"], TABLE["y"], TABLE["top_z"], TABLE["radius"]
    rb = TABLE["baize_radius"]
    wood_top = top_z - 0.003
    root = bgm.group(name, (x, y, 0.0), 0.0)
    wood = bgm.material("wood_light", "pool")
    wood_dark = bgm.material("wood", "pool")
    brass = bgm.material("brass", "form")
    baize = bgm.material("baize", "form")
    parts = []

    # turned pedestal: low scrolled foot ring, baluster stem, collar, top
    prof = [(0.002, 0.020), (0.20, 0.022), (0.165, 0.036), (0.062, 0.062), (0.042, 0.085),
            (0.036, 0.30), (0.062, 0.395), (0.052, 0.43), (0.032, 0.56), (0.046, 0.645),
            (0.085, 0.662), (r - 0.035, 0.668), (r, 0.682), (r, wood_top - 0.002),
            (r - 0.008, wood_top + 0.0005), (0.002, wood_top)]
    parts.append(bgm.lathe(name + "_pedestal", prof, (0, 0, 0), wood, root, segments=32))
    # dark apron bead under the top and brass collar on the stem
    parts.append(bgm.lathe(name + "_apron", [(r - 0.03, wood_top - 0.022), (r + 0.003, wood_top - 0.018),
                                             (r + 0.003, wood_top - 0.008), (r - 0.028, wood_top - 0.004)],
                           (0, 0, 0), wood_dark, root, segments=32))
    parts.append(bgm.lathe(name + "_collar", [(0.030, 0.548), (0.054, 0.565), (0.058, 0.585),
                                              (0.050, 0.605), (0.031, 0.620)], (0, 0, 0), brass, root, segments=24))
    # baize inlay
    parts.append(bgm.lathe(name + "_baize", [(0.002, wood_top), (rb, wood_top), (rb, top_z), (0.002, top_z)],
                           (0, 0, 0), baize, root, segments=40))
    # brass gallery ring around the baize
    parts.append(bgm.lathe(name + "_gallery", [(rb - 0.002, wood_top), (rb + 0.014, wood_top),
                                               (rb + 0.014, top_z + 0.0012), (rb - 0.002, top_z + 0.0012),
                                               (rb - 0.002, wood_top)], (0, 0, 0), brass, root, segments=40))
    # three brass pad feet
    for deg in (90.0, 210.0, 330.0):
        fx, fy = 0.165 * math.cos(math.radians(deg)), 0.165 * math.sin(math.radians(deg))
        parts.append(bgm.lathe(name + "_foot", [(0.002, 0.0), (0.030, 0.0), (0.033, 0.008),
                                                (0.020, 0.020), (0.002, 0.024)], (fx, fy, 0), brass, root, segments=12))
    # small brass plaque + drawer knob on the pedestal
    parts.append(bgm.box(name + "_plaque", (0.0, -0.058, 0.36), (0.070, 0.012, 0.028), brass, root, bevel=0.003))
    parts.append(_disc_y(bgm, name + "_knob", (0.0, -0.050, 0.30), 0.013, 0.016, brass, root, seg=12))
    for p in parts:
        p["demo_prop"] = "table"
    return {"root": root, "parts": parts, "top_z": top_z, "centre": (x, y), "radius": r}


# ------------------------------------------------------------------ miniature time machine
def _build_lever(bgm, name, pivot_local, root, mats):
    piv = bgm.group(name + "_Pivot", pivot_local, 0.0)
    piv.parent = root
    piv.location = pivot_local
    arm = Vector(LEVER["arm_vec"])
    length = arm.length
    d = arm / length
    phi = math.atan2(-d.y, d.z)                 # rotation about X that aims +Z along d
    parts = []
    parts.append(bgm.tube(name + "_rod", [(0.0, 0.0, 0.0), tuple(d * (length * 0.6)), tuple(d * length)],
                          0.0048, mats["brass_dark"], piv))
    # white (ivory) grip continuing along the rod direction
    grip = bgm.lathe(name + "_grip", [(0.0025, 0.0), (0.0095, 0.004), (0.0120, 0.018), (0.0110, 0.032),
                                      (0.0065, 0.040), (0.0025, 0.0435)],
                     (0, 0, 0), mats["white"], piv, segments=14)
    grip.location = tuple(d * (length - 0.004))
    grip.rotation_euler = (phi, 0.0, 0.0)
    parts.append(grip)
    # pivot boss + bracket block on the deck front
    parts.append(_disc_y(bgm, name + "_boss", (pivot_local[0], pivot_local[1] + 0.006, pivot_local[2]),
                         0.012, 0.014, mats["brass"], root, seg=14))
    parts.append(bgm.box(name + "_bracket", (pivot_local[0], pivot_local[1] + 0.016, pivot_local[2] - 0.004),
                         (0.026, 0.022, 0.020), mats["brass_dark"], root, bevel=0.003))
    return piv, parts


def build_miniature(bgm, name="miniature_time_machine"):
    """The miniature Time Machine (Wells, Chapter II): ~0.28 x 0.14 x 0.24 m."""
    register_palette(bgm)
    cx, cy, base = MODEL["centre_x"], MODEL["centre_y"], MODEL["base_z"]
    root = bgm.group(name, (cx, cy, base), 0.0)
    brass = ghost_material(bgm, "brass", "form")
    brass_d = ghost_material(bgm, "brass_dark", "form")
    nickel = ghost_material(bgm, "nickel", "form")
    ivory = ghost_material(bgm, "ivory", "form")
    saddle = ghost_material(bgm, "saddle", "form")
    crystal = ghost_material(bgm, "crystal", "glow", base_alpha=0.82)
    white = ghost_material(bgm, "lever_white", "glow")
    mats = {"brass": brass, "brass_dark": brass_d, "nickel": nickel, "ivory": ivory,
            "saddle": saddle, "crystal": crystal, "white": white}
    parts = []

    def add(o):
        parts.append(o)
        return o

    # four turned feet
    for fx in (-0.095, 0.095):
        for fy in (-0.045, 0.045):
            add(bgm.lathe("mv_foot", [(0.002, 0.0), (0.013, 0.001), (0.015, 0.007), (0.010, 0.015), (0.002, 0.018)],
                          (fx, fy, 0.0), brass, root, segments=10))
    # chassis deck (dark brass) with nickel top plate and brass runners
    add(bgm.box("mv_deck", (0.0, 0.0, 0.030), (0.235, 0.096, 0.018), brass_d, root, bevel=0.004))
    add(bgm.box("mv_deck_top", (0.0, 0.0, 0.041), (0.19, 0.070, 0.008), nickel, root, bevel=0.002))
    for fy in (-0.052, 0.052):
        add(bgm.tube("mv_runner", [(-0.118, fy, 0.046), (0.118, fy, 0.046)], 0.0045, brass, root))

    # two clock-like side rings with ivory inner hoop and crystal disc (x = -0.082, +0.082)
    for sx in (-0.082, 0.082):
        add(_ring_yz(bgm, "mv_ring_brass", (sx, 0.0, 0.112), 0.050, 0.072, 0.0075, brass, root))
        add(_ring_yz(bgm, "mv_ring_ivory", (sx, 0.0, 0.112), 0.034, 0.050, 0.0040, ivory, root, n=24))
        add(_disc_x(bgm, "mv_crystal", (sx, 0.0, 0.112), 0.027, 0.010, crystal, root, seg=20))
        add(_disc_x(bgm, "mv_hub", (sx, 0.0, 0.112), 0.013, 0.026, brass, root, seg=12,
                    profile=[(0.0015, -0.013), (0.010, -0.012), (0.013, -0.006), (0.013, 0.006),
                             (0.010, 0.012), (0.0015, 0.013)]))
    # central twisted bar: nickel axle with braided brass + ivory strands
    add(bgm.tube("mv_axle", [(-0.128, 0.0, 0.112), (0.128, 0.0, 0.112)], 0.0035, nickel, root))
    add(_helix_x(bgm, "mv_twist_brass", -0.126, 0.126, 0.0, 0.112, 0.0095, 4.0, 0.0, 0.0050, brass, root))
    add(_helix_x(bgm, "mv_twist_ivory", -0.126, 0.126, 0.0, 0.112, 0.0095, 4.0, math.pi, 0.0050, ivory, root))

    # spine rails and cross ties above the bar
    for fy in (-0.030, 0.030):
        add(bgm.tube("mv_spine", [(-0.115, fy, 0.158), (0.115, fy, 0.158)], 0.0055, brass, root))
    for sx in (-0.105, -0.035, 0.035, 0.105):
        add(bgm.box("mv_tie", (sx, 0.0, 0.158), (0.012, 0.080, 0.010), brass_d, root, bevel=0.002))

    # saddle: leather seat, cantle, pommel, stirrups
    add(bgm.box("mv_saddle_seat", (0.0, 0.0, 0.183), (0.112, 0.074, 0.022), saddle, root, bevel=0.008))
    add(bgm.box("mv_saddle_cantle", (-0.050, 0.0, 0.200), (0.026, 0.076, 0.040), saddle, root, bevel=0.009))
    add(bgm.box("mv_saddle_pommel", (0.050, 0.0, 0.196), (0.022, 0.060, 0.030), saddle, root, bevel=0.008))
    for sy in (-0.041, 0.041):
        add(bgm.tube("mv_stirrup_strap", [(0.012, sy, 0.176), (0.008, sy, 0.148), (0.0, sy * 1.06, 0.132),
                                          (-0.008, sy, 0.148), (-0.012, sy, 0.176)], 0.0030, saddle, root))
        add(bgm.tube("mv_stirrup_iron", [(0.0, sy * 1.06, 0.132), (0.0, sy * 1.18, 0.118),
                                         (0.016, sy * 1.06, 0.118), (0.0, sy * 1.06, 0.132)], 0.0028, brass, root))

    # front clock dial with ivory face, brass bezel and two hands
    dial = (0.006, -0.0585, 0.112)
    add(_disc_y(bgm, "mv_dial", dial, 0.024, 0.006, ivory, root, seg=24))
    add(_ring_xz(bgm, "mv_bezel", (dial[0], dial[1] - 0.0035, dial[2]), 0.0255, 0.0255, 0.0026, brass, root, n=24))
    add(bgm.tube("mv_hand_h", [(dial[0], dial[1] - 0.006, dial[2]), (dial[0] + 0.012, dial[1] - 0.006, dial[2] + 0.010)],
                 0.0022, brass_d, root))
    add(bgm.tube("mv_hand_m", [(dial[0], dial[1] - 0.006, dial[2]), (dial[0] - 0.009, dial[1] - 0.006, dial[2] + 0.020)],
                 0.0018, brass_d, root))

    # two white levers: future (animated pivot) and reverse (static pivot)
    piv_f, lf = _build_lever(bgm, "mv_lever_future", LEVER["pivot_future"], root, mats)
    piv_r, lr = _build_lever(bgm, "mv_lever_reverse", LEVER["pivot_reverse"], root, mats)
    parts.append(piv_f)
    parts.append(piv_r)
    parts.extend(lf)
    parts.extend(lr)

    for p in parts:
        p["demo_prop"] = "miniature"
    ghost = [brass, brass_d, nickel, ivory, saddle, crystal, white]
    return {
        "root": root, "parts": parts, "ghost_materials": ghost,
        "lever_future": piv_f, "lever_reverse": piv_r,
        "lever_chains": lf + lr,
        "centre": (cx, cy, base),
    }


# ------------------------------------------------------------------ supporting glass
def build_static_glass(bgm, src_obj, name="psychologist_GlassOnTable"):
    """Upright copy of an existing glass prop (e.g. the Psychologist's)."""
    obj = src_obj.copy()
    obj.data = src_obj.data.copy()
    obj.name = name
    obj.data.name = name
    obj.animation_data_clear()
    for coll in src_obj.users_collection:
        coll.objects.link(obj)
    obj.parent = None
    obj.parent_type = "OBJECT"
    obj.parent_bone = ""
    obj.matrix_parent_inverse.identity()
    obj.location = GLASS_SPOT
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    obj["demo_prop"] = "glass_table"
    return obj
