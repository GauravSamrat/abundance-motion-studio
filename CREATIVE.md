# Creative compiler and resource intelligence

This is an optional extension of AMS USS 0.1. The first supported production is a two-shot edit of the Orbit audio showcase using the existing stabilized valley walk. [Editable project](projects/valley_story.json) · [Measured proof](output/edits-rw92qw6n/proof.json) · [Contact sheet](output/edits-rw92qw6n/story.png).

## Reproduce the proof

Use the [stabilized environment](STABILIZATION.md). This run used Blender 4.0.2, CPU Cycles, Python 3.12.3, Pillow 13, FFmpeg 6.1.1 and the existing Kokoro INT8 voice bank. Select an installed Python environment with Pillow; no interpreter path is built into the project. Activate the optional voice environment only for speech synthesis. The proof uses no browser, cloud worker or paid service.

1. Run `python scripts/check_blender.py` to reconstruct the valley, river, forest, village, sunset atmosphere and Fox scene from source. It verifies both source character GLBs and automatically registers the generated scene and Fox GLB. The input hashes and Blender version form a cache key under ignored `output/worlds/`; `active.json` points to the current manifest. No catalog edits or prior output are required. The build reuses an exact valid cache entry and does not render intermediate stills.
2. Run `python scripts/inspect_asset.py` to verify registered asset hashes and inspect GLB headers. Before the world build, the generated environment appears as a recipe; afterward, both generated outputs are registered from the manifest.
3. Run `python scripts/plan_story.py projects/valley_story.json` for a render-free timeline and proposed dependencies. Repeat with `--profile final` to see the higher cost settings without rendering.
4. Run `python scripts/check_encounter.py` for one bounded 480×270 Mage-and-Fox preview and a short GLB export. It builds or reuses the environment first. `--verify` intentionally renders three separate diagnostic stills instead.
5. Run `python scripts/prove_edits.py`. It creates a new output/edits-* directory, one shared empty cache and three independent output directories. Each subprocess has a 120 s ceiling. It checks elementary-stream digests and actual render counts before writing proof.json.
6. For subsequent edits use `python src/engine.py render projects/valley_story.json --profile draft --output output/my-edit --cache-dir cache/my-edit`. Choose a new destination to preserve previous cuts. Reuse the cache directory. The existing preview command samples one image per scene. The existing --no-cache option uses temporary plates and bypasses the speech cache.
7. Run `python -m unittest discover -s tests -v` in the selected Python environment. The focused compiler tests can run with `python -m unittest discover -s tests -p test_creative.py -v` without Blender, voice models or generated scenes.

For isolated verification, copy the tracked source, project data and `assets/` into a fresh directory without `output/` or `cache/`, then run steps 1, 2 and 4 there. The build key is independent of the checkout path. Blender must be on PATH; use a Blender distribution with bundled NumPy, or set `AMS_BLENDER_NUMPY_PATH` to a compatible directory containing `numpy/` when using the tested Linux Blender 4.0.2 system package.

## Architecture decisions

* Keep the original project, brand, scenes, transitions, audio and timing model. Existing USS projects do not need migration. The optional creative.version 1 branch is deliberately small. It accepts cinematic_title scenes with one shot each, narration or synthesized tones, existing transition validation and a single baked walk. Other templates and local media tracks remain available through the ordinary USS path.
* The editable project owns intent. Entities have stable lowercase IDs independent of list order. An environment and character reference catalog assets. A camera references an approved binding. Each scene, shot and action has its own ID in the same unique namespace. Ember persists across shots. Shot-local state selects the character and visibility. The walk action contains increasing source frame numbers from 1 through 24. Samples occupy equal portions of scene time. Source motion is sampled, with no interpolation invented between poses.
* AI proposals enter through scripts/plan_story.py, which requires the restricted extension before applying normal USS validation. Typed references, allowed keys and known actions exclude project-supplied file inputs, code, shader expressions and executable commands. This command plans only. Review the proposal and output destination before invoking a renderer. The general legacy project and trusted HTML workflows are separate entry points and must not ingest arbitrary AI output.
* The world build key hashes its declared source files and the Blender version, including the fixed-seed valley generator and source Fox. A hit is reused only after every registered output hash verifies. This is a deterministic recipe cache, not a promise that Blender's native `.blend` serialization is byte-identical across separate saves. The manifest records the exact local bytes; generated scene content and the GLB export are checked separately.
* src/creative.py resolves the plan. The proposal uses a placeholder renderer identity. Execution substitutes the real Blender version, Pillow version and adapter code hashes. For fixed inputs the same compiler emits the same ordered samples and keys. Timings and cross-platform rendered bytes are outside that guarantee.
* src/plate_adapter.py checks the trusted blend digest, then calls renderers/blender/plates.py with a generated JSON job only when a clip misses. Blender disables auto-execution and performs a bounded batch of stills. The trail-side camera follows the controller in memory. The original wildlife camera remains selectable. Contact sheet inspection caught the original lens passing behind trees. No source blend was saved.
* src/templates.py draws the animated caption and progress rule at output resolution. The existing timeline, H.264 encoder, segment cache, voice cache, audio timeline and verified FFmpeg muxer are reused. The Python Universal Renderer configuration forwards profile. src/hyperframes_adapter.py owns the optional trusted HTML/GSAP path. preview/viewer.js remains the independent Three.js GLB consumer. No new service or message broker is needed.
* Cache a PNG by baked scene digest, frame, camera binding, visibility, renderer identity and resolved profile. Validate PNG content against its sidecar on disk and regenerate a corrupt entry. The existing clip fingerprint adds the ordered plate keys to the scene, timing, graphics and brand inputs. A title edit changes only its clip and adjoining transitions. A narration edit can reuse all clips. A cache hit can still perform a Blender version check and hash the blend. Neither operation renders frames.
* --cache-limit-mb covers the existing MP4 cache only. The new plates and speech subdirectories have separate lifetimes and currently no automatic eviction. For this proof the combined cache was 1.2 MiB, including 680 KiB allocated to plates. Keep project-specific cache directories. The current adapter assumes one writer per project and a self-contained packed scene. Rebuild the scene when an upstream character or generator changes. External linked dependencies are not automatically tracked.

## Measured results

The CPU Codespace exposed two CPUs and 7.8 GiB RAM. The suite passed 52 tests with no skips in 22.503 s. All local evidence below is ignored by Git.

| Two-second 640×360 cut at 12 fps | Wall seconds | Bytes | Blender frames newly rendered | Existing segment hits |
|---|---:|---:|---:|---:|
| [Initial render](output/edits-rw92qw6n/original/trail.mp4) | 20.611 | 212048 | 6 | 0/2 |
| [Second title changed](output/edits-rw92qw6n/caption/trail.mp4) | 1.675 | 211061 | 0 | 1/2 |
| [Only speech changed from previous cut](output/edits-rw92qw6n/speech/trail.mp4) | 4.735 | 208569 | 0 | 2/2 |

The caption pass read three cached PNGs. The speech pass read neither PNGs nor new frames because both encoded clips hit. The first edit preserved the AAC stream hash and changed H.264. The second preserved H.264 and changed AAC. The complete proof took 27.58 s wall and 31.24 s CPU with a largest reported child RSS of 263 MiB. Six distinct camera positions were recorded. The 24 output frames contain six held 3D samples with animated typography at 12 fps. This is a low-cost motion study.

### Quality experiments

Reproduce with `WORLD_DIR=$(python -c 'import json; print("output/worlds/" + json.load(open("output/worlds/active.json"))["build_key"])')` followed by `python scripts/benchmark_cycles.py "$WORLD_DIR/character-journey.blend"`. [Raw measurements](output/cycles-8n43xofm/) use the original camera on frame 12 at 160×90 and seed 42. All Cycles tests use two threads. Each setting gets a fresh process. Fixed and persistent modes each repeat the same frame once to measure warm behavior. PSNR compares decoded RGB values against a 64-sample image with the same seed. The reference is noisy and correlated with test samples. Higher PSNR in this experiment is not a general perceptual ranking.

| Setting | Render or filter seconds | Whole job wall s | CPU s | Peak MiB | PNG bytes | PSNR dB |
|---|---:|---:|---:|---:|---:|---:|
| Reference 64 samples | 5.489 | 6.938 | 9.932 | 249.23 | 34031 | reference |
| Fixed 16 | 1.680 / 1.623 | 4.702 | 6.565 | 259.88 | 37362 | 22.28 |
| Adaptive 16 max, minimum 4, threshold 0.12 | 1.937 | 3.385 | 4.209 | 257.29 | 37362 | 22.28 |
| Persistent data, 16 | 1.966 / 1.266 | 4.501 | 6.063 | 255.98 | 37362 | 22.28 |
| FFmpeg hqdn3d spatial pass on fixed PNG | 0.116 | 0.116 | 0.069 | 53.57 | 37140 | 22.27 |
| Pillow 3×3 median pass on fixed PNG | 0.027 | 0.027 | 0.027 | 21.63 | 26124 | 23.94 |

Compare adaptive to the first fixed render, and persistent to the second fixed render. Their decoded pixels were identical on this fixture. One pair is insufficient to justify enabling persistent data globally. Neither setting is enabled by default. Filter rows measure postprocessing only, including PNG I/O. Linux RSS is the largest child for subprocesses, or the Python worker for the median filter. These are not simultaneous memory totals. OpenImageDenoise is absent from this build and was not benchmarked. The median pass improved this local metric but can soften edges, so it is confined to drafts.

### Profile policy and limits

The CPU adapter considers affinity, cgroup v2 quota, host memory and cgroup memory limits. Unknown RAM, at most two CPUs or less than 10 GiB selects conservative settings. Draft caps the long edge at 320 pixels, uses 4 samples, two threads at most and a median pass. Final uses requested dimensions, 16 samples and no filter. Both retain project output dimensions and the requested frame list. Larger hosts are configured for a 640-pixel draft cap, 8/32 samples and up to four threads. Those larger-host settings, Windows and GPU workers remain unmeasured policies.

One [final-profile frame](output/edits-rw92qw6n/final-test/e44019f30dd1b749db256ea0bd0175a970fe948c5723ef41c330179190b94322.png) at 640×360 took 22.97 s wall, 33.07 s CPU and 257.4 MiB peak RSS. The PNG was 550383 bytes and showed visible grain. No full final render was run. Each Cycles batch has a 90-second ceiling. Larger jobs may time out. Do not extrapolate these times to full productions.

## Interchange and rights

The catalog records origin, digest, format, dependencies, changes and licensing status. The Fox model is by PixelMannen (CC0), rig and animation by tomkranis and conversion by @AsoboStudio and @scurest ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The proof scales the character, aligns the walk with the road, follows it with a camera and adds captions and speech. Retain [the credits](assets/characters/fox/CREDITS.md) and [license](assets/characters/fox/LICENSE.md). NOASSERTION marks unresolved rights for project derivatives. Review [voice and dependency terms](VOICE.md) separately before distribution.

Use blend as the editable source and GLB as the interchange asset. The existing [round-trip evidence](STABILIZATION.md) covers the selected walk and textured skin in Blender and Three.js. scripts/inspect_asset.py reads a bounded binary JSON header and reports skins, clips, required extensions and VRM metadata without resolving external resources. The [VRM specification](https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/README.md) defines humanoid, expression and metadata semantics. Only VRMC_vrm detection was exercised with synthetic metadata. There is no avatar importer, retargeter or automatic license approval.

The [GSAP Standard License](https://gsap.com/community/standard-license/) permits commercial use within its terms and restricts certain no-code visual animation builders competing with Webflow. A commercial AMS editor needs a use-specific review before embedding or redistributing GSAP. Seek written clarification for uncertain designs. Isolation makes replacement practical and grants no additional rights. The proof uses the Python overlay path and requires no GSAP.

The generated manifest records exact output hashes and the source inputs for the build. Scene files use Blender-relative render paths, so the generated registration does not depend on the checkout's absolute path. Existing manually produced `output/valley-*` folders remain untouched and are not used by the build.

Next milestone: measure several representative camera angles before changing the draft policy. Keep final jobs bounded until the worker can split them by measured cost.
