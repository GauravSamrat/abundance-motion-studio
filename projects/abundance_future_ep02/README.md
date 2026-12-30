# Abundance Future — Episode 02: समय: चौथा आयाम?

Episode 02 of the Hindi Time Machine series, built on the existing Abundance
Motion Studio engine. Episode 01 files are only **read** (plates, intro cards,
font, voice settings); nothing under `projects/magic_of_words_ep01_dialogue/`
is modified.

- 33 segments (S1_01 … S5_07, END_01 … END_06) from `config/scene_timeline.json`
- Intro: Episode 01 `b00` brand card + `t00` title card, reused as is
- Narration: Supertonic 3, voice `F5`, `lang="hi"`, `total_steps=8`, speed 1.10 (hard limit 1.20)
- Production: 1080x1920, 30 fps, H.264 yuv420p, AAC 48 kHz; draft 540x960
- Loudness: about -14 LUFS integrated, true peak at or below -1 dBTP
- Current build: **35 shots, 107.23 s** (package estimate was 158.0 s; the
  timeline's own rule says estimated values are planning values only and real
  duration = narration + `pause_after`. The reused Ep01 intro adds ~5.5 s vs the
  2.0 s estimate.)

## Folder layout

| Path | What |
|---|---|
| `config/scene_timeline.json` | Source timeline copied from the package (33 segments) |
| `config/asset_manifest.json` | Logical asset ID -> repo path (+ variants). Every reuse and new drawing |
| `config/production_spec.md`, `audio_plan.md`, `visual_storyboard.md`, `episode02_script.md` | Package specs |
| `ep02lib/config.py` | Paths, constants, timeline/manifest loaders and validation |
| `ep02lib/assets.py` | `AssetResolver`: logical ID -> path, fails loudly on missing asset/variant |
| `ep02lib/art_gen.py` | Procedural drawings (PIL/numpy) + Tiro labels rendered via headless Chrome |
| `ep02lib/visuals.py` | Per-shot camera, baked plates, dynamic overlays, text spec |
| `ep02lib/text.py` | Chrome-measured line wrap (<=2 lines per page), line + per-word highlight PNGs |
| `ep02lib/narration.py` | Per-segment TTS with cache (`audio/narration/<id>.wav` + `_cache.json`) |
| `ep02lib/audio_synth.py` | Original synthesised `audio/music.wav`, `ambience.wav`, `sfx.wav` |
| `art/ep02/` | New Episode 02 art (reference plates, props, fx, helpers, labels) |
| `assets/shots/`, `assets/text/` | Composed 1080x1920 plates and text sprites used by the project JSON |
| `ams_project_draft.json` / `ams_project_final.json` | Engine projects (540x960 / 1080x1920), same design coordinates |
| `ams_smoke_s1.json` | S1-only draft project for the smoke render |
| `timeline.json`, `build_report.json`, `PLAN.md` | Measured schedule, word counts, asset report |
| `previews/contact_sheet.jpg`, `previews/draft_frames/` | One draft-size still per shot (35) |
| `tests/test_ep02.py` | Required checks (unittest) |

## Episode 01 reuse (read-only)

`bg_brand.png`, `bg_title.png` (intro), `art/gen/d07_filby.png`,
`d08_doctor.png`, `n06_chairs.png`, `n01_talk.png`, `n02_eyes.png`,
`n03_face.png`, `n08_ideas.png`, `n09_finger.png`, `e02_traveller.png`,
`n07_afterdinner.png` and `fonts/TiroDevanagariHindi-Regular.ttf`.
All are tracked by git. `git ls-files` confirms they exist in a fresh clone.

## Commands (local, from repo root)

Use the project venv or any Python 3.11 with `Pillow`, `numpy`, `soundfile`,
`onnxruntime`, `supertonic`; `ffmpeg` and `ffprobe` must be on PATH. Text
rendering needs Chrome or Edge (headless).

```powershell
cd projects\abundance_future_ep02
$py = "C:\path\to\python.exe"

# 1. art (only if art/ep02 is missing or you changed art_gen.py)
& $py -X utf8 make_episode.py --stage art

# 2. narration (cached; needs the Supertonic 3 model in ~/.cache/supertonic3)
& $py -X utf8 make_episode.py --stage narration

# 3. text + plates + stems + project JSONs (reuses text sprites if present)
& $py -X utf8 make_episode.py --stage project --reuse-text

# 4. contact sheet (35 draft-size stills through the real ad_scene renderer)
& $py -X utf8 make_contact_sheet.py

# 5. tests
& $py -X utf8 -m unittest discover -s tests -v

# 6. smoke render: S1 only, 540x960 (~16 s), with loudness pass + ffprobe
& $py -X utf8 render_episode.py --smoke-s1
```

The S1 smoke render only exercises 5 of the 35 shots (S1_01–S1_05) and is not
a full-episode validation. The first full-episode validation is the 540x960
draft render on Colab.

Full draft/final renders are for Colab — see `COLAB.md`. Do **not** run a full
render on the local PC.

## Audio

- One narration WAV per narrated shot in `audio/narration/<id>.wav` (48 kHz
  mono 16-bit); `END_06` is silent and has no WAV. `pause_after` is silence in
  the mix, never part of the TTS text.
- Stems: `audio/music.wav`, `audio/ambience.wav`, `audio/sfx.wav`. The engine
  only accepts the roles `music | narration | sfx`, so ambience is mapped to
  the `sfx` role as its own track/fader. Ducking `duck_gain` 0.35 on narration.
- SFX cues: S1_05 soft clock chime, S2_07 three gentle ticks, S3_02 pencil on
  paper, S5_04 drawer creak, S5_05 low shimmer, END_04 cloth rustle + one small
  metal ring, with 0.8 s near-silence before END_05.
- After the engine mux, `render_episode.py` runs a two-pass ffmpeg `loudnorm`
  (video copied untouched, audio re-encoded AAC 48 kHz mono 128 kbit/s). The
  filter aims for -14 LUFS / TP -2 dBTP because AAC overshoots peak slightly;
  the encoded file is then measured with `ebur128` and the measured integrated
  loudness and true peak are written to `<video>.ffprobe.json`.

## Known limitations / notes

- Intro `t00` has 3 lines because the Episode 01 title card is reused as is;
  the "max two lines at a time" rule is met by all 33 new segments.
- Voice pronunciation has not been auditioned by a human ear; wording follows
  the package script exactly.
- All new art is procedural (PIL shapes/gradients + Tiro labels). The
  machine is never shown whole in any shot (wrapped box, dim concept sketch,
  partial glow through/behind the cloth).
- Estimated 158 s vs actual 107 s is explained by per-segment `pause_after`
  values and the reused intro; narration speed is the Ep01 value 1.10.
