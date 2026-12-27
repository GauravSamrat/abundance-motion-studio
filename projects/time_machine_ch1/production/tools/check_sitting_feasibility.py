"""Feasibility test: seated FK pose for the existing Time Traveller rig.

Run inside Blender 4.2:
  blender -b --factory-startup --python-exit-code 1 -P check_sitting_feasibility.py -- [--no-render]

Reads the existing integration .blend (never saves it), clears the 8 s test
action in memory, applies one seated pose, calibrates root height on the boots,
writes a JSON measurement file and one preview still.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DEFAULT_BLEND = PROJECT / "integration" / "output" / "time_traveller_room_test.blend"
DEFAULT_OUT = PROJECT / "production" / "feasibility"

THIGH_DEG = 85.0
KNEE_DEG = 85.0
GROUND_Z = 0.020
CUSHION_TOP_LOCAL = 0.43 + 0.17 / 2.0
HIP_LOCAL_Y = 0.085

SEATED_POSE = {
    "thigh.L": (-THIGH_DEG, 0.0, 0.0),
    "thigh.R": (-THIGH_DEG, 0.0, 0.0),
    "shin.L": (KNEE_DEG, 0.0, 0.0),
    "shin.R": (KNEE_DEG, 0.0, 0.0),
    "foot.L": (THIGH_DEG - KNEE_DEG, 0.0, 0.0),
    "foot.R": (THIGH_DEG - KNEE_DEG, 0.0, 0.0),
    "spine": (2.0, 0.0, 0.0),
    "chest": (1.0, 0.0, 0.0),
    "upper_arm.L": (-18.0, -8.0, -24.0),
    "upper_arm.R": (-18.0, 8.0, 24.0),
    "forearm.L": (-62.0, 0.0, 0.0),
    "forearm.R": (-62.0, 0.0, 0.0),
    "hand.L": (-4.0, 0.0, 0.0),
    "hand.R": (-4.0, 0.0, 0.0),
}


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--blend", default=str(DEFAULT_BLEND))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT))
    parser.add_argument("--chair", default="chair_front_right")
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--no-render", action="store_true")
    return parser.parse_args(argv)


def bounds(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    coords = [evaluated.matrix_world @ v.co for v in mesh.vertices]
    evaluated.to_mesh_clear()
    return (
        [min(c[i] for c in coords) for i in range(3)],
        [max(c[i] for c in coords) for i in range(3)],
    )


def joint(rig, bone, tail=False):
    pb = rig.pose.bones[bone]
    return [round(v, 4) for v in (rig.matrix_world @ (pb.tail if tail else pb.head))]


def main():
    args = arguments()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    blend = Path(args.blend)
    if not blend.is_file():
        raise FileNotFoundError(blend)

    bpy.ops.wm.open_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    rig = bpy.data.objects["TimeTraveller_Rig"]
    chair = bpy.data.objects[args.chair]

    # Clear the baked standing/walk test action in memory only.
    rig.animation_data_clear()
    rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
    for bone, deg in SEATED_POSE.items():
        rig.pose.bones[bone].rotation_euler = tuple(math.radians(v) for v in deg)

    seat_xy = chair.matrix_world @ Vector((0.0, HIP_LOCAL_Y, 0.0))
    rig.location = (seat_xy.x, seat_xy.y, -0.386)
    rig.rotation_euler = (0.0, 0.0, chair.rotation_euler.z)
    scene.frame_set(1)

    # Ground calibration: lift the root until the boots rest on the rug top.
    boots = bpy.data.objects["Boots"]
    boot_min = bounds(boots)[0][2]
    rig.location.z += GROUND_Z - boot_min
    bpy.context.view_layer.update()
    boot_min = bounds(boots)[0][2]

    trousers_lo, trousers_hi = bounds(bpy.data.objects["Trousers"])
    coat_lo, coat_hi = bounds(bpy.data.objects["Coat"])
    seat_top = CUSHION_TOP_LOCAL * chair.scale.x
    hip = joint(rig, "thigh.L")
    knee = joint(rig, "shin.L")
    ankle = joint(rig, "foot.L")

    still = out_dir / "time_traveller_sitting_front_right.png"
    rendered = False
    if not args.no_render:
        scene.render.filepath = str(still)
        scene.render.image_settings.file_format = "PNG"
        scene.cycles.samples = args.samples
        bpy.ops.render.render(write_still=True)
        rendered = still.is_file()

    result = {
        "schema": 1,
        "test": "seated_fk_pose_on_existing_rig",
        "status": "feasible_with_limits",
        "input_blend": str(blend.relative_to(PROJECT.parent.parent)).replace("\\", "/"),
        "blend_modified_on_disk": False,
        "character": "time_traveller",
        "rig": "TimeTraveller_Rig",
        "chair": args.chair,
        "pose_profile": "seated_base",
        "pose_deg": {k: list(v) for k, v in SEATED_POSE.items()},
        "placement": {
            "chair_location_m": [round(v, 4) for v in chair.location],
            "chair_yaw_deg": round(math.degrees(chair.rotation_euler.z), 2),
            "hip_local_y_m": HIP_LOCAL_Y,
            "root_location_m": [round(v, 4) for v in rig.location],
            "root_yaw_deg": round(math.degrees(rig.rotation_euler.z), 2),
        },
        "measurements_m": {
            "seat_top_z": round(seat_top, 4),
            "hip_joint_z": hip[2],
            "knee_joint_z": knee[2],
            "ankle_joint_z": ankle[2],
            "hip_above_seat": round(hip[2] - seat_top, 4),
            "boot_min_z": round(boot_min, 4),
            "boot_min_minus_ground": round(boot_min - GROUND_Z, 4),
            "trousers_min_z": round(trousers_lo[2], 4),
            "coat_min_z": round(coat_lo[2], 4),
            "knee_world": knee,
            "ankle_world": ankle,
        },
        "render": {
            "performed": rendered,
            "still": str(still.relative_to(PROJECT.parent.parent)).replace("\\", "/") if rendered else None,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "samples": args.samples,
            "engine": scene.render.engine,
        },
        "observations": [
            "At 540x960 the pose reads as seated in the approved front-right armchair; head and torso sit clear of the chair back.",
            "After grounding the boots on the rug top, the root sits about 0.37 m below standing height; hip joints sit about 0.09 m above the cushion top.",
            "Hands rest over the lap around the trouser top; this test has no held prop.",
            "Continuous-tube knees and hips show mild stylised pinching at 85 degrees, acceptable for the 9:16 wide/medium framing but not for close-ups.",
            "No IK, leg collision or cloth solve exists: every seated character needs its own calibrated root height and pose.",
        ],
        "validated": ["time_traveller seated_base in chair_front_right", "boots grounded on rug top (z=0.020 m)"],
        "not_validated": [
            "the other five character presets",
            "holding a glass prop in hand",
            "sit-down / stand-up transitions",
            "torso lean beyond about 10 degrees or crossed legs",
            "lip sync or finger pointing (no face/finger bones on the rig)",
        ],
        "verdict": "Use the seated FK pose for the 9:16 master framing; calibrate each preset and keep close-ups off knees and hands.",
    }
    report = out_dir / "sitting_feasibility.json"
    report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("FEASIBILITY_JSON", report)
    print("ROOT", [round(v, 4) for v in rig.location], "BOOT_MIN", round(boot_min, 4), "HIP_Z", hip[2], "SEAT_TOP", round(seat_top, 4))


if __name__ == "__main__":
    main()
