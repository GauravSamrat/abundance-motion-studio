"""Convert narration to the mixer's PCM format, with optional voice processing."""
import subprocess
import sys
from array import array

from audio import SAMPLE_RATE

# Pehle awaaz saaf karo, phir level set karo. Limiter hamesha last mein hai.
FILTERS = {
    "eq": "highpass=f=75,equalizer=f=3000:t=q:w=1:g=2",
    "compression": "acompressor=threshold=0.125:ratio=3:attack=10:release=120",
    "normalize": "loudnorm=I=-16:TP=-2:LRA=11",
    "limit": "alimiter=limit=0.89125:level=false:latency=true",
}


def validate_processing(settings):
    if (not isinstance(settings, dict) or settings.keys() - FILTERS.keys()
            or any(type(v) is not bool for v in settings.values())):
        raise ValueError("Expected boolean eq, compression, normalize or limit")


def decode_voice(path, settings=None, duration=300):
    if settings is None:
        settings = {}
    validate_processing(settings)
    chain = ["aformat=channel_layouts=mono", f"atrim=duration={duration}"]
    chain.extend(f for k, f in FILTERS.items() if k != "limit" and settings.get(k))
    # loudnorm ka output 192 kHz ho sakta hai. Limit se pehle 48 kHz par lao.
    chain.append(f"aresample={SAMPLE_RATE}")
    if settings.get("limit"):
        chain.append(FILTERS["limit"])
    result = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
        "-f", path.suffix[1:].lower(), "-i", str(path.resolve()), "-map", "0:a:0",
        "-af", ",".join(chain), "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-f", "s16le", "pipe:1"
    ], capture_output=True, timeout=300)
    if result.returncode or not result.stdout:
        raise ValueError(f"Cannot decode or process narration {path.name}: "
                         + result.stderr.decode(errors="replace")[:400])
    samples = array("h", result.stdout)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples
