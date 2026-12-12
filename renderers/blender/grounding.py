"""Valley contact correction for the two supplied rigs, in Blender metres."""
from math import floor
import bpy
from mathutils import Vector

FOX = {"front_l": ("b_LeftHand_",), "front_r": ("b_RightHand_",),
       "hind_l": ("b_LeftFoot",), "hind_r": ("b_RightFoot",)}
MAGE = {"left": ("foot.l", "toes.l"), "right": ("foot.r", "toes.r")}


def seek(scene, frame):
    scene.frame_set(floor(frame), subframe=frame - floor(frame))


def road_surface(scene):
    surfaces = [(obj, obj.matrix_world.copy(), obj.matrix_world.inverted())
                for obj in scene.objects if obj.name == "Mountain Valley"
                or obj.name.startswith("Winding Village Road")]

    def height(x, y):
        start = Vector((x, y, 100))
        levels = []
        for obj, world, inverse in surfaces:
            hit, point, _, _ = obj.ray_cast(inverse @ start, inverse.to_3x3() @ Vector((0, 0, -1)))
            if hit:
                levels.append((world @ point).z)
        if not levels:
            raise ValueError("No terrain beneath actor")
        return max(levels)
    return height


def soles(meshes, labels):
    # Keep vertex indices only. Sample each deformed mesh after setting the pose.
    indices = {key: [] for key in labels}
    for obj in meshes:
        for vertex in obj.data.vertices:
            if not vertex.groups:
                continue
            group = max(vertex.groups, key=lambda g: g.weight).group
            name = obj.vertex_groups[group].name
            for key, prefixes in labels.items():
                if name.startswith(prefixes):
                    indices[key].append((obj, vertex.index))
    if not all(indices.values()):
        raise ValueError("Expected foot groups missing")
    return indices


def contacts(indices, height):
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = {o: o.evaluated_get(deps) for o in {o for foot in indices.values() for o, _ in foot}}
    def sample(o, i):
        p = o.matrix_world @ o.data.vertices[i].co
        return (p.z - height(p.x, p.y), p)
    return {k: min((sample(evaluated[o], i) for o, i in foot), key=lambda pair: pair[0])
            for k, foot in indices.items()}


def walk_samples():
    # Half frames for the path plus the midpoint of each 8.5-frame walk cycle.
    return sorted({i / 2 for i in range(2, 49)} | {5.25, 13.75, 22.25})


def ground(scene, controller, meshes, labels, frames, planted=False):
    """Tilt the whole body to the road and anchor the supporting foot. No bone edits."""
    indices = soles(meshes, labels)
    height = road_surface(scene)
    if controller.get("ams_road_contact"):
        return indices
    # Repeat the initial planted pose to refine the roll after the lowest
    # contact vertex shifts on the sloped road.
    if planted:
        frames = list(frames)
        frames.insert(0, frames[0])
    for frame in frames:
        seek(scene, frame)
        x, y, _ = controller.matrix_world.translation
        if labels == FOX:
            # Estimate the grade across the stance, leaving swing paws free.
            dx = (height(x+.2, y) - height(x-.2, y)) / .4
            dy = (height(x, y+.28) - height(x, y-.28)) / .56
        elif planted:
            (a, p), (b, q) = contacts(indices, height).values()
            span = q - p
            scale = (a - b) / max(.01, span.x**2 + span.y**2)
            dx, dy = span.x * scale, span.y * scale
        else:
            dx = dy = 0
        normal = Vector((-dx, -dy, 1)).normalized()
        rotation = Vector((0, 0, 1)).rotation_difference(normal)
        if planted:
            rotation = rotation @ controller.delta_rotation_euler.to_quaternion()
        controller.delta_rotation_euler = rotation.to_euler()
        controller.keyframe_insert("delta_rotation_euler", frame=frame)
        bpy.context.view_layer.update()
        gap = min(v[0] for v in contacts(indices, height).values())
        controller.delta_location.z -= gap
        controller.keyframe_insert("delta_location", index=2, frame=frame)
    for curve in controller.animation_data.action.fcurves:
        if curve.data_path.startswith("delta_"):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    controller["ams_road_contact"] = True
    return indices
