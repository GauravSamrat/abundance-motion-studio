<!-- DO NOT EDIT — generated from academy/content/ -->

# Narration script — Pose a Cutout Character: Present, Wave & Expressions

> **Tutorial:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character) · **Lesson:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses) · **Project:** [Character Walk Across Frame — Creation Project](/academy/projects/character-walk)
> **Video status:** ⬜ planned · **Target length:** ~2.5 min (150 s) · **Tutorial source:** `academy/content/tutorials/pose-a-cutout-character.md`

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

## Step cues (tutorial walkthrough)

1. **Kholo:** section 2 ke command se Studio start karo; browser mein `http://127.0.0.1:8770`.
2. **Scene + time:** left `Scenes` mein `walk` click karo; time slider `1.50` par le jao.
3. **Rig select:** `Inspector → Element` dropdown mein `4. rig - chr_sample_01 present / smile`
   chuno. Fields mein `pose: present`, `expression: smile` dikhega; character right arm right
   side faila kar smile kar raha hai.
4. **Pose badlo, expression same rakho:** `pose` dropdown `neutral` karo. Character ke arms
   neeche aa jayenge, par face **smile hi rahega** — kyunki `expression` explicit `"smile"` hai.
   Ye step yaad rakho: pose default tabhi lagta hai jab expression blank ho.
5. **Expression blank karo:** `expression` dropdown `(pose default)` chuno. Ab face neutral ho
   jayega (kyunki pose `neutral` hai). JSON se `expression` key hat gayi.
6. **Pose defaults dekho:** ab `pose` ko `present` karo → right arm out + **smile** (pose
   default); phir `wave` karo → right hand upar + **delight** (raised brows, happy eyes, open
   mouth). Expression field blank hi rehne do.
7. **Explicit override try karo:** pose `wave` par rehne do; `expression` dropdown `smile`
   chuno → body wave hi rahegi, face smile ban jayega. Wapas `(pose default)` karo → delight
   wapas aa jayega.
8. **Final chuno:** pose `wave`, expression `(pose default)` (ya explicit `delight`) rakho.
   `Validate` → status `valid OK`; `Save JSON` → `saved OK`.
9. **Draft + Final render:** `Render Draft` (540×960) → `Video` tab mein dekho; `Render Final`
   (1080×1920) → `output/academy_pose_lab_final/character_walk.mp4`.

> **Tip:** `Save JSON` aur render buttons current project ko `projects/academy_pose_lab.json`
> mein save karte hain. `Render Draft` alag `projects/academy_pose_lab_draft.json` (540×960)
> banata hai; original `academy/examples/character-walk.json` untouched rehta hai.

## Recording plan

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

## Tools, assets & downloads

- **Tool:** `AMS Studio (scripts/studio_ui.py)`
- **Tool:** `PowerShell`
- **Tool:** `Python venv`
- **Asset:** `academy/examples/character-walk.json`
- **Asset:** `assets/library/chr_sample_01`
- **Download:** [character-walk.json](/academy/downloads/examples/character-walk.json) (`academy/examples/character-walk.json`)

Video outline: [`video/pose-a-cutout-character.md`](../video/pose-a-cutout-character.md) · Shot list CSV: [`video/pose-a-cutout-character.shots.csv`](../video/pose-a-cutout-character.shots.csv) · Practice sheet: [`exercises/pose-a-cutout-character.md`](../exercises/pose-a-cutout-character.md)
