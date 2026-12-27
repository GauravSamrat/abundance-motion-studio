# Time Traveller x approved Victorian room — integration & motion test

First character integration test for `projects/time_machine_ch1`: the generated
**Time Traveller** stands, walks, stops, looks around and gives a small greeting
inside the approved after-dinner room. Nothing under `characters/` or
`assets/background/` is modified; everything here is new and additive.

## Result at a glance

| Item | Value |
|---|---|
| Duration | 8.0 s, 24 fps, frames 1–192 |
| Preview render | 540x960 (approved preview format), Cycles CPU, 8 samples (adaptive), Freestyle ink |
| Blender | 4.2.18 LTS, headless |
| Character | appended from `characters/assets/time_traveller/time_traveller.blend` (collection `CHARACTER`, 23 meshes, 7030 verts, 1.808 m) |
| Rig | **new** reusable 20-bone FK humanoid armature `TimeTraveller_Rig` (`tt_rig.py`; 19 weighted deform bones + `root`) + deterministic weights |
| Room | built in-memory by importing `assets/background/build_scene.py` + `scene_config.json`; approved camera `MainCam` reused unchanged |
| Placement | feet on the rug (z = 0.020 m), walks 1.12 m from the open floor in front of the hearth `(0.007, 1.972)` to the medallion corridor `(-0.10, 0.86)`; character stays inside x -0.19..0.01, y -0.06..1.97 (no furniture overlap) |
| Protected files | SHA-256 unchanged before/after run (`protected_files_unchanged: true` in `report.json`) |

## Files

```
projects/time_machine_ch1/integration/
  build_integration.py     main Blender script (room + character + rig + motion + validation + render)
  tt_rig.py                reusable armature + skinning for any AMS generated character preset
  tt_motion.py             procedural 8 s motion (walk cycle, settle, look, gesture), baked per frame
  make_contact_sheet.py    host-side Pillow helper -> preview/contact_sheet.png
  README.md                this file
  output/
    time_traveller_room_test.blend   integrated scene, rig, baked action, render settings
    report.json                      full machine-readable inspection / validation report
    frames/frame_0001.png ... frame_0192.png     192 preview frames (540x960)
    stills/frame_XXXX.png            selected key frames (same resolution)
    preview/time_traveller_room_test_preview.mp4  H.264 preview video (24 fps, 8.0 s)
    preview/contact_sheet.png        labelled key-frame sheet
```

## Reproduce

```powershell
$b = "C:\Users\gaura\AppData\Local\Temp\opencode\blender-4.2.18\blender-4.2.18-windows-x64\blender.exe"
$s = "projects\time_machine_ch1\integration\build_integration.py"

# fast rebuild of the .blend + report only (~4 s)
& $b -b --factory-startup --python-exit-code 1 -P $s -- --no-render

# selected stills (~4.5 s per frame)
& $b -b --factory-startup --python-exit-code 1 -P $s -- --frames "1,47,84,110,136,172,192"

# full preview: 192 frames + mp4 + contact sheet
& $b -b --factory-startup --python-exit-code 1 -P $s -- --render-anim --encode
& "custom_clips\02_copper_current\.venv\Scripts\python.exe" projects\time_machine_ch1\integration\make_contact_sheet.py
```

Options: `--out DIR`, `--samples N`, `--res WxH`, `--line-px F`, `--end-x`, `--end-y`, `--heading`.

## Step 1 — what the inspection found

Only the character generator outputs/scripts and the background scene builder
were inspected (`characters/README.md`, `build_characters.py`,
`generator/*.py`, `presets/time_traveller.json`, `assets/time_traveller/*`,
`assets/background/build_scene.py`, `scene_config.json`, `README.md`).

* **How the character is saved / imported.** `generator/human_generator.py`
  builds 23 mesh objects from pure-Python parts, parents them to an empty
  `CharacterRoot`, puts them into `CHARACTER > Character_INK / Character_NOINK`,
  uses emission "two-tone" materials `AMS_*` (lit colour + `#6c68ae` shadow via
  `Normal · (-0.52,-0.66,0.54)`), adds 65 shape keys, and saves
  `time_traveller.blend` (+ `.glb` with flat Principled materials, flat
  `preview.png`/`portrait.png`, `build_info.json`).
  The integration **appends the `CHARACTER` collection from the saved .blend**
  (`bpy.data.libraries.load`), so the two-tone shaders and Freestyle ink setup
  come straight from the approved asset.
* **Is there an armature?** No. The saved .blend has **0 armatures and 0 vertex
  groups** (also stated in `characters/README.md`: "no skeleton, IK, facial rig
  or animation"). Only shape keys exist. The character is **not animatable** as
  delivered.
* **How separate are the body parts?** The generator does not build joint-wise
  limb segments. `Body` is one mesh containing disconnected islands: torso,
  neck, per side one arm tube, one palm + 4 fingers + thumb per hand, one leg
  tube and one foot ellipsoid. Clothes/head are separate objects: `Coat`,
  `Sleeves` (arm tube + deltoid mass), `Cuffs`, `Trousers` (two leg tubes),
  `Boots` (shaft + shoe + sole per foot), `Neckwear`, and rigid head parts
  (`Head`, `Nose`, `Nostrils`, `Eye_L/R`, `Lash_L/R`, `Brow_L/R`, `Ear_L/R`,
  `Mouth`, `Hair`, `FacialHair`). Elbows, knees, wrists and ankles are
  continuous tubes with **no joint geometry**.
* **Reuse of the background.** `assets/background/build_scene.py` is a
  procedural builder, not a saved .blend. The integration imports it as a
  module, loads the approved `scene_config.json` with its own `load_config`,
  and calls its own `build()` (room + `MainCam`), `setup_render("preview", …)`
  and `setup_outlines()`. The room geometry, materials, camera
  (31 mm, vertical sensor 36 mm, shift_y 0.012, at `(0,-4.5,1.3)`) and ink
  line style are therefore the approved ones. `build()` starts by deleting all
  objects, so the room is built first and the character appended afterwards.
  No file under `assets/background/` (including its `output/` folder, which
  does not exist) is written.

## Step 2 — integration

* Room objects are moved into a `ROOM` collection (geometry untouched) so the
  approved Freestyle line set can be restricted to the room
  (`collection_negation = INCLUSIVE`). A second line set `AMS Character Ink`
  (collection `Character_INK`, inclusive) reproduces the generator's own ink
  recipe (`#1c1420`, rounded caps, silhouette/border/crease/contour).
  Character line width: `1.9 px * render_width / 720` (1.425 px at 540 px), so
  it stays proportional to the approved character preview; the room keeps the
  config's `4.5 px * width / 2160` (1.125 px).
* Placement: standing on the room rug. Floor planks top at z = 0, rug top at
  z = 0.020 m — the armature root sits at `ground_z = 0.020`, so boots rest on
  the rug, not inside it. Start `(x,y)` ≈ start mark in front of the hearth;
  end mark is the rug medallion in the open corridor between the four
  armchairs; heading is derived from the walk direction (see `report.json →
  placement`).
* The generator's `CharacterRoot` empty is replaced by the armature object
  (in-memory only). Scale stays 1.0 (true 1.808 m height).

## Step 3 — rig and motion

### Rig (`tt_rig.py`)

20 bones (19 weighted deform bones + unweighted `root`): `root → hips → spine → chest → neck → head`, `chest → shoulder.L/R →
upper_arm.L/R → forearm.L/R → hand.L/R`, `hips → thigh.L/R → shin.L/R →
foot.L/R`.
Side suffixes follow the generator's part names (`Ear_L`/`Ear_R` at −X/+X);
because the character faces −Y, suffix `.L` is at −X (the character's
anatomical right, screen-left from the room camera). All bone rolls are aligned
so local X ≈ world X, which makes the motion code readable. `.L`/`.R` in
Blender's usual "+X = left" sense is therefore swapped here — documented, not
a bug.

Weights are computed deterministically from the generator's `body_metrics`,
`arm_centerline` and `leg_centerline` (no automatic-weights heuristics):

| Part(s) | Binding |
|---|---|
| Head, eyes, brows, lashes, ears, nose, mouth, hair, facial hair | `head` 100 % |
| Body torso / neck | smooth hips→spine→chest by height; chest→neck→head on the neck island |
| Body arm islands, Sleeves, Cuffs | shoulder→upper_arm→forearm→hand blend along the arm centreline |
| Hands (palm + fingers) | `hand` 100 % |
| Body leg islands, Trousers | thigh→shin blend around the knee, smooth hips blend at the waistband |
| Boots | shoe + sole rigid to `foot`; ankle shaft blends shin↔foot |

The rig builder only needs `(rig name, preset, collection)`; it can be reused
for any other AMS preset unchanged.

### Motion (`tt_motion.py`, baked every frame, 24 fps)

| Frames | Time | Action |
|---|---|---|
| 1–17 | 0.0–0.7 s | stands at the start mark, subtle breathing |
| 17–65 | 0.7–2.7 s | 4 steps (2 gait cycles of 24 frames), 0.447 m per step, 1.12 m total incl. closing step, 0.894 m/s average, arm swing + counter-rotating chest |
| 65–77 | 2.7–3.2 s | closing step: trailing foot comes beside the planted foot, root eases to a stop |
| 77–96 | 3.2–4.0 s | settles: damped knee dip, torso settle, breathing resumes |
| 92–153 | 3.8–6.3 s | looks around: head+neck+chest turn to his left (+27°), hold, sweep to his right (−24°), hold, return |
| 154–190 | 6.4–7.9 s | greeting gesture with the screen-left arm (the `.L`/−X arm): raise, two small waves, lower |
| 190–192 | 7.9–8.0 s | rest hold |

Walk cycle: hip flexion ±17°, stance knee 2–5°, swing knee up to 44°, ankle
pitch ±14° in swing. Ground contact is enforced kinematically: during stance
the foot is kept flat, the root advances exactly by the planted foot's relative
travel, and hip height follows the stance leg's vertical reach, so the planted
boot stays on the rug without IK. Root travel is blended 50/50 between pure
"compass gait" (zero slide) and constant speed (slight ≤ 1.5 cm slide) to keep
the forward motion smooth.

## Step 4 — render and validation

Final headless run (all numbers from `output/report.json`, `.blend` and `ffprobe`):

| Check | Result |
|---|---|
| Blender / Python | 4.2.18 LTS, Python 3.11.7, headless `-b --factory-startup` |
| Full run wall time | 830.5 s (rebuild + validation + 12 stills + 192 animation frames + ffmpeg encode) |
| Per-frame render (192 frames) | mean 4.02 s, min 3.33 s, max 8.30 s (first frame incl. BVH/Freestyle setup) |
| Frames written | 192 / 192 `frames/frame_0001.png … frame_0192.png`, zero empty/missing |
| Preview video (`ffprobe`) | H.264, yuv420p, 540x960, 24/1 fps, 192 frames, duration 8.000 s, 406,467 bytes |
| Still key frames | 12 in `stills/`, 12-frame labelled `preview/contact_sheet.png` |
| Scene | Cycles CPU, 8 samples (adaptive), Standard view transform, 540x960, fps 24, 408 room objects |
| Camera | `MainCam`: lens 31 mm, sensor fit VERTICAL, sensor height 36 mm, shift_y 0.012, loc (0, -4.5, 1.3), rot (90°, 0, 0) — unchanged from approved room |
| Freestyle line sets | `AMS Room Ink` 1.125 px on `ROOM` (INCLUSIVE, incl. material boundary); `AMS Character Ink` 1.425 px on `Character_INK` (INCLUSIVE, silhouette/border/crease/contour/external contour) |
| Character on disk | saved asset still has **0 armatures, 0 vertex groups**, 23 meshes, 1.8076 m; rig lives only in the integration `.blend` |
| Rig | `TimeTraveller_Rig`: 20 bones, 19 deform bones, all 19 used by weights; every mesh vertex group sums to 1.0 |
| Ground contact (all 192 frames, evaluated boot mesh) | boot min-Z minus rug top: min **-3.7 mm**, max **+2.8 mm**, average **+0.2 mm**; no sinking/floating beyond vertex-level boot shape; max character Z 1.8277 m |
| Motion | 192 frames, 8.0 s, action `TT_Test_WalkLookGesture`, 1.117 m travel, 0.447 m step, heading -5.5°, start (0.007, 1.972) → end (-0.100, 0.860) |
| Placement vs furniture | character extent x ∈ [-0.189, 0.007], y ∈ [-0.065, 1.972]; front chairs start at |x| ≥ 0.74, hearth front at y = 2.85 — no intersection |
| Protected inputs | SHA-256 of 8 files unchanged before/after (`characters/assets/time_traveller/time_traveller.blend`, `.glb`, `build_info.json`, `characters/presets/time_traveller.json`, `characters/generator/human_generator.py`, `assets/background/build_scene.py`, `scene_config.json`, `README.md`); `assets/background/output/` still does not exist; `git status` under `integration/` shows only the new untracked folder |

Visual checks done on stills and zoomed crops: walk cycle (swing/heel-strike/passing/mid-stance), closing step, settle, both look directions and raise/wave/lower of the greeting hand; two-tone shading and ink line weight match the approved character preview; no furniture occludes or intersects the character in any key frame.

## Known limitations

* Elbows and knees are smooth weight blends on continuous tubes (no separate
  joint segments, knee caps or corrective shapes), so strong bends look like
  stylised rubber-hose bending. Fine for this walk/look/wave range; deep
  crouches, sitting or big arm raises would need segmented limb geometry or
  corrective shape keys.
* Fingers, face, eyes and brows have no bones or shape-key animation: the hand
  waves as a whole, there is no blinking, lip sync or expression. A greeting
  gesture can only be a whole-hand/whole-arm gesture with the current rig.
* No IK, no toe bones and no heel roll at toe-off: the stance foot stays flat
  and the stylised walk has no push-off roll.
* The coat skirt is a closed shell weighted 60 % to the thighs at the hem; the
  swinging knee can slightly bulge the front hem instead of opening the coat.
* Freestyle crease angle is the room's 120°; the generator preview used 134.6°,
  so the character can show a few extra crease lines on angular parts.
* 540x960 preview is intentionally low resolution; the face is only ~35 px
  wide at the end mark.
