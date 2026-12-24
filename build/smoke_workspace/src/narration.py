import re
import shutil
import tempfile
from array import array
from pathlib import Path

from audio import SAMPLE_RATE, finite, load_wav, save_wav
from cache import hash_data
from tts import PROVIDERS, Espeak

LANGUAGES = Espeak.languages
OPTIONS = {"language", "speed", "pitch", "provider", "voice", "segment", "pause"}


def validate_narration(text, language="english", speed=150, pitch=50, *,
                       provider="espeak-ng", voice="default", segment=False, pause=0):
    if not isinstance(text, str) or not text.strip() or len(text) > 10000:
        raise ValueError("Expected 1–10000 characters of narration")
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise ValueError("Unknown TTS provider")
    if not isinstance(language, str) or language not in PROVIDERS[provider].languages:
        raise ValueError("Unsupported language for provider")
    if voice not in ("default", "female", "male") and not (
        provider == "kokoro"
        and voice in PROVIDERS[provider].voice_ids[language]
    ):
        raise ValueError("Invalid voice")
    if type(speed) is not int or not 80 <= speed <= 250:
        raise ValueError("Invalid speech speed")
    if type(pitch) is not int or not 0 <= pitch <= 99 or (provider == "kokoro" and pitch != 50):
        raise ValueError("Pitch must be 0–99 for eSpeak or 50 for Kokoro")
    if type(segment) is not bool or not finite(pause) or not 0 <= pause <= 10:
        raise ValueError("Expected boolean segment and pause of 0–10 seconds")


def generate_narration(text, output, language="english", speed=150, pitch=50, *,
                       provider="espeak-ng", voice="default", segment=False,
                       pause=0, cache_dir=None):
    settings = dict(language=language, speed=speed, pitch=pitch, provider=provider,
                    voice=voice, segment=segment, pause=pause)
    validate_narration(text, **settings)
    for tool in (["espeak-ng", "ffmpeg"] if provider == "espeak-ng" else ["ffmpeg"]):
        if shutil.which(tool) is None:
            raise RuntimeError(f"{tool} is not installed")

    engine = PROVIDERS[provider]
    cached = None
    if cache_dir is not None:
        # Gain aur start time badalne par dobara speech nahi banani hai.
        key = hash_data([1, text, settings, engine.identity()])
        cached = Path(cache_dir) / (key + ".wav")
        if cached.is_file():
            try:
                samples = load_wav(cached, max_samples=300 * SAMPLE_RATE)
                if any(samples):
                    return dict(save_wav(samples, output), engine=provider,
                                cache_hit=True, **settings)
            except ValueError:
                pass

    parts = [text]
    if segment or pause:
        parts = re.split(r"(?<=[.!?।])\s+|\n+", text.strip())
    samples = array("h")
    for part in parts:
        if not part.strip():
            continue
        if samples:
            samples.extend(array("h", [0]) * round(pause * SAMPLE_RATE))
        samples.extend(engine.synthesize(part, language, voice, speed, pitch))
        if len(samples) > 300 * SAMPLE_RATE:
            raise ValueError("Narration exceeds 300 seconds")
    if not any(samples):
        raise RuntimeError("Narration is silent")
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cached.parent) as temp:
            pending = Path(temp) / "speech.wav"
            save_wav(samples, pending)
            pending.replace(cached)
    return dict(save_wav(samples, output), engine=provider, cache_hit=False, **settings)
