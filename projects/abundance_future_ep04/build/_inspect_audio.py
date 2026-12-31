import json, shutil, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
tl = json.loads((root / "build" / "timeline.json").read_text(encoding="utf-8"))
rep = json.loads((root / "build" / "audio_report.json").read_text(encoding="utf-8"))

print("TL meta:", {k: tl[k] for k in ("fps", "total_frames", "total_s", "line_count", "shot_count", "scene_count", "extra_hold_per_shot_s")})
print("timing_notes:", json.dumps(tl.get("timing_notes"), ensure_ascii=False)[:1500])
print("required_speech_silences:", json.dumps(tl.get("required_speech_silences"), ensure_ascii=False, indent=1))
print("scene entry keys:", list(tl["scenes"][0].keys()))
print("scenes:", [(s["id"], s["start_s"], s["duration_s"]) for s in tl["scenes"]])
print("line entry keys:", list(tl["shots"][1]["lines"][0].keys()))
print("sample line:", json.dumps(tl["shots"][1]["lines"][0], ensure_ascii=False))
print("S01_05 lines:", json.dumps(next(s for s in tl["shots"] if s["id"] == "S01_05")["lines"], ensure_ascii=False, indent=1))
print("S08_04:", json.dumps(next(s for s in tl["shots"] if s["id"] == "S08_04"), ensure_ascii=False)[:1400])

print("\nAUDIO REPORT keys:", list(rep.keys()))
for k, v in rep.items():
    if k != "lines":
        print(" ", k, "=", json.dumps(v, ensure_ascii=False)[:600])
print("line report keys:", list(rep["lines"][0].keys()))
print("sample line report:", json.dumps(rep["lines"][0], ensure_ascii=False))
speakers = {}
for ln in tl["shots"]:
    for l in ln["lines"]:
        speakers[l.get("speaker")] = speakers.get(l.get("speaker"), 0) + 1
print("speakers:", speakers)

for mod in ("numpy", "scipy", "soundfile", "librosa", "pyloudnorm", "pydub"):
    try:
        m = __import__(mod)
        print("module", mod, getattr(m, "__version__", "ok"))
    except Exception as e:
        print("module", mod, "MISSING", type(e).__name__)
print("ffmpeg:", shutil.which("ffmpeg"), "ffprobe:", shutil.which("ffprobe"))
