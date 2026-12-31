"""Build Episode 03.   python make_episode.py [--stage all|art|text|narration|project]
'all' = art, text, narration (needs Supertonic 3), stems and project JSONs.
Without narration WAVs, 'project' writes ESTIMATED timing that the renderer refuses by default."""
import argparse
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "ep03lib"))
from common import AUDIO, FPS, H, NARRATION, PROJECT, REL, W, load_shots, plate_path, rel, save_json  # noqa: E402

LEAD, TAIL_MIN, DUCK = 0.12, 0.40, 0.32
TRANS = {"dissolve": 0.4, "fade_black": 0.5, "cut": 0}
FX_KEYS = {"glow": "fx_glow", "marks": "fx_marks", "dust": "fx_dust", "vig": "fx_vignette", "wind": "fx_wind",
           "rings": "fx_rings", "flash": "fx_flash", "walker": "fx_walker", "flicker": "fx_glow"}


def estimate(text):
    return round(0.3 + 0.265 * len(text.split()), 2)  # rate measured on Episode 02


def timeline_for(data):
    from narration import read_wav
    shots, out, t, measured = data["shots"], [], 0.0, True
    for i, s in enumerate(shots):
        speech, lead = 0.0, 0.0
        if s["narration"]:
            wav = NARRATION / f"{s['id']}.wav"
            lead = 0.35 if i == 0 else LEAD
            if wav.exists():
                speech = len(read_wav(wav)) / 48000
            else:
                speech, measured = estimate(s["narration"]), False
        last = i == len(shots) - 1
        overlap = 0.0 if last else round(TRANS[s["transition_out"]] * FPS) / FPS
        # The outgoing transition is ADDED to the tail, so it can never eat into the last word.
        tail = max(s["pause_after"], TAIL_MIN if speech else 0.6) + overlap
        duration = math.ceil((lead + speech + tail) * FPS - 1e-6) / FPS
        out.append(dict(s, start=round(t, 4), duration=round(duration, 4), lead=lead, speech=round(speech, 3),
                        transition_seconds=round(overlap, 4)))
        t += duration - overlap
    return out, round(t, 4), measured


def image(path, x=0, y=0, w=W, h=H, **extra):
    return {"kind": "photo", "path": rel(path), "x": x, "y": y, "width": w, "height": h, **extra}


def elements(s, specs):
    from common import ART, EP02
    d, cam = s["duration"], s["camera"]
    keys = {k: [[0.0, v[0]], [d, v[1]]] for k, v in cam.items()}
    els = [image(plate_path(s["plate"]), keyframes=keys)]
    for fx in s["fx"]:
        if fx == "vanish":  # the model really disappears: cross-fade to the empty-table plate
            els.append(image(plate_path("ep01:d08_empty"), keyframes={"opacity": [[0.0, 0], [d * .35, 0], [d * .7, 1]]}))
            continue
        path = ART / f"{FX_KEYS[fx]}.png"
        if fx == "dust":
            els.append(image(path, keyframes={"y": [[0.0, 0], [d, -70]], "x": [[0.0, -12], [d, 12]]}))
        elif fx == "flicker":
            beats = [[round(i * .18, 3), (.55, .9, .35, .75)[i % 4]] for i in range(int(d / .18) + 1)]
            els.append(image(path, y=-140, keyframes={"opacity": beats}))
        elif fx == "flash":
            els.append(image(path, keyframes={"opacity": [[0.0, 0], [min(.5, d / 3), 0], [min(.75, d / 2), 1], [min(1.6, d), 0]]}))
        elif fx == "wind":
            els.append(image(path, keyframes={"x": [[0.0, -500], [d, 420]], "opacity": [[0.0, 0], [.4, 1], [d, 0]]}))
        elif fx == "rings":
            els.append(image(path, keyframes={"opacity": [[0.0, 0], [.6, 1], [d, .25]], "y": [[0.0, 40], [d, -40]]}))
        elif fx == "walker":
            els.append(image(path, 330, 760, 420, 900, keyframes={"x": [[0.0, 300], [d, 385]], "y": [[0.0, 760], [d, 640]],
                                                                 "width": [[0.0, 420], [d, 270]], "height": [[0.0, 900], [d, 579]]}))
        else:
            els.append(image(path, keyframes={"opacity": [[0.0, 0], [min(1.0, d / 2), 1]]}))
    spec = specs.get(s["id"])
    if not spec:
        return els
    els.append(image(EP02 / "art" / "ep02" / "helpers" / "scrim_lower.png"))
    root = PROJECT.parents[1]
    words = spec["words"]
    speech = s["speech"] or 0.8
    weights = [max(1, len(w["word"])) for w in words]
    times, done = [], 0
    for wgt in weights:
        times.append(s["lead"] + speech * done / sum(weights))
        done += wgt
    pages = sorted({w["page"] for w in words})
    start_of = {p: min(t for w, t in zip(words, times) if w["page"] == p) for p in pages}
    end_of = {p: (start_of[pages[i + 1]] if i + 1 < len(pages) else d) for i, p in enumerate(pages)}
    fade = lambda start, end: {"start": round(max(0, start), 3), "end": round(min(d, max(end, start + .1)), 3), "in": .12, "out": .12}
    if spec["speaker"]:
        sp = spec["speaker"]
        els.append(image(root / sp["path"], 0, sp["y"], W, sp["h"], **fade(0, d)))
    for line in spec["lines"]:
        els.append(image(root / line["path"], 0, line["y"], W, line["h"], **fade(start_of[line["page"]] - .1, end_of[line["page"]])))
    if s["narration"]:
        for word, at in zip(words, times):
            els.append(image(root / word["path"], word["x"], word["y"], word["w"], word["h"], **fade(at, end_of[word["page"]])))
    return els


def build_project():
    import audio
    data = load_shots()
    specs = __import__("json").loads((PROJECT / "assets" / "text_specs.json").read_text(encoding="utf-8"))
    tl, total, measured = timeline_for(data)
    audio.build(tl, total)
    scenes, tracks = [], [
        {"role": "music", "wav": "audio/music.wav", "gain": 0.45},
        {"role": "sfx", "wav": "audio/ambience.wav", "gain": 0.40},
        {"role": "sfx", "wav": "audio/sfx.wav", "gain": 0.80}]
    for s in tl:
        scene = {"id": s["id"], "template": "ad_scene", "duration": s["duration"], "elements": elements(s, specs)}
        if s["transition_seconds"]:
            scene["transition"] = {"type": s["transition_out"], "duration": s["transition_seconds"]}
        scenes.append(scene)
        if s["narration"] and (NARRATION / f"{s['id']}.wav").exists():
            # Levels are set per WAV in narration.py. No per-clip loudnorm: it pumps on short lines.
            tracks.append({"role": "narration", "wav": f"audio/narration/{s['id']}.wav",
                           "start": round(s["start"] + s["lead"], 4), "processing": {"eq": True}})
    for preset, (w, h) in (("draft", (540, 960)), ("final", (1080, 1920))):
        save_json(PROJECT / f"ams_project_{preset}.json", {
            "uss_version": "0.1",
            "project": {"name": "Abundance Future Ep03 - Vah Machine Gayi Kahan", "width": w, "height": h,
                        "fps": FPS, "output": f"abundance_future_ep03_{preset}.mp4"},
            "brand": {"background": "#191614", "foreground": "#F4EEDF", "accent": "#D9B269"},
            "scenes": scenes, "audio": {"tracks": tracks, "ducking": {"duck_gain": DUCK}}})
    timing = "measured" if measured else "ESTIMATED"
    save_json(PROJECT / "timeline.json", {"episode": 3, "title": data["title"], "fps": FPS, "timing_source": timing,
                                          "total_seconds": total, "shots": tl})
    save_json(PROJECT / "production_cues.json", {
        "narration": [{"shot": s["id"], "speaker": s["speaker"], "voice": s["voice"], "text": s["narration"],
                       "start": round(s["start"] + s["lead"], 3), "track": "narration"} for s in tl if s["narration"]],
        "sfx": [{"shot": s["id"], "cue": k, "at": round(s["start"] + o, 3), "track": "sfx"} for s in tl for k, o in s["sfx"]]})
    save_json(PROJECT / "music_arrangement.json", {
        "tracks": {"narration": "audio/narration/<shot>.wav", "music": "audio/music.wav",
                   "ambience": "audio/ambience.wav", "sfx": "audio/sfx.wav"},
        "gains": {"music": .45, "ambience": .40, "sfx": .80, "duck": DUCK},
        "master": {"integrated_lufs": -14, "true_peak_dbtp": -1.0},
        "sections": [{"scene": name, "chord_hz": list(audio.CHORDS[name]), "pulse": name in audio.PULSE,
                      "start": next(s["start"] for s in tl if s["scene"] == name)} for name in audio.CHORDS]})
    used = sorted({e["path"] for sc in scenes for e in sc["elements"] if "/assets/text/" not in e["path"]})
    save_json(PROJECT / "asset_requirements.json", {
        "assets": [{"path": p, "status": "new" if p.startswith(REL) else "reused"} for p in used],
        "fonts": ["projects/magic_of_words_ep01_dialogue/fonts/TiroDevanagariHindi-Regular.ttf"],
        "model": "Supertonic 3 (voices F5, M3, M4, M5), downloaded on the build machine"})
    print(f"timing: {timing} | shots: {len(tl)} | total: {total:.1f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["all", "art", "text", "narration", "project"])
    ap.add_argument("--force-narration", action="store_true")
    a = ap.parse_args()
    if a.stage in ("all", "art"):
        import art
        art.build()
    if a.stage in ("all", "text"):
        import text
        text.build(load_shots()["shots"])
    if a.stage in ("all", "narration"):
        import narration
        narration.synthesize(load_shots()["shots"], a.force_narration)
    if a.stage in ("all", "project"):
        build_project()


if __name__ == "__main__":
    main()
