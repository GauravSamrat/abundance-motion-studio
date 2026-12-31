# Abundance Future, Episode 03: वह मशीन गई कहाँ?

The model vanishes. The guests argue whether it went to the past or the future, the Time Traveller offers the spinning-wheel idea, then takes them to his laboratory and shows the full machine. A week later his chair is empty.

40 shots, about 113 s (**ESTIMATED** until narration is generated). Characters are Episode 01 plates; nothing in Episode 01 or 02 is changed.

## Layout
- `config/shots.json`: the single source for story, shots, camera, cues. `config/narration_script.md`: script.
- `make_episode.py`, `render_episode.py`, `validate.py`, `ep03lib/`, `tests/`
- `ams_project_draft.json`, `ams_project_final.json`, `timeline.json`, `production_cues.json`, `music_arrangement.json`, `asset_requirements.json`, `assets/text_specs.json`
- `art/ep03/` new art, `assets/text/` Hindi sprites, `contact_sheet.jpg` preview
- `audio/` is created by the build (WAV files are gitignored in this repo)

## Workflow
Copy into the repo, then follow `COLAB.md`: narration, project, validate, draft, listen, final.
