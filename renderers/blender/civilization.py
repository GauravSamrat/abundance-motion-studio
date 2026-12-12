import bpy
import sys

from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from blender_preview import configure_preview, output_root, render_stage_preview
from valley import VALLEY

OUTPUT = output_root(ROOT)

scene = bpy.context.scene

terrain = bpy.data.objects.get("Mountain Valley")

assert terrain is not None, "Terrain not found"

scene.frame_set(18)

# 1. GROUND DETECTION

# Terrain ki asli height pata karo.
def ground(x, y):

    inverse = terrain.matrix_world.inverted()

    origin = inverse @ Vector((x, y, 100))
    direction = inverse.to_3x3() @ Vector((0, 0, -1))

    hit, point, normal, index = terrain.ray_cast(
        origin, direction.normalized()
    )

    if not hit:
        raise ValueError(f"Ground not found: {x}, {y}")

    return (terrain.matrix_world @ point).z


# 2. BUILDING MATERIALS

def material(name, color, glow=0):

    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True

    shader = mat.node_tree.nodes.get(
        "Principled BSDF"
    )

    shader.inputs["Base Color"].default_value = (
        *color, 1
    )

    shader.inputs["Roughness"].default_value = 0.85

    if glow:
        shader.inputs["Emission Color"].default_value = (
            *color, 1
        )
        shader.inputs["Emission Strength"].default_value = glow

    return mat


wall = material("Cream Plaster", (0.72, 0.61, 0.43))
roof = material("Terracotta Roof", (0.32, 0.07, 0.035))
wood = material("Dark Wood", (0.14, 0.065, 0.025))
stone = material("Stone Foundation", (0.31, 0.29, 0.25))
road = material("Village Road", (0.29, 0.24, 0.18))
glass = material("Warm Windows", (1.0, 0.52, 0.13), 3)
metal = material("Lamp Metal", (0.07, 0.08, 0.09))


# 3. REUSABLE GEOMETRY

# Ek hi cube mesh ko kai objects mein reuse karo.
bpy.ops.mesh.primitive_cube_add(size=1)

prototype = bpy.context.object
cube_mesh = prototype.data

cube_mesh.materials.append(wall)

bpy.data.objects.remove(prototype, do_unlink=True)


def block(name, location, dimensions, mat):

    obj = bpy.data.objects.new(name, cube_mesh)
    scene.collection.objects.link(obj)

    obj.location = location
    obj.scale = dimensions

    obj.material_slots[0].link = "OBJECT"
    obj.material_slots[0].material = mat

    return obj


def mesh_object(name, vertices, faces, mat):

    mesh = bpy.data.meshes.new(name + " Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)

    scene.collection.objects.link(obj)
    mesh.materials.append(mat)

    return obj


# 4. PROCEDURAL HOUSES

def house(x, y, width=3.2, depth=2.8, height=2.5):

    # Foundation ko terrain ke according adjust karo.
    levels = [
        ground(x + dx, y + dy)
        for dx in [-width/2, 0, width/2]
        for dy in [-depth/2, 0, depth/2]
    ]

    z = max(levels) + 0.10
    bottom = min(levels) - 0.10

    block(
        "Foundation",
        (x, y, (z + bottom) / 2),
        (width, depth, z - bottom),
        stone
    )

    block(
        "House Walls",
        (x, y, z + height/2),
        (width, depth, height),
        wall
    )

    # Gable roof ki triangular geometry.
    w = width/2 + 0.22
    d = depth/2 + 0.22
    h = z + height

    vertices = [
        (x-w, y-d, h),
        (x+w, y-d, h),
        (x, y-d, h+1.2),
        (x-w, y+d, h),
        (x+w, y+d, h),
        (x, y+d, h+1.2)
    ]

    faces = [
        (0, 1, 2),
        (3, 5, 4),
        (0, 3, 4, 1),
        (0, 2, 5, 3),
        (1, 4, 5, 2)
    ]

    mesh_object(
        "Gable Roof", vertices, faces, roof
    )

    front = y - depth/2 - 0.03

    # Door.
    block(
        "Wooden Door",
        (x, front, z+0.9),
        (0.7, 0.12, 1.8),
        wood
    )

    # Warm illuminated windows.
    for offset in [-0.95, 0.95]:

        block(
            "Window Frame",
            (x+offset, front, z+1.6),
            (0.68, 0.13, 0.78),
            wood
        )

        block(
            "Glowing Window",
            (x+offset, front-0.08, z+1.6),
            (0.50, 0.04, 0.60),
            glass
        )

    # Chimney.
    block(
        "Chimney",
        (x+0.8, y+0.5, h+0.75),
        (0.36, 0.36, 1.5),
        stone
    )


# 5. VILLAGE LAYOUT

locations = []

for y in [-10, -3, 5, 13, 20]:

    x = VALLEY.river_center(y) + 7.2

    locations.append((x, y))

for y in [-6, 9, 17]:

    x = VALLEY.river_center(y) - 7.2

    locations.append((x, y))


# Ghar aur roads ke beech existing trees hatao.
for obj in list(scene.objects):

    if not obj.name.startswith(
        ("Pine Crown", "Pine Trunk")
    ):
        continue

    x, y = obj.location.x, obj.location.y

    near_house = any(
        abs(x-hx) < 2.5 and abs(y-hy) < 2.5
        for hx, hy in locations
    )

    near_road = (
        -18 < y < 24
        and abs(abs(x-VALLEY.river_center(y))-VALLEY.road_offset) < 1.2
    )

    near_bridge = (
        abs(y-1) < 1.4
        and abs(x-VALLEY.river_center(1)) < 5.5
    )

    if near_house or near_road or near_bridge:
        bpy.data.objects.remove(obj, do_unlink=True)


for x, y in locations:
    house(x, y)


# 6. TERRAIN-FOLLOWING ROADS

for side in [-1, 1]:

    vertices = []
    faces = []

    for i in range(169):

        y = -18 + i * 0.25
        center = VALLEY.road_x(y, side)

        for j in range(5):

            x = center - 0.8 + j*0.4

            vertices.append(
                (x, y, ground(x, y)+0.06)
            )

        if i:

            for j in range(4):

                a = (i-1)*5+j

                faces.append(
                    (a, a+1, a+6, a+5)
                )

    mesh_object(
        "Winding Village Road",
        vertices, faces, road
    )


# 7. WOODEN BRIDGE

y = 1
x = VALLEY.river_center(y)

deck_z = max(
    ground(x-VALLEY.road_offset, y),
    ground(x+VALLEY.road_offset, y),
    0.35
) + 0.15

block(
    "Bridge Deck",
    (x, y, deck_z-0.1),
    (9, 1.8, 0.2),
    wood
)

for side in [-1, 1]:

    # Sloped approach se bridge aur road connect karo.
    edge = x + side*VALLEY.road_offset
    end = x + side*5.3

    vertices = [
        (edge, y-0.9, deck_z),
        (edge, y+0.9, deck_z),
        (end, y+0.9, ground(end, y+0.9)+0.06),
        (end, y-0.9, ground(end, y-0.9)+0.06)
    ]

    mesh_object(
        "Bridge Approach",
        vertices, [(0, 1, 2, 3)], wood
    )


for side in [-0.78, 0.78]:

    block(
        "Bridge Railing",
        (x, y+side, deck_z+0.65),
        (9, 0.09, 0.12),
        wood
    )

    for i in range(9):

        block(
            "Bridge Post",
            (x-4+i, y+side, deck_z+0.35),
            (0.1, 0.1, 0.7),
            wood
        )


# 8. STREET LAMPS

for y in [-8, 0, 8, 16]:

    x = VALLEY.river_center(y)+5.5
    z = ground(x, y)

    block(
        "Street Lamp Pole",
        (x, y, z+1.2),
        (0.09, 0.09, 2.4),
        metal
    )

    block(
        "Street Lamp Glow",
        (x, y, z+2.5),
        (0.24, 0.24, 0.28),
        glass
    )


# 9. VILLAGE CAMERA

# Existing animated camera ko safe rakho.
bpy.ops.object.camera_add(
    location=(13, -19, 12)
)

camera = bpy.context.object
camera.name = "Village Cinematic Camera"

camera.rotation_euler = (
    Vector((0, 7, 1.5))-camera.location
).to_track_quat("-Z", "Y").to_euler()

camera.data.lens = 30
scene.camera = camera


# 10. OPTIMIZED RENDER

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
configure_preview(scene)

scene.render.resolution_x = 640
scene.render.resolution_y = 360
scene.render.resolution_percentage = 100

scene.render.image_settings.file_format = "PNG"

scene.render.filepath = "//first-village.png"

bpy.ops.wm.save_as_mainfile(
    filepath=str(OUTPUT / "first-village.blend")
)

render_stage_preview()

print("VILLAGE CREATED")
print("Houses:", len(locations))
print("Bridges: 1")
print("Street lamps: 4")
