from pathlib import Path
from tempfile import TemporaryDirectory

from audio import (SAMPLE_RATE, duck_music, finite, generate_tone, load_wav,
                   mix_float, mix_tracks, save_wav, validate_ducking, validate_tone)
from narration import generate_narration, validate_narration


def validate_audio(audio, directory):
    if not isinstance(audio, dict) or audio.keys() - {"tracks", "ducking"}:
        raise ValueError("Invalid audio settings")
    tracks = audio.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        raise ValueError("Expected nonempty audio.tracks")

    duck = audio.get("ducking", {})
    if duck is not False:
        if not isinstance(duck, dict) or duck.keys() - {
            "duck_gain", "attack", "release", "threshold"
        }:
            raise ValueError("Invalid ducking settings")
        validate_ducking(**duck)

    for track in tracks:
        if not isinstance(track, dict) or track.get("role") not in (
            "music", "narration", "sfx"
        ):
            raise ValueError("Invalid audio track role")
        start, gain = track.get("start", 0), track.get("gain", 1)
        if not finite(start) or start < 0 or not finite(gain) or not 0 <= gain <= 2:
            raise ValueError("Invalid audio start or gain")

        # Har track ka sirf ek source hona chahiye.
        fields = track.keys() - {"role", "gain", "start"}
        if fields == {"wav"}:
            name = track["wav"]
            if not isinstance(name, str) or not name.lower().endswith(".wav"):
                raise ValueError("Expected a WAV filename")
            path = directory / name
            if not path.is_file() or not load_wav(path, max_samples=1):
                raise ValueError(f"Missing or empty WAV: {path}")
        elif fields == {"tone"} and track["role"] != "narration":
            tone = track["tone"]
            if not isinstance(tone, dict) or tone.keys() - {
                "frequency", "duration", "volume", "fade"
            }:
                raise ValueError("Invalid tone settings")
            validate_tone(**tone)
        elif (track["role"] == "narration" and "text" in fields
              and fields <= {"text", "language", "speed", "pitch"}):
            validate_narration(**{key: track[key] for key in fields})
        else:
            raise ValueError("Invalid audio source or unexpected track field")


def render_audio(audio, directory, duration, output):
    with TemporaryDirectory(prefix="ams_voice_") as temp:
        voice = Path(temp) / "voice.wav"

        # Ek baar mein ek source padho, taaki RAM kam lage.
        def tracks(roles):
            for track in audio["tracks"]:
                start = track.get("start", 0)
                gain = track.get("gain", 1)
                if track["role"] not in roles or start >= duration or gain == 0:
                    continue
                if "tone" in track:
                    samples = generate_tone(**track["tone"])
                else:
                    if "wav" in track:
                        path = directory / track["wav"]
                    else:
                        options = {k: track[k] for k in ("language", "speed", "pitch")
                                   if k in track}
                        generate_narration(track["text"], voice, **options)
                        path = voice
                    samples = load_wav(path, max_samples=round(duration * SAMPLE_RATE))
                yield {"samples": samples, "start": start, "gain": gain}

        roles = {track["role"] for track in audio["tracks"]}
        duck = audio.get("ducking", {})
        if duck is not False and {"music", "narration"} <= roles:
            # Offset lagane ke baad hi speech detect karo. SFX ko duck nahi karna.
            narration = mix_float(tracks({"narration"}), duration)
            music = mix_float(tracks({"music"}), duration)
            lowered = duck_music(music, narration, **duck)
            del music

            def combined():
                yield {"samples": narration}
                yield {"samples": lowered}
                yield from tracks({"sfx"})

            sources = combined()
        else:
            sources = tracks(roles)
        save_wav(mix_tracks(sources, duration), output)
