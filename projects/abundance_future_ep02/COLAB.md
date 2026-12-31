# Colab workflow — Episode 02

The local PC never runs a full render. The full 540x960 draft was already
rendered and approved by the owner (local copy:
`C:\Users\gaura\Downloads\abundance_future_ep02_draft.mp4`), so the approved
fast path is **section 1b -> section 4 (final only)**. Do not re-render the
draft. Sections 2 and 3 are kept for reruns from a fresh runtime.

## 1. Clone / update and install

```bash
# optional: push your local branch first, then
git clone https://github.com/GauravSamrat/abundance-motion-studio.git
cd abundance-motion-studio
git log --oneline -3
git ls-files projects/magic_of_words_ep01_dialogue/art/gen/d08_doctor.png   # must print the path

pip -q install "Pillow==13.0.0" "numpy>=1.26" soundfile onnxruntime huggingface-hub "supertonic==1.3.1"
ffmpeg -version | head -1
```

Notes:
- Reused Episode 01 plates, the intro cards and the font are tracked by git, so
  the clone contains them.
- Generated audio (`*.wav`) and videos (`output/`) are gitignored. Narration is
  regenerated below with the same cached settings (voice F5, `lang=hi`,
  `total_steps=8`, speed 1.10).
- Committed `art/ep02`, `assets/shots` and `assets/text` mean Chrome/Chromium
  is **not** needed on Colab for a normal build. Install `chromium` only if you
  run `make_episode.py --stage text` to regenerate text sprites.

## 1b. Approved-draft fast path: put the audio in Colab, then final only

The 36 WAVs (33 narration + `music.wav`, `ambience.wav`, `sfx.wav`) and
`audio/narration/_cache.json` are gitignored — a fresh clone does **not** have
them. Use the same audio that the approved draft was rendered from.

On the local PC (PowerShell, repo root):

```powershell
Compress-Archive -Path "projects\abundance_future_ep02\audio" -DestinationPath "$env:USERPROFILE\Downloads\ep02_audio.zip" -Force
```

In Colab (after section 1 clone/install): upload `ep02_audio.zip` to `/content/`,
then

```bash
cd /content
unzip -q -o ep02_audio.zip -d abundance-motion-studio/projects/abundance_future_ep02
cd abundance-motion-studio/projects/abundance_future_ep02
ls audio/*.wav | wc -l                 # 3 stems
ls audio/narration/*.wav | wc -l       # 33 narration WAVs
python - <<'PY'
import json, pathlib
d = json.loads(pathlib.Path("ams_project_final.json").read_text(encoding="utf-8"))
miss = [t["wav"] for t in d["audio"]["tracks"] if not pathlib.Path(t["wav"]).is_file()]
print("tracks", len(d["audio"]["tracks"]), "missing", miss)
PY
```

Expected: `tracks 36 missing []`. Then run the final render in section 4.
Do not run `render_episode.py --preset draft` again.

Alternative if the zip cannot be uploaded: regenerate on Colab with section 2
(narration + project stages rebuild the audio), then section 4.

## 2. Build Episode 02 on Colab

```bash
cd abundance-motion-studio/projects/abundance_future_ep02

# Supertonic 3 model: allow auto-download on a fresh machine
EP02_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration

# plates + music/ambience/sfx stems + project JSONs (reuses committed text sprites)
python make_episode.py --stage project --reuse-text

# optional sanity: tests + contact sheet
python -m unittest discover -s tests -v
python make_contact_sheet.py

# engine validate MUST run from the repo root (photo paths are repo-relative)
cd ../..
python src/engine.py validate projects/abundance_future_ep02/ams_project_draft.json
python src/engine.py validate projects/abundance_future_ep02/ams_project_final.json
cd projects/abundance_future_ep02
```

`render_episode.py` runs the engine from the repo root itself, so it can be
called from this project folder.

If narration generation is interrupted, just run the narration stage again;
finished segments are loaded from `audio/narration/_cache.json`.

## 3. Draft render (540x960)

```bash
cd abundance-motion-studio/projects/abundance_future_ep02
python render_episode.py --preset draft
```

This calls the existing engine (`src/engine.py render ... --profile draft`),
then applies the two-pass loudnorm pass and prints an ffprobe summary.
This full draft render (all 35 shots) is the first full-episode validation.
The S1-only smoke render (`python render_episode.py --smoke-s1`, 540x960,
~16 s) only exercises shots S1_01–S1_05 and must not be treated as
full-episode validation.

Output: `projects/abundance_future_ep02/output/draft/abundance_future_ep02_draft.mp4`
(next to it: `abundance_future_ep02_draft.ffprobe.json`).

Verify independently:

```bash
ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,sample_rate,channels -show_entries format=duration,size,bit_rate -of json \
  output/draft/abundance_future_ep02_draft.mp4
```

Expected: 540x960, 30 fps, h264 High yuv420p, aac 48000 Hz mono, about
107.2 s. Report to the owner: path, size, duration, resolution, FPS, codecs,
and the measured loudness (`loudness_measured` in the ffprobe JSON, target
about -14 LUFS / true peak <= -1 dBFS).

## 4. Final render (1080x1920) — only after owner approval

```bash
cd abundance-motion-studio/projects/abundance_future_ep02
python render_episode.py --preset final
```

Output: `output/final/abundance_future_ep02_final.mp4` +
`abundance_future_ep02_final.ffprobe.json`. Expected 1080x1920, 30 fps,
h264 yuv420p, aac 48 kHz mono.

The project JSONs use the same design coordinates for draft and final; the
engine scales the whole 1080x1920 design by output width, so the draft is a
true preview of the final framing.

## 5. If Supertonic is not available on Colab

Upload the local `audio/narration/` folder (33 WAVs + `_cache.json`) to
`projects/abundance_future_ep02/audio/narration/`, then run only:

```bash
python make_episode.py --stage project --reuse-text
python render_episode.py --preset draft
```

## Troubleshooting

- `AssetError: ... missing` — a required plate is not in the clone. Check
  `git ls-files <path>`; Episode 01 assets must be committed in the repo.
- Loudness pass skipped — `ffmpeg` is missing from PATH; install it with
  `apt-get -y install ffmpeg` and rerun `render_episode.py`.
- Text looks wrong or missing — the committed `assets/text/*.png` are stale;
  regenerate with `python make_episode.py --stage text` (needs Chrome/Chromium
  and the Tiro font from Episode 01) and then `--stage project`.
