---
id: "project-character-walk"
slug: "character-walk"
title: "Character Walk Across Frame — Creation Project"
type: "project"
level: "beginner"
track: "01-digital-foundations"
status: "ready"
minutes: 20
path: "foundations-01"
lessons: ["1.1", "2.2"]
tutorials: ["move-a-character-in-studio", "pose-a-cutout-character"]
science: ["light-colour-vision"]
downloads: ["examples/character-walk.json"]
seo_title: "Character Walk Across Frame — AMS Academy Project"
seo_description: "4-second vertical AMS project: chr_sample_01 ko x = 100 se 500 tak keyframes se move karo, validate karo aur render karo."
updated: "2026-12-23"
---

# Character Walk Across Frame — Creation Project

> **Status:** ✅ ready · **Level:** Beginner · **Time:** ~20 min · **Path:** [First Pixels](../paths/foundations-01.md)
> **Lessons:** [1.1 Coordinates & Motion](../lessons/01-digital-foundations/01-coordinates-and-motion.md) · [2.2 Rigging & Poses](../lessons/02-2d-graphics-rigging/02-rigging-poses.md)
> **Tutorials:** [Move a character in Studio](../tutorials/move-a-character-in-studio.md) · [Pose a cutout character](../tutorials/pose-a-cutout-character.md)

## Overview

Ye aapka pehla **complete creation project** hai: ek 4-second, 9:16 vertical clip jisme
`chr_sample_01` left se entry karke frame ke across `x = 100 → 500` tak constant speed se
slide karta hai. Aap sample JSON ko copy karke, validate karke, Studio mein preview karke,
draft aur final MP4 render karoge.

> **Honest note:** `chr_sample_01` mein walk-cycle pose nahi hai — ye **walk-across** motion
> hai (slide + fade, linear timing), full leg walk-cycle nahi. Walk-cycle future rig/pose
> content mein aayega.

## Brief

- **Format:** 1080×1920, 30 fps, 4.0 s (120 frames), `ad_scene` template.
- **Character:** `chr_sample_01`, pose `present`, expression `smile`, root `y = 1770`, `scale = 1.0`.
- **Motion:** `x` keyframes `[[0.25, 100], [2.75, 500]]`, `ease: "linear"` → constant
  `160 design px/s`; `2.75 s` ke baad `x = 500` par clamp.
- **Visibility:** `start = 0.25`, `in = 0.25`, `out = 0.3`, end = scene duration `4.0` →
  `t = 0.25` par alpha 0, `0.5–3.7` par 1, `4.0` par 0.
- **Text:** kicker "ACADEMY PILOT · COORDINATES & MOTION" (gold), serif title "Walk across
  the frame.", subtitle, aur footer "X: 100 → 500 · 2.5 s · ease: linear".
- **Mood:** espresso/gold Academy palette; koi photo nahi — gradient background.

## Deliverables

1. `projects/academy_character_walk.json` — aapka edited project copy.
2. Draft MP4 (540×960): `output/academy_character_walk_draft/academy_character_walk_draft.mp4`.
3. Final MP4 (1080×1920): `output/academy_character_walk_final/character_walk.mp4`.
4. `character_walk.report.json` — render verification report (`status: PASS`).
5. Validation output: 1 scene, 120 frames, 4.0 s, 0 overlap, 1 segment.

## Steps

1. **Copy the starter** (original example untouched):

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
Copy-Item academy\examples\character-walk.json projects\academy_character_walk.json
& $py src\engine.py validate projects\academy_character_walk.json
```

2. **Studio kholo:** `& $py scripts\studio_ui.py projects\academy_character_walk.json` →
   browser `http://127.0.0.1:8770`.
3. **Follow tutorial:** [Move a character in Studio](../tutorials/move-a-character-in-studio.md)
   ke steps 3–9 — time slider `0.25`, `1.50`, `2.75` par character ki position check karo.
4. **Customize (optional):** [Pose a cutout character](../tutorials/pose-a-cutout-character.md)
   ke saath `pose` / `expression` badlo, ya title text edit karo. Original example ko na chhedo.
5. **Validate + Save:** `Validate` (`valid OK`) → `Save JSON` (`saved OK`).
6. **Render:** `Render Draft` se 540×960 preview dekho, phir `Render Final` se 1080×1920 MP4.
7. **Verify:** `& $py src\engine.py validate projects\academy_character_walk.json` aur report
   mein `status: PASS`, `frames: 120`, `duration: 4.0` check karo.

**CLI alternative (Studio ke bina, temp output):**

```powershell
$out = Join-Path $env:TEMP "ams_character_walk"
& $py src\engine.py render projects\academy_character_walk.json --no-cache --output $out
Remove-Item $out -Recurse -Force
```

Verified sample render (23 Dec 2026): `PASS`, 120 frames, 4.0 s, 27.77 s cold, 236.53 KB,
1080×1920@30.

## Checklist

- [ ] `engine validate` → `Project valid`, `scenes: 1`, `frames: 120`, `duration: 4.0`, `overlap_frames: 0`, `segments: 1`.
- [ ] `x` at `t = 0.25 → 100`, `0.875 → 200`, `1.5 → 300`, `2.125 → 400`, `2.75 → 500`; uske baad `500` par clamp.
- [ ] `alpha` at `t = 0.25 → 0`, `0.875 → 1`, `3.7 → 1`, `4.0 → 0`.
- [ ] `present` pose, scale 1.0: `x = 500` par character extents left `318`, right `1038`, top `1039`, bottom `1853` — frame ke andar.
- [ ] Title/subtitle/footer readable; footer rig ke baad draw hota hai (overlap na ho).
- [ ] Final MP4 `1080×1920`, 30 fps, 120 frames, 4.0 s; report `status: PASS`.
- [ ] Existing `projects/*.json`, `assets/`, `src/`, `tests/` untouched.

## Troubleshooting

| Symptom | Shayad ye galti | Fix |
|---|---|---|
| Character move nahi ho raha | Inspector ke base `x` field ko edit kiya, keyframe ko nahi | Keyframes form: prop `x`, time, value → `Set key`; ya overlay drag |
| Motion ease-in/out lag rahi hai | `"ease": "linear"` hat gaya | JSON mein wapas `"ease": "linear"` daalo |
| Character shuru mein hi frame ke bahar | `x = 100` root hai; left extent `−182` | Left se entry intentional hai; `x` badhakar `200` karo |
| Render fail: project invalid | Koi range/path galat (jaise `in` negative, `scale ≤ 0`) | Studio status bar ka error padho; `Validate` chalao |
| Draft 1080×1920 nahi hai | Draft hamesha 540×960 hota hai | Final ke liye `Render Final` |
| Output file na mile | Draft/final alag folders mein hain | Draft: `output/academy_character_walk_draft/…`; Final: `output/academy_character_walk_final/character_walk.mp4` |

## Downloads

- [character-walk.json](../../examples/character-walk.json) — starter project (new
  Academy sample, not an existing `projects/` file).
- Related science reading: [Light, Colour & Vision](../science/light-colour-vision.md) —
  ivory/gold text ka dark background par contrast.
- Related lesson: [1.1 Coordinates & Motion](../lessons/01-digital-foundations/01-coordinates-and-motion.md) ·
  [2.2 Rigging & Poses](../lessons/02-2d-graphics-rigging/02-rigging-poses.md).
