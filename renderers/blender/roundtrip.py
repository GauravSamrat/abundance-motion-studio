"""Bake the selected fox hierarchy and verify a clean GLB import in memory."""
import json
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import ensure_numpy, output_root

ensure_numpy(ROOT)
path = output_root(ROOT) / "journey.glb"
if path.exists():
    raise FileExistsError(path)


def inspect_actor(objects):
    scene = bpy.context.scene
    mesh, = [o for o in objects if o.type == "MESH" and o.find_armature()]
    rig, = [o for o in objects if o.type == "ARMATURE"]
    assert mesh.find_armature() == rig
    mat, = mesh.data.materials
    texture, = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
    positions = []
    bounds = []
    poses = []
    for frame in (1, 5, 12, 24):
        scene.frame_set(frame)
        positions.append(list(rig.matrix_world.translation))
        direction = rig.pose.bones["b_Head_05"].head - rig.pose.bones["b_Tail01_012"].head
        assert (rig.matrix_world.to_3x3() @ direction).y > 0, "Fox facing backward"
        evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points = [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]
        bounds.append([fn(v[i] for v in points) for i in range(3) for fn in (min, max)])
        poses.append([x for b in rig.pose.bones for row in b.matrix for x in row])
    assert poses[0] != poses[1], "No pose animation"
    assert positions[-1][1] - positions[0][1] > 2.1, positions
    mesh.data.calc_loop_triangles()
    return dict(triangles=len(mesh.data.loop_triangles), bones=len(rig.data.bones),
                bounds=bounds, material=mat.name, texture=list(texture.size), positions=positions)


controller = bpy.data.objects["Fox Controller"]
actor = [controller] + [o for o in controller.children_recursive
                        if o.type == "ARMATURE" or o.find_armature()]
before = inspect_actor(actor)
bpy.ops.object.select_all(action="DESELECT")
for obj in actor:
    obj.select_set(True)
bpy.context.scene.frame_set(1)
bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                          export_animation_mode="SCENE", export_anim_scene_split_object=False, export_frame_range=True,
                          export_force_sampling=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 12
bpy.ops.import_scene.gltf(filepath=str(path))
after = inspect_actor(bpy.context.scene.objects)
for key in ("positions", "bounds"):
    error = max(abs(x - y) for a, b in zip(before[key], after[key]) for x, y in zip(a, b))
    print(key, "maximum error (m)", error)
    assert error < 0.001, key
for key in ("triangles", "bones", "texture", "material"):
    assert before[key] == after[key], key
path.with_suffix(".json").write_text(json.dumps(dict(before=before, after=after), indent=2))
