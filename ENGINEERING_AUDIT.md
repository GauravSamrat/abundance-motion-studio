# Abundance Motion Studio engineering audit

Snapshot of the working tree on 2026-12-12 UTC. Scope includes the six modified tracked files, untracked voice, sound, renderer, asset and test work, ignored cache and outputs, and the two neighboring abundance-labs experiments. A clean checkout of HEAD alone cannot reproduce this state. No commit, package installation into the project, release or publication was performed.

## Evidence and limits

The baseline ran 37 tests in 16.6 s. After changes 40 passed and one optional neural test skipped out of 41. Run `python -m unittest discover -s tests -v` from the root. The suite includes short FFmpeg regression fixtures. No full Blender or HyperFrames animation was rendered.

| Area | Status | Evidence and remaining risk |
|---|---|---|
| Python engine | Working on tested fixtures | All three showcase JSON files validated. Tests exercise transitions, scene cache reuse/invalidation, rendering, audio-only changes and muxing. Existing orbit decodes as 240 frames at 640×360 over 10 s with AAC. Large productions untested. |
| Universal Renderer | Partial | Python delegates to engine.py. Underlying engine tested, wrapper Python branch not separately rendered. HyperFrames reuse remuxed a temporary copy of Bodhloom twice, including after edits. 192 H.264 frames, 720×1280, AAC, 8 s each, 0 ms stream duration difference. No Blender dispatch. Visual reuse checks existence only, so edits can leave it stale. |
| HTML, GSAP and HyperFrames | Existing media working, fresh snapshot blocked here | Both sibling MP4s hash-identical to repository Bodhloom visual and 15 s 1080p demo. Bodhloom HTML also identical. Paused GSAP 3.14.2 timeline references jsDelivr. Cached CLI 0.10.37 lint gave zero errors or warnings. Offline npx failed ENOTCACHED even with a cached executable. Direct snapshot refused the group-writable home cache. Permissions unchanged. No proof of fresh browser playback or offline dependency resolution. |
| Voice | eSpeak working, Kokoro unavailable in active Python | Local INT8 and voices files total about 116 MiB. Twelve audition WAVs match the eight English and four Hindi voice IDs. All 51 output WAVs read with complete payloads and nonzero bytes. This cannot establish speaker identity, intelligibility or model provenance. Active Python lacks kokoro-onnx and onnxruntime. Use the optional environment in VOICE.md and AMS_TEST_KOKORO=1 for a real rerun. |
| Audio and effects | Working within existing interfaces | Tests cover mixing, ducking, FFmpeg conversion, narration cache, six seeded generators and boundaries. Timeline accepts WAV or tone for SFX. Generate procedural effects to WAV first. No perceptual quality or loudness certification. |
| Terrain, camera, water and wind | Working on valley fixture | Opened all five original blend files. First world has 221 objects. Generated 109 shared-mesh pine crowns with independent sway. At frames 1 and 18 in living-world, camera moved from (0,-25,10) to (-1,-17,7), Wave A went from 1 to −0.988 and one crown X rotation changed from −0.021 to 0.021 radians. Shader noise and shape keys approximate water. No fluid solver. |
| Civilization and atmosphere | Village and sunset working, remaining presets unverified | Original village has 271 objects and a separate active camera. Rebuilt roads, houses and bridge, rendered village and sunset. Original sunset has 221 objects and precedes village in content. Mist reproduced the missing denoiser failure before the fix. Mist after the fix, cloudy, day, sunrise and night still need visual tests. |
| Animal and motion | Partial, verified with temporary dependency | System Blender's glTF importer failed without NumPy. Unpacked Ubuntu python3-numpy 1.26.4 (4.44 MB download) in a temporary folder for Blender Python 3.12 only. Imported three objects, one armature and Walk_root from Fox.glb. Rendered wildlife and journey frame 12. Reopened the 24-frame 12 fps journey. At frames 1, 5, 12 and 24 bone matrices changed, the controller travelled 2.4 m along Y and camera followed. Existing rig only. Foot contact, slip, heading, retargeting, automatic rigging and human characters remain unverified. |

All five original repository MP4s decoded through FFmpeg with error stopping enabled. The frame directories were empty at inspection. Saved blend files alone did not demonstrate that rendering had finished. New stills are in the ignored local directory `output/foundation.f3CFs4p6/`. Treat them as diagnostic images. The fox and sunset show conspicuous sampling noise.

## Changes and reproduction

* Each Blender stage now calls src/blender_preview.py. On this Blender 4.0.2 build the Cycles OpenImageDenoise flag is false. Previously a save could succeed and the render then fail. The helper disables unavailable denoising and caps CPU threads at two. The private Cycles flag may vary by Blender build. Missing flags default to raw samples. Older saved scenes retain their original settings.
* src/valley.py shares the river, roads, seed and walk endpoints across terrain, village, import and motion. Defaults reproduce the previous formula. Change the layout only when rebuilding downstream stages.
* scripts/render_project.py checks soundtrack and output identity before paying for a fresh render. Previously --fresh substituted a temporary visual before the muxer checked identity, potentially replacing the source visual. Set AMS_HYPERFRAMES_BIN to an absolute trusted CLI path, or use PATH. Offline npx remains the fallback. A private writable browser cache is still required.
* For safe Blender experiments copy src, assets and renderers into a new scratch root with an empty output directory. The stage scripts write fixed names. Run nature on factory defaults, then feed first-world.blend to flythrough, world-journey.blend to living_nature, living-world.blend to civilization and first-village.blend to atmosphere or life. Feed first-wildlife.blend to character_motion. Use Blender background mode, --disable-autoexec, --python-exit-code 1 and -P with the stage path. Use a Blender distribution with NumPy in its own Python for life. The temporary dependency is not a permanent fix.

## Resource policy

Observed two CPUs, 7.8 GiB RAM (3.6 GiB available at inspection), no swap, 16 GiB free storage, no /dev/dri or nvidia-smi. Python 3.14.2, Pillow 13, FFmpeg/ffprobe 6.1.1, eSpeak NG, Node 24.22.2 and Blender 4.0.2 were available. GPU rendering was not tested.

Run `python scripts/benchmark_frame.py output/first-village.blend --frame 18` on trusted files. The probe uses a temporary PNG, 45 s timeout, two CPU threads, 160×90, one Cycles sample and no denoising, compositor or sequencer. It decoded a 43,233-byte PNG with luma 0–244 in 1.928 s including startup. Initial patched single stills took Blender 6.03 s for terrain and 8.66 s for village at 640×360, and 5.25 s for sunset at 480×270, all eight samples. These are individual observations with different workloads. Recheck a representative frame at intended settings before estimating a job.

| Target | Proposed operating policy |
|---|---|
| Windows | Resolve executables on PATH. Check free disk, available RAM, CPU affinity and Blender device list. Start one CPU worker. Compare one identical frame on a supported GPU only if requested and available. |
| Codespaces | One task at a time, two threads or fewer, one browser worker. Reuse scene clips, speech and encoded video. Avoid concurrent browser, model and Blender sessions. |
| Colab CPU | Check runtime and disk at session start. Stage only required files. Use the CPU probe, checkpoint verified artifacts and hashes to approved persistent storage before disconnect. |
| Colab GPU | Confirm allocation and Cycles backend, inspect VRAM and test a single frame. Fall back to CPU on unsupported devices. Keep synthesis and video muxing off GPU. |
| Future cloud | Opt in per job with cost, time and byte ceilings. Send missing content hashes only. Return checksummed frames and measured usage. No automatic paid fallback. |

Before scaling, reserve space for inputs, temporary files and final output. Estimate frame storage from representative PNG bytes × pending frames with headroom. Stop on timeout, memory pressure or insufficient free space. Reduce samples and resolution before adding workers. Keep existing outputs until explicitly authorized to prune. Use short structured reports and selected thumbnails for review.

## Interoperability plan

Keep the current compiler, timelines and renderer selectors intact. Use a versioned shot description above adapters. This illustrative fragment mirrors the serializable Valley fields. It is a design example, not an accepted Universal Renderer input.

```json
{"version":1,"id":"valley-walk","fps":12,"frames":[1,24],"units":"m","up":"Z",
 "layout":{"seed":42,"amplitude":2.5,"frequency":0.14,"road_offset":4.5,"walk_start":-5.0,"walk_end":-2.6},
 "actors":[{"id":"fox","asset":"assets/characters/fox/Fox.glb","clip":"Walk","path":"east-road"}]}
```

Nature provides terrain and paths. Civilization consumes paths and exports surfaces and obstacles. Human and Animal bind skeletons and clips to stable actor IDs. Physics samples contacts on those surfaces. Atmosphere and Universe provide environment layers. A camera adapter selects targets. Use seconds for media cues and explicit inclusive frame ranges for Blender. Keep 48 kHz audio separate. Resolve asset IDs to hashes, licenses and attribution.

Keep editable procedural nodes in blend files. Bake evaluated transforms, skinning, morph targets and PBR maps for GLB delivery. Convert axes once at export. Test a known landmark, scale, clip duration and pose in Three.js. Hash normalized layer inputs, upstream hashes, tool versions and render settings. Rebuild only affected layers. A narration edit should reuse the visual unless it drives mouth motion. Next priorities are a reproducible optional runtime, verified browser snapshot, and one GLB round trip before expanding engine scope.

See [open-source candidates](OPEN_SOURCE.md).
