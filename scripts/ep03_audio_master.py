"""Create 77s EP03 music / SFX stems for the new cue map.

Base music and SFX stems in projects/audio are 59s (old 59s cut). This module
extends the music to 77s and builds a fresh 77s SFX stem whose whooshes and
accents follow the new cuts: 0/6/14/24/33/40/48/60/69/77s.

No external dependencies beyond numpy + stdlib wave.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

SR = 48000
CUTS = [6.0, 14.0, 24.0, 33.0, 40.0, 48.0, 60.0, 69.0]
MUSIC_NAME = "ep03_music_bed_77.wav"
SFX_NAME = "ep03_sfx_stem_77.wav"


def _read_wav(path: Path) -> np.ndarray:
    import wave

    with wave.open(str(path), "rb") as w:
        if (w.getnchannels() != 1 or w.getsampwidth() != 2
                or w.getframerate() != SR or w.getcomptype() != "NONE"):
            raise ValueError(f"Expected 48kHz mono 16-bit WAV: {path}")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def _write_wav(path: Path, samples: np.ndarray) -> None:
    import wave

    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if peak > 0.97:
        samples = samples * (0.97 / peak)
    pcm = np.clip(np.round(samples * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _loop_extend(base: np.ndarray, count: int, xfade_s: float = 2.0) -> np.ndarray:
    """Loop base to count samples with an equal-power crossfade at the seam."""
    if len(base) >= count:
        return base[:count].copy()
    out = base.copy()
    xf = min(int(xfade_s * SR), len(base) // 3)
    while len(out) < count:
        if xf > 0:
            t = np.linspace(0.0, 1.0, xf, endpoint=False, dtype=np.float32)
            fade_in = np.sin(t * np.pi / 2)
            fade_out = np.cos(t * np.pi / 2)
            out[-xf:] = out[-xf:] * fade_out + base[:xf] * fade_in
            tail = base[xf:]
        else:
            tail = base
        need = count - len(out)
        out = np.concatenate([out, tail[:need]])
    return out[:count]


def _add(mix: np.ndarray, src: np.ndarray, start_s: float, gain: float) -> None:
    i0 = round(start_s * SR)
    if i0 < 0:
        src = src[-i0:]
        i0 = 0
    n = min(len(src), len(mix) - i0)
    if n > 0:
        mix[i0:i0 + n] += src[:n] * gain


def _fade_edges(a: np.ndarray, fade_in_s: float = 0.06,
                fade_out_s: float = 0.6) -> np.ndarray:
    out = a.copy()
    fi = min(len(out), int(fade_in_s * SR))
    fo = min(len(out), int(fade_out_s * SR))
    if fi:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def prepare_ep03_audio(audio_dir, base_audio_dir=None, total_duration: float = 77.0):
    """Write 77s _77.wav stems into audio_dir. Returns (music_path, sfx_path)."""
    audio_dir = Path(audio_dir)
    base_audio_dir = Path(base_audio_dir) if base_audio_dir else audio_dir
    audio_dir.mkdir(parents=True, exist_ok=True)
    count = int(round(total_duration * SR))
    music_out = audio_dir / MUSIC_NAME
    sfx_out = audio_dir / SFX_NAME

    # Cheap idempotence check (regenerate if missing or wrong length).
    def _right_length(path: Path) -> bool:
        if not path.is_file():
            return False
        import wave
        try:
            with wave.open(str(path), "rb") as w:
                return w.getnframes() == count and w.getframerate() == SR
        except Exception:
            return False

    if _right_length(music_out) and _right_length(sfx_out):
        return music_out, sfx_out

    base_music = _read_wav(base_audio_dir / "ep03_music_bed.wav")
    # Trim the old 59s fade-in/fade-out before looping, otherwise the seam
    # dips in volume when the faded tail crossfades into the faded intro.
    base_music = base_music[int(0.35 * SR):len(base_music) - int(1.50 * SR)]
    music = _fade_edges(_loop_extend(base_music, count, xfade_s=2.0),
                        fade_in_s=0.20, fade_out_s=1.20)
    _write_wav(music_out, music)

    # ---- Fresh 77s SFX stem on the new cues -------------------------------
    whoosh = _read_wav(base_audio_dir / "whoosh.wav")
    impact = _read_wav(base_audio_dir / "impact.wav")
    riser = _read_wav(base_audio_dir / "riser.wav")
    pulse = _read_wav(base_audio_dir / "digital_pulse.wav")

    sfx = np.zeros(count, dtype=np.float32)

    # Scene-cut sweeps (peak lands on the cut).
    for cut in CUTS:
        _add(sfx, whoosh, cut - 0.45, 0.62)

    # Opening + hero accents.
    _add(sfx, impact, 0.22, 0.34)          # open
    _add(sfx, impact, 2.55, 0.46)          # chip reveal / bounce
    _add(sfx, impact, 24.0 + 2.62, 0.58)   # diode junction hit
    _add(sfx, pulse, 24.0 + 2.70, 0.28)
    _add(sfx, impact, 40.0 + 1.80, 0.50)   # LED turns on
    _add(sfx, pulse, 40.0 + 1.88, 0.26)
    _add(sfx, impact, 48.0 + 3.00, 0.58)   # gate press
    _add(sfx, pulse, 48.0 + 3.08, 0.24)
    _add(sfx, impact, 69.0 + 3.88, 0.40)   # quiz card
    _add(sfx, impact, 69.0 + 5.94, 0.34)   # next tag

    # Build-ups.
    _add(sfx, riser, 44.6, 0.24)           # into transistor hero
    _add(sfx, riser, 65.4, 0.20)           # into quiz/next

    # Bit pulses when the digits pop in (scene 8 starts at 60s).
    for offset in (0.62, 0.92, 1.22, 1.52, 1.82, 2.12):
        _add(sfx, pulse, 60.0 + offset, 0.20)

    sfx = _fade_edges(sfx, fade_in_s=0.02, fade_out_s=0.25)
    peak = float(np.max(np.abs(sfx)))
    if peak > 0.88:
        sfx *= 0.88 / peak
    _write_wav(sfx_out, sfx)
    return music_out, sfx_out
