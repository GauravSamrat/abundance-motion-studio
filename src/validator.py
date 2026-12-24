
import math
from pathlib import Path
from PIL import ImageColor


REQUIRED_FIELDS = {
    "cinematic_s01": ["title"],
    "cinematic_title": ["title"],
    "animated_stat": ["value"],
    "comparison": ["before", "after"],
    "kinetic_text": ["words"],
    "bar_chart": ["data"],
    "product_showcase": ["title"],
    "atom_model": ["title"],
    "atom_visual": ["title"],
    "text_flow": ["elements"],
    "ad_scene": ["elements"],
}


def _ad_number(value):
    return is_number(value)


def _ad_color(value):
    if not isinstance(value, str):
        return False
    try:
        ImageColor.getrgb(value)
        return True
    except (ValueError, TypeError):
        return False


def _ad_keyframes(element, prefix, errors):
    frames = element.get("keyframes")
    if frames is None:
        return
    if not isinstance(frames, dict):
        errors.append(f"{prefix}: keyframes must be an object")
        return
    for name, points in frames.items():
        if not isinstance(points, list) or not points:
            errors.append(f"{prefix}: keyframes.{name} must be a non-empty list")
            continue
        last = None
        for point in points:
            if (not isinstance(point, (list, tuple)) or len(point) != 2
                    or not _ad_number(point[0]) or not _ad_number(point[1])
                    or point[0] < 0):
                errors.append(f"{prefix}: keyframes.{name} entries must be [time, value]")
                break
            if last is not None and point[0] < last:
                errors.append(f"{prefix}: keyframes.{name} must be in time order")
                break
            last = point[0]


def _ad_file_exists(path_text, directory):
    if not isinstance(path_text, str) or not path_text:
        return False
    candidates = [Path(path_text)]
    if not Path(path_text).is_absolute():
        candidates += [directory / path_text, directory.parent / path_text,
                       Path.cwd() / path_text]
    return any(candidate.is_file() for candidate in candidates)


def _ad_asset_exists(asset_id, directory):
    if not isinstance(asset_id, str) or not asset_id:
        return False
    path = Path(asset_id)
    if path.is_absolute():
        return (path / "asset.json").is_file()
    candidates = [
        Path(__file__).resolve().parents[1] / "assets" / "library" / asset_id,
        directory / asset_id, directory.parent / asset_id, Path.cwd() / asset_id,
    ]
    return any((candidate / "asset.json").is_file() for candidate in candidates)


def _ad_range(element, key, low, high, prefix, errors):
    if key in element:
        value = element[key]
        if not _ad_number(value) or not low <= value <= high:
            errors.append(f"{prefix}: {key} must be a number within {low}..{high}")


def _validate_ad_scene(scene, prefix, directory, errors):
    for key in ("background", "background_bottom"):
        if key in scene and not _ad_color(scene[key]):
            errors.append(f"{prefix}: invalid {key}")
    if "seed" in scene and type(scene["seed"]) is not int:
        errors.append(f"{prefix}: invalid seed")
    elements = scene.get("elements")
    if not isinstance(elements, list) or not elements:
        errors.append(f"{prefix}: invalid elements")
        return
    for index, element in enumerate(elements):
        label = f"{prefix} element {index + 1}"
        if not isinstance(element, dict):
            errors.append(f"{label}: invalid object")
            continue
        kind = element.get("kind")
        if kind not in ("rig", "photo", "text"):
            errors.append(f"{label}: unknown element kind {kind!r}")
            continue
        for key in ("start", "end", "in", "out"):
            if key in element and (not _ad_number(element[key]) or element[key] < 0):
                errors.append(f"{label}: invalid {key}")
        if (_ad_number(element.get("start")) and _ad_number(element.get("end"))
                and element["end"] <= element["start"]):
            errors.append(f"{label}: end must be after start")
        _ad_range(element, "opacity", 0, 1, label, errors)
        _ad_keyframes(element, label, errors)

        if kind == "rig":
            if not _ad_asset_exists(element.get("asset"), directory):
                errors.append(f"{label}: rig asset not found")
            for key in ("pose", "expression"):
                if key in element and (not isinstance(element[key], str) or not element[key]):
                    errors.append(f"{label}: invalid {key}")
            for key in ("x", "y", "rotation"):
                if key in element and not _ad_number(element[key]):
                    errors.append(f"{label}: {key} must be a number")
            if "scale" in element and (not _ad_number(element["scale"]) or element["scale"] <= 0):
                errors.append(f"{label}: scale must be positive")

        elif kind == "photo":
            if not _ad_file_exists(element.get("path"), directory):
                errors.append(f"{label}: photo not found: {element.get('path')}")
            for key in ("x", "y"):
                if key in element and not _ad_number(element[key]):
                    errors.append(f"{label}: {key} must be a number")
            for key in ("width", "height"):
                if key in element and (not _ad_number(element[key]) or element[key] <= 0):
                    errors.append(f"{label}: {key} must be positive")
            if "zoom" in element and (not _ad_number(element["zoom"]) or element["zoom"] < 1):
                errors.append(f"{label}: zoom must be >= 1")
            _ad_range(element, "focal_x", 0, 1, label, errors)
            _ad_range(element, "focal_y", 0, 1, label, errors)
            _ad_range(element, "grain", 0, 1, label, errors)
            _ad_range(element, "vignette", 0, 1, label, errors)
            if "radius" in element and (not _ad_number(element["radius"]) or element["radius"] < 0):
                errors.append(f"{label}: radius must be >= 0")
            if "shape" in element and element["shape"] not in ("rect", "circle"):
                errors.append(f"{label}: invalid shape")
            if "seed" in element and type(element["seed"]) is not int:
                errors.append(f"{label}: invalid seed")
            if "grade" in element:
                grade = element["grade"]
                if not isinstance(grade, dict):
                    errors.append(f"{label}: grade must be an object")
                else:
                    limits = {"exposure": (0, 4), "contrast": (0, 3),
                              "saturation": (0, 3), "temperature": (-1, 1)}
                    for key, value in grade.items():
                        if key not in limits or not _ad_number(value):
                            errors.append(f"{label}: invalid grade.{key}")
                        elif not limits[key][0] <= value <= limits[key][1]:
                            errors.append(f"{label}: grade.{key} out of range")
            if "scrims" in element:
                scrims = element["scrims"]
                if not isinstance(scrims, list):
                    errors.append(f"{label}: scrims must be a list")
                else:
                    for scrim in scrims:
                        if not isinstance(scrim, dict):
                            errors.append(f"{label}: invalid scrim")
                            continue
                        if "colour" in scrim and not _ad_color(scrim["colour"]):
                            errors.append(f"{label}: invalid scrim colour")
                        for key in ("strength", "fade"):
                            if key in scrim and (not _ad_number(scrim[key]) or not 0 <= scrim[key] <= 1):
                                errors.append(f"{label}: invalid scrim {key}")
                        if "direction" in scrim and scrim["direction"] not in ("top", "bottom", "left", "right"):
                            errors.append(f"{label}: invalid scrim direction")

        elif kind == "text":
            if not isinstance(element.get("text"), str) or not element["text"].strip():
                errors.append(f"{label}: text is required")
            for key in ("x", "y", "tracking"):
                if key in element and not _ad_number(element[key]):
                    errors.append(f"{label}: {key} must be a number")
            for key in ("size", "max_width", "leading"):
                if key in element and (not _ad_number(element[key]) or element[key] <= 0):
                    errors.append(f"{label}: {key} must be positive")
            for key in ("colour", "color"):
                if key in element and not _ad_color(element[key]):
                    errors.append(f"{label}: invalid {key}")
            if "align" in element and element["align"] not in ("left", "center", "right"):
                errors.append(f"{label}: invalid align")
            if "valign" in element and element["valign"] not in ("top", "middle", "bottom"):
                errors.append(f"{label}: invalid valign")
            if "family" in element and element["family"] not in ("sans", "serif"):
                errors.append(f"{label}: invalid family")
            if "weight" in element and element["weight"] not in ("regular", "bold"):
                errors.append(f"{label}: invalid weight")
            if "case" in element and element["case"] not in ("none", "upper", "lower"):
                errors.append(f"{label}: invalid case")
            if "font" in element and not isinstance(element["font"], str):
                errors.append(f"{label}: font must be text")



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

        if template == "atom_visual":
            for field in (
                "protons", "neutrons", "electrons",
                "cloud_points", "dust_particles"
            ):
                source = scene.get(field)
                if (
                    field in scene
                    and (type(source) is not int or source < 0)
                ):
                    errors.append(f"{prefix}: invalid {field}")

            if "seed" in scene and type(scene["seed"]) is not int:
                errors.append(f"{prefix}: invalid seed")

            if (
                "show_labels" in scene
                and not isinstance(scene["show_labels"], bool)
            ):
                errors.append(f"{prefix}: invalid show_labels")

            for field in ("element", "disclaimer"):
                if field in scene and not isinstance(scene[field], str):
                    errors.append(f"{prefix}: {field} must be text")

        if template == "text_flow":
            elements = scene.get("elements")
            if not isinstance(elements, list) or not elements:
                errors.append(f"{prefix}: invalid elements")
            else:
                for index, element in enumerate(elements):
                    if not isinstance(element, dict):
                        errors.append(f"{prefix}: invalid element {index + 1}")
                        continue
                    kind = element.get("kind", "text")
                    if kind not in ("text", "image", "chips", "rule", "cast", "dialogue", "flow"):
                        errors.append(f"{prefix}: unknown element kind {kind}")
                    if kind == "image":
                        path_text = element.get("path")
                        if not isinstance(path_text, str) or not path_text:
                            errors.append(f"{prefix}: image element missing path")
                        else:
                            candidates = (
                                Path(path_text),
                                directory / path_text,
                                directory.parent / path_text,
                            )
                            if not any(candidate.is_file() for candidate in candidates):
                                errors.append(f"{prefix}: image not found: {path_text}")
                    if kind == "flow":
                        paths = element.get("paths")
                        if not isinstance(paths, list) or not paths:
                            errors.append(f"{prefix}: flow element missing paths")
                        else:
                            for path_item in paths:
                                points = path_item.get("points") if isinstance(path_item, dict) else None
                                if not isinstance(points, list) or len(points) < 2:
                                    errors.append(f"{prefix}: invalid flow path")
                                    continue
                                for point in points:
                                    if (not isinstance(point, (list, tuple))
                                            or len(point) < 2
                                            or not is_number(point[0])
                                            or not is_number(point[1])):
                                        errors.append(f"{prefix}: invalid flow point")
                                        break
                    if kind == "cast":
                        members = element.get("members")
                        if not isinstance(members, list) or not members:
                            errors.append(f"{prefix}: cast element missing members")
                        else:
                            for member in members:
                                if (not isinstance(member, dict)
                                        or not isinstance(member.get("name"), str)
                                        or not isinstance(member.get("avatar"), str)):
                                    errors.append(f"{prefix}: invalid cast member")
                                    continue
                                avatar = member["avatar"]
                                candidates = (Path(avatar), directory / avatar,
                                              directory.parent / avatar)
                                if not any(candidate.is_file() for candidate in candidates):
                                    errors.append(f"{prefix}: avatar not found: {avatar}")
                    if kind == "dialogue":
                        lines = element.get("lines")
                        if not isinstance(lines, list) or not lines:
                            errors.append(f"{prefix}: dialogue element missing lines")
                        else:
                            for line in lines:
                                if (not isinstance(line, dict)
                                        or not isinstance(line.get("speaker"), str)
                                        or not isinstance(line.get("text"), str)):
                                    errors.append(f"{prefix}: invalid dialogue line")
                                    continue
                                start = line.get("start")
                                end = line.get("end")
                                if not is_number(start) or not is_number(end) or start < 0 or end <= start:
                                    errors.append(f"{prefix}: invalid dialogue timing")

        if template == "ad_scene":
            _validate_ad_scene(scene, prefix, directory, errors)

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
