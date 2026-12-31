# Validation report

| Check | Result | Detail |
|---|---|---|
| All JSON files parse | PASS |  |
| Shot IDs unique | PASS | 40 shots |
| Voices are known Episode 01 voices | PASS |  |
| Screen text has no stray Latin letters | PASS |  |
| TTS speed limit <= 1.20 | PASS |  |
| Timeline order and duration consistent | PASS | 112.6s |
| At least 0.4 s between spoken lines | PASS | smallest 0.54s (ESTIMATED timing) |
| Speech finishes before the shot's outgoing transition | PASS |  |
| draft: size and FPS | PASS |  |
| draft: AMS engine validate | PASS |  |
| final: size and FPS | PASS |  |
| final: AMS engine validate | PASS |  |
| All referenced images exist | PASS |  |
| Audio cues point to valid tracks and files | PASS | stems are created by the project stage |
| All PNG files are valid | PASS |  |
| New full plates are 1080x1920 | PASS |  |
| Narration WAV for every line | NOT RUN | 0/35 WAVs present |
| Every line ends in silence (not clipped) | NOT RUN | 0/35 WAVs present |
| No ending flagged by the TTS cut detector | NOT RUN | 0/35 WAVs present |
| Last word audible in every line (by ear) | NOT RUN | tick each line in narration_inspection.md |
| draft render: size, FPS, loudness, true peak | NOT RUN | not rendered here |
| final render: size, FPS, loudness, true peak | NOT RUN | not rendered here |
| Episode 01 and 02 unchanged (git) | PASS |  |
