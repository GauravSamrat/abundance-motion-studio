# Abundance Future — Ep 03: "Patthar se Chip?" (Khatpat)

Vertical 9:16 explainer film (~112 s) starring **Ratta** and **Khurach** (Khatpat).
Preview workflow: **720×1280 @ 24 fps**, 12 scenes, 2691 frames = 112.125 s, hard cuts.
Master target (later): 1080×1920 @ 30 fps from the same design-space coordinates.

**Single learning outcome**
> Silica — silicon dioxide — in natural materials such as quartz is what silicon chips are made from, but it must be separated and purified in factories.

## What's in this folder

| File | What it is |
| --- | --- |
| `episode.json` | Blueprint source (12 timed segments S1–S12, Hindi dialogue with Devanagari + Roman, notes, cards). |
| `audio/voice_script.json` | Sound Studio V4 voice script (Supertonic): Ratta = M1 (Arjun) speed 1.05, Khurach = M4 speed 1.00 (placeholder own-voice stand-in, pitched up in the mix). R1 overridden to speed 1.45. |
| `audio/library/` | Generated voice clips (`manifest.json` + `audio/*.wav`, 23 lines). |
| `audio/auditions/` | 10 Hindi Supertonic auditions (M1–M5, F1–F5) that informed the cast choice. |
| `tools/make_voice_script.py` | Builds `voice_script.json` from `episode.json`. |
| `tools/retime_episode.py` | Measures the generated clips and writes `episode_timed.json` (voice-first timing: S1 3.7 s, S3 9.7 s, S5 9.2 s, S11 8.1 s, S12 10.4 s → total 112.1 s). |
| `episode_timed.json` | Timed episode consumed by the scene and audio builders. |
| `tools/make_ep03_scenes.py` | Builds `episode_project.json` (12 `ad_scene` scenes) and `assets.lock.json` (22 pinned library assets). |
| `episode_project.json` | Motion Studio render project (`720×1280@24`, `ep03_patthar_se_chip_preview.mp4`). |
| `tools/make_ep03_audio.py` | Offline NumPy audio builder: `output/audio/ep03_{dialogue,music,ambience,sfx,mix}.wav` (44.1 kHz stereo, 16-bit), `ep03_audio_report.json`, `ep03_mix_settings.json` (Movie Studio mix manifest). |
| `previews/` | QA contact sheets (`qa_sheet_1..3.png`, `qa_safearea_sheet.png`, `assets_sheet.png`) and `gallery.html`. |
| `output/` | Preview render + muxed final preview + audio stems (git-ignored build products). |

## Cast & voices

| Character | Asset | Voice (Supertonic) | Mix treatment |
| --- | --- | --- | --- |
| **Ratta** — 3 floating indigo/warm-cream slate tiers, cyan glyph displays | `chr_ratta_01` | **M1 (Arjun)**, speed 1.05 | light electronic comb (2.8 ms), short echo (56/112 ms), presence lift |
| **Khurach** — compact rust-orange body, dark mask, big front claws, curled tail | `chr_khurach_01` (rev 2, claws fixed) | **M4** placeholder, speed 1.00 | +3 semitone resample, 45 ms room echo (final own-voice recording is an optional future upgrade) |

No narrator. All speech is in-character; Roman captions are burned in.

## Segments (timed to the measured voices)

| Seg | Time (s) | Title | Voices (start in-segment) | Background |
| --- | --- | --- | --- | --- |
| S1 | 0.0–3.7 | Flying chip | R1 @0.25 | `env_khatpat_lab_01` |
| S2 | 3.7–12.7 | Mujhe sab pata hai | K1 @0.4, R2 @1.6 | `env_khatpat_lab_01` |
| S3 | 12.7–22.4 | Silicon aata kahan se? | K2 @0.5, R3 @3.0, K3 @4.8, R4 @7.2 | `env_khatpat_lab_01` |
| S4 | 22.4–31.4 | Ret, zor se dabao | R5 @1.0 | `env_ep03_terrace_sand_01` |
| S5 | 31.4–40.6 | Prediction fail | K4 @4.5, R6 @6.8 | `env_ep03_terrace_sand_01` |
| S6 | 40.6–51.6 | Quartz! (note: "Har safed patthar quartz nahi hota") | K5 @1.5, R7 @4.0, note @5.5 | `env_ep03_terrace_quartz_01` |
| S7 | 51.6–62.6 | Si aur O, kas ke jude (note: "Simplified model") | R8 @1.0, note @0.6, K6 @8.5 | `env_ep03_inside_quartz_01` |
| S8 | 62.6–73.6 | Carbon aur bahut tez garmi (note: "Factory process - simplified") | R9 @1.0, note @0.6 | `env_ep03_factory_01` |
| S9 | 73.6–82.6 | Abhi nahi! | K7 @0.5, R10 @1.6 | `env_ep03_factory_01` |
| S10 | 82.6–93.6 | Crystal, wafer, chips | R11 @1.0 | `env_ep03_cleanroom_01` |
| S11 | 93.6–101.7 | Patthar se chip | K8 @0.8, R12 @3.0 | `env_ep03_terrace_quartz_01` |
| S12 | 101.7–112.1 | Card: SILICON hi kyun? | R13 @0.5, K9 @2.6, R14 @4.4, card @7.0 (3.0 s) | `env_ep03_terrace_quartz_01` |

Accuracy guardrails carried by the script: silicon is obtained industrially from quartz/quartzite (not "any white stone"); the furnace step (carbon + very high heat) yields non-chip-grade silicon that is refined further; the chip package is not one silicon lump — a tiny die sits inside; the quartz lattice is a simplified model and the factory process is simplified.

## Layout rules (kept by builder + tests)

- Design space 1080×1920; faces, captions, notes and the end card stay clear of the **right 150 px** and the **bottom 380 px**.
- Roman dialogue captions: centred at x = 465, y 1330–1470, compact plate (260–900 px wide; full 900 px when wrapped).
- Blueprint "note" captions sit in the top band under the single-line kicker `ABUNDANCE FUTURE · EP 03` (plate y 150, text y 176).
- End card plate 880×300 at (25, 884): `SILICON hi kyun?` + `Agla sawaal: COPPER se kya banega?`.

## Audio design (all original, generated offline with NumPy)

- **dialogue** — 23 lines placed at each line's measured `at`, RMS-normalised (~0.105), per-character FX, soft-limited.
- **music** — original synth score per scene, e.g. hook riser at S1, game-show bed in S2 that cuts out 1 s before R4, playful tail in S5 that drops to near-silence, quartz drone in S7, factory groove in S8–S9, cleanroom air in S10, warm reprise in S11–S12 that cuts at the end card.
- **ambience** — lab hum, terrace breeze + crickets, quartz shimmer, factory room, cleanroom air.
- **sfx** — 43 synthesised cues (chip pop, whoosh, frame shake, claw click, sand squeeze and burst, scanner sweep, lattice plucks, furnace roar, rail slide, wafer chime, copper glint ...).
- **mix** — static gains, dialogue-driven ducking (music 0.60, ambience 0.35, sfx 0.18; threshold −38.4 dBFS; attack 0.04 s; release 0.38 s; 20 ms hops, 3-frame hold), 20 ms fade-in / 60 ms fade-out, master shelf +1.8 dB, soft ceiling −1.0 dBFS (tanh).
- **measured master (`ep03_mix.wav`, ffmpeg ebur128)**: −16.6 LUFS integrated, LRA 9.0 LU, true peak −1.9 dBFS. Stems (pre-duck RMS / peak dBFS): dialogue −22.07 / −2.27, music −25.68 / −8.12, ambience −33.98 / −21.73, sfx −29.90 / −0.09, mix −19.98 / −1.87.

## Rebuild from scratch

```powershell
# 0. one-time: assets (library already contains them; deterministic)
py -3.11 scripts\make_ep03_assets.py

cd projects\ep03_patthar_se_chip

# 1. voices (Sound Studio V4, local, optional — clips are already generated)
py -3.11 tools\make_voice_script.py
& "C:\abundance india\abundance_sound_studio_v4\.venv\Scripts\python.exe" -m app.cli voice-generate `
    --script audio\voice_script.json --library audio\library

# 2. measure clips and re-time
py -3.11 tools\retime_episode.py

# 3. scenes + asset lock
py -3.11 tools\make_ep03_scenes.py

# 4. audio stems + Movie Studio mix manifest
py -3.11 tools\make_ep03_audio.py

# 5. silent picture (≈13 min on an i5-6300U)
cd ..\..\..
py -3.11 src\engine.py render projects\ep03_patthar_se_chip\episode_project.json `
    --output projects\ep03_patthar_se_chip\output --no-cache

# 6. Movie Studio M6: stem mix + ffmpeg mux + ffprobe verification
cd "C:\abundance india\abundance-movie-studio"
py -3.11 scripts\ep03_assemble.py --project "C:\abundance india\abundance-motion-studio\projects\ep03_patthar_se_chip"
```

## Tests

```powershell
py -3.11 -m unittest tests.test_ep03_project tests.test_khatpat_scenes tests.test_khatpat_characters -v
```
