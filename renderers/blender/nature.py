import bpy
import sys
import math
import random

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root, render_stage_preview
from valley import VALLEY

OUTPUT = output_root(ROOT)

# Blender ki default scene hata kar nayi duniya banao.
bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
rng = random.Random(VALLEY.seed)

# Same seed se landscape har baar reproducible rahega.


def material(name, color, roughness=0.8):

    # Material kisi object ka color aur surface decide karta hai.
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True

    shader = mat.node_tree.nodes.get("Principled BSDF")

    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness

    return mat


grass = material("Grass", (0.12, 0.28, 0.09))
rock = material("Mountain Rock", (0.28, 0.25, 0.21))
snow = material("Snow", (0.85, 0.92, 0.97))
water = material("River", (0.025, 0.22, 0.32), 0.12)
bark = material("Tree Bark", (0.19, 0.09, 0.04))
leaves = material("Pine Leaves", (0.035, 0.16, 0.075))


# 1. TERRAIN GENERATION

def height(x, y):

    # River ke dono taraf mountains honge.
    distance = abs(x - VALLEY.river_center(y))

    mountain = (
        8 * math.exp(-((distance - 14) / 6) ** 2)
        * (0.75 + 0.25 * math.sin(y * 0.23))
    )

    detail = (
        0.65 * math.sin(x * 0.7 + y * 0.2)
        * math.cos(y * 0.55)
    )

    bank = min(1, max(0, (distance - 1.2) / 2))

    return -0.45 + bank * (0.7 + mountain + detail)


# Grid ke har point ko ek height denge.
# Isse flat surface 3D mountains mein badal jayegi.

vertices = []
faces = []

NX, NY = 110, 150

for j in range(NY + 1):

    y = -30 + j * 60 / NY

    for i in range(NX + 1):

        x = -24 + i * 48 / NX
        vertices.append((x, y, height(x, y)))


for j in range(NY):

    for i in range(NX):

        a = j * (NX + 1) + i

        faces.append((
            a,
            a + 1,
            a + NX + 2,
            a + NX + 1
        ))


mesh = bpy.data.meshes.new("Terrain Mesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()

terrain = bpy.data.objects.new("Mountain Valley", mesh)
scene.collection.objects.link(terrain)

for mat in [grass, rock, snow]:
    terrain.data.materials.append(mat)

# Height ke according grass, rock aur snow lagao.
for polygon in mesh.polygons:

    z = polygon.center.z

    polygon.material_index = (
        2 if z > 7 else 1 if z > 4 else 0
    )

    polygon.use_smooth = True


# 2. RIVER

river_vertices = []
river_faces = []

for i in range(151):

    y = -30 + i * 60 / 150
    x = VALLEY.river_center(y)

    river_vertices.extend([
        (x - 1.25, y, -0.10),
        (x + 1.25, y, -0.10)
    ])

    if i > 0:

        a = (i - 1) * 2
        river_faces.append((a, a+1, a+3, a+2))


mesh = bpy.data.meshes.new("River Mesh")
mesh.from_pydata(river_vertices, [], river_faces)
mesh.update()

river = bpy.data.objects.new("River", mesh)
scene.collection.objects.link(river)
river.data.materials.append(water)


# 3. FOREST

# Ek tree ki geometry banakar kai baar reuse karenge.
# Isse memory aur processing dono bachenge.

bpy.ops.mesh.primitive_cylinder_add(
    vertices=7, radius=0.10, depth=0.8
)

prototype = bpy.context.object
trunk_mesh = prototype.data
trunk_mesh.materials.append(bark)

bpy.data.objects.remove(prototype, do_unlink=True)


bpy.ops.mesh.primitive_cone_add(
    vertices=8, radius1=0.65, depth=1.8
)

prototype = bpy.context.object
leaf_mesh = prototype.data
leaf_mesh.materials.append(leaves)

bpy.data.objects.remove(prototype, do_unlink=True)


def add_tree(x, y, scale):

    z = height(x, y)

    trunk = bpy.data.objects.new("Pine Trunk", trunk_mesh)
    scene.collection.objects.link(trunk)

    trunk.location = (x, y, z + 0.4 * scale)
    trunk.scale = (scale,) * 3

    crown = bpy.data.objects.new("Pine Crown", leaf_mesh)
    scene.collection.objects.link(crown)

    crown.location = (x, y, z + 1.45 * scale)
    crown.scale = (scale,) * 3


for _ in range(220):

    x = rng.uniform(-21, 21)
    y = rng.uniform(-27, 27)

    # River aur mountain peaks par trees mat lagao.
    if abs(x - VALLEY.river_center(y)) > 3 and height(x, y) < 4:

        add_tree(x, y, rng.uniform(0.65, 1.4))


# 4. SKY AND SUNLIGHT

world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True

nodes = world.node_tree.nodes

sky = nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(28)
sky.sun_rotation = math.radians(135)

background = nodes.get("Background")
world.node_tree.links.new(
    sky.outputs["Color"],
    background.inputs["Color"]
)

background.inputs["Strength"].default_value = 0.4


# 5. CINEMATIC CAMERA

bpy.ops.object.camera_add(location=(0, -25, 9))

camera = bpy.context.object
target = Vector((0, 12, 2))

camera.rotation_euler = (
    target - camera.location
).to_track_quat("-Z", "Y").to_euler()

camera.data.lens = 32
scene.camera = camera


# 6. LOW-RESOURCE RENDERING

# GPU available nahi hai, isliye Cycles CPU use karenge.
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"

scene.cycles.samples = 8
configure_preview(scene)

# Pehle chhota preview, phir zarurat par high quality.
scene.render.resolution_x = 640
scene.render.resolution_y = 360
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.render.filepath = "//first-world.png"

# Puri editable 3D duniya ko Blender file mein save karo.
bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "first-world.blend")
)

# Ab camera se duniya ka pehla image render karo.
render_stage_preview()

print("FIRST 3D WORLD CREATED")
