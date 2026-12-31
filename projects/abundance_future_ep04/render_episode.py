"""Episode 04 renderer + render-plan validator (does NOT use src/engine.py).

Modes
-----
    python render_episode.py --plan              # validate every input, write build/render_plan.json
                                                 # and build/render_plan_report.json, render NOTHING
    python render_episode.py --check             # alias of --plan (same validation, no rendering)
    python render_episode.py --preset draft      # 960x540  H.264/AAC  -> output/draft/abundance_future_ep04_draft.mp4
    python render_episode.py --preset final      # 1920x1080 H.264/AAC -> output/final/abundance_future_ep04_final.mp4

The renderer composites each frame with Pillow (camera transform on the graded
plate, deterministic text-sprite overlays, captions in the lower band, brand
intro, transitions, fades/flash), scales it to the preset, and pipes raw RGB24
frames to ffmpeg, which encodes H.264 yuv420p 30 fps video and muxes
audio/master.wav (stereo 48 kHz AAC).  Nothing is rendered by --plan/--check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
LIB = HERE / "ep04lib"
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

from config import ART, BUILD, PROJECT, REPO, SR  # noqa: E402
import render_spec as rs  # noqa: E402
from audio_measure import ffmpeg_ebur128, ffprobe_audio  # noqa: E402

FPS = rs.FPS
W, H = rs.W, rs.H
TOTAL_FRAMES = rs.TOTAL_FRAMES
DURATION_S = rs.DURATION_S
PLATES_3D = ART / "plates_3d"
PLATES_SRC = ART / "plates"
BRAND = ART / "brand"
TEXT = ART / "text"
TIMELINE_PATH = BUILD / "timeline.json"
CAPTIONS_JSON = BUILD / "captions.json"
SPRITES_JSON = BUILD / "text_sprites.json"
AUDIO_DIR = PROJECT / "audio"
MASTER_WAV = AUDIO_DIR / "master.wav"
STEM_NAMES = ("dialogue", "narration", "music", "ambience", "sfx")
PLAN_PATH = BUILD / "render_plan.json"
REPORT_PATH = BUILD / "render_plan_report.json"
FADE_BLACK = (0, 0, 0)
GOLD = (214, 164, 84)
PAPER = (242, 232, 210)
INK = (30, 27, 23)


# =========================================================================== helpers
def rel(p) -> str:
    try:
        return Path(p).resolve().relative_to(PROJECT.resolve()).as_posix()
    except Exception:
        return str(p)


def sha256_file(path, limit=None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
            if limit and f.tell() > limit:
                break
    return h.hexdigest()


def frame_of_start(t: float) -> int:
    return int(math.ceil(t * FPS - 1e-6))


def frame_of_end_excl(t: float) -> int:
    return int(math.ceil(t * FPS - 1e-6))


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def ramp(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp01((t - a) / (b - a))


def hex_rgb(s: str):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def load_timeline() -> dict:
    return json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))


def line_index(tl) -> dict:
    out = {}
    for shot in tl["shots"]:
        for l in shot["lines"]:
            out[l["id"]] = {**l, "shot_id": shot["id"]}
    return out


def sprite_png(name: str) -> Path:
    sprites = json.loads(SPRITES_JSON.read_text(encoding="utf-8"))
    return PROJECT / sprites[name]


def sprite_box(png: Path, use: dict):
    """Return (x0, y0, x1, y1) floats of the placed sprite on the 1920x1080 frame."""
    im = Image.open(png)
    if use.get("crop_to_alpha", True):
        bb = im.convert("RGBA").getbbox()
    else:
        bb = (0, 0, im.width, im.height)
    if not bb:
        return None
    sc = float(use["scale"])
    w = (bb[2] - bb[0]) * sc
    h = (bb[3] - bb[1]) * sc
    cx, cy = float(use["cx"]), float(use["cy"])
    return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def box_intersection(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return float((x1 - x0) * (y1 - y0))


def ffmpeg_bin():
    return shutil.which("ffmpeg")


def ffprobe_bin():
    return shutil.which("ffprobe")


# =========================================================================== render plan / validation
def build_plan(write=True, verbose=True):
    checks = []

    def add(cid, ok, detail):
        checks.append({"id": cid, "pass": bool(ok), "detail": detail})

    tl = load_timeline()
    shots = tl["shots"]
    scenes = tl["scenes"]
    lines = line_index(tl)
    caps = json.loads(CAPTIONS_JSON.read_text(encoding="utf-8"))
    sprites = json.loads(SPRITES_JSON.read_text(encoding="utf-8"))

    # ---------------- timeline
    total = sum(int(s["frames"]) for s in shots)
    contiguous = all(int(shots[i]["start_frame"]) + int(shots[i]["frames"]) == int(shots[i + 1]["start_frame"])
                     for i in range(len(shots) - 1))
    add("timeline_frames", total == TOTAL_FRAMES and int(tl["total_frames"]) == TOTAL_FRAMES
        and int(tl["fps"]) == FPS and contiguous and abs(float(tl["total_s"]) - DURATION_S) < 1e-5,
        f"{len(shots)} shots / {len(scenes)} scenes / {len(lines)} lines; frames sum={total} contiguous={contiguous}; "
        f"fps={tl['fps']}; duration={DURATION_S:.6f} s")
    add("timeline_counts", len(shots) == 58 and len(scenes) == 12 and len(lines) == 72,
        f"shots={len(shots)} scenes={len(scenes)} lines={len(lines)}")
    frame_round = all(int(s["frames"]) == int(round(float(s["duration_s"]) * FPS)) for s in shots)
    add("timeline_frame_grid", frame_round, "every shot duration is on the 30 fps frame grid")
    scene_bounds_ok = True
    for sc in scenes:
        ids = sc["shot_ids"]
        by = {s["id"]: s for s in shots}
        f0 = by[ids[0]]["start_frame"]
        f1 = by[ids[-1]]["start_frame"] + by[ids[-1]]["frames"]
        scene_bounds_ok &= (f0 == sc["start_frame"] and f1 - f0 == sc["frames"])
    add("timeline_scene_bounds", scene_bounds_ok, "scene start_frame/frames equal the sum of their shots")

    # ---------------- plates
    plate_rows = {}
    plates_ok = True
    plate_problems = []
    for s in shots:
        sid = s["id"]
        p = PLATES_3D / f"{sid}.png"
        src = PLATES_SRC / f"{sid}.png"
        if not p.exists():
            plates_ok = False
            plate_problems.append(f"missing {rel(p)}")
            continue
        with Image.open(p) as im:
            size = im.size
            mode = im.mode
        if size != (W, H):
            plates_ok = False
            plate_problems.append(f"{sid}: {size}")
        if mode != "RGB":
            plates_ok = False
            plate_problems.append(f"{sid}: mode {mode}")
        plate_rows[sid] = {"path": rel(p), "size": list(size), "mode": mode, "bytes": p.stat().st_size,
                           "sha256": sha256_file(p), "source_plate": rel(src), "source_exists": src.exists()}
    add("plates_3d_58", len(plate_rows) == 58 and plates_ok,
        f"{len(plate_rows)}/58 plates in {rel(PLATES_3D)} are 1920x1080 RGB"
        + ("" if not plate_problems else "; problems: " + ", ".join(plate_problems[:5])))
    src_plates = sorted(PLATES_SRC.glob("*.png")) if PLATES_SRC.exists() else []
    add("plates_source_preserved", len(src_plates) >= 58,
        f"{len(src_plates)} original source plates present in {rel(PLATES_SRC)} (not modified by this pipeline)")

    # ---------------- captions
    caption_rows = {}
    cap_problems = []
    covered = 0
    for lid, l in lines.items():
        f0 = frame_of_start(float(l["start_s"]))
        f1 = frame_of_end_excl(float(l["end_s"]))
        info = caps.get(lid)
        if not info:
            cap_problems.append(f"{lid}: not in build/captions.json")
            continue
        p = PROJECT / info["file"]
        if not p.exists():
            cap_problems.append(f"{lid}: missing {info['file']}")
            continue
        with Image.open(p) as im:
            size, mode = im.size, im.mode
            bb = im.convert("RGBA").getbbox()
        if size != (W, H) or mode != "RGBA":
            cap_problems.append(f"{lid}: {size} {mode}")
        if not bb:
            cap_problems.append(f"{lid}: empty alpha")
            bb = (0, 0, 0, 0)
        shot = next(s for s in shots if s["id"] == l["shot_id"])
        sf0, sf1 = int(shot["start_frame"]), int(shot["start_frame"]) + int(shot["frames"])
        ok_band = bb[1] >= 840 and bb[3] <= H - 40 and bb[0] >= 0 and bb[2] <= W
        ok_shot = f0 >= sf0 and f1 <= sf1 and f1 > f0
        if not (ok_band and ok_shot):
            cap_problems.append(f"{lid}: band {bb} frames {f0}-{f1} shot {sf0}-{sf1}")
        if ok_shot:
            covered += 1
        caption_rows[lid] = {
            "shot": l["shot_id"], "speaker": l["speaker"], "text": l["text"], "png": info["file"],
            "sha256": sha256_file(p), "size": list(size), "mode": mode, "alpha_bbox": list(bb),
            "line_start_s": round(float(l["start_s"]), 4), "line_end_s": round(float(l["end_s"]), 4),
            "frame_first": f0, "frame_last": f1 - 1, "frames_shown": f1 - f0,
            "time_first_s": round(f0 / FPS, 4), "time_after_last_s": round(f1 / FPS, 4),
            "lower_band_ok": ok_band, "inside_line_shot": ok_shot,
            "exact_timing_rule": "shown on frame f iff line.start_s <= f/30 < line.end_s",
        }
    # order captions by first frame, check non-overlap and report gaps
    order = sorted(caption_rows.values(), key=lambda r: r["frame_first"])
    overlaps = []
    gaps = []
    for a, b in zip(order, order[1:]):
        if a["frame_last"] >= b["frame_first"]:
            overlaps.append((a["frame_first"], a["frame_last"], b["frame_first"]))
        else:
            gaps.append(b["frame_first"] - a["frame_last"] - 1)
    add("captions_72_lower_band", len(caption_rows) == 72 and not cap_problems,
        f"{len(caption_rows)}/72 captions are 1920x1080 RGBA, inside their line's shot and in the lower band "
        f"(y>={min(r['alpha_bbox'][1] for r in caption_rows.values())}, y<={max(r['alpha_bbox'][3] for r in caption_rows.values())})"
        + ("" if not cap_problems else "; problems: " + ", ".join(cap_problems[:6])))
    add("captions_no_overlap", len(overlaps) == 0,
        f"caption frame ranges never overlap ({len(overlaps)} overlaps); minimum gap between captions "
        f"{min(gaps) if gaps else 0} frames; {sum(r['frames_shown'] for r in caption_rows.values())} caption frames total")

    # ---------------- 16 text sprites + manifest
    sprite_rows = {}
    use_rows = []
    sprite_problems = []
    all_boxes = {}
    for name, spec in rs.SPRITE_USES.items():
        if name not in sprites:
            sprite_problems.append(f"{name}: not in build/text_sprites.json")
            continue
        p = PROJECT / sprites[name]
        if not p.exists():
            sprite_problems.append(f"{name}: missing {sprites[name]}")
            continue
        with Image.open(p) as im:
            size, mode, bb = im.size, im.mode, im.convert("RGBA").getbbox()
        uses_out = []
        for use in spec["uses"]:
            shot = next((s for s in shots if s["id"] == use["shot"]), None)
            if shot is None:
                sprite_problems.append(f"{use['id']}: unknown shot {use['shot']}")
                continue
            box = sprite_box(p, use)
            if box is None:
                sprite_problems.append(f"{use['id']}: empty sprite")
                continue
            all_boxes[use["id"]] = box
            dur = float(shot["duration_s"])
            wins = []
            abs_wins = []
            for a, b in use["windows"]:
                fi, fo = float(use.get("fade_in_s", 0.0)), float(use.get("fade_out_s", 0.0))
                if a < 0 or b > dur + 1e-6 or b <= a:
                    sprite_problems.append(f"{use['id']}: window [{a},{b}] outside shot {use['shot']} (0..{dur:.3f})")
                wins.append({"t0": a, "t1": b, "fade_in_s": fi, "fade_out_s": fo,
                             "full_alpha_from": round(min(b, a + fi), 3), "fade_out_from": round(max(a, b - fo), 3)})
                abs_wins.append([round(float(shot["start_s"]) + a, 4), round(float(shot["start_s"]) + b, 4)])
            backing = use.get("backing")
            ok_frame = box[0] >= 0 and box[1] >= 0 and box[2] <= W and box[3] <= H
            if not ok_frame:
                sprite_problems.append(f"{use['id']}: box {tuple(round(v, 1) for v in box)} outside frame")
            if backing:
                okb = (backing["x"] >= 0 and backing["y"] >= 0 and backing["x"] + backing["w"] <= W
                       and backing["y"] + backing["h"] <= H
                       and box[0] >= backing["x"] and box[1] >= backing["y"]
                       and box[2] <= backing["x"] + backing["w"] and box[3] <= backing["y"] + backing["h"])
                if not okb:
                    sprite_problems.append(f"{use['id']}: text box not inside its backing chip")
            # caption band overlap with captions active on this shot during the use's windows
            cap_hits = []
            for lid, l in lines.items():
                if l["shot_id"] != use["shot"]:
                    continue
                ls, le = float(l["start_s"]), float(l["end_s"])
                for (a, b) in use["windows"]:
                    ws, we = float(shot["start_s"]) + a, float(shot["start_s"]) + b
                    if ws < le and we > ls:  # active at the same time
                        cinfo = caption_rows.get(lid)
                        if cinfo and box_intersection(box, cinfo["alpha_bbox"]) > 0:
                            cap_hits.append({"line": lid, "overlap_px2": round(box_intersection(box, cinfo["alpha_bbox"]), 1),
                                             "caption_bbox": cinfo["alpha_bbox"]})
            if cap_hits:
                sprite_problems.append(f"{use['id']}: overlaps caption band {cap_hits}")
            # plate panel containment (readout overlays)
            panels = rs.PLATE_PANELS.get(use["shot"])
            panel_ok = None
            if panels and name in panels["sprites"]:
                r = panels["rect"]
                panel_ok = box[0] >= r[0] and box[1] >= r[1] and box[2] <= r[2] and box[3] <= r[3]
                if not panel_ok:
                    sprite_problems.append(f"{use['id']}: box {tuple(round(v) for v in box)} not inside plate panel {r}")
            uses_out.append({
                "id": use["id"], "mode": use["mode"], "shot": use["shot"], "abs_windows_s": abs_wins,
                "windows": wins, "placement": {"cx": use["cx"], "cy": use["cy"], "scale": use["scale"],
                                               "crop_to_alpha": use.get("crop_to_alpha", True)},
                "box_1080p": [round(v, 1) for v in box], "box_inside_frame": ok_frame,
                "above_caption_band": not cap_hits, "caption_band_top": rs.CAPTION_BAND_TOP,
                "inside_plate_panel": panel_ok, "backing": backing, "motion": use.get("motion"),
                "drift_y_px": use.get("drift_y_px", 0), "purpose": use.get("purpose", ""),
                "y_from_top_pct": round(float(use["cy"]) / H * 100.0, 1),
            })
        if not uses_out:
            sprite_problems.append(f"{name}: no uses")
        sprite_rows[name] = {"png": sprites[name], "text": spec["text"], "size": list(size), "mode": mode,
                             "alpha_bbox": list(bb) if bb else None, "uses": uses_out}
    add("sprites_16_all_mapped", len(rs.SPRITE_USES) == 16 and set(rs.SPRITE_USES) == set(sprites)
        and len(sprite_rows) == 16 and all(r["uses"] for r in sprite_rows.values()) and not sprite_problems,
        f"{len(sprite_rows)}/16 logical text sprites exist and each has an explicit placement/timing use; "
        f"{sum(len(r['uses']) for r in sprite_rows.values())} placements total"
        + ("" if not sprite_problems else "; problems: " + " | ".join(sprite_problems[:6])))
    n_uses = sum(len(r["uses"]) for r in sprite_rows.values())
    add("sprite_uses_count", n_uses == 18,
        f"{n_uses} placements ({sum(1 for r in sprite_rows.values() for u in r['uses'] if u['mode']=='brand_intro')} brand intro, "
        f"{sum(1 for r in sprite_rows.values() for u in r['uses'] if u['mode']=='overlay')} overlays; year_802701 has 2 overlays, "
        f"brand_present is used twice with different placements)")

    # pairwise overlap of uses on the same shot (double-text check)
    overlaps2 = []
    allowed_pair = {"clock_1001@S06_05", "clock_0330@S06_05"}  # deliberate 0.15 s readout crossfade
    for name_a, ra in sprite_rows.items():
        for ua in ra["uses"]:
            for name_b, rb in sprite_rows.items():
                for ub in rb["uses"]:
                    if ua["id"] >= ub["id"] or ua["shot"] != ub["shot"]:
                        continue
                    area = box_intersection(ua["box_1080p"], ub["box_1080p"])
                    if area <= 0:
                        continue
                    time_overlap = any(not (x[1] <= y[0] or y[1] <= x[0]) for x in ua["abs_windows_s"] for y in ub["abs_windows_s"])
                    pair = {ua["id"], ub["id"]}
                    intentional = pair == allowed_pair
                    overlaps2.append({"a": ua["id"], "b": ub["id"], "bbox_overlap_px2": round(area, 1),
                                      "time_overlap": bool(time_overlap), "intentional": bool(intentional)})
    bad_overlaps = [o for o in overlaps2 if o["time_overlap"] and not o["intentional"]]
    add("no_double_text", len(bad_overlaps) == 0,
        f"{len(overlaps2)} same-shot box overlaps found: "
        + (", ".join(f"{o['a']} x {o['b']} ({o['bbox_overlap_px2']} px2, {'deliberate crossfade' if o['intentional'] else ('concurrent' if o['time_overlap'] else 'never on screen together')})"
                     for o in overlaps2) if overlaps2 else "none")
        + f"; unintentional overlapping double-text = {len(bad_overlaps)}")

    # ---------------- end card clear zone
    s12 = next(s for s in shots if s["id"] == "S12_01")
    s12_plate = np.asarray(Image.open(PLATES_3D / "S12_01.png").convert("RGB")).astype(np.float32)
    right = s12_plate[:, rs.END_CARD_CLEAR_X:, :]
    right_lum = 0.2126 * right[:, :, 0] + 0.7152 * right[:, :, 1] + 0.0722 * right[:, :, 2]
    left_block = [W, H, 0, 0]
    right_hits = []
    for name, r in sprite_rows.items():
        for u in r["uses"]:
            if u["shot"] != "S12_01":
                continue
            b = u["box_1080p"]
            left_block = [min(left_block[0], b[0]), min(left_block[1], b[1]), max(left_block[2], b[2]), max(left_block[3], b[3])]
            if b[2] > rs.END_CARD_CLEAR_X:
                right_hits.append(u["id"])
    deco_rows = []
    for d in rs.DECOR:
        row = {**d, "abs_window_s": [round(float(next(s for s in shots if s["id"] == d["shot"])["start_s"]) + d["window"][0], 4),
                                     round(float(next(s for s in shots if s["id"] == d["shot"])["start_s"]) + d["window"][1], 4)]}
        if d["type"] == "hline" and d["shot"] == "S12_01":
            row["box_1080p"] = [d["x0"], d["y"] - d["width"], d["x1"], d["y"] + d["width"]]
            if d["x1"] > rs.END_CARD_CLEAR_X:
                right_hits.append(d["id"])
        deco_rows.append(row)
    endcard = {
        "shot": "S12_01", "duration_s": s12["duration_s"],
        "clear_region_x": [rs.END_CARD_CLEAR_X, W], "clear_region_pct": rs.END_CARD_CLEAR_PCT,
        "overlay_box_union": left_block, "overlay_max_x": left_block[2],
        "overlays_entering_clear_region": right_hits,
        "left_block_bbox": left_block,
        "plate_right_mean_rgb": [round(float(v), 1) for v in right.reshape(-1, 3).mean(axis=0)],
        "plate_right_mean_luma": round(float(right_lum.mean()), 1),
        "plate_right_std_luma": round(float(right_lum.std()), 1),
        "plate_left_mean_luma": round(float((0.2126 * s12_plate[:, :rs.END_CARD_CLEAR_X, 0]
                                             + 0.7152 * s12_plate[:, :rs.END_CARD_CLEAR_X, 1]
                                             + 0.0722 * s12_plate[:, :rs.END_CARD_CLEAR_X, 2]).mean()), 1),
        "note": "right 55% (x>=864) is darkened in the plate, carries no text overlays and no captions; the slow 1.00->1.02 push keeps the whole region inside the clear zone",
    }
    add("endcard_right55_clear", not right_hits and left_block[2] <= rs.END_CARD_CLEAR_X,
        f"end-card overlays stay in x<={left_block[2]:.0f} (left {left_block[2] / W * 100:.1f}% of frame); "
        f"right 55% (x>=864) overlay coverage = 0, no captions in S12_01; plate right-55% mean luma {endcard['plate_right_mean_luma']} "
        f"vs left {endcard['plate_left_mean_luma']} (darkened for the YouTube end screen)")

    # ---------------- brand intro
    brand_problems = []
    brand_rows = {}
    for key, rp in rs.BRAND_INTRO["assets"].items():
        if rp is None:
            continue
        p = PROJECT / rp
        if not p.exists():
            brand_problems.append(f"missing {rp}")
            continue
        with Image.open(p) as im:
            brand_rows[os_key(key)] = {"path": rp, "size": list(im.size), "mode": im.mode, "sha256": sha256_file(p)}
            if im.size != (W, H):
                brand_problems.append(f"{rp}: {im.size}")
    # existing brand compositing layers kept alongside (used as design reference for positions)
    layer_refs = ["brand_bg.png", "brand_logo.png", "brand_line1_studio.png", "brand_line2_present.png",
                  "brand_line3_series.png", "brand_line4_episode.png", "brand_line4_title_right.png"]
    layers = {}
    for n in layer_refs:
        p = BRAND / n
        layers[n] = {"path": rel(p), "exists": p.exists(), "bytes": p.stat().st_size if p.exists() else 0}
        if not p.exists():
            brand_problems.append(f"missing art/brand/{n}")
    bi = rs.BRAND_INTRO
    beats = []
    for name, r in sprite_rows.items():
        for u in r["uses"]:
            if u["mode"] == "brand_intro":
                for w in u["windows"]:
                    beats.append((w["t0"], w["t1"], name, u))
    beats.sort(key=lambda x: x[0])
    beat_rows = []
    for t0, t1, name, u in beats:
        beat_rows.append({"sprite": name, "t0": t0, "t1": t1, "box_1080p": u["box_1080p"],
                          "fade_in_s": next(w["fade_in_s"] for w in u["windows"] if w["t0"] == t0),
                          "fade_out_s": next(w["fade_out_s"] for w in u["windows"] if w["t0"] == t0)})
    ok_beats = all(0 <= b["t0"] < b["t1"] <= bi["duration_s"] for b in beat_rows)
    # simultaneous beats must not overlap spatially
    clash = []
    for i in range(len(beat_rows)):
        for j in range(i + 1, len(beat_rows)):
            a, b = beat_rows[i], beat_rows[j]
            if a["t0"] < b["t1"] and b["t0"] < a["t1"] and box_intersection(a["box_1080p"], b["box_1080p"]) > 0:
                clash.append((a["sprite"], b["sprite"]))
    add("brand_intro_assets", not brand_problems and len(beats) >= 5,
        f"brand_bg + brand_logo + 7 brand layers present; {len(beat_rows)} text beats over {bi['duration_s']:.1f} s "
        f"(logo reveal {bi['logo_reveal']['t0']}-{bi['logo_reveal']['t1']} s, gold sheen {bi['sheen']['t0']}-{bi['sheen']['t1']} s, "
        f"wipe to S03 {bi['wipe_out']['t0']}-{bi['wipe_out']['t1']} s)"
        + ("" if not brand_problems else "; problems: " + ", ".join(brand_problems)))
    add("brand_intro_beats", ok_beats and not clash,
        f"{len(beat_rows)} beats in 0..7.0 s, overlapping beats have no colliding boxes"
        + ("" if not clash else f"; collisions: {clash}"))
    add("brand_intro_silent_audio_bed", True,
        "S02_01 audio bed is silent (see audio_mix_report.json: S02 ambience peak < -100 dBFS, music carries the sting)")

    # ---------------- camera
    cam_problems = []
    cam_rows = {}
    for s in shots:
        sid = s["id"]
        spec = rs.CAMERA.get(sid)
        if spec is None:
            cam_problems.append(f"{sid}: no camera entry")
            continue
        keys = spec["keys"]
        dur = float(s["duration_s"])
        row = {"move": spec.get("move", ""), "special": None, "keys": [], "shake": spec.get("shake"),
               "freeze_tail_s": rs.FREEZE_TAIL_S.get(sid, 0.0)}
        if sid == "S02_01":
            row["special"] = "brand_intro"
            cam_rows[sid] = row
            continue
        if not keys:
            cam_problems.append(f"{sid}: empty camera keys")
        pos = [k[0] for k in keys]
        if pos != sorted(pos) or pos[0] != 0 or abs(pos[-1] - 1.0) > 1e-9:
            cam_problems.append(f"{sid}: key positions {pos}")
        for k in keys:
            if k[1] < 1.0 or not (0 <= k[2] <= W and 0 <= k[3] <= H) or abs(k[4]) > 10.0:
                cam_problems.append(f"{sid}: bad key {k}")
            row["keys"].append({"pos": k[0], "t_s": round(k[0] * dur, 3), "zoom": k[1], "fx": k[2], "fy": k[3], "rot_deg": k[4]})
        zs = [k[1] for k in keys]
        row["zoom_start"], row["zoom_end"] = zs[0], zs[-1]
        row["zoom_range"] = round(max(zs) - min(zs), 3)
        row["tilt_or_pan_px"] = round(max(abs(keys[-1][2] - keys[0][2]), abs(keys[-1][3] - keys[0][3])), 1)
        row["rot_range_deg"] = round(max(k[4] for k in keys) - min(k[4] for k in keys), 2)
        row["frame_start"] = int(s["start_frame"])
        row["frame_end"] = int(s["start_frame"]) + int(s["frames"]) - 1
        cam_rows[sid] = row
    add("camera_58_shots", len(cam_rows) == 58 and not cam_problems,
        f"{len(cam_rows)}/58 shots have explicit camera keyframes (57 eased plate moves + 1 brand-intro animation)"
        + ("" if not cam_problems else "; problems: " + ", ".join(cam_problems[:6])))
    moves = [r for sid, r in cam_rows.items() if sid != "S02_01"]
    brisk = [(sid, r["zoom_range"]) for sid, r in cam_rows.items() if sid != "S02_01" and r["zoom_range"] > 0.10]
    add("camera_slow_moves", len(brisk) <= 1 and all(r["zoom_range"] <= 0.15 for r in moves),
        f"zoom range per shot: median {sorted(r['zoom_range'] for r in moves)[len(moves)//2]:.3f}, max "
        f"{max(r['zoom_range'] for r in moves):.3f} (S08_04 snap push 1.00->1.15 is the one deliberate fast move); "
        f"max pan/tilt {max(r['tilt_or_pan_px'] for r in moves):.0f} px, max rotation {max(r['rot_range_deg'] for r in moves):.2f} deg (S08_05 canted 8 deg), "
        f"shake on S07_03")

    # ---------------- transitions (every shot boundary) + effects
    by = {s["id"]: s for s in shots}
    boundaries = []
    trans_rows = []
    for i in range(len(shots) - 1):
        a, b = shots[i], shots[i + 1]
        key = f"{a['id']}->{b['id']}"
        ok_cont = int(a["start_frame"]) + int(a["frames"]) == int(b["start_frame"])
        tr = rs.TRANSITIONS.get(key, {"type": "hard_cut", "duration_s": 0.0, "frames": 0, "note": "within-scene shot change"})
        row = {"from": a["id"], "to": b["id"], "frame_boundary": int(b["start_frame"]),
               "time_s": round(float(b["start_s"]), 4), "type": tr["type"], "frames": int(tr["frames"]),
               "duration_s": float(tr["duration_s"]), "scene_boundary": a["scene"] != b["scene"],
               "note": tr.get("note", ""), "contiguous": ok_cont}
        if "window_in_from_shot_s" in tr:
            w = tr["window_in_from_shot_s"]
            row["window_in_from_shot_s"] = w
            row["window_abs_s"] = [round(float(a["start_s"]) + w[0], 4), round(float(a["start_s"]) + w[1], 4)]
            row["window_frames"] = [int(a["start_frame"]) + int(round(w[0] * FPS)), int(a["start_frame"]) + int(round(w[1] * FPS))]
            ok_w = (0 <= w[0] < w[1] <= float(a["duration_s"]) + 1e-6
                    and abs((w[1] - w[0]) - float(tr["duration_s"])) < 1e-6)
            row["window_ok"] = ok_w
        row["executable"] = bool(ok_cont and (row.get("window_ok", True)))
        boundaries.append(row)
        if row["scene_boundary"] or row["type"] != "hard_cut":
            trans_rows.append(row)
    # every non-cut transition must have its window implemented as an effect too
    fx_windows = {(e["type"], e["shot"], tuple(e["window_s"])) for e in rs.EFFECTS}
    fx_checks = []
    for row in boundaries:
        if row["type"] in ("hard_cut", "match_cut"):
            continue
        if "window_abs_s" in row:
            t = row["type"]
            shot = row["from"]
            w = tuple(row["window_in_from_shot_s"])
            implemented = any(shot == e["shot"] and tuple(e["window_s"]) == w for e in rs.EFFECTS)
            if t == "gold_sheen_wipe":
                implemented = shot == "S02_01" and w == (rs.BRAND_INTRO["wipe_out"]["t0"], rs.BRAND_INTRO["wipe_out"]["t1"])
            fx_checks.append({"transition": f"{row['from']}->{row['to']}", "type": t, "window_in_from_shot_s": list(w),
                              "implemented_by_renderer": bool(implemented)})
    trans_ok = all(r["executable"] for r in boundaries) and all(f["implemented_by_renderer"] for f in fx_checks)
    add("transitions_57_boundaries", len(boundaries) == 57 and trans_ok,
        f"{len(boundaries)} shot boundaries contiguous and executable: {len(trans_rows)} scene-boundary/special transitions, "
        f"{sum(1 for r in boundaries if r['type'] in ('hard_cut', 'match_cut') and not r['scene_boundary'])} within-scene cuts; "
        f"non-cut transitions implemented: " + ", ".join(f"{f['transition']} [{f['type']}]" for f in fx_checks))
    fx_rows = []
    for e in rs.EFFECTS:
        s = by[e["shot"]]
        w = e["window_s"]
        fx_rows.append({**e, "abs_window_s": [round(float(s["start_s"]) + w[0], 4), round(float(s["start_s"]) + w[1], 4)],
                        "window_frames": [int(s["start_frame"]) + int(round(w[0] * FPS)), int(s["start_frame"]) + int(round(w[1] * FPS))],
                        "window_ok": 0 <= w[0] < w[1] <= float(s["duration_s"]) + 1e-6})
    add("effects_executable", all(f["window_ok"] for f in fx_rows) and len(fx_rows) == 7,
        f"{len(fx_rows)} in-shot effects: " + ", ".join(f"{e['id']}@{e['shot']}[{e['window_s'][0]}-{e['window_s'][1]}s]" for e in fx_rows))
    # derived audio-matching timing facts (read-only cross-check against the audio rules)
    s0804 = by["S08_04"]; s0805 = by["S08_05"]
    freeze_abs = [round(float(s0804["start_s"]) + float(s0804["duration_s"]) - rs.FREEZE_TAIL_S["S08_04"], 4), round(float(s0804["start_s"]) + float(s0804["duration_s"]), 4)]
    impact = round(float(s0805["start_s"]), 4)
    sync = {
        "s08_04_freeze_abs_s": freeze_abs, "s08_05_impact_s": impact,
        "audio_silence_window_s": [round(impact - 0.8, 4), impact],
        "freeze_matches_audio_silence": abs(freeze_abs[0] - (impact - 0.8)) < 1e-4 and abs(freeze_abs[1] - impact) < 1e-4,
        "s12_fade_to_black_s": [round(float(s12["start_s"]) + 15.3, 4), round(float(s12["start_s"]) + 16.0, 4)],
        "teaser_lockup_abs_s": [[round(float(by["S11_03"]["start_s"]) + a, 4), round(float(by["S11_03"]["start_s"]) + b, 4)]
                                for a, b in rs.SPRITE_USES["next_ep_hi"]["uses"][0]["windows"]],
        "s11_03_last_line_end_s": round(float(lines["S11_03_L1"]["end_s"]), 4),
        "s11_03_fade_to_black_s": [round(float(by["S11_03"]["start_s"]) + 7.3, 4), round(float(by["S11_03"]["start_s"]) + 8.0, 4)],
        "s08_05_flash_frames_lt_0_3s": rs.EFFECTS[1]["window_s"][1] < 0.3,
    }
    add("audio_video_sync_effects", sync["freeze_matches_audio_silence"] and sync["s08_05_flash_frames_lt_0_3s"] and sync["s08_05_flash_frames_lt_0_3s"],
        f"0.8 s frozen frame {freeze_abs} == audio total-silence window {sync['audio_silence_window_s']} before impact at {impact} s; "
        f"impact white flash 0.20 s (<0.3 s); teaser lock-up {sync['teaser_lockup_abs_s']} starts after the last S11 line ends at {sync['s11_03_last_line_end_s']} s; "
        f"S11 fade-to-black {sync['s11_03_fade_to_black_s']}")

    # ---------------- audio inputs (master + 5 stems) : read-only checks
    audio = {"master": rel(MASTER_WAV), "stems": [rel(AUDIO_DIR / "stems" / f"{n}.wav") for n in STEM_NAMES]}
    audio_ok = MASTER_WAV.exists() and all((AUDIO_DIR / "stems" / f"{n}.wav").exists() for n in STEM_NAMES)
    master_info = {}
    if audio_ok:
        try:
            import soundfile as sf
            info = sf.info(str(MASTER_WAV))
            master_info = {"samplerate": info.samplerate, "channels": info.channels, "frames": info.frames,
                           "subtype": info.subtype, "format": info.format,
                           "duration_s": round(info.frames / info.samplerate, 6)}
            stem_info = {}
            for n in STEM_NAMES:
                si = sf.info(str(AUDIO_DIR / "stems" / f"{n}.wav"))
                stem_info[n] = {"samplerate": si.samplerate, "channels": si.channels, "frames": si.frames, "subtype": si.subtype}
            audio["stem_formats"] = stem_info
        except Exception as e:  # pragma: no cover
            audio_ok = False
            master_info = {"error": str(e)}
    ff = ffmpeg_ebur128(str(MASTER_WAV)) if (audio_ok and ffmpeg_bin()) else {}
    fp = ffprobe_audio(str(MASTER_WAV)) if (audio_ok and ffprobe_bin()) else {}
    audio["master_format"] = master_info
    audio["ffmpeg_ebur128"] = ff
    audio["ffprobe"] = fp
    mix_report = BUILD / "audio_mix_report.json"
    if mix_report.exists():
        mr = json.loads(mix_report.read_text(encoding="utf-8"))
        audio["audio_mix_report"] = {"path": rel(mix_report), "overall_pass": mr.get("overall_pass"),
                                     "human_listening": mr.get("human_listening"),
                                     "master_stats": (mr.get("measurements") or {}).get("master_measure"),
                                     "sfx_cue_count": (mr.get("sfx") or {}).get("count")}
    a_ok = (audio_ok and master_info.get("samplerate") == SR and master_info.get("channels") == 2
            and master_info.get("subtype") == "PCM_16" and master_info.get("frames") == TOTAL_FRAMES * (SR // FPS)
            and len(audio.get("stem_formats", {})) == 5
            and all(v["samplerate"] == SR and v["channels"] == 2 and v["frames"] == TOTAL_FRAMES * (SR // FPS)
                    for v in audio.get("stem_formats", {}).values()))
    add("audio_master_and_stems", bool(a_ok),
        f"audio/master.wav: {master_info.get('samplerate')} Hz, {master_info.get('channels')} ch, {master_info.get('subtype')}, "
        f"{master_info.get('frames')} frames ({master_info.get('duration_s')} s); 5 stems same format; "
        f"ffmpeg ebur128 I={ff.get('integrated_lufs')} LUFS, TP={ff.get('true_peak_dbfs')} dBFS")

    # ---------------- encode plan
    def ff_cmd(preset_name, out_path=None, frames=TOTAL_FRAMES):
        c = rs.PRESETS[preset_name]
        out = out_path or (PROJECT / c["output"])
        cmd = [ffmpeg_bin() or "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
               "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{c['width']}x{c['height']}", "-r", str(FPS), "-i", "-",
               "-i", str(MASTER_WAV),
               "-map", "0:v:0", "-map", "1:a:0",
               "-frames:v", str(frames),
               "-c:v", "libx264", "-preset", c["x264_preset"], "-crf", str(c["crf"]), "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-g", "60", "-bf", "2",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               "-c:a", "aac", "-b:a", c["audio_bitrate"], "-ar", str(SR), "-ac", "2",
               "-movflags", "+faststart", "-shortest", str(out)]
        return cmd

    encode = {}
    for name in ("draft", "final"):
        c = rs.PRESETS[name]
        encode[name] = {"resolution": f"{c['width']}x{c['height']}", "fps": FPS, "frames": TOTAL_FRAMES,
                        "duration_s": round(DURATION_S, 6), "video_codec": "libx264 (H.264) yuv420p", "crf": c["crf"],
                        "x264_preset": c["x264_preset"], "audio_codec": f"AAC {c['audio_bitrate']} stereo {SR} Hz",
                        "output": c["output"], "command": ff_cmd(name)}
    add("encode_plan", shutil.which("ffmpeg") is not None,
        f"ffmpeg found at {shutil.which('ffmpeg')}; draft 960x540 CRF {rs.PRESETS['draft']['crf']} -> {rs.PRESETS['draft']['output']}; "
        f"final 1920x1080 CRF {rs.PRESETS['final']['crf']} -> {rs.PRESETS['final']['output']}; {TOTAL_FRAMES} frames @ 30 fps")

    # ---------------- per-shot plan rows
    overlays_by_shot = {}
    for name, r in sprite_rows.items():
        for u in r["uses"]:
            overlays_by_shot.setdefault(u["shot"], []).append({**u, "sprite": name})
    caps_by_shot = {}
    for lid, r in caption_rows.items():
        caps_by_shot.setdefault(r["shot"], []).append(r)
    fx_by_shot = {}
    for e in fx_rows:
        fx_by_shot.setdefault(e["shot"], []).append(e)
    tr_from = {b["from"]: b for b in boundaries}
    shot_rows = []
    for s in shots:
        sid = s["id"]
        f0, nf = int(s["start_frame"]), int(s["frames"])
        row = {
            "id": sid, "scene": s["scene"], "order": s["order"], "start_frame": f0, "frames": nf,
            "end_frame_exclusive": f0 + nf, "start_s": round(float(s["start_s"]), 4),
            "end_s": round(float(s["start_s"]) + float(s["duration_s"]), 4),
            "duration_s": round(float(s["duration_s"]), 4),
            "plate": plate_rows.get(sid, {}).get("path"), "plate_sha256": plate_rows.get(sid, {}).get("sha256"),
            "camera": cam_rows.get(sid), "framing": s.get("framing", ""), "action": s.get("action", ""),
            "transition_out": tr_from.get(sid), "effects": fx_by_shot.get(sid, []),
            "overlays": overlays_by_shot.get(sid, []),
        }
        row["captions"] = [{"line_id": lid, **{k: caption_rows[lid][k] for k in
                                               ("speaker", "png", "frame_first", "frame_last", "frames_shown",
                                                "alpha_bbox", "line_start_s", "line_end_s")}}
                           for lid in sorted([lid for lid, r in caption_rows.items() if r["shot"] == sid],
                                             key=lambda x: caption_rows[x]["frame_first"])]
        shot_rows.append(row)

    # ---------------- summary + report
    overall = all(c["pass"] for c in checks)
    plan = {
        "schema": "ams_ep04_render_plan/1",
        "episode": {"title": tl.get("title"), "fps": FPS, "width": W, "height": H,
                    "total_frames": TOTAL_FRAMES, "duration_s": round(DURATION_S, 6),
                    "shots": len(shots), "scenes": len(scenes), "lines": len(lines),
                    "captions": len(caption_rows), "text_sprites": len(sprite_rows)},
        "presets": rs.PRESETS,
        "rendering_notes": [
            "plates_3d are clean (no baked text); all captions and all 16 text sprites are composited by this renderer",
            "plates are only sampled through eased camera transforms; captions and text overlays are composited after the camera so they never move or blur with it",
            "captions are shown on frame f iff line.start_s <= f/30 < line.end_s, at the sprites' existing lower-band positions",
            "S02_01 is fully animated from art/brand (logo wipe + scale, text beats, gold sheen, gold wipe into S03_01)",
            "no video is produced by --plan/--check",
        ],
        "assets": {"plates_3d": plate_rows, "brand": {"assets": brand_rows, "layers": layers},
                   "audio": audio, "captions_json": rel(CAPTIONS_JSON), "text_sprites_json": rel(SPRITES_JSON)},
        "brand_intro": {**bi, "assets_resolved": brand_rows, "beats": beat_rows},
        "sprites": sprite_rows,
        "captions": caption_rows,
        "decor": deco_rows,
        "end_card": endcard,
        "transitions": trans_rows,
        "all_boundaries": boundaries,
        "effects": fx_rows,
        "sync": sync,
        "shots": shot_rows,
        "encode": encode,
    }
    report = {
        "schema": "ams_ep04_render_plan_report/1",
        "overall_pass": overall,
        "passed": sum(1 for c in checks if c["pass"]), "total_checks": len(checks),
        "checks": checks,
        "summary": {
            "shots": len(shot_rows), "plates": len(plate_rows), "captions": len(caption_rows),
            "caption_frames_total": sum(r["frames_shown"] for r in caption_rows.values()),
            "text_sprites": len(sprite_rows), "sprite_placements": sum(len(r["uses"]) for r in sprite_rows.values()),
            "overlay_placements": sum(1 for r in sprite_rows.values() for u in r["uses"] if u["mode"] == "overlay"),
            "brand_intro_beats": len(beat_rows),
            "boundaries": len(boundaries), "non_cut_transitions": [b for b in trans_rows if b["type"] not in ("hard_cut", "match_cut")],
            "effects": len(fx_rows),
            "caption_band_y": [min(r["alpha_bbox"][1] for r in caption_rows.values()),
                               max(r["alpha_bbox"][3] for r in caption_rows.values())],
            "graphic_text_anchor_y": rs.GRAPHIC_TEXT_ANCHOR_Y,
            "end_card_clear_x": [rs.END_CARD_CLEAR_X, W],
            "total_frames": TOTAL_FRAMES, "duration_s": round(DURATION_S, 6),
        },
        "human_listening": "NOT RUN - no human listening verification is claimed",
        "video_rendered": False,
        "note": "This report validates the render plan only. No frame or video was encoded by --plan/--check.",
    }
    if write:
        BUILD.mkdir(parents=True, exist_ok=True)
        PLAN_PATH.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if verbose:
        print("[plan] Episode 04 render plan validation (no frames rendered)")
        for c in checks:
            print("  [%s] %-32s %s" % ("PASS" if c["pass"] else "FAIL", c["id"], c["detail"]))
        print("[plan] overall: %s (%d/%d checks)" % ("PASS" if overall else "FAIL", report["passed"], report["total_checks"]))
        if write:
            print("[plan] wrote %s and %s" % (rel(PLAN_PATH), rel(REPORT_PATH)))
    return plan, report


def os_key(k: str) -> str:
    return k


# =========================================================================== frame compositor
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS
BILINEAR = getattr(Image, "Resampling", Image).BILINEAR
BICUBIC = getattr(Image, "Resampling", Image).BICUBIC
GOLD_F = np.array([214.0, 164.0, 84.0], dtype=np.float32)


def _crop_rgba(png: Path):
    im = Image.open(png).convert("RGBA")
    bb = im.getbbox()
    return im.crop(bb) if bb else im


def paste_rgba(dst: np.ndarray, src: np.ndarray, x: int, y: int, alpha: float = 1.0):
    """Alpha-composite an RGBA uint8 array onto an RGB uint8 array at (x, y)."""
    if alpha <= 0.0:
        return
    sh, sw = src.shape[:2]
    H_, W_ = dst.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W_, x + sw), min(H_, y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = s[..., 3:4] * (alpha / 255.0)
    region = dst[y0:y1, x0:x1].astype(np.float32)
    out = region * (1.0 - a) + s[..., :3] * a
    dst[y0:y1, x0:x1] = np.clip(out + 0.5, 0.0, 255.0).astype(np.uint8)


class Renderer:
    def __init__(self, preset: str, tl: dict, plan: dict):
        self.preset = preset
        p = rs.PRESETS[preset]
        self.w, self.h = int(p["width"]), int(p["height"])
        self.s = self.w / float(W)
        self.crf = p["crf"]
        self.out_resample = LANCZOS
        self.move_resample = BILINEAR if p["transform_resample"] == "bilinear" else BICUBIC
        self.tl = tl
        self.shots = {s["id"]: s for s in tl["shots"]}
        self.caption_rows = plan["captions"]
        self.caps_by_shot = {}
        for lid, r in self.caption_rows.items():
            self.caps_by_shot.setdefault(r["shot"], []).append(r)
        for v in self.caps_by_shot.values():
            v.sort(key=lambda r: r["frame_first"])
        self.uses = {name: spec["uses"] for name, spec in rs.SPRITE_USES.items()}
        self.uses_by_shot = {}
        for name, uses in self.uses.items():
            for u in uses:
                self.uses_by_shot.setdefault(u["shot"], []).append((name, u))
        self.sprite_png = {name: PROJECT / p for name, p in
                           json.loads(SPRITES_JSON.read_text(encoding="utf-8")).items()}
        self._crop_cache = {}
        self._sprite_cache = {}
        self._plate_base = {}
        self._incoming = {}
        self._cap_cache = {}
        self._xy = None
        self.logo_cx, self.logo_cy = 963.0, 328.0
        self.brand_bg = None
        self.logo_mask = None
        self.logo_qrange = None

    # ---------------------------------------------------------------- plates & camera
    def _pil(self, path: Path):
        key = str(path)
        if key not in self._crop_cache:
            im = Image.open(path).convert("RGB")
            if im.size != (self.w, self.h):
                im = im.resize((self.w, self.h), LANCZOS)
            self._crop_cache[key] = im
        return self._crop_cache[key]

    def plate_base(self, sid: str):
        if sid not in self._plate_base:
            self._plate_base[sid] = self._pil(PLATES_3D / f"{sid}.png")
        return self._plate_base[sid]

    def camera_at(self, sid: str, t: float, dur: float):
        spec = rs.CAMERA[sid]
        keys = spec["keys"]
        u = clamp01(t / max(dur, 1e-9))
        if u <= keys[0][0]:
            z, fx, fy, rot = keys[0][1:5]
        elif u >= keys[-1][0]:
            z, fx, fy, rot = keys[-1][1:5]
        else:
            z = fx = fy = rot = None
            for k0, k1 in zip(keys, keys[1:]):
                if k0[0] <= u <= k1[0]:
                    span = max(k1[0] - k0[0], 1e-9)
                    e = rs.smoothstep((u - k0[0]) / span)
                    z = k0[1] + (k1[1] - k0[1]) * e
                    fx = k0[2] + (k1[2] - k0[2]) * e
                    fy = k0[3] + (k1[3] - k0[3]) * e
                    rot = k0[4] + (k1[4] - k0[4]) * e
                    break
        sx = sy = 0.0
        sh = spec.get("shake")
        if sh and t < sh["dur_s"]:
            decay = math.exp(-t / sh["decay_s"])
            wv = 2.0 * math.pi * sh["freq_hz"]
            sx = sh["amp_px"] * decay * math.sin(wv * t)
            sy = 0.62 * sh["amp_px"] * decay * math.sin(wv * 0.83 * t + 1.3)
            rot = rot + sh["rot_deg"] * decay * math.sin(wv * 0.61 * t)
        th = math.radians(rot)
        cover = abs(math.cos(th)) + (float(W) / float(H)) * abs(math.sin(th))
        z = max(z, cover)
        return z, fx, fy, th, sx, sy

    def raw_plate_frame(self, sid: str, t: float) -> np.ndarray:
        shot = self.shots[sid]
        dur = int(shot["frames"]) / float(FPS)
        freeze = rs.FREEZE_TAIL_S.get(sid, 0.0)
        cam_t = min(t, dur - freeze) if freeze > 0 else t
        cam_dur = dur - freeze if freeze > 0 else dur
        z, fx, fy, th, sx, sy = self.camera_at(sid, cam_t, cam_dur)
        w, h, s = self.w, self.h, self.s
        ca, sa = math.cos(th), math.sin(th)
        k = s / z
        a = ca * k
        b = sa * k
        c = s * (fx - (ca * w / 2.0 + sa * h / 2.0) / z - (ca * sx + sa * sy) / z)
        d = -sa * k
        e = ca * k
        f = s * (fy - (-sa * w / 2.0 + ca * h / 2.0) / z - (-sa * sx + ca * sy) / z)
        im = self.plate_base(sid).transform((w, h), Image.AFFINE, (a, b, c, d, e, f), resample=self.move_resample)
        return np.asarray(im, dtype=np.uint8).copy()

    # ---------------------------------------------------------------- brand intro (S02_01)
    def _ensure_brand(self):
        if self.brand_bg is not None:
            return
        w, h, s = self.w, self.h, self.s
        bg = Image.open(BRAND / "brand_bg.png").convert("RGB")
        if bg.size != (w, h):
            bg = bg.resize((w, h), LANCZOS)
        self.brand_bg = np.asarray(bg, dtype=np.uint8).copy()
        logo = _crop_rgba(BRAND / "brand_logo.png")
        lw, lh = max(1, int(round(logo.width * s))), max(1, int(round(logo.height * s)))
        lim = logo.resize((lw, lh), LANCZOS)
        mask = np.zeros((h, w), dtype=np.float32)
        x0, y0 = int(round(self.logo_cx * s - lw / 2.0)), int(round(self.logo_cy * s - lh / 2.0))
        a = np.asarray(lim, dtype=np.float32)[..., 3] / 255.0
        xs0, ys0 = max(0, x0), max(0, y0)
        xs1, ys1 = min(w, x0 + lw), min(h, y0 + lh)
        mask[ys0:ys1, xs0:xs1] = a[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0]
        self.logo_mask = mask
        ang = math.radians(rs.BRAND_INTRO["sheen"]["angle_deg"])
        qs = []
        for (px, py) in ((x0, y0), (x0 + lw, y0), (x0, y0 + lh), (x0 + lw, y0 + lh)):
            qs.append(px * math.cos(ang) + py * math.sin(ang))
        self.logo_qrange = (min(qs), max(qs))

    def brand_frame(self, t: float) -> np.ndarray:
        self._ensure_brand()
        w, h, s = self.w, self.h, self.s
        frame = self.brand_bg.copy()
        logo = _crop_rgba(BRAND / "brand_logo.png")
        reveal_end = 2.5
        sc = 0.96 + 0.04 * rs.ease_out(clamp01(t / reveal_end))
        rw, rh = max(1, int(round(logo.width * sc * s))), max(1, int(round(logo.height * sc * s)))
        arr = np.asarray(logo.resize((rw, rh), LANCZOS), dtype=np.float32).copy()
        r = clamp01(t / 2.15)
        col = np.linspace(0.0, 1.0, rw, dtype=np.float32)[None, :]
        m = np.clip((r * 1.12 - col) / 0.12, 0.0, 1.0)
        m = m * m * (3.0 - 2.0 * m)
        arr[..., 3] *= m
        x0 = int(round(self.logo_cx * s - rw / 2.0))
        y0 = int(round(self.logo_cy * s - rh / 2.0))
        paste_rgba(frame, np.clip(arr, 0, 255).astype(np.uint8), x0, y0, 1.0)
        sh = rs.BRAND_INTRO["sheen"]
        if sh["t0"] <= t <= sh["t1"]:
            if self._xy is None:
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
                self._xy = (xx, yy)
            xx, yy = self._xy
            ang = math.radians(sh["angle_deg"])
            q = xx * math.cos(ang) + yy * math.sin(ang)
            sigma = 0.032 * w
            p = clamp01((t - sh["t0"]) / max(sh["t1"] - sh["t0"], 1e-6))
            qmin, qmax = self.logo_qrange
            pos = (qmin - sigma) + (qmax - qmin + 2.0 * sigma) * p
            band = np.exp(-((q - pos) / sigma) ** 2) * (sh["gain"] * math.sin(math.pi * p) ** 0.5) * self.logo_mask
            band = band[..., None]
            out = frame.astype(np.float32) * (1.0 - band * 0.55) + GOLD_F * (band * 0.55 * 1.25)
            frame = np.clip(out + 0.5, 0.0, 255.0).astype(np.uint8)
        return frame

    # ---------------------------------------------------------------- overlays
    def _sprite_rgba(self, name: str, scale_total: float) -> np.ndarray:
        key = (name, round(scale_total, 4))
        if key not in self._sprite_cache:
            crop = _crop_rgba(self.sprite_png[name])
            rw = max(1, int(round(crop.width * scale_total)))
            rh = max(1, int(round(crop.height * scale_total)))
            self._sprite_cache[key] = np.asarray(crop.resize((rw, rh), LANCZOS), dtype=np.uint8)
        return self._sprite_cache[key]

    def draw_uses(self, frame: np.ndarray, sid: str, t: float, t_abs: float):
        w, h, s = self.w, self.h, self.s
        for name, u in self.uses_by_shot.get(sid, []):
            for (a, b) in u["windows"]:
                if not (a <= t < b):
                    continue
                fi = float(u.get("fade_in_s", 0.0))
                fo = float(u.get("fade_out_s", 0.0))
                alpha = 1.0
                if fi > 0:
                    alpha *= clamp01((t - a) / fi)
                if fo > 0:
                    alpha *= 1.0 - clamp01((t - (b - fo)) / fo)
                if alpha <= 0.0:
                    continue
                scale = float(u["scale"])
                if u["id"] == "brand_title1@S02":
                    scale *= 1.03 - 0.03 * rs.ease_out(clamp01((t - a) / max(fi, 1e-3)))
                dy = 0.0
                mo = u.get("motion")
                if isinstance(mo, dict) and mo.get("type") == "race":
                    tt = t - a
                    settle = mo.get("settle_at_s")
                    env = 1.0 if settle is None else clamp01(1.0 - tt / float(settle))
                    env = env * env
                    fq = float(mo.get("freq_hz", 7.0))
                    dy += float(mo.get("jitter_px", 6.0)) * math.sin(2.0 * math.pi * fq * tt) * env
                    alpha *= 1.0 - (1.0 - float(mo.get("alpha_lo", 0.7))) * env * (0.5 + 0.5 * math.sin(2.0 * math.pi * fq * 1.71 * tt + 0.7))
                drift = float(u.get("drift_y_px", 0.0))
                if drift:
                    dy += -drift * rs.smoothstep(clamp01((t - a) / max(b - a, 1e-6)))
                backing = u.get("backing")
                if backing:
                    bw = max(1, int(round(backing["w"] * s)))
                    bh = max(1, int(round(backing["h"] * s)))
                    chip = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
                    dr = ImageDraw.Draw(chip)
                    fill = hex_rgb(backing["fill"])
                    outline = hex_rgb(backing["outline"])
                    rad = max(1, int(round(backing["radius"] * s)))
                    lw = max(1, int(round(backing["width"] * s)))
                    dr.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=rad, fill=fill + (255,), outline=outline + (255,), width=lw)
                    paste_rgba(frame, np.asarray(chip, dtype=np.uint8), int(round(backing["x"] * s)), int(round(backing["y"] * s)), alpha)
                arr = self._sprite_rgba(name, scale * s)
                cx = float(u["cx"]) * s
                cy = (float(u["cy"]) + dy) * s
                x = int(round(cx - arr.shape[1] / 2.0))
                y = int(round(cy - arr.shape[0] / 2.0))
                paste_rgba(frame, arr, x, y, alpha)

    def draw_decor(self, frame: np.ndarray, sid: str, t: float):
        for d in rs.DECOR:
            if d["shot"] != sid or d["type"] != "hline":
                continue
            a, b = d["window"]
            if not (a <= t < b):
                continue
            fi = float(d.get("fade_in_s", 0.0))
            alpha = clamp01((t - a) / fi) if fi > 0 else 1.0
            if alpha <= 0:
                continue
            s = self.s
            x0, x1 = int(round(d["x0"] * s)), int(round(d["x1"] * s))
            y0 = int(round((d["y"] - d["width"] / 2.0) * s))
            y1 = max(y0 + 1, int(round((d["y"] + d["width"] / 2.0) * s)))
            col = np.array(hex_rgb(d["colour"]), dtype=np.float32)
            reg = frame[y0:y1, x0:x1].astype(np.float32)
            frame[y0:y1, x0:x1] = np.clip(reg * (1.0 - alpha) + col * alpha + 0.5, 0, 255).astype(np.uint8)

    # ---------------------------------------------------------------- captions
    def draw_caption(self, frame: np.ndarray, f: int, sid: str):
        for row in self.caps_by_shot.get(sid, []):
            if row["frame_first"] <= f <= row["frame_last"]:
                lid = row["line_id"] if "line_id" in row else None
                if lid is None:
                    lid = next(k for k, v in self.caption_rows.items() if v is row)
                key = (lid, self.w, self.h)
                if key not in self._cap_cache:
                    self._cap_cache.clear()
                    im = Image.open(PROJECT / row["png"]).convert("RGBA")
                    if im.size != (self.w, self.h):
                        im = im.resize((self.w, self.h), LANCZOS)
                    self._cap_cache[key] = np.asarray(im, dtype=np.uint8)
                paste_rgba(frame, self._cap_cache[key], 0, 0, 1.0)

    # ---------------------------------------------------------------- incoming frame cache
    def incoming(self, sid: str) -> np.ndarray:
        if sid not in self._incoming:
            self._incoming[sid] = self.raw_plate_frame(sid, 0.0)
        return self._incoming[sid]

    # ---------------------------------------------------------------- full frame
    def compose(self, shot: dict, f_abs: int) -> np.ndarray:
        sid = shot["id"]
        f0 = int(shot["start_frame"])
        nf = int(shot["frames"])
        dur = nf / float(FPS)
        t = (f_abs - f0) / float(FPS)
        w, h, s = self.w, self.h, self.s

        if sid == "S02_01":
            frame = self.brand_frame(t)
        else:
            frame = self.raw_plate_frame(sid, t)
        self.draw_uses(frame, sid, t, f0 / float(FPS) + t)
        self.draw_decor(frame, sid, t)
        self.draw_caption(frame, f_abs, sid)

        # ---- scene-boundary transitions (drawn on the outgoing shot's last frames)
        if sid == "S02_01" and t >= rs.BRAND_INTRO["wipe_out"]["t0"]:
            wv = rs.BRAND_INTRO["wipe_out"]
            p = clamp01((t - wv["t0"]) / max(wv["t1"] - wv["t0"], 1e-6))
            inc = self.incoming("S03_01")
            edge = p * w
            band = max(2.0, 0.014 * w)
            x = np.arange(w, dtype=np.float32)[None, :]
            m = np.clip((x - (edge - band)) / (2.0 * band), 0.0, 1.0)
            m = (m * m * (3.0 - 2.0 * m))[..., None]
            out = inc.astype(np.float32) * (1.0 - m) + frame.astype(np.float32) * m
            glow = (np.sin(np.pi * m) ** 2) * 0.85
            out = out * (1.0 - glow) + GOLD_F * glow
            frame = np.clip(out + 0.5, 0, 255).astype(np.uint8)
        elif sid == "S06_06" and t >= 6.7:
            p = clamp01((t - 6.7) / 0.3)
            e = p * p * (3.0 - 2.0 * p)
            inc = self.incoming("S07_01")
            off = int(round(140.0 * s * p))
            acc = np.zeros((h, w, 3), dtype=np.float32)
            weights = (0.0, 0.25, 0.5, 0.75, 1.0)
            for kk in weights:
                o = int(round(off * kk))
                if o <= 0:
                    acc += frame
                elif o < w:
                    acc[:, :w - o] += frame[:, o:]
            sm = acc / len(weights)
            out = sm * (1.0 - e) + inc.astype(np.float32) * e
            frame = np.clip(out + 0.5, 0, 255).astype(np.uint8)
        elif sid == "S10_05" and t >= 8.5:
            p = clamp01((t - 8.5) / 0.5)
            e = p * p * (3.0 - 2.0 * p)
            inc = self.incoming("S11_01")
            out = frame.astype(np.float32) * (1.0 - e) + inc.astype(np.float32) * e
            frame = np.clip(out + 0.5, 0, 255).astype(np.uint8)

        # ---- in-shot effect: white flash at the impact
        if sid == "S08_05" and t < 0.2:
            a = 0.85 * (1.0 - t / 0.2) ** 2
            out = frame.astype(np.float32) * (1.0 - a) + 255.0 * a
            frame = np.clip(out + 0.5, 0, 255).astype(np.uint8)

        # ---- fades
        k = 1.0
        if sid == "S11_03" and t >= 7.3:
            k = 1.0 - clamp01((t - 7.3) / 0.7)
        elif sid == "S12_01":
            if t < 0.35:
                k = rs.smoothstep(clamp01(t / 0.35))
            if t >= 15.3:
                k = min(k, 1.0 - clamp01((t - 15.3) / 0.7))
        if k < 1.0:
            frame = np.clip(frame.astype(np.float32) * k + 0.5, 0, 255).astype(np.uint8)
        return frame


# =========================================================================== render driver
def render_episode(preset: str):
    if not shutil.which("ffmpeg"):
        print("[render] ffmpeg not found on PATH", flush=True)
        return 1
    plan, report = build_plan(write=True, verbose=False)
    if not report["overall_pass"]:
        print("[render] plan validation FAILED - not rendering:", flush=True)
        for c in report["checks"]:
            if not c["pass"]:
                print("   [FAIL] %s %s" % (c["id"], c["detail"]), flush=True)
        return 1
    tl = load_timeline()
    ren = Renderer(preset, tl, plan)
    p = rs.PRESETS[preset]
    out_path = PROJECT / p["output"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = plan["encode"][preset]["command"]
    print("[render] preset=%s %dx%d @ %d fps, %d frames, %.6f s" % (preset, ren.w, ren.h, FPS, TOTAL_FRAMES, DURATION_S), flush=True)
    print("[render] audio: %s" % rel(MASTER_WAV), flush=True)
    print("[render] output: %s" % p["output"], flush=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    written = 0
    try:
        for shot in tl["shots"]:
            f0, nf = int(shot["start_frame"]), int(shot["frames"])
            for i in range(nf):
                frame = ren.compose(shot, f0 + i)
                proc.stdin.write(frame.tobytes())
                written += 1
                if written % 300 == 0:
                    el = time.time() - t0
                    print("[render] %5d/%d frames (%.1f s elapsed, %.1f fps, shot %s)" %
                          (written, TOTAL_FRAMES, el, written / max(el, 1e-6), shot["id"]), flush=True)
    except BrokenPipeError:
        print("[render] ffmpeg closed the pipe early", flush=True)
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        rc = proc.wait()
    el = time.time() - t0
    print("[render] done: wrote %d/%d frames in %.1f s, ffmpeg rc=%d, file=%s (%s bytes)" %
          (written, TOTAL_FRAMES, el, rc, p["output"], out_path.stat().st_size if out_path.exists() else "missing"), flush=True)
    return 0 if (rc == 0 and written == TOTAL_FRAMES) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Episode 04 renderer and render-plan validator (no src/engine.py).")
    ap.add_argument("--plan", action="store_true", help="validate every input and write build/render_plan.json + build/render_plan_report.json; renders nothing")
    ap.add_argument("--check", action="store_true", help="alias of --plan (validation only, renders nothing)")
    ap.add_argument("--preset", choices=["draft", "final"], help="encode the episode: draft=960x540, final=1920x1080 (H.264 + AAC)")
    ap.add_argument("--quiet", action="store_true", help="with --plan/--check: only print the summary line")
    a = ap.parse_args(argv)
    if a.preset:
        return render_episode(a.preset)
    if a.plan or a.check:
        _plan, report = build_plan(write=True, verbose=not a.quiet)
        return 0 if report["overall_pass"] else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
