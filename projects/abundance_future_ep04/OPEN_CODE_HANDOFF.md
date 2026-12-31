# OpenCode handoff — Episode 04

Read in order: creative brief, screenplay, director plan, visual direction, audio direction, asset plan, `EP04_PRODUCTION_SPEC.json`.

## CREATIVE DECISION (do not change without the owner)
Story, dialogue, scene and shot order, voices for established characters, look, brand intro, ending.
If a shot is technically impossible, propose the closest alternative that keeps its story beat.

## REPOSITORY INSPECTION (before writing code)
Findings from reading the code on 2026-12-31. Confirm each on the current HEAD.

| # | Finding | Where | Consequence |
|---|---|---|---|
| I1 | `ad_scene` layout is a fixed 1080×1920 canvas, scaled to fit | `src/scenes/ad_scene.py` | A 16:9 render is pillarboxed by default. By calculation (not render-tested) a full-frame photo is x=-1166.667, y=0, width=3413.333, height=1920 |
| I2 | Audio mixing rejects durations over 300 s | `src/audio.py` | The engine cannot mix this episode's audio |
| I3 | Engine audio and muxer output mono | `src/audio.py`, `src/muxer.py` | Stereo is not possible through this path |
| I4 | Frame limit 18000, max side 1920, FPS ≤ 60 | `src/validator.py` | 1920×1080×30 up to 10 min fits |
| I5 | Audio roles are only music, narration, sfx | `src/audio_timeline.py` | No dialogue or ambience role |
| I6 | Ep02 loudness pass forces mono (`-ac 1`) | `abundance_future_ep02/render_episode.py` | Do not copy unchanged |
| I7 | Character `.blend` files are not in the clone; `master_human.json` preset is missing | `time_machine_ch1/characters/` | Regenerate with `human_generator.py`; narrator needs the default preset |
| I8 | Seated close-ups showed pointed shoulder shapes in a test render | `tt_rig.py` or model | Fix or frame around before close-ups |
| I9 | Facial shape keys are proportions; no visemes or blink found | `characters/generator/shapekeys.py` | Lip movement needs new work |

Suggested approach for I2 and I3, to be judged after inspection: render silent picture with the engine (omit `audio`), then mix stems and mux in an Episode 04 helper with ffmpeg. This avoids engine changes. Ask the owner before changing `src/`.

## IMPLEMENTATION TASKS (small milestones; report briefly after each)
1. **M0 Inspect.** Confirm I1–I9 and assumptions A1–A4. Report. Stop if Episode 03 conflicts.
2. **M1 Format proof.** One 16:9 room plate, one caption, one camera move, 5 s render, stereo test mux.
3. **M2 Voices.** Generate all lines from the spec, apply the tail rules, write the audio report, compute real durations. Audition M1 and M2 voices.
4. **M3 Timeline.** Build shot, scene and engine JSON from the spec and measured WAVs.
5. **M4 Animatic.** Placeholder plates (labelled), full length, real voices. **Owner approves pacing.**
6. **M5 Assets.** Follow the asset plan. Owner reviews TT variant, machine, sphinx first.
7. **M6 Audio.** Music, ambience, SFX stems and mix.
8. **M7 Draft** 960×540. Run validation. **Owner approval required.**
9. **M8 Final** 1920×1080 only after approval. Write build report.

Work in `projects/abundance_future_ep04/`. Put reusable series assets in a new shared folder. Never modify Episodes 01–03, approved assets or unrelated user work. Provide `COLAB.md` (CPU-only, no paid services) and check that any downloaded model or font licence allows commercial use.

## Timeline requirements
Seconds in the spec, frames in engine files at 30 FPS. Start times in the spec are estimates and must be recomputed. Unique IDs: keep the spec's scene, shot and line IDs.
If real total is under 420 s, first use the written pauses and reaction holds (at most +1.5 s per shot), then ask the owner. If over 540 s, ask. Do not change TTS speed beyond 1.20 or cut lines on your own.

## ACCEPTANCE CRITERIA (verify before claiming completion)
- [ ] Duration 420–540 s; 1920×1080; 30 FPS; H.264 yuv420p; 48 kHz stereo (ffprobe).
- [ ] Loudness −14 ±1 LUFS, true peak ≤ −1 dBTP (measured).
- [ ] All 58 shots and 72 lines present; no missing assets or broken references.
- [ ] Every line passes the tail check and a human listen.
- [ ] No pillarboxing, stretched plates or empty frame edges.
- [ ] TT's damage is consistent as described; seats and screen direction hold.
- [ ] Devanagari shaped correctly; captions clear of faces and end-screen area.
- [ ] Brand intro 5–8 s after the cold open; end card keeps the right side clear.
- [ ] Flicker below 3 per second.
- [ ] Build report marks each check PASS, FAIL or NOT RUN.
