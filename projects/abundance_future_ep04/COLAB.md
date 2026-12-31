# Colab workflow — Episode 04

The local PC renders shot plates and previews; Google Colab assembles the final video.
Do NOT render the full episode locally; Colab is the only supported render target.

## 1. Clone / update and install

```bash
# optional: push your local branch first, then
git clone https://github.com/GauravSamrat/abundance-motion-studio.git
cd abundance-motion-studio
git log --oneline -3
```

```bash
pip -q install "Pillow>=10.0.0" "numpy>=1.26" soundfile onnxruntime "supertonic==1.3.1"
ffmpeg -version | head -1
```

Notes:
- Ep04 plates are generated locally (1920×1080/20 spp, 58 shots into `art3d/tests/full/raw/`).
- Text sprites and captions are built locally via `ep04lib/devtext.py` / `ep04lib/captions.py`.
- Audio stems (72 voice WAVs + music/ambience/SFX) are mixed in Colab to −14 LUFS / ≤ −1 dBTP.
- The repo root is `projects/abundance_future_ep04/`; `time_machine_ch1` is untouched and clean.

## 2. Build Episode 04 on Colab

```bash
cd abundance-motion-studio/projects/abundance_future_ep04
```

### 2a. Generate narration (Supertonic 3, lang `hi`)

```bash
EP04_TTS_AUTODOWNLOAD=1 python make_episode.py --stage narration
```
- Uses the voice table from `ep04lib/config.py` (narrator_vo: F5, time_traveller: M5, filby: M3, medical_man: M4, editor: M1, psychologist: M2).
- If interrupted, re-run; finished segments are cached under `audio/narration/_cache.json`.

### 2b. Build project JSON + text sprites (reuse existing)

```bash
python make_episode.py --stage project --reuse-text
```
- Re-runs `ep04lib/captions.py` and `ep04lib/devtext.py` to regenerate `build/captions.json` and `build/text_sprites.json` from the current script.
- No Chrome needed if committed `art/text/` PNGs are fresh.

### 2c. Sanity checks + contact sheet

```bash
python -m unittest discover -s tests -v
python make_ep04_contact.py --all --out previews/contact_sheet_all.jpg --cols 4 --width 480
```

### 2d. Engine validate (repo-relative paths)

```bash
cd ..    # go up one level to repo root
python src/engine.py validate projects/abundance_future_ep04/ams_project_draft.json
python src/engine.py validate projects/abundance_future_ep04/ams_project_final.json
cd projects/abundance_future_ep04
```

## 3. Draft render (960x540) — local PC only

```bash
python render_episode.py --preset draft
```
- Renders all 58 shots at 960×540 (8 spp), outputs `previews/draft/` + `previews/draft_report.json`.
- Verify: 960x540 (16:9, 1/2 scale of final), 30 fps, h264, aac 48 kHz mono.
- This is the first full-episode validation before Colab.

## 4. Colab — Final render (1920x1080) after owner approval

```bash
# In Colab, run the engine render with final profile.
# The engine reads the project JSON and muxes the full audio mix + all text overlay plates.
python render_episode.py --preset final
```
- Output: `output/final/abundance_future_ep04_final.mp4` (1920×1080, 30 fps).
- Next to it: `output/final/abundance_future_ep04_final.ffprobe.json`.
- Expected: 1920×1080, 30 fps, h264 yuv420p, aac 48 kHz mono (or stereo depending on mix), ∼477 s duration.

Verify independently in Colab:

```bash
ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,sample_rate,channels -show_entries format=duration,size,bit_rate -of json \
  output/final/abundance_future_ep04_final.mp4
```
- Check `loudness_measured` in the ffprobe JSON: target about −14 LUFS / true peak ≤ −1 dBTP.

## 5. Audio stems (done in Colab)

The episode has five stems at 48 kHz:
- `dialogue` (all 72 voice WAVs)
- `narration` (same set, grouped)
- `music` (three-note rising motif + scene-specific stems: S03 pizzicato+clarinet, S04 bassoon on "मटन", S05 low string pulse, S06 ticking woodblock/celesta, S07 pad, S08 high tone + drum, S09 bansuri, S10 warm strings, S11 bansuri answered, S12 brand tail)
- `ambience` (drawing-room fire crackle, laboratory room time stream, sphinx lawn hail→wind, silence is deliberate)
- `sfx` (per-shot cues: footsteps, door creak, brand sting, heartbeat, lever clunk/whoomp/clunk, clock strikes, whoosh, wind build, drum accelerate, lever slam + silence, thunderclap/metal crash, hail, ratchet click, warm note, soft chime, child laugh, brand tail)

Mix steps in Colab (one-pass or two-pass EBU R128 loudnorm to −14 LUFS ±1, true peak ≤ −1 dBTP):
1. Load the 72 voice WAVs + stems.
2. Apply per-scene silence rules: S01_05_L1 extra_before 0.6 s before "आठ दिन"; S04_05_L3 min_after 1.5 s no music after "गया था।"; S08_04_L1 0.8 s total silence before impact; S10_03_L1 min_after 1.2 s after Filby's plea.
3. Duck music under speech by 8–10 dB.
4. Run ffmpeg loudnorm: `loudnorm=I=-14:TP=-1:LRA=11:print_format=json` (measure), then second pass.
5. Encode final MP4 with `-c:v copy -c:a aac -b:a 128k -ar 48000 -ac 1 -movflags +faststart`.

## 6. If Supertonic is not available on Colab

Upload the local `audio/narration/` folder (72 WAVs + `_cache.json`) to `projects/abundance_future_ep04/audio/narration/`, then run only:

```bash
python make_episode.py --stage project --reuse-text
python render_episode.py --preset draft
```

## 7. Package + upload kit

After final render and audio mix pass:

```bash
# Create ZIP with integrity checks
python - <<'PY'
import json, zipfile, hashlib, pathlib
PROJECT = pathlib.Path("projects/abundance_future_ep04")
ZIP = PROJECT / "abundance_future_ep04_upload.zip"

files = [
    "art/plates_3d/",           # graded 1920x1080 plates
    "art/text/",                # text sprites PNGs
    "audio/stems/",             # final mixed stems (if separate)
    "build/",                   # timeline, shots, scenes, captions, text_sprites, audio_report
    "previews/draft/",          # 960x540 draft video
    "output/final/",            # 1920x1080 final MP4 + ffprobe.json
    "BUILD_REPORT.md",
    "EP04_PRODUCTION_SPEC.json",
    "EP04_VISUAL_DIRECTION.md",
    "EP04_AUDIO_DIRECTION.md",
    "EP04_DIRECTOR_PLAN.md",
    "EP04_SCREENPLAY.md",
    "EP04_CREATIVE_BRIEF.md",
    "EP04_ASSET_PLAN.md",
]

with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in files:
        d = PROJECT / rel
        if d.is_file():
            z.write(d, arcname=rel)
        elif d.is_dir():
            for f in d.rglob("*"):
                if f.is_file():
                    z.write(f, arcname=f"art3d/tests/full/{f.relative_to(PJECT).as_posix()}")
# compute SHA-256
sha = hashlib.sha256(ZIP.read_bytes()).hexdigest()
print("ZIP:", ZIP, "bytes:", ZIP.stat().st_size, "sha256:", sha)
PY
```
- The ZIP must pass a CRC check; the SHA-256 hash is recorded in `BUILD_REPORT.md`.
- Colab-only: verify the ZIP downloads and extracts cleanly before the final YouTube upload.

## 8. YouTube upload (after Colab video + kit ready)

- Video: 1920×1080, ≤ 60 s (or full episode ∼477 s if allowed), h264, AAC.
- Title/tags as per `EP04_CREATIVE_BRIEF.md` / `EP04_SCREENPLAY.md`.
- Caption file: SRT → VTT conversion from `build/captions.json`.
- First comment / pinned comment per the episode's social script.
- Add to playlist `Abundance Future` (per existing channel plan).

---
Package built 2026-12-31. Stop here and await explicit approval before any Colab video render.