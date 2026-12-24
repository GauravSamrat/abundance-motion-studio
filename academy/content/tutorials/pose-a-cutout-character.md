---
id: "tut-pose-a-cutout-character"
slug: "pose-a-cutout-character"
title: "Pose a Cutout Character: Present, Wave & Expressions"
type: "tutorial"
level: "intermediate"
track: "02-2d-graphics-rigging"
status: "ready"
minutes: 15
lesson: "2.2"
project: "character-walk"
tools: ["AMS Studio (scripts/studio_ui.py)", "PowerShell", "Python venv"]
assets: ["academy/examples/character-walk.json", "assets/library/chr_sample_01"]
downloads: ["examples/character-walk.json"]
video_status: "planned"
video_seconds: 150
seo_title: "Pose a Cutout Character in Studio — AMS Academy Tutorial"
seo_description: "AMS Studio mein chr_sample_01 ki pose aur expression badalna — neutral, present, wave, smile aur delight; video plan ke saath."
updated: "2026-12-23"
---

# Pose a Cutout Character: Present, Wave & Expressions

> **Status:** ✅ ready (video ⬜ planned) · **Level:** Intermediate · **Time:** ~15 min
> **Lesson:** [2.2 Rigging: Pivots, Poses & Expressions](../lessons/02-2d-graphics-rigging/02-rigging-poses.md) ·
> **Project:** [Character Walk](../projects/character-walk.md) ·
> **Download:** [character-walk.json](../../examples/character-walk.json)

## 1. Hum kya banane wale hain?

`chr_sample_01` cutout character ki **body pose** (`neutral`, `present`, `wave`) aur **face
expression** (`neutral`, `smile`, `delight`) ko Studio se badalna, aur ye samajhna ki pose ka
default expression kab lagta hai aur explicit `expression` kab override karta hai.

Final result: wahi 4-second clip, par character `wave` pose mein right hand upar + `delight`
face ke saath — ya aapka chuna hua pose/expression combination. Render output:
`output/academy_pose_lab_final/character_walk.mp4`.

> **Note:** `pose` aur `expression` **keyframe-able nahi hain** — ye poore element par static
> rehte hain. Mid-scene pose change karne ke liye do rig elements (alag `start`/`end`) use
> karo; ek hi rig ka pose time ke saath nahi badalta.

## 2. Required tools and assets

- AMS repo root: `C:\abundance india\abundance-motion-studio`
- Venv Python: `custom_clips\02_copper_current\.venv\Scripts\python.exe`
- Studio server: `scripts\studio_ui.py` → <http://127.0.0.1:8770>
- Starter project: [academy/examples/character-walk.json](../../examples/character-walk.json)
- Character asset: `assets/library/chr_sample_01` — `rig.json` (parts, slots, expressions),
  `poses.json` (3 poses), `layers/` (PNG cutouts)

**Naya practice copy (tutorial 1 ki copy se alag):**

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
Copy-Item academy\examples\character-walk.json projects\academy_pose_lab.json
& $py scripts\studio_ui.py projects\academy_pose_lab.json
```

Browser mein `http://127.0.0.1:8770` kholo; band karne ke liye terminal mein `Ctrl+C`.

## 3. Studio mein kaun sa panel kholna hai?

| Panel | Kahan | Kya karna hai |
|---|---|---|
| **Scenes** | Left sidebar | `walk` scene select karo |
| **Viewer → Frame** | Center | Time slider `1.50` par le jao (character beech mein, `x = 300` design px) |
| **Inspector → Element** | Right sidebar | Dropdown mein `4. rig - chr_sample_01 present / smile` select karo |
| **Pose / Expression fields** | Inspector ke top fields | `pose` dropdown: neutral / present / wave; `expression` dropdown: `(pose default)` / neutral / smile / delight |
| **Top bar** | Upar | `Validate`, `Save JSON`, `Render Draft`, `Render Final` |

`expression` dropdown mein **`(pose default)`** ka matlab hai JSON mein `expression` key
hata do — phir pose apna default expression use karega. Koi bhi explicit expression chuno
to wahi face lagega, chahe pose kuch bhi ho.

## 4. Kaun si JSON properties change karni hain?

| Property | Starter value | Badal kar | Asar |
|---|---|---|---|
| `rig.pose` | `"present"` | `"neutral"` / `"present"` / `"wave"` | Body joints ki rotation (`poses.json` se) |
| `rig.expression` | `"smile"` | hata do / `"neutral"` / `"smile"` / `"delight"` | Face slots (`brows`, `eyes`, `mouth`) ka pick |
| `poses.poses.wave.root.rotation` | `1.5` | number (deg) | Wave pose ka root tilt |
| `poses.poses.wave.parts.upper_arm_r.rotation` | `-138.0` | number (deg) | Right shoulder ka rotation |
| `poses.poses.wave.parts.forearm_r.rotation` | `-28.0` | number (deg) | Right elbow ka rotation |
| `rig.expressions.delight` | `{brows: raised, eyes: happy, mouth: open}` | existing variants ka combination | Naya expression naam (asset file edit) |

- **Expression resolution:** `element.expression` (agar diya ho) → warna `pose.expression` →
  warna `"neutral"`. Isliye sample mein `expression: "smile"` explicit hai; sirf `pose`
  badalne se face `smile` hi rahega.
- **Pose default:** `neutral → neutral`, `present → smile`, `wave → delight`.
- **Blank expression JSON mein:** key **hatao** (ya `null`), `"expression": ""` mat likho —
  empty string unknown expression ban kar `RigError` dega. Studio blank chunne par key delete
  kar deta hai.

## 5. Step-by-step demonstration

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

## 6. Expected visual output

**Preview (540×960):** root `(x=300, y=1770)` design → canvas `(150, 885)` at `t = 1.50`;
character top ~`1039 × 0.5 = 519.5` px, bottom ~`926.5` px.

| Pose | Default expression | Dikhne mein kya badalta hai |
|---|---|---|
| `neutral` | `neutral` | Dono arms neeche; face neutral (brows neutral, eyes open, mouth neutral) |
| `present` | `smile` | Right arm right side faila (`upper_arm_r −58°`, `forearm_r −34°`); relaxed brows + smile |
| `wave` | `delight` | Right hand upar (`upper_arm_r −138°`, `forearm_r −28°`); raised brows, happy eyes, open mouth |

| Expression | brows | eyes | mouth |
|---|---|---|---|
| `neutral` | neutral | open | neutral |
| `smile` | relaxed | open | smile |
| `delight` | raised | happy | open |

- **Render outputs:** draft `output/academy_pose_lab_draft/academy_pose_lab_draft.mp4`
  (540×960); final `output/academy_pose_lab_final/character_walk.mp4` (1080×1920@30, 120 frames,
  4.0 s).
- **Terminal check (read-only):**

```powershell
& $py src\engine.py validate projects\academy_pose_lab.json
```

Expected: `Project valid` + `scenes: 1, frames: 120, duration: 4.0, overlap_frames: 0, segments: 1`.

## 7. Common mistakes

| Galti | Kya hota hai | Fix |
|---|---|---|
| Sirf `pose` badalna aur default expression expect karna | Explicit `expression` (sample mein `"smile"`) bana rehta hai | `expression` ko `(pose default)` karo (JSON se key hatao) |
| JSON mein `"expression": ""` likhna | `RigError: Unknown expression ''` | Key hatao ya `null` do; Studio blank option use karo |
| Pose/expression ko keyframe karna | Koi effect nahi; static value hi chalti hai | Do rig elements ya future pose-swap |
| `x, y` ko character ka top-left samajhna | `wave` mein top `y − 768 × scale` tak jaata hai | Extents table (lesson 2.2) se check karo |
| `pose` ki spelling galat (`wav`, `Wave`) | `RigError: Unknown pose '…'; available: ['neutral', 'present', 'wave']` | Studio dropdown use karo |
| `wave` ke saath `smile` reh jaana | Face delight ke bajaye smile dikhta hai | Blank `(pose default)` ya explicit `delight` |
| Original example file directly edit karna | Downloadable sample badal jayega | `projects/academy_pose_lab.json` copy par kaam karo |

## 8. Practice challenge

**Challenge:** practice copy mein ye sequence banao aur har step ka face/body observe karo:

1. `pose = wave`, `expression = (pose default)` → right hand upar, face **delight**.
2. Wahi pose, `expression = smile` → body same, face **smile**.
3. Wahi pose, `expression = neutral` → body same, face **neutral**.
4. Wapas `(pose default)` → delight.

**Success criteria:**

1. Aap bata sako ki blank expression par `wave` ke teeno slots kya pick karta hai:
   `brows: raised`, `eyes: happy`, `mouth: open`.
2. Explicit `smile` par picks `brows: relaxed`, `eyes: open`, `mouth: smile` hote hain —
   body phir bhi wave rehti hai.
3. `Save JSON` ke baad `projects/academy_pose_lab.json` mein aapke chune hue pose/expression
   ke saath `Validate` pass ho.
4. Draft render mein character `t = 1.50` par beech mein, right hand upar dikhe.

**Bonus:** copy ki JSON mein `pose` `"present"`, `expression` `"delight"` karke dekho — right
arm right side faila hoga par face delight hoga (pose aur expression independent hain).

## 9. Downloadable example project

- [character-walk.json](../../examples/character-walk.json) — starter sample (pose
  `present`, expression `smile`), 4.0 s, 1080×1920@30, 120 frames, render `PASS`.
- Project brief: [Character Walk Across Frame](../projects/character-walk.md).
- Asset licence/provenance: `assets/library/chr_sample_01/asset.json`; rig data:
  `rig.json`, `poses.json`.

## Video production (future)

> **Video status:** ⬜ planned · **Target length:** ~2.5 min (150 s) · **A0 mein sirf plan hai, recording nahi hui.**

### Narration script

| Time | On-screen | Narration (Hinglish) |
|---|---|---|
| 0:00–0:15 | Final clip (`wave` + delight) | "Ab hum cutout character ko sirf move nahi karenge — usko pose aur expression denge." |
| 0:15–0:35 | Terminal copy + start | "Sample ko `academy_pose_lab.json` naam se copy karke Studio kholte hain." |
| 0:35–0:55 | Inspector element 4 | "Time 1.50 par character beech mein hai. Inspector mein pose `present` aur expression `smile` dikh raha hai." |
| 0:55–1:20 | Pose dropdown → neutral | "Pose `neutral` karte hain — arms neeche aa gaye, par face smile hi hai. Kyunki expression explicit `smile` hai." |
| 1:20–1:45 | Expression → (pose default), phir pose present/wave | "Expression blank karte hain. Ab pose apna default expression laata hai: present par smile, wave par delight." |
| 1:45–2:10 | Wave + explicit smile | "Wave ke saath smile force karo — body wave, face smile. Pose aur expression independent hain." |
| 2:10–2:30 | Validate, Save, Render Draft/Final | "Default wapas laao, validate karo, save karo, aur draft aur final render dekho." |

### Screen-recording plan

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

### Shot list

| Shot | Time | Panel | Action | Expected visual | Caption |
|---|---|---|---|---|---|
| 1 | 0:00–0:15 | Title / final clip | Final MP4 play | Character wave + delight | "Pose a cutout character" |
| 2 | 0:15–0:35 | Terminal | Copy sample, start Studio | `AMS UI -> http://127.0.0.1:8770` | "Copy → start Studio" |
| 3 | 0:35–0:55 | Inspector | Select rig, time 1.50 | `pose: present`, `expression: smile` | "Pose + expression fields" |
| 4 | 0:55–1:20 | Pose dropdown | Select `neutral` | Arms down, face still smile | "Pose changes, expression persists" |
| 5 | 1:20–1:45 | Expression dropdown | Select `(pose default)`, cycle pose | neutral → neutral; present → smile; wave → delight | "Pose default expression" |
| 6 | 1:45–2:10 | Expression dropdown | On wave, select `smile` | Body wave, face smile | "Explicit override" |
| 7 | 2:10–2:30 | Top bar + Video tab | Validate, Save JSON, Render Draft, Render Final | `valid OK`, `saved OK`, draft/final play | "Validate → Save → Render" |
