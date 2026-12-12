# Abundance Motion Studio

Version 0.1.0 — Foundation

A local-first, lightweight computational filmmaking
and motion graphics engine.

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

## Requirements

- Python
- Pillow
- FFmpeg and FFprobe on PATH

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

Early working prototype.

Advanced caching, audio, subtitles, multilingual
layout, transitions, security hardening and visual
editing are planned, not yet implemented.

Developed under Abundance.


## Intelligent Caching - v0.2.0

Scene caching is enabled by default.

```bash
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
