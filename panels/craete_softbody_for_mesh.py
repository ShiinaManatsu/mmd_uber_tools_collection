import bpy
from ..operators.CreateMeshSoftbodyProxy import CreateClothForBreast
from bpy.props import *

vertex_group_count = 0
delimiter = ",,,"


def array_to_string(arr, delimiter=''):
    return delimiter.join(arr)


def string_to_array(s, delimiter=None):
    if delimiter is None:
        return s.split()
    else:
        return s.split(delimiter)


class SoftbodyForMeshProperty(bpy.types.PropertyGroup):
    total_vertices: IntProperty(default=500, name="Proxy Mesh Vertex Count")
    tets_density: IntProperty(default=15, name="Tets Density")
    tets_edge_weight: FloatProperty(
        default=0.5, min=0.0, max=1.0, name="Tets Edge Weight")

    vertex_group: StringProperty(default="", name="Vertex Group")
    vertex_group_0: StringProperty(default="胸上2.L", name="Vertex Group_0")
    vertex_group_1: StringProperty(default="胸上2.R", name="Vertex Group_1")

    target_count: bpy.props.IntProperty(
        name="target_count", default=5000, soft_min=100, soft_max=10000, step=20, min=1)
    adaptive_size: bpy.props.FloatProperty(
        name="adaptive_size", default=50, min=0, max=100, step=0.5, precision=0, subtype='PERCENTAGE')

    deform_name: StringProperty(default="", name="Deform Name")

    # Misc category
    symmetry_x: bpy.props.BoolProperty(
        name="X", default=True)
    symmetry_y: bpy.props.BoolProperty(
        name="Y", default=False)
    symmetry_z: bpy.props.BoolProperty(
        name="Z", default=False)


class CreateSoftbodyPanel(bpy.types.Panel):
    bl_idname = 'UBERTOOLS_PT_SoftbodyForMesh'
    bl_label = 'Softbody'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "MMD UTC"

    def draw(self, context):
        breast_props: SoftbodyForMeshProperty = bpy.context.scene.softbody_mesh
        layout = self.layout

        layout.prop(breast_props, "total_vertices")
        layout.prop(breast_props, "tets_density")
        layout.prop(breast_props, "tets_edge_weight")

        box = layout.box()
        box.label(text="Performance Reference:", icon='INFO')
        box.label(text="15fps, tets_density=15")
        box.label(text="6fps, tets_density=17")
        box.label(text="4fps, tets_density=20")

        layout.separator()

        layout.label(text="Vertex Group:")
        layout.prop(breast_props, "vertex_group_0")
        layout.prop(breast_props, "vertex_group_1")

        layout.separator()

        layout.label(text="Symmetry:")
        myrow = layout.row(align=True)
        myrow.prop(breast_props, 'symmetry_x')
        myrow.prop(breast_props, 'symmetry_y')
        myrow.prop(breast_props, 'symmetry_z')

        if context.object.type == 'MESH':
            layout.operator(CreateClothForBreast.bl_idname)


def register():
    bpy.types.Scene.softbody_mesh = bpy.props.PointerProperty(
        type=SoftbodyForMeshProperty)


def unregister():
    del bpy.types.Scene.softbody_mesh
