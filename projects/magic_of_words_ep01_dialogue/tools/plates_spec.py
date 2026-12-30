"""Single source of truth for the v3 story plates (camera, frame, lens).

Usage:
  py -3.11 tools/plates_spec.py preview   -> writes tools/_plates_preview.json  (270x480, 4 spp, art/gen/_preview)
  py -3.11 tools/plates_spec.py final     -> writes tools/_plates_final.json    (1080x1920, 8 spp, art/gen)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "art" / "gen"

# key: (frame, cam, look, lens)
PLATES = {
    # --- narration: the room and the traveller -------------------------------
    "n01_talk":     (246, [0.35, -2.60, 1.32], [0.72, 1.15, 1.10], 38),
    "n02_eyes":     (246, [0.62, -0.24, 1.270], [1.12, 0.925, 1.262], 112),
    "n03_face":     (246, [0.70, -0.42, 1.25], [1.165, 0.93, 1.235], 100),
    "n04_fire":     (387, [0.00, 2.10, 0.74], [0.00, 3.20, 0.60], 36),
    "n05_glass":    (920, [-0.82, 0.62, 0.95], [-0.17, 1.38, 0.80], 68),
    "n06_chairs":   (37,  [-0.86, -0.86, 1.12], [-1.30, 1.04, 1.02], 42),
    "n07_afterdinner": (303, [0.00, -3.70, 1.36], [0.05, 2.20, 1.05], 30),
    "n08_ideas":    (246, [0.38, -0.95, 1.30], [1.12, 0.95, 1.25], 72),
    "n09_finger":   (606, [0.42, 0.34, 1.14], [0.78, 0.86, 0.96], 62),
    "n10_paradox":  (303, [-0.30, 0.72, 1.00], [0.05, 1.45, 0.90], 46),
    "n11_embers":   (387, [0.00, 0.95, 1.00], [0.00, 3.20, 0.72], 30),
    "n12_paradox":  (700, [0.32, 0.84, 0.94], [-0.01, 1.47, 0.86], 56),
    # --- the dialogue ---------------------------------------------------------
    "d01_model":    (176, [0.28, -0.62, 1.16], [0.55, 1.25, 1.00], 40),
    "d02_plan":     (519, [-0.42, 0.82, 1.02], [0.02, 1.47, 0.86], 55),
    "d03_workshop": (606, [0.10, 0.72, 0.86], [0.02, 1.47, 0.86], 50),
    "d04_lever":    (995, [0.44, 0.78, 1.00], [-0.015, 1.40, 0.80], 82),
    "d04_future":   (1004, [0.42, 0.78, 1.00], [0.00, 1.46, 0.86], 58),
    "d05_press":    (990, [-0.35, -0.95, 1.25], [0.75, 1.15, 1.10], 40),
    "d05_vanish":   (1021, [0.25, -0.55, 1.18], [0.35, 1.30, 1.05], 40),
    "d06_hand":     (860, [0.45, 0.35, 1.16], [1.08, 0.93, 1.10], 34),
    "d07_filby":    (687, [0.15, 0.30, 1.19], [-1.30, 1.03, 1.15], 70),
    "d08_doctor":   (822, [-0.05, 0.80, 1.24], [-0.46, 1.84, 1.19], 80),
    "d08_empty":    (1053, [-0.30, 0.84, 1.10], [0.02, 1.45, 0.74], 55),
    "d09_reply":    (1091, [0.55, -0.42, 1.25], [1.18, 0.95, 1.24], 82),
    "d09_lab":      (700, [0.36, 0.68, 0.82], [0.02, 1.47, 0.90], 76),
    "d10_invite":   (860, [0.20, -2.10, 1.30], [0.85, 1.05, 1.15], 36),
    # --- ending: the mystery beyond -------------------------------------------
    "e01_machine":  (700, [0.50, 0.70, 0.80], [0.02, 1.47, 0.92], 88),
    "e02_traveller": (303, [0.55, -0.25, 1.24], [1.16, 0.93, 1.23], 62),
    "e03_machine":  (700, [0.15, 0.35, 1.00], [0.02, 1.47, 0.84], 48),
}



def build(mode):
    plates = [{"key": k, "frame": f, "cam": c, "look": l, "lens": ln} for k, (f, c, l, ln) in PLATES.items()]
    if mode == "preview":
        return {"out_dir": str(ART / "_preview"), "width": 270, "height": 480, "samples": 4, "force": True, "plates": plates}
    return {"out_dir": str(ART / "raw"), "width": 1080, "height": 1920, "samples": 8, "force": False, "plates": plates}


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
    out = HERE / ("_plates_%s.json" % mode)
    out.write_text(json.dumps(build(mode), indent=1), encoding="utf-8")
    print("wrote", out, len(PLATES), "plates")
