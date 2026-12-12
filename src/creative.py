"""Versioned, data-only USS extension for shots in an approved baked scene."""
import re

from cache import hash_data, hash_file

from characters import ROOT, catalog, resolve_actor


def fields(obj, required, optional=()):
    if (not isinstance(obj, dict) or not set(required) <= obj.keys()
            or obj.keys() - set(required) - set(optional)):
        raise ValueError(f"Expected fields {required}, optional {optional}")


def validate_creative(project):
    """Validate proposed data before any media probing or renderer invocation."""
    fields(project, ("uss_version", "project", "brand", "creative", "scenes"), ("audio",))
    fields(project["project"], ("width", "height", "fps", "output"), ("name",))
    fields(project["brand"], ("background", "foreground", "accent"))
    extension = project["creative"]
    fields(extension, ("version", "entities"))
    if type(extension["version"]) is not int or extension["version"] != 1:
        raise ValueError("Unsupported creative version")
    assets = catalog()
    ids = set()

    def register(value):
        if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
            raise ValueError("Expected a stable lowercase ID")
        if value in ids:
            raise ValueError(f"Duplicate creative ID {value}")
        ids.add(value)

    if not isinstance(extension["entities"], list) or not isinstance(project["scenes"], list):
        raise ValueError("Expected entity and scene lists")
    entities = {}
    for entity in extension["entities"]:
        fields(entity, ("id", "kind"), ("asset", "binding"))
        register(entity["id"])
        kind = entity["kind"]
        if kind == "camera":
            fields(entity, ("id", "kind", "binding"))
            if not isinstance(entity["binding"], str):
                raise ValueError("Unknown camera")
        else:
            fields(entity, ("id", "kind", "asset"))
            asset = entity["asset"]
            if (kind not in ("character", "environment") or not isinstance(asset, str)
                    or assets.get(asset, {}).get("kind") != kind):
                raise ValueError("Unknown or incompatible asset")
        entities[entity["id"]] = entity

    def resolve(ref, kind):
        if not isinstance(ref, str) or entities.get(ref, {}).get("kind") != kind:
            raise ValueError(f"Invalid {kind} reference")
        return entities[ref]

    for scene in project["scenes"]:
        fields(scene, ("id", "duration", "template", "title", "shot"), ("transition",))
        register(scene["id"])
        if scene["template"] != "cinematic_title" or not isinstance(scene["title"], str) or len(scene["title"]) > 160:
            raise ValueError("Expected a short cinematic title")
        if "transition" in scene:
            fields(scene["transition"], ("type", "duration"))
        shot = scene["shot"]
        fields(shot, ("id", "environment", "camera", "state", "action"))
        register(shot["id"])
        environment = assets[resolve(shot["environment"], "environment")["asset"]]
        state = shot["state"]
        fields(state, ("character", "visible"))
        actor = resolve(state["character"], "character")
        camera = resolve(shot["camera"], "camera")
        if type(state["visible"]) is not bool:
            raise ValueError("Expected boolean visibility")
        action = shot["action"]
        fields(action, ("id", "type", "frames"))
        register(action["id"])
        frames = action["frames"]
        _, (first, last) = resolve_actor(assets, environment, actor["asset"],
                                         action["type"], camera["binding"])
        if (not isinstance(frames, list) or not 1 <= len(frames) <= last - first + 1
                or any(type(f) is not int or not first <= f <= last for f in frames)
                or frames != sorted(set(frames))):
            raise ValueError(f"Expected ascending samples in frames {first} through {last}")
    if "audio" in project:
        fields(project["audio"], ("tracks",), ("ducking",))
        if not isinstance(project["audio"]["tracks"], list):
            raise ValueError("Expected audio tracks")
        for track in project["audio"]["tracks"]:
            fields(track, ("role",), ("text", "provider", "language", "voice", "speed",
                                      "pitch", "gain", "start", "tone", "pause", "segment"))


def compile_shots(project, settings, renderer):
    """Return only serializable inputs and content keys, independent of output paths."""
    assets = catalog()
    entities = {e["id"]: e for e in project["creative"]["entities"]}
    plan = {}
    for scene in project["scenes"]:
        shot = scene["shot"]
        asset_id = entities[shot["environment"]]["asset"]
        asset = assets[asset_id]
        camera = entities[shot["camera"]]["binding"]
        actor_id = entities[shot["state"]["character"]]["asset"]
        actor, _ = resolve_actor(assets, asset, actor_id, shot["action"]["type"], camera)
        identity = renderer
        if isinstance(renderer, dict):
            identity = [renderer["common"], renderer.get(actor["mode"])]
        samples = []
        for frame in shot["action"]["frames"]:
            item = dict(frame=frame, visible=shot["state"]["visible"])
            scene_digest = asset.get("sha256", asset.get("recipe_sha256"))
            if not scene_digest:
                raise ValueError("Environment has no registered source fingerprint")
            key = hash_data([2, identity, scene_digest, camera, actor, settings, item])
            samples.append(dict(key=key, **item))
        plan[scene["id"]] = dict(asset=asset_id, sha256=scene_digest,
                                 shot=shot["id"], camera=camera, action=shot["action"]["id"],
                                 character=shot["state"]["character"], actor=actor, samples=samples)
    return plan


def checked_source(asset_id, digest):
    entry = catalog()[asset_id]
    if not entry.get("path") or not entry.get("sha256"):
        raise ValueError("Generated valley is not registered. Run `python scripts/check_blender.py`")
    path = (ROOT / entry["path"]).resolve()
    if not path.is_relative_to(ROOT) or path.suffix != ".blend" or not path.is_file():
        raise ValueError("Missing trusted Blender scene. See CREATIVE.md")
    if hash_file(path) != digest:
        raise ValueError("Scene checksum changed. Rebuild the generated valley")
    return path
