# Changelog

## v0.6.0-cinematic-gpu-foundation - proposed, unreleased

### Added

- Validated camera presets, subject targeting, framing angles, depth of field,
  lighting looks and Draft, Balanced and Cinematic quality controls.
- Cycles CPU, CUDA and OptiX selection with bounded capability checks,
  explicit CPU-fallback behavior and backend-aware plate and segment caching.
- A reproducible private Colab notebook for matched CPU/GPU still benchmarks,
  plus setup guidance that keeps source archives and generated evidence local.

### Verification

- Latest reported standard suite: 67 passed and 1 optional test skipped.
- CPU fallback and backend-aware cache reuse checks were reported as passing.
  These checks and the benchmarks were not rerun for this checkpoint.
- Existing OptiX comparison: CPU 34.4373 s, OptiX 5.9656 s, 5.7726x frame
  speedup, 76.553 dB PSNR and 0.0013918 mean absolute error.
- Reported Colab CUDA comparison on an NVIDIA Tesla T4: CPU 32.6646 s,
  CUDA 7.7761 s, 4.20x frame speedup, 76.269687 dB PSNR and 0.0014887153
  mean absolute error. See [GPU rendering](GPU_RENDERING.md) and the
  [checkpoint report](RELEASE_CHECKPOINT_V06.md) for run-specific context.

### Limitations

- The device comparisons are single 640 x 360 stills, not animation or
  throughput guarantees. They use distinct Colab runs and CPU baselines;
  compare each GPU only with its paired CPU measurement.
- CUDA figures came from the actual Colab notebook output supplied for this
  checkpoint. Its result artifacts are in private Google Drive, not this
  checkout. CUDA peak VRAM usage was not provided; 15,360 MiB is device
  capacity, not measured usage.
- Device support, drivers and denoising vary by Blender build. The notebook
  requires manual accelerator availability and does not install Blender,
  upload credentials or run automatically.

## v0.5.0-foundation - proposed, unreleased

### Added

- Rebuildable valley, river, forest, village, atmosphere and Fox environment
  from source, with deterministic inputs and dependency-aware output caching.
- Automatic registration and verification of source character assets and
  generated environments.
- Isolated-workspace setup guidance, regression tests and a bounded
  Mage-and-Fox preview.
- The v0.4.1 optional local Kokoro-82M INT8 English and Hindi narration,
  voice selection, sentence segmentation, pauses, narration caching and
  optional audio processing.

### Verification

- 58 tests passed and one optional Kokoro test was skipped in the standard
  test run.
- Two clean world builds matched on their source build key, canonical scene
  data and GLB output. Blender `.blend` serialization was not byte-identical.

### Remaining limitations

- The NumPy fallback is supported only for Linux with Blender Python 3.12;
  prefer a Blender build with NumPy bundled.
- Windows, GPU rendering, other Blender versions and full animation rendering
  are not verified. The checkpoint preview is bounded, not a finished film.
- The Bodhloom sample references local generated media that is not included.

## v0.4.0 - Audio & Narration Engine

- Added optional USS audio tracks for WAV files, sine tones and offline
  English, Hindi and Bengali narration through eSpeak NG.
- Added timed mixing, peak protection and automatic narration ducking.
- Integrated verified AAC muxing with cached and full rendering.
- Added the Orbit showcase and audio unit and integration tests.

## v0.3.0 - Cinematic Transitions

- Six cinematic transition effects
- Non-linear timeline planning
- Frame-based scene overlap
- Dependency-aware segment caching
- Frame-accurate video assembly
- Cinematic showcase project
- Permanent transition regression tests



## v0.2.0 - Intelligent Caching

Released: 2026-12-12

### Added

- SHA-256 scene fingerprinting
- Incremental scene rendering
- Persistent scene cache
- Asset content fingerprinting
- Engine and environment fingerprinting
- Cached clip checksum verification
- Corrupted cache recovery
- FFmpeg stream-copy assembly
- Configurable cache storage limit
- Manual and automatic cache cleanup
- Permanent regression test suite
- CLI version command
- Full rendering fallback

### Benchmark

Test project:
- Resolution: 640x360
- Frame rate: 24 FPS
- Scenes: 6
- Frames: 432
- Duration: 18 seconds

| Metric | Result |
|---|---|
| Cold cache | 9.03 seconds |
| Warm cache | 1.42 seconds |
| Speedup | 6.36x |
| Time saved | 84.27% |
| Cache hit rate | 100% |
| Cache storage | 0.098 MB |

Results are specific to the tested project and runtime.

### Current Limitations

- Sequential CPU rendering
- Oldest-file-first cache eviction
- Cache limit enforced after successful CLI rendering
- No concurrent cache locking
- No audio or scene transitions yet

## v0.1.0 - Foundation

- Python rendering engine
- Pillow graphics engine
- FFmpeg video encoder
- Six animation templates
- JSON project specification
- Project validation
- Preview generation
- MP4 export and verification
