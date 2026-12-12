
import math

from transitions import TRANSITIONS
from validator import validate_project


def plan_timeline(project, directory="."):

    validate_project(project, directory)

    scenes = project["scenes"]
    fps = project["project"]["fps"]

    counts = [
        round(s["duration"] * fps)
        for s in scenes
    ]

    overlaps = [0] * len(scenes)
    kinds = [None] * len(scenes)

    for i, scene in enumerate(scenes):

        transition = scene.get("transition")

        if transition is None:
            continue

        if i == len(scenes) - 1:
            raise ValueError(
                "Last scene cannot have outgoing transition"
            )

        if not isinstance(transition, dict):
            raise ValueError("Invalid transition")

        kind = transition.get("type")
        duration = transition.get("duration")

        if not isinstance(kind, str) or kind not in TRANSITIONS:
            raise ValueError("Unknown transition type")

        if (
            type(duration) not in (int, float)
            or not 0 < duration <= 10
            or not math.isfinite(duration)
        ):
            raise ValueError("Invalid transition duration")

        frames = round(duration * fps)

        if frames < 2:
            raise ValueError(
                "Transition requires at least two frames"
            )

        overlaps[i] = frames
        kinds[i] = kind

    segments = []

    for i, scene in enumerate(scenes):

        incoming = overlaps[i-1] if i else 0
        outgoing = overlaps[i]

        body = counts[i] - incoming - outgoing

        if body < 1:
            raise ValueError(
                f"Transitions too long for scene {scene['id']}"
            )

        segments.append({
            "type": "scene",
            "scene": i,
            "start_frame": incoming,
            "frames": body
        })

        if outgoing:

            segments.append({
                "type": "transition",
                "transition": kinds[i],
                "from_scene": i,
                "to_scene": i+1,
                "from_start": counts[i]-outgoing,
                "to_start": 0,
                "frames": outgoing
            })

    total = sum(s["frames"] for s in segments)
    if "audio" in project and total > 300 * fps:
        raise ValueError("Audio timeline exceeds 300 seconds")

    return {
        "segments": segments,
        "fps": fps,
        "frames": total,
        "duration": total / fps,
        "overlap_frames": sum(overlaps)
    }


def render_segment(project, segment, ctx):

    from templates import TEMPLATES
    from transitions import apply_transition

    scenes = project["scenes"]
    fps = project["project"]["fps"]

    if segment["type"] == "scene":

        scene = scenes[segment["scene"]]

        renderer = TEMPLATES[scene["template"]]

        for i in range(segment["frames"]):

            t = (segment["start_frame"] + i) / fps

            yield renderer(scene, t, ctx)

    else:

        a = scenes[segment["from_scene"]]
        b = scenes[segment["to_scene"]]

        render_a = TEMPLATES[a["template"]]
        render_b = TEMPLATES[b["template"]]

        count = segment["frames"]

        for i in range(count):

            ta = (segment["from_start"] + i) / fps
            tb = (segment["to_start"] + i) / fps

            frame_a = render_a(a, ta, ctx)
            frame_b = render_b(b, tb, ctx)

            yield apply_transition(
                frame_a,
                frame_b,
                segment["transition"],
                i / (count - 1)
            )


def segment_fingerprint(cache, project, segment, ctx):

    from cache import hash_data

    scenes = project["scenes"]
    fps = project["project"]["fps"]

    def scene_key(index):

        scene = dict(scenes[index])

        scene.pop("transition", None)

        context = dict(ctx)
        if "plates" in context:
            plates = context.pop("plates")
            context["sample_keys"] = plates.keys(scene)
        return cache.fingerprint(scene, context, fps)

    if segment["type"] == "scene":

        return hash_data({
            "type": "scene_segment",
            "scene": scene_key(segment["scene"]),
            "start": segment["start_frame"],
            "frames": segment["frames"]
        })

    return hash_data({
        "type": "transition_segment",
        "from": scene_key(segment["from_scene"]),
        "to": scene_key(segment["to_scene"]),
        "transition": segment["transition"],
        "from_start": segment["from_start"],
        "to_start": segment["to_start"],
        "frames": segment["frames"]
    })
