# Episode 04 build report — आठ दिन

Status on 2026-12-31 (owner's Windows PC, Python 3.11, ffmpeg/ffprobe 9.0.2). Everything below was run locally; **no video frame was rendered or encoded** and **no Colab session was started**. Numbers come from `build/audio_mix_report.json`, `build/render_plan_report.json` and `build/audio_report.json`.

| Check | Result |
|---|---|
| Timeline: 12 scenes, 58 shots, 72 lines, 448.033333 s = 13,441 frames @ 30 fps, contiguous | PASS (`render_episode.py --plan`) |
| 58 graded plates in `art/plates_3d/` (1920×1080 RGB, clean, no baked text), in timeline order | PASS |
| 58 original plates in `art/plates/` preserved, unmodified | PASS |
| 72 caption PNGs in `art/text/cap_*.png`, RGBA 1920×1080, lower band y 887–988, on the 30 fps grid, 6,978 caption frames, no overlaps | PASS |
| 16 logical text sprites, 18 explicit placements (6 brand-intro beats + 12 overlays), no unintended double text | PASS |
| Brand intro S02_01 (7.0 s): assets, 6 beats, gold sheen, gold wipe into S03_01 | PASS (plan) |
| Camera: explicit keys for 58/58 shots; slow moves, one deliberate S08_04 snap push; S07_03 shake; S08_05 8° cant with automatic cover | PASS (plan) |
| 57 shot boundaries: 46 hard cuts + 11 scene/special boundaries; 4 executable non-cut transitions (gold wipe, smear-dissolve, cross-dissolve, fade-to-black) | PASS (plan) |
| 7 in-shot effects executable; frozen 0.8 s frame matches audio total-silence window [309.7333, 310.5333) | PASS (plan) |
| End card S12_01: overlays within x ≤ 550; right 55 % (x ≥ 864) overlay coverage 0, no captions, plate darkened (right mean luma 29.5 vs left 11.2) | PASS (plan) |
| Render plan overall | **PASS 22/22** (`python render_episode.py --plan`; writes `build/render_plan.json`, `build/render_plan_report.json`) |
| 72 original voice WAVs (`audio/voices/`, 48 kHz mono PCM16) untouched | PASS |
| Soundtrack build: 5 stems + master, 48 kHz stereo PCM16, 21,505,600 frames each, 0 clipped samples | PASS |
| Voice placement: all 72 voices at exact `start_s` (cross-correlation peak at lag 0 samples within ±50 ms; worst waveform corr 0.9910, worst 10 ms envelope corr 0.9859; other stem < 0.2) | PASS (72/72) |
| Master loudness −14.04 LUFS (target −14 ±1); true peak −1.16 dBTP (limit ≤ −1.0); ffmpeg ebur128 I = −14.0 LUFS, TP = −1.2 dBFS | PASS |
| Ducking: 9.5 dB music duck; per-line speech RMS minus music RMS median +10.16 dB, minimum +4.59 dB | PASS |
| 19/19 planned SFX cues have energy inside their shot windows | PASS |
| Four silence rules are exact digital zero in the required stems (S01 pre-line, S04 1.5 s no music, S08 0.8 s total silence, S10 1.2 s after plea) | PASS |
| S02 brand intro: ambience peak −240 dBFS, SFX RMS −48.73 dBFS (music carries the brand sting) | PASS |
| S09 first 20 s music exactly zero (no score under hail); S04 bassoon accent on "मटन" (music RMS −25.43 dBFS in the 2 s window) | PASS |
| S12 tail: music still ringing in the last 1.0 s (RMS −37.13 dBFS) | PASS |
| Stems sum to master: max |sum − master| = 0.0000916 (3 LSB of PCM16) | PASS |
| Soundtrack overall (`python ep04lib/audio_mix.py --check`, independent of build) | **PASS 27/27** |
| Existing voice-generation report `build/audio_report.json` (72 lines, all_tail_pass) | present (generated earlier; not re-run here) |
| Draft MP4 960×540 (`output/draft/abundance_future_ep04_draft.mp4`) | **NOT RUN** — owner runs `python render_episode.py --preset draft` |
| Final MP4 1920×1080 (`output/final/abundance_future_ep04_final.mp4`) | **NOT RUN** — owner runs `python render_episode.py --preset final` after approving the draft |
| Human listening of the mix (balance by ear, musicality, pronunciation) | **NOT RUN / NOT CLAIMED** |
| Human Hindi script review, Ep03 continuity | NOT RUN (not part of this task) |

## What was built

- **Audio pipeline** (inside `ep04lib/`):
  - `audio_synth.py` — deterministic synthesis toolkit (instruments, noise beds, SFX blocks, stereo reverb).
  - `audio_score.py` — 12-scene original cinematic score built on the rising F4–A4–C5 motif (brand sting, S10 resolution, S12 unresolved tail), location ambience beds, and the 19-cue SFX plan; selectively layers three inspected free assets (`riser.wav`, `whoosh.wav` for S06_06; `impact.wav` under S08_05) and rejects the other four.
  - `audio_mix.py` — places each original voice at its exact `start_s` into `dialogue.wav` (64 lines) or `narration.wav` (8 lines), applies 9.5 dB sidechain music duck and 3 dB ambience duck, enforces the four silence windows, masters with a look-ahead limiter using one common gain curve for all stems, writes PCM16, and independently validates everything with `--check`. Human listening is always reported NOT RUN.
  - `audio_measure.py` — BS.1770-4 loudness, 4× true peak, ffmpeg `ebur128` / ffprobe helpers (extended with fast stem-only stats).
- **Render pipeline**:
  - `ep04lib/render_spec.py` — declarative manifest: camera keys for 58 shots, brand intro beats/placements, 18 sprite placements, transitions, in-shot effects, end-card decor, overlay panels, draft/final presets.
  - `render_episode.py` — Pillow/numpy frame compositor piped as raw RGB24 to ffmpeg; `--plan`/`--check` validates every input and writes the full per-shot plan without rendering any frame; `--preset draft|final` refuses to start unless all 22 checks pass; muxes `audio/master.wav` as AAC stereo 48 kHz. `src/engine.py` is not used.

## Outputs

| File | Status |
|---|---|
| `audio/stems/dialogue.wav`, `narration.wav`, `music.wav`, `ambience.wav`, `sfx.wav` | written (48 kHz stereo PCM16, 448.033333 s each) |
| `audio/master.wav` | written (48 kHz stereo PCM16, 448.033333 s; SHA-256 `1c87536c…dfde9`) |
| `build/audio_mix_report.json` | written (27/27 checks PASS) |
| `build/audio_mix_plan.json` | written (build-time notes: free-asset inspection, voice table, pre/post stats, SFX plan) |
| `build/render_plan.json`, `build/render_plan_report.json` | written (22/22 checks PASS, `video_rendered: false`) |
| `output/draft/abundance_future_ep04_draft.mp4` | NOT CREATED |
| `output/final/abundance_future_ep04_final.mp4` | NOT CREATED |

## Commands (from `projects/abundance_future_ep04/`)

```bash
pip -q install "numpy>=1.26" "scipy>=1.11" "soundfile>=0.12" "Pillow>=10.0.0"
python ep04lib/audio_mix.py --build      # synthesise, mix, master, write 6 WAVs, run 27 checks
python ep04lib/audio_mix.py --check      # independent validation of WAVs on disk
python render_episode.py --plan          # validate all render inputs (no frames encoded)
python render_episode.py --preset draft  # 960x540 draft MP4
python render_episode.py --preset final  # 1920x1080 final MP4
```

`ffmpeg` and `ffprobe` must be on PATH. On PowerShell set `$env:PYTHONIOENCODING="utf-8"` so the Hindi check details print cleanly. See `COLAB.md` for the full Colab/transfer workflow, `audio_plan.md` for the as-built mix, and `asset_manifest.json` for the asset inventory.

## Honest caveats

- Video rendering was deliberately **not** run, so the renderer's frame compositing path has been validated by plan/asset checks only — not by encoding a frame. The first draft render is the first end-to-end exercise of the compositor.
- Human listening was not done. The machine checks cover timing, format, loudness, peak, clipping, ducking balance, silence windows, cue presence and stem summation; they cannot judge musical taste or pronunciation.
- The master is limited to reach −14 LUFS with −1 dBTP: the limiter reduces peaks by at most 4.47 dB and is active on 6.7 % of samples. This is intentional for a −14 LUFS dialogue-led mix and is transparently recorded in the report.
