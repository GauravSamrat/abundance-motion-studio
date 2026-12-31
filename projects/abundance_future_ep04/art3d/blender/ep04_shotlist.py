"""Ep04 shot list for the full 3D plate pass (58 shots).

Camera/blocking follow EP04_PRODUCTION_SPEC.json and the preserved 2D plates.
All text-free plates are composed so the shared graphic-text anchor at 70 %
from top lands on a clean paper / plaque / card region.
"""
from __future__ import annotations

TT = "time_traveller"
FI = "filby"
PS = "psychologist"
NA = "narrator"
ED = "editor"
ME = "medical_man"


def seat(cid, pose=None, **kw):
    d = {"id": cid, "mode": "seated", "pose": pose or {}}
    d.update(kw)
    return d


def free(cid, loc, yaw=0.0, pose=None, **kw):
    d = {"id": cid, "mode": "free", "loc": list(loc), "yaw": yaw, "pose": pose or {}}
    d.update(kw)
    return d


def cam(pos, target, lens, roll=0.0):
    return {"pos": list(pos), "target": list(target), "lens": float(lens), "roll": float(roll)}


LEVER_HOLD = {
    "upper_arm.L": [-138.0, 0.0, -22.0], "upper_arm.R": [-138.0, 0.0, 22.0],
    "forearm.L": [-8.0, 0.0, 0.0], "forearm.R": [-8.0, 0.0, 0.0],
    "hand.L": [-4.0, 0.0, 0.0], "hand.R": [-4.0, 0.0, 0.0],
    "spine": [3.0, 0.0, 0.0], "chest": [1.0, 0.0, 0.0],
}
LOOK_LEFT = {"neck": [0.0, -7.0, 0.0], "head": [0.0, -17.0, 0.0]}
LOOK_LEFT_SOFT = {"neck": [0.0, -4.0, 0.0], "head": [0.0, -9.0, 0.0]}

SHOTS = {}


def add(sid, env, cast, camera, props=None, glass_hand=None, glass_hidden=None, note="", **extra):
    d = {"id": sid, "env": env, "cast": cast, "camera": camera, "props": props or {},
         "glass_hand": glass_hand or {}, "glass_hidden": glass_hidden or [], "note": note}
    d.update(extra)
    SHOTS[sid] = d


# ====================================================================== S01
ROOM_OPEN = {"kind": "room", "table": True, "entry": "open", "clock": True, "remove_curtain": True}
ROOM_CLOSED = {"kind": "room", "table": True, "entry": "closed", "clock": True, "remove_curtain": True}
ROOM_TABLE = {"kind": "room", "table": True, "clock": True}

add("S01_01", {"kind": "glass_closeup"}, [], cam([0.12, -1.65, 0.94], [0.0, 0.0, 0.85], 48),
    note="non-cast insert: wine glass close-up, surface about to tremble; clean, no text")
add("S01_02", ROOM_OPEN, [
    seat(FI, LOOK_LEFT), seat(PS, LOOK_LEFT), seat(NA, LOOK_LEFT), seat(ED, LOOK_LEFT), seat(ME, LOOK_LEFT),
    free(TT, (-2.55, 3.82, 0.02), 0.0, {"spine": [6.0, 0.0, 0.0], "neck": [4.0, 0.0, 0.0], "head": [8.0, 0.0, 0.0],
                                        "upper_arm.R": [-8.0, 0.0, -6.0]}, wrecked="full", chin_cut=True),
], cam([0.5, -4.25, 1.68], [0.1, 2.15, 1.03], 26.0),
    note="wide: full dinner table left/centre, open entry door screen-left with wrecked TT; every head turns to him")
add("S01_03", ROOM_OPEN, [
    free(TT, (-2.55, 3.82, 0.02), 0.0, {"spine": [5.0, 0.0, -3.0], "neck": [5.0, 0.0, 0.0],
                                        "head": [10.0, 2.0, 0.0], "upper_arm.R": [-8.0, 0.0, -7.0],
                                        "upper_arm.L": [5.0, 0.0, 8.0]}, wrecked="full", chin_cut=True),
], cam([-1.95, -0.60, 1.16], [-2.50, 3.82, 1.10], 42.0),
    note="medium full-figure TT in the open doorway: grey dusty coat, torn socks, chin cut, vacant eyes")
add("S01_04", ROOM_TABLE, [
    free(ME, (0.30, 2.56, 0.02), -4.0, {"spine": [7.0, 0.0, 0.0], "neck": [2.0, 8.0, 0.0],
                                        "head": [2.0, 12.0, 0.0]}, half_rise=True),
    free(FI, (-0.40, 2.60, 0.02), 4.0, {"spine": [2.0, 0.0, 0.0], "neck": [2.0, -4.0, 0.0],
                                        "head": [5.0, -8.0, 0.0]}),
], cam([-0.05, -0.20, 1.66], [-0.05, 2.58, 1.55], 60.0),
    note="close two-shot: Doctor half-risen, Filby's smile dropped; clean dark upper background")
add("S01_05", ROOM_TABLE, [
    free(TT, (-0.42, 2.55, 0.02), 0.0, {"spine": [3.0, 0.0, 0.0], "neck": [4.0, -4.0, 0.0],
                                        "head": [2.0, -8.0, 0.0], "upper_arm.R": [-50.0, 0.0, -18.0],
                                        "forearm.R": [-78.0, 0.0, 0.0], "hand.R": [-10.0, 0.0, 0.0]},
         wrecked="full", chin_cut=True),
], cam([-0.98, -0.50, 1.70], [-0.66, 2.55, 1.66], 72.0),
    props={TT: [{"kind": "glass", "hand": "R", "tilt_deg": [-14.0, 0.0, -18.0], "grip_z": 0.055}]},
    note="close-up TT, face in right half of frame, glass raised to lips")

# ====================================================================== S02
add("S02_01", {"kind": "brand_bg"}, [], cam([0.0, -3.8, 1.62], [0.0, 3.6, 2.15], 35.0),
    note="non-cast centred brand card background; gold rule sits above the 70%-anchor text block; no baked text")

# ====================================================================== S03
ROOM_PASSAGE = {"kind": "room", "table": True, "passage": True, "clock": True, "remove_curtain": True}
add("S03_01", ROOM_TABLE, [
    seat(FI), seat(PS), seat(NA), seat(ED), seat(ME),
], cam([0.0, -3.55, 1.62], [0.0, 2.25, 1.02], 26.5),
    note="accepted Batch-1 framing upgraded: full dinner table laid with plates/cutlery/glasses/candles, five guests, empty host chair front-right")
add("S03_02", {"kind": "note_scene"}, [], cam([0.05, -2.70, 1.58], [0.0, 1.25, 1.57], 52.0),
    note="insert: folded note in Doctor's hand; blank ruled paper region carries the Devanagari note overlay at the 70% anchor")
add("S03_03", ROOM_TABLE, [
    seat(FI, {"neck": [0.0, -2.0, 0.0], "head": [1.0, -8.0, 0.0], "upper_arm.R": [-2.0, 0.0, 1.0]}),
    seat(PS),
], cam([-0.35, -1.45, 1.55], [-0.82, 1.45, 1.30], 42.0),
    props={FI: [{"kind": "spoon", "hand": "R", "grip_z": 0.055}]},
    note="upgraded Batch-1: refined spoon, full table foreground, Filby and Psychologist")
add("S03_04", ROOM_TABLE, [
    seat(FI, {"spine": [2.0, 0.0, 0.0], "head": [2.0, -8.0, 0.0]}),
    seat(ED, {"spine": [2.0, 0.0, 0.0], "neck": [1.0, 2.0, 0.0], "head": [2.0, 4.0, 0.0]}),
], cam([-1.00, 0.05, 1.58], [-1.08, 2.42, 1.27], 42.0),
    props={ED: [{"kind": "fork", "hand": "R", "tilt_deg": [0.0, 72.0, 18.0], "grip_z": 0.05}]},
    glass_hidden=[FI],
    note="upgraded Batch-1 OTS: Editor lays his fork down; Editor side table with plate/fork setting at screen-left")
# special: S03_04 room env also needs the Editor side table
SHOTS["S03_04"]["env"] = dict(ROOM_TABLE, editor_side=True)

add("S03_05", ROOM_TABLE, [
    seat(ME, {"spine": [3.0, 0.0, 0.0], "neck": [0.0, -8.0, 0.0], "head": [0.0, -14.0, 0.0],
              "upper_arm.R": [-38.0, 0.0, -12.0], "forearm.R": [-34.0, 0.0, 0.0]}),
    seat(ED, {"spine": [2.0, 0.0, 0.0], "neck": [0.0, 8.0, 0.0], "head": [0.0, 14.0, 0.0]}),
], cam([0.0, -0.70, 1.62], [0.0, 2.70, 1.32], 37.0), glass_hidden=[ME, ED],
    note="medium two-shot Doctor (drawing three lines with raised hand) and Editor")
add("S03_06", ROOM_TABLE, [
    seat(FI, {"upper_arm.L": [-48.0, 0.0, -10.0], "forearm.L": [6.0, 0.0, 0.0], "hand.L": [-4.0, 0.0, 0.0],
              "spine": [-2.0, 0.0, 0.0], "neck": [0.0, 10.0, 0.0], "head": [-2.0, 12.0, 2.0]}),
], cam([0.0, -1.25, 1.52], [-0.95, 1.10, 1.18], 40.0), glass_hand={FI: "L"},
    note="upgraded Batch-1 reverse medium: Filby toasts the empty chair with left-hand glass over the laid table")
add("S03_07", ROOM_PASSAGE, [
    seat(NA, {"spine": [-2.0, 0.0, 0.0], "chest": [-1.0, 0.0, 0.0], "neck": [0.0, -12.0, 0.0],
              "head": [0.0, -36.0, -2.0]}),
], cam([0.85, 0.15, 1.45], [0.05, 2.60, 1.32], 55.0), glass_hidden=[NA],
    note="upgraded Batch-1 close-up: Narrator screen-right, looking screen-left at the now-visible dark passage doorway")

# ====================================================================== S04
add("S04_01", ROOM_OPEN, [
    seat(FI, LOOK_LEFT), seat(PS, LOOK_LEFT), seat(NA, LOOK_LEFT), seat(ED, LOOK_LEFT),
    seat(ME, {"neck": [0.0, -8.0, 0.0], "head": [2.0, -20.0, 0.0]}),
    free(TT, (-2.10, 2.55, 0.02), 16.0, {"spine": [9.0, 0.0, -4.0], "chest": [3.0, 0.0, 0.0],
                                         "neck": [5.0, 0.0, 0.0], "head": [10.0, 2.0, 0.0],
                                         "upper_arm.R": [-10.0, 0.0, -8.0], "upper_arm.L": [4.0, 0.0, 6.0]},
         wrecked="full", chin_cut=True),
], cam([0.70, -4.00, 1.72], [-0.55, 2.15, 1.02], 25.5),
    note="wide: TT limps from the open door toward his chair, all five guests staring; laid table foreground")
add("S04_02", ROOM_TABLE, [
    seat(TT, {"spine": [-4.0, 0.0, 0.0], "chest": [-1.0, 0.0, 0.0], "neck": [-2.0, 2.0, 0.0],
              "head": [-4.0, 4.0, 0.0], "upper_arm.R": [-4.0, 0.0, 2.0], "forearm.R": [-6.0, 0.0, 0.0]},
         wrecked="coat"),
], cam([1.00, -1.15, 1.50], [1.23, 1.05, 1.29], 55.0),
    note="medium TT seated front-right with refilled glass; colour back in face, coat still dusty")
add("S04_03", ROOM_OPEN, [
    seat(FI, LOOK_LEFT), seat(PS, LOOK_LEFT), seat(NA, LOOK_LEFT), seat(ED, LOOK_LEFT),
    seat(ME, {"neck": [0.0, -10.0, 0.0], "head": [8.0, -26.0, 0.0]}),
    free(TT, (-2.45, 3.00, 0.02), -58.0, {"spine": [6.0, 0.0, 0.0], "chest": [2.0, 0.0, 0.0],
                                          "neck": [4.0, 0.0, 0.0], "head": [8.0, 0.0, 0.0],
                                          "upper_arm.R": [-8.0, 0.0, -5.0]}, wrecked="coat"),
], cam([0.50, -4.25, 1.68], [0.10, 2.15, 1.03], 26.0),
    note="wide: TT leaves screen-left past the open door; Doctor watches his feet; faint dust on the rug")
add("S04_04", ROOM_TABLE, [
    free(ED, (-0.74, 2.55, 0.02), -6.0, {"spine": [6.0, 0.0, -4.0], "neck": [2.0, 6.0, 0.0],
                                         "head": [1.0, 12.0, 0.0]}),
    free(FI, (0.02, 2.60, 0.02), 6.0, {"spine": [6.0, 0.0, 4.0], "neck": [0.0, -8.0, 0.0],
                                       "head": [0.0, -14.0, 0.0]}),
], cam([-0.30, -0.25, 1.62], [-0.30, 2.60, 1.45], 56.0),
    note="medium: Editor and Filby heads together, sharing a private joke (mime headline pose)")
add("S04_05", ROOM_TABLE, [
    seat(TT, {"spine": [7.0, 0.0, 0.0], "chest": [2.0, 0.0, 0.0], "neck": [10.0, 0.0, 0.0],
              "head": [12.0, 0.0, 0.0], "upper_arm.R": [-25.0, 0.0, 4.0], "forearm.R": [15.0, 0.0, 0.0]},
         wrecked="coat"),
], cam([1.12, -2.15, 1.55], [1.24, 0.72, 1.10], 55.0),
    props={TT: [{"kind": "fork", "hand": "R", "grip_z": 0.05}]},
    note="close-up plate in foreground, TT eating hungrily behind it")

# ====================================================================== S05
add("S05_01", ROOM_TABLE, [
    seat(TT, {"spine": [2.0, 0.0, 0.0], "neck": [0.0, -8.0, 0.0], "head": [0.0, -24.0, 0.0]}, wrecked="coat"),
    seat(FI, {"neck": [0.0, 10.0, 0.0], "head": [0.0, 20.0, 0.0]}),
], cam([0.0, -2.55, 1.56], [0.0, 1.18, 1.25], 38.0),
    note="two-shot TT and Filby across the laid table, turned toward each other")
add("S05_02", {"kind": "pulse_scene"}, [], cam([0.10, -2.80, 1.72], [0.10, 0.72, 1.02], 48.0),
    note="insert: Doctor's fingers on TT's wrist (pulse), sleeve and warm room bokeh")
add("S05_03", ROOM_TABLE, [
    seat(ED, {"spine": [2.0, 0.0, 0.0], "neck": [1.0, 0.0, 0.0], "head": [0.0, -6.0, 0.0],
              "upper_arm.L": [-28.0, 0.0, 26.0], "forearm.L": [-82.0, 0.0, 0.0],
              "upper_arm.R": [-28.0, 0.0, -26.0], "forearm.R": [-82.0, 0.0, 0.0]}),
], cam([-0.78, -0.95, 1.55], [-1.12, 2.58, 1.33], 62.0), glass_hidden=[ED],
    note="medium Editor, arms folded, unconvinced")
add("S05_04", {"kind": "pocket_scene"}, [], cam([0.0, -2.60, 1.55], [0.0, 0.85, 0.96], 46.0),
    note="insert: stopped pocket watch and strange green leaf fragment on dusty sleeve")
add("S05_05", ROOM_TABLE, [
    seat(TT, {"spine": [2.0, 0.0, 0.0], "neck": [0.0, -4.0, 0.0], "head": [0.0, -8.0, 0.0],
              "upper_arm.R": [0.0, 0.0, 0.0]}, wrecked="coat"),
], cam([1.02, -0.95, 1.50], [1.23, 1.02, 1.31], 62.0), glass_hidden=[TT],
    note="close-up TT looking from face to face")
add("S05_06", ROOM_TABLE, [
    seat(TT, {"spine": [8.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0], "neck": [1.0, -2.0, 0.0], "head": [2.0, -4.0, 0.0]}, wrecked="coat"),
    seat(FI, {"spine": [-6.0, 0.0, 0.0], "neck": [-1.0, 4.0, 0.0], "head": [-1.0, 8.0, 0.0]}),
    seat(PS, {"spine": [8.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0]}),
    seat(NA, {"spine": [7.0, 0.0, 0.0], "chest": [2.0, 0.0, 0.0]}),
    seat(ED, {"spine": [8.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0]}),
    seat(ME, {"spine": [8.0, 0.0, 0.0], "chest": [3.0, 0.0, 0.0]}),
], cam([0.0, -4.15, 1.68], [0.0, 2.08, 1.02], 27.0),
    note="wide: everyone leans in over the laid table, Filby last (leaning back)")

# ====================================================================== S06
LAB_WIDE = {"kind": "lab", "clock": True}
LAB_TT = (1.45, 1.14, 0.02)
add("S06_01", LAB_WIDE, [
    free(TT, (0.02, 1.00, 0.02), 0.0, {"neck": [0.0, 10.0, 0.0], "head": [0.0, 16.0, 0.0]}),
], cam([-0.20, -5.60, 2.00], [0.25, 2.00, 1.85], 28.0),
    note="wide laboratory establishing: big machine centre-right, TT small at left, workbench foreground left")
add("S06_02", {"kind": "bench_insert"}, [], cam([0.10, -2.90, 1.62], [0.10, 0.75, 1.15], 48.0),
    note="non-cast insert: two working hands, big screw/plate, oil can, workbench")
add("S06_03", LAB_WIDE, [
    free(TT, LAB_TT, 0.0, dict(LEVER_HOLD, neck=[2.0, 0.0, 0.0], head=[2.0, 0.0, 0.0])),
], cam([1.12, -1.05, 1.55], [1.45, 1.10, 1.56], 38.0),
    note="low-angle medium: TT behind the machine console, a hand on each tall lever, swallowing")
add("S06_04", LAB_WIDE, [
    free(TT, LAB_TT, 0.0, dict(LEVER_HOLD, **{"upper_arm.R": [-142.0, 0.0, 24.0], "forearm.R": [-4.0, 0.0, 0.0]})),
], cam([1.86, -0.62, 1.76], [1.62, 0.80, 1.62], 50.0), lever_angle=-18.0,
    note="close-up: lever console and TT's hand pressing the stop lever")
add("S06_05", {"kind": "big_clock"}, [], cam([0.0, -5.00, 1.53], [0.0, 0.45, 1.53], 38.0),
    note="non-cast insert: laboratory clock reads 10:01; blank brass plaque at 70%-anchor for clock_1001 overlay")
add("S06_06", {"kind": "lab", "clock": True, "housekeeper": True}, [
    free(TT, (0.02, 1.00, 0.02), 0.0, {"neck": [0.0, -10.0, 0.0], "head": [0.0, -16.0, 0.0],
                                      "upper_arm.R": [-10.0, 0.0, -8.0]}),
], cam([0.0, -6.00, 2.10], [0.10, 2.00, 1.85], 27.0),
    note="wide: second push; the housekeeper shoots across the lab like an arrow (ghost trail) and is gone")

# ====================================================================== S07
STREAM_GOLD = {"kind": "stream", "variant": "gold", "machine_pos": [0.0, 1.2, 0.0], "machine_scale": 6.8}
STREAM_RIDE = (0.0, 0.78, 0.02)
STREAM_GOLD["machine_pos"] = [0.0, 1.2, 0.0]
add("S07_01", STREAM_GOLD, [
    free(TT, STREAM_RIDE, 0.0, dict(LEVER_HOLD, head=[0.0, -6.0, 0.0])),
], cam([0.15, -1.90, 1.58], [0.0, 1.05, 1.60], 42.0),
    note="medium TT on the machine, glowing time-stream backdrop separated behind (slow rotation in assembly)")
add("S07_02", {"kind": "stream_sky"}, [], cam([0.0, -2.0, 4.0], [0.0, 30.0, 15.0], 24.0),
    note="non-cast: vast sky, sun as a glowing arc, pale moon, low hills")
add("S07_03", STREAM_GOLD, [
    free(TT, STREAM_RIDE, 0.0, {**LEVER_HOLD, "spine": [6.0, 0.0, -3.0], "chest": [2.0, 0.0, 0.0],
                                "head": [8.0, -4.0, -3.0]}),
], cam([0.30, -0.42, 1.88], [0.02, 0.94, 1.72], 58.0),
    note="extreme close-up: TT's knuckles on the lever, lurching face behind")
add("S07_04", {"kind": "skyline"}, [], cam([0.0, -8.0, 2.2], [0.0, 17.0, 4.2], 28.0),
    note="wide skyline parallax plate: layered towers rise into mist, warm sky")
add("S07_05", {"kind": "dial_panel", "mode": "race"}, [], cam([0.0, -6.2, 2.0], [0.0, 0.0, 1.78], 50.0),
    note="non-cast insert: four racing year dials; blank brass year strip centred at the 70% anchor")
add("S07_06", STREAM_GOLD, [
    free(TT, STREAM_RIDE, 0.0, {**LEVER_HOLD, "spine": [1.0, 0.0, 0.0], "neck": [-2.0, 4.0, 0.0],
                                "head": [-2.0, 8.0, 0.0], "upper_arm.L": [-38.0, 0.0, 16.0]}),
], cam([0.25, -0.52, 1.74], [0.0, 0.82, 1.66], 58.0),
    note="close-up TT, exhilarated, speed streaks behind")
add("S07_07", {"kind": "stream", "variant": "green", "machine_pos": [0.0, 0.8, 0.0], "machine_scale": 6.0}, [
    free(TT, (-0.95, 0.90, 0.02), 12.0, {}),
], cam([0.0, -24.0, 4.5], [0.0, 10.0, 3.2], 30.0),
    note="very wide: tiny machine and TT in the vast green future, strange pale towers far off")

# ====================================================================== S08
STREAM_GOLD_S8 = {"kind": "stream", "variant": "gold", "machine_pos": [0.0, 1.2, 0.0], "machine_scale": 6.8}
add("S08_01", STREAM_GOLD_S8, [
    free(TT, STREAM_RIDE, 0.0, dict(LEVER_HOLD, spine=[1.0, 0.0, 0.0], neck=[0.0, -3.0, 0.0], head=[0.0, -6.0, 0.0])),
], cam([0.20, -0.18, 1.82], [0.0, 0.80, 1.72], 70.0),
    note="close-up TT eyes: doubt replaces joy")
add("S08_02", {"kind": "ghost_wall"}, [], cam([0.0, -4.2, 1.8], [0.0, 1.6, 1.4], 38.0),
    note="non-cast: ghost stone wall and translucent machine silhouette in the same place")
add("S08_03", LAB_WIDE, [
    free(TT, LAB_TT, 0.0, dict(LEVER_HOLD, **{"upper_arm.R": [-144.0, 0.0, 28.0], "forearm.R": [-4.0, 0.0, 0.0],
                                              "hand.R": [-8.0, 0.0, 0.0], "spine": [4.0, 0.0, 0.0],
                                              "neck": [4.0, -6.0, 0.0], "head": [8.0, -10.0, 0.0]})),
], cam([1.58, -0.80, 1.76], [1.60, 0.88, 1.68], 46.0),
    note="medium: TT's hand reaches above the right lever, hesitates, reaches again")
add("S08_04", LAB_WIDE, [
    free(TT, LAB_TT, 0.0, {"spine": [8.0, 0.0, -4.0], "neck": [2.0, 0.0, 0.0], "head": [4.0, 0.0, 0.0],
                           "upper_arm.R": [-58.0, 0.0, -18.0], "forearm.R": [-36.0, 0.0, 0.0],
                           "hand.R": [-10.0, 0.0, 0.0]}),
], cam([1.86, -0.10, 1.88], [1.42, 0.93, 1.62], 62.0), lever_angle=-34.0,
    note="close-up: TT yanks the lever down")
add("S08_05", {"kind": "lawn_impact", "machine_pos": [1.0, 1.0, 0.0], "machine_scale": 6.8}, [
    free(TT, (-0.75, 0.55, 0.0), 25.0, {"upper_arm.L": [-30.0, 0.0, 20.0], "upper_arm.R": [20.0, 0.0, -20.0],
                                        "spine": [-6.0, 0.0, 0.0], "head": [8.0, 0.0, 8.0]},
         wrecked="coat", tilt=[74.0, 0.0, 25.0], ground_z=0.03),
], cam([-0.15, -3.55, 1.36], [0.05, 0.85, 0.74], 30.0, roll=-8.0),
    note="wide impact, 8-degree canted frame: machine tipped over, TT tumbling onto the turf")

# ====================================================================== S09
add("S09_01", {"kind": "hail_hand"}, [], cam([0.15, -1.90, 0.32], [0.05, 0.90, 0.24], 50.0),
    note="ground-level close insert: TT's hand landing among hailstones and crushed flowers")
LAWN_HAIL = {"kind": "lawn", "hail": 0.34, "dusk": False}
add("S09_02", LAWN_HAIL, [
    free(TT, (-4.0, 1.35, 0.03), 8.0, {"spine": [4.0, 0.0, 0.0], "neck": [-4.0, 0.0, 0.0], "head": [-8.0, 0.0, 0.0]},
         wrecked="coat"),
], cam([0.0, -10.5, 1.8], [0.0, 10.5, 4.2], 31.0),
    note="wide, hail veil thinning: giant winged sphinx emerges on its pedestal, tiny machine and TT at left")
add("S09_03", {"kind": "lawn", "hail": 0.0, "dusk": False, "with_machine": False}, [], cam([0.40, -5.6, 0.86], [0.0, 8.3, 6.05], 40.0),
    note="non-character low-angle: weathered serene face of the sphinx with a faint half smile")
add("S09_04", {"kind": "dial_panel", "mode": "settle"}, [], cam([0.0, -6.2, 2.0], [0.0, 0.0, 1.78], 50.0),
    note="insert: four dials settle on 8, 02, 701; blank year strip at the 70% anchor")
LAWN_DAY = {"kind": "lawn", "hail": 0.0, "dusk": False}
LAWN_HEAVE = {"kind": "lawn", "hail": 0.0, "dusk": False, "machine_pos": [-1.15, 1.15, 0.0], "machine_scale": 6.4}
add("S09_05", LAWN_HEAVE, [
    free(TT, (-0.26, 1.20, 0.02), -76.0, dict(LEVER_HOLD, **{"spine": [8.0, 0.0, -4.0], "chest": [3.0, 0.0, 0.0],
                                                           "neck": [4.0, 0.0, 0.0], "head": [6.0, 0.0, 0.0]}),
         wrecked="coat"),
], cam([0.80, -3.30, 1.55], [-0.50, 1.30, 1.36], 34.0),
    note="medium: TT heaves the upright machine, half climbs in, hands shaking on levers; sphinx behind")
add("S09_06", {"kind": "lawn", "hail": 0.0, "dusk": False, "machine_pos": [0.0, 1.15, 0.0]}, [
    free(TT, (0.0, 0.72, 0.02), 0.0, dict(LEVER_HOLD, head=[0.0, 8.0, 0.0], neck=[0.0, 4.0, 0.0],
                                          spine=[1.0, 0.0, 0.0])),
], cam([0.24, -0.35, 1.86], [0.0, 0.74, 1.70], 64.0),
    note="close-up: TT's hands leave the levers, tired face; sphinx soft behind")
add("S09_07", {"kind": "lawn", "hail": 0.0, "dusk": False, "machine_pos": [-3.6, 1.0, 0.0], "machine_scale": 6.0}, [
    free(TT, (-2.0, 1.15, 0.03), 15.0, {"spine": [1.0, 0.0, 0.0], "head": [0.0, -4.0, 0.0]}, wrecked="coat"),
], cam([0.0, -14.5, 2.8], [0.0, 9.5, 4.2], 30.0),
    note="very wide: tiny TT and machine before the huge sphinx; completely alone")

# ====================================================================== S10
add("S10_01", ROOM_TABLE, [
    seat(TT), seat(FI), seat(PS), seat(NA), seat(ED), seat(ME),
], cam([0.0, -4.00, 1.64], [0.0, 2.05, 1.05], 27.0),
    note="wide: all six motionless around the laid table, untouched drinks, low warm fire")
add("S10_02", ROOM_TABLE, [
    seat(TT, {"spine": [2.0, 0.0, 0.0], "chest": [0.0, 0.0, 0.0], "neck": [0.0, 0.0, 0.0], "head": [-3.0, 0.0, -4.0],
              "upper_arm.R": [-112.0, 0.0, -14.0], "forearm.R": [-104.0, 0.0, 0.0], "hand.R": [-10.0, 0.0, 0.0],
              "upper_arm.L": [8.0, 0.0, 6.0]}),
], cam([1.02, -1.05, 1.54], [1.23, 1.05, 1.37], 55.0), glass_hidden=[TT],
    note="medium TT rising: rubbing his eyes with one hand, beginning to stand")
add("S10_03", ROOM_TABLE, [
    free(FI, (-0.38, 2.64, 0.02), 4.0, {"spine": [3.0, 0.0, 0.0], "neck": [0.0, -4.0, 0.0], "head": [-2.0, -10.0, 0.0],
                                        "upper_arm.L": [-20.0, 0.0, 32.0], "forearm.L": [-14.0, 0.0, 0.0],
                                        "hand.L": [0.0, 0.0, 8.0]}),
    free(TT, (0.12, 2.58, 0.02), 0.0, {"spine": [2.0, 0.0, 0.0], "neck": [4.0, 0.0, 0.0], "head": [8.0, -4.0, 0.0]},
         wrecked="coat"),
], cam([-0.12, -0.15, 1.60], [-0.12, 2.60, 1.42], 56.0),
    note="two-shot: Filby serious for the first time, his hand on TT's sleeve")
add("S10_04", ROOM_TABLE, [
    seat(TT, {"spine": [2.0, 0.0, 0.0], "neck": [2.0, 4.0, 0.0], "head": [1.0, 6.0, 3.0]}, wrecked="coat"),
], cam([1.00, -0.95, 1.52], [1.23, 1.02, 1.32], 65.0), glass_hidden=[TT],
    note="close-up TT: small tired smile, sitting back down")
add("S10_05", {"kind": "flower_rug"}, [], cam([0.0, -1.55, 1.48], [-0.06, 1.00, 0.90], 52.0),
    note="non-cast insert: wilted white flower on the red rug, petals, Narrator's hand reaching in")

# ====================================================================== S11
add("S11_01", {"kind": "lawn", "hail": 0.0, "dusk": False, "bushes": True, "close_bushes": True,
               "with_machine": False, "with_sphinx": False}, [
    free(TT, (0.0, 0.60, 0.02), 0.0, {"spine": [0.0, 0.0, 4.0], "neck": [0.0, -18.0, 0.0], "head": [0.0, -32.0, 0.0],
                                      "upper_arm.R": [-12.0, 0.0, 0.0]}, wrecked="coat"),
], cam([-0.25, -2.00, 1.52], [0.0, 0.75, 1.36], 52.0),
    note="medium TT, flowering bushes close behind; he turns as leaves shiver")
add("S11_02", {"kind": "eloi_lever"}, [], cam([0.03, -0.98, 1.76], [0.03, 0.0, 1.76], 55.0),
    note="close-up: the big ivory lever grip with a small pale Eloi hand laying a white flower on it")
add("S11_03", {"kind": "eloi_silhouette"}, [], cam([0.0, -0.90, 1.02], [0.0, 2.05, 0.86], 34.0),
    note="Eloi silhouette between dark foreground leaves, large luminous eyes catching the light once")

# ====================================================================== S12
add("S12_01", {"kind": "end_card"}, [], cam([0.0, -4.2, 1.62], [0.0, 3.0, 1.95], 35.0),
    note="end card: dimmed sphinx on the right, left third clear for end-title graphics; no baked text")


def validate():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    spec = json.loads((root / "EP04_PRODUCTION_SPEC.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in spec["shots"]]
    missing = [i for i in ids if i not in SHOTS]
    extra = [i for i in SHOTS if i not in ids]
    if missing or extra:
        raise SystemExit(f"shotlist mismatch missing={missing} extra={extra}")
    return ids


if __name__ == "__main__":
    print(len(SHOTS), "shots;", validate() == list(SHOTS.keys()))
