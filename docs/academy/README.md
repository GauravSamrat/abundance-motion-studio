<!-- DO NOT EDIT — generated from academy/content/ -->

# AMS Academy — Offline Helpbook

> Generated from `academy/content/` by `scripts/academy_build.py` — is target ko manually edit mat karo. Canonical content `academy/` mein hai.

**Start here:** [First Pixels — Beginner Learning Path](paths/foundations-01.md) · [Single-file HTML: offline.html](offline.html) · [Glossary](GLOSSARY.md) · [JSON reference](JSON-INDEX.md)

> **Recommended path:** [First Pixels — Beginner Learning Path](paths/foundations-01.md) — partial, Beginner, ~120 min

## Learning path

- [First Pixels — Beginner Learning Path](paths/foundations-01.md) — Beginner · ~120 min · 🟡 Partial — Zero se shuru karo: pixels, coordinates, Studio mein character movement, rigging aur science base.

## Lessons

| Lesson | Title | Level | Time | Status |
|---|---|---|---|---|
| 1.1 | [Coordinates & Motion: X, Y aur Pehla Move](lessons/coordinates-and-motion.md) | Beginner | 20 min | ✅ Ready |
| 2.2 | [Rigging: Pivots, Poses & Expressions](lessons/rigging-poses.md) | Intermediate | 25 min | ✅ Ready |

## Tutorials

- [Move a Character in Studio: X = 100 se 500 tak](tutorials/move-a-character-in-studio.md) — Beginner · ~15 min · ✅ Ready — AMS Studio mein character ko x = 100 se 500 tak keyframes se move karna — step-by-step, JSON properties aur video plan ke saath.
- [Pose a Cutout Character: Present, Wave & Expressions](tutorials/pose-a-cutout-character.md) — Intermediate · ~15 min · ✅ Ready — AMS Studio mein chr_sample_01 ki pose aur expression badalna — neutral, present, wave, smile aur delight; video plan ke saath.

## Projects

- [Character Walk Across Frame — Creation Project](projects/character-walk.md) — Beginner · ~20 min · ✅ Ready — 4-second vertical AMS project: chr_sample_01 ko x = 100 se 500 tak keyframes se move karo, validate karo aur render karo.

## Science bridges

- [Light, Colour & Vision: Pixels se Screen tak](science/light-colour-vision.md) — Beginner · ~15 min · ✅ Ready · reviewed 2026-12-23 — Light, trichromatic vision, sRGB vs linear light, luminance aur contrast — formulas, worked example, AMS connection aur cited sources.

## Reference

- [Glossary](GLOSSARY.md) — 31 terms
- [JSON reference](JSON-INDEX.md) — 87 properties
- [Content schema](CONTENT-SCHEMA.md) — canonical content contract
- [offline.html](offline.html) — single-file HTML Helpbook (sab pages ek file mein)

## Downloads

- [character-walk.json](examples/character-walk.json) — Sample project · 1080×1920 · 30 fps · 4 s · 120 frames · 1 scene · 5 elements · 2,429 bytes (`academy/examples/character-walk.json`)
- [CONTENT-SCHEMA.md](CONTENT-SCHEMA.md) — Canonical contract · Content contract & publishing schema (canonical source copy). · 13,341 bytes (`academy/CONTENT-SCHEMA.md`)

## Regenerate / verify

Repo root se chalao (stdlib Python only):

```powershell
python scripts/academy_build.py           # validate + regenerate all targets
python scripts/academy_build.py --check   # fail if generated targets are stale
```

Generated headers ke bina koi file edit mat karo — `--check` stale target pakad leta hai.
