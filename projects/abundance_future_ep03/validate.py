"""python validate.py  -> validation_report.md (PASS / FAIL / NOT RUN) and narration_inspection.md"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "ep03lib"))
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from common import FPS, NARRATION, ROOT, W, H, load_shots, save_json  # noqa: E402
from narration import read_wav  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append({"check": name, "result": "NOT RUN" if ok is None else "PASS" if ok else "FAIL", "detail": detail})


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main():
    bad = []
    for p in HERE.rglob("*.json"):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            bad.append(p.name)
    check("All JSON files parse", not bad, ", ".join(bad))
    shots, tl = load_shots()["shots"], load("timeline.json")
    items = tl["shots"]
    ids = [s["id"] for s in shots]
    check("Shot IDs unique", len(ids) == len(set(ids)), f"{len(ids)} shots")
    check("Voices are known Episode 01 voices", all(s["voice"] in (None, "F5", "M3", "M4", "M5") for s in shots))
    check("Screen text has no stray Latin letters", not [s["id"] for s in shots if re.search("[A-Za-z]", s["screen_text"].replace("Abundance Future", ""))])
    check("TTS speed limit <= 1.20", load_shots()["tts_speed_max"] <= 1.2)
    check("Timeline order and duration consistent",
          all(abs(a["start"] + a["duration"] - a["transition_seconds"] - b["start"]) < .002 for a, b in zip(items, items[1:]))
          and abs(items[-1]["start"] + items[-1]["duration"] - tl["total_seconds"]) < .002, f"{tl['total_seconds']:.1f}s")
    spoken = [s for s in items if s["narration"]]
    gaps = [(b["start"] + b["lead"]) - (a["start"] + a["lead"] + a["speech"]) for a, b in zip(spoken, spoken[1:])]
    check("At least 0.4 s between spoken lines", min(gaps) >= .4 - .002, f"smallest {min(gaps):.2f}s ({tl['timing_source']} timing)")
    check("Speech finishes before the shot's outgoing transition",
          all(s["lead"] + s["speech"] <= s["duration"] - s["transition_seconds"] - .35 for s in spoken))
    missing, broken, badref = set(), [], []
    for preset, size in (("draft", (540, 960)), ("final", (1080, 1920))):
        proj = load(f"ams_project_{preset}.json")
        check(f"{preset}: size and FPS", (proj["project"]["width"], proj["project"]["height"], proj["project"]["fps"]) == (*size, 30))
        missing |= {e["path"] for sc in proj["scenes"] for e in sc["elements"] if not (ROOT / e["path"]).is_file()}
        badref += [t for t in proj["audio"]["tracks"] if t["role"] not in ("music", "sfx", "narration") or not (HERE / t["wav"]).is_file()]
        run = subprocess.run([sys.executable, "src/engine.py", "validate", f"projects/{HERE.name}/ams_project_{preset}.json"],
                             cwd=ROOT, capture_output=True, text=True)
        check(f"{preset}: AMS engine validate", run.returncode == 0 and '"valid": true' in run.stdout, run.stderr[-200:])
    check("All referenced images exist", not missing, ", ".join(sorted(missing)[:5]))
    check("Audio cues point to valid tracks and files", not badref, "stems are created by the project stage")
    for p in HERE.rglob("*.png"):
        try:
            Image.open(p).verify()
        except Exception:
            broken.append(p.name)
    check("All PNG files are valid", not broken, ", ".join(broken))
    check("New full plates are 1080x1920", all(Image.open(p).size == (W, H) for p in (HERE / "art/ep03").glob("[bdu]*.png")))

    cache_path = NARRATION / "_cache.json"
    wavs = [s for s in spoken if (NARRATION / f"{s['id']}.wav").is_file()]
    if len(wavs) < len(spoken):
        for name in ("Narration WAV for every line", "Every line ends in silence (not clipped)", "No ending flagged by the TTS cut detector"):
            check(name, None, f"{len(wavs)}/{len(spoken)} WAVs present")
    else:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
        check("Narration WAV for every line", True)
        loud = [s["id"] for s in wavs if np.sqrt(np.mean(read_wav(NARRATION / f"{s['id']}.wav")[-4800:] ** 2)) > .006]
        check("Every line ends in silence (not clipped)", not loud, ", ".join(loud))
        flagged = [k for k, v in cache.items() if v.get("suspect")]
        check("No ending flagged by the TTS cut detector", not flagged, ", ".join(flagged))
    check("Last word audible in every line (by ear)", None, "tick each line in narration_inspection.md")

    for preset in ("draft", "final"):
        report = HERE / "output" / preset / f"abundance_future_ep03_{preset}.ffprobe.json"
        if not report.is_file():
            check(f"{preset} render: size, FPS, loudness, true peak", None, "not rendered here")
            continue
        r = json.loads(report.read_text(encoding="utf-8"))
        v, loud = r["streams"][0], r["loudness"]["after"]
        expected = (W, H) if preset == "final" else (W // 2, H // 2)
        ok = ((v["width"], v["height"]) == expected and abs(v["fps"] - FPS) < .01
              and v["pix_fmt"] == "yuv420p" and v["codec"] == "h264"
              and loud["true_peak_dbfs"] <= -1 and abs(loud["integrated_lufs"] + 14) <= 1)
        check(f"{preset} render: size, FPS, loudness, true peak", ok and r["timing_source"] == "measured",
              f"{v['width']}x{v['height']} {v['fps']}fps {loud} timing={r['timing_source']}")
    status = subprocess.run(["git", "status", "--porcelain", "--", "projects/magic_of_words_ep01_dialogue", "projects/abundance_future_ep02"],
                            cwd=ROOT, capture_output=True, text=True)
    check("Episode 01 and 02 unchanged (git)", None if status.returncode else not status.stdout.strip(), status.stdout[:200])

    save_json(HERE / "validation_report.json", results)
    rows = "\n".join(f"| {r['check']} | {r['result']} | {r['detail']} |" for r in results)
    (HERE / "validation_report.md").write_text(f"# Validation report\n\n| Check | Result | Detail |\n|---|---|---|\n{rows}\n", encoding="utf-8")
    lines = "\n".join(f"| {s['id']} | {s['voice']} | {s['narration']} | [ ] |" for s in spoken)
    (HERE / "narration_inspection.md").write_text(f"# Listen to each WAV; tick if the last word is complete\n\n| Shot | Voice | Line | OK |\n|---|---|---|---|\n{lines}\n", encoding="utf-8")
    for r in results:
        print(f"{r['result']:8} {r['check']}  {r['detail']}")
    sys.exit(any(r["result"] == "FAIL" for r in results))


if __name__ == "__main__":
    main()
