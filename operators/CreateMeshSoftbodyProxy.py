import math
import bpy
import bmesh
from bpy_extras import object_utils

from ..operators.Tetrahedralizer import createTets


def clamp(value, min_val, max_val):
    """Clamps a value within a specified range [min_val, max_val]."""
    return max(min_val, min(value, max_val))


def get_vertex_group_range(mesh: bpy.types.Mesh, group: bpy.types.VertexGroup) -> tuple[float, float]:
    range_min = 1
    range_max = 0
    for vert in mesh.vertices:
        try:
            # Get original weight (default to 0.0 if not in group)
            original_weight = group.weight(vert.index)
            range_min = min(range_min, original_weight)
            range_max = max(range_max, original_weight)
        except RuntimeError:
            pass
    return (range_min, range_max)


def normalize_value(value, original_min, original_max):
    if original_max == original_min:
        return (1 + 0) / 2  # Return midpoint of target range

    normalized = ((value - original_min) /
                  (original_max - original_min)) * (1 - 0) + 0

    return max(0, min(1, normalized))


def create_vertex_group_for_breast_dynamic(obj: bpy.types.Object, src_group_names, dest_group_name, normalize=False, curve_mul=1.0, curve_pow=1.0):

    # Create a new vertex group (or clear if it exists)
    dest_group = obj.vertex_groups.get(dest_group_name)

    if dest_group:
        obj.vertex_groups.remove(dest_group)
    dest_group = obj.vertex_groups.new(name=dest_group_name)

    # Get mesh data for weight access
    mesh = obj.data

    # Combine weights from source groups
    for vert in mesh.vertices:
        for src_group_name in src_group_names:
            src_group = obj.vertex_groups.get(src_group_name)
            try:
                # Get original weight (default to 0.0 if not in group)
                src_weight = src_group.weight(vert.index)
                try:
                    dest_weight = dest_group.weight(vert.index)
                except RuntimeError:
                    dest_weight = src_weight
                dest_group.add([vert.index], max(
                    src_weight, dest_weight), 'REPLACE')
            except RuntimeError:
                pass

    if normalize:
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        obj.vertex_groups.active_index = dest_group.index
        bpy.ops.object.vertex_group_normalize()
        bpy.ops.object.mode_set(mode='OBJECT')

    if curve_mul != 1.0:
        # pow weights again for better effect
        for vert in mesh.vertices:
            try:
                dest_weight = dest_group.weight(vert.index)
                dest_weight = clamp(dest_weight * curve_mul, 0.0, 1.0)
                dest_group.add([vert.index], dest_weight, 'REPLACE')
            except RuntimeError:
                pass

    if curve_pow != 1.0:
        # pow weights again for better effect
        for vert in mesh.vertices:
            try:
                dest_weight = dest_group.weight(vert.index)
                dest_weight = pow(dest_weight, curve_pow)
                dest_group.add([vert.index], dest_weight, 'REPLACE')
            except RuntimeError:
                pass


def select_obj(obj: bpy.types.Object):
    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:
        pass
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def ensure_softbody_deformer() -> bpy.types.NodeTree:
    if bpy.data.node_groups.find("SoftbodyDeformGroup") != -1:
        return bpy.data.node_groups.get("SoftbodyDeformGroup")
    # Create a new node group
    node_group = bpy.data.node_groups.new(
        "SoftbodyDeformGroup", 'GeometryNodeTree')

    # Clear default nodes in the new node group (if any)
    for n in node_group.nodes:
        node_group.nodes.remove(n)

    nodes = node_group.nodes
    links = node_group.links

    # === Create Nodes ===
    group_in: bpy.types.NodeGroupInput = nodes.new("NodeGroupInput")
    group_in.location = (-600, 0)

    group_out: bpy.types.NodeGroupOutput = nodes.new("NodeGroupOutput")
    group_out.location = (600, 0)

    # Create the actual geometry and object info nodes
    object_info_ref = nodes.new("GeometryNodeObjectInfo")
    object_info_ref.location = (-400, 200)
    object_info_ref.inputs[1].default_value = False  # Original space

    object_info_softbody = nodes.new("GeometryNodeObjectInfo")
    object_info_softbody.location = (-400, -200)
    object_info_softbody.inputs[1].default_value = False  # Original space

    position_node = nodes.new("GeometryNodeInputPosition")
    position_node.location = (-200, -400)

    sample_nearest = nodes.new("GeometryNodeSampleNearest")
    sample_nearest.location = (0, -200)
    sample_nearest.domain = 'POINT'

    sample_index = nodes.new("GeometryNodeSampleIndex")
    sample_index.location = (200, 0)
    sample_index.data_type = 'FLOAT_VECTOR'
    sample_index.domain = 'POINT'

    set_position = nodes.new("GeometryNodeSetPosition")
    set_position.location = (400, 0)

    # === Define Inputs and Outputs via the NodeGroupInput and NodeGroupOutput ===
    # Inputs are attached to the Group Input node
    # This step must be done **after** creating the group input node.
    node_group.interface.new_socket(
        name="Geometry",
        in_out='INPUT',
        socket_type='NodeSocketGeometry'  # Example: Float socket
    )
    node_group.interface.new_socket(
        name="SoftbodyRef",
        in_out='INPUT',
        socket_type='NodeSocketObject'  # Example: Float socket
    )
    node_group.interface.new_socket(
        name="Softbody",
        in_out='INPUT',
        socket_type='NodeSocketObject'  # Example: Float socket
    )

    node_group.interface.new_socket(
        name="Geometry",
        in_out='OUTPUT',
        socket_type='NodeSocketGeometry'  # Example: Float socket
    )

    # === Make Links ===
    # Link Group Input to Set Position Geometry
    links.new(group_in.outputs["Geometry"], set_position.inputs["Geometry"])
    links.new(set_position.outputs["Geometry"], group_out.inputs["Geometry"])

    # Link Group Input Softbody and SoftbodyRef to Object Info nodes
    links.new(group_in.outputs["SoftbodyRef"],
              object_info_ref.inputs["Object"])
    links.new(group_in.outputs["Softbody"],
              object_info_softbody.inputs["Object"])

    # Sample Nearest setup
    links.new(object_info_ref.outputs["Geometry"],
              sample_nearest.inputs["Geometry"])
    links.new(position_node.outputs["Position"],
              sample_index.inputs["Value"])

    # Sample Index setup
    links.new(
        object_info_softbody.outputs["Geometry"], sample_index.inputs["Geometry"])
    links.new(sample_nearest.outputs["Index"], sample_index.inputs["Index"])
    links.new(
        object_info_softbody.outputs["Geometry"], sample_index.inputs["Geometry"])

    # Connect Sample Index result to Set Position
    links.new(sample_index.outputs["Value"], set_position.inputs["Position"])

    # Connect Group Input Geometry to Set Position
    links.new(group_in.outputs["Geometry"], set_position.inputs["Geometry"])

    return node_group


def transfer_vertex_group_weights(obj_from: bpy.types.Object, obj_to: bpy.types.Object):
    select_obj(obj_to)
    obj_from.select_set(True)
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.data_transfer(use_reverse_transfer=True, data_type='VGROUP_WEIGHTS',
                                 vert_mapping='POLYINTERP_NEAREST', layers_select_src='NAME', layers_select_dst='ALL')
    bpy.ops.object.mode_set(mode="OBJECT")


def add_softbody(obj: bpy.types.Object):
    select_obj(obj)
    bpy.ops.object.modifier_add(type='SOFT_BODY')
    softbody: bpy.types.SoftBodyModifier = bpy.context.object.modifiers[-1]

    softbody.settings.friction = 40
    softbody.settings.mass = 1.2

    softbody.settings.vertex_group_goal = "BreastGoal"

    softbody.settings.goal_spring = 0.2
    softbody.settings.goal_friction = 10

    softbody.settings.goal_default = 1
    softbody.settings.goal_min = 0
    softbody.settings.goal_max = 1

    softbody.settings.use_edges = True
    softbody.settings.pull = 0.2
    softbody.settings.push = 0.3
    softbody.settings.damping = 10
    softbody.settings.plastic = 0
    softbody.settings.bend = 0
    softbody.settings.spring_length = 0

    softbody.settings.use_edge_collision = False
    softbody.settings.use_face_collision = False

    softbody.settings.use_stiff_quads = False

    softbody.settings.use_self_collision = True
    # softbody.settings.ball_size = 0.45

    softbody.settings.effector_weights.gravity = 0.3

    if bpy.context.scene.frame_end < 300:
        softbody.point_cache.frame_end = 9999
    else:
        softbody.point_cache.frame_end = bpy.context.scene.frame_end


def switch_to_physics():
    for area in bpy.context.screen.areas:
        if area.type == 'PROPERTIES':
            area.spaces[0].context = 'PHYSICS'
            break


def delete_loose(obj: bpy.types.Object):
    select_obj(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")


class CreateClothForBreast(bpy.types.Operator):
    bl_idname = "ubertools.create_mesh_softbody_proxy"
    bl_label = "Create Softbody"
    bl_description = "Create softbody proxy mesh, then assign to mesh softbody."
    bl_options = {'REGISTER', 'UNDO'}

    EXPAND_SELECTION_TIMES = 2
    remesh_times = 0
    TOTAL_REMESH_TIME = 2
    remeshed_mesh = []

    separated_mesh: bpy.types.Object = None
    deform_applied_mesh: bpy.types.Object = None
    armatureObj: bpy.types.Object = None
    breast_mesh_for_remesh: bpy.types.Object = None

    fine_remeshed_mesh: bpy.types.Object = None
    tet_mesh: bpy.types.Object = None
    tet_ref_mesh: bpy.types.Object = None

    def excute_remesh_loop(self):
        print(f"remeshing: {bpy.context.active_object}")
        if self.remesh_times > 0:
            print(f"remesh append: {bpy.context.active_object}")
            self.remeshed_mesh.append(bpy.context.active_object)
        if self.remesh_times < self.TOTAL_REMESH_TIME:
            self.remesh_times += 1
            bpy.types.Scene.remesh_callback = self.excute_remesh_loop
            bpy.ops.ubertools.remesh()
        else:
            del bpy.types.Scene.remesh_callback
            self.after_remesh()

    def volume_to_mass(self, obj: bpy.types.Object) -> float:
        bm = bmesh.new()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        bm.from_object(obj, depsgraph)
        volume = bm.calc_volume()*100
        bm.free()

        # Define the known data points as (x, y) pairs, sorted by x
        data_points = [
            (0.364890316, 0.5),
            (0.418688568, 0.7),
            (0.44210349195108, 1.2)
        ]

        mass = 0

        # If x is exactly one of our data points, return the corresponding y
        for point_x, point_y in data_points:
            if volume == point_x:
                mass = point_y

        # Check if x is outside our data range
        if volume < data_points[0][0]:
            # Extrapolate below first point (not recommended but provided)
            x0, y0 = data_points[0]
            x1, y1 = data_points[1]
            mass = y0 + (volume - x0) * (y1 - y0) / (x1 - x0)
        elif volume > data_points[-1][0]:
            # Extrapolate above last point (not recommended but provided)
            x0, y0 = data_points[-2]
            x1, y1 = data_points[-1]
            mass = y1 + (volume - x1) * (y1 - y0) / (x1 - x0)
        else:
            # Find the interval where x lies and perform linear interpolation
            for i in range(len(data_points) - 1):
                x0, y0 = data_points[i]
                x1, y1 = data_points[i + 1]
                if x0 <= volume <= x1:
                    mass = y0 + (volume - x0) * (y1 - y0) / (x1 - x0)

        # Should never reach here if data_points is properly sorted
        return max(mass, 0.1)

    def create_softbody_goal(self, obj: bpy.types.Object):
        #   Add deform bind vertex group
        select_obj(obj)

        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.region_to_loop()

        for i in range(self.EXPAND_SELECTION_TIMES):
            bpy.ops.mesh.select_more()

        obj.vertex_groups.new(
            name="BreastGoal").name
        bpy.ops.object.vertex_group_assign()

        bpy.ops.object.mode_set(mode='OBJECT')

    def mix_weight(self, obj: bpy.types.Object, a, b):
        select_obj(obj)
        bpy.ops.object.modifier_add(type='VERTEX_WEIGHT_MIX')
        weight_mix: bpy.types.VertexWeightMixModifier = bpy.context.object.modifiers[-1]
        weight_mix.vertex_group_a = a
        weight_mix.vertex_group_b = b
        weight_mix.mix_set = 'B'
        weight_mix.mix_mode = 'ADD'
        bpy.ops.object.modifier_apply(modifier=weight_mix.name)

    def after_remesh(self):

        self.fine_remeshed_mesh = bpy.context.active_object

        for m in self.remeshed_mesh[:-1]:
            try:
                bpy.data.objects.remove(m, do_unlink=True)
            except Exception as e:
                print(e)

        #   Transfer data from source mesh
        select_obj(self.fine_remeshed_mesh)
        bpy.ops.object.modifier_add(type='DATA_TRANSFER')
        data_transfer: bpy.types.DataTransferModifier = bpy.context.object.modifiers[-1]
        data_transfer.data_types_verts = {'VGROUP_WEIGHTS'}
        data_transfer.object = self.separated_mesh
        bpy.ops.object.datalayout_transfer(modifier="DataTransfer")
        bpy.ops.object.modifier_apply(modifier=data_transfer.name)

        self.fine_remeshed_mesh.vertex_groups.remove(
            self.fine_remeshed_mesh.vertex_groups[bpy.context.scene.softbody_mesh.vertex_group_0])
        self.fine_remeshed_mesh.vertex_groups.remove(
            self.fine_remeshed_mesh.vertex_groups[bpy.context.scene.softbody_mesh.vertex_group_1])

        #   Config softbody
        self.create_softbody_goal(self.fine_remeshed_mesh)

        create_vertex_group_for_breast_dynamic(
            self.fine_remeshed_mesh, ["BreastWeightCombined"], "BreastDynamicGoal", normalize=True, curve_mul=1.2, curve_pow=0.2)

        deformer = ensure_softbody_deformer()

        select_obj(self.fine_remeshed_mesh)

        density = bpy.context.scene.softbody_mesh.tets_density
        tetMesh = createTets(density, math.pow(10.0, -3), True, 0.8)
        self.tet_ref_mesh = object_utils.object_data_add(bpy.context, tetMesh)
        self.tet_ref_mesh.name = "SoftbodyRef"

        transfer_vertex_group_weights(
            self.fine_remeshed_mesh, self.tet_ref_mesh)

        delete_loose(self.tet_ref_mesh)
        select_obj(self.tet_ref_mesh)
        bpy.ops.object.modifier_add(type='ARMATURE')
        armature: bpy.types.ArmatureModifier = bpy.context.object.modifiers[-1]
        armature.object = self.armatureObj

        bpy.ops.object.duplicate()
        self.tet_mesh = bpy.context.active_object
        self.tet_mesh.name = "Softbody"
        add_softbody(self.tet_mesh)

        select_obj(self.fine_remeshed_mesh)

        bpy.ops.object.modifier_add(type='ARMATURE')
        armature: bpy.types.ArmatureModifier = bpy.context.object.modifiers[-1]
        armature.object = self.armatureObj

        triangulate: bpy.types.TriangulateModifier = self.fine_remeshed_mesh.modifiers.new(
            "Triangulate", "TRIANGULATE")
        triangulate.quad_method = "BEAUTY"
        triangulate.ngon_method = "BEAUTY"

        go: bpy.types.NodesModifier = self.fine_remeshed_mesh.modifiers.new(
            "SoftbodyDeform", "NODES")
        go.node_group = deformer
        go["Socket_1"] = self.tet_ref_mesh
        go["Socket_2"] = self.tet_mesh

        bpy.types.SmoothModifier = self.fine_remeshed_mesh.modifiers.new(
            "SoftbodySmooth", "CORRECTIVE_SMOOTH")

        #   Config source mesh
        select_obj(self.separated_mesh)

        bpy.ops.object.modifier_add(type='SURFACE_DEFORM')
        deform: bpy.types.SurfaceDeformModifier = bpy.context.object.modifiers[-1]
        deform.target = self.fine_remeshed_mesh
        deform.vertex_group = "BreastDynamicGoal"
        deform.use_sparse_bind = True
        bpy.context.scene.softbody_mesh.deform_name = deform.name
        bpy.ops.object.surfacedeform_bind(modifier=deform.name)
        self.separated_mesh.hide_set(False)
        bpy.data.objects.remove(
            self.breast_mesh_for_remesh, do_unlink=True)

        self.fine_remeshed_mesh.hide_render = True
        self.fine_remeshed_mesh.hide_viewport = True
        # self.fine_remeshed_mesh.display_type = "WIRE"
        self.tet_ref_mesh.hide_render = True
        self.tet_ref_mesh.hide_viewport = True
        self.tet_mesh.hide_render = True
        self.tet_mesh.hide_viewport = True

        select_obj(self.tet_mesh)
        switch_to_physics()

    def execute(self, context):
        self.remesh_times = 0
        self.remeshed_mesh = []
        self.separated_mesh = None
        self.armatureObj = None
        self.breast_mesh_for_remesh = None
        self.fine_remeshed_mesh = None
        self.tet_mesh = None
        self.tet_ref_mesh = None

        breast_props = bpy.context.scene.softbody_mesh
        total_vertices = breast_props.total_vertices
        vertex_group_0: str = breast_props.vertex_group_0
        vertex_group_1: str = breast_props.vertex_group_1

        mesh_obj = bpy.context.active_object
        self.armatureObj = mesh_obj.parent

        #   Separete softbody mesh
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type="VERT")
        bpy.ops.mesh.select_all(action='DESELECT')

        bpy.ops.mesh.select_all(action='SELECT')
        # bpy.ops.mesh.remove_doubles()
        bpy.ops.mesh.select_all(action='DESELECT')

        mesh_obj.vertex_groups.active_index = mesh_obj.vertex_groups[vertex_group_0].index
        bpy.ops.object.vertex_group_select()
        mesh_obj.vertex_groups.active_index = mesh_obj.vertex_groups[vertex_group_1].index
        bpy.ops.object.vertex_group_select()
        # bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type='FACE')

        #   expand select to hide deform artifacts
        for i in range(self.EXPAND_SELECTION_TIMES):
            bpy.ops.mesh.select_more()

        bpy.ops.mesh.separate(type='SELECTED')
        bpy.ops.object.mode_set(mode='OBJECT')

        self.separated_mesh = bpy.context.selected_objects[1]
        print(f"separated_mesh------------------:{self.separated_mesh}")

        #   Add deform vertex group
        self.create_softbody_goal(self.separated_mesh)

        breast_combined_name = self.separated_mesh.vertex_groups.new(
            name="BreastWeightCombined").name
        self.mix_weight(self.separated_mesh,
                        breast_combined_name, vertex_group_0)
        self.mix_weight(self.separated_mesh,
                        breast_combined_name, vertex_group_1)

        create_vertex_group_for_breast_dynamic(
            self.separated_mesh, ["BreastWeightCombined"], "BreastDynamicGoal", normalize=True, curve_mul=1.2, curve_pow=0.2)

        #   Duplicate for remeshing
        select_obj(self.separated_mesh)
        bpy.ops.object.duplicate()
        self.breast_mesh_for_remesh = bpy.context.active_object
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type="VERT")
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.remove_doubles()
        bpy.ops.mesh.select_all(action='DESELECT')
        select_obj(self.breast_mesh_for_remesh)

        #   Start remeshing
        bpy.context.scene.softbody_mesh.target_count = total_vertices
        bpy.context.scene.softbody_mesh.adaptive_size = 0

        self.excute_remesh_loop()

        #   Do the tetrahedralizing

        return {'FINISHED'}
