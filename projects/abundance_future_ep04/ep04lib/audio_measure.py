"""Loudness / true-peak measurement for Episode 04 (no video, no engine mixer).

Implements ITU-R BS.1770-4 integrated loudness (K-weighting, 400 ms blocks,
75 % overlap, -70 LUFS absolute gate and -10 LU relative gate) and a 4x
oversampled true-peak estimate at 48 kHz.  ffmpeg ``ebur128=peak=true`` is
used as an independent cross-check when available.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000


def to_db(x):
    x = np.asarray(x, dtype=np.float64)
    return 20.0 * np.log10(np.maximum(x, 1e-12))


def k_weight(x: np.ndarray, sr: int = SR) -> np.ndarray:
    """K-weighting for 48 kHz (scipy lfilter, exact to double precision)."""
    if sr != 48000:
        raise ValueError("K-weighting coefficients in this helper are for 48 kHz only")
    b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
    a1 = np.array([1.0, -1.69065929318241, 0.73248077421585])
    b2 = np.array([1.0, -2.0, 1.0])
    a2 = np.array([1.0, -1.99004745483398, 0.99007225036621])
    y = signal.lfilter(b1, a1, x)
    y = signal.lfilter(b2, a2, y)
    return y


def integrated_lufs_array(x: np.ndarray, sr: int = SR) -> dict:
    """BS.1770-4 integrated loudness of ``x`` shaped (n,) or (n, ch)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    n, ch = x.shape
    block = int(round(0.4 * sr))
    hop = int(round(0.1 * sr))
    if n < block:
        return {"integrated_lufs": None, "lra_lu": None, "blocks": 0}
    # per-channel block mean-square of K-weighted signal
    ms = np.zeros((1 + (n - block) // hop, ch), dtype=np.float64)
    for c in range(ch):
        y = np.empty(n, dtype=np.float64)
        # chunked filtering keeps memory bounded for long files
        CH = 1 << 20
        zi = None
        for i in range(0, n, CH):
            seg = x[i:i + CH, c].astype(np.float64)
            # k_weight applies two lfilter calls; carry state across chunks for each
            b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
            a1 = np.array([1.0, -1.69065929318241, 0.73248077421585])
            b2 = np.array([1.0, -2.0, 1.0])
            a2 = np.array([1.0, -1.99004745483398, 0.99007225036621])
            if zi is None:
                zi1 = signal.lfilter_zi(b1, a1) * 0.0
                zi2 = signal.lfilter_zi(b2, a2) * 0.0
            y1, zi1 = signal.lfilter(b1, a1, seg, zi=zi1)
            y2, zi2 = signal.lfilter(b2, a2, y1, zi=zi2)
            y[i:i + CH] = y2
        # block mean squares via cumulative sum
        sq = np.concatenate(([0.0], np.cumsum(y * y)))
        starts = np.arange(ms.shape[0]) * hop
        ms[:, c] = (sq[starts + block] - sq[starts]) / block
    # channel weights: L=R=1.0 (stereo)
    power = ms.sum(axis=1) if ch == 2 else ms[:, 0]
    lufs = -0.691 + 10.0 * np.log10(np.maximum(power, 1e-20))
    abs_gate = lufs > -70.0
    if not abs_gate.any():
        return {"integrated_lufs": None, "lra_lu": None, "blocks": int(ms.shape[0])}
    rel_thresh = -0.691 + 10.0 * np.log10(np.mean(power[abs_gate])) - 10.0
    gate = abs_gate & (lufs > rel_thresh)
    integrated = -0.691 + 10.0 * np.log10(np.mean(power[gate]))
    # loudness range (EBU Tech 3342): 3 s blocks, 66 % overlap, abs -70, rel -20
    lra = _lra_from_blocks(x, sr)
    return {"integrated_lufs": float(integrated), "lra_lu": lra, "blocks": int(ms.shape[0]),
            "true_peak_note": None}


def _lra_from_blocks(x: np.ndarray, sr: int = SR) -> float | None:
    """Approximate EBU Tech 3342 loudness range from 3 s K-weighted blocks."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    n, ch = x.shape
    block, hop = int(3.0 * sr), int(1.0 * sr)
    if n < block:
        return None
    nb = 1 + (n - block) // hop
    p = np.zeros(nb, dtype=np.float64)
    for c in range(ch):
        y = k_weight(x[:, c], sr)
        sq = np.concatenate(([0.0], np.cumsum(y * y)))
        starts = np.arange(nb) * hop
        p += (sq[starts + block] - sq[starts]) / block
    l = -0.691 + 10.0 * np.log10(np.maximum(p, 1e-20))
    keep = l > -70.0
    if keep.sum() < 2:
        return 0.0
    rel = -0.691 + 10.0 * np.log10(np.mean(p[keep])) - 20.0
    keep &= l > rel
    vals = np.sort(l[keep])
    if len(vals) < 2:
        return 0.0
    lo = vals[int(round(0.10 * (len(vals) - 1)))]
    hi = vals[int(round(0.95 * (len(vals) - 1)))]
    return float(hi - lo)


def true_peak(x: np.ndarray, sr: int = SR, oversample: int = 4, chunk: int = 1 << 19,
              overlap: int = 4096) -> float:
    """4x oversampled true-peak (linear) of x shaped (n, ch)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    n, ch = x.shape
    peak = 0.0
    for c in range(ch):
        for a in range(0, n, chunk):
            b = min(n, a + chunk)
            aa = max(0, a - overlap)
            bb = min(n, b + overlap)
            up = signal.resample_poly(x[aa:bb, c].astype(np.float64), oversample, 1)
            head = (a - aa) * oversample
            tail = head + (b - a) * oversample
            seg = up[head:tail]
            if seg.size:
                peak = max(peak, float(np.abs(seg).max()))
    return peak


def measure_array(x: np.ndarray, sr: int = SR, with_tp: bool = True) -> dict:
    """Loudness / peak / RMS summary.  ``with_tp=False`` skips the 4x oversampled true
    peak (the slow part) for callers that only need sample peak and LUFS."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    res = integrated_lufs_array(x, sr)
    lufs = res["integrated_lufs"]
    sp = float(np.abs(x).max()) if x.size else 0.0
    out = {
        "integrated_lufs": None if lufs is None else round(float(lufs), 2),
        "sample_peak_dbfs": round(float(to_db(sp)), 2),
        "rms_dbfs": round(float(to_db(np.sqrt(np.mean(x.astype(np.float64) ** 2)))), 2),
        "lra_lu": res["lra_lu"],
    }
    if with_tp:
        tp = true_peak(x, sr)
        out["true_peak_dbtp"] = round(float(to_db(tp)), 2)
        out["true_peak_dbfs"] = round(float(to_db(tp)), 2)
    return out


def measure_file(path, sr: int = SR, load=True) -> dict:
    path = Path(path)
    info = sf.info(str(path))
    out = {"path": str(path), "duration_s": info.frames / info.samplerate,
           "samples": info.frames, "sample_rate": info.samplerate, "channels": info.channels,
           "format": info.format, "subtype": info.subtype}
    if load:
        x, rs = sf.read(str(path), dtype="float32", always_2d=True)
        if rs != sr:
            raise ValueError(f"unexpected sample rate {rs} in {path}")
        out.update(measure_array(x, rs))
        out["clipped_samples"] = int(np.sum(np.abs(x) >= 0.999))
        out["silent_tail_s"] = round(_silent_tail(x), 4)
    return out


def _silent_tail(x: np.ndarray, thresh_db: float = -80.0) -> float:
    thr = 10 ** (thresh_db / 20.0)
    a = np.abs(x).max(axis=1)
    nz = np.flatnonzero(a > thr)
    if len(nz) == 0:
        return len(a) / SR
    return (len(a) - 1 - nz[-1]) / SR


def ffmpeg_ebur128(path, ffmpeg="ffmpeg") -> dict:
    """Independent measurement via ffmpeg ebur128=peak=true (audio only)."""
    if not shutil.which(ffmpeg):
        return {"error": "ffmpeg not found"}
    res = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
                          "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt = res.stderr or ""
    # Summary block is at the end; grab the last occurrences
    i_m = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", txt)
    lra_m = re.findall(r"LRA:\s+(-?[\d.]+)\s+LU", txt)
    tp_m = re.findall(r"Peak:\s+(-?[\d.]+)\s+dBFS", txt)
    return {"integrated_lufs": float(i_m[-1]) if i_m else None,
            "lra_lu": float(lra_m[-1]) if lra_m else None,
            "true_peak_dbfs": float(tp_m[-1]) if tp_m else None,
            "returncode": res.returncode}


def ffprobe_audio(path, ffprobe="ffprobe") -> dict:
    if not shutil.which(ffprobe):
        return {"error": "ffprobe not found"}
    res = subprocess.run([ffprobe, "-v", "error", "-show_format", "-show_streams", "-select_streams", "a",
                          "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8",
                         errors="replace")
    if res.returncode != 0:
        return {"error": (res.stderr or "")[-300:]}
    data = json.loads(res.stdout or "{}")
    fmt = data.get("format", {})
    st = (data.get("streams") or [{}])[0]
    return {"duration_s": round(float(fmt.get("duration", 0)), 4),
            "codec": st.get("codec_name"), "sample_rate": int(st.get("sample_rate", 0)),
            "channels": st.get("channels"), "channel_layout": st.get("channel_layout"),
            "bit_rate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000.0, 1),
            "size_bytes": int(fmt.get("size", 0))}
