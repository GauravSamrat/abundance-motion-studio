"""Build Episode 02 assets and project files (no video encoding here).

Stages (default: all):
  art       draw new Episode 02 art into art/ep02 (never touches Ep01)
  text      measure + render Devanagari text sprites via headless Chrome
  narration synthesise one Supertonic 3 WAV per segment (cached)
  audio     build music / ambience / sfx stems
  project   write timeline.json, ams_project_draft.json, ams_project_final.json, PLAN.md

Usage:
  python make_episode.py [--stage all] [--force-art] [--force-narration]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "ep02lib"))

from assets import AssetResolver, AssetError  # noqa: E402
from config import (ART_DIR, ASSETS_DIR, DEFAULT_PAUSE, DEFAULT_SPEED, EP01_DIR, FPS,  # noqa: E402
                    FRAMES_DIR, H, HELPERS_DIR, NARRATION_LEAD, PREVIEWS_DIR, PROJECT_DIR,
                    REPO_ROOT, TEXT_DIR, VOICE, W, load_manifest, load_timeline,
                    rel_to_root, validate_asset_references)
from narration import narrate, say_map  # noqa: E402

TEXT_IMG_DIR = ASSETS_DIR / "text"
SHOT_BG_DIR = ASSETS_DIR / "shots"
TTS_TEXT_OVERRIDE = {
    "t00": "एच. जी. वेल्स की पुस्तक। टाइम मशीन। एक सरल हिंदी रूपांतरण।",
}
# per-shot music / ambience levels (0..1) before stem synthesis
SECTION_MIX = {
    "intro": {"music": 0.75, "amb": 0.80},
    "S1": {"music": 0.85, "amb": 0.85},
    "S2": {"music": 0.70, "amb": 0.50},
    "S3": {"music": 0.75, "amb": 0.50},
    "S4": {"music": 0.55, "amb": 0.75},
    "S5": {"music": 0.80, "amb": 0.90},
    "END": {"music": 0.70, "amb": 0.35},
}
SFX_CUES = {
    "b00": [("swell", 0.05)],
    "t00": [("page", 0.15)],
    "S1_05": [("chime", 0.2)],
    "S2_07": [("tick", 0.3), ("tick", 0.65), ("tick", 1.0)],
    "S3_02": [("pencil", 0.6)],
    "S5_04": [("creak", 0.45)],
    "S5_05": [("shimmer", 0.4)],
    "END_04": [("rustle", 1.2), ("ring", 2.6)],
}
INTRO_SPECS = {
    "b00": {"lead": 0.2, "hold": 2.0, "speed": 1.1, "voice": VOICE, "text": "Abundance Future\nप्रस्तुत करता है", "say": ""},
    "t00": {"lead": 0.3, "hold": 0.7, "speed": 1.1, "voice": VOICE,
            "text": "एच. जी. वेल्स की पुस्तक\n— टाइम मशीन —\nएक सरल हिंदी रूपांतरण",
            "say": TTS_TEXT_OVERRIDE["t00"]},
}
TRANSITION_MAP = {"fade": "fade_black", "dissolve": "dissolve", "cut": None,
                  "slide_left": "slide_left", "slide_right": "slide_right", "zoom": "zoom"}


# ------------------------------------------------------------------ time tokens
def _parse_time(tok, dur: float, wt: dict, ctx: str):
    if isinstance(tok, (int, float)):
        return float(tok)
    if not isinstance(tok, str):
        raise ValueError(f"bad time token {tok!r} in {ctx}")
    if tok == "DUR":
        return float(dur)
    if tok.startswith("f:"):
        return float(tok[2:]) * dur
    if tok.startswith("w:"):
        _, word, off = tok.split(":")
        if word not in wt:
            raise ValueError(f"{ctx}: word {word!r} not spoken in narration (have: {sorted(wt)})")
        return wt[word] + float(off)
    raise ValueError(f"bad time token {tok!r} in {ctx}")


def _resolve_kf(kfs, dur, wt, ctx):
    out = []
    for t, v in kfs:
        tt = min(dur, max(0.0, _parse_time(t, dur, wt, ctx)))
        if isinstance(v, (np.floating, np.integer)):
            v = float(v)
        out.append([round(tt, 4), v])
    out.sort(key=lambda p: p[0])
    return out


# ------------------------------------------------------------------ stage: art
def stage_art(force=False):
    import art_gen
    print("[art] Episode 02 drawings ->", ART_DIR)
    art_gen.generate_art(force=force, verbose=True)


# ------------------------------------------------------------------ stage: narration
def stage_narration(force=False):
    tl = load_timeline()
    items = []
    for sid, spec in INTRO_SPECS.items():
        items.append({"id": sid, "say": spec["say"], "voice": spec["voice"], "speed": spec["speed"]})
    speed = float(tl.get("tts_speed", DEFAULT_SPEED))
    for s in tl["segments"]:
        narr = s.get("narration")
        if not narr:
            continue
        items.append({"id": s["id"], "say": say_map(narr), "voice": VOICE,
                      "speed": float(s.get("speed", speed))})
    return narrate(items, force=force)


# ------------------------------------------------------------------ stage: text + project
def _load_intro_and_segments():
    tl = load_timeline()
    manifest = load_manifest()
    validate_asset_references(tl, manifest)
    segs = {s["id"]: s for s in tl["segments"]}
    return tl, segs


def _shot_list(tl, segs):
    """Ordered shot descriptors: intro b00, t00 + the 33 segments."""
    import visuals
    shots = []
    intro = tl.get("intro", {})
    lines = intro.get("lines", [])
    for sid in ("b00", "t00"):
        spec = INTRO_SPECS[sid]
        shots.append({"id": sid, "kind": "intro", "text": spec["text"], "say": spec["say"],
                      "voice": spec["voice"], "speed": spec["speed"], "lead": spec["lead"],
                      "hold": spec["hold"], "pause": None, "screen": spec["text"],
                      "tvis": visuals.SHOTS[sid]})
    for s in tl["segments"]:
        sid = s["id"]
        shots.append({"id": sid, "kind": "segment", "text": s["screen_text"], "say": say_map(s["narration"] or ""),
                      "voice": VOICE, "speed": float(s.get("speed", tl.get("tts_speed", DEFAULT_SPEED))),
                      "lead": None, "hold": None, "pause": float(s.get("pause_after", DEFAULT_PAUSE)),
                      "screen": s["screen_text"], "tvis": visuals.SHOTS[sid], "seg": s})
    return shots


def _speech_durations(shots, force=False):
    """Reuse cached durations if the narration WAVs and cache exist; synth otherwise."""
    from config import NARRATION_DIR
    cache_path = NARRATION_DIR / "_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    need = []
    out = {}
    for sh in shots:
        say = (sh.get("say") or "").strip()
        if not say:
            out[sh["id"]] = 0.0
            continue
        entry = cache.get(sh["id"])
        wav = NARRATION_DIR / f"{sh['id']}.wav"
        if not force and entry and wav.exists() and entry.get("say") == say:
            out[sh["id"]] = float(entry["speech"])
        else:
            need.append(sh)
    if need:
        res = narrate([{"id": sh["id"], "say": sh["say"], "voice": sh["voice"], "speed": sh["speed"]} for sh in need], force=force)
        out.update(res)
    return out


def stage_text():
    shots = [s for s in _shot_list(*_load_intro_and_segments())]
    import text as T
    payload = []
    for sh in shots:
        ts = dict(sh["tvis"]["text"])
        payload.append({"id": sh["id"], "text": sh["text"], "size": ts.get("size", 56),
                        "min_size": ts.get("min_size", 44), "max_lines": ts.get("max_lines", 2),
                        "align": ts.get("align", "left")})
    print(f"[text] measuring {len(payload)} text blocks via Chrome...")
    measured = T.measure_shots(payload)
    specs = {}
    for sh in shots:
        sid = sh["id"]
        ts = dict(sh["tvis"]["text"])
        m = measured[sid]
        chunks = m["chunks"]
        n_vis = max(ch["b"] - ch["a"] for ch in chunks)
        if "top" in ts:
            top = int(ts["top"])
        else:
            top = 1465 - (n_vis * m["step"]) // 2
        info = T.render_shot(sid, sh["text"], m, top, TEXT_IMG_DIR,
                             light=bool(ts.get("light", False)), align=ts.get("align", "left"),
                             emphasis=ts.get("emphasis"), colour=ts.get("colour"))
        info["top"] = top
        info["align"] = ts.get("align", "left")
        info["light"] = bool(ts.get("light", False))
        info["mode"] = ts.get("mode", "highlight")
        info["out"] = float(ts.get("out", 0.35))
        specs[sid] = info
        print(f"  {sid}: {m['size']}px, {len(m['lines'])} line(s), {len(chunks)} page(s), {len(info['hi'])} highlight words")
    def ser(v):
        d = {k: v[k] for k in ("size", "step", "top", "n_lines", "mode", "out", "align", "light", "chunks")}
        d["lines"] = [{"path": rel_to_root(x["path"]), "y": x["y"], "h": x["h"], "line": x["line"], "chunk": x["chunk"]} for x in v["lines"]]
        d["hi"] = [{"path": rel_to_root(x["path"]), "x": x["x"], "y": x["y"], "w": x["w"], "h": x["h"],
                    "line": x["line"], "wi": x["wi"], "word": x["word"], "chunk": x["chunk"]} for x in v["hi"]]
        return d
    (ASSETS_DIR / "text_specs.json").write_text(
        json.dumps({sid: ser(v) for sid, v in specs.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    return specs


def load_text_specs():
    raw = json.loads((ASSETS_DIR / "text_specs.json").read_text(encoding="utf-8"))
    specs = {}
    for sid, v in raw.items():
        v = dict(v)
        v["lines"] = [dict(x, path=REPO_ROOT / x["path"]) for x in v["lines"]]
        v["hi"] = [dict(x, path=REPO_ROOT / x["path"]) for x in v["hi"]]
        specs[sid] = v
    return specs


# ------------------------------------------------------------------ stage: project
def _bake_background(sid, vis, resolver: AssetResolver) -> str:
    from PIL import ImageColor
    base = vis["base"]
    if base[0] == "helper":
        img = Image.open(HELPERS_DIR / f"{base[1]}.png").convert("RGBA")
    else:
        _, aid, variant = base
        img = Image.open(resolver.resolve(aid, variant)).convert("RGBA")
    if img.size != (W, H):
        img = img.resize((W, H), Image.LANCZOS)
    for layer in vis.get("static", []):
        spr = Image.open(resolver.resolve(layer["asset"], layer.get("variant"))).convert("RGBA")
        spr = spr.resize((int(layer["w"]), int(layer["h"])), Image.LANCZOS)
        img.alpha_composite(spr, (int(layer["x"]), int(layer["y"])))
    if vis.get("decor") == "split":
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(gl)
        d.line([(540, 310), (540, 950)], fill=(217, 178, 105, 235), width=5)
        d.ellipse((530, 300, 550, 320), fill=(250, 214, 132, 255))
        d.ellipse((530, 940, 550, 960), fill=(250, 214, 132, 255))
        glow = gl.filter(ImageFilter.GaussianBlur(9))
        img.alpha_composite(glow)
        img.alpha_composite(gl)
    # readability scrim in the lower text band
    scrim = Image.open(HELPERS_DIR / "scrim_lower.png").convert("RGBA")
    img.alpha_composite(scrim)
    SHOT_BG_DIR.mkdir(parents=True, exist_ok=True)
    out = SHOT_BG_DIR / f"{sid}_bg.png"
    img.convert("RGB").save(out)
    return rel_to_root(out)


def _elements_for_shot(sh, dur, wt, spec, resolver, finish_time):
    """Return ad_scene elements for one shot (bg, foreground overlays, text)."""
    sid = sh["id"]
    vis = sh["tvis"]["visual"]
    els = []

    def path_of(aid, variant=None):
        return rel_to_root(resolver.resolve(aid, variant))

    cam = vis["camera"]
    cam_kf = {k: _resolve_kf(v, dur, wt, f"{sid}.{k}") for k, v in cam.items()}
    if vis["mode"] == "direct":
        bg = {"kind": "photo", "path": path_of(vis["asset"], vis.get("variant")),
              "x": 0, "y": 0, "width": W, "height": H, "keyframes": cam_kf}
    else:
        bg = {"kind": "photo", "path": _bake_background(sid, vis, resolver),
              "x": 0, "y": 0, "width": W, "height": H, "keyframes": cam_kf}
    if vis.get("grade"):
        bg["grade"] = vis["grade"]
    els.append(bg)

    for spec_fg in sh["tvis"].get("fg", []):
        start = _parse_time(spec_fg.get("start", 0.0), dur, wt, f"{sid}.fg.start")
        end = _parse_time(spec_fg.get("end", "DUR"), dur, wt, f"{sid}.fg.end")
        end = min(end, dur)
        if start >= dur - 0.04 or end - start < 0.04:
            continue
        el = {"kind": "photo", "path": path_of(spec_fg["asset"], spec_fg.get("variant")),
              "x": spec_fg["x"], "y": spec_fg["y"], "width": spec_fg["w"], "height": spec_fg["h"],
              "start": round(start, 3), "end": round(end, 3)}
        if spec_fg.get("in"):
            el["in"] = spec_fg["in"]
        if spec_fg.get("out"):
            el["out"] = spec_fg["out"]
        if spec_fg.get("opacity") is not None:
            el["opacity"] = spec_fg["opacity"]
        if spec_fg.get("grade"):
            el["grade"] = spec_fg["grade"]
        if spec_fg.get("keyframes"):
            el["keyframes"] = {k: _resolve_kf(v, dur, wt, f"{sid}.fg.{k}")
                               for k, v in spec_fg["keyframes"].items()}
        els.append(el)

    # ---- text: base lines + per-word highlights (Ep01 method)
    tspec = sh["tvis"]["text"]
    mode = spec["mode"]
    speech = sh.get("speech", 0.0)
    lead = sh["lead_final"]
    chunks = spec["chunks"]
    n_chunks = len(chunks)

    # word times (character-proportional over measured speech, Ep01 method)
    hi = spec["hi"]
    word_time = {}
    chunk_start = {}
    chunk_end = {}
    if mode == "highlight" and speech > 0 and hi:
        weights = []
        for w in hi:
            base_len = max(1.0, len(w["word"]))
            if w["word"] in ("—", "–"):
                base_len += 0.6
            weights.append(base_len)
        total_w = sum(weights) or 1.0
        cum = 0.0
        for w, wgt in zip(hi, weights):
            word_time[(w["line"], w["wi"])] = lead + speech * cum / total_w
            cum += wgt
        for c in range(n_chunks):
            ts = [word_time[(w["line"], w["wi"])] for w in hi if w["chunk"] == c]
            if ts:
                chunk_start[c] = min(ts)
        first = min(chunk_start.values()) if chunk_start else 0.05
        for c in range(n_chunks):
            chunk_start.setdefault(c, first)
        for c in range(n_chunks):
            nxt = [chunk_start[k] for k in range(c + 1, n_chunks) if k in chunk_start]
            chunk_end[c] = min(nxt) - 0.04 if nxt else dur
    elif mode == "highlight" and hi and not speech:
        # narrated-less fallback (should not happen for highlight shots)
        for c in range(n_chunks):
            chunk_start[c] = 0.05 + c * 1.2
            chunk_end[c] = chunk_start[c] + 1.2
    else:
        # static titles: staggered line reveal, no word overlays
        reveal = [0.15 + i * 0.5 for i in range(len(spec["lines"]))]

    for li in spec["lines"]:
        ln = li["line"]
        c = li["chunk"]
        if mode == "highlight":
            st = max(0.05, chunk_start.get(c, 0.05) - 0.06)
            en = chunk_end.get(c, dur)
            out = 0.3
        else:
            st = reveal[ln] if ln < len(reveal) else 0.15 + ln * 0.5
            en = dur
            out = 0.4
            if sh["id"] == "END_06":
                out = tspec.get("out", 0.9)
        st = min(st, max(0.05, dur - 0.25))
        en = max(en, st + 0.1)
        # fade out of the final line near the absolute end of the shot if requested
        if mode == "static" and sh["id"] == "END_06":
            en = dur
            els.append({"kind": "photo", "path": rel_to_root(li["path"]), "x": 0, "y": li["y"],
                        "width": W, "height": li["h"], "start": round(st, 3), "in": 0.5,
                        "end": round(dur, 3), "out": round(out, 3)})
            continue
        els.append({"kind": "photo", "path": rel_to_root(li["path"]), "x": 0, "y": li["y"],
                    "width": W, "height": li["h"], "start": round(st, 3), "in": 0.35,
                    "end": round(en, 3), "out": round(out, 3)})

    if mode == "highlight" and speech > 0:
        for w in hi:
            t = word_time[(w["line"], w["wi"])]
            c = w["chunk"]
            st = max(0.05, min(t, dur - 0.3))
            en = chunk_end.get(c, dur)
            en = max(min(en, dur), st + 0.08)
            els.append({"kind": "photo", "path": rel_to_root(w["path"]), "x": w["x"], "y": w["y"],
                        "width": w["w"], "height": w["h"], "start": round(st, 3), "in": 0.14,
                        "end": round(en, 3), "out": 0.25})
    return els


def stage_project(text_specs=None, reuse_text=False):
    from config import AUDIO_DIR
    from audio_synth import build_stems
    tl, segs = _load_intro_and_segments()
    shots = _shot_list(tl, segs)
    if text_specs is None:
        if reuse_text and (ASSETS_DIR / "text_specs.json").exists():
            print("[text] reusing assets/text_specs.json")
            text_specs = load_text_specs()
        else:
            text_specs = stage_text()
    speech = _speech_durations(shots)
    resolver = AssetResolver()
    resolver.check_references(tl)

    # ---- durations and global timeline
    for i, sh in enumerate(shots):
        sp = float(speech.get(sh["id"], 0.0))
        sh["speech"] = sp
        if sh["kind"] == "intro":
            lead, hold = sh["lead"], sh["hold"]
            pause = lead + hold
        else:
            pause = sh["pause"]
            if sp > 0:
                lead = min(NARRATION_LEAD, pause * 0.5)
                hold = max(0.0, pause - lead)
            else:
                lead, hold = 0.0, max(pause, 2.3)
        sh["lead_final"] = lead
        dur = math.ceil((lead + sp + hold) * FPS) / FPS
        if sp <= 0 and sh["id"] == "END_06":
            dur = math.ceil(2.3 * FPS) / FPS
        sh["dur"] = round(dur, 6)

    t0 = 0.0
    timeline = []
    for i, sh in enumerate(shots):
        sid = sh["id"]
        dur = sh["dur"]
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        trans = None
        if nxt is not None:
            tr = {"type": "dissolve", "seconds": 0.6} if nxt["kind"] == "intro" else nxt["seg"].get("transition_in", {"type": "cut", "seconds": 0})
            kind = TRANSITION_MAP.get(tr.get("type"))
            if kind and float(tr.get("seconds", 0)) > 0:
                frames = max(2, round(float(tr["seconds"]) * FPS))
                trans = {"type": kind, "duration": round(frames / FPS, 6)}
        sh["start"] = round(t0, 6)
        sh["trans_out"] = trans
        ov = trans["duration"] if trans else 0.0
        t0 = t0 + dur - ov
    total = round(t0, 6)

    # ---- timeline entries for stems
    for sh in shots:
        sid = sh["id"]
        if sid in ("b00", "t00"):
            section = "intro"
        elif sid.startswith("END"):
            section = "END"
        else:
            section = sid.split("_")[0]
        mix = SECTION_MIX[section]
        timeline.append({"id": sid, "section": section, "start": sh["start"], "duration": sh["dur"],
                         "speech": sh["speech"], "lead": sh["lead_final"], "pause": sh["pause"],
                         "text": sh["text"], "music": mix["music"], "amb": mix["amb"],
                         "sfx": SFX_CUES.get(sid, [])})

    # ---- word-level timing helper for at_word tokens
    scenes = []
    for i, sh in enumerate(shots):
        sid = sh["id"]
        dur = sh["dur"]
        spec = text_specs[sid]
        speech_s = sh["speech"]
        lead = sh["lead_final"]
        wt = {}
        if speech_s > 0 and spec["hi"]:
            weights = [max(1.0, len(w["word"])) + (0.6 if w["word"] in ("—", "–") else 0.0) for w in spec["hi"]]
            total_w = sum(weights) or 1.0
            cum = 0.0
            for w, wgt in zip(spec["hi"], weights):
                key = T_norm(w["word"])
                if key not in wt:
                    wt[key] = lead + speech_s * cum / total_w
                cum += wgt
        els = _elements_for_shot(sh, dur, wt, spec, resolver, None)
        scene = {"id": sid, "template": "ad_scene", "duration": round(dur, 4), "elements": els}
        if sh["trans_out"]:
            scene["transition"] = sh["trans_out"]
        scenes.append(scene)

    # ---- stems (needs the timeline entries above)
    print("[audio] synthesising music / ambience / sfx stems...")
    build_stems(timeline, total)

    # ---- audio tracks
    tracks = [{"role": "music", "wav": "audio/music.wav", "gain": 0.5},
              {"role": "sfx", "wav": "audio/ambience.wav", "gain": 0.38},
              {"role": "sfx", "wav": "audio/sfx.wav", "gain": 0.85}]
    for sh in shots:
        if sh["speech"] > 0:
            tracks.append({"role": "narration", "wav": f"audio/narration/{sh['id']}.wav",
                           "start": round(sh["start"] + sh["lead_final"], 4),
                           "processing": {"eq": True, "compression": True, "normalize": True, "limit": True}})

    def make_project(preset, width, height, outname):
        return {
            "uss_version": "0.1",
            "project": {"name": "Abundance Future Ep02 - Samay: Chautha Aayam?", "width": width,
                        "height": height, "fps": FPS, "output": outname},
            "brand": {"background": "#191614", "foreground": "#F4EEDF", "accent": "#D9B269"},
            "scenes": scenes,
            "audio": {"tracks": tracks, "ducking": {"duck_gain": 0.35}},
        }

    draft = make_project("draft", 540, 960, "abundance_future_ep02_draft.mp4")
    final = make_project("final", 1080, 1920, "abundance_future_ep02_final.mp4")
    (PROJECT_DIR / "ams_project_draft.json").write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
    (PROJECT_DIR / "ams_project_final.json").write_text(json.dumps(final, ensure_ascii=False, indent=1), encoding="utf-8")

    # smoke project: S1 only, draft. Narration offsets are rebased to the S1_01 start.
    s1_shots = [sh for sh in shots if sh["id"].startswith("S1_")]
    s1_base = s1_shots[0]["start"]
    s1_scenes = [sc for sc in scenes if sc["id"].startswith("S1_")]
    smoke_tracks = [t for t in tracks if t["role"] != "narration"]
    for sh in s1_shots:
        if sh["speech"] > 0:
            smoke_tracks.append({"role": "narration", "wav": f"audio/narration/{sh['id']}.wav",
                                 "start": round(sh["start"] - s1_base + sh["lead_final"], 4),
                                 "processing": {"eq": True, "compression": True, "normalize": True, "limit": True}})
    smoke = {"uss_version": "0.1",
             "project": {"name": "Ep02 smoke S1 (draft)", "width": 540, "height": 960, "fps": FPS,
                         "output": "smoke_s1_draft.mp4"},
             "brand": draft["brand"], "scenes": s1_scenes,
             "audio": {"tracks": smoke_tracks, "ducking": {"duck_gain": 0.35}}}
    # in the smoke clip, S1_05 is the last scene so it must not carry an outgoing transition
    for sc in smoke["scenes"]:
        if sc["id"] == "S1_05":
            sc.pop("transition", None)
    (PROJECT_DIR / "ams_smoke_s1.json").write_text(json.dumps(smoke, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- timeline.json + PLAN.md + report
    out_tl = []
    for sh in shots:
        sid = sh["id"]
        spec = text_specs[sid]
        out_tl.append({
            "id": sid, "section": timeline[[t["id"] for t in timeline].index(sid)]["section"],
            "start": round(sh["start"], 3), "duration": round(sh["dur"], 3),
            "end": round(sh["start"] + sh["dur"], 3),
            "speech": round(sh["speech"], 3), "lead": round(sh["lead_final"], 3),
            "pause_after": sh["pause"], "speed": sh["speed"],
            "transition_out": (sh["trans_out"] or {}).get("type", ""),
            "text_size": spec["size"], "text_lines": spec["n_lines"], "pages": len(spec["chunks"]),
            "text": sh["text"],
        })
    report = {"episode": 2, "title": tl.get("title"), "fps": FPS, "total_seconds": total,
              "segments": len([s for s in shots if s["kind"] == "segment"]),
              "shots": len(shots), "speech_words": sum(len(re.findall(r"\S+", (s.get("narration") or ""))) for s in tl["segments"]),
              "timeline": out_tl,
              "assets": resolver.report()}
    (PROJECT_DIR / "timeline.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (PROJECT_DIR / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    _write_plan(report)
    print(f"[project] total {total:.2f}s, shots {len(shots)}, narrated shots {sum(1 for s in shots if s['speech'] > 0)}")
    return report


def T_norm(word: str) -> str:
    from text import norm_word
    return norm_word(word)


def _write_plan(report):
    lines = [
        "# Episode 02 - Samay: Chautha Aayam? (Abundance Future)",
        "",
        f"Total: {report['total_seconds']:.2f} s | shots: {report['shots']} (intro 2 + 33 segments) | estimated package total was 158.0 s.",
        "",
        "| # | Shot | Start | Dur | Speech | Lead | Pause | Text px | Lines | Out |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, s in enumerate(report["timeline"], 1):
        lines.append(f"| {i} | {s['id']} | {s['start']:.2f} | {s['duration']:.2f} | {s['speech']:.2f} | "
                     f"{s['lead']:.2f} | {s['pause_after']} | {s['text_size']} | {s['text_lines']} | {s['transition_out']} |")
    lines += ["", "Narration: Supertonic 3, voice F5 (Episode 01 narrator), lang hi, total_steps 8, speed <= 1.20.",
              "Stems: audio/music.wav, audio/ambience.wav, audio/sfx.wav + audio/narration/<segment>.wav.",
              "Intro: Episode 01 b00 (brand) + t00 (book title) reused as is (Ep01 plates and text, read-only).",
              "Loudness target: -14 LUFS integrated, -1 dBTP true peak (applied at render time with ffmpeg loudnorm)."]
    (PROJECT_DIR / "PLAN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Build Episode 02 assets and project files")
    ap.add_argument("--stage", choices=["all", "art", "text", "narration", "audio", "project"], default="all")
    ap.add_argument("--force-art", action="store_true")
    ap.add_argument("--force-narration", action="store_true")
    ap.add_argument("--reuse-text", action="store_true", help="reuse assets/text_specs.json if present")
    args = ap.parse_args()
    started = time.time()
    if args.stage in ("all", "art"):
        stage_art(force=args.force_art)
    if args.stage in ("all", "narration"):
        stage_narration(force=args.force_narration)
    if args.stage == "audio":
        # rebuild stems + project JSONs from cached narration/text
        stage_project(reuse_text=True)
    elif args.stage in ("all", "project"):
        stage_project(reuse_text=args.reuse_text)
    elif args.stage == "text":
        stage_text()
    print(f"done in {time.time() - started:.1f}s")


if __name__ == "__main__":
    main()
