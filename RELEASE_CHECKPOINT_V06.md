# Proposed v0.6.0 Cinematic and GPU Foundation Checkpoint

**Status: proposal for review only.** No commit, tag or push has been made.
The reviewed base is `v0.5.0-foundation` at
`d54b06b0f117b4915d109b28e47252a7ae3f959c` on `main`. The v0.6.0 changes
were present as local modifications and untracked files during this review.

## Summary

- Add authored camera presets, subject targeting, azimuth/elevation and
  aperture controls; daylight, sunset, overcast and trail-sunset looks; and
  Draft, Balanced and Cinematic profiles.
- Add Cycles CPU/CUDA/OptiX selection, bounded capability and GPU smoke
  checks, explicit CPU-fallback behavior, resource reporting and cache keys
  that distinguish effective backend and GPU identity.
- Include focused tests, the single-frame benchmark tools, a Colab notebook
  and setup instructions for a private, reproducible benchmark workflow.
- Continue using the previously reviewed Mage and Fox assets and their
  existing credits and license notices. No new asset binaries are proposed.

## Verification reported for this checkpoint

- The latest reported standard suite had **67 passed and 1 optional test
  skipped**. Successful CPU fallback and backend-aware cache reuse were also
  reported. These tests were not rerun for this checkpoint.
- The recorded CPU/OptiX comparison is a single 640 x 360 Balanced still:
  CPU frame 34.4373 s, OptiX frame 5.9656 s, 5.7726x frame speedup,
  76.553 dB PSNR and 0.0013918 mean absolute error. Its detailed hardware,
  driver, Blender version and job times are not present in the local report.
- The actual Colab CUDA notebook output, supplied for this checkpoint,
  reports a separate matched 640 x 360 still run:

  | Measurement | CPU | CUDA |
  |---|---:|---:|
  | Frame time | 32.6646 s | 7.7761 s |
  | Blender job time | 35.306 s | 10.377 s |

  The reported frame speedup is approximately **4.20x**; decoded RGB
  comparison is **76.269687 dB** PSNR and **0.0014887153** mean absolute
  error. The run used an NVIDIA Tesla T4, 15,360 MiB installed VRAM,
  driver 580.82.07, Blender 4.2.18 LTS and OpenImageDenoise. Installed VRAM
  is capacity, not measured peak usage. Its actual notebook artifacts were
  saved to private Google Drive and are not present in this checkout.
- The CPU/OptiX and CPU/CUDA runs are separate experiments with separate
  CPU baselines. Their CPU times should not be compared across runs. PSNR
  and mean absolute error measure pixel agreement, not artistic quality.
- No render, GPU benchmark, source-archive creation or download was performed
  for this checkpoint.

## Limitations

- Measurements cover one 640 x 360 still per device, not animation,
  throughput, other scenes or general performance guarantees.
- GPU usability depends on the Blender build, accelerator, driver and
  successful Cycles smoke render. The local Codespaces probe had no CUDA or
  OptiX device and no OpenImageDenoise; its local CPU-only measurements are
  not substitutes for the Colab runs.
- The CUDA run's numeric results are supplied from actual notebook output,
  but the underlying private Drive artifacts were not available for
  independent reinspection here. No CUDA peak VRAM usage is claimed.
- Generated stills, benchmark JSON/logs, source archives and Colab outputs
  are intentionally excluded. Reproducible instructions create a local
  transfer archive from the approved committed source and ask users to
  verify the separately obtained Blender archive.

## Exact proposed file inventory

There are **26 proposed paths**: 12 modified tracked files and 14 new files.
Only the paths below are approved for staging.

### Modified tracked files (12)

- `CHANGELOG.md`
- `CREATIVE.md`
- `README.md`
- `projects/encounter.json`
- `renderers/blender/plates.py`
- `scripts/check_encounter.py`
- `scripts/plan_story.py`
- `src/creative.py`
- `src/engine.py`
- `src/plate_adapter.py`
- `tests/test_characters.py`
- `tests/test_creative.py`

### New files proposed (14)

- `CINEMATIC.md`
- `COLAB_BENCHMARK.md`
- `GPU_RENDERING.md`
- `RELEASE_CHECKPOINT_V06.md`
- `notebooks/gpu_benchmark.ipynb`
- `renderers/blender/cycles_devices.py`
- `renderers/blender/framing.py`
- `renderers/blender/look.py`
- `renderers/blender/quality.py`
- `scripts/benchmark_devices.py`
- `scripts/benchmark_encounter.py`
- `src/cinematic.py`
- `src/render_device.py`
- `tests/test_render_device.py`

## Exclusions

Do not stage `.vscode/settings.json`, `output/` (including rendered images,
videos, generated GLBs, benchmark reports and logs), `cache/`,
`output/colab-transfer/ams-colab-source.tar.gz`, preview dependencies,
bytecode/cache directories, virtual environments, credentials, model weights,
temporary evidence or local configuration. The source archive is a private
transfer input created only after approval and commit; it is not a checkpoint
file. No new generated output or secret-bearing file is part of the inventory.

## Review and staging checks

- The working base is unchanged from the foundation tag; the candidate
  changes consist of the listed source, test and documentation paths.
- The staged index contains exactly the 26 paths above, and
  `git diff --cached --check` passes. The secret-signature and excluded-path
  scans found no credential or generated/local-environment paths in the
  staged inventory.
- VS Code test discovery did not expose matching Python test items, so the
  suite was not rerun here. The reported 67-pass/1-skip result and CPU
  fallback/cache checks are carried forward, not independently revalidated.
- `.vscode/settings.json` and ignored generated/cache paths remain unstaged.
  Do not commit, tag or push until this checkpoint summary and inventory have
  been approved.
