# Universal asset and character foundation

## Working checkpoint

The starting HEAD was 724589a. Nine tracked modifications and 48 untracked files were present. I inventoried and hashed all 57 and created a [pre-edit archive](output/characters-oRweURMI/before.tar.gz) with [file checksums](output/characters-oRweURMI/before.sha256). The archive SHA-256 is e9fffcb9e057bdb58040a5a2ec3d1c09daed855908d7bbf8cee6eddad6245f8d. This is an ignored local safeguard. It will not travel with a clone. Before any later commit, compare against the archive in a separate directory, review previously untracked source and licenses, then explicitly stage reviewed paths only. Never extract it over the live tree. No staging, commit or push was performed.

At inspection output held 98 MiB of generated media and experiments, cache held 156 MiB of models, NumPy and render caches, and preview/node_modules held 33 MiB of installed dependencies. These are separate from source, project JSON, the asset catalog, original GLBs, credits and viewer lockfile. Keep the current packed valley and journey assets backed up separately. A fresh checkout needs the setup and scene registration in [CREATIVE.md](CREATIVE.md). The pre-edit archive excludes ignored files.

## Selection

| Publisher resource | Decision |
|---|---|
| [Quaternius Ultimate Animated Character Pack](https://quaternius.com/packs/ultimatedanimatedcharacter.html) | CC0, animated FBX, OBJ and Blender pack with 52 models. No comparably small individual GLB verified. |
| [KayKit Adventurers](https://kaylousberg.com/game-assets/characters-adventurers) | Chose the single Mage from the publisher's [version 1.0 repository](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/tree/672074b73ba276876a19e8816ecdc5241817ab47). The [pinned license](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/blob/672074b73ba276876a19e8816ecdc5241817ab47/LICENSE.txt) grants CC0 1.0, commercial use allowed and credit optional. |
| [KayKit Character Animations](https://kaylousberg.com/game-assets/character-animations) | CC0 separate motion library. The selected model already includes suitable clips. No pack acquired. |

Before transfer, the publisher metadata confirmed rigged animated glTF, existing importer support, a 3,589,240-byte file and a possible 16,311-byte texture. After transfer the file matched the published Git blob. It contains an embedded PNG and requires no extra glTF extensions. No texture, external motion file, library or new framework was needed. [Mage provenance](assets/characters/mage/CREDITS.md). The Fox retains [its own terms](assets/characters/fox/CREDITS.md). Keep [combined credits](output/encounter-so9p58a8/CREDITS.md) with the proof.

## Contract and cache

The catalog key is the reusable asset identity. USS entities remain separate instances. Each character entry declares a repository-relative file, SHA-256, source, license, attribution, rig class, bone count, exact ordered animation names, semantic action mapping, meters per unit, optional fitted height, Blender-space forward and up axes, root motion, materials, embedded texture metadata, retained rigid attachments and optional expression names. The importer checks the file digest, self-contained GLB header, rig count, joint count, material names, textures and clips. It selects an exact NLA track and mutes competing tracks. Fitted height overrides nominal scale. Orientation is specified after glTF conversion to Blender Z-up. Expressions and rig class are descriptive. There is no facial driver or retargeting system.

The environment's bindings restrict cameras, actions and source frame ranges. The baked Fox remains on frames 1–24 with its existing walk. The dynamically imported Mage uses idle or in-place walk on frames 1–12. The original file exposes 76 clips for review. The encounter uses Idle, terrain ray casting and a 6 cm road clearance at placement. The fox already exists in the packed village. Dynamic placement assumes one armature and one companion. It does not handle arbitrary skeletons, stride correction or continuous foot locking.

The review was partly correct. The original adapter fingerprinted its own file and plates.py but omitted creative.py. The original plates script did not import blender_preview.py. Common identity now includes Blender version, Pillow version, adapter, plate script, compiler, character contract and cache helper code. Dynamic imports additionally depend on actors.py, encounter.py, and blender_preview.py. The resolved binding, selected clip, camera, profile, frame, visibility and scene digest enter the plate key. Imported sources are checksum-verified even before clip reuse. Baked sources require regeneration when upstream authoring changes. Audio, caption and unrelated license metadata stay outside the 3D key. The existing timeline propagates sample keys to segment fingerprints.

## Reproduce

Use the same CPU [environment](STABILIZATION.md), Blender 4.0.2 and Three.js 0.180.0. Run heavy steps sequentially. The environment and generated Fox are registered automatically by `scripts/check_blender.py`; no generated paths or hashes are added to the source catalog.

```bash
python scripts/check_blender.py
python scripts/inspect_asset.py mage
python scripts/plan_story.py projects/encounter.json
python scripts/check_encounter.py
python -m unittest discover -s tests -p test_characters.py -v
python -m unittest discover -s tests -v
python -m http.server 8765 --bind 127.0.0.1 --directory preview
```

Select a Python environment containing the project dependencies on a fresh machine. Open http://127.0.0.1:8765 and choose the generated journey GLB under `output/worlds/<build-key>/`, then [Mage.glb](assets/characters/mage/Mage.glb) for clip selection. The viewer computes bounds at three poses, frames the model, offers orbit, pan, zoom, scrubbing and reframe, and releases previous geometry, materials, textures, image bitmaps, skeletons and mixer state. Bounds sampling can miss extremes. Only local, self-contained GLBs are supported.

For automation use the Node, Chrome and Puppeteer paths and sandbox precautions from STABILIZATION.md. With the server running, supply a fresh screenshot directory in place of OUT.

```bash
WORLD_DIR=$(python -c 'import json; print("output/worlds/" + json.load(open("output/worlds/active.json"))["build_key"])')
ENCOUNTER_DIR=$(python -c 'from pathlib import Path; print(max(Path("output").glob("encounter-*"), key=lambda p:p.stat().st_mtime))')
node preview/check.mjs "$WORLD_DIR/journey.glb" OUT/fox.png assets/characters/mage/Mage.glb "$ENCOUNTER_DIR/encounter.glb" OUT/pair.png
```

## Measurements

* [Baseline](output/characters-oRweURMI/baseline.log) 52 passed. [Final suite](output/characters-oRweURMI/after.log) 55 passed, no skips, 20.868 seconds. Tests simulate source edits through changed digests and check real disk cache decisions with a fixture renderer.
* [Actual one-frame cache proof](output/characters-oRweURMI/cache-proof.json) on separate fresh keys. Mage 4.959 s cold, 0.322 s after a caption edit, 0.269 s after speech changed. Fox 2.884 s, 0.202 s and 0.203 s. All four edits reused a verified plate with zero Cycles frames. These timings include setup and image loading, excluding encoding and audio synthesis.
* Legacy life, character_motion and roundtrip stages ran against the existing first-village.blend in an isolated directory. Maximum sampled re-import errors were 0.00000048 m for translation and 0.00000072 m for deformed bounds.
* [Encounter report](output/encounter-so9p58a8/report.json) and [filtered draft](output/encounter-so9p58a8/draft.png). A single 480×270, 12-sample CPU frame took 8.29 s for Cycles. Whole check including import, camera search and export took 12.84 s wall, 17.94 CPU seconds, peak reported child RSS 399.7 MiB. Raw PNG 333,087 bytes, median-filtered PNG 226,534 bytes. Terrain height 0.763 m. All sampled-frame vertices passed projection margins. Of the rays toward sampled mesh vertices, 98.5% hit the Mage first and 92.2% hit the Fox first. These are visibility diagnostics, not pixel coverage or guarantees at other times.
* [Browser capture](output/encounter-73j2rvff/browser.png). The 440,388-byte GLB has 9 meshes, 5,085 triangles, 2 skins, 65 bones and one combined 12-frame baked clip. Terrain and buildings remain in the Blender render only. Chrome software WebGL verified the original Fox, Mage (12 meshes, 5,683 triangles, 41 bones, 76 clips), animation switch to Walking_A, orbit, zoom, static unindexed triangle, and combined playback. Browser harness 6.52 s wall, 1.02 CPU seconds and 101.5 MiB peak reported child RSS. This is not aggregate browser memory. The tested GLB and final camera-adjusted export have identical SHA-256 80bf7215b7dfded55bbb3db392ba3a349247174e873552667a21588d948b5736. No GPU, long animation or sustained memory stress test was run.

See [the release checkpoint](RELEASE_CHECKPOINT.md) for subsequent placement and visibility verification.
