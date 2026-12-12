
import subprocess
import shutil
import tempfile
import uuid

from pathlib import Path
from fractions import Fraction
from encoder import probe_video
from audio import SAMPLE_RATE


def video_stream(path):

    # FFprobe se video ki actual information nikalo.
    metadata = probe_video(path)

    return next(
        s for s in metadata["streams"]
        if s["codec_type"] == "video"
    )


def stream_duration(stream):

    # Fraction exact timing calculate karta hai.
    # Float rounding ki wajah se timing errors ho sakte hain.
    return (
        int(stream["duration_ts"])
        * Fraction(stream["time_base"])
    )


def mux_audio(video_path, audio_path, output):

    video_path = Path(video_path).resolve()
    audio_path = Path(audio_path).resolve()
    output = Path(output).resolve()

    # Original video aur audio ko overwrite hone se bachao.
    if output in (video_path, audio_path):
        raise ValueError("Output must be a different file")

    if output.suffix.lower() != ".mp4":
        raise ValueError("Output must be MP4")

    original = video_stream(video_path)

    duration = stream_duration(original)

    # Video duration ke hisaab se exact audio length nikalo.
    sample_count = round(duration * SAMPLE_RATE)

    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as temp:

        temporary = Path(temp) / "final.mp4"

        # Audio chhoti hai to silence add karo.
        # Audio lambi hai to video ke end par trim karo.
        audio_filter = (
            f"aresample={SAMPLE_RATE},"
            f"apad,atrim=end_sample={sample_count},"
            "asetpts=N/SR/TB"
        )

        subprocess.run([
            "ffmpeg", "-y",
            "-loglevel", "error",
            "-i", str(video_path),
            "-i", str(audio_path),

            # Pehli file se video, doosri se audio lo.
            "-map", "0:v:0",
            "-map", "1:a:0",

            # Video ko re-encode mat karo.
            "-c:v", "copy",

            # Audio ko widely supported AAC format mein badlo.
            "-af", audio_filter,
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", str(SAMPLE_RATE),
            "-ac", "1",

            # Internet playback ko improve karta hai.
            "-movflags", "+faststart",

            str(temporary)

        ], check=True, timeout=300)

        # Final video publish karne se pehle verify karo.
        metadata = probe_video(temporary)

        video = next(
            s for s in metadata["streams"]
            if s["codec_type"] == "video"
        )

        audio = next(
            s for s in metadata["streams"]
            if s["codec_type"] == "audio"
        )

        audio_duration = stream_duration(audio)

        checks = {
            "video_frames": (
                video["nb_frames"] == original["nb_frames"]
            ),
            "video_duration": (
                stream_duration(video) == duration
            ),
            "resolution": (
                video["width"] == original["width"]
                and video["height"] == original["height"]
            ),
            "fps": (
                Fraction(video["avg_frame_rate"])
                == Fraction(original["avg_frame_rate"])
            ),
            "audio_codec": audio["codec_name"] == "aac",
            "sample_rate": int(audio["sample_rate"]) == SAMPLE_RATE,

            # AAC encoding mein minor timing difference
            # possible hai. Maximum 50 ms tolerance rakho.
            "audio_sync": abs(
                float(audio_duration - duration)
            ) <= 0.05,

            "audio_start": abs(
                float(audio["start_time"])
            ) <= 0.002
        }

        if not all(checks.values()):
            raise RuntimeError(f"Verification failed: {checks}")

        # Pehle pending file banao.
        # Successful copy ke baad hi final output replace karo.
        pending = output.with_name(
            output.stem + "." + uuid.uuid4().hex + ".pending.mp4"
        )

        try:
            shutil.copy2(temporary, pending)
            pending.replace(output)
        finally:
            pending.unlink(missing_ok=True)

    return {
        "status": "PASS",
        "output": str(output),
        "frames": int(video["nb_frames"]),
        "video_duration": float(duration),
        "audio_duration": float(audio_duration),
        "sync_error_ms": round(
            abs(float(audio_duration - duration)) * 1000, 3
        ),
        "verification": checks
    }
