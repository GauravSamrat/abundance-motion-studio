
import hashlib
import json
import subprocess
import sys
import platform
import uuid

from pathlib import Path
from fractions import Fraction
from tempfile import TemporaryDirectory

import PIL
import graphics
from encoder import probe_video


def hash_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        for chunk in iter(
            lambda: file.read(1024*1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def hash_data(data):

    raw = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False
    ).encode("utf-8")

    return hashlib.sha256(raw).hexdigest()


def engine_fingerprint():

    src = Path(__file__).parent

    modules = [
        "animation.py",
        "graphics.py",
        "templates.py",
        "encoder.py",
        "cache.py",
        "compiler.py",
        "timeline.py",
        "transitions.py",
        "scene_registry.py",
        "scenes/__init__.py",
        "scenes/atom.py",
        "scenes/atom_renderer.py",
        "scenes/text_flow.py",
        "scenes/atom_vertical.py"
    ]

    fonts = {
        path: hash_file(path)
        for path in graphics.FONT_PATHS
        if Path(path).is_file()
    }

    ffmpeg = subprocess.check_output(
        ["ffmpeg", "-version"],
        text=True
    )

    return hash_data({
        "modules": {
            name: hash_file(src / name)
            for name in modules
        },
        "fonts": fonts,
        "pillow": PIL.__version__,
        "python": sys.version,
        "platform": platform.system(),
        "machine": platform.machine(),
        "ffmpeg": ffmpeg
    })


class SceneCache:

    def __init__(self, directory):

        self.directory = Path(directory)

        self.directory.mkdir(
            parents=True,
            exist_ok=True
        )

        self.engine_version = engine_fingerprint()


    def fingerprint(self, scene, ctx, fps):

        assets = {}

        image = scene.get("image")

        if image:
            assets["image"] = hash_file(image)

        if scene.get("template") == "text_flow":
            images = [
                element["path"]
                for element in scene.get("elements", [])
                if isinstance(element, dict)
                and element.get("kind") == "image"
                and isinstance(element.get("path"), str)
            ]
            images.extend(
                member["avatar"]
                for element in scene.get("elements", [])
                if isinstance(element, dict)
                and element.get("kind") == "cast"
                for member in element.get("members", [])
                if isinstance(member, dict)
                and isinstance(member.get("avatar"), str)
            )
            if images:
                assets["images"] = [
                    (path, hash_file(path) if Path(path).is_file() else None)
                    for path in images
                ]

        return hash_data({
            "cache_version": 1,
            "engine": self.engine_version,
            "scene": scene,
            "context": ctx,
            "fps": fps,
            "assets": assets
        })


    def path_for(self, key):

        return self.directory / f"{key}.mp4"


    def valid_clip(self, path, width,
                   height, fps, frames):

        try:

            meta = probe_video(path)

            streams = meta["streams"]

            stream = next(
                s for s in streams
                if s["codec_type"] == "video"
            )

            return (
                len(streams) == 1
                and stream["codec_name"] == "h264"
                and stream["pix_fmt"] == "yuv420p"
                and stream["width"] == width
                and stream["height"] == height
                and Fraction(
                    stream["avg_frame_rate"]
                ) == fps
                and int(
                    stream.get("nb_frames", 0)
                ) == frames
            )

        except Exception:
            return False


    def lookup(self, key, width,
               height, fps, frames):

        path = self.path_for(key)

        if path.is_file():

            if self.valid_clip(
                path, width, height,
                fps, frames
            ):

                checksum = path.with_suffix(".sha256")

                if (
                    checksum.is_file()
                    and checksum.read_text().strip()
                    == hash_file(path)
                ):
                    return path

        return None


    def store(self, key, source):

        import shutil

        target = self.path_for(key)

        temporary = self.directory / (
            f"{key}.{uuid.uuid4().hex}.tmp"
        )

        try:
            shutil.copy2(source, temporary)

            checksum = hash_file(temporary)

            temporary.replace(target)

            target.with_suffix(".sha256").write_text(
                checksum,
                encoding="utf-8"
            )

        finally:
            temporary.unlink(missing_ok=True)

        return target


    def info(self):

        files = list(
            self.directory.glob("*.mp4")
        )

        return {
            "cached_scenes": len(files),
            "size_mb": round(
                sum(f.stat().st_size for f in files)
                / 1024**2, 3
            )
        }


    def prune(self, max_mb=500):

        if max_mb < 0:
            raise ValueError(
                "Cache limit cannot be negative"
            )

        limit = int(max_mb * 1024**2)

        files = sorted(
            self.directory.glob("*.mp4"),
            key=lambda f: f.stat().st_mtime
        )

        total = sum(
            f.stat().st_size for f in files
        )

        before = total
        removed = 0

        for path in files:

            if total <= limit:
                break

            size = path.stat().st_size

            path.unlink()

            path.with_suffix(
                ".sha256"
            ).unlink(missing_ok=True)

            total -= size
            removed += 1

        return {
            "removed_scenes": removed,
            "freed_mb": round(
                (before-total)/1024**2, 3
            ),
            "remaining_mb": round(
                total/1024**2, 3
            ),
            "limit_mb": max_mb
        }
