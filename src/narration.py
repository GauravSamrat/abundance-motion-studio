import os
import shutil
import subprocess
import tempfile

from pathlib import Path
from audio import load_wav, save_wav, SAMPLE_RATE


# Language codes se correct pronunciation engine choose hoga.
LANGUAGES = {
    "english": "en",
    "hindi": "hi",
    "bengali": "bn"
}


def validate_narration(
    text,
    language="english",
    speed=150,
    pitch=50
):

    # Khali text aur invalid settings ko reject karo.
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Narration text is empty")

    if len(text) > 10000:
        raise ValueError("Narration text is too long")

    if not isinstance(language, str) or language not in LANGUAGES:
        raise ValueError("Unsupported language")

    if type(speed) is not int or not 80 <= speed <= 250:
        raise ValueError("Invalid speech speed")

    if type(pitch) is not int or not 0 <= pitch <= 99:
        raise ValueError("Invalid pitch")


def generate_narration(text, output, language="english", speed=150, pitch=50):
    validate_narration(text, language, speed, pitch)

    # External programs available hain ya nahi?
    for tool in ["espeak-ng", "ffmpeg"]:

        if shutil.which(tool) is None:
            raise RuntimeError(f"{tool} is not installed")

    output = Path(output)

    # Temporary files ka kaam khatam hone par
    # Python unhe automatically delete kar dega.
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        script = temp / "script.txt"
        raw = temp / "raw.wav"
        converted = temp / "converted.wav"

        # UTF-8 Hindi aur Bengali characters preserve karta hai.
        script.write_text(text, encoding="utf-8")

        # eSpeak text file ko spoken audio mein badalta hai.
        subprocess.run([
            "espeak-ng",
            "-v", LANGUAGES[language],
            "-s", str(speed),
            "-p", str(pitch),
            "-b", "1",
            "-f", str(script),
            "-w", str(raw)
        ], check=True, timeout=120, env={**os.environ, "XDG_CONFIG_HOME": str(temp)})

        # Audio mixer ko fixed format chahiye.
        # FFmpeg narration ko compatible WAV mein convert karega.
        subprocess.run([
            "ffmpeg",
            "-y",
            "-loglevel", "error",
            "-i", str(raw),
            "-ar", str(SAMPLE_RATE),
            "-ac", "1",
            "-c:a", "pcm_s16le",
            str(converted)
        ], check=True, timeout=120)

        samples = load_wav(converted)

        if not samples or not any(samples):
            raise RuntimeError("Narration is silent")

        # Verified audio ko final location par save karo.
        report = save_wav(samples, output)

    report.update({
        "engine": "espeak-ng",
        "language": language,
        "speed": speed,
        "pitch": pitch
    })

    return report
