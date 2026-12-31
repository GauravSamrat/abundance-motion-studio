"""Episode 04 soundtrack builder + validator (no video rendering).

Rebuilds, from the 72 original voice WAVs and deterministic original synthesis:

    audio/stems/dialogue.wav    character dialogue, centred, 48 kHz stereo PCM16
    audio/stems/narration.wav   narrator only, centred, 48 kHz stereo PCM16
    audio/stems/music.wav       original cinematic score (all 12 scenes)
    audio/stems/ambience.wav    scene-specific ambience beds
    audio/stems/sfx.wav         19 planned SFX cues
    audio/master.wav            mastered mix, -14 LUFS, true peak <= -1 dBTP

Every voice WAV is placed at its exact ``start_s`` from build/timeline.json;
voices are never concatenated.  Usage:

    python ep04lib/audio_mix.py --build
    python ep04lib/audio_mix.py --check
    python ep04lib/audio_mix.py --build --check

Human listening is NOT performed by this script and is always reported NOT RUN.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from config import BUILD, PROJECT, REPO, SR, STEMS, TARGET_LUFS, TRUE_PEAK_DB, VOICES, dump_json  # noqa: E402
from audio_measure import (ffmpeg_ebur128, ffprobe_audio, integrated_lufs_array,  # noqa: E402
                           measure_array, measure_file, true_peak)
import audio_score as sc  # noqa: E402
import audio_synth as sy  # noqa: E402

FPS = 30
TOTAL_FRAMES = 13441
N = TOTAL_FRAMES * (SR // FPS)          # 21,505,600 samples == 448.033333 s
DURATION_S = TOTAL_FRAMES / FPS
AUDIO_DIR = PROJECT / "audio"
STEMS_DIR = AUDIO_DIR / "stems"
MASTER_PATH = AUDIO_DIR / "master.wav"
REPORT_PATH = BUILD / "audio_mix_report.json"
STEM_NAMES = ("dialogue", "narration", "music", "ambience", "sfx")

# ---- mix constants (tuned after measuring; all deterministic) ----
VOICE_RMS = 0.130          # per-line RMS normalisation target before mastering (linear, -17.72 dBFS)
VOICE_PEAK = 0.95          # per-line peak cap (linear); high-crest lines are capped and the master limiter
                           # controls the remaining short peaks (the common gain curve keeps stems summing to master)
DUCK_DEPTH_DB = 9.5        # music ducking under speech (target 8-10 dB)
DUCK_ATTACK_S = 0.10
DUCK_RELEASE_S = 0.30
AMB_DUCK_DB = 3.0
MUSIC_TRIM = 0.80
AMBIENCE_TRIM = 0.32      # hail/crackle transients at this trim stay under the ceiling without stem limiting
SFX_TRIM = 0.60
MASTER_TP_MARGIN_DB = -1.15


# --------------------------------------------------------------------------- helpers
def load_timeline():
    tl = json.loads((BUILD / "timeline.json").read_text(encoding="utf-8"))
    if int(tl["total_frames"]) != TOTAL_FRAMES:
        raise ValueError(f"timeline total_frames {tl['total_frames']} != {TOTAL_FRAMES}")
    return tl


def iter_lines(tl):
    for shot in tl["shots"]:
        for l in shot["lines"]:
            yield shot, l


def voice_placement(tl):
    """Place each original voice WAV at its exact timeline start_s (never concatenated)."""
    dialogue = np.zeros((N, 2), dtype=np.float32)
    narration = np.zeros((N, 2), dtype=np.float32)
    records = []
    for shot, l in iter_lines(tl):
        path = VOICES / f"{l['id']}.wav"
        x, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if sr != SR or x.shape[1] != 1:
            raise ValueError(f"{path.name}: expected 48 kHz mono, got {sr} Hz / {x.shape[1]} ch")
        mono = x[:, 0].astype(np.float32)
        peak = float(np.abs(mono).max())
        if peak < 1e-4:
            raise ValueError(f"{path.name}: silent voice WAV")
        rms = float(np.sqrt(np.mean(mono.astype(np.float64) ** 2)))
        gain = VOICE_RMS / max(rms, 1e-9)
        capped = False
        if peak * gain > VOICE_PEAK:
            gain = VOICE_PEAK / peak
            capped = True
        clip = mono * gain
        target = narration if l["speaker"] == "narrator_vo" else dialogue
        stem = "narration" if l["speaker"] == "narrator_vo" else "dialogue"
        sc.add_clip(target, clip, l["start_s"])
        records.append({"id": l["id"], "shot": shot["id"], "speaker": l["speaker"], "stem": stem,
                        "start_s": l["start_s"], "end_s": round(l["start_s"] + len(mono) / SR, 4),
                        "wav_s": round(len(mono) / SR, 4), "gain": round(gain, 4), "peak_capped": capped})
    return dialogue, narration, records


def speech_duck_envelope(tl):
    """0..1 sidechain envelope: 1 while speech is active (+ small hold), smooth attack/release."""
    active = np.zeros(N, dtype=np.float32)
    for _, l in iter_lines(tl):
        a = max(0, int((l["start_s"] - 0.15) * SR))
        b = min(N, int((l["end_s"] + 0.25) * SR))
        active[a:b] = 1.0
    att = uniform_filter1d(active, size=int(DUCK_ATTACK_S * SR), mode="constant")
    rel = uniform_filter1d(att, size=int(DUCK_RELEASE_S * SR), mode="constant")
    return np.clip(rel, 0.0, 1.0).astype(np.float32)


def zero_window(buf, i0, i1, fade_out=0.02, fade_in=0.015):
    """Hard-zero [i0, i1) with short fades just outside the window."""
    i0, i1 = max(0, int(i0)), min(len(buf), int(i1))
    if i1 <= i0:
        return
    nf, ni = int(fade_out * SR), int(fade_in * SR)
    if nf > 1 and i0 - nf >= 0:
        buf[i0 - nf:i0] *= np.linspace(1.0, 0.0, nf, dtype=np.float32)[:, None] ** 2
    buf[i0:i1] = 0.0
    if ni > 1 and i1 + ni <= len(buf):
        buf[i1:i1 + ni] *= np.linspace(0.0, 1.0, ni, dtype=np.float32)[:, None]


def silence_windows(tl):
    """Absolute sample windows for the four silence rules (+ music-specific windows)."""
    shots = {s["id"]: s for s in tl["shots"]}
    lines = {l["id"]: l for s in tl["shots"] for l in s["lines"]}
    out = {}
    l = lines["S01_05_L1"]
    out["S01_05_pre_line"] = (int(round((l["start_s"] - 0.6) * SR)), int(round(l["start_s"] * SR)))
    l = lines["S04_05_L3"]
    out["S04_05_no_music_after"] = (int(round(l["end_s"] * SR)), int(round((l["end_s"] + 1.5) * SR)))
    impact = shots["S08_05"]["start_s"]
    out["S08_pre_impact_total_silence"] = (int(round((impact - 0.8) * SR)), int(round(impact * SR)))
    l = lines["S10_03_L1"]
    out["S10_03_after_plea"] = (int(round(l["end_s"] * SR)), int(round((l["end_s"] + 1.2) * SR)))
    return out


def apply_silence_rules(dialogue, narration, music, amb, sfx, tl):
    """Zero windows per EP04_AUDIO_DIRECTION.md.  Returns applied windows (samples)."""
    w = silence_windows(tl)
    # S01: 0.6 s before the line - no speech, no music, no SFX (ambience fire stays)
    a, b = w["S01_05_pre_line"]
    for buf in (dialogue, narration, music, sfx):
        zero_window(buf, a, b, 0.012, 0.010)
    # S04: 1.5 s after "गया था।" with no music (and no SFX)
    a, b = w["S04_05_no_music_after"]
    for buf in (music, sfx):
        zero_window(buf, a, b, 0.010, 0.015)
    # S08: 0.8 s TOTAL silence before impact - every stem
    a, b = w["S08_pre_impact_total_silence"]
    for buf in (dialogue, narration, music, amb, sfx):
        zero_window(buf, a, b, 0.02, 0.004)
    # S10: at least 1.2 s after Filby's plea - no speech, no SFX
    a, b = w["S10_03_after_plea"]
    for buf in (dialogue, narration, sfx):
        zero_window(buf, a, b, 0.010, 0.012)
    return w


# --------------------------------------------------------------------------- mastering
def _limiter_curve(mix, ceiling_lin, lookahead_s=0.004, release_s=0.09, peak=None):
    if peak is None:
        peak = np.max(np.abs(mix), axis=1)
    need = peak > ceiling_lin
    if not need.any():
        return np.ones(len(mix), dtype=np.float32)
    g = np.ones(len(mix), dtype=np.float32)
    g[need] = (ceiling_lin / peak[need]).astype(np.float32)
    look = max(1, int(lookahead_s * SR))
    gmin = minimum_filter1d(g, size=2 * look + 1, mode="nearest")
    # smooth release: trailing window minimum keeps gain <= required, then moving average
    rel = max(look, int(release_s * SR))
    g_rel = minimum_filter1d(gmin, size=rel, mode="nearest", origin=-(rel // 2))
    g_s = uniform_filter1d(g_rel, size=2 * look + 1, mode="nearest")
    lim = np.minimum(g_s, gmin).astype(np.float32)
    return lim


def master_bus(stems, target_lufs=TARGET_LUFS, tp_limit_db=MASTER_TP_MARGIN_DB):
    """Find global gain + transparent limiter so the sum hits target LUFS and true-peak limit.

    Returns (gain_curve (N,) float32, info dict).  The same curve is applied to every
    stem, so the mastered stems sum exactly to the master before PCM16 quantisation.
    """
    premaster = np.zeros_like(stems[0])
    for s in stems:
        premaster += s
    g0 = 1.0
    m = integrated_lufs_array(premaster)["integrated_lufs"]
    g0 *= 10.0 ** ((target_lufs - m) / 20.0)
    ceiling_lin = 10.0 ** ((tp_limit_db - 0.10) / 20.0)
    lim = np.ones(N, dtype=np.float32)
    info = {}
    for it in range(10):
        mix = premaster * g0
        # The curve must hold the sum AND every individual stem under the ceiling: a stem can
        # briefly exceed the ceiling on its own while another stem cancels it in the sum, and a
        # PCM16 stem must never clip.  With one common curve the stems still sum to the master.
        peak = np.max(np.abs(mix), axis=1)
        for s in stems:
            peak = np.maximum(peak, np.abs(s).max(axis=1) * g0)
        lim = _limiter_curve(mix, ceiling_lin, peak=peak)
        out = mix * lim[:, None]
        lufs = integrated_lufs_array(out)["integrated_lufs"]
        tp = 20.0 * math.log10(max(1e-9, true_peak(out)))
        err = target_lufs - lufs
        info = {"iterations": it + 1, "global_gain_db": round(20.0 * math.log10(g0), 3),
                "limiter_ceiling_dbfs": round(20.0 * math.log10(ceiling_lin), 3),
                "limiter_max_reduction_db": round(20.0 * math.log10(max(1e-6, float(lim.min()))), 3),
                "limiter_active_samples": int(np.sum(lim < 0.9999)),
                "premaster_lufs": round(float(m), 2), "limited_lufs": round(float(lufs), 2),
                "limited_true_peak_dbtp": round(float(tp), 2)}
        if abs(err) <= 0.04 and tp <= tp_limit_db + 0.03:
            break
        g0 *= 10.0 ** (err / 20.0)
        if tp > tp_limit_db + 0.03:
            ceiling_lin *= 10.0 ** (-(tp - tp_limit_db) / 20.0) * 0.999
    info["final_gain_curve_applied_to_all_stems"] = True
    return (lim * g0).astype(np.float32), info


def write_pcm16(path: Path, x: np.ndarray):
    """Write stereo 48 kHz PCM16 (deterministic rounding, no dither so silence windows stay digital zero)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    y = np.clip(x, -0.999969, 0.999969).astype(np.float32)
    sf.write(str(path), y, SR, subtype="PCM_16", format="WAV")


# --------------------------------------------------------------------------- free asset inspection
FREE_DECISIONS = {
    "riser.wav": ("REUSED", "S06_06 rising whoosh layer (3.4 s synthetic riser matches the cue length; no stretch)"),
    "whoosh.wav": ("REUSED", "S06_06 short whoosh accent (0.8 s; fits the housekeeper blur, no stretch)"),
    "impact.wav": ("REUSED", "S08_05 impact sub layer under original thunderclap/metal crash (1.2 s; no stretch)"),
    "digital_pulse.wav": ("REJECTED", "0.45 s single synth blip; original tick/ratchet synthesis is scene-specific and richer"),
    "ep01_nature.wav": ("REJECTED", "58.2 s generic Ep01 nature bed; would need stretching to 448 s and lawn must have no birds"),
    "ep03_music_bed.wav": ("REJECTED", "59 s generic Ep03 music bed; stretching would replace the required original score (forbidden)"),
    "ep03_sfx_stem.wav": ("REJECTED", "59 s Ep03-specific SFX stem; not neutral or timed to Episode 04 shots"),
}


def inspect_free_assets():
    out = {}
    for f in sorted(sc.FREE_AUDIO_DIR.glob("*.wav")):
        x, sr = sf.read(str(f), dtype="float32", always_2d=True)
        m = x.mean(axis=1)
        n = len(m)
        spec = np.abs(np.fft.rfft(m[:min(n, SR * 20)])) ** 2
        fr = np.fft.rfftfreq(min(n, SR * 20), 1.0 / sr)
        centroid = float((fr * spec).sum() / max(1e-20, spec.sum()))
        decision, reason = FREE_DECISIONS.get(f.name, ("REJECTED", "not selected"))
        out[f.name] = {"duration_s": round(n / sr, 3), "sample_rate": sr, "channels": x.shape[1],
                       "rms_dbfs": round(20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(m ** 2))))), 2),
                       "peak_dbfs": round(20.0 * math.log10(max(1e-9, float(np.abs(m).max()))), 2),
                       "spectral_centroid_hz": round(centroid, 1), "decision": decision, "reason": reason}
    return out


# --------------------------------------------------------------------------- build
def _db(x):
    return round(float(20.0 * math.log10(max(1e-12, float(x)))), 2)


def build_all(verbose=True):
    tl = load_timeline()
    if verbose:
        print("[audio] timeline: %d frames / %.6f s / %d lines" % (TOTAL_FRAMES, DURATION_S, tl["line_count"]), flush=True)

    free_inv = inspect_free_assets()
    if verbose:
        print("[audio] free assets inspected: %d (reused: %s)" % (
            len(free_inv), ", ".join(k for k, v in free_inv.items() if v["decision"] == "REUSED")), flush=True)

    dialogue, narration, voice_recs = voice_placement(tl)
    if verbose:
        print("[audio] voices placed: %d (%d narration / %d dialogue)" % (
            len(voice_recs), sum(r["stem"] == "narration" for r in voice_recs),
            sum(r["stem"] == "dialogue" for r in voice_recs)), flush=True)

    music, cue_meta = sc.build_music(tl)
    music *= MUSIC_TRIM
    if verbose:
        print("[audio] score synthesised", flush=True)
    amb = sc.build_ambience(tl)
    amb *= AMBIENCE_TRIM
    if verbose:
        print("[audio] ambience synthesised", flush=True)
    sfx, sfx_plan = sc.build_sfx(tl)
    sfx *= SFX_TRIM
    if verbose:
        print("[audio] sfx cues synthesised: %d" % len(sfx_plan), flush=True)

    # sidechain ducking (music -9 dB under speech, ambience -3 dB)
    duck_env = speech_duck_envelope(tl)
    music *= (10.0 ** (-DUCK_DEPTH_DB * duck_env / 20.0)).astype(np.float32)[:, None]
    amb *= (10.0 ** (-AMB_DUCK_DB * duck_env / 20.0)).astype(np.float32)[:, None]

    wins = apply_silence_rules(dialogue, narration, music, amb, sfx, tl)

    # per-cue measurements before mastering (relative balance)
    cue_rows = []
    for c in sfx_plan:
        i0, i1 = int(round(c["t0"] * SR)), int(round(c["t1"] * SR))
        seg = sfx[i0:i1]
        cue_rows.append({**c, "premaster_rms_dbfs": _db(np.sqrt(np.mean(seg.astype(np.float64) ** 2)) + 1e-20),
                         "premaster_peak_dbfs": _db(np.max(np.abs(seg)) if seg.size else 0.0)})

    stems = [dialogue, narration, music, amb, sfx]
    pre_stats = {name: measure_array(s, with_tp=False) for name, s in zip(STEM_NAMES, stems)}
    premaster_sum = np.zeros((N, 2), dtype=np.float32)
    for s in stems:
        premaster_sum += s
    pre_stats["premaster"] = measure_array(premaster_sum, with_tp=True)
    del premaster_sum

    gain_curve, minfo = master_bus(stems)
    if verbose:
        print("[audio] mastering:", json.dumps(minfo), flush=True)
    for s in stems:
        s *= gain_curve[:, None]
    master = np.zeros((N, 2), dtype=np.float32)
    for s in stems:
        master += s

    # write outputs (deterministic PCM16)
    for name, s in zip(STEM_NAMES, stems):
        write_pcm16(STEMS_DIR / f"{name}.wav", s)
    write_pcm16(MASTER_PATH, master)
    post_stats = {name: measure_array(s, with_tp=False) for name, s in zip(STEM_NAMES, stems)}
    post_stats["master"] = measure_array(master, with_tp=True)
    for name, s in zip(STEM_NAMES, stems):
        post_stats[name]["sample_peak_linear"] = round(float(np.abs(s).max()), 5)
    if verbose:
        print("[audio] written -> %s and %s" % (STEMS_DIR, MASTER_PATH), flush=True)

    shots = {s["id"]: s for s in tl["shots"]}
    scenes = {s["id"]: s for s in tl["scenes"]}
    report = {
        "schema": "ams_ep04_audio_mix/1",
        "duration_s": round(DURATION_S, 6),
        "total_frames": TOTAL_FRAMES,
        "samples": N,
        "sample_rate": SR,
        "channels": 2,
        "sample_format": "PCM_16 WAV",
        "targets": {"integrated_lufs": TARGET_LUFS, "lufs_tolerance": 1.0, "true_peak_max_dbtp": TRUE_PEAK_DB},
        "outputs": {name: {"path": "audio/stems/%s.wav" % name} for name in STEM_NAMES} | {
            "master": {"path": "audio/master.wav"}},
        "free_assets": free_inv,
        "voice_placement": {
            "count": len(voice_recs), "voice_rms_target": VOICE_RMS, "voice_peak_cap": VOICE_PEAK,
            "peak_capped_lines": sum(1 for r in voice_recs if r["peak_capped"]),
            "narrator_speaker": "narrator_vo", "narrator_lines": 8, "dialogue_lines": 64,
            "rule": "each original WAV placed at exact timeline start_s; never concatenated",
            "lines": voice_recs,
        },
        "score": {
            "description": "original deterministic synthesis; 12 scenes; three-note rising motif F4-A4-C5",
            "motif_hz": list(sc.MOTIF),
            "ducking": {"depth_db": DUCK_DEPTH_DB, "attack_s": DUCK_ATTACK_S, "release_s": DUCK_RELEASE_S,
                        "ambience_duck_db": AMB_DUCK_DB},
            "music_trim": MUSIC_TRIM,
            "cues": cue_meta,
            "scene_plan": {
                "S01": "silence, then one low sustained cello note from the last line",
                "S02": "brand sting: three rising felt-piano notes + shimmer, resolved by 6.0 s",
                "S03": "light pizzicato + clarinet, dry and playful (92 BPM, F major)",
                "S04": "music out on entry; wry bassoon figure on 'मटन'; 1.5 s no-music after 'गया था।'",
                "S05": "sparse low strings, one pulse every 2 s",
                "S06": "ticking woodblock + celesta, layers added, clock dissolve run, whoosh into S07",
                "S07": "accelerating ticks -> wide choir pad -> skyline ostinato -> swell -> pad alone",
                "S08": "high tone + accelerating low drum; 0.8 s total silence before impact; impact boom",
                "S09": "no music under hail; solo bansuri-like line unresolved; warm chord enters in S09_06",
                "S10": "warm strings resolving the brand's three notes at Filby's restraining hand",
                "S11": "bansuri motif answered by a second, higher voice; two-voice ending",
                "S12": "brand tail: three rising piano notes, last one left unresolved over Bbmaj7",
            },
        },
        "ambience": {
            "beds": {
                "drawing_room": {"scenes": ["S01", "S03", "S04", "S05", "S10"], "elements": ["fire crackle", "faint clock tick"]},
                "laboratory": {"scenes": ["S06"], "elements": ["room tone", "distant birds"]},
                "time_stream": {"scenes": ["S07", "S08"], "elements": ["layered wind"]},
                "sphinx_lawn": {"scenes": ["S09", "S11", "S12"], "elements": ["hail easing", "wind"], "birds": False},
                "silent": ["S02"],
            },
            "trim": AMBIENCE_TRIM,
        },
        "sfx": {"count": len(cue_rows), "cues": cue_rows, "trim": SFX_TRIM},
        "mix": {
            "premaster_stem_stats": pre_stats,
            "mastering": minfo,
            "stem_stats_after_mastering": post_stats,
            "silence_windows_s": {k: [round(v[0] / SR, 4), round(v[1] / SR, 4)] for k, v in wins.items()},
        },
        "human_listening": "NOT RUN - requires a human listener; not claimed as verified",
    }
    (BUILD / "audio_mix_plan.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    # free arrays before re-loading from disk for the independent check
    del dialogue, narration, music, amb, sfx, master, stems, gain_curve, duck_env

    result = check_audio(tl)
    report["checks"] = result["checks"]
    report["measurements"] = result["measurements"]
    report["overall_pass"] = all(c["pass"] for c in result["checks"])
    dump_json(REPORT_PATH, report)
    if verbose:
        _print_checks(result["checks"])
        print("[audio] overall:", "PASS" if report["overall_pass"] else "FAIL", flush=True)
    return report


# --------------------------------------------------------------------------- verification (--check)
def _rms_db(x):
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return -120.0
    return round(float(20.0 * math.log10(max(1e-12, float(np.sqrt(np.mean(x * x)))))), 2)


def _seg(buf, a_s, b_s):
    i0, i1 = max(0, int(round(a_s * SR))), min(len(buf), int(round(b_s * SR)))
    return buf[i0:i1]


def _envelope(x, hop=480):
    """10 ms RMS envelope (480 samples at 48 kHz)."""
    n = len(x) // hop
    if n == 0:
        return np.zeros(0, dtype=np.float64)
    return np.sqrt(np.mean(x[:n * hop].reshape(n, hop).astype(np.float64) ** 2, axis=1))


def _best_lag(mono, seg, max_lag=2400):
    """Sample lag of the largest normalised cross-correlation within +/-50 ms.

    Positive lag means ``seg`` is later than ``mono``.  The master limiter multiplies every
    stem by a slow common gain curve, so waveform correlation is high but need not be 1.0;
    the timing proof is that the cross-correlation peak sits at exactly lag 0.
    """
    m = np.asarray(mono, dtype=np.float64)
    y = np.asarray(seg, dtype=np.float64)
    m = m - m.mean()
    y = y - y.mean()
    n = len(m)
    nfft = 1 << int(math.ceil(math.log2(n + 2 * max_lag + 1)))
    cc = np.fft.irfft(np.fft.rfft(y, nfft) * np.conj(np.fft.rfft(m, nfft)), nfft)
    lags = np.concatenate([np.arange(0, max_lag + 1), np.arange(-max_lag, 0)])
    vals = np.concatenate([cc[:max_lag + 1], cc[-max_lag:]])
    denom = float(np.linalg.norm(m) * np.linalg.norm(y))
    if denom <= 1e-12:
        return 0, 0.0
    i = int(np.argmax(vals))
    return int(lags[i]), float(vals[i] / denom)


def check_audio(tl=None):
    """Independent check of the six WAVs on disk.  Never renders video, never claims listening."""
    tl = tl or load_timeline()
    checks = []
    shots = {s["id"]: s for s in tl["shots"]}
    scenes = {s["id"]: s for s in tl["scenes"]}
    lines = {l["id"]: l for s in tl["shots"] for l in s["lines"]}

    def add(cid, ok, detail):
        checks.append({"id": cid, "pass": bool(ok), "detail": detail})

    files = {name: STEMS_DIR / f"{name}.wav" for name in STEM_NAMES}
    files["master"] = MASTER_PATH
    arr = {}
    fmts = {}
    for name, path in files.items():
        if not path.exists():
            add(f"fmt_{name}", False, f"missing {path}")
            continue
        info = sf.info(str(path))
        x, sr = sf.read(str(path), dtype="float32", always_2d=True)
        arr[name] = x
        fmts[name] = {"path": str(path.relative_to(PROJECT)).replace("\\", "/"), "frames": info.frames,
                      "sample_rate": info.samplerate, "channels": info.channels, "subtype": info.subtype,
                      "format": info.format, "duration_s": round(info.frames / info.samplerate, 6),
                      "clipped_samples": int(np.sum(np.abs(x) >= 0.9999695)),
                      "sample_peak_dbfs": _db(np.max(np.abs(x))), "rms_dbfs": _rms_db(x)}
        ok = (info.samplerate == SR and info.channels == 2 and info.subtype == "PCM_16"
              and info.format == "WAV" and info.frames == N and fmts[name]["clipped_samples"] == 0)
        add(f"fmt_{name}", ok, f"{info.samplerate} Hz, {info.channels} ch, {info.subtype}, {info.frames} frames "
                               f"({info.frames / info.samplerate:.6f} s), clipped={fmts[name]['clipped_samples']}")
    if len(arr) != len(files):
        return {"checks": checks, "measurements": {"files": fmts}}

    # loudness + true peak on master (own BS.1770 + true peak, plus ffmpeg/ffprobe cross-check)
    mm = measure_file(MASTER_PATH)
    ff = ffmpeg_ebur128(str(MASTER_PATH))
    fp = ffprobe_audio(str(MASTER_PATH))
    lufs = mm["integrated_lufs"]
    add("master_lufs", lufs is not None and abs(lufs - TARGET_LUFS) <= 1.0,
        f"integrated {lufs} LUFS (target {TARGET_LUFS} +/-1.0)")
    add("master_true_peak", mm["true_peak_dbtp"] <= TRUE_PEAK_DB,
        f"{mm['true_peak_dbtp']} dBTP (limit {TRUE_PEAK_DB} dBTP); sample peak {mm['sample_peak_dbfs']} dBFS")
    add("ffmpeg_ebur128", ff.get("integrated_lufs") is not None
        and abs(ff["integrated_lufs"] - TARGET_LUFS) <= 1.0 and ff.get("true_peak_dbfs") is not None
        and ff["true_peak_dbfs"] <= TRUE_PEAK_DB + 0.05,
        f"ffmpeg: I={ff.get('integrated_lufs')} LUFS, LRA={ff.get('lra_lu')} LU, TP={ff.get('true_peak_dbfs')} dBFS")
    add("ffprobe_master", fp.get("sample_rate") == SR and fp.get("channels") == 2
        and abs(float(fp.get("duration_s", 0)) - DURATION_S) < 0.01,
        f"ffprobe: {fp.get('codec')} {fp.get('sample_rate')} Hz {fp.get('channels')} ch ({fp.get('channel_layout')}), "
        f"dur={fp.get('duration_s')} s, {fp.get('bit_rate_kbps')} kbps, {fp.get('size_bytes')} bytes")

    # voices: all 72 placed at exact start_s, in the right stem, never concatenated.
    # Timing proof: the cross-correlation of each original mono WAV with the stem segment at
    # start_s peaks at exactly lag 0 samples inside a +/-50 ms search window, the 10 ms RMS
    # envelope correlates > 0.95 and the waveform correlates > 0.95 (the common master gain
    # curve, which includes the peak limiter, scales each stem identically, so the stems sum
    # to the master).  The other voice stem must be uncorrelated (< 0.2).
    stem_of = {"dialogue": arr["dialogue"], "narration": arr["narration"]}
    worst_corr, worst_env, worst_id = 1.0, 1.0, ""
    worst_lag_abs, lag_id = 0, ""
    n_ok, n_lines = 0, 0
    for shot in tl["shots"]:
        for l in shot["lines"]:
            n_lines += 1
            v, vsr = sf.read(str(VOICES / f"{l['id']}.wav"), dtype="float32", always_2d=True)
            mono = v[:, 0] / max(1e-9, float(np.abs(v[:, 0]).max()))
            want = "narration" if l["speaker"] == "narrator_vo" else "dialogue"
            i0 = int(round(l["start_s"] * SR))
            seg = stem_of[want][i0:i0 + len(mono)].mean(axis=1)
            other = stem_of["dialogue" if want == "narration" else "narration"][i0:i0 + len(mono)].mean(axis=1)
            if len(seg) != len(mono) or len(mono) == 0:
                continue
            c1 = float(np.corrcoef(mono, seg)[0, 1]) if np.std(seg) > 1e-9 else 0.0
            c2 = float(np.corrcoef(mono, other)[0, 1]) if np.std(other) > 1e-9 else 0.0
            lag, _ = _best_lag(mono, seg)
            em, es = _envelope(mono), _envelope(seg)
            ec = float(np.corrcoef(em, es)[0, 1]) if len(em) > 2 and np.std(es) > 1e-12 else 0.0
            if c1 < worst_corr:
                worst_corr, worst_id = c1, l["id"]
            if ec < worst_env:
                worst_env = ec
            if abs(lag) > worst_lag_abs:
                worst_lag_abs, lag_id = abs(lag), l["id"]
            if lag == 0 and c1 > 0.95 and ec > 0.95 and abs(c2) < 0.2:
                n_ok += 1
    add("voices_placed_72", n_ok == 72 and n_lines == 72,
        f"{n_ok}/{n_lines} voice WAVs found at exact timeline start_s in the right stem "
        f"(cross-correlation peak at lag 0 for all; worst |lag| {worst_lag_abs} samples"
        f"{' ' + lag_id if lag_id else ''}; worst waveform corr {worst_corr:.4f} on {worst_id}; "
        f"worst 10 ms envelope corr {worst_env:.4f}; thresholds >0.95 and lag 0 in +/-50 ms); "
        f"linear placement, not concatenation")
    add("voice_stems_roles",
        _rms_db(arr["dialogue"]) > -45 and _rms_db(arr["narration"]) > -45,
        f"dialogue RMS {_rms_db(arr['dialogue'])} dBFS, narration RMS {_rms_db(arr['narration'])} dBFS")

    # silence rules
    wins = silence_windows(tl)
    sw = {k: [round(v[0] / SR, 4), round(v[1] / SR, 4)] for k, v in wins.items()}

    def peak_in(names, key):
        a, b = wins[key]
        return max(float(np.max(np.abs(arr[n][a:b]))) if b > a else 0.0 for n in names)

    p = peak_in(("dialogue", "narration", "music", "sfx"), "S01_05_pre_line")
    add("silence_S01_05_pre_line", p < 1e-6,
        f"[{sw['S01_05_pre_line'][0]}, {sw['S01_05_pre_line'][1]}) dialogue/narration/music/sfx peak={p:.3e} "
        f"(ambience fire continues; voice WAV has a 0.439 s lead-in inside the file that is preserved)")
    p = peak_in(("music", "sfx"), "S04_05_no_music_after")
    add("silence_S04_05_no_music_after", p < 1e-6,
        f"[{sw['S04_05_no_music_after'][0]}, {sw['S04_05_no_music_after'][1]}) music/sfx peak={p:.3e} "
        f"(1.5 s after S04_05_L3)")
    p = peak_in(("dialogue", "narration", "music", "ambience", "sfx", "master"), "S08_pre_impact_total_silence")
    add("silence_S08_pre_impact_total_silence", p < 1e-6,
        f"[{sw['S08_pre_impact_total_silence'][0]}, {sw['S08_pre_impact_total_silence'][1]}) ALL stems + master "
        f"peak={p:.3e}; impact at {sw['S08_pre_impact_total_silence'][1]} s")
    p = peak_in(("dialogue", "narration", "sfx"), "S10_03_after_plea")
    add("silence_S10_03_after_plea", p < 1e-6,
        f"[{sw['S10_03_after_plea'][0]}, {sw['S10_03_after_plea'][1]}) speech/sfx peak={p:.3e} "
        f"(music may continue low)")

    # ducking: configured depth + measured speech/music gap per line
    env = speech_duck_envelope(tl)
    active_frac = float((env > 0.95).mean())
    gaps = []
    for lid, l in lines.items():
        a, b = l["start_s"], l["end_s"]
        sp = _seg(arr["dialogue"], a, b) + _seg(arr["narration"], a, b)
        mu = _seg(arr["music"], a, b)
        if sp.size and mu.size:
            gaps.append(_rms_db(sp) - _rms_db(mu))
    gaps_sorted = sorted(gaps)
    med_gap = gaps_sorted[len(gaps_sorted) // 2] if gaps_sorted else 0.0
    min_gap = gaps_sorted[0] if gaps_sorted else 0.0
    add("ducking_configured_8_10_db", 8.0 <= DUCK_DEPTH_DB <= 10.0,
        f"sidechain music duck depth = {DUCK_DEPTH_DB} dB (target 8-10 dB), attack {DUCK_ATTACK_S}s / release {DUCK_RELEASE_S}s, "
        f"ambience duck {AMB_DUCK_DB} dB; envelope active fraction {active_frac:.3f}")
    add("ducking_measured_speech_over_music", med_gap >= 8.0,
        f"per-line speech RMS minus music RMS: median {med_gap:.2f} dB, min {min_gap:.2f} dB over {len(gaps)} lines")

    # 19 SFX cues present with energy inside their windows
    plan = sc.make_sfx_plan(tl)
    cue_rows = []
    for c in plan:
        seg = _seg(arr["sfx"], c["t0"], c["t1"])
        cue_rows.append({**c, "rms_dbfs": _rms_db(seg), "peak_dbfs": _db(np.max(np.abs(seg)) if seg.size else 0.0)})
    good_cues = sum(1 for r in cue_rows if r["peak_dbfs"] > -30.0 and r["rms_dbfs"] > -55.0)
    add("sfx_19_cues", len(plan) == 19 and good_cues == 19,
        f"{good_cues}/{len(plan)} planned SFX cues have energy in their shot windows "
        f"(peak > -30 dBFS, RMS > -55 dBFS)")
    add("sfx_targets_windows", all(r["t0"] >= 0 and r["t1"] <= DURATION_S and r["t1"] > r["t0"] for r in cue_rows),
        "all cue windows inside the 448.033333 s timeline")

    # stems sum to master (PCM16 rounding only)
    ssum = arr["dialogue"] + arr["narration"] + arr["music"] + arr["ambience"] + arr["sfx"]
    diff = np.abs(ssum - arr["master"])
    add("stems_sum_to_master", float(diff.max()) <= 3.0 / 32768.0 + 1e-6,
        f"max |sum(stems) - master| = {float(diff.max()):.7f} ({_db(float(diff.max()))} dBFS); "
        f"PCM16 quantisation step is {1 / 32768:.7f}")
    del ssum, diff

    # scene-by-scene energy table (also proves score/ambience cover all 12 scenes and respects key rules)
    scene_rows = {}
    for sid, s in scenes.items():
        a, b = s["start_s"], s["start_s"] + s["duration_s"]
        b = min(b, DURATION_S)
        scene_rows[sid] = {"start_s": a, "end_s": round(b, 4),
                           "music_rms_dbfs": _rms_db(_seg(arr["music"], a, b)),
                           "music_peak_dbfs": _db(np.max(np.abs(_seg(arr["music"], a, b)))),
                           "ambience_rms_dbfs": _rms_db(_seg(arr["ambience"], a, b)),
                           "ambience_peak_dbfs": _db(np.max(np.abs(_seg(arr["ambience"], a, b)))),
                           "sfx_rms_dbfs": _rms_db(_seg(arr["sfx"], a, b)),
                           "speech_rms_dbfs": _rms_db(_seg(arr["dialogue"], a, b) + _seg(arr["narration"], a, b))}
    music_scenes = [sid for sid, r in scene_rows.items() if r["music_peak_dbfs"] > -45.0]
    amb_scenes = [sid for sid, r in scene_rows.items() if r["ambience_peak_dbfs"] > -45.0]
    add("score_in_all_12_scenes", len(music_scenes) == 12,
        f"music peak > -45 dBFS in {len(music_scenes)}/12 scenes: {', '.join(music_scenes)}")
    add("ambience_except_brand_intro", sorted(amb_scenes) == sorted(k for k in scenes if k != "S02"),
        f"ambience present in {len(amb_scenes)}/12 scenes (silent in S02 brand intro): {', '.join(amb_scenes)}")
    add("s02_brand_intro_silent_bed", scene_rows["S02"]["ambience_peak_dbfs"] < -100.0
        and scene_rows["S02"]["sfx_rms_dbfs"] < -45.0,
        f"S02 ambience peak {scene_rows['S02']['ambience_peak_dbfs']} dBFS, sfx RMS {scene_rows['S02']['sfx_rms_dbfs']} dBFS, "
        f"music RMS {scene_rows['S02']['music_rms_dbfs']} dBFS")
    # S09: no score under the hail (first 20 s), music enters with bansuri phrase 1
    s9 = scenes["S09"]
    pre_m = _seg(arr["music"], s9["start_s"], s9["start_s"] + 20.0)
    add("s09_no_music_under_hail", float(np.max(np.abs(pre_m))) < 1e-6,
        f"S09 first 20.0 s music peak = {float(np.max(np.abs(pre_m))):.3e}; first bansuri phrase at "
        f"{round(s9['start_s'] + 20.6, 3)} s")
    # S04 bassoon accent near 'मटन'
    l2 = lines["S04_02_L2"]
    pos = l2["text"].find("मटन")
    frac = pos / max(1, len(l2["text"]))
    tm = l2["start_s"] + frac * l2["duration_s"]
    seg = _seg(arr["music"], tm, tm + 2.0)
    add("s04_bassoon_on_matn", _rms_db(seg) > -40.0,
        f"S04_02_L2 'मटन' at char {pos}/{len(l2['text'])} -> {tm:.2f} s; music RMS in [{tm:.2f},{tm + 2:.2f}) = {_rms_db(seg)} dBFS")
    # S12 ending: music still ringing at the last frame
    tail = _seg(arr["music"], DURATION_S - 1.0, DURATION_S)
    add("s12_music_to_end", _rms_db(tail) > -45.0, f"last 1.0 s music RMS {_rms_db(tail)} dBFS (ring-out, not cut)")

    measurements = {
        "files": fmts,
        "master_measure": mm,
        "ffmpeg_ebur128": ff,
        "ffprobe": fp,
        "scene_energy": scene_rows,
        "sfx_cues_measured": cue_rows,
        "ducking": {"configured_depth_db": DUCK_DEPTH_DB, "measured_median_gap_db": round(med_gap, 2),
                    "measured_min_gap_db": round(min_gap, 2)},
        "voice_placement": {"placed": n_ok, "worst_correlation": round(worst_corr, 5),
                            "worst_envelope_correlation": round(worst_env, 5),
                            "worst_abs_lag_samples": worst_lag_abs, "worst_line": worst_id},
        "stem_stats": {name: measure_array(arr[name], with_tp=False)
                       for name in ("dialogue", "narration", "music", "ambience", "sfx")},
        "human_listening": "NOT RUN - not claimed as verified",
    }
    return {"checks": checks, "measurements": measurements}


def _print_checks(checks):
    for c in checks:
        print("  [%s] %-40s %s" % ("PASS" if c["pass"] else "FAIL", c["id"], c["detail"]), flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Episode 04 soundtrack: build and validate (no video).")
    ap.add_argument("--build", action="store_true", help="synthesise/mix/master and write the 6 WAVs, then report")
    ap.add_argument("--check", action="store_true", help="validate the 6 WAVs already on disk")
    args = ap.parse_args(argv)
    if not args.build and not args.check:
        ap.print_help()
        return 2
    rc = 0
    if args.build:
        rep = build_all()
        rc = 0 if rep.get("overall_pass") else 1
    elif args.check:
        tl = load_timeline()
        res = check_audio(tl)
        checks = res["checks"]
        _print_checks(checks)
        ok = all(c["pass"] for c in checks)
        # refresh the report's check blocks without touching the build-time notes
        if REPORT_PATH.exists():
            rep = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
            rep["checks"] = checks
            rep["measurements"] = res["measurements"]
            rep["overall_pass"] = ok
            dump_json(REPORT_PATH, rep)
        print("[audio] overall:", "PASS" if ok else "FAIL", flush=True)
        rc = 0 if ok else 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
