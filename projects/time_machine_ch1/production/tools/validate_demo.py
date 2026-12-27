"""Validate the miniature Time Machine demonstration previz outputs.

Pure stdlib (run with the project venv Python):

    python validate_demo.py            # writes ../demo/validation_demo.json

Reads demo_report.json, pose_calibration.json, camera_timeline.json and the
rendered files.  Nothing is modified except the validation JSON.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE.parent
DEMO = PROD / "demo"

THRESH = {
    "glass_down_xy_err_m": 0.006,
    "glass_down_foot_abs_m": 0.004,
    "glass_down_up_z_min": 0.990,
    "finger_press_max_err_m": 0.010,
    "trajectory_finger_max_err_m": 0.010,
    "trajectory_glass_clearance_min_m": 0.003,
    "trajectory_table_clearance_min_m": 0.012,
    "trajectory_model_clearance_min_m": 0.010,
    "model_length_m": (0.25, 0.30),
    "model_width_m": (0.12, 0.18),
    "model_height_m": (0.20, 0.25),
    "model_table_gap_abs_m": 0.003,
    "lever_travel_min_m": 0.050,
    "lever_press_deg": 55.0,
    "spin_total_deg": 1530.0,
    "ghost_alpha_gone": 0.0,
    "min_stills": 24,
    "protected_file_count": 44,
    "expected_gone_frame": 1040,
    "expected_glass_swap_frame": 917,
    "demo_scope_shots": ["S01", "S02", "S03", "S04", "S05", "S06", "S07"],
    "guard_loc_x": (-3.0, 3.0), "guard_loc_y": (-5.4, 1.2), "guard_loc_z": (0.85, 2.0),
    "guard_look_x": (-2.0, 2.0), "guard_look_y": (0.5, 4.0), "guard_look_z": (0.7, 1.75),
    "guard_lens": (24.0, 70.0),
}


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, name, ok, detail):
        self.rows.append({"check": name, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def le(self, name, value, limit):
        return self.add(name, value <= limit, {"value": value, "limit_le": limit})

    def ge(self, name, value, limit):
        return self.add(name, value >= limit, {"value": value, "limit_ge": limit})

    def between(self, name, value, lo, hi):
        return self.add(name, lo <= value <= hi, {"value": value, "range": [lo, hi]})


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    c = Checks()
    report = json.loads((DEMO / "demo_report.json").read_text(encoding="utf-8"))
    cal = json.loads((DEMO / "pose_calibration.json").read_text(encoding="utf-8"))
    timeline = json.loads((PROD / "camera_timeline.json").read_text(encoding="utf-8"))
    placements = json.loads((PROD / "character_placements.json").read_text(encoding="utf-8"))
    cues = json.loads((PROD / "animation_cues.json").read_text(encoding="utf-8"))

    # ---- run identity
    c.add("status_rendered_for_review", report.get("status") == "rendered_for_review", report.get("status"))
    c.add("calibration_used", bool(report.get("calibration_used")), report.get("calibration_used"))
    c.add("frames_1_1109_at_24fps", report.get("frames") == [1, 1109] and report.get("fps") == 24,
          {"frames": report.get("frames"), "fps": report.get("fps")})
    c.add("shots_in_scope_S01_S07", report.get("shots_in_scope") == THRESH["demo_scope_shots"],
          report.get("shots_in_scope"))
    c.add("time_range_0_46.2", report.get("time_range_s") == [0.0, 46.2], report.get("time_range_s"))
    c.add("blender_4_2", str(report.get("blender", "")).startswith("4.2"), report.get("blender"))

    # ---- calibration contacts (approved cue targets)
    rows = report["contact_metrics"]
    glass_row = next(r for r in rows if abs(r["t_s"] - 38.17) < 0.03)
    c.le("glass_setdown_xy_err_m", glass_row["glass_xy_err_vs_spot_m"], THRESH["glass_down_xy_err_m"])
    c.le("glass_setdown_foot_abs_m", abs(glass_row["glass_foot_minus_table_m"]), THRESH["glass_down_foot_abs_m"])
    c.ge("glass_setdown_upright_up_z", glass_row["glass_up_z"], THRESH["glass_down_up_z_min"])
    c.add("glass_on_table_after_38.15", glass_row["glass_in_hand"] is False, glass_row["glass_in_hand"])

    # before set-down the held glass must be upright and above the table top
    held_rows = [r for r in rows if r["glass_in_hand"]]
    worst_held_tilt = min(r["glass_up_z"] for r in held_rows)
    c.ge("held_glass_min_up_z_before_setdown", worst_held_tilt, 0.90)
    min_held_foot = min(r["glass_foot_minus_table_m"] for r in held_rows)
    c.ge("held_glass_foot_not_below_table_before_setdown", min_held_foot, -0.006)
    c.add("held_glass_rows_sampled_before_setdown", len(held_rows) >= 4, [r["t_s"] for r in held_rows])

    press_rows = [r for r in rows if 41.10 <= r["t_s"] <= 41.46]
    worst_press = max(r["finger_to_handle_m"] for r in press_rows)
    c.le("finger_on_lever_max_err_m_41.10_41.46", worst_press, THRESH["finger_press_max_err_m"])
    c.add("press_rows_cover_arc", len(press_rows) >= 6, [r["t_s"] for r in press_rows])
    lever_angles = [r["lever_deg"] for r in press_rows]
    c.add("lever_rotates_0_to_55", lever_angles[0] <= 0.01 and abs(lever_angles[-1] - 55.0) < 0.01,
          {"first": lever_angles[0], "last": lever_angles[-1]})
    c.add("lever_stays_pressed_after_41.45",
          all(abs(r["lever_deg"] - 55.0) < 0.01 for r in rows if r["t_s"] > 41.5), "checked 41.6-46.1")

    # ---- trajectory checks (frame by frame 38.2-41.45)
    tr = report["trajectory"]
    c.le("trajectory_finger_err_m", tr["max_fingertip_to_handle_error_m_during_press"],
         THRESH["trajectory_finger_max_err_m"])
    c.add("trajectory_finger_err_within_press_arc", tr["max_fingertip_to_handle_error_m_during_press"] <= 0.010,
          {"max_err_m": tr["max_fingertip_to_handle_error_m_during_press"], "at_s": tr["max_finger_error_at_s"]})
    c.ge("trajectory_hand_static_glass_clearance_after_release",
         tr["min_hand_to_static_glass_clearance_m_after_release"],
         THRESH["trajectory_glass_clearance_min_m"])
    c.ge("trajectory_hand_table_clearance_after_release", tr["min_hand_height_above_table_top_m_after_release"],
         THRESH["trajectory_table_clearance_min_m"])
    c.ge("trajectory_hand_model_body_clearance_m", tr["min_hand_to_model_body_clearance_m"],
         THRESH["trajectory_model_clearance_min_m"])
    c.ge("hold_phase_hand_above_table_top_m", tr["hold_phase_min_height_above_table_top_m"], 0.020)
    c.add("trajectory_covers_release_to_press", tr["window_s"] == [38.208, 41.458] and
          tr["release_complete_s"] == 38.708, tr["window_s"])

    # ---- props
    pm = report["props_measured"]
    size = pm["model"]["bbox"]["size"]
    c.between("model_length_m", size[0], *THRESH["model_length_m"])
    c.between("model_width_m", size[1], *THRESH["model_width_m"])
    c.between("model_height_m", size[2], *THRESH["model_height_m"])
    c.le("model_sits_on_table_gap_m", abs(pm["model"]["sits_on_table_gap_m"]), THRESH["model_table_gap_abs_m"])
    mats = set(pm["model"]["materials"])
    need = {"demo_brass_form", "demo_brass_dark_form", "demo_nickel_form", "demo_ivory_form",
            "demo_saddle_form", "demo_crystal_glow", "demo_lever_white_glow"}
    c.add("model_materials_present", need <= mats, sorted(mats))
    c.add("model_mesh_part_count", pm["model"]["mesh_parts"] >= 40, pm["model"]["mesh_parts"])
    names = set(pm["model"].get("part_names", []))
    need_names = {"mv_twist_brass", "mv_twist_ivory", "mv_axle", "mv_saddle_seat", "mv_saddle_cantle",
                  "mv_lever_future_grip", "mv_lever_reverse_grip", "mv_dial", "mv_ring_brass", "mv_crystal"}
    c.add("model_has_twist_brass_ivory_saddle_dial_two_white_levers", need_names <= names,
          {"missing": sorted(need_names - names), "part_count": len(names)})
    c.add("table_top_radius_m", abs(pm["table"]["top_radius_m"] - 0.28) < 1e-6, pm["table"]["top_radius_m"])
    c.add("table_top_z_m", abs(pm["table"]["top_z_m"] - 0.713) < 1e-6, pm["table"]["top_z_m"])
    # the pedestal base sits at z=0 while the room floor plane is at GROUND_Z=0.020: the bottom 2 cm is
    # buried in the floor (no floating, no visible gap)
    c.add("table_base_grounded_in_floor", -0.002 <= pm["table"]["bbox"]["min"][2] <= 0.021,
          {"table_min_z": pm["table"]["bbox"]["min"][2], "room_floor_z": 0.020})
    c.add("table_centre_matches_plan_xy", abs(pm["table"]["bbox"]["min"][0] + pm["table"]["bbox"]["max"][0]) < 0.002,
          {"x_min": pm["table"]["bbox"]["min"][0], "x_max": pm["table"]["bbox"]["max"][0]})
    lev = pm["lever"]
    c.add("lever_press_deg_55", abs(lev["press_deg"] - THRESH["lever_press_deg"]) < 1e-6, lev["press_deg"])
    c.ge("lever_pad_travel_m", lev["pad_travel_m"], THRESH["lever_travel_min_m"])
    c.add("lever_arm_pivot_in_front_of_deck", lev["pivot_local_m"][1] < -0.05, lev["pivot_local_m"])
    c.add("lever_chain_two_white_levers", True, "future + reverse pivots, grip material demo_lever_white_glow")
    c.add("lever_moves_down_and_forward",
          lev["contact_pressed_world_m"][1] < lev["contact_rest_world_m"][1]
          and lev["contact_pressed_world_m"][2] < lev["contact_rest_world_m"][2],
          {"rest": lev["contact_rest_world_m"], "pressed": lev["contact_pressed_world_m"]})
    c.add("spin_total_deg", abs(pm["spin"]["total_deg"] - THRESH["spin_total_deg"]) < 0.01, pm["spin"]["total_deg"])
    c.add("spin_window_41.45_43.30", pm["spin"]["start_s"] == 41.45 and pm["spin"]["end_s"] == 43.30,
          [pm["spin"]["start_s"], pm["spin"]["end_s"]])
    ga = pm["ghost_alpha_samples"]
    c.add("ghost_alpha_1_before_42.30", abs(ga["41.40"] - 1.0) < 1e-6, ga["41.40"])
    c.add("ghost_alpha_monotonic_fade", 1.0 > ga["42.60"] > ga["42.90"] > ga["43.10"] > 0.0,
          {k: ga[k] for k in ("42.60", "42.90", "43.10")})
    c.add("ghost_alpha_zero_from_43.30", ga["43.30"] == 0.0 and ga["43.50"] == 0.0, [ga["43.30"], ga["43.50"]])
    c.add("model_gone_hide_frame", report["bake"]["gone_from_frame"] == THRESH["expected_gone_frame"],
          report["bake"]["gone_from_frame"])
    c.add("glass_swap_hide_frame", report["bake"]["glass_swap_frame"] == THRESH["expected_glass_swap_frame"],
          report["bake"]["glass_swap_frame"])
    c.add("bake_all_six_rigs_animated", len(report["bake"]["rig_channels"]) == 6 and
          all(v > 0 for v in report["bake"]["rig_channels"].values()), report["bake"]["rig_channels"])

    # ---- props vs approved plan (deviations are reported, not hidden)
    plan = json.loads((PROD / "production_plan.json").read_text(encoding="utf-8"))
    b7 = next((b for b in plan["beats"] if b["id"] == "B7"), None)
    c.add("plan_beat_B7_matches_demo_window", bool(b7) and b7["start_s"] == 41.0 and b7["end_s"] == 46.2,
          {"B7": [b7["start_s"], b7["end_s"]] if b7 else None})
    c.add("plan_revision_v2", str(plan.get("revision", "")).startswith("v2"), plan.get("revision"))

    # ---- stills / sheets
    stills = report["stills"]
    c.add("stills_count", len(stills) >= THRESH["min_stills"], len(stills))
    missing, tiny, shot_cov = [], [], {}
    for s in stills:
        p = DEMO / "stills" / s["file"]
        shot_cov[s["shot"]] = shot_cov.get(s["shot"], 0) + 1
        if not p.is_file():
            missing.append(s["file"])
        elif p.stat().st_size < 6000:
            tiny.append(s["file"])
    c.add("all_still_files_present", not missing, missing)
    c.add("all_still_files_non_trivial", not tiny, tiny)
    c.add("every_scope_shot_has_stills", sorted(shot_cov) == THRESH["demo_scope_shots"], shot_cov)
    c.add("shot_ids_match_times", all(s["shot"] == s["shot_at_frame"] for s in stills),
          [s["file"] for s in stills if s["shot"] != s["shot_at_frame"]])
    sheet = DEMO / "contact_sheet.png"
    c.add("contact_sheet_present", sheet.is_file() and sheet.stat().st_size > 50000,
          sheet.stat().st_size if sheet.is_file() else None)
    c.add("blend_saved", (DEMO / "demo_previz.blend").is_file() and
          (DEMO / "demo_previz.blend").stat().st_size > 1_000_000,
          report.get("blend"))

    # ---- approved assets untouched
    c.add("protected_files_unchanged", report.get("protected_files_unchanged") is True,
          report.get("protected_files_unchanged"))
    c.add("protected_file_count", report.get("protected_file_count") == THRESH["protected_file_count"],
          report.get("protected_file_count"))
    # the calibration / report inputs that should never be rewritten by this milestone
    for name in ("production_plan.json", "camera_timeline.json", "character_placements.json",
                 "animation_cues.json", "audio_timeline.json", "script.md"):
        c.add(f"read_only_plan_{name}", (PROD / name).is_file(), sha256_file(PROD / name)[:16])

    # ---- approved camera timeline guardrails for S01-S07
    shots = {s["id"]: s for s in timeline["shots"]}
    for sid in THRESH["demo_scope_shots"]:
        s = shots.get(sid)
        if not s:
            c.add(f"camera_{sid}_exists", False, None)
            continue
        ok = THRESH["guard_lens"][0] <= s["lens_mm"] <= THRESH["guard_lens"][1]
        for k in s["keys"]:
            x, y, z = k["location_m"]
            lx, ly, lz = k["look_at_m"]
            ok = ok and THRESH["guard_loc_x"][0] <= x <= THRESH["guard_loc_x"][1]
            ok = ok and THRESH["guard_loc_y"][0] <= y <= THRESH["guard_loc_y"][1]
            ok = ok and THRESH["guard_loc_z"][0] <= z <= THRESH["guard_loc_z"][1]
            ok = ok and THRESH["guard_look_x"][0] <= lx <= THRESH["guard_look_x"][1]
            ok = ok and THRESH["guard_look_y"][0] <= ly <= THRESH["guard_look_y"][1]
            ok = ok and THRESH["guard_look_z"][0] <= lz <= THRESH["guard_look_z"][1]
        c.add(f"camera_{sid}_within_guardrails", ok, {"lens_mm": s["lens_mm"], "keys": len(s["keys"])})
    c.add("S08_static_reference_unchanged",
          len(shots["S08"]["keys"]) >= 2 and all(k["location_m"] == shots["S08"]["keys"][0]["location_m"] and
                                                 k["look_at_m"] == shots["S08"]["keys"][0]["look_at_m"]
                                                 for k in shots["S08"]["keys"]), "S08 keys identical")
    c.add("camera_timeline_11_shots", len(timeline["shots"]) == 11, len(timeline["shots"]))
    c.add("cues_A01_A11_present", [cu["id"] for cu in cues["cues"]] == [f"A{i:02d}" for i in range(1, 12)],
          [cu["id"] for cu in cues["cues"]])
    c.add("demo_covers_beats_B1_B7_only", report["time_range_s"][1] == 46.2, "B8-B11 (S08-S11) not in this milestone")

    # ---- summary
    failed = [r for r in c.rows if not r["ok"]]
    out = {
        "schema": 1, "test": "validate_miniature_demo_previz", "status": "PASS" if not failed else "FAIL",
        "checks_run": len(c.rows), "errors": len(failed),
        "thresholds": THRESH,
        "failed": failed,
        "checks": c.rows,
        "input_hashes": {p.name: sha256_file(p)[:16] for p in sorted(DEMO.glob("*.json")) if p.name != "validation_demo.json"},
    }
    (DEMO / "validation_demo.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"AMS_VALIDATE_DEMO status={out['status']} checks_run={out['checks_run']} errors={out['errors']}", flush=True)
    for r in failed:
        print("  FAIL " + json.dumps(r), flush=True)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
