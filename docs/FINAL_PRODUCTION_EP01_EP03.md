# Final production status — Episodes 01–03

Audit date: 2026-12-31. Video specification for all three episodes is the native
vertical production spec: **1080x1920 (9:16), 30 fps, H.264 High / yuv420p,
AAC 48 kHz, about -14 LUFS, true peak <= -1 dBTP**. Audio is mono because the
AMS muxer outputs mono. Draft renders are 540x960.

No final MP4 is committed to git (`*.mp4` and `output/` are ignored). Values
below are from the local audit; no full render was run during this audit.

| Episode | Project | Final status | Final output |
|---|---|---|---|
| EP01 | `projects/magic_of_words_ep01_dialogue` | **BLOCKED** — generated assets, 23 narration WAVs and stems are not built yet | `projects/magic_of_words_ep01_dialogue/output/final/mow_ep01_dialogue_v3.mp4` |
| EP02 | `projects/abundance_future_ep02` | **READY** — measured 107.23 s project; final render pending draft approval | `projects/abundance_future_ep02/output/final/abundance_future_ep02_final.mp4` |
| EP03 | `projects/abundance_future_ep03` | **BLOCKED** — 35 narration WAVs missing; timing is ESTIMATED (112.63 s) | `projects/abundance_future_ep03/output/final/abundance_future_ep03_final.mp4` |

## EP01

Missing locally: 23 narration WAVs, `audio/music.wav`, `audio/fire.wav`,
`audio/sfx.wav`, text sprites/backgrounds under `assets/`, and therefore the
built `ams_project.json` / `timeline.json` (the committed project currently
references those missing files). Build needs Supertonic 3, Chromium and ffmpeg.

See `projects/magic_of_words_ep01_dialogue/COLAB.md`. Short form from a fresh
Colab runtime after installing dependencies (`Pillow==13.0.0`, `numpy`,
`soundfile`, `onnxruntime`, `huggingface-hub`, `supertonic==1.3.1`, `ffmpeg`,
`libfribidi0`, `chromium`):

```bash
cd projects/magic_of_words_ep01_dialogue
MOW_TTS_AUTODOWNLOAD=1 python build_dialogue.py
cd ../..
python src/engine.py validate projects/magic_of_words_ep01_dialogue/ams_project.json
cd projects/magic_of_words_ep01_dialogue
python render_episode.py --preset draft     # review first
python render_episode.py --preset final     # after approval
```

## EP02

Already complete: 35 scenes, measured timing (107.233 s), 33 narration WAVs,
music/ambience/sfx stems and all referenced images. The full draft MP4 exists
only at `C:\Users\gaura\Downloads\abundance_future_ep02_draft.mp4` (540x960,
30 fps, H.264/yuv420p, AAC 48 kHz mono, 107.20 s); it is not in the repo.
No final MP4 exists yet. Existing `COLAB.md` workflow is valid.

```bash
cd projects/abundance_future_ep02
python -m unittest discover -s tests -v
python render_episode.py --preset draft     # if re-verifying the full draft
python render_episode.py --preset final     # after draft approval
```

## EP03

Already complete: 40 shots, 35 Hindi lines, art and text sprites, project JSONs
and synthesized stems. Missing: `audio/narration/<id>.wav` for all 35 spoken
shots, plus `audio/narration/_cache.json`. Until they exist, the project stage
writes ESTIMATED timing and `render_episode.py` refuses to render.

See `projects/abundance_future_ep03/COLAB.md`. Short form from a fresh Colab
runtime after installing the same dependencies (`chromium` is not needed):

```bash
cd projects/abundance_future_ep03
EP03_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration
python make_episode.py --stage project
python -m unittest discover -s tests -v
python validate.py
python render_episode.py --preset draft     # then listen + tick narration_inspection.md
python render_episode.py --preset final     # only after draft approval
python validate.py
```

Expected after narration + project: `timing_source: measured`, 35 WAVs, and
`validate.py` PASS except render rows (and the by-ear row) until renders exist.

## Waiting on manual / Colab action

1. EP01: Colab build with Supertonic download + Chromium, then draft review and final render.
2. EP02: run draft if needed, approve, then final render (no build step required).
3. EP03: Colab narration generation, measured rebuild, draft render, listening review, final render.
