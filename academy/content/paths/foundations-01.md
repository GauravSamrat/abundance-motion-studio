---
id: "path-foundations-01"
slug: "foundations-01"
title: "First Pixels — Beginner Learning Path"
type: "path"
level: "beginner"
track: "paths"
status: "partial"
minutes: 120
outcomes: ["Pixels, coordinates aur design canvas ko simple math se samajhna", "AMS Studio mein character ko keyframes se move karna", "Cutout character ki pose aur expression badalna", "Light, colour aur contrast ka evidence-based science base"]
lessons: ["1.1", "2.2"]
tutorials: ["move-a-character-in-studio", "pose-a-cutout-character"]
projects: ["character-walk"]
science: ["light-colour-vision"]
seo_title: "First Pixels — Beginner Path | AMS Academy"
seo_description: "Zero se shuru karo: pixels, coordinates, Studio mein character movement, rigging aur science base."
updated: "2026-12-23"
---

# First Pixels — Beginner Learning Path

> **Status:** 🟡 partial (A0 vertical slice ready; baaki items planned) · **Level:** Beginner ·
> **Time:** ~120 min (pilot slice ~110 min) · **Updated:** 2026-12-23

## Outcomes

Is path ke baad learner:

1. Samajh sakega ki image pixels ka grid kya hai, design canvas 1080×1920 kya hai, aur
   `x`/`y` coordinates screen par kahan land karte hain.
2. AMS Studio mein `chr_sample_01` ko keyframes se left se right move kar sakega aur
   linear vs smoothstep timing ka farq bata sakega.
3. Cutout character ki `pose` aur `expression` badal sakega, aur samajh sakega ki pivot aur
   parent chain kaise kaam karte hain.
4. Light, human colour vision, sRGB aur contrast ratio ka basic science samajh sakega —
   sources ke saath, bina medical claims ke.

## Path

| # | Item | Type | Status | Time | Kya karega |
|---|---|---|---|---|---|
| 1 | [1.1 — Coordinates & Motion](../lessons/01-digital-foundations/01-coordinates-and-motion.md) | Lesson | ✅ ready | 20 min | Design canvas, `x`/`y`, keyframes, linear motion; experiment `x = 100 → 500` |
| 2 | [Light, Colour & Vision](../science/light-colour-vision.md) | Science bridge | ✅ ready | 15 min | Trichromatic vision, sRGB vs linear light, luminance, WCAG contrast; worked example + sources |
| 3 | [Move a character in Studio](../tutorials/move-a-character-in-studio.md) | Tutorial | ✅ ready | 15 min | 9-step Studio walkthrough + video production blocks |
| 4 | [Character Walk Across Frame](../projects/character-walk.md) | Project | ✅ ready | 20 min | [Sample JSON](../../examples/character-walk.json) ko copy karke 4 s clip complete karna |
| 5 | [2.2 — Rigging: Pivots, Poses & Expressions](../lessons/02-2d-graphics-rigging/02-rigging-poses.md) | Lesson | ✅ ready | 25 min | Rig tree, pivots, forward kinematics, pose/expression |
| 6 | [Pose a cutout character](../tutorials/pose-a-cutout-character.md) | Tutorial | ✅ ready | 15 min | Studio mein pose/expression badalna + video blocks |
| 7 | 1.2 — Colour, Alpha & Grade | Lesson | ⬜ planned | 25 min | RGB/hex, alpha compositing, grade LUT |
| 8 | Shapes & First Frame | Lesson | ⬜ planned | 20 min | Shapes, layout, pehla complete frame |
| 9 | Keyframes & Easing Deep Dive | Lesson | ⬜ planned | 25 min | Multi-keyframe curves, smoothstep vs linear, timing |

> **Note:** A0 mein sirf items 1–6 ready hain. Items 7–9 future content phases mein aayenge;
> tab tak purana offline Helpbook (`docs/academy/`) optional reading ki tarah dekh sakte ho
> (wo A1 mein is canonical content se regenerate hoga).

## Prerequisite graph

```text
1.1 Coordinates & Motion ──► Move a character in Studio ──► Character Walk (project)
        │                              ▲
        │                              │ (same sample project)
        └──► 2.2 Rigging & Poses ──► Pose a cutout character
                    │
Light, Colour & Vision (science, kisi bhi waqt padho — 1.1 ke baad recommended)
```

- **1.1** kisi prerequisite ke bina shuru ho sakta hai.
- **2.2** ke liye 1.1 ka coordinate/transform base kaafi hai; 1.3 matrices optional deep dive.
- **Science bridge** ko 1.1 ke baad padho taaki pixel/RGB/contrast ka connection clear ho.

## How to use

1. **Learn:** 1.1 padho, formulas copy karke khud calculate karo.
2. **Explore:** lesson ka experiment chalao; output apne numbers se match karo.
3. **Practice:** tutorial follow karo — sample JSON ko `projects/` mein copy karke Studio kholo.
4. **Create:** project brief ke checklist ke saath apna clip render karo.
5. **Go deeper:** 2.2 + pose tutorial se character ko expressive banao.

Har experiment read-only ya temp copy par chalta hai; `projects/*.json` original files ko
edit mat karo. Har lesson ke `## Experiment` snippet ko repo root se copy karke chalao —
PowerShell preamble aur safe rules wahin diye hain.

## Next

- **A1:** is path ke baaki lessons (colour, shapes, keyframes), web bundle aur search index.
- **Related:** [Academy home](../../README.md) · [Content schema](../../CONTENT-SCHEMA.md) ·
  [Glossary](../../glossary.json) · [JSON index](../../json-index.json)
