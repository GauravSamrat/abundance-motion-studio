# Shot-level rendering investigation (report only, nothing implemented)

Milestone question: how can the current Blender pipeline support independent
per-shot rendering, re-rendering only a modified shot, reusing unchanged shot
renders, and combining shots in timeline order without re-rendering everything?

Status: investigation + recommendation. No compiler, cache or Studio code was
modified in this milestone.

## 1. What exists today

### 1a. The Time Machine Blender pipeline (bespoke, data-driven shots)

| Piece | File | What it does |
|---|---|---|
| Room builder | `assets/background/build_scene.py` | Rebuilds the whole Drawing Room from `scene_config.json` in ~4 s, sets up `MainCam` and Freestyle linesets. |
| Character previz / calibration | `production/tools/build_seated_previz.py` | Appends 6 rigged cast assets, poses them from calibration, renders stills. |
| Demo previz (this milestone) | `production/tools/build_demo_previz.py` | Builds room + cast + demo props, evaluates `animation_cues.json` + `pose_calibration.json` + `camera_timeline.json` for frames 1-1109, renders stills, bakes `demo_previz.blend`. |
| Shot table | `production/camera_timeline.json` | 11 shots S01-S11 with `start_s`, `end_s`, `lens_mm`, `keys` (hard cuts, no transitions). Today it is consumed as camera data only. |

Facts that matter for shot rendering:

- Every run rebuilds the scene from scratch (room build ~4 s; character
  appending ~2 s) and then renders. Build cost is negligible next to Cycles
  frames, so a shot renderer does not need a saved master `.blend` to start
  from - it can reuse `build_world()` and render only the frames it needs.
- There is no shot-scoped entry point: `build_demo_previz.py` renders named
  stills or bakes the full 1-1109 frame range. There is no per-shot cache and
  no assembler for shot clips.
- `camera_timeline.json` already partitions the film into independent,
  non-overlapping, hard-cut shots; the animation cues are time-stamped, so any
  frame range can be evaluated in isolation (all pose/prop state is a pure
  function of time except the two visibility switches, which are step
  functions of time).
- Blender's per-frame output is deterministic for the same inputs (Cycles
  fixed seed, emission-only materials), so a cached shot clip stays valid as
  long as its inputs do not change.

### 1b. The generic Studio 2 compiler (2D scenes, not used by Time Machine)

| Piece | File | What it does |
|---|---|---|
| Compiler | `src/compiler.py` `ProjectCompiler.render_cached` (lines 252-439) | Loops over timeline **segments**; `cache.lookup(key, width, height, fps, frames)`; on miss renders the segment with Pillow (`render_segment`) into one clip and `cache.store(key, clip)`; copies clips to a temp dir and assembles with ffmpeg concat demuxer `-c copy` (`compiler.py:384-426`); audio is muxed separately on publish (`_publish`, line 428). |
| Timeline | `src/timeline.py` `segment_fingerprint` (lines 153-189) | Fingerprint of a segment = hash of (scene dict + ctx + plates keys + fps) for `scene` segments, or (from-scene + to-scene + transition spec + frame spans) for `transition` segments. |
| Cache | `src/cache.py` `hash_data`, `engine_fingerprint` (lines 45-88), `SceneCache` (lines 91-149) | Key = sha256 over cache_version, engine fingerprint (hashes of 14 Studio modules + fonts + Pillow/Python/platform/ffmpeg version), scene dict, ctx, fps and asset file hashes. Clips stored as `<sha256>.mp4`. |

Why it cannot be reused as-is for Time Machine shots:

- Granularity is one clip per **scene segment**, and a segment is the whole
  scene occurrence on the timeline - there is no concept of a shot inside it.
  A 75 s film with 11 shots rendered by this compiler would cache as one clip
  whenever the same scene is used once, so any change to one shot
  re-renders the whole thing.
- The compiler is a 2D Pillow renderer (`render_segment(self.project, segment, self.ctx)`); it
  has no Blender path. Time Machine is a bespoke 3D pipeline and does not go
  through `ProjectCompiler` at all.
- There is no CLI flag to render only one segment/shot; `render_cached` always
  walks all segments and then concats all clips.
- The 11 Time Machine shots are all `scene` segments with no transitions, so
  the segment model gives no benefit anyway.

Reusable ideas (not code to call directly): the hash-keyed clip cache with an
engine fingerprint, and the ffmpeg concat-demuxer assembly recipe.

## 2. Smallest practical architecture (recommendation)

Two small scripts in `projects/time_machine_ch1/production/tools/`, using
`camera_timeline.json` as the shot table. No changes to Studio `src/` or to
the approved plan files.

### 2a. `render_shot.py` - render exactly one shot

```
blender -b --factory-startup -P render_shot.py -- --shot S07 [--tier review|final] [--force]
```

1. Read `camera_timeline.json`; take `frame_start = round(start_s*24)+1` and
   `frame_end = round(end_s*24)` for the requested shot (1109 frames total,
   hard cuts, frames are contiguous with no overlap).
2. Compute the **shot fingerprint**: sha256 over
   - generator script bytes (`demo_props.py`, `build_demo_previz.py`,
     `build_scene.py`), `scene_config.json`, character `.blend` + preset hashes
     (reuse `protected_hashes()`), Blender version;
   - the shot's own entry in `camera_timeline.json` (keys, lens);
   - the time-window slice of `animation_cues.json`,
     `character_placements.json`, `pose_calibration.json` and `audio_timeline`
     sync points that overlap `[start_s, end_s]`;
   - render settings of the tier (resolution, samples, engine, freestyle on,
     fps).
3. Cache lookup: `renders/shots/<shot_id>/<fingerprint>/shot.mp4` (+ `meta.json`
   with frame range, seconds, blender version). If present and `--force` is
   not given: reuse, print `SHOT HIT`. This is the same lookup/store pattern as
   `SceneCache` (`src/cache.py:91-149`).
4. On miss: `build_world()` once (~6 s), apply the shot's camera keys and
   pose/prop evaluator for frames `frame_start..frame_end` **only**, render PNG
   frames (or pipe straight to ffmpeg), encode one clip at the tier's
   resolution/fps, store under the fingerprint, write `meta.json`.

### 2b. `assemble_cut.py` - combine whatever is already rendered

```
python assemble_cut.py --shots S01..S11 --tier review
```

1. For each shot id read `camera_timeline.json` in timeline order and compute
   the same fingerprint.
2. If a clip is missing/stale, call `render_shot.py --shot <id>` for just that
   shot (or stop and list the missing shots with `--check`).
3. Write a `ffconcat` manifest (`file '.../shot.mp4'`, `duration ...`) using
   the exact recipe already proven in `src/compiler.py:384-426` and run
   `ffmpeg -f concat -safe 1 -i concat.txt -c copy -movflags +faststart cut.mp4`.
   All shots are hard cuts and share fps/resolution, so stream-copy
   concatenation is exact and needs no re-encode.
4. Audio is muxed once, afterwards, from the approved audio timeline - not per
   shot, so re-rendering one shot never touches audio.

### 2c. What this gives

- Change one shot's camera key or an animation cue inside its time window:
  only that shot's fingerprint changes -> one shot re-renders, the other ten
  are reused as-is, assembly is a second-long concat.
- Change something global (palette, a generator function, a character asset):
  all fingerprints change -> everything re-renders, which is the correct
  behaviour.
- Review tier (e.g. 540x960, 6-8 samples) and final tier (2160x3840, 64
  samples) are separate cache entries under the same shot folder.
- Cost: two small scripts, no new services, no Studio changes, reuses the
  existing shot table, evaluator, world builder and the compiler's concat
  recipe.

### 2d. Limits to keep in mind

- Only hard cuts: an overlap/cross-fade between shots would need a separate
  transition step (the Studio compiler handles those as separate segments;
  the approved Time Machine plan has none).
- Frame ranges in `camera_timeline.json` are second-based; the renderer must
  derive integer frame ranges once and store them in the cache metadata so
  two shots can never share a frame.
- The fingerprint must include the calibration file, because the
  Psychologist's A06/A07 keys are replaced by `pose_calibration.json`.
- Studio `src/` is the 2D engine; the shipped `dist/AMS Studio/_internal/seed`
  copy is separate. Neither needs to be touched for this.

## 3. Recommendation

Adopt 2a + 2b as the next engineering step **before** any final-quality
render, because at 2160x3840 / 64 samples per-shot caching is what makes
iteration affordable. Do not generalise Studio's segment cache to 3D shots;
the shot table already exists in `camera_timeline.json` and two small scripts
cover the whole need.
