"""Build the Time Machine Chapter 1 Victorian after-dinner room.
Blender 4.x headless (colab compatible). No external assets; geometry and
materials are procedurally generated.

Render CLI (example):
  blender -b --factory-startup -P build_scene.py -- \
    --engine CYCLES --frame 1 --out frame_0001.png --res 2160x3840 --samples 64

or run the build() function from Python in Colab.

Style notes (toon/cel shading, hand-drawn look):
- Materials use Principled BSDF with low roughness and carefully chosen
  base colours + a single shadow tint via Mix Shader.
- Freestyle rendering enables firm dark ink outlines.
- Colours: warm amber, burnt orange, deep brown, muted blue-violet shadows.
- No photorealistic or painterly filters.
"""
import bpy
import os
import json
import argparse
import math
from mathutils import Vector, Euler, Color, Matrix

# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def add_vert(scene, obj_name, verts, edges=None, faces=None, mat_index=None):
    """Create a mesh object from vertex data."""
    me = bpy.data.meshes.new(obj_name + "_mesh")
    me.from_pydata(verts, edges or [], faces or [])
    me.update()
    ob = bpy.data.objects.new(obj_name, me)
    scene.collection.objects.link(ob)
    return ob


def set_material(obj, name, base_color, roughness=0.3, shadow_tint=None):
    """Assign a simple Principled BSDF toon-ready material."""
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output output node
    output_node = nodes.get("Material Output")
    if output_node is None:
        output_node = nodes.new("ShaderNodeOutputMaterial")
        links.new(nodes["Principled BSDF"].outputs["Surface"], output_node.inputs["Surface"])

    # Principled BSDF
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Sheen"].default_value = 0.0
    bsdf.inputs["Clearcoat"].default_value = 0.0

    # Add shadow tint via Mix Shader if requested
    if shadow_tint is not None:
        mix_node = nodes.new("ShaderNodeMixShader")
        mix_node.inputs["Fac"].default_value = 0.4

        shadow_node = nodes.new("ShaderNodeBsdfPrincipled")
        shadow_node.inputs["Base Color"].default_value = (*shadow_tint, 1.0)
        shadow_node.inputs["Roughness"].default_value = 0.8

        # Connect: MixShader -> Principled BSDF input (override base color blend)
        links.new(shadow_node.outputs["Surface"], mix_node.inputs[1])
        links.new(bsdf.outputs["Surface"], mix_node.inputs[2])
        links.new(mix_node.outputs["Shader"], output_node.inputs["Surface"])
    else:
        links.new(bsdf.outputs["Surface"], output_node.inputs["Surface"])

    # Assign to object
    if obj.active_material is None:
        obj.active_material = mat
    else:
        obj.active_material = mat


def enable_freestyle():
    """Turn on Freestyle ink outlines for the scene."""
    # Enable on the scene
    scene = bpy.context.scene
    scene.view_layers[0].use_freestyle = True

    # Create a line set style
    ls = scene.view_layers[0].freestyle.line_set
    ls.line_width = 1.5
    ls.line_threshold = 0.0
    ls.line_threshold_dist = 1.0

    # Line style: dark ink
    line_parms = ls.parameters
    line_parms.line_width = 2.0
    line_parms.pattern = "SOLID"


def render_frame(scene, out_path, width=2160, height=3840, samples=64, engine="CYCLES"):
    """Render a single frame and write PNG."""
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.engine = engine
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False  # keep flat colours
    bpy.ops.render.render(write_still=True)
    # Save the rendered image
    rendered = scene.render_result
    if rendered:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        rendered.save_render(out_path)


# ---------------------------------------------------------------------------
# Geometry builders
# ---------------------------------------------------------------------------

def build_floor(scene, size=(10, 10), rug_pattern=None):
    """Large flat floor plane; optional rug geometry on top."""
    w, d = size
    # Floor
    floor_verts = [
        Vector((-w/2, -d/2, 0)),
        Vector((w/2, -d/2, 0)),
        Vector((w/2, d/2, 0)),
        Vector((-w/2, d/2, 0)),
    ]
    floor_faces = [(0, 1, 2, 3)]
    floor = add_vert(scene, "floor", floor_verts, faces=floor_faces)
    set_material(floor, "floor_mat",
                 base_color=(0.35, 0.3, 0.25),  # muted warm wood
                 roughness=0.9,
                 shadow_tint=(0.15, 0.08, 0.02))  # deep brown shadow

    # Rug — simple geometry sitting on top of the floor
    if rug_pattern:
        rw, rd = 4.5, 3.0
        rug_verts = [
            Vector((-rw/2, -rd/2, 0.02)),
            Vector((rw/2, -rd/2, 0.02)),
            Vector((rw/2, rd/2, 0.02)),
            Vector((-rw/2, rd/2, 0.02)),
        ]
        rug_faces = [(0, 1, 2, 3)]
        rug = add_vert(scene, "rug", rug_verts, faces=rug_faces)
        set_material(rug, "rug_mat",
                     base_color=(0.65, 0.45, 0.25),  # muted pattern orange-brown
                     roughness=0.6,
                     shadow_tint=(0.2, 0.1, 0.05))
    else:
        rug = None
    return floor, rug


def build_wall_panelling(scene, width=10, height=3.5, panel_width=0.5):
    """Raised panel wainscoting around the lower walls."""
    # Wall surface
    wall_verts = [
        Vector((-width/2, -5, 0)),      # lower edge
        Vector((width/2, -5, 0)),
        Vector((width/2, 5, 0)),
        Vector((-width/2, 5, 0)),
    ]
    wall_faces = [(0, 1, 2, 3)]
    wall = add_vert(scene, "wall_surface", wall_verts, faces=wall_faces)
    set_material(wall, "wall_mat",
                 base_color=(0.78, 0.72, 0.65),  # subdued wallpaper beige
                 roughness=0.85,
                 shadow_tint=(0.3, 0.15, 0.05))

    # Panelling strips (vertical raised panels)
    n_panels = int(width / panel_width)
    pw = panel_width
    for i in range(n_panels):
        xi = -width/2 + (i + 0.5) * pw
        # panel rectangle from wainscoting height to ceiling
        panel_verts = [
            Vector((xi - pw/2, -5, 0)),
            Vector((xi + pw/2, -5, 0)),
            Vector((xi + pw/2, 5, 0)),
            Vector((xi - pw/2, 5, 0)),
        ]
        panel_faces = [(0, 1, 2, 3)]
        panel = add_vert(scene, f"panel_{i}", panel_verts, faces=panel_faces)
        set_material(panel, "panel_mat",
                     base_color=(0.55, 0.48, 0.4),  # dark wood tone
                     roughness=0.4,
                     shadow_tint=(0.18, 0.1, 0.04))

    # Top wall / ceiling area with wallpaper pattern suggestion
    ceiling_verts = [
        Vector((-width/2, 5, 0)),
        Vector((width/2, 5, 0)),
        Vector((width/2, 5.2, 0)),
        Vector((-width/2, 5.2, 0)),
    ]
    ceiling_faces = [(0, 1, 2, 3)]
    ceiling = add_vert(scene, "ceiling", ceiling_verts, faces=ceiling_faces)
    set_material(ceiling, "ceiling_mat",
                 base_color=(0.92, 0.88, 0.84),  # light ceiling
                 roughness=0.95,
                 shadow_tint=(0.4, 0.3, 0.25))

    return wall, ceiling


def build_fireplace(scene, width=3.0, depth=1.5, mantel_height=0.8):
    """Central fireplace with carved dark-wood and stone mantel."""
    # Firebox opening
    fx, fy = width, 1.2
    firebox_verts = [
        Vector((-fx/2, -fy/2, 0)),
        Vector((fx/2, -fy/2, 0)),
        Vector((fx/2, fy/2, 0)),
        Vector((-fx/2, fy/2, 0)),
    ]
    firebox_faces = [(0, 1, 2, 3)]
    firebox = add_vert(scene, "firebox", firebox_verts, faces=firebox_faces)
    set_material(firebox, "firebox_mat",
                 base_color=(0.15, 0.1, 0.08),  # dark void
                 roughness=0.7,
                 shadow_tint=(0.08, 0.04, 0.02))

    # Mantel shelf
    mx, my = width, 0.3
    mantel_verts = [
        Vector((-mx/2, -0.1, mantel_height)),
        Vector((mx/2, -0.1, mantel_height)),
        Vector((mx/2, 0.1, mantel_height)),
        Vector((-mx/2, 0.1, mantel_height)),
    ]
    mantel_faces = [(0, 1, 2, 3)]
    mantel = add_vert(scene, "mantel", mantel_verts, faces=mantel_faces)
    set_material(mantel, "mantel_mat",
                 base_color=(0.35, 0.2, 0.1),  # dark wood
                 roughness=0.5,
                 shadow_tint=(0.1, 0.06, 0.02))

    # Stone surround (behind firebox)
    # We'll just add a large flat plane as stone texture
    stone_verts = [
        Vector((-fx/2 - 0.3, -fy/2 - 0.3, -0.1)),
        Vector((fx/2 + 0.3, -fy/2 - 0.3, -0.1)),
        Vector((fx/2 + 0.3, fy/2 + 0.3, -0.1)),
        Vector((-fx/2 - 0.3, fy/2 + 0.3, -0.1)),
    ]
    stone_faces = [(0, 1, 2, 3)]
    stone = add_vert(scene, "stone_surround", stone_verts, faces=stone_faces)
    set_material(stone, "stone_mat",
                 base_color=(0.6, 0.55, 0.5),  # stone grey
                 roughness=0.9,
                 shadow_tint=(0.2, 0.25, 0.35))  # muted blue-violet shadow

    # Fire geometry — simple glowing plane inside firebox
    fire_verts = [
        Vector((-fx/2 * 0.8, -fy/2 * 0.8, 0.05)),
        Vector((fx/2 * 0.8, -fy/2 * 0.8, 0.05)),
        Vector((fx/2 * 0.8, fy/2 * 0.8, 0.05)),
        Vector((-fx/2 * 0.8, fy/2 * 0.8, 0.05)),
    ]
    fire_faces = [(0, 1, 2, 3)]
    fire = add_vert(scene, "fire_glow", fire_verts, faces=fire_faces)
    # Emissive material for the fire
    mat_fire = bpy.data.materials.new("fire_mat")
    mat_fire.use_nodes = True
    nodes = mat_fire.node_tree.nodes
    links = mat_fire.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.6, 0.2, 1.0)  # warm amber
    bsdf.inputs["Emission Strength"].default_value = 5.0
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.6, 0.2, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
    links.new(bsdf.outputs["Emission"], output.inputs["Surface"])
    fire.active_material = mat_fire

    return firebox, mantel, stone, fire


def build_chair(scene, height=1.0, depth=0.7, width=0.65, arm_height=0.75):
    """Victorian adjustable armchair — simplified profile."""
    # Seat base
    seat_verts = [
        Vector((-width/2, -depth/2, 0)),
        Vector((width/2, -depth/2, 0)),
        Vector((width/2, depth/2, 0)),
        Vector((-width/2, depth/2, 0)),
    ]
    seat_faces = [(0, 1, 2, 3)]
    seat = add_vert(scene, "seat", seat_verts, faces=seat_faces)
    set_material(seat, "seat_mat",
                 base_color=(0.85, 0.45, 0.35),  # burnt orange velvet
                 roughness=0.5,
                 shadow_tint=(0.3, 0.15, 0.08))

    # Back rest (upright)
    back_verts = [
        Vector((-width/4, 0, height)),
        Vector((width/4, 0, height)),
        Vector((width/4, 0, height + 1.2)),
        Vector((-width/4, 0, height + 1.2)),
    ]
    back_faces = [(0, 1, 2, 3)]
    back = add_vert(scene, "backrest", back_verts, faces=back_faces)
    set_material(back, "back_mat",
                 base_color=(0.85, 0.45, 0.35),  # same burnt orange
                 roughness=0.5,
                 shadow_tint=(0.3, 0.15, 0.08))

    # Arms
    arm_y = depth/2 + 0.1
    arm_verts = [
        Vector((-width/6, -arm_y, height)),
        Vector((width/6, -arm_y, height)),
        Vector((width/6, -arm_y + 0.3, height + arm_height)),
        Vector((-width/6, -arm_y + 0.3, height + arm_height)),
    ]
    arm_faces = [(0, 1, 2, 3)]
    arm = add_vert(scene, "armrest", arm_verts, faces=arm_faces)
    set_material(arm, "arm_mat",
                 base_color=(0.65, 0.35, 0.2),  # dark wood
                 roughness=0.4,
                 shadow_tint=(0.18, 0.1, 0.05))

    # Legs (4)
    leg_positions = [(-width/2, -depth/2), (width/2, -depth/2),
                     (-width/2, depth/2), (width/2, depth/2)]
    for i, (lx, ly) in enumerate(leg_positions):
        leg_verts = [
            Vector((lx - 0.08, ly - 0.08, 0)),
            Vector((lx + 0.08, ly - 0.08, 0)),
            Vector((lx + 0.08, ly + 0.08, height)),
            Vector((lx - 0.08, ly + 0.08, height)),
        ]
        leg_faces = [(0, 1, 2, 3)]
        leg = add_vert(scene, f"leg_{i}", leg_verts, faces=leg_faces)
        set_material(leg, "leg_mat",
                     base_color=(0.45, 0.3, 0.2),  # deep brown
                     roughness=0.6,
                     shadow_tint=(0.12, 0.08, 0.03))

    return seat, back, arm


def build_side_table(scene, size=(0.5, 0.5, 0.65)):
    """Small round or square side table."""
    w, d, h = size
    # Tabletop
    table_verts = [
        Vector((-w/2, -d/2, h)),
        Vector((w/2, -d/2, h)),
        Vector((w/2, d/2, h)),
        Vector((-w/2, d/2, h)),
    ]
    table_faces = [(0, 1, 2, 3)]
    table = add_vert(scene, "side_table", table_verts, faces=table_faces)
    set_material(table, "table_mat",
                 base_color=(0.55, 0.4, 0.3),  # dark wood
                 roughness=0.4,
                 shadow_tint=(0.15, 0.1, 0.07))

    # Leg
    leg_verts = [
        Vector((-0.08, -0.08, 0)),
        Vector((0.08, -0.08, 0)),
        Vector((0.08, 0.08, 0)),
        Vector((-0.08, 0.08, 0)),
    ]
    leg_faces = [(0, 1, 2, 3)]
    leg = add_vert(scene, "table_leg", leg_verts, faces=leg_faces)
    set_material(leg, "leg_mat",
                 base_color=(0.45, 0.3, 0.2),
                 roughness=0.6,
                 shadow_tint=(0.12, 0.08, 0.03))

    return table


def build_lamp(scene, height=1.8, shade_diameter=0.35):
    """Silver lily-shaped electric lamp fitting with small incandescent bulbs."""
    # Base column
    base_verts = [
        Vector((-0.1, -0.1, 0)),
        Vector((0.1, -0.1, 0)),
        Vector((0.1, 0.1, 0)),
        Vector((-0.1, 0.1, 0)),
    ]
    base_faces = [(0, 1, 2, 3)]
    base = add_vert(scene, "lamp_base", base_verts, faces=base_faces)
    set_material(base, "base_mat",
                 base_color=(0.88, 0.86, 0.84),  # silver
                 roughness=0.2,
                 shadow_tint=(0.3, 0.32, 0.35))

    # Column shaft
    shaft_verts = [
        Vector((-0.15, -0.15, 0.4)),
        Vector((0.15, -0.15, 0.4)),
        Vector((0.15, 0.15, 0.4)),
        Vector((-0.15, 0.15, 0.4)),
    ]
    shaft_faces = [(0, 1, 2, 3)]
    shaft = add_vert(scene, "lamp_shaft", shaft_verts, faces=shaft_faces)
    set_material(shaft, "shaft_mat",
                 base_color=(0.88, 0.86, 0.84),
                 roughness=0.2,
                 shadow_tint=(0.3, 0.32, 0.35))

    # Lily shade petals — simple curved planes around the shade
    n_petals = 6
    for i in range(n_petals):
        angle = i * 2 * math.pi / n_petals
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        # Petal panel
        petal_verts = [
            Vector((0, 0, height - 0.1)),
            Vector((shade_diameter/2 * cos_a, shade_diameter/2 * sin_a, height - 0.1)),
            Vector((shade_diameter/2 * cos_a, shade_diameter/2 * sin_a, height)),
            Vector((0, 0, height)),
        ]
        petal_faces = [(0, 1, 2, 3)]
        # Translate to position around the lamp
        mat = base.matrix_world @ Matrix.Rotation(angle, 4, 'Z')
        # Just assign a position offset
        petal = add_vert(scene, f"lamp_petal_{i}", petal_verts, faces=petal_faces)
        set_material(petal, "petal_mat",
                     base_color=(0.9, 0.88, 0.85),  # cream white
                     roughness=0.3,
                     shadow_tint=(0.45, 0.4, 0.35))

    # Bulbs — small glowing spheres at the top of the lamp
    for offset in [(0, 0, height + 0.15), (0.1, 0, height + 0.15)]:
        bulb_verts = [
            Vector(offset[0] - 0.08, offset[1] - 0.08, 0),
            Vector(offset[0] + 0.08, offset[1] - 0.08, 0),
            Vector(offset[0] + 0.08, offset[1] + 0.08, 0),
            Vector(offset[0] - 0.08, offset[1] + 0.08, 0),
        ]
        bulb_faces = [(0, 1, 2, 3)]
        bulb = add_vert(scene, "lamp_bulb", bulb_verts, faces=bulb_faces)
        mat_bulb = bpy.data.materials.new("bulb_mat")
        mat_bulb.use_nodes = True
        nodes = mat_bulb.node_tree.nodes
        links = mat_bulb.node_tree.links
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (1, 0.8, 0.5, 1)
        bsdf.inputs["Emission Strength"].default_value = 12.0
        bsdf.inputs["Emission Color"].default_value = (1, 0.8, 0.5, 1)
        bsdf.inputs["Roughness"].default_value = 0.9
        links.new(bsdf.outputs["Emission"], output.inputs["Surface"])
        bulb.active_material = mat_bulb

    return base, shaft


def build_curtains(scene, width=4.0, height=3.0, pleat_count=6):
    """Heavy curtains on a rod."""
    # Curtain rod
    rod_verts = [
        Vector((-width/2 - 0.1, 2.5, height)),
        Vector((width/2 + 0.1, 2.5, height)),
        Vector((width/2 + 0.1, 2.6, height)),
        Vector((-width/2 - 0.1, 2.6, height)),
    ]
    rod_faces = [(0, 1, 2, 3)]
    rod = add_vert(scene, "curtain_rod", rod_verts, faces=rod_faces)
    set_material(rod, "rod_mat",
                 base_color=(0.7, 0.68, 0.65),  # aged brass
                 roughness=0.3,
                 shadow_tint=(0.25, 0.28, 0.3))

    # Curtain panels — simple vertical planes
    panel_w = width / pleat_count
    for i in range(pleat_count):
        px = -width/2 + (i + 0.5) * panel_w
        # Each panel is pleated; we draw a simple folded look with two faces
        # Front face
        c_verts = [
            Vector((px - panel_w/2, 0, height)),
            Vector((px + panel_w/2, 0, height)),
            Vector((px + panel_w/2, panel_w*0.8, height)),  # gathered bottom
            Vector((px - panel_w/2, panel_w*0.8, height)),
        ]
        c_faces = [(0, 1, 2, 3)]
        panel = add_vert(scene, f"curtain_{i}", c_verts, faces=c_faces)
        set_material(panel, "curtain_mat",
                     base_color=(0.4, 0.35, 0.3),  # deep muted burgundy/blue-violet
                     roughness=0.7,
                     shadow_tint=(0.2, 0.15, 0.15))

    return rod


# ---------------------------------------------------------------------------
# Scene assembly
# ---------------------------------------------------------------------------

def build_scene(config=None):
    """Build the complete Victorian after-dinner room scene."""
    if config is None:
        config = {
            "rug_pattern": True,
            "fireplace": True,
            "chairs": True,
            "lamp": True,
            "curtains": True,
            "tables": True,
        }

    # Remove default cube
    if bpy.data.objects.get("Cube"):
        bpy.data.objects.remove(bpy.data.objects["Cube"])

    scene = bpy.context.scene
    scene.view_layers[0].use_freestyle = True

    # Enable Freestyle ink outlines globally
    enable_freestyle()

    # Camera — seated adult eye level, vertical 9:16
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 35
    cam_data.sensor_width = 32  # approximate for 9:16
    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    scene.collection.objects.link(cam_obj)

    # Position camera: eye level ~1.1m high, back enough to see the room
    cam_obj.location = (0, -7, 1.1)
    cam_obj.rotation_euler = Euler((1.35, 0, 0), 'XYZ')  # tilt down slightly

    # Aim at room centre
    aim = Vector((0, 0, 1.1))
    cam_rot = cam_obj.rotation_euler
    # Point the camera bottom at centre - approximate
    cam_obj.rotation_euler = Euler((1.4, 0, 0), 'XYZ')

    scene.camera = cam_obj

    # Lighting — simple three-point but stylised toon style
    # Key light: warm amber from upper-right
    key_light_data = bpy.data.lights.new("KeyLight", 'POINT')
    key_light_data.energy = 200
    key_light_data.color = (1.0, 0.75, 0.6)  # warm amber
    key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
    key_light_obj.location = (5, -3, 4)
    scene.collection.objects.link(key_light_obj)

    # Fill light: softer, from lower-left
    fill_light_data = bpy.data.lights.new("FillLight", 'POINT')
    fill_light_data.energy = 80
    fill_light_data.color = (0.9, 0.8, 0.75)
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light_obj.location = (-4, 2, 2)
    scene.collection.objects.link(fill_light_obj)

    # Fireplace internal fire already emits light (created above)

    # Material overrides to ensure toon look under point lights
    # (handled in set_material already)

    # Build room elements
    floor, rug = build_floor(scene, size=(10, 10), rug_pattern=config.get("rug_pattern", True))

    build_wall_panelling(scene, width=10, height=3.5, panel_width=0.5)

    if config.get("fireplace", True):
        build_fireplace(scene, width=3.0, depth=1.5, mantel_height=0.8)

    # Side tables
    if config.get("tables", True):
        build_side_table(scene, size=(0.5, 0.5, 0.65))
        build_side_table(scene, size=(0.5, 0.5, 0.65))
        # Place tables
        for ob in scene.objects:
            if ob.name.startswith("side_table"):
                # Move to flanking positions
                if "left" in ob.name.lower():
                    ob.location = (-2.5, 1.5, 0.325)
                elif "right" in ob.name.lower():
                    ob.location = (2.5, 1.5, 0.325)

    # Drinking glasses (simple spheres on tables)
    if config.get("tables", True):
        for i, pos in enumerate([(-2.2, 1.8, 0.85), (2.2, 1.8, 0.85)]):
            glass_verts = [
                Vector((-0.08, -0.08, 0)),
                Vector((0.08, -0.08, 0)),
                Vector((0.08, 0.08, 0)),
                Vector((-0.08, 0.08, 0)),
            ]
            glass_faces = [(0, 1, 2, 3)]
            glass = add_vert(scene, f"glass_{i}", glass_verts, faces=glass_faces)
            mat_glass = bpy.data.materials.new("glass_mat")
            mat_glass.use_nodes = True
            nodes = mat_glass.node_tree.nodes
            links = mat_glass.node_tree.links
            nodes.clear()
            output = nodes.new("ShaderNodeOutputMaterial")
            # Glass-like with low emission for glow
            bsdf = nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_color = (0.95, 0.85, 0.7, 1)  # pale amber
            bsdf.inputs["Transmission"].default_value = 0.9
            bsdf.inputs["Roughness"].default_value = 0.1
            links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
            # Add emission for glow
            emission = nodes.new("ShaderNodeEmission")
            emission.inputs["Color"].default_color = (1.0, 0.7, 0.4, 1)
            emission.inputs["Strength"].default_value = 3.0
            links.new(emission.outputs["Emission"], output.inputs["Surface"])
            glass.active_material = mat_glass
            glass.location = pos

    # Chairs along both sides in semicircle
    if config.get("chairs", True):
        n_chairs_per_side = 3
        armchair_width = 0.65
        armchair_depth = 0.7
        semicircle_radius = 3.0

        for side_idx in range(2):  # left and right
            for i in range(n_chairs_per_side):
                # Position on semicircle
                angle = math.pi/2 + (i - (n_chairs_per_side-1)/2) * (math.pi / (n_chairs_per_side+1))
                if side_idx == 0:  # left
                    x = -semicircle_radius * math.cos(angle)
                    z_pos = 1.1 + 0.1  # eye level
                else:  # right
                    x = semicircle_radius * math.cos(angle)
                    z_pos = 1.1 + 0.1

                # Y position along the semicircle arc
                y = semicircle_radius * math.sin(angle)

                # Create chair
                build_chair(scene,
                           height=1.0,
                           depth=armchair_depth,
                           width=armchair_width,
                           arm_height=0.75)

                # Find the last created chair and position it
                last_chair = [ob for ob in scene.objects if ob.name.startswith("seat")][-1]
                last_chair.location = (x, y, z_pos)

    # Curtains
    if config.get("curtains", True):
        build_curtains(scene, width=8.0, height=3.5, pleat_count=6)

    # Set render settings
    scene.render.resolution_x = 2160
    scene.render.resolution_y = 3840
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = False

    # Freestyle line style - firm dark ink
    ls = scene.view_layers[0].freestyle.line_set
    ls.line_width = 2.0
    ls.line_threshold = 0.0
    ls.parameters.line_width = 2.0

    # Render — Colab-friendly output path
    out_path = "/content/output/tm_scene.png"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    render_frame(scene, out_path, width=2160, height=3840, samples=64, engine="CYCLES")

    print("Scene built and rendered to:", out_path)
    return out_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(description="Time Machine Chapter 1 Victorian room builder")
    parser.add_argument("--out", default=None, help="Output PNG path")
    parser.add_argument("--samples", type=int, default=64, help="Cycles samples")
    parser.add_argument("--engine", choices=["CYCLES", "EEVEE"], default="CYCLES")
    parser.add_argument("--width", type=int, default=2160)
    parser.add_argument("--height", type=int, default=3840)
    parser.add_argument("--seed", type=int, default=None, help="Random seed (not fully used yet)")
    return parser.parse_args()


def main():
    args = parse_args()
    config = {
        "rug_pattern": True,
        "fireplace": True,
        "chairs": True,
        "lamp": True,
        "curtains": True,
        "tables": True,
    }
    build_scene(config)


if __name__ == "__main__":
    main()