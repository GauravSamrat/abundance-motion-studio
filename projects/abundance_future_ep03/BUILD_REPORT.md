# Build report

## Generated
40 shots, 35 spoken lines, new art, Hindi sprites, draft and final project JSONs, synthesised stems.

## Tested on the build machine
| Test | Result |
|---|---|
| Unit tests (speech gaps, quiet final syllable kept, cut detector) | PASS |
| Engine validate, draft and final | PASS |
| Full draft render + loudness master, with **placeholder tones instead of speech** | PASS: 540x960, 112.6 s, -14.1 LUFS, -1.9 dBTP |
| Visual review of one frame per shot (`contact_sheet.jpg`, from that render) | done |
| Real Hindi narration (model could not be downloaded here) | NOT RUN |
| Last word audible, by ear | NOT RUN |
| Final 1080x1920 render | NOT RUN |
| Colab | NOT RUN |

Loudness with real speech and music will differ; the master step measures and retries, and stops if true peak stays above -1 dBTP.

## Last-word problem
Episode 02 audio is not in git, so the two clipped words could not be checked. Its `timeline.json` shows four places (after S1_02, S2_05, S4_03, S5_01) where a 0.4 s transition leaves only 0.01–0.02 s before the next line. Its narration trim also cuts at 2% of peak, which can remove a soft final syllable. These are likely causes, not proven ones.

Episode 03: transition time is added after the pause; trim threshold is 0.4% with a 0.22 s tail; a loud raw ending triggers a slower retry and is flagged; per-clip loudnorm is not used.

## Incomplete
- Narration WAVs and final timing.
- Committed project JSONs use estimated timing; the renderer refuses them until rebuilt.
- No new character poses.
