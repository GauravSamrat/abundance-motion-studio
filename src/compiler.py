
import json
import math
import shutil

from pathlib import Path
from fractions import Fraction
from tempfile import TemporaryDirectory
from PIL import Image

from templates import TEMPLATES
from validator import validate_project
from encoder import VideoEncoder, probe_video


class ProjectCompiler:

    def __init__(self, project_path):

        self.path = Path(project_path)

        self.project = json.loads(
            self.path.read_text(encoding="utf-8")
        )

        self.summary = validate_project(
            self.project
        )

        self.settings = self.project["project"]

        self.ctx = {
            "width": self.settings["width"],
            "height": self.settings["height"],
            "brand": self.project["brand"]
        }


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


    def preview(self, output=None):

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

            renderer = TEMPLATES[scene["template"]]

            image = renderer(
                scene,
                scene["duration"] * 0.95,
                self.ctx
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


    def render(self, output_dir):

        output_dir = Path(output_dir)

        output_dir.mkdir(
            parents=True, exist_ok=True
        )

        final = output_dir / self.settings["output"]

        with TemporaryDirectory(prefix="ams_") as temp:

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

                for scene in self.project["scenes"]:

                    print("Rendering:", scene["id"])

                    renderer = TEMPLATES[
                        scene["template"]
                    ]

                    frames = round(
                        scene["duration"]
                        * self.settings["fps"]
                    )

                    for frame in range(frames):

                        t = frame / self.settings["fps"]

                        image = renderer(
                            scene, t, self.ctx
                        )

                        video.write(image)

                report = video.finish()

            except BaseException:
                video.cancel()
                raise

            checks = self.verify(temporary)

            pending = final.with_name(
                final.stem + ".pending.mp4"
            )

            try:
                shutil.copy2(temporary, pending)
                pending.replace(final)
            finally:
                pending.unlink(missing_ok=True)

        report["output"] = str(final)
        report["verification"] = checks
        report["status"] = "PASS"

        report_path = final.with_suffix(".report.json")

        report_path.write_text(
            json.dumps(report, indent=4),
            encoding="utf-8"
        )

        return report
