# AMS v0.6 Cinematic Quality Foundation

The original foundation still used a 30 mm two-shot from the river side of the trail. The [optimized encounter](#balanced-rendering-optimization) uses the same assets from a lower, more side-on angle. The Mage’s face is visible under the hat, the Fox appears lower in the composition, and the path leads past them toward the bridge and the village roofs. The foundation shot used the existing character rigs, source pose at frame 10, terrain and village geometry. The sunset preset warms the direct light and the façades. Cool fill and distance haze separate the foreground trail from the far bank.

## Creative controls

USS 0.1 and `creative.version: 1` are supported. The camera entity keeps its approved `binding` (for example, `encounter` or `trail-side`). Add optional preset settings to the entity and set `lighting` on the shot. [Mage and Fox project](projects/encounter.json)

```json
{"id": "tracker", "kind": "camera", "binding": "encounter",
 "preset": "medium", "target": "pair", "azimuth": 126, "elevation": 3}
```

| Camera preset | Framing |
|---|---|
| `establishing` | 25 mm with room around the subject to orient the viewer |
| `eye-level` | 38 mm with a shallow downward angle |
| `close-up` | 55 mm framing the upper subject, or a tight two-shot for `pair` |
| `medium` | 30 mm with clear characters and surrounding action |
| `wide-landscape` | 22 mm, elevated, with the subject smaller in the landscape |
| `character-tracking` | 38 mm following the target through evaluated poses |
| `slow-push-in` | 40 mm with eased tightening across the specified samples |
| `over-the-shoulder` | 40 mm from the actor’s side of the encounter, focusing toward the companion |

Use `target: "actor"` (default), `"companion"` or `"pair"`. A companion target requires a catalog binding with a companion. Over-the-shoulder chooses both roles from that binding. Set `azimuth` in degrees around world +Z from +X to prefer a side. Set `elevation` from −5° to 45° to prefer a height relative to the subject. Set `aperture` from 1.2 to 22 to enable depth of field. DOF uses the selected subject center as its focus plane. The proof keeps both characters in focus. Camera candidates must clear the scene beneath them, fit the intended pose and pass sampled first-hit visibility checks. The renderer reports the angle it selected and fails clearly if it cannot place the shot. Motion presets use the source samples listed in the action. Tracking and push-in search for a shared angle over the entire sample sequence. A sequence with no shared clear angle fails and can be split into shots. Each pose is still sampled independently, including tracking distance and focus.

Set the shot’s `lighting` to `daylight`, `sunset`, `overcast` or `trail-sunset`. Each combines a procedural sky, soft directional key, local ambient fill, AgX grading and distance haze from the Mist pass. The preset also applies world-space color variation and restrained bump to grass, trail soil, stone, wood, water, pine and plaster. The existing Blender plate uses the baked look when the lighting field is absent.

For future terrain work, ambientCG Ground 037 is a woodland soil reference. The 1K JPG bundle is 10 MB. Poly Haven’s Sunset Fairway offers a 1K CC0 HDRI with an open, warm horizon. The proof uses procedural shaders and the built-in sky, with zero external map downloads and zero volumetric bounces. [ambientCG Ground 037](https://ambientcg.com/view?id=Ground037) · [Poly Haven Sunset Fairway](https://polyhaven.com/a/sunset_fairway)

## Quality profiles

| Profile | Plate resolution | Max samples | Adaptive threshold | Total bounces | Texture edge limit | Per-frame render budget |
|---|---|---:|---:|---:|---:|---:|
| Draft | Long edge up to 320 px on small hosts, 640 px otherwise | 12 | 0.12 | 4 | 512 px | 90 s |
| Balanced | Project dimensions | 20 | 0.09 | 3 | 1024 px | 60 s |
| Cinematic | Project dimensions | 64 | 0.025 | 10 | 2048 px | 360 s |

Select a profile with `--profile` in `src/engine.py` or `scripts/plan_story.py`. The legacy `final` flag still selects fixed sampling at full resolution. The three new profiles use adaptive sampling and OpenImageDenoise on compatible Blender builds. On the tested system Blender uses a bilateral compositor fallback. Balanced guides the filter with unlit diffuse color and surface normals. Draft can downscale packed textures in memory. Balanced and Cinematic retain the requested plate resolution and sample ceiling regardless of host capacity. Explicit overrides in `creative.quality` accept `size` (even width and height), `samples`, `adaptive`, `threshold`, `denoise`, `bounces`, `texture_limit`, `seconds` and `device`. For example, `"quality": {"samples": 48, "seconds": 240}` changes both controls. Match the aspect ratio of an explicit plate size to the project dimensions for undistorted compositing. Timeouts fail the job and leave its plates unpublished. A texture cap is applied after loading and can reduce render-time texture storage. It does not cap the import peak or total process memory.

The host checks CPU affinity, cgroup limits and available hardware capacity when choosing CPU threads and the Draft size cap. Creative renders default to `"device": "auto"`, which tries OptiX, CUDA and then CPU at preflight. Set `"device": "cpu"` to pin CPU for comparisons with the historical CPU timings below. Explicit GPU requests require `"cpu_fallback": true` to permit CPU fallback. The render report records the requested device, effective backend and any CPU fallback reason. The matched Balanced benchmark measured a 5.7726x OptiX frame speedup. [Device strategy and verified benchmark](GPU_RENDERING.md)

The compiler keys plates by resolved camera, lighting, pixel-affecting quality controls, actor, pose, scene digest and renderer dependencies. A time-budget edit can reuse finished plates. Audio and captions stay outside the plate key. Existing bindings continue to work without new fields.

## Reproduce

Use Blender on PATH and the existing [NumPy setup](STABILIZATION.md) when needed. Run `python scripts/check_blender.py` once to build or register the source valley, then run `python scripts/benchmark_encounter.py`. The benchmark creates a new output directory with one Draft plate, one Balanced plate, a comparison and JSON metrics. `--baseline` selects the previous preview when it lives outside the checkpoint path. `--profile cinematic` measures a single Cinematic frame. The benchmark calls the compiler’s normal plate cache and skips video encoding and animation rendering.

## Foundation encounter benchmark

Blender 4.0.2, Cycles CPU, two threads, 7.76 GiB host RAM. About 4.7 GiB was available before the Balanced run. No supported Cycles GPU or OpenImageDenoise was detected. Frame time includes rendering, compositing and writing PNG. Job time includes Blender startup, scene loading, actor grounding and frame preparation. Peak RSS is Blender’s Linux process high-water mark through the end of the job.

| Still | Resolution | Max samples | Frame seconds | Job seconds | Peak RSS |
|---|---:|---:|---:|---:|---:|
| Draft (local still excluded) | 320×180 | 12 | 5.4534 | 8.870 | 756,724 KiB / 738.99 MiB |
| Balanced (local still excluded) | 640×360 | 32 | 32.6615 | 36.052 | 773,964 KiB / 755.82 MiB |
| Cinematic benchmark (local still excluded) | 640×360 | 64 | 88.2826 | 92.336 | 769,732 KiB / 751.69 MiB |

The eight-sample scouts had stronger visible grain. Draft uses 12 samples for quick composition feedback. Balanced keeps the two 1024 px character maps at source resolution, versus 512 px in Draft. All three use adaptive minimum samples of 4, CPU seed 42, diffuse/glossy/transmission/volume bounces of 3/4/4/0, and two bilateral filter iterations. The transparent bounce caps are 4, 6 and 8. Cinematic took 2.7 times the Balanced frame time at the same resolution, with a modest visual improvement on this frame. Balanced is the production still for this proof. Its local measurement report (`output/cinematic-v06-3z8dpp7o/benchmark.json`) is excluded from the checkpoint.

The sunset uses a 23° sun elevation, 245° azimuth, 6° angular diameter and AgX Medium High Contrast at +0.05 EV. The camera measures 96.9% Mage and 89.1% Fox visibility in the first-hit vertex sample, with a minimum normalized screen margin of 13%. The local before-and-after image (`output/cinematic-v06-sxuwsvyc/before-after.png`) scales the original 480×270 checkpoint still (`output/milestones/mage-and-fox.png`) and the 640×360 Balanced panel to the same display size. Timings for the original milestone PNG are unavailable. The associated settings and measurements (`output/cinematic-v06-sxuwsvyc/benchmark.json`) are generated evidence and are not included.

All eight presets found a safe placement at encounter frame 10 with an f/5.6 depth-of-field setting. Tracking and push-in also found a shared angle at frames 1, 10 and 12. The proof rendered stills only. The selected angle favors the Mage’s face and the village, with the Fox seen mainly from behind. Bilateral filtering softens fine detail. Review an OpenImageDenoise-enabled Blender build and a more lateral Fox composition before a higher-resolution production pass.

Retain the source asset credits with the exported stills. [Mage credits](assets/characters/mage/CREDITS.md) · [Fox credits](assets/characters/fox/CREDITS.md)

## Balanced rendering optimization

The new still uses source frame 12 and retains the 30 mm lens. At 126° azimuth and 3° elevation, the camera is 1.863 m above the valley datum, 0.776 m lower than the foundation camera. Both silhouettes have room on the trail and the Fox’s head, legs and tail read in profile. The first-hit vertex check measured 100.0% visibility for the Mage and 90.6% for the Fox, compared with 96.9% and 89.1% in the foundation shot. Both have a 13% minimum screen margin. The tighter view gives more screen space to the characters and less to the bridge and rooftops.

The `trail-sunset` preset uses a warm 6° sun at 28° elevation and 196° azimuth, arriving from the river bank. Key energy is 2.4, sky strength is 0.26 and the cool local fill remains 175 W. AgX Medium High Contrast stays at +0.05 EV. The registered valley blend, materials, packed textures and compiler cache are reused. The 1024 px source character textures remain full size.

The installed Blender 4.0.2 package reports `_cycles.with_openimagedenoise == False`. No standalone executable or shared library was found in the existing package, executable and library paths checked. Balanced therefore uses a one-pass bilateral filter with a diffuse-color and normal guide. Its color sigma is 0.13 and spatial sigma is 1.35. This preserves edges around fabric colors and character silhouettes more clearly than a guide made from the noisy render. Some shadow and wall detail still softens. OpenImageDenoise remains available to the renderer when a compatible Blender build supplies it.

Matched 320×180 tests used the new pose, camera and lighting on CPU Cycles with two threads. Timings include compositing and PNG writing. One run per setting measures the combination on this scene without establishing a general speed guarantee.

| Sampling and filter | Frame seconds | Blender job seconds | Peak RSS |
|---|---:|---:|---:|
| Foundation budget, 32 samples and 6 bounces, self-guided filter | 10.7443 | 14.821 | 773,560 KiB |
| 20 samples and 3 bounces, self-guided filter | 7.8530 | 11.699 | 773,700 KiB |
| 20 samples and 3 bounces, diffuse-color and normal guide | 8.2737 | 12.058 | 773,680 KiB |
| 16 samples and 3 bounces, diffuse-color and normal guide | 8.3145 | 12.133 | 773,652 KiB |

The 20-sample guided setting retained more sampling headroom than the 16-sample test at comparable measured cost. The guided 20-sample setting saved 2.4706 seconds (23.0%) per 320×180 scout frame compared with the old budget and filter. The guide cost 0.4207 seconds against the new self-guided scout and improved visible edge definition.

Reproduce the optimized still with the shared cache.

```bash
python scripts/benchmark_encounter.py --profile balanced \
  --baseline output/cinematic-v06-sxuwsvyc/balanced.png \
  --baseline-label 'v0.6 foundation Balanced' --cache-dir cache/scenes
```

### 640×360 result

| Balanced still | Frame seconds | Blender job seconds | Peak RSS |
|---|---:|---:|---:|
| Foundation | 32.6615 | 36.052 | 773,964 KiB / 755.82 MiB |
| Optimized | 25.1824 | 29.078 | 775,060 KiB / 756.89 MiB |

The optimized shot used 22.9% less frame time and 19.3% less job time. Peak memory increased by 1.07 MiB (0.14%). It used a 60 s frame budget, a 20-sample cap, an adaptive threshold of 0.09, a 4-sample adaptive minimum and 3 total bounces. The full-resolution shots differ in camera, pose and lighting. The matched scouts measure the sampling and filter changes with that framing held fixed. Reopening the new plate from the shared cache verified its checksum and required zero Blender render jobs. The figures are single-frame CPU measurements. Indirect-light-heavy scenes and other hardware still need separate benchmarks.

The optimized still, native-resolution comparison, render settings and raw scout timings are local generated evidence under `output/cinematic-v06-_gss_7id/` and are excluded from the checkpoint.
