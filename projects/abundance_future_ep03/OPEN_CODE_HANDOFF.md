# OpenCode handoff
1. Unzip at the repository root so the folder is `projects/abundance_future_ep03/`. Do not edit Episode 01 or 02 or the engine.
2. `git status` must show only the new folder. WAVs and `output/` are already gitignored.
3. Run `python make_episode.py --stage project`, the unit tests and `python validate.py` (NOT RUN rows are expected without narration).
4. Commit and push. Rendering happens on Colab (`COLAB.md`); no full render on the local PC.
5. On failure, report the exact command and error. Do not use `--allow-estimated` for a deliverable.

Integration points: `src/engine.py` (validate, render), `ad_scene` photo layers, Episode 01 plates and font, Episode 02 `ffprobe_summary` / `measure_ebur128` and scrim.
