# Final production status — Episodes 01–03

Updated: 2026-12-31. Video specification for all three episodes is the native
vertical production spec: **1080x1920 (9:16), 30 fps, H.264 High / yuv420p,
AAC 48 kHz mono, about -14 LUFS, true peak <= -1 dBTP**. Draft renders are
540x960. The owner runs every draft/final render in Google Colab; no render is
run locally.

No final MP4 is committed to git (`*.mp4` and `output/` are ignored).

| Episode | Project | Status | Final output (Colab) |
|---|---|---|---|
| EP01 | `projects/magic_of_words_ep01_dialogue` | **READY** — assets, 23 narration WAVs and stems built locally; engine validate PASS (95.8 s) | `projects/magic_of_words_ep01_dialogue/output/final/mow_ep01_dialogue_v3.mp4` |
| EP02 | `projects/abundance_future_ep02` | **READY** — draft approved; measured 107.23 s project valid; final render pending | `projects/abundance_future_ep02/output/final/abundance_future_ep02_final.mp4` |
| EP03 | `projects/abundance_future_ep03` | **BLOCKED** — 35 narration WAVs missing; timing is ESTIMATED (112.63 s) | `projects/abundance_future_ep03/output/final/abundance_future_ep03_final.mp4` |

## EP01 (READY)

Built locally by `build_dialogue.py`: 298/298 referenced images present under
`assets/` (79 MB), 23/23 narration WAVs (48 kHz mono), `audio/music.wav`,
`audio/fire.wav`, `audio/sfx.wav` (each 95.8 s). `ams_project.json`: 28 scenes,
26 tracks, timeline measured 95.8 s; `src/engine.py validate` returns
`valid: true`, 2874 frames. The regenerated `ams_project.json`, `timeline.json`,
`PLAN.md` and `audio/narration/_cache.json` are tracked and committed.

`assets/` and `audio/*.wav` are gitignored, so a fresh Colab runtime rebuilds
them with `build_dialogue.py` (Supertonic 3 downloads automatically with
`MOW_TTS_AUTODOWNLOAD=1`, Chromium renders the text sprites). Full commands:

```bash
pip -q install "Pillow==13.0.0" "numpy>=1.26" soundfile onnxruntime huggingface-hub "supertonic==1.3.1"
apt-get -qq update && apt-get -qq install -y ffmpeg libfribidi0 chromium
cd projects/magic_of_words_ep01_dialogue
MOW_TTS_AUTODOWNLOAD=1 python build_dialogue.py
cd ../.. && python src/engine.py validate projects/magic_of_words_ep01_dialogue/ams_project.json
cd projects/magic_of_words_ep01_dialogue
python render_episode.py --preset draft     # review before final
python render_episode.py --preset final     # only after draft approval
```

## EP02 (READY)

35 scenes, measured timing 107.233 s, 33 narration WAVs, music/ambience/sfx
stems and all referenced images are present locally; draft and final project
JSONs are engine-valid. The full 540x960 draft is approved (local copy
`C:\Users\gaura\Downloads\abundance_future_ep02_draft.mp4`, 107.20 s) — do not
render the draft again.

The 36 WAVs + `_cache.json` are gitignored. Upload `ep02_audio.zip` built from
the local `audio/` folder (see `projects/abundance_future_ep02/COLAB.md`
section 1b), verify `tracks 36 missing []`, then:

```bash
cd projects/abundance_future_ep02
python render_episode.py --preset final
```

Alternative without upload: `EP02_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration`
and `python make_episode.py --stage project --reuse-text`, then final.

## EP03 (BLOCKED)

40 shots, 35 Hindi lines, art and text sprites committed. Missing:
`audio/narration/<id>.wav` for all 35 spoken shots and
`audio/narration/_cache.json`. Until they exist the project stage writes
ESTIMATED timing and `render_episode.py` refuses to render.

In Colab (`projects/abundance_future_ep03/COLAB.md`):

```bash
EP03_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration   # 35 WAVs
```

Send the generated `audio/narration/` folder back to the local PC; the assistant
then runs `python make_episode.py --stage project`, tests and `validate.py` and
confirms `"timing_source": "measured"`. Draft render (540x960) in Colab, only
after measured timing:

```bash
python render_episode.py --preset draft
```

Final commands are issued only after the owner approves the reviewed draft.

## Waiting on manual / Colab action

1. EP01: Colab build + draft review + final render.
2. EP02: upload audio (or regenerate), then final render.
3. EP03: Colab narration generation, then hand the WAVs back for the local
   measured rebuild; draft review; final only after approval.
