# Ep04 - Step 2 test renders v2 (shoulder + detail continuity fix, Ep01 & Ep02 checked)

Status: **rendered_for_review - waiting for user approval.**
Do NOT start the remaining 48 shot plates, the 30 % text-anchor change or M6 until approved.

## What was wrong in v1

1. **Boxy / padded shoulders.** The current WIP generator in `projects/time_machine_ch1/characters/generator`
   had later additions that are not in the established cast saved with the original asset
   (`time_machine_ch1/characters/assets/time_traveller/build_info.json` + `preview.png`):
   - `model_clothes.py`: sleeve shoulder-cap pre-rings + deltoid ellipsoid (`Sleeves` 496 verts vs 220 in the original asset build_info).
   - `model_body.py`: the same 2 pre-rings per arm inside `Body` (+48 verts) and a trapezius `dz` lift on the shoulder rings.
   In our v1 test renders this read as tall squared "shoulder pads" / bulges on every character.
2. **Filby's flat cap was missing and he floated too high.** `make_flat_cap()` applied `cz`/`hs` and then
   called `to_world()` again, placing the cap at z ~ 2.9 m. That also made Filby's `top_z_m` 2.9768 m, so the rig's
   head bone was stretched and his seated head sat at z 1.95 m instead of ~1.22 m. In the Ep01 reference
   (`d07_filby.png`) Filby clearly wears the flat cap on his head.
3. **No Ep01-style grade and too-wide framings** hid the modular detail (no warm bloom / vignette / grain; T2 was
   a distant two-shot of two characters 2.6 m apart).

## Ep01 + Ep02 reference check

- Ep02 (`projects/abundance_future_ep02`) is the same Time Machine series; its `config/asset_manifest.json`
  reuses the Ep01 `art/gen` plates directly for the established cast (`d08_doctor.png`, `d07_filby.png`,
  `n06_chairs.png`, `n07_afterdinner.png`, `n01_talk.png`, ...). There is no separate Ep02 3D cast pipeline or
  different model design; Ep02's contact sheet was also checked. So the Ep01 plate look = Ep01 + Ep02 look.
- The established look is visible in `time_machine_ch1/.../assets/time_traveller/preview.png` (original saved asset):
  natural shoulders, flat cap on head for Filby, modular face/neck/hands/boots.
- The Step 2 contact sheet now includes a reference strip: Ep01 `n07_afterdinner`, `d07_filby`, `d08_doctor`
  (the exact plates Ep02 reuses) next to our new renders.

## Fix (Ep04-local only, `time_machine_ch1` untouched)

- New local compatibility fork `art3d/generator_ep04/` (copy of the ch1 generator with only these reversions/fixes):
  - `Sleeves`: plain 9-station tube loft, no pre-rings, no deltoid ellipsoid -> **220 verts / 240 faces**, exactly the
    original asset `build_info.json` counts. Rolled-sleeve style (Medical Man) keeps its rolled band (172 verts).
  - `Body`: plain arm tube (no pre-rings), shoulder rings on the natural torso line (`dz = 0`).
  - `model_accessories.make_flat_cap`: built head-local, `to_world()` applied once -> cap z 1.543..1.634 m on the head.
  - All other modules/parts byte-identical to `time_machine_ch1`; presets untouched.
- Six assets regenerated locally with the fork under `art3d/characters/<preset>/` (blend, glb, build_info, preview, portrait):
  - All modular parts kept: Head, Nose, Nostrils, Eye_L/R, Lash_L/R, Brow_L/R, Ear_L/R, Mouth, Hair, FacialHair,
    Neckwear, Coat (panels/lapels/buttons/pockets/belt), Cuffs, Trousers, Boots, hands/fingers/thumb (Body),
    PocketWatch, CravatPin, Spectacles, Cane, FlatCap, AgeLines - plus 65 face shape keys and same palettes/presets.
  - `time_traveller`: 23 objects, 6738 verts (~6602 original; only difference left vs original is the coat's 2 hem rings
    and 2 extra torso rings, both visual matches), `top_z_m` 1.8076, sleeves 220.
  - `shorter_adult_male` (Filby): 24 objects, 8131 verts, `top_z_m` **1.634** (was 2.9768), seated head z **1.22** (was 1.95), cap on head.
  - `thin_adult_male`: 22 objects, 7151 verts, top_z 1.8581.
  - `master_human`: 20 objects, 6310 verts, top_z 1.7816.
  - `heart_face_inventor`: 25 objects, 7542 verts, top_z 1.7463.
  - `heavy_adult_male`: 23 objects, 7192 verts, top_z 1.7749 (rolled sleeves 172).
- Post grade: `art3d/blender/grade_step2.py` applies Ep01 `post_plates.py:grade()` defaults at 16:9
  (exposure 1.03, contrast 1.085, sat 1.06, warm 0.08, cool 0.10, bloom 0.24 @ 0.82, vignette 0.45, grain 0.018).
  Raw ungraded renders are kept under `raw/`.

## New test renders (local Blender 4.2.18 LTS, Cycles CPU, Freestyle ink, 1600x900, 12 samples)

| key | file | shot | sec |
|---|---|---|---|
| T1 | `T1_wide_all_six.png` | Wide: all six seated in the drawing room | 12.9 |
| T2 | `T2_tt_medium_closeup.png` | Medium close-up: Time Traveller - shoulders, glass + open hand, coat/waistcoat/pocket-watch detail | 10.1 |
| T3 | `T3_twoshot_filby_psychologist.png` | Medium two-shot: Filby (flat cap) & Psychologist (spectacles, tweed suit) | 12.2 |

Total render wall time 43.9 s. No full-resolution video was rendered locally; only these 3 test plates.

## Files

- `art3d/tests/step2/EP04_STEP2_contact_sheet.png` (1800x4002): six portraits + Ep01/Ep02 reference strip + T1/T2/T3.
- `art3d/tests/step2/T*.png` (graded) and `raw/T*.png` (ungraded); `refs/ref*.png` reference crops.
- `art3d/tests/step2/stage_report.json` (cameras, per-cast data, hashes), `grade_report.json`, `contact_sheet.json`.
- Scripts: `art3d/blender/stage_step2_tests.py`, `grade_step2.py`, `make_step2_contact.py`;
  fork `art3d/generator_ep04/` (+ `README.md`).

## Verification

- `stage_report.json`: `time_machine_ch1_files: 46`, `time_machine_ch1_unchanged: true`;
  `ep04_art_plates_files: 58`, `ep04_art_plates_unchanged: true`.
- `time_machine_ch1` original `preview.png`/`build_info.json` untouched; presets untouched.
- All 58 Ep04 2D plates (old cast placeholders) remain untouched as backups.
- Regenerated `time_traveller/preview.png` visually matches the original `time_machine_ch1` preview (natural shoulders);
  `shorter_adult_male/preview.png` now shows the flat cap, scarf, overcoat, belt and cane as in Ep01.

## Still open / not done (by design)

- Final approval of Step 2 not yet given.
- Remaining 48 shot plates, 30 % text anchor change (S03_02, S06_05, S07_05, S09_04, brand S02_01, end card S12_01),
  M6 audio resume: all waiting for approval.
- Face shape keys cover proportions only (no mouth/expression keys) - close-up expressions need later work.
- Colab notebook for 540p draft / 1080p final assembly does not exist yet (only needed later for video assembly).
