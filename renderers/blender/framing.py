"""Fit camera presets to evaluated subjects and check line of sight."""
from math import atan2, cos, degrees, radians, sin, tan

import bpy
from mathutils import Vector

from actors import geometry
from cinematic import CAMERAS
from encounter import measure
from grounding import seek


def center(cloud):
    return Vector([(min(p[i] for p in cloud) + max(p[i] for p in cloud)) / 2
                   for i in range(3)])


def angle_candidates(azimuth, elevation):
    for lift in (0, 8, 17):
        for offset in (0, -18, 18, -38, 38, -68, 68, 100, -100, 180):
            yield azimuth + offset, elevation + lift


def prepare_motion(scene, options, groups, frames):
    clouds = {}
    for frame in frames:
        seek(scene, frame)
        clouds[frame] = [list(geometry(group)) for group in groups]
    _, _, elevation = CAMERAS[options["preset"]]
    start, end = frames[0], frames[-1]
    for angles in angle_candidates(options.get("azimuth", -170), options.get("elevation", elevation)):
        placements = {}
        for frame in frames:
            seek(scene, frame)
            progress = (frame - start) / max(1, end - start)
            placement = place_camera(scene, options, groups, progress, clouds[frame], angles)
            if placement is None:
                break
            placements[frame] = (scene.camera.location.copy(), scene.camera.rotation_euler.copy(),
                                 placement)
        if len(placements) == len(frames):
            return placements
    raise RuntimeError(f"No shared safe angle for {options['preset']} across frames {frames}")


def place_camera(scene, options, groups, progress, clouds=None, fixed_angles=None):
    camera = scene.camera
    preset = options["preset"]
    lens, extent, elevation = CAMERAS[preset]
    elevation = options.get("elevation", elevation)
    if clouds is None:
        clouds = [list(geometry(group)) for group in groups]
    target = options.get("target", "actor")
    indices = {"actor": [0], "companion": [1], "pair": [0, 1]}[target]
    selected_groups = [groups[i] for i in indices]
    selected_clouds = [clouds[i] for i in indices]
    if preset == "close-up" and len(indices) == 1:
        cloud = selected_clouds[0]
        low, high = min(p.z for p in cloud), max(p.z for p in cloud)
        selected_clouds = [[p for p in cloud if p.z >= low + .42 * (high - low)]]
    points = [p for cloud in selected_clouds for p in cloud]
    aim = center(points)
    focus = aim.copy()
    if preset == "medium" and target == "pair":
        aim.z += .18
    if preset in ("establishing", "wide-landscape"):
        aim.z += .35
    if preset == "slow-push-in":
        ease = progress**2 * (3 - 2 * progress)
        extent *= .75 + .25 * ease
    azimuth = options.get("azimuth", -170)
    shoulder_axis = None
    if preset == "over-the-shoulder":
        foreground, subject = map(center, clouds)
        shoulder_axis = (foreground - subject).xy.normalized()
        aim = subject.lerp(foreground, .32)
        focus = subject
        selected_groups = groups
        selected_clouds = [[p for p in clouds[0] if p.z >= foreground.z], clouds[1]]
        points = [p for cloud in selected_clouds for p in cloud]
        azimuth = options.get("azimuth", degrees(atan2(shoulder_axis.y, shoulder_axis.x)) + 36)

    camera.data.lens = lens
    horizontal = camera.data.sensor_width / (2 * lens)
    vertical = horizontal * scene.render.resolution_y / scene.render.resolution_x
    if camera.data.sensor_fit == "VERTICAL" or (
            camera.data.sensor_fit == "AUTO" and vertical > horizontal):
        vertical = camera.data.sensor_height / (2 * lens) if camera.data.sensor_fit == "VERTICAL" else horizontal
        horizontal = vertical * scene.render.resolution_x / scene.render.resolution_y

    candidates = (fixed_angles,) if fixed_angles else angle_candidates(azimuth, elevation)
    for angle, pitch in candidates:
        a, e = radians(angle), radians(pitch)
        direction = Vector((cos(a), sin(a), tan(e))).normalized()
        if shoulder_axis is not None and direction.xy.normalized().dot(shoulder_axis) < .4:
            continue
        rotation = (-direction).to_track_quat("-Z", "Y")
        right, up = (rotation @ Vector(v) for v in ((1, 0, 0), (0, 1, 0)))
        distance = max((p - aim).dot(direction) + max(
            abs((p - aim).dot(right)) / (horizontal * extent),
            abs((p - aim).dot(up)) / (vertical * extent)) for p in points)
        for extra in (0, .22):
            camera.location = aim + direction * (max(.65, distance) + extra)
            camera.rotation_euler = rotation.to_euler()
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            hit, floor, *_ = scene.ray_cast(deps, camera.location + Vector((0, 0, 80)),
                                            Vector((0, 0, -1)), distance=100)
            if not hit or camera.location.z < floor.z + .24:
                continue
            result = measure(camera, selected_groups, selected_clouds)
            if result and min(result["visibility"]) >= .83:
                camera.data.dof.use_dof = "aperture" in options
                if camera.data.dof.use_dof:
                    camera.data.dof.focus_object = None
                    camera.data.dof.focus_distance = max(.1, (camera.location - focus).dot(direction))
                    camera.data.dof.aperture_fstop = options["aperture"]
                focus_m = camera.data.dof.focus_distance if camera.data.dof.use_dof else None
                return dict(result, target=list(aim), azimuth=angle,
                            elevation=pitch, lens_mm=lens, focus_m=focus_m)
    if fixed_angles:
        return None
    raise RuntimeError(f"No safe placement for {preset} targeting {target}")
