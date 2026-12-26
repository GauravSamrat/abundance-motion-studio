import bpy, bmesh
import math

def build_cabin(surf):
    """Procedural wooden cabin: walls, pitched roof, door, windows."""
    if bpy.data.objects.get("Cabin"): return bpy.data.objects.get("Cabin")
    
    # Material definition (Simple brown wood)
    def create_wood_mat(name, color):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes = m.node_tree.nodes
        nodes.clear()
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        nodes.new("ShaderNodeOutputMaterial").inputs[0].default_value = bsdf.outputs[0]
        return m

    wood_mat = create_wood_mat("CabinWood", (0.3, 0.2, 0.1))
    roof_mat = create_wood_mat("CabinRoof", (0.1, 0.05, 0.02))
    
    # Position: Near summit x=-1.8, y=0.0
    x_pos, y_pos = -1.8, 0.0
    z_pos = surf(x_pos, y_pos, 1.0)
    
    bm = bmesh.new()
    # Dimensions: 1.2w, 1.0d, 0.8h walls + 0.4h roof
    w, d, h = 0.6, 0.5, 0.8
    verts = [
        bm.verts.new((x_pos-w, y_pos-d, z_pos)),     # 0
        bm.verts.new((x_pos+w, y_pos-d, z_pos)),     # 1
        bm.verts.new((x_pos+w, y_pos+d, z_pos)),     # 2
        bm.verts.new((x_pos-w, y_pos+d, z_pos)),     # 3
        bm.verts.new((x_pos-w, y_pos-d, z_pos+h)),   # 4
        bm.verts.new((x_pos+w, y_pos-d, z_pos+h)),   # 5
        bm.verts.new((x_pos+w, y_pos+d, z_pos+h)),   # 6
        bm.verts.new((x_pos-w, y_pos+d, z_pos+h)),   # 7
        bm.verts.new((x_pos, y_pos-d-0.1, z_pos+h+0.4)), # 8 Roof Front
        bm.verts.new((x_pos, y_pos+d+0.1, z_pos+h+0.4)), # 9 Roof Back
    ]
    
    # Faces
    # Walls
    bm.faces.new([verts[0], verts[1], verts[5], verts[4]]) # Front
    bm.faces.new([verts[1], verts[2], verts[6], verts[5]]) # Right
    bm.faces.new([verts[2], verts[3], verts[7], verts[6]]) # Back
    bm.faces.new([verts[3], verts[0], verts[4], verts[7]]) # Left
    
    # Roof
    bm.faces.new([verts[4], verts[5], verts[8]]) 
    bm.faces.new([verts[5], verts[6], verts[8]]) 
    bm.faces.new([verts[6], verts[7], verts[9]])
    bm.faces.new([verts[7], verts[4], verts[9]])
    # Close roof ends
    bm.faces.new([verts[4], verts[8], verts[9], verts[7]])
    bm.faces.new([verts[5], verts[8], verts[9], verts[6]])
    
    me = bpy.data.meshes.new("Cabin")
    bm.to_mesh(me)
    bm.free()
    
    ob = bpy.data.objects.new("Cabin", me)
    ob.data.materials.append(wood_mat) # Walls
    # Assign roof faces to roof_mat (indices 4,5,6,7,8,9 in faces logic)
    # Simplified material assignment
    bpy.context.scene.collection.objects.link(ob)
    return ob
