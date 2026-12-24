<!-- DO NOT EDIT — generated from academy/content/ -->

# Video outline — Pose a Cutout Character: Present, Wave & Expressions

> **Tutorial:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character) · **Lesson:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses) · **Project:** [Character Walk Across Frame — Creation Project](/academy/projects/character-walk)
> **Video status:** ⬜ planned · **Target length:** ~2.5 min (150 s) · **Tutorial source:** `academy/content/tutorials/pose-a-cutout-character.md`
> **Related:** [Narration script](../scripts/pose-a-cutout-character.md) · [Shot list CSV](pose-a-cutout-character.shots.csv) · [Practice sheet](../exercises/pose-a-cutout-character.md)

## Narration script

| Time | On-screen | Narration (Hinglish) |
|---|---|---|
| 0:00–0:15 | Final clip (`wave` + delight) | "Ab hum cutout character ko sirf move nahi karenge — usko pose aur expression denge." |
| 0:15–0:35 | Terminal copy + start | "Sample ko `academy_pose_lab.json` naam se copy karke Studio kholte hain." |
| 0:35–0:55 | Inspector element 4 | "Time 1.50 par character beech mein hai. Inspector mein pose `present` aur expression `smile` dikh raha hai." |
| 0:55–1:20 | Pose dropdown → neutral | "Pose `neutral` karte hain — arms neeche aa gaye, par face smile hi hai. Kyunki expression explicit `smile` hai." |
| 1:20–1:45 | Expression → (pose default), phir pose present/wave | "Expression blank karte hain. Ab pose apna default expression laata hai: present par smile, wave par delight." |
| 1:45–2:10 | Wave + explicit smile | "Wave ke saath smile force karo — body wave, face smile. Pose aur expression independent hain." |
| 2:10–2:30 | Validate, Save, Render Draft/Final | "Default wapas laao, validate karo, save karo, aur draft aur final render dekho." |

## Screen-recording plan

- **Resolution:** 1920×1080 desktop capture; Studio full window; Inspector ke `pose` aur
  `expression` dropdowns zoom/highlight taaki values clearly dikhein.
- **Cursor/highlight:** dropdown kholne se pehle hover; `(pose default)` option par gold
  callout; face ka close-up dikhane ke liye preview par 1.3× zoom crop.
- **Takes:** (1) copy + start, (2) element select + time 1.50, (3) pose neutral + explicit smile
  persists, (4) expression blank + pose present/wave defaults, (5) override wave + smile,
  (6) validate/save/render. Har pose change par 1 s hold.
- **Cleanup:** `projects/academy_pose_lab.json`, `projects/academy_pose_lab_draft.json`, aur
  `output/academy_pose_lab_*` delete karo; original sample untouched.
- **Captions:** pose/expression names English mein as-is; explanation Hinglish.

## Shot list

| Shot | Time | Panel | Action | Expected visual | Caption |
|---|---|---|---|---|---|
| 1 | 0:00–0:15 | Title / final clip | Final MP4 play | Character wave + delight | "Pose a cutout character" |
| 2 | 0:15–0:35 | Terminal | Copy sample, start Studio | `AMS UI -> http://127.0.0.1:8770` | "Copy → start Studio" |
| 3 | 0:35–0:55 | Inspector | Select rig, time 1.50 | `pose: present`, `expression: smile` | "Pose + expression fields" |
| 4 | 0:55–1:20 | Pose dropdown | Select `neutral` | Arms down, face still smile | "Pose changes, expression persists" |
| 5 | 1:20–1:45 | Expression dropdown | Select `(pose default)`, cycle pose | neutral → neutral; present → smile; wave → delight | "Pose default expression" |
| 6 | 1:45–2:10 | Expression dropdown | On wave, select `smile` | Body wave, face smile | "Explicit override" |
| 7 | 2:10–2:30 | Top bar + Video tab | Validate, Save JSON, Render Draft, Render Final | `valid OK`, `saved OK`, draft/final play | "Validate → Save → Render" |
