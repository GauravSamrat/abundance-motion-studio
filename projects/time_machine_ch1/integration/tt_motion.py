"""Basic procedural motion for the AMS humanoid rig (walk, settle, look, gesture).

All motion is authored as a single baked 8-second test at 24 fps (frames 1-192):

    1-17    stands at the start mark (subtle breathing)
    17-65   walks 4 steps towards the camera/room centre (2 gait cycles)
    65-77   closing step: trailing foot comes up beside the other, stops
    77-96   settles: damped knee dip, breathing resumes
    92-153  looks around: turns head/neck/chest to his left, then to his right
    154-190 small greeting gesture with the screen-left arm, then lowers it
    190-192 holds the rest pose

Conventions (verified against the bone rolls set in tt_rig):
  * armature object faces -Y at rotation z = 0 (towards the room camera).
  * up-pointing bones (hips/spine/chest/neck/head): rx > 0 nods / leans
    forward, ry > 0 turns towards +X (the character's left, screen right),
    rz > 0 tilts towards +X.
  * down-pointing limb bones: rx < 0 swings the limb forward (-Y), rx > 0
    swings it back.  Thigh flexion T is stored positive-forward and written as
    rx = -T; knee flexion K (positive = heel towards the buttock) is shin rx.
  * arm rz = -side * deg lifts the arm outward (side -1 = .L at -X).
"""
from __future__ import annotations

import math
from collections import defaultdict

from mathutils import Vector

DEFAULTS = {
    "fps": 24,
    "frame_start": 1,
    "frame_end": 192,
    "ground_z": 0.020,          # top of the room rug in the approved scene
    "walk_start": 17,           # first frame of the walk
    "walk_cycles": 2.0,         # 2 full cycles = 4 steps
    "cycle_frames": 24.0,       # 1.0 s per gait cycle
    "close_frames": 12.0,       # closing half step
    "settle_frames": 19.0,      # damped knee dip after landing
    "T_MAX": 17.0,              # hip flexion amplitude (deg)
    "K_BASE": 2.0,              # knee flexion at heel strike / toe off
    "K_SWAY": 3.0,              # extra stance-knee bend at mid-stance
    "K_SWING": 44.0,            # peak swing-phase knee flexion
    "K_CLOSE": 40.0,            # extra knee flexion while closing the step
    "ARM_SWING": 13.0,          # upper-arm swing amplitude
    "ELBOW_BASE": 6.0,
    "ELBOW_SWING": 10.0,
    "FOOT_SWING": 14.0,         # swing-phase ankle pitch (toes down early, up late)
    "speed_blend": 0.5,         # 0 = pure compass gait, 1 = slower blended slide
    "arm_out_deg": 4.0,         # slight arm abduction while walking
}

LOOK_YAW_KEYS = [(90, 0.0), (103, 24.0), (108, 27.0), (118, 25.0),
                 (130, -22.0), (136, -24.0), (143, -22.0), (153, 0.0)]
LOOK_PITCH_KEYS = [(90, 0.0), (104, -2.2), (118, -2.5), (130, 0.6), (143, 1.0), (153, 0.0)]
GESTURE_RAISE_KEYS = [(154, 0.0), (165, 1.0), (179, 1.0), (190, 0.0)]


def _clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def _smooth(x):
    x = _clamp(x)
    return x * x * (3.0 - 2.0 * x)


def _keyed(f, keys):
    """Piecewise smoothstep interpolation through (frame, value) keys."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            return v0 + (v1 - v0) * _smooth((f - f0) / (f1 - f0))
    return keys[-1][1]


def _fwd(T, K, Lt, Ls):
    """Foot (ankle) position ahead of the body in metres at leg angles T, K."""
    return Lt * math.sin(math.radians(T)) + Ls * math.sin(math.radians(T - K))


def _ext(T, K, Lt, Ls):
    """Vertical hip-to-ankle reach at leg angles T, K (metres)."""
    return Lt * math.cos(math.radians(T)) + Ls * math.cos(math.radians(T - K))


def _gait(theta, P):
    """Normal gait leg state for cycle phase theta in [0,1): (T, K, footW)."""
    theta = theta % 1.0
    if theta < 0.5:  # stance: foot planted, body travels over it
        T = P["T_MAX"] * math.cos(2.0 * math.pi * theta)
        K = P["K_BASE"] + P["K_SWAY"] * math.sin(2.0 * math.pi * theta) ** 2
        footW = 0.0
    else:            # swing: leg travels from behind to the front
        q = (theta - 0.5) / 0.5
        T = -P["T_MAX"] * math.cos(math.pi * q)
        K = P["K_BASE"] + (P["K_SWING"] - P["K_BASE"]) * math.sin(math.pi * q) ** 1.3
        footW = P["FOOT_SWING"] * math.sin(2.0 * math.pi * q)
    return T, K, footW


def timeline(P):
    f0 = P["walk_start"]
    fw_end = f0 + P["walk_cycles"] * P["cycle_frames"]
    fcl_end = fw_end + P["close_frames"]
    return {"walk_start": f0, "walk_end": fw_end, "close_end": fcl_end,
            "settle_end": fcl_end + P["settle_frames"]}


def total_distance(info, P):
    """Total forward travel of the walk incl. the closing step (metres)."""
    R = info["rest"]
    fwd0 = _fwd(P["T_MAX"], P["K_BASE"], R["thigh_dz"], R["shin_dz"])
    step = 2.0 * fwd0
    return P["walk_cycles"] * step + fwd0, {"fwd0": fwd0, "step": step}


def _locomotion(f, P, R, TL):
    """Return (travel_m, hip_dz, legL=(T,K,footW), legR=(T,K,footW))."""
    Lt, Ls = R["thigh_dz"], R["shin_dz"]
    f0, fw_end, fcl_end = TL["walk_start"], TL["walk_end"], TL["close_end"]
    beta = P["speed_blend"]
    fwd0 = _fwd(P["T_MAX"], P["K_BASE"], Lt, Ls)
    step = 2.0 * fwd0
    n_half = int(round(P["walk_cycles"] * 2.0))  # number of walk steps (4)

    if f < f0:
        travel = 0.0
        legL = legR = (0.0, 0.0, 0.0)
    elif f <= fw_end:
        g = (f - f0) / P["cycle_frames"]
        h = 2.0 * g
        k = min(int(math.floor(h)), n_half - 1)
        frac = h - k
        theta = frac * 0.5
        Ts, Ks, _ = _gait(theta, P)  # stance leg (left if k even, right if odd)
        fwd_s = _fwd(Ts, Ks, Lt, Ls)
        travel = k * step + (1 - beta) * (fwd0 - fwd_s) + beta * step * frac
        legL = _gait(g, P)
        legR = _gait(g + 0.5, P)
    elif f <= fcl_end:
        tau = (f - fw_end) / P["close_frames"]
        theta = 0.25 * (1.0 - (1.0 - tau) ** 2)       # 0 -> 0.25, easing out
        Ts = P["T_MAX"] * math.cos(2.0 * math.pi * theta)
        Ks = P["K_BASE"] + P["K_SWAY"] * math.sin(2.0 * math.pi * theta) ** 2
        travel = n_half * step + (fwd0 - _fwd(Ts, Ks, Lt, Ls))
        q = 1.0 - (1.0 - tau) ** 2                     # closing swing 0 -> 1
        Tr = -P["T_MAX"] * math.cos(0.5 * math.pi * q)
        Kr = P["K_BASE"] + (P["K_CLOSE"] + P["K_SWAY"]) * math.sin(math.pi * q) ** 1.3
        fr = P["FOOT_SWING"] * math.sin(2.0 * math.pi * q)
        legL = (Ts, Ks, 0.0)
        legR = (Tr, Kr, fr)
    else:
        travel = n_half * step + fwd0
        t2 = _clamp((f - fcl_end) / P["settle_frames"])
        k_end = P["K_BASE"] + P["K_SWAY"]
        K = max(0.0, k_end * (1.0 - t2) ** 2 * math.cos(2.0 * math.pi * 0.9 * t2))
        legL = legR = (0.0, K, 0.0)

    ext = max(_ext(legL[0], legL[1], Lt, Ls), _ext(legR[0], legR[1], Lt, Ls))
    hip_dz = R["ankle_z"] + ext - R["hip_z"]
    return travel, hip_dz, legL, legR


def pose_at(f, P, info):
    """Evaluate the complete pose at frame f.

    Returns dict with 'travel' (m), 'hip_dz' (m), 'yaw_deg' (object heading)
    and 'pose': {bone: (rx, ry, rz) degrees}.
    """
    R = info["rest"]
    TL = timeline(P)
    pose = defaultdict(lambda: [0.0, 0.0, 0.0])

    def add(bone, rx=0.0, ry=0.0, rz=0.0):
        p = pose[bone]
        p[0] += rx
        p[1] += ry
        p[2] += rz

    travel, hip_dz, legL, legR = _locomotion(f, P, R, TL)
    f0, fw_end, fcl_end = TL["walk_start"], TL["walk_end"], TL["close_end"]
    cycle_s = P["cycle_frames"] / P["fps"]

    # ---------------- legs
    for side, sfx, (T, K, footW) in ((-1, "L", legL), (1, "R", legR)):
        add(f"thigh.{sfx}", rx=-T)
        add(f"shin.{sfx}", rx=K)
        add(f"foot.{sfx}", rx=footW + T - K)

    # ---------------- walk envelope & phase
    up = _smooth((f - f0 + 2.0) / 4.0)                 # 0 -> 1 around walk start
    down = 1.0 - _smooth((f - fw_end) / (P["close_frames"] * 0.9))
    w_walk = _clamp(up * down)
    g = _clamp((f - f0) / P["cycle_frames"], 0.0, P["walk_cycles"])
    theta_L = g % 1.0
    theta_R = (g + 0.5) % 1.0

    if w_walk > 0.0:
        for side, sfx, th in ((-1, "L", theta_L), (1, "R", theta_R)):
            arm_rx = P["ARM_SWING"] * math.cos(2.0 * math.pi * th)
            elbow = P["ELBOW_BASE"] + P["ELBOW_SWING"] * (0.5 - 0.5 * math.cos(2.0 * math.pi * th))
            add(f"upper_arm.{sfx}", rx=arm_rx * w_walk, rz=-side * P["arm_out_deg"] * w_walk)
            add(f"forearm.{sfx}", rx=-elbow * w_walk)
            add(f"hand.{sfx}", rx=-4.0 * w_walk)
        add("spine", rx=1.5 * w_walk, ry=1.5 * math.cos(2.0 * math.pi * theta_L) * w_walk)
        add("chest", rx=0.8 * w_walk, ry=4.0 * math.cos(2.0 * math.pi * theta_L) * w_walk)
        add("neck", ry=-1.5 * math.cos(2.0 * math.pi * theta_L) * w_walk)
        add("head", ry=-2.0 * math.cos(2.0 * math.pi * theta_L) * w_walk,
            rz=1.2 * math.sin(2.0 * math.pi * theta_L) * w_walk)

    # ---------------- breathing (always on, slightly deeper after walking)
    breath = math.sin(2.0 * math.pi * (f - 1) / (P["fps"] * 3.6))
    add("chest", rx=0.7 * breath)
    add("spine", rx=0.3 * breath)
    add("shoulder.L", rz=0.6 * breath)
    add("shoulder.R", rz=-0.6 * breath)

    # ---------------- landing settle (torso)
    if fcl_end <= f < TL["settle_end"]:
        t2 = (f - fcl_end) / P["settle_frames"]
        damp = (1.0 - t2) ** 2
        add("spine", rx=2.2 * damp * math.cos(2.0 * math.pi * 0.9 * t2))
        add("chest", rx=1.2 * damp * math.cos(2.0 * math.pi * 0.9 * t2))
        add("head", rx=1.5 * damp * math.sin(2.0 * math.pi * 0.9 * t2))

    # ---------------- look around
    yaw = _keyed(f, LOOK_YAW_KEYS)
    pitch = _keyed(f, LOOK_PITCH_KEYS)
    if yaw != 0.0 or pitch != 0.0:
        add("chest", ry=0.20 * yaw, rz=0.05 * yaw)
        add("spine", ry=0.10 * yaw, rz=0.04 * yaw)
        add("neck", ry=0.25 * yaw, rx=0.35 * pitch)
        add("head", ry=0.55 * yaw, rx=0.65 * pitch, rz=0.10 * yaw)

    # ---------------- small hand gesture (arm on side -1, .L at -X)
    e = _keyed(f, GESTURE_RAISE_KEYS)
    if e > 0.0:
        wave_env = _smooth((f - 166.0) / 2.0) * (1.0 - _smooth((f - 178.0) / 2.0))
        wave = math.sin(2.0 * math.pi * (f - 166.0) / 7.0) * wave_env
        add("upper_arm.L", rx=-38.0 * e, rz=14.0 * e)
        add("forearm.L", rx=-98.0 * e - 4.0 * e * wave, rz=6.0 * e + 8.0 * wave)
        add("hand.L", rx=-6.0 * e, rz=-10.0 * e + 18.0 * wave)
        add("chest", ry=-3.0 * e, rx=-1.0 * e)
        add("neck", ry=-6.0 * e)
        add("head", ry=-8.0 * e, rx=2.5 * e, rz=-3.0 * e)

    yaw_obj = P.get("heading_deg", 0.0)
    return {"travel": travel, "hip_dz": hip_dz, "yaw_deg": yaw_obj,
            "pose": {k: tuple(v) for k, v in pose.items()}}


def _action_fcurves(action):
    """Blender 4.2 slotted actions keep fcurves in layers/strips/channelbags."""
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return action.fcurves
    curves = []
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    return curves


def bake_animation(rig, info, P, heading_deg, end_xy, name="TT_Test_WalkLookGesture"):
    """Bake the whole pose per frame and keyframe it. Returns a summary dict."""
    import bpy

    scene = bpy.context.scene
    R = info["rest"]
    Lt, Ls = R["thigh_dz"], R["shin_dz"]
    fwd0 = _fwd(P["T_MAX"], P["K_BASE"], Lt, Ls)
    step = 2.0 * fwd0
    dist = P["walk_cycles"] * step + fwd0
    hr = math.radians(heading_deg)
    hx, hy = math.sin(hr), -math.cos(hr)          # forward direction for yaw
    start_x, start_y = end_xy[0] - hx * dist, end_xy[1] - hy * dist

    P = dict(P)
    P["heading_deg"] = heading_deg
    scene.render.fps = int(P["fps"])
    scene.render.fps_base = 1.0
    scene.frame_start = int(P["frame_start"])
    scene.frame_end = int(P["frame_end"])

    if rig.animation_data is None:
        rig.animation_data_create()
    action = bpy.data.actions.new(name)
    rig.animation_data.action = action

    bones = [pb.name for pb in rig.pose.bones]
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"

    frames = range(int(P["frame_start"]), int(P["frame_end"]) + 1)
    for f in frames:
        st = pose_at(f, P, info)
        for bname in bones:
            rx, ry, rz = st["pose"].get(bname, (0.0, 0.0, 0.0))
            pb = rig.pose.bones[bname]
            pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
            pb.keyframe_insert("rotation_euler", frame=f, group=bname)
        rig.location = (start_x + hx * st["travel"], start_y + hy * st["travel"],
                        P["ground_z"] + st["hip_dz"])
        rig.rotation_euler = (0.0, 0.0, math.radians(heading_deg))
        rig.keyframe_insert("location", frame=f)
        rig.keyframe_insert("rotation_euler", frame=f)

    for fc in _action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

    scene.frame_set(int(P["frame_start"]))
    return {
        "action": action.name, "frames": [int(P["frame_start"]), int(P["frame_end"])],
        "fps": int(P["fps"]), "duration_s": (P["frame_end"] - P["frame_start"] + 1) / P["fps"],
        "timeline": timeline(P), "distance_m": round(dist, 4),
        "step_length_m": round(step, 4), "start_xy": (round(start_x, 4), round(start_y, 4)),
        "end_xy": (round(end_xy[0], 4), round(end_xy[1], 4)),
        "heading_deg": heading_deg, "ground_z": P["ground_z"],
        "walk_speed_avg_m_s": round(step / (P["cycle_frames"] / P["fps"] / 2.0), 3),
    }
