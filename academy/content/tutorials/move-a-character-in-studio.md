---
id: "tut-move-a-character-in-studio"
slug: "move-a-character-in-studio"
title: "Move a Character in Studio: X = 100 se 500 tak"
type: "tutorial"
level: "beginner"
track: "01-digital-foundations"
status: "ready"
minutes: 15
lesson: "1.1"
project: "character-walk"
tools: ["AMS Studio (scripts/studio_ui.py)", "PowerShell", "Python venv"]
assets: ["academy/examples/character-walk.json", "assets/library/chr_sample_01"]
downloads: ["examples/character-walk.json"]
video_status: "recorded"
video_seconds: 180
seo_title: "Move a Character in Studio — AMS Academy Tutorial"
seo_description: "AMS Studio mein character ko x = 100 se 500 tak keyframes se move karna — step-by-step, JSON properties aur video plan ke saath."
updated: "2026-12-23"
---

# Move a Character in Studio: X = 100 se 500 tak

> **Status:** ✅ ready (video ⬜ planned) · **Level:** Beginner · **Time:** ~15 min
> **Lesson:** [1.1 Coordinates & Motion](../lessons/01-digital-foundations/01-coordinates-and-motion.md) ·
> **Project:** [Character Walk](../projects/character-walk.md) ·
> **Download:** [character-walk.json](../../examples/character-walk.json)

## 1. Hum kya banane wale hain?

Ek 4-second vertical clip (`1080×1920`, 30 fps) jisme `chr_sample_01` left se entry karke
`x = 100` se `x = 500` tak **2.5 second** mein constant speed se slide karta hai. Title upar
rehta hai, character `present` pose + `smile` expression mein hai, aur start/end par fade hota hai.

Final result: `output/academy_character_walk_final/character_walk.mp4` — 120 frames, 4.0 s.

## 2. Required tools and assets

- AMS repo root: `C:\abundance india\abundance-motion-studio`
- Venv Python: `custom_clips\02_copper_current\.venv\Scripts\python.exe` (Pillow + NumPy installed)
- Studio server: `scripts\studio_ui.py` → <http://127.0.0.1:8770>
- Starter project: [academy/examples/character-walk.json](../../examples/character-walk.json)
- Character asset: `assets/library/chr_sample_01` (`rig.json`, `poses.json`, `layers/`)
- Browser: koi bhi modern browser (Chrome/Edge/Firefox)

**Pehla step — copy banao (original example untouched):**

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
Copy-Item academy\examples\character-walk.json projects\academy_character_walk.json
& $py scripts\studio_ui.py projects\academy_character_walk.json
```

Terminal mein `AMS UI -> http://127.0.0.1:8770  (projects/academy_character_walk.json)` dikhega.
Browser mein `http://127.0.0.1:8770` kholo. Band karne ke liye terminal mein `Ctrl+C`.

## 3. Studio mein kaun sa panel kholna hai?

| Panel | Kahan | Kya karna hai |
|---|---|---|
| **Scenes** | Left sidebar | `walk` scene par click karo (1 scene, `ad_scene · 4s`) |
| **Viewer → Frame** | Center | Frame preview + neeche time slider; `0.00s` se `4.00s` |
| **Inspector → Element** | Right sidebar | Element dropdown mein `4. rig - chr_sample_01 present / smile` select karo |
| **Keyframes** | Inspector ke andar (fields ke neeche) | `x` keyframes chips + naya key set karne ka form |
| **Top bar** | Upar | `Validate`, `Save JSON`, `Render Draft`, `Render Final` |

Rig select karne par preview mein dashed overlay box dikhega. Time slider ko `1.50` par le
jao — character frame ke beech mein dikhega. Inspector ka `x` field **base value** (`100`)
dikhata hai; animated position time ke hisaab se overlay/preview mein dikhti hai.

## 4. Kaun si JSON properties change karni hain?

| Property | Starter value | Kya badal sakte ho | Asar |
|---|---|---|---|
| `rig.x` | `100` | base value; keyframes hone par override | Root ki initial x (base) |
| `rig.keyframes.x` | `[[0.25, 100], [2.75, 500]]` | end value `500 → 650` (practice) | Motion ka endpoint |
| `rig.ease` | `"linear"` | hata do → smoothstep | Constant speed vs ease-in/out |
| `rig.start` | `0.25` | `0.1` etc. | Entry time |
| `rig.in`, `rig.out` | `0.25`, `0.3` | `0.1`–`0.5` | Fade-in / fade-out duration |
| `rig.y` | `1770` | design px | Root ki vertical position |
| `rig.scale` | `1.0` | > 0 | Character ka size |
| `rig.pose`, `rig.expression` | `"present"`, `"smile"` | valid values | Body pose + face |

**Motion formula:** `x(t) = 100 + (500 − 100) × (t − 0.25) / (2.75 − 0.25)` for
`0.25 ≤ t ≤ 2.75`; uske bahar pehli/aakhri key par clamp. Detail lesson 1.1 mein.

## 5. Step-by-step demonstration

1. **Kholo:** upar wale command se Studio start karo aur browser mein `http://127.0.0.1:8770` kholo.
2. **Scene select:** left `Scenes` panel mein `walk` par click karo; viewer `Frame` tab par ho.
3. **Rig select:** right `Inspector → Element` dropdown mein `4. rig - chr_sample_01 present / smile` chuno.
4. **Start key dekho:** time slider `0.25` par le jao. Overlay left mein, character invisible (alpha 0).
   Keyframes section mein `x` ke chips `0.25s 100` aur `2.75s 500` dikhenge.
5. **Middle check:** slider `1.50` par le jao — overlay/character beech mein (`x = 300` design px).
   `2.75` par right side (`x = 500`).
6. **Keyframe badlo (practice):** Keyframes form mein prop `x`, time `2.75`, value `650` daal kar
   `Set key` click karo. Purana `2.75s 500` chip `2.75s 650` ban jayega.
7. **Verify karo:** slider `1.50` par overlay `x = 375` par, `2.125` par `x = 512.5` par.
   Character ka right arm frame ke bahar jaane lagega (root `650 + 538 = 1188 > 1080`).
   Wapas `500` karna ho to time `2.75`, value `500`, `Set key`.
8. **Save:** top bar `Validate` → status `valid OK`; phir `Save JSON` → status `saved OK` aur
   `projects/academy_character_walk.json` update ho jaata hai.
9. **Draft render:** `Render Draft` click karo (540×960, fast). `Render output` dock mein
   `Done: output/academy_character_walk_draft/academy_character_walk_draft.mp4` aane par
   `Video` tab mein draft dekho.
10. **Final render:** `Render Final` click karo (1080×1920, 30 fps, 120 frames). Output:
    `output/academy_character_walk_final/character_walk.mp4` + `character_walk.report.json`.

> **Note:** `Save JSON` aur dono render buttons current in-memory project ko pehle validate
> karke `projects/academy_character_walk.json` mein save karte hain; `Render Draft` ek alag
> `projects/academy_character_walk_draft.json` bhi banata hai (540×960 draft ke liye).

## 6. Expected visual output

- **Viewer:** upar kicker (gold), serif title "Walk across the frame.", subtitle; neeche
  gradient background par character. `t = 0.25` par character invisible, `0.5` tak fade-in,
  `0.25 → 2.75` tak left se right slide, `3.7 → 4.0` fade-out.
- **Motion values (starter):**

| Time `t` | `x` (design px) | `alpha` | Kya dikhega |
|---|---|---|---|
| 0.250 | 100.000 | 0.000 | rig invisible (overlay left) |
| 0.875 | 200.000 | 1.000 | left se thoda andar |
| 1.500 | 300.000 | 1.000 | beech mein |
| 2.125 | 400.000 | 1.000 | beech se right |
| 2.750 | 500.000 | 1.000 | right position |
| 4.000 | 500.000 | 0.000 | fade-out complete |

- **Terminal verification (read-only):**

```powershell
& $py src\engine.py validate projects\academy_character_walk.json
```

Expected: `Project valid` + `valid: true, scenes: 1, frames: 120, duration: 4.0, overlap_frames: 0, segments: 1`.
Final MP4 ke liye `ffprobe` width `1080`, height `1920`, fps `30`, frames `120` dikhayega.

## 7. Common mistakes

| Galti | Kya hota hai | Fix |
|---|---|---|
| Inspector ke `x` field mein `500` likhna jab `keyframes.x` maujood hai | Motion wahi rehti hai; `x` field sirf base value hai | Keyframes form mein time `2.75`, value `500`, `Set key` |
| Keyframe time galat (jaise `2.5` ke bajaye `25`) | Naya key bahut door lag jaata hai, motion badal jaati hai | Time seconds mein (`0..4`), chips check karo |
| `ease: "linear"` hatana | Motion smoothstep ban jaati hai; `0.875` par `162.5` | Constant speed chahiye to `"ease": "linear"` rakho |
| `x = 100` ko left edge samajhna | Character ka left hissa frame ke bahar dikhta hai | `x` root hai; `present` mein left = `x − 182` (scale 1.0) |
| Studio band karke terminal mein `Ctrl+C` na dabana | Port 8770 busy; dobara start fail | Terminal mein `Ctrl+C`, phir dobara start |
| Original `academy/examples/character-walk.json` ko directly edit karna | Downloadable example badal jayega | Pehle `projects/` mein copy banao (section 2) |
| Draft render ko final samajhna | 540×960 milta hai, 1080×1920 nahi | Final ke liye `Render Final` |

## 8. Practice challenge

**Challenge:** starter copy mein `x` ka end keyframe `2.75 s → 650` karo (Studio mein ya copy ki
JSON mein), phir `Validate` + `Render Draft` karo.

**Success criteria:**

1. `t = 1.50` par root `x = 375` ho (`100 + 550 × 0.5`).
2. `t = 2.125` par root `x = 512.5` ho (`100 + 550 × 0.75`).
3. `t = 2.75` par root `x = 650` ho; character ka right arm frame se bahar crop ho
   (`650 + 538 = 1188 > 1080`) — ye intentional hai, kyunki `x` root hai aur `present` pose
   ka right extent `+538` hai.
4. Draft MP4 mein character pehle se zyada right tak jata dikhe.

**Bonus:** copy ki JSON mein `"ease": "linear"` hata kar `t = 0.875` par `x = 162.5` verify karo
(smoothstep). Wapas `"linear"` laga kar `200` par aa jao.

## 9. Downloadable example project

- [character-walk.json](../../examples/character-walk.json) — 4.0 s, 1080×1920@30, 120 frames,
  render `PASS` (verified 23 Dec 2026; cold 27.77 s).
- Ye Academy pilot ka original educational sample hai; ise copy karke practice karo. Asset
  `chr_sample_01` ka licence/provenance `assets/library/chr_sample_01/asset.json` mein dekho.
- Related brief: [Character Walk Across Frame](../projects/character-walk.md).

## Video production (future)

> **Video status:** ⬜ planned · **Target length:** ~3 min (180 s) · **A0 mein sirf plan hai, recording nahi hui.**

### Narration script

| Time | On-screen | Narration (Hinglish) |
|---|---|---|
| 0:00–0:15 | Title card + final clip | "Aaj hum AMS Studio mein ek cutout character ko left se right move karenge — bina koi code likhe." |
| 0:15–0:40 | Terminal + copy command | "Pehle sample project ko `projects` folder mein copy karte hain, taaki original example safe rahe. Phir Studio start karte hain." |
| 0:40–1:05 | Scenes + Inspector | "Left mein `walk` scene hai. Right Inspector mein element number 4 — `chr_sample_01`, pose `present`, expression `smile` — select karte hain." |
| 1:05–1:35 | Time slider 0.25 → 1.50 → 2.75 | "Time 0.25 par character invisible hai. 1.50 par beech mein, 2.75 par right side. Ye teen numbers keyframes se aa rahe hain." |
| 1:35–2:10 | Keyframes form + Set key | "Keyframes section mein prop `x`, time `2.75`, value `650` daal kar `Set key` dabao. Ab 1.50 par character 375 par hai — kyunki speed constant hai." |
| 2:10–2:35 | Validate + Save JSON + Render Draft | "Validate karo, Save JSON dabao, aur Render Draft se 540×960 preview dekho." |
| 2:35–3:00 | Render Final + MP4 | "Aur final render — 1080×1920, 30 frames per second, poore 120 frames. Ab aap khud end value badal kar dekho." |

### Screen-recording plan

- **Resolution:** 1920×1080 desktop capture; browser 100% zoom, Studio full window (Scenes ·
  Viewer · Inspector teeno dikhein). Optional picture-in-picture 9:16 preview.
- **Cursor/highlight:** cursor slow; click se pehle 0.5 s hover; key panels par subtle gold
  highlight (brand `#D6A84E`); text callouts mein exact field names (`prop`, `time`, `value`).
- **Takes:** (1) terminal copy + start, (2) Inspector selection + time scrub, (3) keyframe
  edit `650`, (4) validate/save/draft, (5) final render + playback. Har take ke baad 1 s hold.
- **Cleanup:** recording ke baad `projects/academy_character_walk.json` copy aur
  `output/academy_character_walk_*` delete karo; original example untouched.
- **Captions:** English technical terms (`keyframe`, `ease: linear`, `Render Draft`) screen par
  as-is; narration Hinglish.

### Shot list

| Shot | Time | Panel | Action | Expected visual | Caption |
|---|---|---|---|---|---|
| 1 | 0:00–0:15 | Title / final clip | Final MP4 play | Character left se right slide, title upar | "Move a character in Studio" |
| 2 | 0:15–0:40 | Terminal | Copy sample, start Studio | `AMS UI -> http://127.0.0.1:8770` | "Copy sample → start Studio" |
| 3 | 0:40–1:05 | Scenes + Inspector | Click `walk`, select element 4 | Inspector fields + dashed overlay | "Select rig element" |
| 4 | 1:05–1:35 | Viewer + time slider | Scrub 0.25, 1.50, 2.75 | Character invisible → middle → right | "Keyframes = position vs time" |
| 5 | 1:35–2:10 | Inspector → Keyframes | `x`, `2.75`, `650`, `Set key` | Chip `2.75s 650`; scrub 1.50 → 375 | "Change the end keyframe" |
| 6 | 2:10–2:35 | Top bar + Video tab | Validate, Save JSON, Render Draft | `valid OK`, `saved OK`, `Done: …_draft.mp4`; draft plays | "Validate → Save → Draft" |
| 7 | 2:35–3:00 | Top bar + Video tab | Render Final, play MP4 | 1080×1920 final plays | "Final render: 120 frames" |
