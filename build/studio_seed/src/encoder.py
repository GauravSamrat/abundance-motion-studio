
import subprocess
import time
import json
from pathlib import Path


class VideoEncoder:

    def __init__(self, output,
                 width=640, height=360,
                 fps=24, threads=2):

        if width <= 0 or height <= 0 or fps <= 0:
            raise ValueError("Invalid video settings")

        if width % 2 or height % 2:
            raise ValueError("Dimensions must be even")

        self.output = Path(output)
        self.width = width
        self.height = height
        self.fps = fps
        self.threads = threads
        self.frames = 0
        self.process = None
        self.start_time = None

        self.output.parent.mkdir(
            parents=True, exist_ok=True
        )

        self.temp = self.output.with_name(
            self.output.stem + ".partial.mp4"
        )


    def start(self):

        if self.process is not None:
            raise RuntimeError("Encoder already started")

        command = [
            "ffmpeg", "-y",
            "-loglevel", "error",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.width}x{self.height}",
            "-r", str(self.fps),
            "-i", "-",
            "-c:v", "libx264",
            "-bf", "0",
            "-video_track_timescale", str(self.fps * 1000),
            "-threads", str(self.threads),
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(self.temp)
        ]

        self.start_time = time.perf_counter()

        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE
        )


    def write(self, image):

        if self.process is None:
            raise RuntimeError("Encoder not started")

        if image.size != (self.width, self.height):
            raise ValueError("Invalid frame size")

        self.process.stdin.write(
            image.convert("RGB").tobytes()
        )

        self.frames += 1


    def finish(self):

        if self.process is None:
            raise RuntimeError("Encoder not started")

        self.process.stdin.close()

        result = self.process.wait()
        self.process = None

        if result != 0 or self.frames == 0:
            self.temp.unlink(missing_ok=True)
            raise RuntimeError("Video encoding failed")

        self.temp.replace(self.output)

        return {
            "output": str(self.output),
            "frames": self.frames,
            "duration": self.frames / self.fps,
            "render_seconds": round(
                time.perf_counter()
                - self.start_time, 2
            ),
            "size_kb": round(
                self.output.stat().st_size / 1024, 2
            )
        }


    def cancel(self):

        if self.process is not None:
            self.process.kill()
            self.process.wait()

            if self.process.stdin:
                self.process.stdin.close()

            self.process = None

        self.temp.unlink(missing_ok=True)


def probe_video(path):

    command = [
        "ffprobe",
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        str(path)
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True
    )

    return json.loads(result.stdout)
