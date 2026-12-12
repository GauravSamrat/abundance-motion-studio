
import math
import wave
import sys

from array import array
from pathlib import Path


# Ek second ki sound ko 48000 samples mein divide karenge.
# Isse audio ki timing aur quality maintain rahegi.
SAMPLE_RATE = 48000


def generate_tone(
    frequency=440,
    duration=1,
    volume=0.3,
    fade=0.05
):

    # Galat inputs ko pehle hi reject karna zaroori hai.
    if not 0 < frequency < SAMPLE_RATE / 2:
        raise ValueError("Invalid frequency")

    if not 0 < duration <= 300:
        raise ValueError("Invalid duration")

    if not 0 <= volume <= 1:
        raise ValueError("Invalid volume")

    if fade < 0:
        raise ValueError("Invalid fade")

    # Total samples = duration multiplied by sample rate.
    count = round(duration * SAMPLE_RATE)

    if count < 1:
        raise ValueError("Duration too short")

    # Fade ko sound ki aadhi duration se zyada nahi hone denge.
    fade_samples = min(
        round(fade * SAMPLE_RATE),
        count // 2
    )

    samples = array("h")

    for i in range(count):

        # Har sample ka exact time calculate karo.
        t = i / SAMPLE_RATE

        # Sine function ek smooth sound wave banata hai.
        signal = math.sin(
            2 * math.pi * frequency * t
        )

        envelope = 1.0

        # Fade-in aur fade-out sudden clicks ko kam karte hain.
        if fade_samples > 0:

            envelope = min(
                1.0,
                i / fade_samples,
                (count - 1 - i) / fade_samples
            )

        # Floating-point wave ko 16-bit PCM audio mein badlo.
        value = round(
            signal * volume * envelope * 32767
        )

        samples.append(value)

    return samples


def save_wav(samples, output):

    # WAV ek standard uncompressed audio format hai.
    output = Path(output)

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    pcm = array("h", samples)

    # WAV format little-endian bytes expect karta hai.
    if sys.byteorder != "little":
        pcm.byteswap()

    with wave.open(str(output), "wb") as audio:

        audio.setnchannels(1)   # Mono audio
        audio.setsampwidth(2)   # 16-bit samples
        audio.setframerate(SAMPLE_RATE)

        audio.writeframes(pcm.tobytes())

    return {
        "output": str(output),
        "samples": len(samples),
        "duration": len(samples) / SAMPLE_RATE,
        "sample_rate": SAMPLE_RATE
    }


def load_wav(path):

    # WAV file se existing audio samples read karo.
    # Abhi sirf mono, 16-bit, 48000 Hz audio support karenge.

    with wave.open(str(path), "rb") as audio:

        if (
            audio.getnchannels() != 1
            or audio.getsampwidth() != 2
            or audio.getframerate() != SAMPLE_RATE
            or audio.getcomptype() != "NONE"
        ):
            raise ValueError("Unsupported WAV format")

        samples = array("h")

        samples.frombytes(
            audio.readframes(audio.getnframes())
        )

    # Computer ka byte order alag ho sakta hai.
    if sys.byteorder != "little":
        samples.byteswap()

    return samples


def mix_tracks(tracks, duration):

    # Final soundtrack ki length pehle decide karenge.
    # Duration ko limit karna RAM usage control karta hai.

    if not 0 < duration <= 300:
        raise ValueError("Invalid mix duration")

    count = round(duration * SAMPLE_RATE)

    if count < 1:
        raise ValueError("Duration too short")

    # Silent timeline banao.
    # Float array mixing ke waqt overflow se bachata hai.
    mixed = array("f", [0.0]) * count

    for track in tracks:

        samples = track["samples"]
        start = track.get("start", 0)
        gain = track.get("gain", 1)

        # Start batata hai audio kab shuru hogi.
        # Gain batata hai audio kitni loud hogi.

        if not math.isfinite(start) or start < 0:
            raise ValueError("Invalid track start")

        if not math.isfinite(gain) or not 0 <= gain <= 2:
            raise ValueError("Invalid gain")

        offset = round(start * SAMPLE_RATE)

        # Final timeline ke bahar audio nahi jane denge.
        available = max(0, count - offset)
        length = min(len(samples), available)

        for i in range(length):

            # Same time par chal rahi waves ko add karo.
            mixed[offset + i] += samples[i] * gain

    # Multiple loud sounds add hone se clipping ho sakti hai.
    # Peak check karke zarurat padne par volume kam karenge.

    peak = max(abs(value) for value in mixed)

    scale = 1.0

    if peak > 32767:
        scale = 32767 / peak

    # Final audio ko wapas 16-bit PCM samples mein badlo.
    return array(
        "h",
        (
            max(-32768, min(32767, round(value * scale)))
            for value in mixed
        )
    )


def duck_music(
    music,
    narration,
    duck_gain=0.25,
    threshold=0.015,
    attack=0.08,
    release=0.35
):
    # Invalid settings ko reject karo.
    if not 0 <= duck_gain <= 1:
        raise ValueError("Invalid duck gain")

    if not 0 < threshold <= 1:
        raise ValueError("Invalid threshold")

    if not all(
        math.isfinite(v) and v > 0
        for v in [attack, release]
    ):
        raise ValueError("Invalid attack or release")

    # Har 20 milliseconds mein speech ki energy check karo.
    block_size = round(SAMPLE_RATE * 0.02)

    result = array("h")
    current_gain = 1.0

    for start in range(0, len(music), block_size):

        end = min(start + block_size, len(music))
        count = end - start

        voice = narration[start:end]

        # RMS batata hai ki narration kitni active hai.
        rms = math.sqrt(
            sum((v / 32768) ** 2 for v in voice)
            / count
        )

        # Speech ke waqt music ka volume kam karo.
        target = duck_gain if rms >= threshold else 1.0

        speed = attack if target < current_gain else release

        # Smooth volume change sudden audio jumps rokta hai.
        factor = math.exp(
            -count / (SAMPLE_RATE * speed)
        )

        next_gain = (
            target + (current_gain - target) * factor
        )

        for i in range(count):

            p = (i + 1) / count

            gain = current_gain + (
                next_gain - current_gain
            ) * p

            result.append(round(music[start + i] * gain))

        current_gain = next_gain

    return result
