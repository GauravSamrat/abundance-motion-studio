# Abundance India Studio — Creative Technology Academy

> **Understand the science. Master the tools. Create anything.**
>
> **A0 pilot → A1 pipeline.** Ye folder Academy ka **single source of truth** hai.
> Public website bundle, offline Helpbook, tutorial scripts aur video outlines sab isi content se
> `scripts/academy_build.py` (stdlib Python) se generate hote hain. Content sirf yahan edit karo;
> generated targets ko kabhi manually edit mat karo.

---

## 1. Vision

Academy ek **do-surface learning platform** hai:

| | **A. Offline Helpbook (AMS ke andar)** | **B. Public Academy (website par)** |
|---|---|---|
| Kiske liye | Creator/developer jo system andar se samajhna chahta hai | Koi bhi learner jo zero se seekhna chahta hai |
| Content | Poora technical reference, JSON properties, source/module links, experiments, debugging | Beginner-friendly lessons, learning paths, tutorials, interactive demos, assignments, downloads, videos |
| Format | Offline Markdown / single-file HTML | Static web pages — mobile-first, fast, searchable, SEO-ready |
| Source | `academy/content/` se generate hoga | Wahi `academy/content/` se generate hoga |

Har lesson ka flow: **Learn** (concept + science/math) → **Explore** (diagram/experiment) →
**Practice** (Studio tutorial) → **Create** (real project).

---

## 2. One source of truth

**Canonical source = `academy/`.** Content sirf yahan edit hota hai. Baaki sab **generated
targets** hain — unhe kabhi manually edit nahi karna.

```text
academy/  (CANONICAL — yahan edit karo)
  content/paths/*.md          learning paths
  content/lessons/**/*.md     concept lessons
  content/tutorials/*.md      9-step practical + video blocks
  content/projects/*.md       creation briefs
  content/science/*.md        evidence-based science bridges
  examples/*.json             downloadable sample projects
  glossary.json               machine-readable terms
  json-index.json             machine-readable JSON property reference
        │
        │  `python scripts/academy_build.py` (stdlib Python — A1 implemented)
        ├──────────────► docs/academy/            Offline Helpbook (13 files: Markdown + offline.html + examples)
        ├──────────────► academy/dist/web/        Public website bundle (static HTML/Markdown, pages.json, search, sitemap, robots, downloads)
        ├──────────────► academy/dist/scripts/    Narration-ready tutorial scripts
        ├──────────────► academy/dist/video/      Narration + screen-recording plan + shot list (.md + .shots.csv)
        └──────────────► academy/dist/exercises/  Practice sheets (total 49 generated files)
```

A1 generator ne purane 14-file pilot `docs/academy/` ko regenerate karke replace kar diya hai
(ab 13 generated files + 36 files `academy/dist/` mein). Targets ko manually edit mat karo —
`python scripts/academy_build.py --check` drift pakad leta hai. **Website integration (A2)** ke
liye existing website architecture inspect karna alag approval se hoga — is repo mein website
code nahi hai.

Poora contract: [CONTENT-SCHEMA.md](CONTENT-SCHEMA.md).

A1 commands (repo root se, stdlib only):

```powershell
python scripts/academy_build.py            # validate + regenerate all 49 targets
python scripts/academy_build.py --check    # fail if targets drifted (writes nothing)
python scripts/academy_build.py --validate # validate canonical content only
```

---

## 3. A0 pilot — complete vertical slice

Topic: **Coordinates & Motion → Move a character in Studio → Character walk project.**
Pilot slice ki saari files `ready` hain (verified 23 Dec 2026); path `partial` hai kyunki
usme future items bhi listed hain — neeche table mein status dekho.

| Role | File | Kya hai |
|---|---|---|
| Start here | [content/paths/foundations-01.md](content/paths/foundations-01.md) | Beginner path "First Pixels" (partial — pilot slice + planned items) |
| Lesson | [content/lessons/01-digital-foundations/01-coordinates-and-motion.md](content/lessons/01-digital-foundations/01-coordinates-and-motion.md) | X/Y coordinates, design canvas, keyframes, linear vs smoothstep; experiment `x = 100 → 500` |
| Science bridge | [content/science/light-colour-vision.md](content/science/light-colour-vision.md) | Light, trichromatic vision, sRGB vs linear, luminance, contrast — sources ke saath |
| Tutorial | [content/tutorials/move-a-character-in-studio.md](content/tutorials/move-a-character-in-studio.md) | 9-step Studio walkthrough + narration script, recording plan, shot list |
| Project | [content/projects/character-walk.md](content/projects/character-walk.md) | Creation brief + checklist |
| Download | [examples/character-walk.json](examples/character-walk.json) | 4 s, 1080×1920@30, 120 frames, render PASS sample project |
| Lesson | [content/lessons/02-2d-graphics-rigging/02-rigging-poses.md](content/lessons/02-2d-graphics-rigging/02-rigging-poses.md) | Rig hierarchy, pivots, forward kinematics, poses, expressions |
| Tutorial | [content/tutorials/pose-a-cutout-character.md](content/tutorials/pose-a-cutout-character.md) | Studio mein pose/expression badalna + video production blocks |
| Reference | [glossary.json](glossary.json) · [json-index.json](json-index.json) | Machine-readable seed (A1 generator inhi se reference pages banayega) |

**Pilot acceptance:** ek learner path follow karke lesson padh sakta hai, experiment chala
sakta hai, Studio mein character move kar sakta hai, pose/expression badal sakta hai, aur
sample project render kar sakta hai — sab offline aur bina kisi source file ko edit kiye.

---

## 4. A0 mein kya real hai, kya planned

| Cheez | Status |
|---|---|
| Canonical content + schema + sample JSON + reference seeds | ✅ A0 (ye files) |
| Sample project validation + full render | ✅ verified: `PASS`, 120 frames, 4.0 s, 27.77 s (cold, 1080×1920) |
| `docs/academy/` offline Helpbook + `academy/dist/*` | ✅ A1 — regenerate ho gaya: 13 + 36 = 49 files (`scripts/academy_build.py`) |
| Generator (`scripts/academy_build.py`) + `tests/test_academy_build.py` | ✅ A1 — validate/build/`--check`; 32 tests (stdlib unittest) |
| Website routes / UI / search / SEO integration | ⬜ A2 — existing website inspect karke, alag approval se |
| Interactive demos, progress, bookmarks, accounts | ⬜ A3 |
| Video recording / editing / embeds | ⬜ A4 — A0 mein sirf narration, recording plan aur shot list text hai |
| Baaki lessons (colour, layers, keyframes, audio, 3D, AI, …) | ⬜ A0 ke baad, phases mein |

---

## 5. Quick start (read-only / temp output)

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"

# Sample project validate + info (kuch likhta nahi)
& $py src\engine.py validate academy\examples\character-walk.json
& $py src\engine.py info academy\examples\character-walk.json

# A1 Academy pipeline (stdlib only)
& $py scripts\academy_build.py            # validate + regenerate docs/academy/ + academy/dist/
& $py scripts\academy_build.py --check    # drift check (kuch likhta nahi)
& $py scripts\academy_build.py --validate
& $py -X utf8 -m unittest tests.test_academy_build

# Full render — sirf temp folder mein, repo saaf rehta hai
$out = Join-Path $env:TEMP "ams_academy_a0"
& $py src\engine.py render academy\examples\character-walk.json --no-cache --output $out
Remove-Item $out -Recurse -Force
```

Studio mein practice karna ho to pehle copy banao (original example untouched rehta hai):

```powershell
Copy-Item academy\examples\character-walk.json projects\academy_character_walk.json
& $py scripts\studio_ui.py projects\academy_character_walk.json
# Browser: http://127.0.0.1:8770  — band karne ke liye terminal mein Ctrl+C
```

---

## 6. Folder map (A0 ke baad)

```text
academy/
  README.md                 ← ye file
  CONTENT-SCHEMA.md         ← content contract + publishing strategy
  glossary.json             ← 31 pilot terms (seed)
  json-index.json           ← pilot JSON properties (seed)
  content/
    paths/foundations-01.md
    lessons/01-digital-foundations/01-coordinates-and-motion.md
    lessons/02-2d-graphics-rigging/02-rigging-poses.md
    tutorials/move-a-character-in-studio.md
    tutorials/pose-a-cutout-character.md
    projects/character-walk.md
    science/light-colour-vision.md
  examples/
    character-walk.json
  dist/                       ← GENERATED by scripts/academy_build.py (DO NOT EDIT)
    web/  scripts/  video/  exercises/
docs/academy/                 ← GENERATED offline Helpbook (DO NOT EDIT)
  README.md  GLOSSARY.md  JSON-INDEX.md  CONTENT-SCHEMA.md  offline.html
  paths/  lessons/  tutorials/  projects/  science/  examples/
```

Regenerate karne ke liye hamesha `python scripts/academy_build.py` chalao; generated folders ko
manually edit ya delete mat karo.

---

## 7. Content kaise add karein (A0 ke baad)

1. Naya file `academy/content/<type>/...` mein banao; [CONTENT-SCHEMA.md](CONTENT-SCHEMA.md)
   ka frontmatter aur exact `##` headings follow karo.
2. Sirf real AMS files/properties/values likho; experiment khud chala kar output embed karo.
3. Science bridge mein evidence level + sources + `reviewed_on` zaroori hai.
4. Sample project `academy/examples/` mein naya JSON rakho; existing `projects/*.json` ko
   base mat banao — naya file banao.
5. `python scripts/academy_build.py` se saare targets regenerate karo; `--check` se drift
   verify karo; `docs/academy/` ya `academy/dist/` ko manually edit mat karo.
6. `tests/test_academy_build.py` aur `--check` canonical vs generated drift pakadte hain.

---

## 8. Aage ke milestones

| Milestone | Kya | Status / Approval |
|---|---|---|
| **A1 — Publishing pipeline** | Stdlib generator + tests: offline Markdown/HTML, web bundle, scripts, video outlines, exercise sheets; `docs/academy/` regenerate | ✅ Implemented (C3) — 49 targets, 32 tests |
| **A2 — Website inspection + integration** | Existing website repo/architecture inspect karke routes, UI, search, SEO wire karna | ⬜ Next — alag approval |
| **A3 — Interactive + progress** | Interactive demos, progress/bookmarks, accounts | ⬜ Alag approval |
| **A4 — Video production** | Screen recordings, narration, editing, embeds | ⬜ Alag approval |

**Ab kya rukna hai:** A2 website integration ke liye alag approval chahiye. Website code ya video
production is milestone ka hissa nahi hai.
