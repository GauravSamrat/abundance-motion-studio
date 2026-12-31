# Ep04 generator_ep04 - local compatibility fork (time_machine_ch1 untouched)

Purpose: build the six Ep04 character assets so they match the **established Ep01/Ep02 cast**
(see `projects/time_machine_ch1/characters/assets/time_traveller/preview.png` and the Ep01
`art/gen` plates that Ep02 reuses via `config/asset_manifest.json`).

Source of truth: `projects/time_machine_ch1/characters/generator/*.py` (read-only copy).
All presets remain unmodified (`projects/time_machine_ch1/characters/presets/*.json`).

## Why a fork

The WIP generator in `time_machine_ch1` had later revisions that did not match the
established look in the saved original asset preview:

| Difference | WIP generator | Established Ep01/Ep02 asset | Fork |
|---|---|---|---|
| Sleeves (`Sleeves`) | 9 arm rings + 2 shoulder-cap pre-rings + deltoid ellipsoid = 496 verts (boxy "shoulder pads") | plain 9-ring tube = 220 verts (`build_info.json` of the original asset) | plain tube, 220 verts |
| Body arms (`Body`) | same 2 pre-rings per arm (+48 verts) | plain arm tube | plain arm tube |
| Body torso | shoulder/trapezius rings lifted by `dz` (+ raised shelf) | natural torso line | `dz = 0` |
| Filby `FlatCap` | built with `cz`/`hs` then passed through `to_world()` again -> floats at z ~ 2.9 m (off-head, inflates `top_z_m` to 2.9768) | flat cap sits on the head (Ep01 `d07_filby`) | built head-local, `to_world()` once -> z 1.543..1.634 m, Filby `top_z_m` = 1.634 |

Everything else is byte-for-byte identical to the `time_machine_ch1` generator:
modular parts Head, Nose, Nostrils, Eye_L/R, Lash_L/R, Brow_L/R, Ear_L/R, Mouth, Hair,
FacialHair, Neckwear, Coat (panels/lapels/buttons/pockets/belt), Cuffs, Trousers, Boots,
hands/fingers/thumb (inside Body), PocketWatch, CravatPin, Spectacles, Cane, FlatCap, AgeLines.
Shape keys: 65 per character, same as the original asset build_info.

## Regenerate (local Blender 4.2.18 LTS, from repo root)

```
blender -b --factory-startup --python-exit-code 1 -P projects/abundance_future_ep04/art3d/generator_ep04/human_generator.py -- \
  --preset projects/time_machine_ch1/characters/presets/time_traveller.json --out-dir projects/abundance_future_ep04/art3d/characters/time_traveller
# same for shorter_adult_male, thin_adult_male, heart_face_inventor, heavy_adult_male
blender -b --factory-startup --python-exit-code 1 -P projects/abundance_future_ep04/art3d/generator_ep04/human_generator.py -- \
  --master --out-dir projects/abundance_future_ep04/art3d/characters/master_human
```

Generated outputs live only under `projects/abundance_future_ep04/art3d/characters/`.
