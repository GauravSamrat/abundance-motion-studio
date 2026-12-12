# Proposed v0.5.0-foundation checkpoint

**Status: proposal only.** Inspected revision: `724589a628fd5bfaa140f5d2e0f113948b9fcc18` on `main`. The index is unchanged; no commit, push or tag was made. This inventory is for review, not a release declaration.

## Verification carried forward

- Standard suite: 58 passed, 1 optional Kokoro test skipped.
- Focused isolated-workspace checks passed. Two clean world builds shared the
  same source build key and canonical scene data; their GLB outputs matched.
  Blender `.blend` serialization was not byte-identical across processes.
- One bounded Mage-and-Fox preview was produced. Local generated outputs:
  `output/milestones/mage-and-fox.png` (310,797 bytes) and
  `output/milestones/mage-and-fox.glb` (440,952 bytes). These are excluded.
- No render benchmark or full animation was repeated for this checkpoint.

## Dependency and portability review

- Existing `requirements.txt` pins Pillow 13.0.0 for the core Python engine.
  `requirements-kokoro.txt` separately pins optional direct speech packages;
  Kokoro model weights are not included and transitive wheels are not all
  pinned.
- Reconstructing the 3D world requires Blender 4.0.2 with its glTF 2.0 add-on
  and NumPy available to Blender's Python. Prefer a Blender distribution
  bundling NumPy. The documented `AMS_BLENDER_NUMPY_PATH` fallback is tested
  only on Linux with Blender Python 3.12 and NumPy 1.26.4; it is not portable
  to Windows, macOS or other Blender Python ABIs. The fallback archive and
  extracted package are local cache data, not checkpoint files.
- The optional browser viewer uses Three.js 0.180.0 pinned by
  `preview/package-lock.json`. HyperFrames and Chrome are separate optional
  tools documented in `STABILIZATION.md`; they are not bundled.

## Asset and license review

- Fox GLB: Khronos glTF Sample Assets, 162,852 bytes. The local Git blob
  matches the upstream GLB blob. The model is CC0 1.0; rig and animation
  contributions are CC BY 4.0. Include the local credit and license notices
  with derivatives.
- Mage GLB: KayKit Adventurers Character Pack at the pinned revision in
  `assets/characters/mage/CREDITS.md`, 3,589,240 bytes, CC0 1.0. Its license
  text is included as `assets/characters/mage/LICENSE.txt`; attribution is
  optional under the source terms.
- Catalog SHA-256 values match both local GLBs. The full production's rights
  are not asserted by either asset license. No generated character or world
  output is proposed for staging.

## Size and exclusions

There are **73 proposed paths**: 10 modified tracked files and 63 new files.
The proposed staging payload is 4,041,775 bytes (3.8545 MiB), including this
checkpoint document. The complete working tree occupies about 314 MiB; the
clean source checkout is about 4.48 MiB when excluding `.git`, local output,
caches and `node_modules`.

Exclude `.vscode/settings.json`, `output/`, `cache/`, `preview/node_modules/`,
Python bytecode/cache directories, virtual environments, generated renders,
generated GLBs, model weights, temporary evidence, credentials and local
backup archives. `projects/bodhloom_universal.json` is proposed as source
configuration, but references local `output/bodhloom-ad.mp4` and
`output/bodhloom_soundtrack.wav`; those unavailable media make that sample
non-reproducible from a clean checkout.

## Exact proposed file list

### Modified tracked files (10)

- `.gitignore`
- `CHANGELOG.md`
- `README.md`
- `src/audio_timeline.py`
- `src/compiler.py`
- `src/engine.py`
- `src/narration.py`
- `src/templates.py`
- `src/timeline.py`
- `src/validator.py`

### New files proposed (63)

- `CHARACTERS.md`
- `CREATIVE.md`
- `ENGINEERING_AUDIT.md`
- `OPEN_SOURCE.md`
- `RELEASE_CHECKPOINT.md`
- `STABILIZATION.md`
- `VOICE.md`
- `assets/catalog.json`
- `assets/characters/fox/CREDITS.md`
- `assets/characters/fox/Fox.glb`
- `assets/characters/fox/LICENSE.md`
- `assets/characters/mage/CREDITS.md`
- `assets/characters/mage/LICENSE.txt`
- `assets/characters/mage/Mage.glb`
- `preview/.gitignore`
- `preview/check.mjs`
- `preview/index.html`
- `preview/package-lock.json`
- `preview/package.json`
- `preview/viewer.js`
- `projects/bodhloom_universal.json`
- `projects/encounter.json`
- `projects/valley_story.json`
- `renderers/blender/actors.py`
- `renderers/blender/atmosphere.py`
- `renderers/blender/character_motion.py`
- `renderers/blender/civilization.py`
- `renderers/blender/encounter.py`
- `renderers/blender/flythrough.py`
- `renderers/blender/grounding.py`
- `renderers/blender/life.py`
- `renderers/blender/living_nature.py`
- `renderers/blender/nature.py`
- `renderers/blender/plates.py`
- `renderers/blender/roundtrip.py`
- `renderers/blender/verify_poses.py`
- `renderers/hyperframes/templates/bodhloom/index.html`
- `requirements-kokoro.txt`
- `scripts/benchmark_cycles.py`
- `scripts/benchmark_frame.py`
- `scripts/check_blender.py`
- `scripts/check_encounter.py`
- `scripts/inspect_asset.py`
- `scripts/plan_story.py`
- `scripts/prove_edits.py`
- `scripts/render_project.py`
- `scripts/voice_audition.py`
- `src/blender_preview.py`
- `src/characters.py`
- `src/creative.py`
- `src/hyperframes_adapter.py`
- `src/plate_adapter.py`
- `src/sound_effects.py`
- `src/tts.py`
- `src/valley.py`
- `src/voice_audio.py`
- `src/world_build.py`
- `tests/test_characters.py`
- `tests/test_creative.py`
- `tests/test_foundation.py`
- `tests/test_sound_effects.py`
- `tests/test_voice.py`
- `tests/test_world_build.py`

## Review commands

The following command is proposed only; it has not been run. It explicitly
omits `.vscode/settings.json` and all generated or ignored paths.

```sh
git add -- \
  .gitignore CHANGELOG.md README.md src/audio_timeline.py src/compiler.py \
  src/engine.py src/narration.py src/templates.py src/timeline.py src/validator.py \
  CHARACTERS.md CREATIVE.md ENGINEERING_AUDIT.md OPEN_SOURCE.md RELEASE_CHECKPOINT.md \
  STABILIZATION.md VOICE.md assets/catalog.json assets/characters/fox/CREDITS.md \
  assets/characters/fox/Fox.glb assets/characters/fox/LICENSE.md \
  assets/characters/mage/CREDITS.md assets/characters/mage/LICENSE.txt \
  assets/characters/mage/Mage.glb preview/.gitignore preview/check.mjs \
  preview/index.html preview/package-lock.json preview/package.json preview/viewer.js \
  projects/bodhloom_universal.json projects/encounter.json projects/valley_story.json \
  renderers/blender/actors.py renderers/blender/atmosphere.py \
  renderers/blender/character_motion.py renderers/blender/civilization.py \
  renderers/blender/encounter.py renderers/blender/flythrough.py \
  renderers/blender/grounding.py renderers/blender/life.py \
  renderers/blender/living_nature.py renderers/blender/nature.py \
  renderers/blender/plates.py renderers/blender/roundtrip.py \
  renderers/blender/verify_poses.py renderers/hyperframes/templates/bodhloom/index.html \
  requirements-kokoro.txt scripts/benchmark_cycles.py scripts/benchmark_frame.py \
  scripts/check_blender.py scripts/check_encounter.py scripts/inspect_asset.py \
  scripts/plan_story.py scripts/prove_edits.py scripts/render_project.py \
  scripts/voice_audition.py src/blender_preview.py src/characters.py src/creative.py \
  src/hyperframes_adapter.py src/plate_adapter.py src/sound_effects.py src/tts.py \
  src/valley.py src/voice_audio.py src/world_build.py tests/test_characters.py \
  tests/test_creative.py tests/test_foundation.py tests/test_sound_effects.py \
  tests/test_voice.py tests/test_world_build.py

# After staging, inspect the proposed index:
git diff --cached --check
git diff --cached --stat
git status --short
```

Do not commit, push or tag until separately approved.
