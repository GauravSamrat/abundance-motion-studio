# Abundance Motion Studio — Production Resources & Reference

Future references for the "Chip se Atom tak" project and subsequent episodes.

## 1. Asset Library (Commercial-Safe)

| Category | Source | License | Usage |
| :--- | :--- | :--- | :--- |
| **SFX** | Kenney (Sci-Fi/Impact/Interface) | CC0 | UI ticks, digital confirmations, cinematic impacts |
| **SFX** | Freesound (Electricity/Ambience) | CC0 / CC-BY | Electrical hum, crackle, background noise |
| **Music** | FMA / OpenGameArt / Pixabay | CC0 / CC-BY | Cinematic ambient, low-perc electronic pads |
| **Fonts** | Google Fonts (Rajdhani, Orbitron) | OFL 1.1 | Titles, labels, and UI text |
| **3D/Textures** | Poly Haven / ambientCG | CC0 | Studio HDRIs, metal/plastic PBR textures |

> **Note:** Always verify individual licenses on Freesound/OpenGameArt before downloading. Keep a copy of the license file with every asset.

## 2. Technical Specifications

| Parameter | Specification |
| :--- | :--- |
| **Resolution** | 1920 × 1080 (16:9) |
| **Frame Rate** | 30 FPS |
| **Color Space** | Rec.709 (BT.709) |
| **Loudness (Audio)** | -14 LUFS Integrated |
| **True Peak** | -1.5 dBTP |

## 3. AMS Cinematic Modules (Core Architecture)

- **`cinematic/camera.py`**: Deterministic `CinematicCamera` (zoom, pan, orbital offset).
- **`cinematic/easing.py`**: `ease_in_out_cubic`, `smoothstep` (prevents jitter).
- **`cinematic/compositor.py`**: Parallax layers, vignette, grain, and Gaussian bloom.
- **`cinematic/particles.py`**: Seeded NumPy particle generation.

## 4. Production Checklist (Definition of Done)

- [ ] **Technical:** 1080p30, accurate frame count, no dropped indices.
- [ ] **Motion:** Smooth easing (no micro-jitter), camera motion deterministic.
- [ ] **Audio:** Narration clear, music ducked, final loudness -14 LUFS.
- [ ] **Visuals:** Palette consistency, glow/bloom not clipped, text within safe margins.
- [ ] **Asset Management:** All licenses and source URLs documented in manifest.

## 5. Export Strategy
- **Video:** `libx264`, `-preset slow`, `-crf 18`, `-pix_fmt yuv420p`, `-movflags +faststart`.
- **Audio:** AAC 320k / 48kHz, two-pass `loudnorm` for YouTube delivery.
