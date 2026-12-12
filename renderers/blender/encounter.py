"""Project deformed vertices and check first-hit visibility in the valley."""
from math import cos, radians, sin
from mathutils import Vector
import bpy
from actors import geometry


def measure(camera, groups, clouds):
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    projection = camera.calc_matrix_camera(deps, x=scene.render.resolution_x,
                                            y=scene.render.resolution_y) @ camera.matrix_world.inverted()
    extent = 0
    for cloud in clouds:
        for point in cloud:
            v = projection @ point.to_4d()
            if v.w <= 0 or abs(v.z) >= v.w:
                return None
            extent = max(extent, abs(v.x)/v.w, abs(v.y)/v.w)
            if extent >= .94:
                return None
    ratios = []
    for group, cloud in zip(groups, clouds):
        samples = cloud[::max(1, len(cloud) // 64)]
        hits = 0
        for p in samples:
            obj = scene.ray_cast(deps, camera.location, (p-camera.location).normalized())[4]
            hits += obj in group
        ratios.append(round(hits / len(samples), 3))
    return dict(visibility=ratios, margin_fraction=round((1 - extent) / 2, 4))


def frame_pair(camera, groups):
    clouds = [list(geometry(group)) for group in groups]

    def attempt(target, direction, distance, lens):
        camera.data.lens = lens
        camera.location = target + Vector(direction).normalized() * distance
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        result = measure(camera, groups, clouds)
        if result and min(result["visibility"]) >= .86:
            return result

    # One fixed position for the whole encounter avoids reversing the viewing
    # direction whenever a moving paw crosses a tree in the old angle search.
    result = attempt(Vector((3.616, -3.843, 1.354)),
                     (-cos(radians(10)), -sin(radians(10)), 1.55), 5.2, 32)
    if result:
        return result

    # Keep the prior search for alternate placements.
    points = [point for cloud in clouds for point in cloud]
    low, high = (Vector([fn(p[i] for p in points) for i in range(3)]) for fn in (min, max))
    target = (low + high) / 2
    for direction in [(-.342, -.94, .2), (-.342, -.94, .4), (-.643, .766, .2), (-1, -.12, .37)]:
        for distance in (3.8, 4.3, 4.8, 5.3, 6):
            result = attempt(target, direction, distance, 36)
            if result:
                return result
    raise RuntimeError("No clear camera angle found for both actors")
