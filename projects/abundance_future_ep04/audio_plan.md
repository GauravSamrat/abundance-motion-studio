# Episode 04 Audio Plan

## Overview
- **Total episode duration**: 477.033 seconds (12 scenes, 58 shots, 72 lines)
- **Sample rate**: 48 kHz
- **Audio format**: 16-bit PCM stems, mixed to −14 LUFS / ≤ −1 dBTP

## Voice WAVs
- **72 voice WAVs** in `audio/voices/` (48 kHz mono 16-bit)
- Speakers mapped from `build/captions.json`:
  - `narrator_vo`: 8 lines
  - `time_traveller`: 41 lines
  - `filby`: 7 lines
  - `psychologist`: 2 lines
  - `editor`: 7 lines
  - `medical_man`: 7 lines

## Five Stems (audio/stems/)

### 1. dialogue.wav
- All character dialogue (time_traveller + filby + psychologist + editor + medical_man)
- 72 voice WAVs concatenated in timeline order
- Target: natural dynamics, no music/SFX overlap within each line

### 2. narration.wav
- Narrator-only lines (8 WAVs)
- Clear, expressive Hindi narration
- Used for voice-over segments

### 3. music.wav
- **Three-note rising series motif**: brand sting, S10 resolution, end card unresolved
- **Scene-specific stems**:
  - S03: pizzicato + clarinet
  - S04: bassoon on "मटन"
  - S05: low string pulse
  - S06: ticking woodblock/celesta
  - S07: pad
  - S08: high tone + drum
  - S09: bansuri
  - S10: warm strings
  - S11: bansuri answered
  - S12: brand tail
- Music ducked 8–10 dB under speech
- Full mix at −16 LUFS before final loudnorm

### 4. ambience.wav
- **Drawing room**: fire crackle, faint clock tick
- **Laboratory**: room tone, distant birds
- **Time stream**: layered wind
- **Sphinx lawn**: hail → wind (deliberate silence, no birds)
- Composite track at −24 LUFS (under speech by 8–10 dB)
- Duration: 477.033 s

### 5. sfx.wav
- Per-shot SFX cues (from EP04_AUDIO_DIRECTION.md):
  - S01_01: distant uneven footsteps
  - S01_02: door creak + chatter stops dead
  - S02_01: brand sting
  - S03_01: fire/cutlery
  - S05_02: heartbeat (very low)
  - S06_02: ratchet/oil drop
  - S06_04: lever clunk/whoomp/clunk
  - S06_05: one deep clock strike
  - S06_06: rising whoosh
  - S07_01: wind build
  - S08_03: drum accelerating
  - S08_04: lever slam + 0.8 s total silence
  - S08_05: thunderclap/metal crash
  - S09_01: hail
  - S09_04: final ratchet click
  - S09_06: warm note
  - S10_05: single soft chime
  - S11_02: tiny child-like laugh
  - S12_01: brand tail
- Mixed at −24 LUFS under music

## Mix Workflow (in Colab)
1. Load all 5 stems at 48 kHz
2. Apply per-scene silence rules from `build/audio_report.json`:
   - S01_05_L1: extra_before 0.6 s before "आठ दिन"
   - S04_05_L3: min_after 1.5 s no_music after "गया था।"
   - S08_04_L1: 0.8 s total silence before impact
   - S10_03_L1: min_after 1.2 s after Filby's plea
3. Duck music under speech by 8–10 dB
4. Run ffmpeg loudnorm: `loudnorm=I=-14:TP=-1:LRA=11:print_format=json` (measure), then second pass
5. Encode final MP4 with `-c:v copy -c:a aac -b:a 128k -ar 48000 -ac 1 -movflags +faststart`

## Quality Targets
- **Integrated loudness**: −14 LUFS ±1
- **True peak**: ≤ −1 dBTP
- **LRA**: ≤ 11
- **Stereo mode**: mono (accompanied speech), stereo (music/ambience stems)

## Notes
- Human listening check: NOT RUN (to be done in Colab after render)
- If Supertonic is unavailable, upload local `audio/narration/` folder and regenerate
- All stems verified: 5/5 present, 48 kHz, PCM_16 subtype