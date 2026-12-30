You are continuing "The Magic of Words", Episode 01 (Abundance Future Studio), with Sam.
Claude made the current draft. You cannot contact Claude; Sam passes files.

GOAL: make people enjoy reading. The book's actual sentences, in natural Hindi, are the hero.
Pictures, voice and sound support them. Not a summary, lesson or cartoon.

READ FIRST: PLAN.md, episode.json, build.py, then look at previews/sample_frames.png.

SETUP (Windows, i5-6300U, 8 GB RAM, no paid APIs or cloud GPU)
1. Copy this folder to <AMS>/projects/magic_of_words_ep01.
2. AMS needs requirements-kokoro.txt, Kokoro files in cache/kokoro, FFmpeg and Pillow with RAQM.
3. From the AMS root:
   python projects/magic_of_words_ep01/build.py
   python src/engine.py render projects/magic_of_words_ep01/ams_project.json --cache-limit-mb 4000
   Scenes are cached, so an interrupted render can be run again. It can take many minutes.
If Pillow lacks RAQM, stop and tell Sam. Do not ship broken Hindi.

WHERE TO CHANGE THINGS
- episode.json: text, voice, speed, silent hold, emphasis, size, music level, sound cues.
- build.py: background() draws pictures; text_layers() lays out type; stems() makes sound.
- DIRECTION.md: direction. PLAN.md, timeline.json, ams_project.json, assets/, audio/ are generated; never hand-edit.
- make_episode.py recreates episode.json and DESTROYS edits to it. Do not run it.

TASKS, ONE AT A TIME; show the result and wait for Sam's approval after each
1. Art: replace the crude silhouettes, fireplace and forefinger in background(), or load
   1080x1920 images from art/. No faces, no lettering, calm area behind the text.
2. Compare the English and Hindi in episode.json. Propose fixes for meaning and naturalness.
3. With Sam's PDF, check the wording and where the first page ends.
4. Smoother page-to-room transitions (today each scene cuts after its text fades).
5. Try a human-recorded narration path: 48 kHz mono 16-bit WAV, replacing narration files.
   build.py currently regenerates narration, so add a recorded-file override first.

RULES
- Copy the folder before editing (_v02). Add no story events, characters or words as if Wells wrote them.
- You may read images but not audio: never say the sound is good. Ask Sam to listen.
- Extract frames with FFmpeg and look at them before reporting a visual task done.
- Record the source and licence of every new asset.
- Sam is learning: after each task, name the setting that controls the result and give one experiment.
