<!-- DO NOT EDIT — generated from academy/content/ -->

# Narration script — Move a Character in Studio: X = 100 se 500 tak

> **Tutorial:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio) · **Lesson:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · **Project:** [Character Walk Across Frame — Creation Project](/academy/projects/character-walk)
> **Video status:** ⬜ planned · **Target length:** ~3 min (180 s) · **Tutorial source:** `academy/content/tutorials/move-a-character-in-studio.md`

## Narration script

| Time | On-screen | Narration (Hinglish) |
|---|---|---|
| 0:00–0:15 | Title card + final clip | "Aaj hum AMS Studio mein ek cutout character ko left se right move karenge — bina koi code likhe." |
| 0:15–0:40 | Terminal + copy command | "Pehle sample project ko `projects` folder mein copy karte hain, taaki original example safe rahe. Phir Studio start karte hain." |
| 0:40–1:05 | Scenes + Inspector | "Left mein `walk` scene hai. Right Inspector mein element number 4 — `chr_sample_01`, pose `present`, expression `smile` — select karte hain." |
| 1:05–1:35 | Time slider 0.25 → 1.50 → 2.75 | "Time 0.25 par character invisible hai. 1.50 par beech mein, 2.75 par right side. Ye teen numbers keyframes se aa rahe hain." |
| 1:35–2:10 | Keyframes form + Set key | "Keyframes section mein prop `x`, time `2.75`, value `650` daal kar `Set key` dabao. Ab 1.50 par character 375 par hai — kyunki speed constant hai." |
| 2:10–2:35 | Validate + Save JSON + Render Draft | "Validate karo, Save JSON dabao, aur Render Draft se 540×960 preview dekho." |
| 2:35–3:00 | Render Final + MP4 | "Aur final render — 1080×1920, 30 frames per second, poore 120 frames. Ab aap khud end value badal kar dekho." |

## Step cues (tutorial walkthrough)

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

## Recording plan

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

## Tools, assets & downloads

- **Tool:** `AMS Studio (scripts/studio_ui.py)`
- **Tool:** `PowerShell`
- **Tool:** `Python venv`
- **Asset:** `academy/examples/character-walk.json`
- **Asset:** `assets/library/chr_sample_01`
- **Download:** [character-walk.json](/academy/downloads/examples/character-walk.json) (`academy/examples/character-walk.json`)

Video outline: [`video/move-a-character-in-studio.md`](../video/move-a-character-in-studio.md) · Shot list CSV: [`video/move-a-character-in-studio.shots.csv`](../video/move-a-character-in-studio.shots.csv) · Practice sheet: [`exercises/move-a-character-in-studio.md`](../exercises/move-a-character-in-studio.md)
