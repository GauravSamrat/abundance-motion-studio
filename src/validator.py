
import math
from pathlib import Path
from PIL import ImageColor


REQUIRED_FIELDS = {
    "cinematic_title": ["title"],
    "animated_stat": ["value"],
    "comparison": ["before", "after"],
    "kinetic_text": ["words"],
    "bar_chart": ["data"],
    "product_showcase": ["title"]
}


def is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def validate_project(project, directory=Path(".")):

    errors = []

    if not isinstance(project, dict):
        raise ValueError("Project must be an object")

    if project.get("uss_version") != "0.1":
        errors.append("Unsupported USS version")

    if "creative" in project:
        from creative import validate_creative
        validate_creative(project)

    settings = project.get("project", {})
    brand = project.get("brand", {})
    scenes = project.get("scenes", [])

    if not isinstance(settings, dict):
        raise ValueError("Invalid project settings")

    if not isinstance(brand, dict):
        raise ValueError("Invalid brand settings")

    # Validate video settings

    for key in ["width", "height", "fps"]:

        value = settings.get(key)

        if type(value) is not int or value <= 0:
            errors.append(f"Invalid {key}")

    width = settings.get("width", 0)
    height = settings.get("height", 0)
    fps = settings.get("fps", 0)

    for key, value in [
        ("width", width),
        ("height", height)
    ]:
        if type(value) is int:
            if value % 2:
                errors.append(f"{key} must be even")
            if value > 1920:
                errors.append(f"{key} exceeds current limit")

    if type(fps) is int and fps > 60:
        errors.append("FPS exceeds 60")

    output = settings.get("output")

    if (
        not isinstance(output, str)
        or Path(output).name != output
        or "/" in output
        or "\\" in output
        or not output.endswith(".mp4")
    ):
        errors.append("Invalid output filename")

    # Validate brand colors

    for key in ["background", "foreground", "accent"]:
        try:
            ImageColor.getrgb(brand[key])
        except (KeyError, ValueError, TypeError):
            errors.append(f"Invalid brand color: {key}")

    # Validate scenes

    if not isinstance(scenes, list) or not scenes:
        errors.append("Project has no valid scenes")
        scenes = []

    ids = set()
    total_frames = 0

    for i, scene in enumerate(scenes):

        prefix = f"Scene {i+1}"

        if not isinstance(scene, dict):
            errors.append(f"{prefix}: invalid object")
            continue

        if "shot" in scene and "creative" not in project:
            errors.append(f"{prefix}: shot requires creative extension")

        scene_id = scene.get("id")

        if not isinstance(scene_id, str) or not scene_id:
            errors.append(f"{prefix}: missing ID")
        elif scene_id in ids:
            errors.append(f"Duplicate scene ID: {scene_id}")
        else:
            ids.add(scene_id)

        template = scene.get("template")

        if (
            not isinstance(template, str)
            or template not in REQUIRED_FIELDS
        ):
            errors.append(f"{prefix}: unknown template")
            continue

        duration = scene.get("duration")

        if not is_number(duration) or duration <= 0:
            errors.append(f"{prefix}: invalid duration")
        elif type(fps) is int and fps > 0:
            frames = round(duration * fps)
            if frames < 1:
                errors.append(f"{prefix}: less than one frame")
            total_frames += frames

        for field in REQUIRED_FIELDS[template]:
            if field not in scene:
                errors.append(
                    f"{prefix}: missing {field}"
                )

        for field in [
            "title", "subtitle", "label",
            "suffix", "before", "after"
        ]:
            if field in scene:
                if not isinstance(scene[field], str):
                    errors.append(
                        f"{prefix}: {field} must be text"
                    )

        if template == "animated_stat":
            if not is_number(scene.get("value")):
                errors.append(f"{prefix}: invalid value")

        if template == "kinetic_text":
            words = scene.get("words")

            if (
                not isinstance(words, list)
                or not 1 <= len(words) <= 8
                or not all(
                    isinstance(w, str) and w.strip()
                    for w in words
                )
            ):
                errors.append(f"{prefix}: invalid words")

        if template == "bar_chart":
            data = scene.get("data")

            if not isinstance(data, list) or not 1 <= len(data) <= 8:
                errors.append(f"{prefix}: invalid chart data")

            else:
                for item in data:
                    if (
                        not isinstance(item, dict)
                        or not isinstance(item.get("label"), str)
                        or not is_number(item.get("value"))
                        or item["value"] < 0
                    ):
                        errors.append(
                            f"{prefix}: invalid chart item"
                        )

        if template == "product_showcase" and scene.get("image"):
            path = scene["image"]

            if (
                not isinstance(path, str)
                or not Path(path).is_file()
            ):
                errors.append(f"{prefix}: image not found")

    # Limit expensive accidental renders

    if total_frames > 18000:
        errors.append("Project exceeds current frame limit")

    if errors:
        raise ValueError(
            "Project validation failed:\n"
            + "\n".join(errors)
        )

    if "audio" in project:
        from audio_timeline import validate_audio

        validate_audio(project["audio"], Path(directory))

    return {
        "valid": True,
        "scenes": len(scenes),
        "frames": total_frames,
        "duration": total_frames / fps
    }
