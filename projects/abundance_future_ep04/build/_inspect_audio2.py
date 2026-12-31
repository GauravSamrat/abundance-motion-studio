import json, sys
from pathlib import Path
import numpy as np, soundfile as sf

root = Path(__file__).resolve().parent.parent
tl = json.loads((root / "build" / "timeline.json").read_text(encoding="utf-8"))
rep = json.loads((root / "build" / "audio_report.json").read_text(encoding="utf-8"))

print("S04_05 lines:")
for l in next(s for s in tl["shots"] if s["id"] == "S04_05")["lines"]:
    print(" ", l["id"], l["start_s"], l["end_s"], l["speaker"], l["text"], "| special:", l.get("special"))
print("S05_06/S06_01 boundary lines:")
for sid in ("S05_06", "S06_01", "S08_01", "S08_03", "S08_04", "S08_05", "S09_01", "S09_03", "S09_06", "S10_01", "S10_03", "S11_03", "S12_01"):
    sh = next(s for s in tl["shots"] if s["id"] == sid)
    print(sid, sh["start_s"], sh["duration_s"], "lines:", [(l["id"], l["start_s"], l["end_s"], l["speaker"]) for l in sh["lines"]])
print("narrator lines:", [(l["id"], l["start_s"], l["end_s"]) for s in tl["shots"] for l in s["lines"] if l["speaker"] == "narrator_vo"])

peaks = []
durs = []
bad = []
for ln in rep["lines"]:
    p = root / "audio" / "voices" / (ln["id"] + ".wav")
    x, sr = sf.read(p, always_2d=True)
    peaks.append(float(np.abs(x).max()))
    durs.append((ln["id"], len(x) / sr, ln["final_s"]))
    if abs(len(x) / sr - ln["final_s"]) > 0.002:
        bad.append((ln["id"], len(x) / sr, ln["final_s"]))
print("voice sr:", sr, "channels:", x.shape[1], "n:", len(peaks), "max peak:", max(peaks), "min peak:", min(peaks))
print("peaks >0.5:", [(ln["id"], round(p, 3)) for ln, p in zip(rep["lines"], peaks) if p > 0.5][:20])
print("duration mismatches:", bad[:5])
print("voice total:", sum(d[1] for d in durs))
# gap between line end and next line start
lines = sorted([(l["start_s"], l["end_s"], l["id"], l["speaker"]) for s in tl["shots"] for l in s["lines"]])
gaps = [(lines[i][2], round(lines[i + 1][0] - lines[i][1], 3)) for i in range(len(lines) - 1) if lines[i + 1][0] - lines[i][1] < 0.5]
print("small gaps:", gaps)
print("first line start:", lines[0][0], "last line end:", lines[-1][1])
