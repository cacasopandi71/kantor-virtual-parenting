"""Generate an articulated Albiruni human blockout in Blender.

Run with:
  blender --background --python scripts/blender/create_albiruni_rigged_blockout.py

This is an anatomy/rig-validation prototype, NOT a production human asset.
Overlapping body volumes are voxel-remeshed into one surface and assigned
distance-blended two-bone weights. It does not provide realistic anatomy,
final materials, or production animation.
Requires Blender 3.6+.
"""
from __future__ import annotations

import math
import os
import bpy
from mathutils import Vector

COLLECTION_NAME = "ALBIRUNI_RIGGED_BLOCKOUT"
ARMATURE_NAME = "Albiruni_Humanoid_Rig"
MESH_NAME = "Albiruni_Blockout_Mesh"


def clear_collection():
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection:
        for obj in list(collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(collection)
    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)
    return collection


def link_only(obj, collection):
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def create_armature(collection):
    arm_data = bpy.data.armatures.new(ARMATURE_NAME)
    arm_obj = bpy.data.objects.new(ARMATURE_NAME, arm_data)
    collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    bones = {}
    specs = [
        ("root", (0, 0, 0.05), (0, 0, 0.95), None),
        ("pelvis", (0, 0, 0.88), (0, 0, 1.18), "root"),
        ("spine", (0, 0, 1.08), (0, 0, 1.48), "pelvis"),
        ("chest", (0, 0, 1.42), (0, 0, 1.72), "spine"),
        ("neck", (0, 0, 1.68), (0, 0, 1.82), "chest"),
        ("head", (0, 0, 1.78), (0, 0, 2.08), "neck"),
    ]
    for side, sign in (("L", 1), ("R", -1)):
        # Clavicles create a shoulder pivot instead of attaching the arm directly
        # to the chest. Finger chains are structural rig controls for later hand
        # meshes; the current blockout palm is not yet finger-deformed.
        specs.extend([
            (f"clavicle.{side}", (sign * .08, 0, 1.66), (sign * .25, 0, 1.63), "chest"),
            (f"upper_arm.{side}", (sign * .22, 0, 1.63), (sign * .48, 0, 1.38), f"clavicle.{side}"),
            (f"forearm.{side}", (sign * .48, 0, 1.38), (sign * .68, 0, 1.12), f"upper_arm.{side}"),
            (f"hand.{side}", (sign * .68, 0, 1.12), (sign * .76, 0, 1.02), f"forearm.{side}"),
            (f"thigh.{side}", (sign * .11, 0, .98), (sign * .13, 0, .55), "pelvis"),
            (f"shin.{side}", (sign * .13, 0, .55), (sign * .13, 0, .12), f"thigh.{side}"),
            (f"foot.{side}", (sign * .13, 0, .12), (sign * .13, -.22, .08), f"shin.{side}"),
        ])
        finger_offsets = {
            "thumb": (sign * .055, .015, 1.205, sign * .10),
            "index": (sign * .035, -.045, 1.075, sign * .025),
            "middle": (sign * .010, -.05, 1.065, sign * .008),
            "ring": (sign * -.018, -.045, 1.055, -sign * .012),
            "pinky": (sign * -.043, -.025, 1.045, -sign * .035),
        }
        for finger, (x, y, z, spread) in finger_offsets.items():
            start = (sign * .73 + x, y, z)
            if finger == "thumb":
                points = [start, (start[0] + spread * .42, y - .045, z - .012),
                          (start[0] + spread * .78, y - .085, z - .025),
                          (start[0] + spread, y - .12, z - .035)]
            else:
                points = [start, (start[0] + spread * .35, y - .045, z),
                          (start[0] + spread * .7, y - .09, z - .004),
                          (start[0] + spread, y - .135, z - .008)]
            parent = f"hand.{side}"
            for segment in range(3):
                name = f"finger.{finger}.{segment + 1:02d}.{side}"
                specs.append((name, points[segment], points[segment + 1], parent))
                parent = name

    for name, head, tail, parent in specs:
        bone = arm_data.edit_bones.new(name)
        bone.head = head
        bone.tail = tail
        if parent:
            bone.parent = arm_data.edit_bones[parent]
            bone.use_connect = False
        bones[name] = bone

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.show_in_front = True
    arm_obj.select_set(False)
    return arm_obj


def add_weighted_sphere(name, bone_name, location, scale, collection, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    group = obj.vertex_groups.new(name=bone_name)
    group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    link_only(obj, collection)
    return obj


def add_weighted_limb(name, bone_name, start, end, radius, collection, material):
    a, b = Vector(start), Vector(end)
    midpoint = (a + b) * 0.5
    direction = b - a
    obj = add_weighted_sphere(
        name, bone_name, midpoint,
        (radius, radius, max(direction.length * 0.62, radius)),
        collection, material,
    )
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = direction.to_track_quat("Z", "Y")
    return obj


def make_pbr_material(name, color, roughness=0.65, metallic=0.0):
    """Create a Blender Principled material with explicit PBR parameters."""
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (*color, 1.0)
        principled.inputs["Roughness"].default_value = roughness
        principled.inputs["Metallic"].default_value = metallic
    return material


def attach_head_detail(name, location, scale, material, collection, armature):
    """Add a separate, head-bone-weighted facial/hair detail mesh."""
    obj = add_weighted_sphere(name, "head", location, scale, collection, material)
    modifier = obj.modifiers.new("Humanoid_Armature", "ARMATURE")
    modifier.object = armature
    modifier.use_vertex_groups = True
    obj.parent = armature
    obj["asset_stage"] = "facial-detail-prototype"
    obj["production_ready"] = False
    return obj


def attach_rig_detail(name, bone_name, location, scale, material, collection, armature, stage):
    """Add a small garment detail weighted to its supporting body bone."""
    obj = add_weighted_sphere(name, bone_name, location, scale, collection, material)
    modifier = obj.modifiers.new("Humanoid_Armature", "ARMATURE")
    modifier.object = armature
    modifier.use_vertex_groups = True
    obj.parent = armature
    obj["asset_stage"] = stage
    obj["production_ready"] = False
    return obj


def build_head_details(collection, armature):
    """Build readable facial landmarks as independently shaded head-rigged meshes."""
    skin = make_pbr_material("Face_Skin_PBR", (0.48, 0.27, 0.19), 0.78)
    hair = make_pbr_material("Hair_Dark_PBR", (0.035, 0.022, 0.018), 0.88)
    eye_white = make_pbr_material("Eye_White_PBR", (0.82, 0.78, 0.70), 0.32)
    iris = make_pbr_material("Iris_Brown_PBR", (0.12, 0.055, 0.025), 0.38)
    pupil = make_pbr_material("Pupil_PBR", (0.008, 0.006, 0.005), 0.2)
    brow = make_pbr_material("Brow_PBR", (0.055, 0.032, 0.024), 0.9)
    lips = make_pbr_material("Natural_Lips_PBR", (0.30, 0.105, 0.085), 0.72)

    # Face looks toward negative Y, matching the office camera's front view.
    for side, sign in (("L", -1), ("R", 1)):
        x = sign * 0.057
        attach_head_detail(f"Ear_{side}", (sign * 0.139, -0.005, 1.94),
                           (0.025, 0.035, 0.055), skin, collection, armature)
        attach_head_detail(f"EyeSocket_{side}", (x, -0.113, 1.982),
                           (0.039, 0.021, 0.027), skin, collection, armature)
        attach_head_detail(f"EyeWhite_{side}", (x, -0.132, 1.982),
                           (0.027, 0.014, 0.017), eye_white, collection, armature)
        attach_head_detail(f"Iris_{side}", (x, -0.145, 1.982),
                           (0.012, 0.007, 0.013), iris, collection, armature)
        attach_head_detail(f"Pupil_{side}", (x, -0.151, 1.982),
                           (0.0055, 0.004, 0.007), pupil, collection, armature)
        attach_head_detail(f"Eyebrow_{side}", (x, -0.121, 2.018),
                           (0.035, 0.012, 0.009), brow, collection, armature)

    attach_head_detail("Nose_Bridge", (0, -0.126, 1.951),
                       (0.016, 0.025, 0.039), skin, collection, armature)
    attach_head_detail("Nose_Tip", (0, -0.151, 1.934),
                       (0.019, 0.019, 0.016), skin, collection, armature)
    # Subtle cheek, jaw and lip volumes soften the spherical blockout face.
    for side, sign in (("L", -1), ("R", 1)):
        attach_head_detail(f"Cheek_{side}", (sign * 0.078, -0.105, 1.925),
                           (0.052, 0.027, 0.045), skin, collection, armature)
    attach_head_detail("Jaw_Transition", (0, -0.075, 1.875),
                       (0.092, 0.071, 0.065), skin, collection, armature)
    attach_head_detail("Upper_Lip", (0, -0.151, 1.895),
                       (0.032, 0.012, 0.008), lips, collection, armature)
    attach_head_detail("Lower_Lip", (0, -0.149, 1.882),
                       (0.028, 0.011, 0.007), lips, collection, armature)
    attach_head_detail("Hair_Cap", (0, 0.006, 2.075),
                       (0.146, 0.139, 0.105), hair, collection, armature)
    attach_head_detail("Hair_Frontline", (0, -0.108, 2.047),
                       (0.116, 0.032, 0.043), hair, collection, armature)


def build_garment_details(collection, armature):
    """Add restrained, rigged shirt details to the humanoid clothing blockout."""
    trim = make_pbr_material("Garment_Trim_PBR", (0.19, 0.29, 0.34), 0.82)
    button = make_pbr_material("Garment_Button_PBR", (0.72, 0.66, 0.52), 0.42)
    # Collar tips sit on the front of the upper chest; the placket follows spine.
    for side, sign in (("L", -1), ("R", 1)):
        attach_rig_detail(f"Shirt_Collar_{side}", "chest",
                          (sign * 0.075, -0.151, 1.685),
                          (0.045, 0.014, 0.025), trim, collection, armature,
                          "garment-detail-prototype")
        attach_rig_detail(f"Shirt_Cuff_{side}", f"forearm.{side}",
                          (sign * 0.635, -0.006, 1.175),
                          (0.035, 0.073, 0.038), trim, collection, armature,
                          "garment-detail-prototype")
    for index, z in enumerate((1.59, 1.52, 1.45), start=1):
        attach_rig_detail(f"Shirt_Button_{index}", "spine",
                          (0, -0.164, z), (0.009, 0.008, 0.009),
                          button, collection, armature,
                          "garment-detail-prototype")


def build_hand_finger_details(collection, armature):
    """Create independently weighted finger segments attached to the hand rig."""
    skin = make_pbr_material("Finger_Skin_PBR", (0.48, 0.27, 0.19), 0.78)
    finger_offsets = {
        "thumb": (0.055, 0.015, 1.205, 0.10),
        "index": (0.035, -0.045, 1.075, 0.025),
        "middle": (0.010, -0.05, 1.065, 0.008),
        "ring": (-0.018, -0.045, 1.055, -0.012),
        "pinky": (-0.043, -0.025, 1.045, -0.035),
    }
    for side, sign in (("L", 1), ("R", -1)):
        for finger, (offset_x, y, z, spread) in finger_offsets.items():
            x = sign * offset_x
            start = (sign * .73 + x, y, z)
            if finger == "thumb":
                points = [start, (start[0] + sign * spread * .42, y - .045, z - .012),
                          (start[0] + sign * spread * .78, y - .085, z - .025),
                          (start[0] + sign * spread, y - .12, z - .035)]
            else:
                points = [start, (start[0] + sign * spread * .35, y - .045, z),
                          (start[0] + sign * spread * .7, y - .09, z - .004),
                          (start[0] + sign * spread, y - .135, z - .008)]
            for segment in range(3):
                bone_name = f"finger.{finger}.{segment + 1:02d}.{side}"
                obj = add_weighted_limb(
                    f"FingerMesh_{finger}_{segment + 1:02d}_{side}",
                    bone_name, points[segment], points[segment + 1],
                    .018 if finger != "thumb" else .022,
                    collection, skin,
                )
                modifier = obj.modifiers.new("Humanoid_Armature", "ARMATURE")
                modifier.object = armature
                modifier.use_vertex_groups = True
                obj.parent = armature
                obj["asset_stage"] = "finger-deformation-prototype"
                obj["production_ready"] = False


def build_character(collection, armature):
    # Apply a consistent Principled PBR baseline to the complete body,
    # not only the separately authored facial landmarks.
    skin = make_pbr_material("Blockout_Skin_PBR", (0.48, 0.27, 0.19), 0.78)
    fabric = make_pbr_material("Blockout_Fabric_PBR", (0.10, 0.22, 0.30), 0.86)
    dark = make_pbr_material("Blockout_Dark_PBR", (0.045, 0.055, 0.065), 0.72)

    parts = []
    parts.append(add_weighted_sphere("Pelvis", "pelvis", (0, 0, 1.02), (.22, .14, .19), collection, fabric))
    parts.append(add_weighted_sphere("Torso", "spine", (0, 0, 1.43), (.28, .16, .39), collection, fabric))
    parts.append(add_weighted_sphere("Chest", "chest", (0, 0, 1.60), (.30, .17, .22), collection, fabric))
    parts.append(add_weighted_sphere("Neck", "neck", (0, 0, 1.77), (.085, .085, .13), collection, skin))
    parts.append(add_weighted_sphere("Head", "head", (0, 0, 1.94), (.14, .13, .20), collection, skin))

    for side, sign in (("L", 1), ("R", -1)):
        parts.append(add_weighted_limb(f"UpperArm_{side}", f"upper_arm.{side}", (sign*.23, 0, 1.62), (sign*.48, 0, 1.38), .095, collection, fabric))
        parts.append(add_weighted_limb(f"Forearm_{side}", f"forearm.{side}", (sign*.48, 0, 1.38), (sign*.68, 0, 1.12), .072, collection, fabric))
        parts.append(add_weighted_sphere(f"Hand_{side}", f"hand.{side}", (sign*.73, -.01, 1.06), (.092, .047, .066), collection, skin))
        parts.append(add_weighted_limb(f"Thigh_{side}", f"thigh.{side}", (sign*.11, 0, .98), (sign*.13, 0, .55), .115, collection, fabric))
        parts.append(add_weighted_limb(f"Shin_{side}", f"shin.{side}", (sign*.13, 0, .55), (sign*.13, 0, .12), .075, collection, fabric))
        parts.append(add_weighted_sphere(f"Shoe_{side}", f"foot.{side}", (sign*.13, -.09, .08), (.085, .16, .07), collection, dark))

    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    mesh = bpy.context.object
    mesh.name = MESH_NAME

    # The active source part can have a non-zero origin. Bake its transform
    # before parenting so mesh vertices and armature bones share one space.
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Fuse overlapping body volumes into one continuous surface. This remains
    # a blockout surface, but removes the visibly disconnected ellipsoid seams.
    remesh = mesh.modifiers.new("Continuous_Body_Voxel_Remesh", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = 0.035
    remesh.use_smooth_shade = True
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.modifier_apply(modifier=remesh.name)

    # Voxel fusion can leave a slightly faceted silhouette at limb and torso
    # transitions. Apply a restrained smoothing pass before weights are built,
    # so the continuous surface keeps clean deformation groups and avoids
    # smoothing the separately rigged fingers, face, or garment details.
    silhouette = mesh.modifiers.new("Silhouette_Transition_Soften", "SMOOTH")
    silhouette.factor = 0.35
    silhouette.iterations = 2
    bpy.ops.object.modifier_apply(modifier=silhouette.name)
    for polygon in mesh.data.polygons:
        polygon.use_smooth = True

    assign_smooth_bone_weights(mesh, armature)
    modifier = mesh.modifiers.new("Humanoid_Armature", "ARMATURE")
    modifier.object = armature
    modifier.use_vertex_groups = True
    mesh.parent = armature
    mesh["asset_stage"] = "continuous-surface-rig-blockout"
    mesh["weighting"] = "distance-blended-two-bone-prototype"
    mesh["production_ready"] = False
    build_head_details(collection, armature)
    build_garment_details(collection, armature)
    build_hand_finger_details(collection, armature)
    return mesh


def point_segment_distance(point, start, end):
    segment = end - start
    length_squared = segment.length_squared
    if length_squared <= 1e-12:
        return (point - start).length
    factor = max(0.0, min(1.0, (point - start).dot(segment) / length_squared))
    projection = start + factor * segment
    return (point - projection).length


def assign_smooth_bone_weights(mesh, armature):
    """Assign normalized two-bone distance weights to the remeshed surface."""
    for group in list(mesh.vertex_groups):
        mesh.vertex_groups.remove(group)

    deform_bones = [
        bone for bone in armature.data.bones
        if bone.name != "root"
    ]
    if not deform_bones:
        raise RuntimeError("No deform bones available for skin weighting")

    groups = {
        bone.name: mesh.vertex_groups.new(name=bone.name)
        for bone in deform_bones
    }
    bone_segments = [
        (bone.name, bone.head_local.copy(), bone.tail_local.copy())
        for bone in deform_bones
    ]

    for vertex in mesh.data.vertices:
        point = vertex.co
        ranked = sorted(
            (
                (point_segment_distance(point, head, tail), name)
                for name, head, tail in bone_segments
            ),
            key=lambda item: item[0],
        )[:2]
        raw = [
            1.0 / ((distance + 0.035) ** 2)
            for distance, _name in ranked
        ]
        total = sum(raw)
        if total <= 0.0:
            raise RuntimeError(f"Unable to calculate skin weights for vertex {vertex.index}")
        for (_distance, name), weight in zip(ranked, raw):
            groups[name].add([vertex.index], weight / total, "REPLACE")


def apply_seated_leg_ik(armature):
    """Create a seated lower-body pose with both knees flexed toward the desk."""
    collection = armature.users_collection[0]
    targets = {}
    for side, sign in (("L", 1), ("R", -1)):
        target = bpy.data.objects.new(f"Seated_Ankle_Target_{side}", None)
        target.empty_display_type = "SPHERE"
        target.empty_display_size = 0.045
        target.location = (sign * 0.13, -0.42, 0.018)
        collection.objects.link(target)

        pole = bpy.data.objects.new(f"Seated_Knee_Pole_{side}", None)
        pole.empty_display_type = "CIRCLE"
        pole.empty_display_size = 0.06
        pole.location = (sign * 0.13, -0.85, 0.55)
        collection.objects.link(pole)

        foot = armature.pose.bones.get(f"foot.{side}")
        if foot is None:
            raise RuntimeError(f"Missing foot bone for seated pose: {side}")
        # Put IK on the foot bone so the solver controls the complete chain:
        # foot -> shin -> thigh. The target represents the toe-end of the foot,
        # allowing the shoe to remain attached and the sole to be grounded.
        constraint = foot.constraints.new("IK")
        constraint.name = f"Seated_Leg_IK_{side}"
        constraint.target = target
        constraint.pole_target = pole
        constraint.chain_count = 3
        constraint.use_stretch = False
        constraint.iterations = 128
        targets[side] = target

    armature["pose_profile"] = "seated-lower-body-ik-prototype"
    armature["pose_profile_production_ready"] = False
    bpy.context.view_layer.update()
    return targets


def apply_seated_torso_pose(armature):
    """Add a restrained forward working lean to the seated torso prototype."""
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    pose = armature.pose.bones
    # The armature is Z-up and faces -Y. Positive local X rotation on these
    # upright torso bones creates a small forward lean without changing the
    # desk targets; arm and leg IK are solved after this pose is applied.
    for name, degrees in (("pelvis", 3.0), ("spine", 5.0), ("chest", 2.0)):
        bone = pose.get(name)
        if bone is None:
            raise RuntimeError(f"Missing torso bone for seated pose: {name}")
        bone.rotation_mode = "XYZ"
        bone.rotation_euler[0] = math.radians(degrees)
    bpy.ops.object.mode_set(mode="OBJECT")
    armature.select_set(False)
    bpy.context.view_layer.update()
    armature["torso_pose_profile"] = "seated-forward-lean-prototype"
    armature["torso_pose_production_ready"] = False
    print(
        "ALBIRUNI_SEATED_TORSO_POSE_APPLIED",
        "pelvis_deg=3.0 spine_deg=5.0 chest_deg=2.0",
    )


def validate_seated_leg_pose(armature, targets):
    """Check knee bend direction and ankle IK convergence for both legs."""
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    for side in ("L", "R"):
        thigh = armature.pose.bones.get(f"thigh.{side}")
        foot = armature.pose.bones.get(f"foot.{side}")
        if thigh is None or foot is None:
            raise RuntimeError(f"Seated pose is missing leg/foot bones: {side}")
        knee = armature.matrix_world @ thigh.tail
        hip = armature.matrix_world @ thigh.head
        foot_end = armature.matrix_world @ foot.tail
        target = targets[side].matrix_world.translation
        ankle_error = (foot_end - target).length
        if knee.y >= hip.y - 0.12:
            raise RuntimeError(
                f"Seated knee did not flex forward for {side}: "
                f"hip_y={hip.y:.4f}, knee_y={knee.y:.4f}"
            )
        if not math.isfinite(ankle_error) or ankle_error > 0.025:
            raise RuntimeError(
                f"Seated ankle IK did not converge for {side}: "
                f"error={ankle_error:.5f}"
            )
        print(
            "ALBIRUNI_SEATED_LEG_IK_VALIDATED",
            f"side={side}",
            f"knee_forward={hip.y - knee.y:.4f}",
            f"foot_target_error={ankle_error:.5f}",
        )


def create_preview_action(armature):
    """Add a tiny keyed elbow/arm test to prove bone-driven deformation plumbing."""
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bone = armature.pose.bones.get("forearm.L")
    if bone:
        bone.rotation_mode = "XYZ"
        bone.rotation_euler[1] = 0.0
        bone.keyframe_insert(data_path="rotation_euler", frame=1, group="RigSmokeTest")
        bone.rotation_euler[1] = math.radians(-24)
        bone.keyframe_insert(data_path="rotation_euler", frame=12, group="RigSmokeTest")
        bone.rotation_euler[1] = 0.0
        bone.keyframe_insert(data_path="rotation_euler", frame=24, group="RigSmokeTest")
    bpy.ops.object.mode_set(mode="OBJECT")
    armature.select_set(False)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 24
    bpy.context.scene.frame_set(1)


def evaluated_vertex_positions(mesh):
    """Return armature-deformed vertex coordinates in world space."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_object = mesh.evaluated_get(depsgraph)
    evaluated_mesh = evaluated_object.to_mesh()
    try:
        return [
            evaluated_object.matrix_world @ vertex.co
            for vertex in evaluated_mesh.vertices
        ]
    finally:
        evaluated_object.to_mesh_clear()


def evaluated_object_vertex_positions(obj):
    """Return evaluated mesh vertices in world space for a rigged detail object."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_object = obj.evaluated_get(depsgraph)
    evaluated_mesh = evaluated_object.to_mesh()
    try:
        return [
            evaluated_object.matrix_world @ vertex.co
            for vertex in evaluated_mesh.vertices
        ]
    finally:
        evaluated_object.to_mesh_clear()


def validate_palm_rig_influence(mesh, armature):
    """Ensure both palm regions are present in the unified, armature-weighted body."""
    if mesh.parent != armature:
        raise RuntimeError("Unified humanoid mesh is not parented to its armature")
    if not any(
        modifier.type == "ARMATURE" and modifier.object == armature
        for modifier in mesh.modifiers
    ):
        raise RuntimeError("Unified humanoid mesh is missing its armature modifier")

    for side, sign in (("L", 1), ("R", -1)):
        group_name = f"hand.{side}"
        group = mesh.vertex_groups.get(group_name)
        if group is None:
            raise RuntimeError(f"Unified mesh is missing palm vertex group {group_name}")
        center = Vector((sign * .73, -.01, 1.06))
        nearest = min(
            mesh.data.vertices,
            key=lambda vertex: (vertex.co - center).length,
        )
        assignments = [
            assignment.weight
            for assignment in nearest.groups
            if assignment.group == group.index
        ]
        if not assignments or assignments[0] <= 0.20:
            raise RuntimeError(
                f"Palm surface is not meaningfully weighted to {group_name}: "
                f"{assignments}"
            )
        print(
            "ALBIRUNI_PALM_RIG_WEIGHT_VALIDATED",
            f"side={side}",
            f"nearest_vertex={nearest.index}",
            f"hand_weight={assignments[0]:.6f}",
        )


def validate_palm_motion(mesh, armature):
    """Prove both unified palm regions move when their hand bones rotate."""
    scene = bpy.context.scene
    scene.frame_set(1)
    for side in ("L", "R"):
        bone_name = f"hand.{side}"
        bone = armature.pose.bones.get(bone_name)
        group = mesh.vertex_groups.get(bone_name)
        if bone is None or group is None:
            raise RuntimeError(f"Palm motion rig is incomplete for {bone_name}")
        influenced = [
            vertex.index for vertex in mesh.data.vertices
            if any(
                assignment.group == group.index and assignment.weight > 0.20
                for assignment in vertex.groups
            )
        ]
        if not influenced:
            raise RuntimeError(f"No palm vertices are meaningfully weighted to {bone_name}")

        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (0.0, 0.0, 0.0)
        rest = evaluated_vertex_positions(mesh)
        best_delta = 0.0
        best_axis = None
        for axis in range(3):
            rotation = [0.0, 0.0, 0.0]
            rotation[axis] = math.radians(20)
            bone.rotation_euler = rotation
            posed = evaluated_vertex_positions(mesh)
            delta = max((rest[index] - posed[index]).length for index in influenced)
            if delta > best_delta:
                best_delta = delta
                best_axis = axis
            bone.rotation_euler = (0.0, 0.0, 0.0)
            scene.frame_set(1)

        if not math.isfinite(best_delta) or best_delta <= 1e-4:
            raise RuntimeError(
                f"Palm did not move with {bone_name}: max_delta={best_delta:.6f}"
            )
        print(
            "ALBIRUNI_PALM_MOTION_VALIDATED",
            f"side={side}",
            f"axis={best_axis}",
            f"max_delta={best_delta:.6f}",
            f"influenced_vertices={len(influenced)}",
        )


def solve_two_link_elbow(shoulder, wrist, upper_length, forearm_length, bend_direction):
    """Return a geometrically valid elbow point for a two-link arm target.

    This analytic pole-point calculation is a planning primitive only; it does
    not rotate Blender pose bones or claim a finished IK typing animation.
    """
    delta = wrist - shoulder
    distance = delta.length
    minimum = abs(upper_length - forearm_length)
    maximum = upper_length + forearm_length
    if (not math.isfinite(distance) or distance <= 1e-8
            or distance < minimum - 1e-6 or distance > maximum + 1e-6):
        raise RuntimeError(
            f"Two-link target is unreachable: distance={distance:.6f}, "
            f"envelope={minimum:.6f}..{maximum:.6f}"
        )
    axis = delta.normalized()
    along = (
        upper_length * upper_length
        - forearm_length * forearm_length
        + distance * distance
    ) / (2.0 * distance)
    height_squared = upper_length * upper_length - along * along
    if height_squared < -1e-6:
        raise RuntimeError(f"Invalid elbow triangle height: {height_squared:.8f}")
    pole = bend_direction - axis * bend_direction.dot(axis)
    if pole.length <= 1e-8:
        fallback = Vector((0.0, 0.0, 1.0))
        if abs(axis.dot(fallback)) > 0.95:
            fallback = Vector((1.0, 0.0, 0.0))
        pole = fallback - axis * fallback.dot(axis)
    elbow = shoulder + axis * along + pole.normalized() * math.sqrt(max(0.0, height_squared))
    upper_error = abs((elbow - shoulder).length - upper_length)
    forearm_error = abs((wrist - elbow).length - forearm_length)
    if max(upper_error, forearm_error) > 1e-4:
        raise RuntimeError(
            f"Elbow solution failed segment lengths: upper={upper_error:.6f}, "
            f"forearm={forearm_error:.6f}"
        )
    return elbow


def apply_keyboard_ik_targets(armature):
    """Apply two-bone Blender IK constraints and validate both wrist targets."""
    scene = bpy.context.scene
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection is None:
        raise RuntimeError("Humanoid collection is missing for IK targets")

    targets = (("L", Vector((0.38, -0.12, 1.02))),
               ("R", Vector((-0.36, -0.12, 1.02))))
    for side, target_local in targets:
        upper = armature.data.bones[f"upper_arm.{side}"]
        forearm = armature.data.bones[f"forearm.{side}"]
        shoulder_world = armature.matrix_world @ upper.head_local
        wrist_world = armature.matrix_world @ target_local
        upper_length = (upper.tail_local - upper.head_local).length
        forearm_length = (forearm.tail_local - forearm.head_local).length
        elbow_world = solve_two_link_elbow(
            shoulder_world, wrist_world, upper_length, forearm_length,
            Vector((0.0, -1.0, 0.0)),
        )

        target = bpy.data.objects.new(f"Keyboard_IK_Target_{side}", None)
        target.empty_display_type = "SPHERE"
        target.empty_display_size = 0.025
        target.location = wrist_world
        target.hide_render = True
        collection.objects.link(target)

        pole = bpy.data.objects.new(f"Keyboard_IK_Pole_{side}", None)
        pole.empty_display_type = "SPHERE"
        pole.empty_display_size = 0.018
        pole.location = elbow_world
        pole.hide_render = True
        collection.objects.link(pole)

        pose_forearm = armature.pose.bones[f"forearm.{side}"]
        constraint = pose_forearm.constraints.new("IK")
        constraint.name = f"Keyboard_Two_Bone_IK_{side}"
        constraint.target = target
        constraint.pole_target = pole
        constraint.chain_count = 2
        constraint.use_stretch = False
        constraint.iterations = 128
        constraint.pole_angle = 0.0

    scene.frame_set(scene.frame_current)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_armature = armature.evaluated_get(depsgraph)
    for side, target_local in targets:
        target_world = armature.matrix_world @ target_local
        evaluated_forearm = evaluated_armature.pose.bones[f"forearm.{side}"]
        wrist_world = evaluated_armature.matrix_world @ evaluated_forearm.tail
        error = (wrist_world - target_world).length
        if not math.isfinite(error) or error > 0.035:
            raise RuntimeError(
                f"Blender IK wrist target missed for {side}: error={error:.5f}"
            )
        print(
            "ALBIRUNI_KEYBOARD_IK_POSE_VALIDATED",
            f"side={side}",
            f"wrist_error={error:.5f}",
        )


def validate_keyboard_reach_envelope(armature):
    """Check both wrist targets lie inside a conservative two-link desk reach envelope.

    Character-local coordinates use Z-up; forward is negative Y. This is a
    reachability preflight only and does not claim an IK-generated typing pose.
    """
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_armature = armature.evaluated_get(depsgraph)
    targets = {"L": Vector((0.38, -0.12, 1.02)),
               "R": Vector((-0.38, -0.12, 1.02))}
    keyboard = {
        "center": Vector((0.0, -0.12, 1.02)),
        "half_width": 0.54,
        "half_depth": 0.14,
    }
    for side in ("L", "R"):
        shoulder = evaluated_armature.matrix_world @ armature.data.bones[f"upper_arm.{side}"].head_local
        upper = armature.data.bones[f"upper_arm.{side}"]
        forearm = armature.data.bones[f"forearm.{side}"]
        upper_length = (upper.tail_local - upper.head_local).length
        forearm_length = (forearm.tail_local - forearm.head_local).length
        target = targets[side]
        dx = abs(target.x - keyboard["center"].x)
        dy = abs(target.y - keyboard["center"].y)
        if dx > keyboard["half_width"] or dy > keyboard["half_depth"]:
            raise RuntimeError(f"Keyboard target outside key field for {side}")
        shoulder_world = evaluated_armature.matrix_world @ armature.data.bones[f"upper_arm.{side}"].head_local
        target_world = evaluated_armature.matrix_world @ target
        distance = (target_world - shoulder_world).length
        maximum = upper_length + forearm_length
        minimum = abs(upper_length - forearm_length)
        if not math.isfinite(distance) or distance > maximum or distance < minimum:
            raise RuntimeError(
                f"Keyboard target outside arm reach for {side}: "
                f"distance={distance:.4f}, envelope={minimum:.4f}..{maximum:.4f}"
            )
        elbow = solve_two_link_elbow(
            shoulder_world, target_world, upper_length, forearm_length,
            Vector((0.0, -1.0, 0.0)),
        )
        print(
            "ALBIRUNI_KEYBOARD_ELBOW_SOLUTION_VALIDATED",
            f"side={side}",
            f"distance={distance:.4f}",
            f"elbow={tuple(round(value, 4) for value in elbow)}",
            f"upper_length={upper_length:.4f}",
            f"forearm_length={forearm_length:.4f}",
        )
        print(
            "ALBIRUNI_KEYBOARD_REACH_ENVELOPE_VALIDATED",
            f"side={side}",
            f"distance={distance:.4f}",
            f"max_reach={maximum:.4f}",
        )
    apply_keyboard_ik_targets(armature)
    validate_fingertip_keyboard_envelope(armature)


def validate_fingertip_keyboard_envelope(armature):
    """Check all ten evaluated fingertip bones reach the keyboard key field."""
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated_armature = armature.evaluated_get(depsgraph)
    keyboard = {
        "center": Vector((0.0, -0.12, 1.02)),
        "half_width": 0.54,
        "front_y": -0.30,
        "back_y": 0.06,
        "surface_z": 1.02,
        "max_surface_gap": 0.18,
    }
    tested = 0
    failures = []
    for side in ("L", "R"):
        for finger in ("thumb", "index", "middle", "ring", "pinky"):
            bone_name = f"finger.{finger}.03.{side}"
            bone = evaluated_armature.pose.bones.get(bone_name)
            if bone is None:
                failures.append(f"missing:{bone_name}")
                continue
            tip = evaluated_armature.matrix_world @ bone.tail
            surface_gap = abs(tip.z - keyboard["surface_z"])
            finite = all(math.isfinite(value) for value in tip)
            in_x = finite and abs(tip.x - keyboard["center"].x) <= keyboard["half_width"]
            in_y = finite and keyboard["front_y"] <= tip.y <= keyboard["back_y"]
            in_z = finite and surface_gap <= keyboard["max_surface_gap"]
            print(
                "ALBIRUNI_FINGERTIP_KEYBOARD_MEASURED",
                f"finger={finger}.{side}",
                f"tip=({tip.x:.4f},{tip.y:.4f},{tip.z:.4f})",
                f"surface_gap={surface_gap:.4f}",
                f"in_x={in_x}",
                f"in_y={in_y}",
                f"in_z={in_z}",
            )
            if not (finite and in_x and in_y and in_z):
                failures.append(
                    f"{bone_name}:tip=({tip.x:.4f},{tip.y:.4f},{tip.z:.4f}),"
                    f"surface_gap={surface_gap:.4f}"
                )
            else:
                print(
                    "ALBIRUNI_FINGERTIP_KEYBOARD_ENVELOPE_VALIDATED",
                    f"finger={finger}.{side}",
                )
            tested += 1
    if tested != 10:
        raise RuntimeError(f"Expected 10 keyboard fingertip checks, measured {tested}")
    if failures:
        raise RuntimeError("Fingertips outside keyboard envelope: " + "; ".join(failures))
    print("ALBIRUNI_ALL_FINGERTIPS_KEYBOARD_ENVELOPE_VALIDATED", f"fingers={tested}")


def validate_coordinated_finger_curl(armature):
    """Validate a simple coordinated curl across all three joints of each finger."""
    scene = bpy.context.scene
    scene.frame_set(1)
    finger_names = ("thumb", "index", "middle", "ring", "pinky")
    tested = 0
    for side in ("L", "R"):
        for finger in finger_names:
            objects = []
            bones = []
            for segment in range(1, 4):
                bone_name = f"finger.{finger}.{segment:02d}.{side}"
                object_name = f"FingerMesh_{finger}_{segment:02d}_{side}"
                bone = armature.pose.bones.get(bone_name)
                obj = bpy.data.objects.get(object_name)
                if bone is None or obj is None:
                    raise RuntimeError(f"Finger curl inventory incomplete: {bone_name}")
                bones.append(bone)
                objects.append(obj)

            for bone in bones:
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = (0.0, 0.0, 0.0)
            rest = [evaluated_object_vertex_positions(obj) for obj in objects]

            for bone, degrees in zip(bones, (12, 18, 12)):
                bone.rotation_euler[0] = math.radians(degrees)
            scene.frame_set(1)
            posed = [evaluated_object_vertex_positions(obj) for obj in objects]

            deltas = []
            for rest_points, posed_points in zip(rest, posed):
                if len(rest_points) != len(posed_points) or not rest_points:
                    raise RuntimeError(f"Finger curl changed mesh topology for {finger}.{side}")
                deltas.append(max(
                    (before - after).length
                    for before, after in zip(rest_points, posed_points)
                ))
            for bone in bones:
                bone.rotation_euler = (0.0, 0.0, 0.0)
            scene.frame_set(1)

            if any(not math.isfinite(delta) or delta <= 1e-4 for delta in deltas):
                raise RuntimeError(
                    f"Coordinated finger curl failed for {finger}.{side}: {deltas}"
                )
            tested += 1
            print(
                "ALBIRUNI_COORDINATED_FINGER_CURL_VALIDATED",
                f"finger={finger}.{side}",
                f"segment_deltas={[round(delta, 6) for delta in deltas]}",
            )

    if tested != 10:
        raise RuntimeError(f"Expected 10 coordinated finger curls, validated {tested}")
    print("ALBIRUNI_ALL_COORDINATED_FINGER_CURLS_VALIDATED", f"fingers={tested}")


def validate_finger_deformation(armature):
    """Prove every segment on all ten fingers responds to its own rig bone."""
    scene = bpy.context.scene
    scene.frame_set(1)
    tested_segments = 0
    weakest_delta = float("inf")
    finger_names = ("thumb", "index", "middle", "ring", "pinky")

    for side in ("L", "R"):
        for finger in finger_names:
            for segment in range(1, 4):
                bone_name = f"finger.{finger}.{segment:02d}.{side}"
                object_name = f"FingerMesh_{finger}_{segment:02d}_{side}"
                obj = bpy.data.objects.get(object_name)
                bone = armature.pose.bones.get(bone_name)
                if obj is None or bone is None:
                    raise RuntimeError(
                        f"Finger segment inventory incomplete: {object_name} / {bone_name}"
                    )
                if obj.parent != armature:
                    raise RuntimeError(f"{object_name} is not parented to the humanoid rig")
                if bone_name not in obj.vertex_groups:
                    raise RuntimeError(f"{object_name} is not weighted to {bone_name}")
                if not any(
                    modifier.type == "ARMATURE" and modifier.object == armature
                    for modifier in obj.modifiers
                ):
                    raise RuntimeError(f"{object_name} is missing its armature modifier")

                group = obj.vertex_groups[bone_name]
                if not any(
                    any(
                        assignment.group == group.index and assignment.weight > 0.99
                        for assignment in vertex.groups
                    )
                    for vertex in obj.data.vertices
                ):
                    raise RuntimeError(f"{object_name} has no vertices weighted to {bone_name}")

                bone.rotation_mode = "XYZ"
                bone.rotation_euler = (0.0, 0.0, 0.0)
                rest = evaluated_object_vertex_positions(obj)
                bone.rotation_euler[0] = math.radians(28)
                posed = evaluated_object_vertex_positions(obj)
                if len(rest) != len(posed) or not rest:
                    raise RuntimeError(f"Evaluated mesh changed unexpectedly for {object_name}")
                max_delta = max((a - b).length for a, b in zip(rest, posed))
                bone.rotation_euler = (0.0, 0.0, 0.0)
                scene.frame_set(1)

                if not math.isfinite(max_delta) or max_delta <= 1e-4:
                    raise RuntimeError(
                        f"Finger segment did not deform: {bone_name}, "
                        f"max_delta={max_delta:.6f}"
                    )
                tested_segments += 1
                weakest_delta = min(weakest_delta, max_delta)
                print(
                    "ALBIRUNI_FINGER_SEGMENT_DEFORMATION_VALIDATED",
                    f"bone={bone_name}",
                    f"max_delta={max_delta:.6f}",
                )

    if tested_segments != 30:
        raise RuntimeError(f"Expected 30 finger segments, validated {tested_segments}")
    print(
        "ALBIRUNI_ALL_FINGERS_DEFORMATION_VALIDATED",
        f"segments={tested_segments}",
        f"weakest_delta={weakest_delta:.6f}",
    )


def validate_foot_ground_contact(mesh):
    """Require both shoe soles to rest close to the world ground plane."""
    bpy.context.scene.frame_set(1)
    positions = evaluated_vertex_positions(mesh)
    for side, sign in (("L", 1), ("R", -1)):
        group = mesh.vertex_groups.get(f"foot.{side}")
        if group is None:
            raise RuntimeError(f"Foot ground-contact group foot.{side} is missing")
        candidates = []
        for vertex in mesh.data.vertices:
            if not any(
                assignment.group == group.index and assignment.weight > 0.15
                for assignment in vertex.groups
            ):
                continue
            point = positions[vertex.index]
            if point.z <= 0.20 and point.x * sign > 0.035:
                candidates.append(point.z)
        if not candidates:
            raise RuntimeError(f"No weighted sole vertices found for foot.{side}")
        sole_min_z = min(candidates)
        if not math.isfinite(sole_min_z) or not -0.02 <= sole_min_z <= 0.035:
            raise RuntimeError(
                f"Foot {side} is not grounded: sole_min_z={sole_min_z:.5f}"
            )
        print(
            "ALBIRUNI_FOOT_GROUND_CONTACT_VALIDATED",
            f"side={side}",
            f"sole_min_z={sole_min_z:.5f}",
        )


def validate_generated_character(armature, mesh, seated_leg_targets):
    """Fail loudly if the generated rig/mesh/action contract is incomplete."""
    if armature.type != "ARMATURE":
        raise RuntimeError("Generated rig is not an armature")
    if mesh.type != "MESH" or len(mesh.data.vertices) == 0:
        raise RuntimeError("Generated character mesh is empty or invalid")

    armature_modifiers = [
        modifier for modifier in mesh.modifiers
        if modifier.type == "ARMATURE" and modifier.object == armature
    ]
    if not armature_modifiers:
        raise RuntimeError("Character mesh is missing its armature modifier")

    # Every detached facial/hair element must remain attached to the head rig.
    detail_objects = [
        obj for obj in bpy.data.objects
        if obj.get("asset_stage") == "facial-detail-prototype"
    ]
    if len(detail_objects) < 10:
        raise RuntimeError("Facial detail prototype is incomplete")
    for detail in detail_objects:
        if detail.type != "MESH" or detail.parent != armature:
            raise RuntimeError(f"Facial detail {detail.name} is not parented to the rig")
        if detail.get("production_ready") is not False:
            raise RuntimeError(f"Facial detail {detail.name} must remain marked prototype")
        if "head" not in detail.vertex_groups:
            raise RuntimeError(f"Facial detail {detail.name} is missing its head weight group")
        if not any(
            modifier.type == "ARMATURE" and modifier.object == armature
            for modifier in detail.modifiers
        ):
            raise RuntimeError(f"Facial detail {detail.name} is missing its armature modifier")

    # Validate all garment accents as rigged objects too; a successful build
    # must not silently leave collars, cuffs, or buttons detached from the rig.
    expected_garment_bones = {
        "Shirt_Collar_L": "chest",
        "Shirt_Collar_R": "chest",
        "Shirt_Cuff_L": "forearm.L",
        "Shirt_Cuff_R": "forearm.R",
        "Shirt_Button_1": "spine",
        "Shirt_Button_2": "spine",
        "Shirt_Button_3": "spine",
    }
    garment_objects = {
        obj.name: obj for obj in bpy.data.objects
        if obj.get("asset_stage") == "garment-detail-prototype"
    }
    if set(garment_objects) != set(expected_garment_bones):
        missing = set(expected_garment_bones) - set(garment_objects)
        unexpected = set(garment_objects) - set(expected_garment_bones)
        raise RuntimeError(
            "Garment detail inventory mismatch; "
            f"missing={sorted(missing)}, unexpected={sorted(unexpected)}"
        )
    for name, bone_name in expected_garment_bones.items():
        detail = garment_objects[name]
        if detail.type != "MESH" or detail.parent != armature:
            raise RuntimeError(f"Garment detail {name} is not parented to the rig")
        if detail.get("production_ready") is not False:
            raise RuntimeError(f"Garment detail {name} must remain marked prototype")
        if bone_name not in detail.vertex_groups:
            raise RuntimeError(
                f"Garment detail {name} is missing its {bone_name} weight group"
            )
        if not any(
            modifier.type == "ARMATURE" and modifier.object == armature
            for modifier in detail.modifiers
        ):
            raise RuntimeError(f"Garment detail {name} is missing its armature modifier")

    bone_names = {bone.name for bone in armature.data.bones}
    group_indices = {group.index: group.name for group in mesh.vertex_groups}
    orphan_groups = set(group_indices.values()) - bone_names
    if orphan_groups:
        raise RuntimeError(
            "Vertex groups without matching bones: " + ", ".join(sorted(orphan_groups))
        )

    # Every mesh vertex must have valid, normalized weights. The current
    # prototype intentionally assigns one rigid influence per segment.
    for vertex in mesh.data.vertices:
        influences = list(vertex.groups)
        if not influences:
            raise RuntimeError(f"Vertex {vertex.index} has no skin weights")
        for assignment in influences:
            if assignment.group not in group_indices:
                raise RuntimeError(f"Vertex {vertex.index} references an unknown group")
            if not math.isfinite(assignment.weight) or assignment.weight < 0.0:
                raise RuntimeError(f"Vertex {vertex.index} has an invalid skin weight")
        active = [item for item in influences if item.weight > 0.0]
        if not active:
            raise RuntimeError(f"Vertex {vertex.index} has no positive skin influence")
        total = sum(item.weight for item in active)
        if not math.isclose(total, 1.0, rel_tol=1e-4, abs_tol=1e-4):
            raise RuntimeError(
                f"Vertex {vertex.index} weights are not normalized: {total}"
            )

    if not armature.animation_data or not armature.animation_data.action:
        raise RuntimeError("Rig smoke-test action was not created")
    action = armature.animation_data.action
    # Blender 4.4+ stores F-curves in layered Action channel bags rather than
    # exposing the legacy action.fcurves collection. frame_range is supported
    # across both APIs and confirms the keyed smoke-test spans multiple frames.
    frame_start, frame_end = action.frame_range
    if frame_end <= frame_start:
        raise RuntimeError("Rig smoke-test action contains no keyed frame range")

    # Verify that the keyed forearm action actually deforms its weighted vertices.
    forearm = armature.data.bones.get("forearm.L")
    forearm_group = mesh.vertex_groups.get("forearm.L")
    if forearm is None or forearm_group is None:
        raise RuntimeError("Rig smoke-test forearm bone or vertex group is missing")
    group_index = forearm_group.index
    influenced = [v.index for v in mesh.data.vertices if any(a.group == group_index and a.weight > 1e-5 for a in v.groups)]
    if not influenced:
        raise RuntimeError("No mesh vertices are weighted to the smoke-test forearm")
    scene = bpy.context.scene
    scene.frame_set(1)
    rest = evaluated_vertex_positions(mesh)
    scene.frame_set(12)
    posed = evaluated_vertex_positions(mesh)
    if len(rest) != len(mesh.data.vertices) or len(posed) != len(mesh.data.vertices):
        raise RuntimeError("Evaluated mesh vertex count changed unexpectedly")
    max_delta = max((rest[i] - posed[i]).length for i in influenced)
    if not math.isfinite(max_delta) or max_delta <= 1e-4:
        raise RuntimeError("Rig smoke-test action did not deform forearm-weighted vertices")
    print("ALBIRUNI_POSE_DEFORMATION_VALIDATED", f"max_delta={max_delta:.6f}")
    validate_palm_rig_influence(mesh, armature)
    validate_palm_motion(mesh, armature)
    validate_finger_deformation(armature)
    validate_coordinated_finger_curl(armature)
    validate_keyboard_reach_envelope(armature)
    scene.frame_set(1)
    validate_foot_ground_contact(mesh)
    validate_seated_leg_pose(armature, seated_leg_targets)
    print(
        "ALBIRUNI_BLOCKOUT_VALIDATED",
        f"vertices={len(mesh.data.vertices)}",
        f"bones={len(armature.data.bones)}",
        f"action={action.name}",
    )

def main():
    collection = clear_collection()
    armature = create_armature(collection)
    mesh = build_character(collection, armature)
    seated_leg_targets = apply_seated_leg_ik(armature)
    apply_seated_torso_pose(armature)
    create_preview_action(armature)
    validate_generated_character(armature, mesh, seated_leg_targets)
    bpy.context.scene.render.engine = "BLENDER_EEVEE"
    bpy.context.scene.render.resolution_x = 900
    bpy.context.scene.render.resolution_y = 900
    bpy.context.scene.render.resolution_percentage = 100
    output_path = os.path.abspath("albiruni-rigged-blockout.blend")
    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print("ALBIRUNI_BLOCKOUT_CREATED", armature.name, mesh.name)


if __name__ == "__main__":
    main()
