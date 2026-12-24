
import json
import math
import shutil
import uuid
import time

from pathlib import Path
from fractions import Fraction
from tempfile import TemporaryDirectory
from PIL import Image

from scene_registry import SCENES
from timeline import (
    plan_timeline,
    render_segment,
    segment_fingerprint
)
from validator import validate_project
from encoder import VideoEncoder, probe_video


class ProjectCompiler:

    def __init__(self, project_path, profile="draft"):

        self.profile = profile

        self.path = Path(project_path)

        self.project = json.loads(
            self.path.read_text(encoding="utf-8")
        )

        self.summary = validate_project(
            self.project, self.path.parent
        )

        self.timeline = plan_timeline(self.project, self.path.parent)

        self.summary.update({
            "frames": self.timeline["frames"],
            "duration": self.timeline["duration"],
            "overlap_frames": self.timeline["overlap_frames"],
            "segments": len(self.timeline["segments"])
        })

        self.settings = self.project["project"]

        self.ctx = {
            "width": self.settings["width"],
            "height": self.settings["height"],
            "brand": self.project["brand"],
            "draft": profile != "final"
        }


    def _prepare_plates(self, directory):
        if "creative" in self.project:
            from plate_adapter import Plates
            plates = Plates(self.project, self.profile, Path(directory) / "plates")
            self.ctx["plates"] = plates
            return {"plates": plates.report}
        return {}

    def info(self):

        return {
            "name": self.settings.get("name", "Untitled"),
            "resolution": (
                f"{self.ctx['width']}x"
                f"{self.ctx['height']}"
            ),
            "fps": self.settings["fps"],
            **self.summary
        }


    def preview(self, output=None, cache_dir=None):
        self._prepare_plates(cache_dir or Path(__file__).resolve().parents[1] / "cache/scenes")

        scenes = self.project["scenes"]

        columns = min(3, len(scenes))
        rows = math.ceil(len(scenes)/columns)

        thumb_w = 320

        thumb_h = round(
            thumb_w * self.ctx["height"]
            / self.ctx["width"]
        )

        sheet = Image.new(
            "RGB",
            (columns*thumb_w, rows*thumb_h),
            "#101112"
        )

        for i, scene in enumerate(scenes):

            renderer = SCENES[scene["template"]]

            image = renderer(
                scene,
                scene["duration"] * 0.95,
                dict(self.ctx, preview=True)
            )

            image = image.convert("RGB").resize(
                (thumb_w, thumb_h),
                Image.Resampling.LANCZOS
            )

            sheet.paste(
                image,
                (
                    (i % columns)*thumb_w,
                    (i // columns)*thumb_h
                )
            )

        if output:
            path = Path(output)
            path.parent.mkdir(
                parents=True, exist_ok=True
            )
            sheet.save(path)

        return sheet


    def verify(self, video_path):

        metadata = probe_video(video_path)

        stream = next(
            s for s in metadata["streams"]
            if s["codec_type"] == "video"
        )

        fps = Fraction(stream["avg_frame_rate"])

        checks = {
            "width": (
                stream["width"] == self.ctx["width"]
            ),
            "height": (
                stream["height"] == self.ctx["height"]
            ),
            "fps": (
                fps == self.settings["fps"]
            ),
            "frames": (
                int(stream.get("nb_frames", 0))
                == self.summary["frames"]
            ),
            "duration": (
                abs(
                    float(metadata["format"]["duration"])
                    - self.summary["duration"]
                ) < 0.1
            )
        }

        if not all(checks.values()):
            raise RuntimeError(
                f"Output verification failed: {checks}"
            )

        return checks


    def _publish(self, temporary, final, voice_cache=None):
        report = {"verification": self.verify(temporary)}
        if "audio" in self.project:
            from audio_timeline import render_audio
            from muxer import mux_audio

            # Transition overlap ke baad bachi hui duration hi use karo.
            wav = temporary.with_suffix(".wav")
            render_audio(self.project["audio"], self.path.parent,
                         self.timeline["duration"], wav, voice_cache)
            report["audio"] = mux_audio(temporary, wav, final)
        else:
            pending = final.with_name(f"{final.stem}.{uuid.uuid4().hex}.pending.mp4")
            try:
                shutil.copy2(temporary, pending)
                pending.replace(final)
            finally:
                pending.unlink(missing_ok=True)
        return report

    def render(self, output_dir):
        started = time.perf_counter()

        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True, exist_ok=True
        )

        final = output_dir / self.settings["output"]

        with TemporaryDirectory(prefix="ams_") as temp:

            plate_report = self._prepare_plates(temp)
            temporary = Path(temp) / final.name

            video = VideoEncoder(
                temporary,
                width=self.ctx["width"],
                height=self.ctx["height"],
                fps=self.settings["fps"],
                threads=2
            )

            try:
                video.start()

                for segment in self.timeline["segments"]:

                    for image in render_segment(
                        self.project, segment, self.ctx
                    ):
                        video.write(image)

                report = video.finish()

            except BaseException:
                video.cancel()
                raise

            report.update(self._publish(temporary, final))
            report.update(plate_report)

        report["size_kb"] = round(final.stat().st_size / 1024, 2)
        report["render_seconds"] = round(time.perf_counter() - started, 2)
        report["output"] = str(final)
        report["status"] = "PASS"

        report_path = final.with_suffix(".report.json")

        report_path.write_text(
            json.dumps(report, indent=4),
            encoding="utf-8"
        )

        return report


    def render_cached(self, output_dir, cache_dir):

        import subprocess

        from cache import SceneCache
        from templates import load_image

        started = time.perf_counter()

        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True, exist_ok=True
        )

        plate_report = self._prepare_plates(cache_dir)
        cache = SceneCache(cache_dir)

        final = output_dir / self.settings["output"]

        hits = 0
        misses = 0
        clips = []
        details = []

        fps = self.settings["fps"]
        width = self.ctx["width"]
        height = self.ctx["height"]

        # Avoid stale images after an asset changes
        load_image.cache_clear()

        with TemporaryDirectory(prefix="ams_cache_") as temp:

            temp = Path(temp)

            for index, segment in enumerate(
                self.timeline["segments"]
            ):

                scene_index = segment.get(
                    "scene",
                    segment.get("from_scene")
                )

                scene = self.project["scenes"][scene_index]

                frames = segment["frames"]

                key = segment_fingerprint(
                    cache,
                    self.project,
                    segment,
                    self.ctx
                )

                clip = cache.lookup(
                    key, width, height,
                    fps, frames
                )

                if clip is not None:

                    print("CACHE HIT:", scene["id"])
                    hits += 1
                    status = "HIT"

                else:

                    print("CACHE MISS:", scene["id"])
                    misses += 1
                    status = "MISS"

                    scene_output = (
                        temp / f"render_{index}.mp4"
                    )

                    video = VideoEncoder(
                        scene_output,
                        width=width,
                        height=height,
                        fps=fps,
                        threads=2
                    )

                    try:

                        video.start()

                        for image in render_segment(
                            self.project,
                            segment,
                            self.ctx
                        ):

                            video.write(image)

                        video.finish()

                    except BaseException:

                        video.cancel()
                        raise

                    if not cache.valid_clip(
                        scene_output,
                        width, height,
                        fps, frames
                    ):
                        raise RuntimeError(
                            "Invalid scene render"
                        )

                    clip = cache.store(
                        key, scene_output
                    )

                # Copy to temporary local storage
                local_clip = temp / f"scene_{index:04d}.mp4"

                shutil.copy2(clip, local_clip)

                clips.append(local_clip.name)

                details.append({
                    "scene": scene["id"],
                    "segment": segment["type"],
                    "status": status,
                    "frames": frames,
                    "fingerprint": key
                })

            # FFmpeg concat manifest

            manifest = temp / "concat.txt"


            lines = ["ffconcat version 1.0"]
            cumulative_frames = 0

            for name, detail in zip(clips, details):

                start_us = round(
                    cumulative_frames * 1000000 / fps
                )

                cumulative_frames += detail["frames"]

                end_us = round(
                    cumulative_frames * 1000000 / fps
                )

                duration = (end_us - start_us) / 1000000

                lines.append(f"file '{name}'")
                lines.append(f"duration {duration:.6f}")

            manifest.write_text(
                "\n".join(lines) + "\n",
                encoding="utf-8"
            )

            temporary = temp / "assembled.mp4"

            subprocess.run([
                "ffmpeg", "-y",
                "-loglevel", "error",
                "-f", "concat",
                "-safe", "1",
                "-i", str(manifest),
                "-c", "copy",
                "-video_track_timescale", str(fps * 1000),
                "-movflags", "+faststart",
                str(temporary)
            ], check=True)

            publication = self._publish(temporary, final, Path(cache_dir) / "narration")

        report = {
            "status": "PASS",
            "output": str(final),
            "frames": self.summary["frames"],
            "duration": self.summary["duration"],
            "cache_hits": hits,
            "cache_misses": misses,
            "render_seconds": round(
                time.perf_counter()-started, 2
            ),
            **publication,
            **plate_report,
            "cache": cache.info(),
            "scenes": details
        }

        final.with_suffix(".report.json").write_text(
            json.dumps(report, indent=4),
            encoding="utf-8"
        )

        return report
