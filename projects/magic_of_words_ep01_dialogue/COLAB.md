# Colab workflow — Episode 01 (Magic of Words, dialogue v3)

Episode 01 has no committed generated assets: the 23 narration WAVs, music/fire/sfx
stems, text sprites and `ams_project.json` are rebuilt by `build_dialogue.py`.
The build needs **Supertonic 3**, **headless Chromium** and **ffmpeg**. No paid API
or paid asset is used.

## 1. Fresh Colab runtime

```bash
git clone https://github.com/GauravSamrat/abundance-motion-studio.git
cd abundance-motion-studio
pip -q install "Pillow==13.0.0" "numpy>=1.26" soundfile onnxruntime huggingface-hub "supertonic==1.3.1"
apt-get -qq update
apt-get -qq install -y ffmpeg libfribidi0 chromium
ffmpeg -version | head -1
chromium --version
git ls-files projects/magic_of_words_ep01_dialogue/art/gen/d08_doctor.png   # must print the path
```

`chromium` is required because the Episode 01 text sprites are rendered through
headless Chromium with Tiro Devanagari Hindi. If the binary has another name,
set `MOW_CHROME=/path/to/chrome`.

## 2. Build measured project and narration

```bash
cd projects/magic_of_words_ep01_dialogue

# Downloads Supertonic 3 on a fresh runtime, then synthesizes F5/M3/M4/M5.
# Cached lines are reused on a rerun. MOW_RESYNTH=1 forces all lines.
MOW_TTS_AUTODOWNLOAD=1 python build_dialogue.py

# Build ran from the project folder; validate from the repo root.
cd ../..
python src/engine.py validate projects/magic_of_words_ep01_dialogue/ams_project.json
cd projects/magic_of_words_ep01_dialogue
```

Expected build summary: 28 shots, 23 voiced lines, about 1:35.8 total. Expected
validate: `Project valid`, `"valid": true`, 28 scenes, 2874 frames, 95.8 s.

Generated (ignored by git): `assets/` (about 79 MB), `audio/music.wav`,
`audio/fire.wav`, `audio/sfx.wav`, `audio/narration/<id>.wav` (23 WAVs) and
`audio/narration/_cache.json`. `ams_project.json`, `timeline.json` and `PLAN.md`
are tracked and rewritten by the build.

If narration or Chromium is unavailable, upload a previously built
`audio/narration/` (23 WAVs + `_cache.json`) and `assets/` folder into this folder,
then rerun `build_dialogue.py` with Chromium installed; cached narration is reused.
The generated WAVs, stems and PNG sprites are never committed to git, so a fresh
Colab runtime always runs step 2 before rendering.

## 3. Draft render (1080x1920, draft engine profile)

```bash
cd abundance-motion-studio/projects/magic_of_words_ep01_dialogue
python render_episode.py --preset draft
```

Output: `output/draft/mow_ep01_dialogue_v3.mp4` and
`output/draft/mow_ep01_dialogue_v3.ffprobe.json`. Listen to all dialogue before
approving; check that every last word is complete.

## 4. Final render (1080x1920, 30 fps, H.264/yuv420p, AAC 48 kHz)

Run only after the draft is approved:

```bash
cd abundance-motion-studio/projects/magic_of_words_ep01_dialogue
python render_episode.py --preset final
```

Output: `output/final/mow_ep01_dialogue_v3.mp4` and
`output/final/mow_ep01_dialogue_v3.ffprobe.json`. The render script runs the AMS
engine, applies two-pass EBU R128 loudness normalisation (about -14 LUFS, true
peak at or below -1 dBTP) and measures the encoded file.

Verify independently:

```bash
ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,sample_rate,channels -show_entries format=duration,size,bit_rate -of json \
  output/final/mow_ep01_dialogue_v3.mp4
```

Expected: 1080x1920, 30 fps, h264 High yuv420p, AAC 48 kHz mono (the AMS muxer
outputs mono). The exact measured loudness is in `loudness_measured` in the
report JSON.
