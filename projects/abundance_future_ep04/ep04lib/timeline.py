"""M3 - shot / scene timeline from the spec and measured WAV durations.

Rules:
  * seconds in, frames out at 30 FPS; every shot duration is an integer number
    of frames (and >= 2 frames).
  * line start = shot start + line-lead (0.30 s, or 0.35 for the cold open);
    lines in one shot are placed in order, each after the previous WAV ended.
  * shot length = max(spec min_duration_s, lead + sum(line_dur + max(pause, .35)))
    rounded UP to the frame grid, plus an extra hold only where safe (<= 1.5 s)
    to bring the total into 420-540 s when the raw total would be short.
  * shot end >= line end + max(pause_after, 0.35 s); transitions start after.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (BUILD, FPS, SR, VOICES, load_spec, dump_json)  # noqa: E402

LEAD_S = 0.30
MIN_HOLD_AFTER = 0.35
MIN_TOTAL_S, MAX_TOTAL_S = 420.0, 540.0

# Pauses required by EP04_AUDIO_DIRECTION.md ("Silence") keyed by line id.
REQUIRED_SPEECHES = {
    "S01_05_L1": {"extra_before": 0.6, "why": "before 'आठ दिन' at least 0.6 s"},
    "S04_05_L3": {"min_after": 1.5, "no_music": True, "why": "after 'गया था।' 1.5 s with no music"},
    "S08_04_L1": {"pre_impact_silence": 0.8, "why": "0.8 s total silence before impact"},
    "S10_03_L1": {"min_after": 1.2, "why": "after Filby's plea at least 1.2 s"},
}


def _frames(seconds: float) -> int:
    return int(math.ceil(seconds * FPS - 1e-9))


def _line_wav_duration(lid: str) -> float:
    p = VOICES / f"{lid}.wav"
    data, sr = sf.read(p, dtype="float64")
    if sr != SR:
        raise ValueError(f"{p}: sample rate {sr} != {SR}")
    return len(data) / sr


def build(extra_hold: float = 0.0) -> dict:
    spec = load_spec()
    lines = {l["id"]: l for l in spec["lines"]}
    shots = []
    t = 0.0
    for sh in spec["shots"]:
        sid = sh["id"]
        min_s = float(sh.get("min_duration_s", sh["est_duration_s"]))
        lead = LEAD_S
        cur = lead
        placed = []
        for lid in sh.get("line_ids", []):
            ln = lines[lid]
            dur = _line_wav_duration(lid)
            req = REQUIRED_SPEECHES.get(lid, {})
            cur += float(req.get("extra_before", 0.0))
            start = t + cur
            end = start + dur
            placed.append({"id": lid, "speaker": ln["speaker"], "text": ln["text"],
                           "delivery": ln.get("delivery"),
                           "start_s": round(start, 4), "end_s": round(end, 4),
                           "duration_s": round(dur, 4),
                           "pause_after_s": float(ln.get("pause_after_s", 0.0)),
                           "min_after_s": max(float(ln.get("pause_after_s", 0.0)), MIN_HOLD_AFTER,
                                              float(req.get("min_after", 0.0))),
                           "special": req})
            cur += dur + max(float(ln.get("pause_after_s", 0.0)), MIN_HOLD_AFTER,
                             float(req.get("min_after", 0.0)))
        need_s = max(min_s, cur) + extra_hold
        dur_f = _frames(need_s)
        dur_s = dur_f / FPS
        # verify hold rules
        for p in placed:
            assert p["end_s"] + p["min_after_s"] <= t + dur_s + 1e-6, (sid, p["id"])
            assert p["start_s"] >= t - 1e-9
        for a, b in zip(placed, placed[1:]):
            assert b["start_s"] >= a["end_s"] - 1e-9, (sid, a["id"], b["id"])
        shots.append({
            "id": sid, "scene": sh["scene"], "order": sh["order"],
            "start_s": round(t, 6), "duration_s": round(dur_s, 6),
            "start_frame": int(round(t * FPS)), "frames": dur_f, "end_frame": int(round(t * FPS)) + dur_f,
            "framing": sh["framing"], "camera": sh["camera"], "action": sh["action"],
            "sfx": sh.get("sfx", ""), "line_ids": sh.get("line_ids", []), "lines": placed,
            "spec_min_s": min_s, "spec_est_duration_s": sh["est_duration_s"],
            "hold_added_s": round(dur_s - max(min_s, cur), 4),
        })
        t += dur_s
    # scenes from shots
    scenes = []
    for sc in spec["scenes"]:
        ss = [s for s in shots if s["scene"] == sc["id"]]
        scenes.append({
            "id": sc["id"], "title": sc["title"], "purpose": sc["purpose"], "story": sc["story"],
            "cast": sc["cast"], "location": sc["location"], "audience": sc["audience"],
            "actions": sc["actions"], "emotion": sc["emotion"], "light": sc["light"],
            "music": sc["music"], "transition": sc["transition"],
            "start_s": ss[0]["start_s"], "duration_s": round(sum(s["duration_s"] for s in ss), 6),
            "start_frame": ss[0]["start_frame"],
            "frames": sum(s["frames"] for s in ss),
            "shot_ids": [s["id"] for s in ss],
        })
    total_f = sum(s["frames"] for s in shots)
    total_s = total_f / FPS
    return {
        "schema": "ams_ep04_timeline/1", "episode": 4, "title": spec["title"],
        "fps": FPS, "width": spec["format"]["width"], "height": spec["format"]["height"],
        "draft": spec["format"]["draft"], "pix_fmt": spec["format"]["pix_fmt"],
        "audio": spec["format"]["audio"],
        "total_frames": total_f, "total_s": round(total_s, 6),
        "line_count": sum(len(s["lines"]) for s in shots),
        "shot_count": len(shots), "scene_count": len(scenes),
        "extra_hold_per_shot_s": extra_hold,
        "timing_notes": [
            "seconds from measured 48 kHz WAVs (tail rule applied in M2)",
            "line lead-in 0.30 s; shot durations rounded up to the 30 fps frame grid",
            "shot end >= line end + max(pause_after, 0.35 s, any required hold)",
        ],
        "required_speech_silences": REQUIRED_SPEECHES,
        "scenes": scenes, "shots": shots,
    }


def main():
    tl = build(0.0)
    if tl["total_s"] < MIN_TOTAL_S:
        # written pauses / reaction holds only, up to +1.5 s per shot,
        # smallest per-shot hold that reaches the minimum total.
        needed = MIN_TOTAL_S - tl["total_s"]
        per = min(1.5, needed / len(tl["shots"]))
        tl = build(per)
    if not (MIN_TOTAL_S <= tl["total_s"] <= MAX_TOTAL_S):
        raise SystemExit(f"total {tl['total_s']:.1f}s outside {MIN_TOTAL_S}-{MAX_TOTAL_S}s; ask owner")
    dump_json(BUILD / "timeline.json", tl)
    # scenes + shots summaries
    dump_json(BUILD / "scenes.json", tl["scenes"])
    dump_json(BUILD / "shots.json", tl["shots"])
    # human-readable cue sheet
    rows = ["# Episode 04 - cue sheet (generated from measured WAVs)", "",
            f"Total: {tl['total_s']:.2f} s ({tl['total_frames']} frames @ {FPS} fps), "
            f"{tl['shot_count']} shots, {tl['line_count']} lines", "",
            "| Scene | Shot | Start | Dur | Frames | Lines (start-end) |", "|---|---|---|---|---|---|"]
    for s in tl["shots"]:
        ls = "; ".join(f"{p['id']} {p['start_s']:.2f}-{p['end_s']:.2f}" for p in s["lines"])
        rows.append(f"| {s['scene']} | {s['id']} | {s['start_s']:.2f} | {s['duration_s']:.2f} | "
                    f"{s['frames']} | {ls} |")
    (BUILD / "cue_sheet.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"timeline: {tl['total_s']:.2f}s, {tl['total_frames']} frames, "
          f"{tl['shot_count']} shots, {tl['line_count']} lines")
    for sc in tl["scenes"]:
        print(f"  {sc['id']} {sc['start_s']:7.2f}s  dur {sc['duration_s']:6.2f}s  {sc['title']}")


if __name__ == "__main__":
    main()
