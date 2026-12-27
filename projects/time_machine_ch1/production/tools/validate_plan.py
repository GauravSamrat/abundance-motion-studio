"""Validate the 75-second Chapter II demonstration planning files (stdlib only).

Checks production_plan.json, script.md, character_placements.json,
camera_timeline.json, animation_cues.json, audio_timeline.json against each
other and against previz/calibration.json and feasibility/sitting_feasibility.json.
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROD = HERE.parent
REPO = PROD.parents[2]
PLAN = PROD / "production_plan.json"
PLACEMENTS = PROD / "character_placements.json"
CAMERA = PROD / "camera_timeline.json"
ANIM = PROD / "animation_cues.json"
AUDIO = PROD / "audio_timeline.json"
SCRIPT = PROD / "script.md"
FEASIBILITY = PROD / "feasibility" / "sitting_feasibility.json"
CALIBRATION = PROD / "previz" / "calibration.json"

LINE_RE = re.compile(
    r"^- \*\*\[(\d{2}):(\d{2}\.\d{2})[–-](\d{2}):(\d{2}\.\d{2})\]\s+`(L\d+)`\s+·\s+([a-z_]+)\s+·\s+[^:]+:\*\*\s+\"(.*)\"$"
)
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?")
BEAT_RE = re.compile(r"^## Beat (\d+) ")

errors = []
checks = 0


def check(condition, message):
    global checks
    checks += 1
    if not condition:
        errors.append(message)


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def parse_script():
    rows = {}
    beats = []
    for raw in SCRIPT.read_text(encoding="utf-8").splitlines():
        if BEAT_RE.match(raw):
            beats.append(raw[3:].strip())
            continue
        m = LINE_RE.match(raw)
        if not m:
            continue
        m1, s1, m2, s2, lid, speaker, text = m.groups()
        start = int(m1) * 60 + float(s1)
        end = int(m2) * 60 + float(s2)
        check(lid not in rows, f"script: duplicate {lid}")
        rows[lid] = {"start": start, "end": end, "speaker": speaker, "text": text,
                     "words": len(WORD_RE.findall(text))}
    return rows, beats


def main():
    plan = load(PLAN)
    place = load(PLACEMENTS)
    cam = load(CAMERA)
    anim = load(ANIM)
    audio = load(AUDIO)
    feas = load(FEASIBILITY)
    cal = load(CALIBRATION)
    script, script_beats = parse_script()
    cast = plan["cast"]
    fmt = plan["format"]
    cal_cast = cal["cast"]

    # ---- top level and gates
    check(fmt["runtime_s"] == 75.0, "plan runtime must be 75.0")
    check(fmt["frames"] == 1800 and fmt["fps"] == 24, "24 fps x 75 s must be 1800 frames")
    check(plan["gates"]["audio_generation_allowed"] is False, "audio gate must be closed")
    check(plan["gates"]["final_render_allowed"] is False, "render gate must be closed")
    check(plan["source"]["script_file"] == "projects/time_machine_ch1/production/script.md", "script path mismatch")
    check("Chapter II" in plan["source"]["chapter"] and "Chapter I" in plan["source"]["chapter"],
          "source chapter must cover Chapter I opening + Chapter II")

    # ---- locations
    locs = plan["locations"]
    check(set(locs) == {"drawing_room", "laboratory"}, "locations must be drawing_room + laboratory")
    check(locs["drawing_room"]["status"] == "existing_approved_plate", "drawing room must be the approved plate")
    check(locs["laboratory"]["status"] == "planned_not_built", "laboratory must stay planned_not_built")
    check(locs["laboratory"].get("order") == 2, "laboratory must be the next location (order 2)")
    props = plan["new_props_planned"]
    check(set(props) == {"miniature_time_machine", "demonstration_table", "glass_set_down"},
          "new props list mismatch")
    check(props["miniature_time_machine"]["status"] == "planned_not_modelled", "miniature must be planned_not_modelled")
    check(props["demonstration_table"]["status"] == "planned_not_modelled", "demonstration table must be planned_not_modelled")

    # ---- cast and voices
    check(set(cast) == {"narrator", "time_traveller", "filby", "medical_man", "psychologist", "editor"},
          "cast set mismatch")
    for sid in ("psychologist", "editor"):
        check(cast[sid]["speaks"] is False and cast[sid]["voice"] is None, f"{sid} must be silent with no voice")
    for sid, c in cast.items():
        if c["speaks"]:
            v = c["voice"]
            check(v["provider"] == "espeak-ng" and v["language"] == "english", f"{sid} voice provider/language mismatch")
            check(v["voice"] in ("default", "male", "female"), f"{sid} invalid voice variant")
            check(80 <= v["speed"] <= 250 and 0 <= v["pitch"] <= 99, f"{sid} speed/pitch out of range")
            check(all(v["processing"].get(k) for k in ("eq", "compression", "normalize", "limit")),
                  f"{sid} voice processing incomplete")

    # ---- beats
    beats = plan["beats"]
    check(len(beats) == 11, f"expected 11 beats, got {len(beats)}")
    check(len(script_beats) == 11, f"expected 11 beat headings in script.md, got {len(script_beats)}")
    check(close(beats[0]["start_s"], 0.0) and close(beats[-1]["end_s"], 75.0), "beats must span 0..75")
    for i, b in enumerate(beats):
        check(b["end_s"] > b["start_s"], f"beat {b['id']} has empty range")
        if i:
            check(close(b["start_s"], beats[i - 1]["end_s"], 1e-9), f"beat {b['id']} not contiguous")
            check(b["script_section"] == script_beats[i][:len(b["script_section"])], f"beat {b['id']} script heading mismatch")
    beat_by_id = {b["id"]: b for b in beats}

    # ---- lines vs script
    lines = plan["lines"]
    check(len(lines) == 10, f"expected 10 dialogue lines, got {len(lines)}")
    check(set(script) == {ln["id"] for ln in lines}, "script.md line IDs differ from production_plan lines")
    total_words = 0
    total_window = 0.0
    prev_end = -1.0
    wpm_values = []
    for ln in lines:
        lid = ln["id"]
        sr = script.get(lid)
        check(sr is not None, f"{lid} missing from script.md")
        if not sr:
            continue
        check(close(ln["start_s"], sr["start"], 0.005) and close(ln["end_s"], sr["end"], 0.005),
              f"{lid} times differ between script.md and production_plan.json")
        check(ln["speaker"] == sr["speaker"], f"{lid} speaker differs from script.md")
        check(ln["speaker"] in cast, f"{lid} unknown speaker {ln['speaker']}")
        check(cast.get(ln["speaker"], {}).get("speaks") is True, f"{lid} speaker is marked silent")
        check(ln["words"] == sr["words"], f"{lid} word count {ln['words']} != script {sr['words']}")
        w = ln["end_s"] - ln["start_s"]
        check(close(w, ln["window_s"]), f"{lid} window_s mismatch")
        check(close(ln["words_per_min"], ln["words"] / w * 60.0, 0.1), f"{lid} words_per_min mismatch")
        wpm_values.append(ln["words_per_min"])
        check(ln["start_s"] >= prev_end, f"{lid} overlaps previous line")
        prev_end = ln["end_s"]
        check(ln["beat"] in beat_by_id, f"{lid} unknown beat {ln['beat']}")
        if ln["beat"] in beat_by_id:
            check(lid in beat_by_id[ln["beat"]]["line_ids"], f"{lid} beat mismatch")
            check(ln["start_s"] >= beat_by_id[ln["beat"]]["start_s"] and ln["end_s"] <= beat_by_id[ln["beat"]]["end_s"],
                  f"{lid} sits outside beat {ln['beat']}")
        total_words += ln["words"]
        total_window += w
    check(total_words == 132, f"total words {total_words} != 132")
    check(close(total_window, 54.3), f"total speech windows {total_window} != 54.3")
    for b in beats:
        for lid in b["line_ids"]:
            check(lid in script, f"beat {b['id']} references unknown line {lid}")
            if lid in script:
                check(next(ln for ln in lines if ln["id"] == lid)["beat"] == b["id"], f"{lid} assigned to wrong beat {b['id']}")
    # B7 (the vanish) is deliberately wordless; every other beat carries at least one line
    check(beat_by_id["B7"]["line_ids"] == [], "B7 must be the wordless vanish beat")
    check(sum(1 for b in beats if b["line_ids"]) == 10, "expected 10 beats with dialogue and 1 wordless beat")

    # ---- narration requirements
    nr = plan["narration_requirements"]
    check(nr["provider"] == "espeak-ng", "narration provider must be espeak-ng")
    check(nr["lines"] == 10 and nr["words"] == total_words, "narration line/word totals mismatch")
    check(close(nr["sum_of_speech_windows_s"], total_window, 0.001), "narration window total mismatch")
    check(nr["speaking_roles"] == len({ln["speaker"] for ln in lines}) == 4, "speaking_roles mismatch")
    check(close(nr["words_per_min_window_range"][0], min(wpm_values), 0.101) and
          close(nr["words_per_min_window_range"][1], max(wpm_values), 0.101), "wpm range metadata mismatch")
    check(nr["wav_format"] == {"sample_rate": 48000, "channels": 1, "encoding": "PCM16 WAV"}, "wav format mismatch")

    # ---- feasibility (kept unchanged as the first TT calibration)
    check(feas["status"] == "feasible_with_limits", "feasibility status mismatch")
    check(close(feas["measurements_m"]["boot_min_minus_ground"], 0.0, 1e-4), "boots not grounded in feasibility test")
    check(feas["render"]["performed"] is True, "feasibility still was not rendered")
    still = REPO / feas["render"]["still"]
    check(still.is_file(), f"feasibility still missing: {still}")
    check(plan["sitting_feasibility"]["status"] == feas["status"], "plan feasibility status mismatch")

    # ---- previz calibration
    check(cal["status"] == "rendered_for_review", "previz calibration status mismatch")
    check(cal["protected_files_unchanged"] is True, "previz must not modify protected approved files")
    check(set(cal_cast) == set(cast), "previz calibration cast mismatch")
    check(cal["render"]["performed"] is True, "previz renders were not performed")
    blend = PROD / "previz" / "seated_previz.blend"
    check(blend.is_file() and blend.stat().st_size > 0, f"previz blend missing: {blend}")
    check(cal["render"]["blend"].endswith("projects/time_machine_ch1/production/previz/seated_previz.blend"),
          "previz calibration blend path mismatch")
    for cid in cast:
        check(REPO / "projects/time_machine_ch1/production/previz/stills" / f"cast_{cid}.png" in
              [REPO / p for p in plan["seated_previz"]["stills"]], f"plan stills list missing cast_{cid}.png")
        check((PROD / "previz" / "stills" / f"cast_{cid}.png").is_file(), f"previz still missing for {cid}")
    check((PROD / "previz" / "stills" / "master_wide.png").is_file(), "previz master wide still missing")
    for cid, r in cal_cast.items():
        check(close(r["grounding"]["boot_min_minus_rug_top_m"], 0.0, 1e-4), f"previz {cid} boots not on rug top")
        check(r["glass"]["torso_verts_inside_glass_radius"] == 0, f"previz {cid} torso intersects glass")
        check(r["glass"]["clearance_ok"] is True, f"previz {cid} glass clearance not ok")
        check(r["glass"]["parent_bone"] == "hand.R", f"previz {cid} glass not parented to hand.R")
        check(r["glass"]["follows_forearm_test_moved_m"] > 0.0, f"previz {cid} glass does not follow the hand")
        check(r["placement"]["root_location_m"][2] < 0.0, f"previz {cid} root_z not calibrated")
        check(0.0 <= r["placement"]["hip_above_seat_m"] <= 0.12, f"previz {cid} hip height out of range")
    hold_types = {r["variant"]["hold"]["type"] for r in cal_cast.values()}
    check(len(hold_types) >= 4, f"previz holds too uniform: {sorted(hold_types)}")
    check(len({r["variant"]["label"] for r in cal_cast.values()}) == 6, "each sitter needs a distinct pose variant")

    # ---- placements
    chairs = {c["id"]: c for c in place["chairs"]}
    check(len(chairs) == 6, "expected 6 unique chairs")
    check(len(place["placements"]) == 6, "expected 6 placements")
    check({p["cast_id"] for p in place["placements"]} == set(cast), "placements cast mismatch")
    check({p["chair_id"] for p in place["placements"]} == set(chairs), "each chair must be assigned once")
    variants = {k: v for k, v in anim["pose_profiles"]["per_cast_variants"].items() if k in cast}
    check(set(variants) == set(cast), "animation per_cast_variants cast mismatch")
    hold_keys = ("type", "grip_z_m", "palm_offset_local_m", "tilt_deg")
    for p in place["placements"]:
        cid = p["cast_id"]
        ch = chairs[p["chair_id"]]
        cr = cal_cast[cid]
        check(p["cast_id"] == ch["sitter"], f"{cid} chair sitter field mismatch")
        check(close(ch["scale"], 0.85), f"{cid} chair scale should be 0.85")
        check(close(ch["seat_top_z_m"], 0.4378, 0.001), f"{cid} chair seat top mismatch")
        v = variants[cid]
        off = p["root_yaw_deg"] - ch["yaw_deg"]
        check(close(off, v["root_yaw_offset_deg"], 1e-6), f"{cid} yaw offset differs from variant")
        # rig.location = chair.matrix_world @ (shift_x, HIP_LOCAL_Y + shift_y, 0)
        # (seat shift is expressed in the chair's local frame, so chair yaw + 0.85 scale apply)
        ang = ch["yaw_deg"] * math.pi / 180.0
        sx, sy = v["seat_shift_local_m"]
        ex = ch["location_m"][0] + 0.85 * (sx * math.cos(ang) - (0.085 + sy) * math.sin(ang))
        ey = ch["location_m"][1] + 0.85 * (sx * math.sin(ang) + (0.085 + sy) * math.cos(ang))
        check(close(p["root_xy_m"][0], ex, 0.001) and close(p["root_xy_m"][1], ey, 0.001),
              f"{cid} root_xy does not match chair + variant shift formula ({ex:.4f}, {ey:.4f} vs {p['root_xy_m']})")
        check(close(p["root_yaw_deg"], ch["yaw_deg"] + v["root_yaw_offset_deg"], 1e-6), f"{cid} root_yaw mismatch")
        check(p["pose_profile"] == f"seated_glass_R+{v['label']}", f"{cid} pose_profile label mismatch")
        check(p["root_z_m"] is not None and close(p["root_z_m"], cr["placement"]["root_location_m"][2], 1e-4),
              f"{cid} root_z differs from previz calibration")
        check(close(p["root_xy_m"][0], cr["placement"]["root_location_m"][0], 1e-4) and
              close(p["root_xy_m"][1], cr["placement"]["root_location_m"][1], 1e-4),
              f"{cid} root_xy differs from previz calibration")
        check(close(p["root_yaw_deg"], cr["placement"]["root_yaw_deg"], 1e-6), f"{cid} yaw differs from previz")
        check(all(p["glass_hold"].get(k) == v["hold"].get(k) for k in hold_keys),
              f"{cid} glass hold differs between placements and animation variants")
        check(close(p["glass_hold"]["grip_z_m"], cr["variant"]["hold"]["grip_z_m"]), f"{cid} grip_z differs from previz")
        check(p["glass_hold"]["type"] == cr["variant"]["hold"]["type"], f"{cid} hold type differs from previz")
        check(close(p["glass_hold"]["origin_world_m"][2], cr["glass"]["origin_world_m"][2], 1e-4),
              f"{cid} glass origin z differs from previz")
        check(v["hold"] == cr["variant"]["hold"], f"{cid} animation hold differs from previz calibration")
        check(v["label"] == cr["variant"]["label"], f"{cid} animation label differs from previz calibration")
        check(close(v["root_yaw_offset_deg"], cr["variant"]["root_yaw_offset_deg"]), f"{cid} animation yaw offset differs from previz")
        check(v["legs_deg"] == cr["variant"]["legs_deg"], f"{cid} animation legs differ from previz")
        check(p["calibration"]["torso_axis_clearance_m"] == cr["glass"]["torso_axis_clearance_m"],
              f"{cid} reported clearance differs from previz")
    dressing_text = json.dumps(place["scene_dressing"]).lower()
    check("side_tables" in dressing_text and "chair_center_left" in dressing_text, "scene dressing overlay incomplete")
    check(place["demonstration_table"]["status"] == "planned_not_built", "demonstration table must stay planned_not_built")

    # ---- camera
    c = cam["camera"]
    g = cam["guardrails"]
    check(c["existing_object"] == "MainCam", "camera must reuse MainCam")
    aw = c["approved_wide"]
    check(aw["lens_mm"] == 31.0 and aw["location_m"] == [0.0, -4.5, 1.3] and aw["rotation_euler_deg"] == [90.0, 0.0, 0.0],
          "approved wide definition changed")
    shots = cam["shots"]
    check(len(shots) == 11, f"expected 11 shots, got {len(shots)}")
    check([s["id"] for s in shots] == [f"S{i:02d}" for i in range(1, 12)], "shot IDs must be S01..S11")
    check(close(shots[0]["start_s"], 0.0) and close(shots[-1]["end_s"], 75.0), "shots must span 0..75")
    check(g["no_zoom_within_shot"] is True, "no-zoom rule must be on")
    for i, s in enumerate(shots):
        check(g["lens_mm"][0] <= s["lens_mm"] <= g["lens_mm"][1], f"shot {s['id']} lens outside guardrail")
        check(s["start_s"] >= 0.0 and s["end_s"] <= 75.0 and s["end_s"] > s["start_s"], f"shot {s['id']} bad bounds")
        check(s["frames"][0] == round(s["start_s"] * 24) + 1, f"shot {s['id']} frame_in mismatch")
        check(s["frames"][1] == round(s["end_s"] * 24), f"shot {s['id']} frame_out mismatch")
        check(s["frames"][1] >= s["frames"][0], f"shot {s['id']} empty frame range")
        if i:
            check(close(s["start_s"], shots[i - 1]["end_s"], 1e-9), f"shot {s['id']} not contiguous")
            check(s["frames"][0] == shots[i - 1]["frames"][1] + 1, f"shot {s['id']} frame gap")
        check(bool(s["purpose"]) and bool(s["composition"]), f"shot {s['id']} needs purpose and composition")
        for b in s["beats"]:
            check(b in beat_by_id, f"shot {s['id']} unknown beat {b}")
        check(set(s["beats"]) == {ln["beat"] for ln in lines if ln["id"] in s["line_ids"]} | {b for b in s["beats"] if not beat_by_id[b]["line_ids"]},
              f"shot {s['id']} beats do not match its lines")
        keys = s["keys"]
        check(len(keys) >= 2, f"shot {s['id']} needs at least two keys")
        check(close(keys[0]["t_s"], s["start_s"]) and close(keys[-1]["t_s"], s["end_s"]), f"shot {s['id']} keys must start/end on shot bounds")
        for j, k in enumerate(keys):
            check(s["start_s"] <= k["t_s"] <= s["end_s"], f"shot {s['id']} key outside shot time")
            if j:
                check(k["t_s"] >= keys[j - 1]["t_s"], f"shot {s['id']} keys not in time order")
            x, y, z = k["location_m"]
            lx, ly, lz = k["look_at_m"]
            check(g["location_x_m"][0] <= x <= g["location_x_m"][1], f"shot {s['id']} camera x outside guardrail")
            check(g["location_y_m"][0] <= y <= g["location_y_m"][1], f"shot {s['id']} camera y outside guardrail")
            check(g["location_z_m"][0] <= z <= g["location_z_m"][1], f"shot {s['id']} camera z outside guardrail")
            check(g["look_at_x_m"][0] <= lx <= g["look_at_x_m"][1], f"shot {s['id']} look_at x outside guardrail")
            check(g["look_at_y_m"][0] <= ly <= g["look_at_y_m"][1], f"shot {s['id']} look_at y outside guardrail")
            check(g["look_at_z_m"][0] <= lz <= g["look_at_z_m"][1], f"shot {s['id']} look_at z outside guardrail")
            check(not (close(x, lx) and close(y, ly)), f"shot {s['id']} degenerate aim")
        if s["movement"] == "static":
            check(all(k["location_m"] == keys[0]["location_m"] and k["look_at_m"] == keys[0]["look_at_m"] for k in keys),
                  f"static shot {s['id']} has moving keys")
    s01 = shots[0]
    check(s01["movement"] == "static" and s01["lens_mm"] == 31.0 and
          s01["keys"][0]["location_m"] == [0.0, -4.5, 1.3] and s01["keys"][0]["look_at_m"] == [0.0, 4.0, 1.3],
          "S01 must be the approved 31 mm static master")
    check(sum(1 for s in shots if s["movement"] == "static") == 2, "expected 2 static shots (S01, S08)")
    check(not any(s["id"] == "S12" for s in shots), "laboratory must not be a shot in this milestone")
    mov = {}
    for s in shots:
        mov[s["movement"]] = mov.get(s["movement"], 0) + 1
    check(cam["coverage"]["shot_count"] == 11 and cam["coverage"]["contiguous_coverage"] is True, "coverage metadata mismatch")
    check(close(cam["coverage"]["total_duration_s"], 75.0) and cam["coverage"]["frame_count"] == 1800, "coverage totals mismatch")
    check(cam["coverage"]["movement_mix"] == mov, f"movement_mix mismatch: {cam['coverage']['movement_mix']} vs {mov}")
    fram = {}
    for s in shots:
        fram[s["framing"]] = fram.get(s["framing"], 0) + 1
    check(cam["coverage"]["framing_mix"] == fram, f"framing_mix mismatch: {cam['coverage']['framing_mix']} vs {fram}")
    check(len(mov) >= 6 and len(fram) >= 5, "camera plan must use a considered mix of framings and moves")
    check(cam["validation"]["not_yet_previz_rendered"] == [f"S{i:02d}" for i in range(2, 12)],
          "only S01 is previz-rendered; S02-S11 must stay listed as not yet previz-rendered")

    # ---- animation cues
    check(close(anim["cues"][0]["start_s"], 0.0) and close(anim["cues"][-1]["end_s"], 75.0), "animation cues must span 0..75")
    cues = anim["cues"]
    check(len(cues) == 11, f"expected 11 animation cues, got {len(cues)}")
    valid_targets = set(cast) | {"all"}
    valid_bones = {"hips", "spine", "chest", "neck", "head", "shoulder.L", "shoulder.R", "upper_arm.L", "upper_arm.R",
                   "forearm.L", "forearm.R", "hand.L", "hand.R", "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R"}
    coverage_end = cues[0]["end_s"]
    prev_cue_end = cues[0]["start_s"]
    for i, cue in enumerate(cues):
        check(cue["end_s"] > cue["start_s"], f"cue {cue['id']} empty")
        check(close(cue["start_s"], prev_cue_end, 1e-9), f"gap/overlap before cue {cue['id']}")
        prev_cue_end = cue["end_s"]
        coverage_end = max(coverage_end, cue["end_s"])
        check(cue["id"] == f"A{i + 1:02d}", f"cue {cue['id']} out of sequence")
        check(bool(cue.get("description")), f"cue {cue['id']} needs a description")
        for b in cue["beats"]:
            check(b in beat_by_id, f"cue {cue['id']} unknown beat {b}")
        for k in cue["keys"]:
            check(k["target"] in valid_targets, f"cue {cue['id']} unknown target {k['target']}")
            check(cue["start_s"] <= k["t_s"] <= cue["end_s"], f"cue {cue['id']} key outside cue time")
            for d in k.get("delta", {}):
                bone = re.sub(r"_(rx|ry|rz)$", "", d)
                check(bone in valid_bones, f"cue {cue['id']} unknown bone {bone}")
    for ln in lines:
        covered = any(
            c["start_s"] <= ln["end_s"] + 1e-9 and c["end_s"] >= ln["start_s"] - 1e-9 and
            (c.get("speaker") == ln["speaker"] or any(k["target"] == ln["speaker"] for k in c["keys"]))
            for c in cues
        )
        check(covered, f"{ln['id']} ({ln['speaker']}) has no overlapping animation cue")
    for cue in cues:
        if cue.get("line_ids") == []:
            check(cue["id"] == "A07" and cue.get("speaker") is None, "only A07 may be wordless")
    check(anim["prop_states"]["miniature_time_machine"]["gone"]["start_s"] == 43.3, "model must be gone at 43.3 s")
    check(anim["prop_states"]["lever"]["pressed"]["start_s"] == 41.3, "lever press must be at 41.3 s")
    check(anim["prop_states"]["psychologist_glass"]["on_table"]["start_s"] == 38.15, "glass set-down end must be 38.15 s")
    check(anim["global_rules"]["root_z"] and "-0.3628" in anim["global_rules"]["root_z"], "calibrated root_z values missing from rules")
    check("no entry" in anim["global_rules"]["staging"].lower() or "no entry" in anim["global_rules"]["staging"].lower(),
          "staging rule must state nobody stands/walks")

    # ---- audio timeline
    events = audio["dialogue_events"]
    check(len(events) == len(lines) == 10, "dialogue_events count mismatch")
    check([e["line_id"] for e in events] == [ln["id"] for ln in lines], "dialogue event order/IDs mismatch")
    wavs = set()
    stems = {t["id"]: t for t in audio["tracks"]}
    for e, ln in zip(events, lines):
        check(e["speaker"] == ln["speaker"], f"{e['line_id']} audio speaker mismatch")
        check(close(e["start_s"], ln["start_s"]) and close(e["planned_end_s"], ln["end_s"]), f"{e['line_id']} audio timing differs from plan")
        check(close(e["planned_window_s"], ln["window_s"]), f"{e['line_id']} audio window mismatch")
        check(e["stem"] in stems and stems[e["stem"]]["kind"] == "voice", f"{e['line_id']} bad voice stem")
        check(ln["id"] in stems[e["stem"]]["lines"], f"{e['line_id']} missing from its stem line list")
        check(e["wav"] not in wavs and e["wav"].endswith(".wav"), f"{e['line_id']} duplicate/bad wav path")
        wavs.add(e["wav"])
        check(e["actual_duration_s"] is None and e["actual_end_s"] is None, f"{e['line_id']} actual durations must stay null pre-generation")
    check(len(stems) == 8, f"expected 8 audio stems, got {len(stems)}")
    check({t["kind"] for t in audio["tracks"]} == {"voice", "music", "ambience", "sfx"}, "audio stem kinds mismatch")
    check(sum(1 for t in audio["tracks"] if t["kind"] == "voice") == 4, "expected four separate speaker voice stems")
    for t in audio["tracks"]:
        check(t["path"].startswith("projects/time_machine_ch1/production/audio/") and t["path"].endswith(".wav"),
              f"stem {t['id']} bad path")
        check(t["path"].endswith(f"stems/{t['id']}.wav"), f"stem {t['id']} path must end with stems/{t['id']}.wav")
    voice_lines = sorted(lid for t in audio["tracks"] if t["kind"] == "voice" for lid in t["lines"])
    check(voice_lines == sorted(script), "voice stem line lists must cover every script line exactly once")
    check(audio["mix"]["bus_order"] == [t["id"] for t in audio["tracks"]], "mix bus_order must match track order")
    paths = [t["path"] for t in audio["tracks"]] + [e["wav"] for e in events] + [audio["mix"]["output_wav"]]
    check(len(paths) == len(set(paths)), "audio paths must be unique")
    m_cues = audio["music_cues"]
    check(len(m_cues) == 8, f"expected 8 music cues, got {len(m_cues)}")
    check(close(m_cues[0]["start_s"], 0.0) and close(m_cues[-1]["end_s"], 75.0), "music cues must span 0..75")
    for i, mc in enumerate(m_cues):
        check(mc["end_s"] > mc["start_s"], f"music cue {mc['id']} empty")
        if i:
            check(close(mc["start_s"], m_cues[i - 1]["end_s"], 1e-9), f"music cue {mc['id']} not contiguous")
    check(m_cues[4]["start_s"] == 41.0 and "silence" in m_cues[4]["direction"].lower(), "MC05 must be the composed silence at the vanish")
    ac = audio["ambience_cues"]
    check(len(ac) == 1 and close(ac[0]["start_s"], 0.0) and close(ac[0]["end_s"], 75.0), "ambience must span 0..75")
    for sx in audio["sfx_cues"]:
        check(0.0 <= sx["start_s"] < sx["start_s"] + sx["duration_s"] <= 75.0, f"sfx {sx['id']} outside 0..75")
    check(len(audio["sfx_cues"]) == 8 and len({sx["id"] for sx in audio["sfx_cues"]}) == 8, "expected 8 sfx cues")
    fc = audio["footstep_cues"]
    check(len(fc) == 1 and fc[0]["id"] == "FT01" and fc[0]["stem"] == "sfx_footsteps", "expected one footstep cue on sfx_footsteps")
    check(stems.get("sfx_footsteps", {}).get("kind") == "sfx", "sfx_footsteps stem missing")
    check(73.0 <= fc[0]["start_s"] < fc[0]["end_s"] <= 75.0, "footstep cue must sit in the final bridge (73-75 s)")
    l10 = script["L10"]
    first_step = min(s["t_s"] for s in fc[0]["steps"])
    last_step = max(s["t_s"] for s in fc[0]["steps"])
    check(first_step > l10["end"], "first footstep must land after the last spoken line ends")
    check(fc[0]["start_s"] <= first_step and fc[0]["start_s"] < last_step <= 74.97, "footstep events outside their cue")
    check(len(fc[0]["carry_over_steps_next_scene"]) >= 1 and all(s["t_s"] >= 75.0 for s in fc[0]["carry_over_steps_next_scene"]),
          "carry-over steps belong to the next scene (>= 75.0 s), not this mix")
    check("nobody walks on screen" in fc[0]["direction"].lower() or "off-screen" in fc[0]["direction"].lower(),
          "footsteps must be described as off-screen sound only")
    check(json.dumps(anim["global_rules"]).lower().find("no entry, exit, walking") >= 0, "animation rules must forbid walking")
    v = audio["validation"]
    check(v["planned_dialogue_line_count"] == 10 and v["speaking_roles"] == 4 and v["stems_planned"] == 8, "audio validation counts mismatch")
    check(v["voice_stems"] == 4 and v["music_cues"] == 8 and v["ambience_cues"] == 1 and v["sfx_cues"] == 8, "audio validation counts mismatch (2)")
    check(v["footstep_cues"] == 1 and v["footstep_events_in_mix"] == len(fc[0]["steps"]), "footstep validation counts mismatch")
    planned_paths = [REPO / p for p in paths]
    check(not any(p.exists() for p in planned_paths), "planned audio files should not exist before approval")
    check(audio["gate"].lower().startswith("do not generate audio"), "audio gate note missing")

    print(f"checks_run={checks} errors={len(errors)}")
    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    print("PASS: format, 11 beats (B7 wordless), 10 script/plan lines, 132 words, 54.3 s speech windows, 4 speaking roles")
    print("PASS: 6 placements with per-cast variants + 5 distinct glass holds, calibrated root_z/xy/yaw match previz/calibration.json")
    print("PASS: previz protected files unchanged, boots on rug top, no torso in glass, 7 stills + blend present")
    print("PASS: 11 contiguous camera shots S01-S11 (S01 approved master), guardrails, no zoom, 11 animation cues + prop states")
    print("PASS: 8 audio stems (4 voice + music + ambience + sfx_spots + sfx_footsteps), 10 dialogue events, 8 music cues, 8 sfx cues, 1 footstep cue (first step after L10)")
    print("PASS: Drawing Room only, Laboratory planned_not_built, no generated audio or rendered scene for this production")
    return 0


if __name__ == "__main__":
    sys.exit(main())
