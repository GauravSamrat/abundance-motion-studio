# Colab workflow — Episode 03 (Vah Machine Gayi Kahan?)

No GPU is required. The local PC does not run the full render. Commit
`projects/abundance_future_ep03/` is complete except for the 35 narration WAVs,
which are generated here with Supertonic 3. Do not commit WAVs or `output/`.

## 1. Fresh Colab runtime

```bash
git clone https://github.com/GauravSamrat/abundance-motion-studio.git
cd abundance-motion-studio
git log --oneline -3
pip -q install "Pillow==13.0.0" "numpy>=1.26" soundfile onnxruntime huggingface-hub "supertonic==1.3.1"
apt-get -qq install -y ffmpeg libfribidi0
ffmpeg -version | head -1
git ls-files projects/magic_of_words_ep01_dialogue/art/gen/d08_empty.png   # must print the path
git ls-files projects/abundance_future_ep02/art/ep02/helpers/scrim_lower.png   # must print the path
```

Episode 01 plates/font and the Episode 02 lower scrim are tracked, so a fresh
clone already contains them. Chrome/Chromium is **not** needed: the Hindi text
sprites are committed and reused.

## 2. Generate the 35 narration WAVs

```bash
cd projects/abundance_future_ep03
EP03_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration
ls audio/narration/*.wav | wc -l    # must print 35
python -c "import json; c=json.load(open('audio/narration/_cache.json')); print(len(c), 'cache entries'); print([k for k,v in c.items() if v.get('suspect')])"   # 35 entries, [] = no flagged ending
```

Required outputs: `audio/narration/<shot-id>.wav` for every narrated shot and
`audio/narration/_cache.json`. Voices are F5, M3, M4 and M5; the script retries
at a slower speed and flags the line if the raw ending looks clipped. A rerun
reuses finished WAVs; delete one WAV and its `_cache.json` entry to redo that
line, or use `--force-narration`.

Then zip the folder and download it to the local PC:

```bash
cd /content/abundance-motion-studio/projects/abundance_future_ep03
zip -qr /content/ep03_narration.zip audio/narration
ls -lh /content/ep03_narration.zip
# Colab: Files panel -> content -> ep03_narration.zip -> Download
```

Do not close the Colab session yet: step 3 needs the same `audio/narration/`
folder. Separately, the downloaded zip is the hand-off to the local PC — it is
extracted into `projects/abundance_future_ep03/` (so `audio/narration/` holds the
35 WAVs + `_cache.json`) and the assistant reruns the stage project, tests and
validate locally to confirm measured timing.

If Supertonic is unavailable, upload a previously generated `audio/narration/`
folder (35 WAVs + `_cache.json`) to this path and continue with step 3.

## 3. Rebuild measured timelines and stems (Colab, same session)

```bash
python make_episode.py --stage project
python -m unittest discover -s tests -v
python validate.py
```

`timeline.json` must say `"timing_source": "measured"`, all 40 shots must be
present, and `validate.py` must show only the by-ear tick and the two render
checks as NOT RUN before rendering. The project stage rebuilds `audio/music.wav`,
`audio/ambience.wav`, `audio/sfx.wav`, both AMS project JSONs and the cue files
using the real WAV durations.

## 4. Draft render and listening review

```bash
python render_episode.py --preset draft
```

Output: `output/draft/abundance_future_ep03_draft.mp4` (540x960) and
`abundance_future_ep03_draft.ffprobe.json`. Watch the full draft and tick every
row in `narration_inspection.md`; any clipped last word must be regenerated
(steps 2–4) before approval.

## 5. Final render (1080x1920, 30 fps, H.264/yuv420p, AAC 48 kHz mono)

Only after the owner approves the draft:

```bash
python render_episode.py --preset final
python validate.py
```

Output: `output/final/abundance_future_ep03_final.mp4` and
`abundance_future_ep03_final.ffprobe.json`. The render script refuses ESTIMATED
timing, runs the engine, masters to about -14 LUFS / true peak <= -1 dBTP and
measures the encoded file. `validate.py` must then show no FAIL; the only
remaining NOT RUN row should be the by-ear inspection tick.

Verify independently:

```bash
ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,sample_rate,channels -show_entries format=duration,size,bit_rate -of json \
  output/final/abundance_future_ep03_final.mp4
```
