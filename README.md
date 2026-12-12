# Abundance Motion Studio

Runtime version 0.4.1. Proposed checkpoint: v0.5.0-foundation (unreleased).

A local-first, lightweight computational filmmaking
and motion graphics engine.
See the [foundation setup and verification report](STABILIZATION.md) for tested environments and preview instructions.
See the [creative compiler and resource benchmarks](CREATIVE.md) for the editable valley project and incremental rendering proof.
See the [character catalog, viewer and encounter proof](CHARACTERS.md) for the current character workflow.
See [Cinematic Quality Foundation](CINEMATIC.md) for camera, lighting and quality controls and the Mage and Fox stills.
See [Portable GPU Rendering](GPU_RENDERING.md) for device selection and the notebook benchmark.


## Philosophy

- Intent-first creation
- Declarative video specifications
- Reusable creative templates
- Deterministic frame rendering
- Minimal hardware requirements
- No mandatory paid AI APIs
- Cloud and local execution

## Current Features

- Animation mathematics
- 2D graphics engine
- Direct frame streaming
- FFmpeg MP4 encoding
- Six creative templates
- USS 0.1 JSON project format
- Project validation
- Contact sheet previews
- Video metadata verification
- Command line interface
- Cached scenes and transitions
- Audio timeline with offline narration and automatic music ducking
- Source-reconstructed 3D valley, river, forest, village and atmosphere
- Verified character assets, generated environment registration and bounded previews

## Requirements

- Python
- Pillow
- FFmpeg and FFprobe on PATH
- eSpeak NG on PATH for default text narration, or [optional Kokoro CPU setup](VOICE.md)
- Blender 4.0.2 with the glTF 2.0 add-on and NumPy in Blender's Python, only
  for rebuilding the 3D world. Prefer a Blender distribution with NumPy bundled.
  The documented fallback is Linux- and Blender-Python-3.12-specific; see
  [STABILIZATION.md](STABILIZATION.md).

## Installation

pip install -r requirements.txt

## Usage

List templates:

    python src/engine.py templates

Validate a project:

    python src/engine.py validate projects/creative_showcase.json

Preview a project:

    python src/engine.py preview projects/creative_showcase.json

Render a video:

    python src/engine.py render projects/creative_showcase.json

## Development Status

Developed under Abundance.


## Intelligent Caching - v0.2.0

Scene caching is enabled by default.

```bash

The standard Python install supports the 2D/audio engine. The procedural world
builder additionally requires Blender on `PATH`; its focused setup and
clean-workspace instructions are in [STABILIZATION.md](STABILIZATION.md).bash
python src/engine.py render projects/creative_showcase.json
```

Render without cache:

```bash
python src/engine.py render projects/creative_showcase.json --no-cache
```

Inspect cache:

```bash
python src/engine.py cache-info
```

Clean cache:

```bash
python src/engine.py cache-prune --cache-limit-mb 100
```

Run regression tests:

```bash
python -m unittest discover -s tests -v
```

Measured benchmark: 6.36x speedup on the
18-second Creative Showcase project.

See CHANGELOG.md for release details.

    
## Cinematic Transitions - v0.3.0

Render the cinematic showcase:

    python src/engine.py render projects/cinematic_showcase.json

Transitions are defined inside each outgoing scene.
Overlapping frames reduce the total video duration.
Scene bodies and transitions are cached independently.

## Audio & Narration Engine - v0.4.0

Render the original Orbit breathing timer promo with eSpeak NG installed.

    python src/engine.py validate projects/audio_showcase.json
    python src/engine.py render projects/audio_showcase.json

The MP4 and verification report go to `output/`. Omit the top-level
`audio` field for silent video. To add sound to a USS 0.1 project,
place this object under `audio`, alongside `project`, `brand` and `scenes`.

```json
{
  "tracks": [
    {"role": "music", "wav": "assets/music.wav", "gain": 0.45},
    {"role": "narration", "start": 0.5, "text": "नमस्ते", "language": "hindi", "speed": 145, "pitch": 48},
    {"role": "sfx", "start": 2, "tone": {"frequency": 660, "duration": 0.3, "volume": 0.2, "fade": 0.05}}
  ],
  "ducking": {"duck_gain": 0.25, "threshold": 0.015, "attack": 0.08, "release": 0.35}
}
```

- Each track uses one source. All roles accept a WAV path relative to
  the project file. Music and effects require 48 kHz, 16-bit mono PCM WAV.
  Narration also accepts other WAV formats and MP3 through FFmpeg.
- Music and effects also accept a sine tone. Defaults are 440 Hz, 1 second,
  volume 0.3 (range 0–1) and a 0.05 second fade at each end.
- Narration accepts text in `english` (default), `hindi` or `bengali`.
  Speed ranges from 80–250 words per minute (default 150) and pitch
  from 0–99 (default 50). Use a recorded WAV to bypass speech synthesis.
- Start times are seconds from the beginning of the final video, including
  scene overlaps. Start defaults to 0 and gain to 1 (range 0–2).
  The mixer pads gaps with silence, trims excess and scales peaks to fit PCM.
  Audio projects support up to 300 seconds after overlaps.
- Ducking defaults to the values above. Every 20 ms the mixer checks
  narration RMS against the threshold relative to full scale. Music fades
  toward the duck gain during speech and recovers during pauses. Attack and
  release are time constants in seconds. Set `"ducking": false` to disable.
- Cached renders rebuild the soundtrack and reuse unchanged visual segments.
  FFmpeg copies video and encodes mono AAC. FFprobe checks exact video
  duration and frame count, allowing one AAC frame of audio duration drift.

## Natural Voice and Audio Quality - v0.4.1

[Voice setup, examples, licenses and CPU measurements](VOICE.md)

The default provider remains eSpeak NG. Set `"provider": "kokoro"` on a
narration track for optional neural English or Hindi speech. Recorded
narration needs neither speech provider. Cached renders reuse generated
speech when timing, gain or voice processing changes.

The proposed foundation checkpoint has not been released or tagged. The
`projects/bodhloom_universal.json` example references `output/bodhloom-ad.mp4`
and `output/bodhloom_soundtrack.wav`; those local media files are not included,
so that example is not independently reproducible from a clean checkout.
