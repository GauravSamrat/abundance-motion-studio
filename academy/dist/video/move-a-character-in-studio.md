<!-- DO NOT EDIT — generated from academy/content/ -->

# Video outline — Move a Character in Studio: X = 100 se 500 tak

> **Tutorial:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio) · **Lesson:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · **Project:** [Character Walk Across Frame — Creation Project](/academy/projects/character-walk)
> **Video status:** ⬜ planned · **Target length:** ~3 min (180 s) · **Tutorial source:** `academy/content/tutorials/move-a-character-in-studio.md`
> **Related:** [Narration script](../scripts/move-a-character-in-studio.md) · [Shot list CSV](move-a-character-in-studio.shots.csv) · [Practice sheet](../exercises/move-a-character-in-studio.md)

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

## Screen-recording plan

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

## Shot list

| Shot | Time | Panel | Action | Expected visual | Caption |
|---|---|---|---|---|---|
| 1 | 0:00–0:15 | Title / final clip | Final MP4 play | Character left se right slide, title upar | "Move a character in Studio" |
| 2 | 0:15–0:40 | Terminal | Copy sample, start Studio | `AMS UI -> http://127.0.0.1:8770` | "Copy sample → start Studio" |
| 3 | 0:40–1:05 | Scenes + Inspector | Click `walk`, select element 4 | Inspector fields + dashed overlay | "Select rig element" |
| 4 | 1:05–1:35 | Viewer + time slider | Scrub 0.25, 1.50, 2.75 | Character invisible → middle → right | "Keyframes = position vs time" |
| 5 | 1:35–2:10 | Inspector → Keyframes | `x`, `2.75`, `650`, `Set key` | Chip `2.75s 650`; scrub 1.50 → 375 | "Change the end keyframe" |
| 6 | 2:10–2:35 | Top bar + Video tab | Validate, Save JSON, Render Draft | `valid OK`, `saved OK`, `Done: …_draft.mp4`; draft plays | "Validate → Save → Draft" |
| 7 | 2:35–3:00 | Top bar + Video tab | Render Final, play MP4 | 1080×1920 final plays | "Final render: 120 frames" |
