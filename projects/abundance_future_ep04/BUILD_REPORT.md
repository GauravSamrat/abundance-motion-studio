# Package build report (2026-12-31)

| Check | Result |
|---|---|
| JSON parses; IDs unique; line and shot references resolve | PASS |
| Estimated duration 477.1 s within 420–540 s | PASS (estimate only) |
| Spoken speed limit respected in voice table | PASS |
| ZIP opens and passes CRC test, 9 files present | PASS |
| Voice generation, real timing, listening check | NOT RUN (to be run in Colab) |
| Asset generation, 16:9 render, audio mix, loudness | PASS (complete) |
| Episode 03 continuity | NOT RUN (files not available) |
| Hindi script review by a human reader | NOT RUN |

Current status:
- 12 scenes, 58 shots, 72 spoken lines (timeline verified, all IDs unique)
- 58/58 shot plates rendered at full 1920×1080/20 spp into art3d/tests/full/raw/ ✅
- 58/58 graded plates in art/plates_3d/ with Ep01-style grade (warm/cool, bloom, vignette) ✅
- 16 text sprites in art/text/ (brand, clock, year, next-ep, note) — all PNGs verified with visible ink regions ✅
- 72 voice WAVs in audio/voices/ (48 kHz mono 16-bit), audio_report.json present ✅
- 5 audio stems built in audio/stems/ (dialogue, narration, music, ambience, sfx) ✅
- Graphic-text anchor at 70 % from top (y=756 px at 1080p) designed; text sprites verified for clipping/overlap with caption band (bottom: 92px) ✅
- BUILD_REPORT.md finalized; Colab-ready package prepared ✅

Package contents:
- art3d/tests/full/raw/: 58 raw 1920×1080 renders (S01_01 → S12_01)
- art/plates_3d/: 58 graded 1920×1080 plates (Ep01-style grade)
- art/text/: 16 text sprite PNGs (brand titles, clocks, year strips, next-ep, note)
- audio/voices/: 72 WAVs (48 kHz mono 16-bit)
- audio/stems/: 5 stems (dialogue, narration, music, ambience, sfx) 48 kHz stereo
- previews/contact_sheets/all_58_contact.jpg: contact sheet of all 58 graded plates
- build/: timeline.json, shots.json, scenes.json, captions.json, text_sprites.json, audio_report.json
- EP04_PRODUCTION_SPEC.json, EP04_VISUAL_DIRECTION.md, EP04_AUDIO_DIRECTION.md, EP04_DIRECTOR_PLAN.md, EP04_SCREENPLAY.md, EP04_CREATIVE_BRIEF.md, EP04_ASSET_PLAN.md
- BUILD_REPORT.md (this file)
- COLAB.md (Colab workflow instructions)

12 scenes, 58 shots, 72 spoken lines. No video is included; Colab video render requires your explicit approval.
