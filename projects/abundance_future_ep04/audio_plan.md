# Episode 04 Audio Plan — as built

This document describes the **implemented** soundtrack pipeline (`ep04lib/audio_synth.py`, `audio_score.py`, `audio_mix.py`), not an aspiration. All numbers below come from `build/audio_mix_report.json` unless marked NOT RUN.

## 1. Format and totals

| Item | Value |
|---|---|
| Episode | आठ दिन — Abundance Future Episode 04 |
| Duration | **448.033333 s** = 13,441 frames @ 30 fps |
| Samples | 21,505,600 per channel @ 48 kHz (13441 × 1600) |
| Delivery files | `audio/stems/{dialogue,narration,music,ambience,sfx}.wav` + `audio/master.wav` — **6 files**, all WAV PCM_16, 48 kHz, **stereo** |
| Loudness target | integrated −14.0 LUFS ±1 (own BS.1770-4 implementation + ffmpeg `ebur128` cross-check) |
| True peak | ≤ −1.0 dBTP (own 4× oversampled true-peak + ffmpeg `ebur128=peak=true`) |
| Source voice WAVs | `audio/voices/<line_id>.wav`, 72 files, 48 kHz mono PCM16 — read-only, never rewritten |

There is no concatenation step: every voice WAV is placed linearly at its exact `start_s` from `build/timeline.json` into a full-length stem. Placement is performed at sample precision (`int(round(start_s * 48000))`).

## 2. Voice placement

- Mapping by `speaker` (from `timeline.json` / `captions.json`):
  - `narrator_vo` → **`narration.wav`** (8 lines)
  - the other five speakers (`time_traveller` 41, `filby` 7, `psychologist` 2, `editor` 7, `medical_man` 7) → **`dialogue.wav`** (64 lines)
- Gain: each line is normalised to a common RMS target `VOICE_RMS` with a peak cap `VOICE_PEAK`, then written centre (equal L/R) at its timeline start. The original WAV is untouched.
- `--check` re-reads each original WAV and proves placement independently: the normalised cross-correlation with the stem segment at `start_s` peaks at **lag 0 samples** inside a ±50 ms search window for all 72 lines, the 10 ms RMS envelope correlates > 0.95, the waveform correlates > 0.95 (worst 0.9910, S03_05_L3; envelope worst 0.9859) and the other voice stem correlates < 0.2. Waveform correlation is not exactly 1.0 because the master limiter scales every stem by the same slow gain curve; the lag-0 peak proves the exact sample timing. Mastered levels: dialogue RMS −19.97 dBFS, narration RMS −28.10 dBFS (narrator lines share the same per-line target and are shorter/lighter in total).

| Speaker | Lines | Stem |
|---|---|---|
| `narrator_vo` | 8 | `narration.wav` |
| `time_traveller` | 41 | `dialogue.wav` |
| `filby` | 7 | `dialogue.wav` |
| `editor` | 7 | `dialogue.wav` |
| `medical_man` | 7 | `dialogue.wav` |
| `psychologist` | 2 | `dialogue.wav` |
| **Total** | **72** | 8 narration + 64 dialogue |

## 3. Score (`music.wav`)

Fully original, deterministic synthesis (no samples, no loops, no stretched beds, no test tones). Core motif: three rising notes **F4 → A4 → C5** (349.23 / 440.00 / 523.25 Hz), used for the brand sting (S02), the resolution in S10 and the unresolved brand tail in S12.

| Scene | Score content |
|---|---|
| S01 | silence under the cold open, then one low sustained cello note from the last line |
| S02 | brand sting: three rising felt-piano notes + celesta shimmer, choir/string ensemble swell, resolved by 6.0 s |
| S03 | light pizzicato + clarinet, dry and playful (F major) |
| S04 | music out on entry; wry bassoon figure lands on "मटन"; 1.5 s with no music after "गया था।" |
| S05 | sparse low strings, one pulse roughly every 2 s |
| S06 | ticking woodblock + celesta, layers added as the machine runs, clock-dissolve run, whoosh into S07 |
| S07 | accelerating ticks → wide choir pad → skyline ostinato → swell → pad alone |
| S08 | high tone + accelerating low drum → hard cut → 0.8 s total silence → impact boom with low drum |
| S09 | **no music for the first 20 s** (hail rule); solo bansuri-like line (unresolved); warm chord enters in S09_06 |
| S10 | warm strings resolving the brand's three notes at Filby's restraining hand |
| S11 | bansuri motif answered by a second, higher voice; two-voice ending |
| S12 | brand tail: three rising piano notes, last one left unresolved over B♭maj7; rings to the last frame and fades over the final 1.5 s |

Ducking: a sidechain envelope built from all line windows (attack 0.10 s, release 0.30 s) lowers the whole music bus by **9.0 dB** while speech is active (target 8–10 dB). The ambience bus is ducked 3.0 dB.

## 4. Ambience (`ambience.wav`)

Synthesised per location, continuous within each scene and faded at scene edges:

| Location | Scenes | Content |
|---|---|---|
| Drawing room | S01, S03, S04, S05, S10 | fire crackle + faint clock tick (clock stops at S01_05; restarts per scene with new phase) |
| Laboratory | S06 | low room tone + distant birds |
| Time stream | S07, S08 | layered wind (gusts + whistle) |
| Sphinx lawn | S09, S11, S12 | hail easing into wind; **no birds**; S12 wind is dimmed and fades out |
| Brand intro | S02 | **digital zero** (silent bed) |

## 5. SFX (`sfx.wav`) — 19 planned cues

Times come from `audio_score.make_sfx_plan(timeline)`; every cue is original synthesis except the three reused free layers noted in section 8.

| # | Shot | Cue |
|---|---|---|
| 1 | S01_01 | distant uneven (limping) footsteps |
| 2 | S01_02 | door creak, room chatter stops dead |
| 3 | S02_01 | brand-sting air/shimmer support layer (17 dB under the score sting; S02 stays near-silent) |
| 4 | S03_01 | fire/cutlery clinks |
| 5 | S05_02 | very low heartbeat |
| 6 | S06_02 | ratchet clicks + oil drop |
| 7 | S06_04 | lever clunk → whoomp → clunk |
| 8 | S06_05 | one deep clock strike |
| 9 | S06_06 | rising whoosh (reused free `riser.wav` + `whoosh.wav` layered with original sparkle/air) |
| 10 | S07_01 | wind build |
| 11 | S08_03 | accelerating low drum |
| 12 | S08_04 | lever slam, ending just before the 0.8 s total-silence window |
| 13 | S08_05 | thunderclap + metal crash (reused free `impact.wav` sub layer), timed to the impact frame |
| 14 | S09_01 | hail |
| 15 | S09_04 | final ratchet clicks |
| 16 | S09_06 | warm note |
| 17 | S10_05 | single soft chime |
| 18 | S11_02 | tiny child-like laugh |
| 19 | S12_01 | brand-tail shimmer/air layer (felt-piano triplet lives in the music stem) |

## 6. Silence rules (hard digital zeros, enforced after ducking and before mastering; the same master curve is applied to all stems, so zeros stay zero)

| Rule | Window (s) | Stems zeroed | Result |
|---|---|---|---|
| Before "आठ दिन" (S01_05_L1), at least 0.6 s | [start−0.6, start) = [16.3, 16.9) | dialogue, narration, music, sfx (fire ambience continues) | unaffected voice WAV lead-in preserved |
| After "गया था।" (S04_05_L3), 1.5 s with no music | [line end, line end+1.5) = [129.1011, 130.6011) | music, sfx | music re-enters in S05 |
| Before impact (S08_04_L1 → S08_05), 0.8 s total silence | [309.7333, 310.5333) | **all stems incl. ambience** | master peak exactly 0; impact starts at 310.5333 s |
| After Filby's plea (S10_03_L1), at least 1.2 s | [line end, line end+1.2) = [393.7693, 394.9693) | dialogue, narration, sfx (music may continue low) | — |

Short raised-cosine fades sit just outside each window.

## 7. Mastering (`master_bus`)

1. Build the premaster sum of the five stems (voices at target RMS/peak, music/ambience ducked, SFX trimmed).
2. Iterate a global gain so the limited mix hits −14.0 LUFS (±0.04) with a look-ahead limiter (4 ms look-ahead, 90 ms release, ceiling set below −1 dBTP with a small margin for inter-sample peaks).
3. The **same gain curve** (global gain × limiter curve, per sample) is multiplied into every stem before writing PCM16, so `dialogue + narration + music + ambience + sfx == master` to within PCM16 rounding (max difference 0.0000916 = 3 LSB). The curve is also driven by the peak of each individual stem, not only by the sum, so no single stem can exceed the ceiling and clip (each stem sample peak ≤ −1.36 dBFS after mastering, 0 clipped samples in all six files). No dither is used, which keeps the silence windows exactly zero.
4. All six files are written as 48 kHz stereo PCM16 (deterministic float→PCM conversion, values clipped to ±0.999969).

Mix constants (`ep04lib/audio_mix.py`):

| Constant | Value | Meaning |
|---|---|---|
| `VOICE_RMS` / `VOICE_PEAK` | 0.130 / 0.95 | per-line RMS target (linear, −17.72 dBFS) / peak cap; 20 of the 72 high-crest lines are capped |
| `DUCK_DEPTH_DB` | 9.0 | music duck under speech (target 8–10 dB) |
| `DUCK_ATTACK_S` / `DUCK_RELEASE_S` | 0.10 / 0.30 | sidechain smoothing |
| `AMB_DUCK_DB` | 3.0 | ambience duck under speech |
| `MUSIC_TRIM` | 0.80 | premaster music bus trim |
| `AMBIENCE_TRIM` | 0.32 | premaster ambience bus trim (hail/crackle transients stay below the ceiling at this trim) |
| `SFX_TRIM` | 0.60 | premaster SFX bus trim |
| `MASTER_TP_MARGIN_DB` | −1.15 | limiter aim point for ≤ −1.0 dBTP |

Measured result (master): integrated **−14.04 LUFS** (own BS.1770-4) and ffmpeg `ebur128` **I = −14.0 LUFS**, LRA 6.3 LU; true peak **−1.16 dBTP** and ffmpeg TP −1.2 dBFS; sample peak −1.36 dBFS; RMS −17.05 dBFS. Premaster −18.63 LUFS, global gain **+4.770 dB**, look-ahead limiter max reduction **−4.465 dB**, limiter active on 1,450,633 samples (6.7% of the episode). Stem RMS after mastering: dialogue −19.97, narration −28.10, music −21.11, ambience −42.10, SFX −35.25 dBFS. Per-line speech RMS minus music RMS during lines: median **+10.16 dB**, minimum +4.59 dB (S08_04_L1, the hot build into the impact), over 72 lines. Remaining audit details: `build/audio_mix_report.json`.

## 8. Free / open assets considered

From `projects/audio/` (repo-internal, project-made free assets; no external downloads, no licence obligations):

| File | Decision | Reason |
|---|---|---|
| `riser.wav` | **REUSED** | S06_06 rising whoosh layer (matches the cue length; no stretching) |
| `whoosh.wav` | **REUSED** | S06_06 short whoosh accent (fits the blur beat; no stretching) |
| `impact.wav` | **REUSED** | S08_05 impact sub layer under the original thunderclap/metal crash (no stretching) |
| `digital_pulse.wav` | REJECTED | 0.45 s single synth blip; scene-specific ratchet/tick synthesis is richer |
| `ep01_nature.wav` | REJECTED | generic 58 s Ep01 nature bed would need stretching and contains birds (forbidden on the lawn) |
| `ep03_music_bed.wav` | REJECTED | generic 59 s music bed would replace the required original score / need stretching |
| `ep03_sfx_stem.wav` | REJECTED | Episode-03-specific SFX stem, not timed to Episode 04 |

Full inspection statistics (duration, RMS, peak, spectral centroid, decision, reason) are in `build/audio_mix_report.json` → `free_assets`.

## 9. Build and verification

```bash
# from projects/abundance_future_ep04
python ep04lib/audio_mix.py --build    # synthesise, mix, master, write 6 WAVs, then run all checks
python ep04lib/audio_mix.py --check    # validate the 6 WAVs already on disk (independent of build)
```

`--check` reloads every WAV from disk and verifies:

1. all six files: 48 kHz, stereo, PCM_16, WAV, exactly 21,505,600 frames, 0 clipped samples;
2. master loudness (own BS.1770) and true peak, plus ffmpeg `ebur128` and ffprobe cross-checks;
3. all 72 voice WAVs found at exact `start_s` in the right stem (correlation) and absent from the other;
4. the four silence windows are exact digital zero in the required stems;
5. ducking configured at 9 dB and measured per-line speech-minus-music RMS;
6. all 19 SFX cues carry energy inside their shot windows and lie inside the timeline;
7. stems sum to the master within PCM16 rounding;
8. all 12 scenes carry music; 11 scenes carry ambience (S02 is silent); S02 SFX stays below −45 dBFS; S09 first 20 s has zero music; S04 bassoon accent present near "मटन"; S12 music still ringing in the last second.

Report: `build/audio_mix_report.json` (checks, measurements, file stats, scene energy table, SFX cue table, ducking, free-asset decisions). Build notes: `build/audio_mix_plan.json`.

## 10. Verification status

- Machine checks: **27/27 PASS** (`python ep04lib/audio_mix.py --check`, independent of the build path; see `build/audio_mix_report.json`). Highlights: master −14.04 LUFS / −1.16 dBTP, ffprobe 48000 Hz stereo PCM_16 448.0333 s / 86,022,444 bytes, all six files 21,505,600 frames with 0 clipped samples, 72/72 voices at lag 0, four silence windows exactly 0.0, 19/19 SFX cues, S02 ambience −240 dBFS peak and SFX RMS −48.73 dBFS, S09 first 20 s music exactly 0.0, S12 last 1.0 s music RMS −37.13 dBFS.
- **Human listening: NOT RUN.** No claim is made that a person has listened to the mix; musicality, balance by ear, and voice pronunciation still need a human pass.
- The renderer muxes `audio/master.wav` directly as AAC 48 kHz stereo (no second loudness pass is applied to the PCM master; see `COLAB.md` for checking the encoded MP4).
