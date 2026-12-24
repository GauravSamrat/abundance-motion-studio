---
id: "1.1"
slug: "coordinates-and-motion"
title: "Coordinates & Motion: X, Y aur Pehla Move"
type: "lesson"
level: "beginner"
track: "01-digital-foundations"
status: "ready"
minutes: 20
prereqs: []
ams: ["src/scenes/ad_scene.py", "src/rig2d.py", "src/ad_scene_editor.py"]
json: ["project.width", "project.height", "rig.x", "rig.y", "rig.scale", "element.keyframes", "element.ease", "element.start", "element.in", "element.out"]
science: ["light-colour-vision"]
tutorials: ["move-a-character-in-studio"]
projects: ["character-walk"]
seo_title: "Coordinates & Motion — AMS Academy"
seo_description: "X/Y coordinates, design canvas aur keyframes se character ko move karna seekho — formula, experiment aur real AMS project ke saath."
updated: "2026-12-23"
---

# 1.1 — Coordinates & Motion: X, Y aur Pehla Move

> **Status:** ✅ ready · **Level:** Beginner · **Track:** 01-digital-foundations · **Time:** ~20 min
> **Prereqs:** koi nahi · **Next:** [Move a character in Studio](../../tutorials/move-a-character-in-studio.md)
> **AMS files:** `src/scenes/ad_scene.py`, `src/rig2d.py`, `src/ad_scene_editor.py`
> **JSON:** `rig.x`, `rig.y`, `rig.keyframes.x`, `rig.ease`, `rig.start/in/out`
> **Science bridge:** [Light, Colour & Vision](../../science/light-colour-vision.md)

## Overview

Screen par koi bhi cheez do numbers se pakdi jaati hai: **x** (left se kitna door) aur **y**
(upar se kitna neeche). AMS mein layout **1080×1920 design canvas** par likha jaata hai aur
output size par scale hota hai. Motion ka matlab bas itna hai ki waqt `t` ke saath `x` ya `y`
ki value badalti hai — **keyframes** se.

Is lesson ke baad aap `chr_sample_01` ko `x = 100` se `x = 500` tak move kar sakte ho, aur
jaan jaoge ki linear aur smoothstep timing mein farq kya hai.

## Science bridge

### Coordinate system aur axes

- **2D Cartesian coordinate system** mein do perpendicular axes hote hain: `x` (horizontal)
  aur `y` (vertical). Har point `(x, y)` do numbers se describe hota hai. Ye **geometry** ka
  basic idea hai — Rene Descartes se juda, isliye "Cartesian".
- Maths graphs mein `y` upar badhta hai. **Images aur screens par `y` neeche** badhta hai,
  kyunki pixel rows top se count hoti hain:

```text
(0,0) ─────────────► +x (right)
  │
  │
  ▼
 +y (down)                     (1080, 1920) = bottom-right
```

- Isliye AMS mein `y = 1770` ka matlab "upar se 1770 px neeche" hai, aur positive rotation
  screen par **clockwise** ghumata hai.
- **Pixel** is grid ka ek square hai. 1080×1920 canvas mein `1080 × 1920 = 2,073,600` pixels
  hain. Pixel ka colour light se aata hai — us science ke liye
  [Light, Colour & Vision](../../science/light-colour-vision.md) padho.

### Design canvas → output canvas

`ad_scene` har element ko 1080×1920 ke hisaab se rakhta hai, phir output `W × H` par fit karta hai:

```text
scale = min(W / 1080, H / 1920)
ox    = (W − 1080 × scale) / 2
oy    = (H − 1920 × scale) / 2
canvas_x = ox + x × scale
canvas_y = oy + y × scale
```

| Output `W×H` | `scale` | `ox` | `oy` | Root `x=100` → canvas x | Root `x=500` → canvas x |
|---|---|---|---|---|---|
| 1080×1920 | 1.0000 | 0.00 | 0.00 | 100.00 | 500.00 |
| 540×960 | 0.5000 | 0.00 | 0.00 | 50.00 | 250.00 |
| 1080×1080 | 0.5625 | 236.25 | 0.00 | 292.50 | 517.50 |

Square/landscape output par design **height** se fit hota hai, isliye side bars (`ox`) banti
hain — composition crop nahi hoti.

### Motion ka math: keyframes

Do keyframes `(t0, v0)` aur `(t1, v1)` ke beech, kisi time `t` par:

```text
u = (t − t0) / (t1 − t0)                  # 0..1 ke beech progress
linear:     v = v0 + (v1 − v0) × u
smoothstep: v = v0 + (v1 − v0) × u²(3 − 2u)      # AMS default
```

- **Linear** = constant speed (seedhi line).
- **Smoothstep** = shuru aur ant mein speed 0, beech mein tez — natural "ease in/out".
- Pehle keyframe se pehle value pehli key par **clamp** hoti hai; aakhri key ke baad aakhri
  value par. Beech mein hi interpolation hota hai.

**Numerical example — pilot project `character-walk.json`:**

`x` keyframes: `[[0.25, 100], [2.75, 500]]`, `ease: "linear"`. Total time `2.5 s`, distance
`400 design px`, isliye speed:

```text
speed = (500 − 100) / (2.75 − 0.25) = 400 / 2.5 = 160 design px/s
t = 0.875 → u = (0.875 − 0.25)/2.5 = 0.25 → x = 100 + 400×0.25 = 200
t = 1.500 → u = 0.50 → x = 300
t = 2.125 → u = 0.75 → x = 400
```

Agar `ease: "linear"` hata do (default smoothstep), wahi times par `x = 162.5, 300, 437.5`
aata — beech mein same, kinaron ke paas dheema. Output 540×960 par speed aadhi (`80 output
px/s`) dikhegi kyunki `scale = 0.5`.

```demo
id: keyframe-motion
```

### Fade-in / fade-out ka math

Sample mein rig ka `start: 0.25`, `in: 0.25`, `out: 0.3`, `end` = scene duration `4.0`:

```text
alpha(t) = window(t) × opacity(t)          # opacity default 1.0
window(t) = min( ease((t − start)/in), ease((end − t)/out) )   # andar ho to
alpha ≤ 0.002 → element draw nahi hota
```

`t = 0.25` par alpha 0; `t = 0.5` se `3.7` tak alpha 1; `t = 3.85` par `0.5`; `t = 4.0` par 0.

## AMS concept

- **Design canvas:** `DESIGN_W, DESIGN_H = 1080, 1920` (`ad_scene.py` line 32). Saare element
  coordinates design px mein hain.
- **Rig ka `x, y` root ki jagah hai, character ka top-left nahi.** `chr_sample_01` ka root
  torso ke bottom-centre par hai. `present` pose mein scale 1.0 par character root se
  `left −182, right +538, top −731, bottom +83` tak faila hai. Isliye `x: 100` par character
  ka left edge `100 − 182 = −82` (frame ke bahar) hota hai — ye left se "entry" jaisa dikhta hai.
- **Keyframes `_prop` se padhe jaate hain:** `x`, `y`, `scale`, `rotation`, `opacity` jaise
  numeric properties keyframes se override/interpolate hote hain. Base property (`x: 100`)
  tab bhi JSON mein rehti hai; keyframe hone par wahi value use hoti hai.
- **Studio editing:** Inspector mein kisi field ko seedha badalne se base property badalti hai.
  Agar us property par keyframes hain to motion keyframe values se hi chalti hai — isliye
  motion badalne ke liye **Keyframes** section (prop, time, value, `Set key`) ya preview mein
  rig overlay drag karo. (`ad_scene_editor.py`: `KEY_PROPS`, `upsert_keyframe`, `apply_transform`.)
- **Element order:** `ad_scene` elements ko list order mein draw karta hai; baad wala element
  upar. Sample mein text pehle, rig baad mein, footer last — isliye footer rig ke upar draw
  hoga (agar overlap ho to).

## JSON reference

Sample file: [examples/character-walk.json](../../../examples/character-walk.json). Full
property index: [json-index.json](../../../json-index.json).

| Property | Type | Sample value | Rule / default | Matlab |
|---|---|---|---|---|
| `project.width`, `project.height` | int (even) | `1080`, `1920` | required, even | Output canvas px |
| `project.fps` | number | `30` | required, > 0 | Frames per second |
| `project.output` | string | `"character_walk.mp4"` | `.mp4` | Final file ka naam |
| `scene.duration` | number (s) | `4.0` | > 0 | Scene ki lambai; frames = `round(4.0 × 30) = 120` |
| `rig.asset` | string | `"chr_sample_01"` | library asset | Character id |
| `rig.pose`, `rig.expression` | string | `"present"`, `"smile"` | valid pose/expression | Body pose + face |
| `rig.x`, `rig.y` | number (design px) | `100`, `1770` | defaults `540`, `1700` | Root ki canvas position |
| `rig.scale` | number | `1.0` | > 0, default `1.55` | Rig units → design px |
| `rig.start`, `rig.end` | number (s) | `0.25`, (scene end) | `end > start` | Visible window |
| `rig.in`, `rig.out` | number (s) | `0.25`, `0.3` | ≥ 0, default `0` | Fade-in / fade-out duration |
| `rig.opacity` | number | default `1.0` | `0..1`, keyframe-able | Overall opacity |
| `rig.keyframes.x` | array | `[[0.25, 100], [2.75, 500]]` | time order, `t ≥ 0` | X motion curve |
| `rig.ease` | string | `"linear"` | `"linear"` = linear; warna smoothstep | Keyframe easing |

## Experiment

**PowerShell** (repo root se; kuch modify nahi hota):

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
@'
import sys, json
sys.path.insert(0, "src"); sys.path.insert(0, "src/scenes")
import ad_scene

project = json.load(open("academy/examples/character-walk.json", encoding="utf-8"))
scene = project["scenes"][0]
rig = next(e for e in scene["elements"] if e["kind"] == "rig")
for t in (0.25, 0.875, 1.5, 2.125, 2.75, 3.7, 4.0):
    x = ad_scene._prop(rig, "x", t, 0.0)
    a = ad_scene._alpha(rig, t, scene["duration"])
    print(f"t={t:.3f}  x={x:.3f}  alpha={a:.3f}")
print("duration/frames:", scene["duration"], round(scene["duration"] * project["project"]["fps"]))
print("speed design px/s:", (500 - 100) / (2.75 - 0.25))
'@ | & $py -
```

**Expected output (verified 23 Dec 2026):**

```text
t=0.250  x=100.000  alpha=0.000
t=0.875  x=200.000  alpha=1.000
t=1.500  x=300.000  alpha=1.000
t=2.125  x=400.000  alpha=1.000
t=2.750  x=500.000  alpha=1.000
t=3.700  x=500.000  alpha=1.000
t=4.000  x=500.000  alpha=0.000
duration/frames: 4.0 120
speed design px/s: 160.0
```

**Kyun aisa aaya:**

- `_prop` ne linear interpolation ki: `0.875 → 200`, `1.5 → 300`, `2.125 → 400`.
- `2.75` ke baad koi keyframe nahi, isliye `x` aakhri value `500` par clamp hai.
- `_alpha` ne window + fade lagaya: start par 0, fade-in ke baad 1, `3.7` tak 1, end par 0.
- `ease: "linear"` hata kar dobara chalao (temp copy par) to `0.875 → 162.500` aur
  `2.125 → 437.500` milega — smoothstep ka effect.

## Creation project

[Character Walk Across Frame](../../projects/character-walk.md) — isi sample JSON ko copy
karke, keyframe endpoint badal kar, validate karke render karo. Studio walkthrough ke liye
[Moving a character in Studio](../../tutorials/move-a-character-in-studio.md) follow karo.

## Troubleshooting

| Galti | Kya hota hai | Fix |
|---|---|---|
| `x` field badalna jab `keyframes.x` maujood ho | Inspector mein base `x` badalta hai, motion wahi rehti hai | Keyframes section mein time + value dekar `Set key` karo, ya overlay drag karo |
| `x: 100` ko character ka left edge samajhna | Character ka kuch hissa frame ke bahar dikhta hai | `x` root hai; `present` pose mein left = `x − 182` (scale 1.0) |
| `ease` bhool jaana | Motion smoothstep (ease-in/out) hoti hai, constant speed nahi | Constant speed ke liye `"ease": "linear"` |
| `in`/`out` ke bina `start` badalna | Fade nahi hoga, element achaanak dikhega | `start`/`end` ke saath `in`/`out` do |
| `zoom` ya negative scale | Validator / `RigError` | `scale > 0` |
| Output odd dimensions | Encoder error | Even width/height (1080×1920, 540×960) |

## Sources

- AMS code (accessed 2026-12-23): `src/scenes/ad_scene.py` (`DESIGN_W/H` line 32, `_ease`
  58–60, `_prop` 72–88, `_window` 91–103, `_alpha` 106–107, `_draw_rig` 313–332, `render`
  437–472); `src/rig2d.py` (`_root_matrix` 37–41); `src/ad_scene_editor.py` (`KEY_PROPS`
  19–23, `upsert_keyframe` 102–120, `apply_transform` 141–164).
- Sample project: `academy/examples/character-walk.json` (verified: 120 frames, 4.0 s, render PASS).
- Pillow documentation — `Image.transform` (affine transform conventions):
  <https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.transform>
  (accessed 2026-12-23).
