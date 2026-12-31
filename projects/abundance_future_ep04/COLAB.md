# Colab / CPU render workflow — Episode 04 ("आठ दिन")

Everything in this episode is CPU-only and free/open-source. There is no paid service, no GPU requirement and no external model download at render time (the 72 voice WAVs, 58 plates, caption PNGs and text sprites are committed source assets). You can run the exact same commands on a local PowerShell, in a Colab CPU runtime (a T4 runtime is fine; the GPU is not used), or on any Linux box with Python 3.10+ and ffmpeg.

A Colab session has **not** been started by the assistant and **no video has been rendered yet**. Video rendering is left to you.

## 0. Format and authoritative numbers

| Item | Value |
|---|---|
| Episode title | आठ दिन (Episode 04, Abundance Future) |
| Final frame | 1920×1080, 16:9, 30 fps, H.264 (libx264) `yuv420p`, BT.709 |
| Draft frame | 960×540 (exact half of final), same codec settings (CRF 23, `veryfast`) |
| Duration | **448.033333 s** = 13,441 frames @ 30 fps (13441 × 1600 samples @ 48 kHz = 21,505,600 samples) |
| Scenes / shots / spoken lines | 12 scenes / 58 shots / 72 lines (8 narration + 64 dialogue) |
| Captions | 72 PNGs (full-frame 1920×1080 RGBA, pill in lower band, y 887–988) |
| Logical text sprites | 16 PNGs, 18 explicit placements (6 brand-intro beats + 12 overlays) |
| Audio master | `audio/master.wav`, 48 kHz stereo PCM16, 448.033333 s, −14 LUFS ±1, true peak ≤ −1 dBTP |
| Audio stems | `audio/stems/{dialogue,narration,music,ambience,sfx}.wav`, same format as master |
| MP4 audio | AAC 48 kHz stereo (draft 192 kbps, final 256 kbps) |
| Engine | None. `render_episode.py` is a self-contained Pillow + numpy + ffmpeg compositor; `src/engine.py` is **not** used. |

The single source of truth for timing is `build/timeline.json` (seconds + integer frame boundaries). `build/shots.json`, `build/scenes.json`, `build/captions.json` and `build/text_sprites.json` are derived from it.

## 1. What has to be on the machine / in Colab

```
projects/abundance_future_ep04/
  render_episode.py                 # renderer + --plan/--check validator
  ep04lib/
    config.py                       # paths, SR, loudness targets
    audio_measure.py                # BS.1770 LUFS, true peak, ffmpeg ebur128/ffprobe helpers
    audio_synth.py                  # deterministic synthesis instruments/SFX
    audio_score.py                  # 12-scene score, ambience beds, 19 SFX cues
    audio_mix.py                    # voice placement, ducking, silence rules, mastering, --build/--check
    render_spec.py                  # camera keys, sprite placements, brand intro, transitions, presets
    (art_gen.py, art_sets.py, art_common.py, captions.py, devtext.py, voices.py, timeline.py
     are the local asset-generation tools; they are NOT needed to render)
  art/plates_3d/S01_01.png … S12_01.png   # 58 graded 1920×1080 RGB plates (clean, no baked text)
  art/brand/                               # brand_bg, brand_logo, brand layer PNGs + brand_layers.json
  art/text/                                # 16 text sprites + 72 cap_*.png caption PNGs
  audio/voices/<line_id>.wav               # 72 original mono 48 kHz PCM16 voice WAVs (read-only)
  audio/stems/*.wav, audio/master.wav      # soundtrack outputs (build them, or upload them)
  build/timeline.json, shots.json, scenes.json, captions.json, text_sprites.json
  build/audio_mix_report.json              # written by ep04lib/audio_mix.py
  build/render_plan.json, render_plan_report.json  # written by render_episode.py --plan
  audio_plan.md, BUILD_REPORT.md, asset_manifest.json, COLAB.md (this file)
```

`art/plates/` holds the 58 original plates and is never modified. `art/plates_3d/` is the graded set the renderer reads.

Important for git: the repo's `.gitignore` ignores `*.wav` and `output/`. So `audio/master.wav` (and a fresh checkout's stems, if they were not committed) will not arrive through `git clone`. Either upload the master/stems, or simply rebuild them in Colab — see step 3.

### Dependencies

```bash
# Python packages (numpy/scipy/soundfile/Pillow are all that is needed)
pip -q install "numpy>=1.26" "scipy>=1.11" "soundfile>=0.12" "Pillow>=10.0.0"
# system tools
ffmpeg -version | head -1     # tested with ffmpeg/ffprobe 9.0.2, any recent 6+ works
ffprobe -version | head -1
python --version              # tested with Python 3.11
```

Not required: `onnxruntime`, `supertonic` (voice WAVs are already generated and committed), Chrome/Chromium (text sprites already generated), Blender, OpenCV, moviepy, GPU libraries.

### Getting the files into Colab

- **Option A (git, after the branch/commit is pushed by the owner):**

  ```bash
  git clone https://github.com/GauravSamrat/abundance-motion-studio.git
  cd abundance-motion-studio/projects/abundance_future_ep04
  ```

- **Option B (not pushed yet — upload):** zip the `projects/abundance_future_ep04/` folder locally **including** `art/plates_3d`, `art/brand`, `art/text`, `audio/voices`, `audio/stems`, `audio/master.wav`, `build/*.json`, `ep04lib`, `render_episode.py` and the markdown docs (the raw `art3d/`, `art/plates/` and `previews/` folders are not needed on Colab). Upload the zip to Colab (Files panel or Google Drive) and unzip it so that the folder path ends in `projects/abundance_future_ep04/`, then `cd` into it.

In both cases run all commands below **from the `projects/abundance_future_ep04/` directory** (not the repo root).

## 2. Step 1 — validate the soundtrack (no re-render)

```bash
python ep04lib/audio_mix.py --check
```

- Reads the six WAVs from disk and recomputes every measurement independently of the build code path.
- If `audio/master.wav` is missing (fresh clone), build it first (deterministic, CPU-only, a few minutes, overwrites the five stems + master):

  ```bash
  python ep04lib/audio_mix.py --build
  ```

- Expected: every check line `[PASS]`, last line `[audio] overall: PASS`. See `audio_plan.md` and `BUILD_REPORT.md` for what is checked.
- Outputs: `audio/stems/dialogue.wav`, `narration.wav`, `music.wav`, `ambience.wav`, `sfx.wav`, `audio/master.wav`; report `build/audio_mix_report.json` (and plan notes `build/audio_mix_plan.json`).

## 3. Step 2 — validate the render plan (renders nothing)

```bash
python render_episode.py --plan      # alias: --check
```

- Checks every input: 58 plates in timeline order, 72 captions and their frame timings, 16 text sprites + 18 placements, plate label panels, end-card clear zone, brand-intro assets/beats, camera keys for 58 shots, 57 shot boundaries + 7 effects, audio master/stems format, ffmpeg availability.
- Expected: `[plan] overall: PASS (22/22 checks)`.
- Writes `build/render_plan.json` (full per-shot plan: frame ranges, plate SHA-256, camera keys, transition, effects, overlays, captions) and `build/render_plan_report.json` (checks + summary). No frame is composited or encoded by `--plan`/`--check`.

If you only want the report after editing the manifest:

```bash
python render_episode.py --plan --quiet
```

## 4. Step 3 — draft render (960×540)

```bash
python render_episode.py --preset draft
```

- Renders all 13,441 frames itself (Pillow camera transforms on the plates + numpy compositing of overlays/captions/transitions), pipes raw RGB24 frames to ffmpeg, which encodes H.264 `yuv420p` and muxes `audio/master.wav` as AAC 48 kHz stereo.
- Output: `output/draft/abundance_future_ep04_draft.mp4` (the `output/` folder is created automatically).
- Shows progress every 300 frames (`[render] 300/13441 frames ...`). Runtime is CPU-bound; expect roughly tens of minutes on a 2-vCPU Colab runtime (13,441 frames × transform + composite). Use a CPU runtime with high-RAM if available; ~1–2 GB RAM is enough.

Verify the draft:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,duration \
  -of default=nw=1 output/draft/abundance_future_ep04_draft.mp4
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,bit_rate,duration \
  -of default=nw=1 output/draft/abundance_future_ep04_draft.mp4
ffprobe -v error -show_entries format=duration,size,bit_rate -of default=nw=1 output/draft/abundance_future_ep04_draft.mp4
ffmpeg -hide_banner -nostats -i output/draft/abundance_future_ep04_draft.mp4 -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | tail -12
```

Expected: video `h264`, 960×540, `yuv420p`, `30/1`, 13,441 frames, duration 448.03 s; audio `aac`, 48000 Hz, 2 channels; container duration ≈ 448.03–448.1 s. AAC encoding can change loudness by a few tenths of a dB; the master itself is verified to −14 LUFS ±1 / ≤ −1 dBTP (AAC true peak can overshoot the PCM master slightly — that is normal and the master is the measured deliverable).

## 5. Step 4 — final render (1920×1080), only after the owner approves the draft

```bash
python render_episode.py --preset final
```

- Output: `output/final/abundance_future_ep04_final.mp4` (H.264 High, `yuv420p`, CRF 17, `medium`, BT.709, 30 fps, AAC 256 kbps stereo 48 kHz, `+faststart`).
- Same 13,441 frames and the same `audio/master.wav`; only the output scale, transform resampling (bicubic instead of bilinear), CRF and audio bitrate change (see `PRESETS` in `ep04lib/render_spec.py`).

Verify the final:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,duration \
  -of default=nw=1 output/final/abundance_future_ep04_final.mp4
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate,channels,bit_rate,duration \
  -of default=nw=1 output/final/abundance_future_ep04_final.mp4
ffprobe -v error -show_entries format=duration,size,bit_rate -of default=nw=1 output/final/abundance_future_ep04_final.mp4
ffmpeg -hide_banner -nostats -i output/final/abundance_future_ep04_final.mp4 -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | tail -12
```

Expected: video `h264`, High profile, 1920×1080, `yuv420p`, `30/1`, 13,441 frames, duration 448.03 s; audio `aac`, 48000 Hz, stereo; container duration ≈ 448.03–448.1 s.

## 6. What the renderer does (for review)

- **Plates**: reads `art/plates_3d/<shot_id>.png` in exact `build/timeline.json` order; every shot starts on its integer `start_frame` and lasts exactly `frames` frames. Plates are clean (no baked text).
- **Camera**: per-shot keyframes in `ep04lib/render_spec.py: CAMERA` (eased zoom/pan/tilt, slow; S08_04 snap push then 0.8 s frozen frame; S07_03 shake; S08_05 canted 8° settling to 0° with automatic cover so no black corners; rotation makes the frame zoom in just enough to fill the corners).
- **Brand intro S02_01 (7.0 s)**: `art/brand/brand_bg.png` + `brand_logo.png` reveal (0–2.5 s, soft left→right wipe, scale 0.96→1.00), six text beats from `art/text` at the positions in `render_spec.SPRITE_USES`, one diagonal gold sheen (4.5–5.15 s) masked by the logo, gold-edge wipe into S03_01 (6.6–7.0 s).
- **Text overlays**: the 16 sprites are placed only through `render_spec.SPRITE_USES` (18 placements). Overlays are composited after the camera transform so they stay pixel-sharp, fade in/out per manifest, never enter the caption band while a caption is active, and never double up on the plate dial labels. `clock_0730` gets its ivory backing chip from `render_spec.SPRITE_USES`.
- **Captions**: 72 `art/text/cap_*.png` composited at their existing full-frame positions in the lower band, shown on frame `f` iff `line.start_s <= f/30 < line.end_s` (frame-accurate to the timeline; 6,978 caption frames total, no overlaps).
- **End card S12_01 (16.0 s)**: `end_title`, `end_question`, `end_continue` + gold rule all inside the left third (max x = 550 px at 1080p); the right 55 % of the frame (x ≥ 864 px) carries no text/captions and is darkened in the plate for the YouTube end screen. Fades in from black (0–0.35 s) and out to black (15.3–16.0 s).
- **Transitions/effects**: S02→S03 gold wipe, S06_06→S07_01 horizontal smear-dissolve (last 0.3 s), S10_05→S11_01 cross-dissolve (last 0.5 s), S11_03 fade to black (last 0.7 s); S08_04 frozen silent frame (0.8 s, matching the audio silence window), S08_05 white flash (0.20 s). All other shot changes are hard cuts.
- **Encode**: raw RGB24 → `libx264` (`+faststart`), `audio/master.wav` → AAC stereo 48 kHz, `-shortest`.

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `ffmpeg not found on PATH` | install ffmpeg (`apt-get -qq install ffmpeg` in Colab, or `winget install Gyan.FFmpeg` on Windows) and re-run |
| `audio/master.wav` missing / `fmt_master` fails | run `python ep04lib/audio_mix.py --build` (needs scipy + soundfile) or upload the WAVs |
| `--plan` prints FAIL | read `build/render_plan_report.json` → `checks` (each has `id`, `pass`, `detail`); fix the missing/changed asset and re-run |
| Render aborts immediately with `[render] plan validation FAILED` | same as above; the renderer refuses to start unless all 22 plan checks pass |
| `ModuleNotFoundError: scipy` (only needed by the audio builder) | `pip -q install "scipy>=1.11"`; rendering itself does not need scipy |
| Render is slow | it is single-process Python by design (deterministic); draft (960×540) is roughly 4× cheaper per frame than final. Do not run two renders at once |

## 8. Status (honest)

- Soundtrack (`audio_mix.py --build/--check`): built and machine-verified on the owner's PC; see `build/audio_mix_report.json` and `BUILD_REPORT.md`. **Human listening: NOT RUN.**
- Render plan (`render_episode.py --plan`): 22/22 checks PASS; see `build/render_plan_report.json`.
- Draft MP4 (960×540): **NOT RENDERED** (to be run with step 4).
- Final MP4 (1920×1080): **NOT RENDERED** (to be run with step 5 after approval).
- YouTube upload / SRT→VTT packaging: not done here; do it after the final MP4 exists.
