"""Static contract tests for the Blender humanoid authoring prototype."""
from pathlib import Path
import unittest


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "blender"
    / "create_albiruni_rigged_blockout.py"
).read_text(encoding="utf-8")


class AlbiruniBlenderFaceDetailTests(unittest.TestCase):
    def test_facial_landmarks_are_authored_as_separate_rigged_meshes(self):
        self.assertIn("def build_head_details(collection, armature):", SOURCE)
        self.assertIn('f"EyeWhite_{side}"', SOURCE)
        self.assertIn('f"Iris_{side}"', SOURCE)
        self.assertIn('f"Pupil_{side}"', SOURCE)
        self.assertIn('f"Eyebrow_{side}"', SOURCE)
        self.assertIn('"Nose_Bridge"', SOURCE)
        self.assertIn('f"Cheek_{side}"', SOURCE)
        self.assertIn('"Jaw_Transition"', SOURCE)
        self.assertIn('"Upper_Lip"', SOURCE)
        self.assertIn('"Lower_Lip"', SOURCE)
        self.assertIn('"Hair_Cap"', SOURCE)
        self.assertIn('obj.vertex_groups.new(name=bone_name)', SOURCE)
        self.assertIn('obj.modifiers.new("Humanoid_Armature", "ARMATURE")', SOURCE)

    def test_head_details_use_explicit_principled_pbr_materials(self):
        self.assertIn("def make_pbr_material(", SOURCE)
        self.assertIn('material.use_nodes = True', SOURCE)
        self.assertIn('material.node_tree.nodes.get("Principled BSDF")', SOURCE)
        self.assertIn('principled.inputs["Roughness"].default_value = roughness', SOURCE)
        self.assertIn('principled.inputs["Metallic"].default_value = metallic', SOURCE)

    def test_facial_detail_builder_is_part_of_character_generation(self):
        self.assertIn("build_head_details(collection, armature)", SOURCE)
        self.assertIn('"asset_stage"] = "facial-detail-prototype"', SOURCE)
        self.assertIn('"production_ready"] = False', SOURCE)

    def test_rigged_shirt_details_are_included_in_character_generation(self):
        self.assertIn("def build_garment_details(collection, armature):", SOURCE)
        self.assertIn('"Shirt_Collar_{side}"', SOURCE)
        self.assertIn('"Shirt_Cuff_{side}"', SOURCE)
        self.assertIn('f"Shirt_Button_{index}"', SOURCE)
        self.assertIn('"garment-detail-prototype"', SOURCE)
        self.assertIn("build_garment_details(collection, armature)", SOURCE)

    def test_body_skin_fabric_and_shoes_use_principled_pbr_materials(self):
        self.assertIn('make_pbr_material("Blockout_Skin_PBR"', SOURCE)
        self.assertIn('make_pbr_material("Blockout_Fabric_PBR"', SOURCE)
        self.assertIn('make_pbr_material("Blockout_Dark_PBR"', SOURCE)

    def test_runtime_validation_requires_real_pose_deformation(self):
        self.assertIn("def evaluated_vertex_positions(mesh):", SOURCE)
        self.assertIn('armature.data.bones.get("forearm.L")', SOURCE)
        self.assertIn('mesh.vertex_groups.get("forearm.L")', SOURCE)
        self.assertIn('scene.frame_set(12)', SOURCE)
        self.assertIn('max_delta <= 1e-4', SOURCE)
        self.assertIn('ALBIRUNI_POSE_DEFORMATION_VALIDATED', SOURCE)
    def test_armature_has_clavicle_and_five_three_segment_finger_chains(self):
        self.assertIn('f"clavicle.{side}"', SOURCE)
        self.assertIn('f"finger.{finger}.{segment + 1:02d}.{side}"', SOURCE)
        for finger in ("thumb", "index", "middle", "ring", "pinky"):
            self.assertIn(f'"{finger}":', SOURCE)
        self.assertIn('f"upper_arm.{side}"', SOURCE)
        self.assertIn('f"hand.{side}"', SOURCE)

    def test_two_link_elbow_solver_checks_triangle_geometry(self):
        self.assertIn("def solve_two_link_elbow(", SOURCE)
        self.assertIn("ALBIRUNI_KEYBOARD_ELBOW_SOLUTION_VALIDATED", SOURCE)
        self.assertIn("upper_error", SOURCE)
        self.assertIn("forearm_error", SOURCE)
        self.assertIn("solve_two_link_elbow(", SOURCE)

    def test_runtime_validates_keyboard_reach_envelope_for_both_arms(self):
        self.assertIn("def validate_keyboard_reach_envelope(armature):", SOURCE)
        self.assertIn("ALBIRUNI_KEYBOARD_REACH_ENVELOPE_VALIDATED", SOURCE)
        self.assertIn("validate_keyboard_reach_envelope(armature)", SOURCE)
        self.assertIn('"half_width": 0.54', SOURCE)

    def test_runtime_validates_coordinated_curl_for_all_ten_fingers(self):
        self.assertIn("def validate_coordinated_finger_curl(armature):", SOURCE)
        self.assertIn("zip(bones, (12, 18, 12))", SOURCE)
        self.assertIn("tested != 10", SOURCE)
        self.assertIn("ALBIRUNI_COORDINATED_FINGER_CURL_VALIDATED", SOURCE)
        self.assertIn("validate_coordinated_finger_curl(armature)", SOURCE)

    def test_runtime_proves_both_palms_move_with_hand_bones(self):
        self.assertIn("def validate_palm_motion(mesh, armature):", SOURCE)
        self.assertIn('bone_name = f"hand.{side}"', SOURCE)
        self.assertIn("best_axis = None", SOURCE)
        self.assertIn("math.radians(20)", SOURCE)
        self.assertIn("ALBIRUNI_PALM_MOTION_VALIDATED", SOURCE)
        self.assertIn("validate_palm_motion(mesh, armature)", SOURCE)

    def test_runtime_validates_both_palm_regions_are_rig_weighted(self):
        self.assertIn("def validate_palm_rig_influence(mesh, armature):", SOURCE)
        self.assertIn('group_name = f"hand.{side}"', SOURCE)
        self.assertIn("nearest = min(", SOURCE)
        self.assertIn("assignments[0] <= 0.20", SOURCE)
        self.assertIn("ALBIRUNI_PALM_RIG_WEIGHT_VALIDATED", SOURCE)
        self.assertIn("validate_palm_rig_influence(mesh, armature)", SOURCE)

    def test_palm_blockout_has_wider_flatter_hand_proportions(self):
        self.assertIn('(.092, .047, .066), collection, skin)', SOURCE)
        self.assertIn('f"Hand_{side}"', SOURCE)
        self.assertIn('f"hand.{side}"', SOURCE)

    def test_finger_mesh_segments_are_weighted_to_individual_finger_bones(self):
        self.assertIn("def build_hand_finger_details(collection, armature):", SOURCE)
        self.assertIn('"finger-deformation-prototype"', SOURCE)
        self.assertIn('bone_name, points[segment], points[segment + 1]', SOURCE)
        self.assertIn('obj.modifiers.new("Humanoid_Armature", "ARMATURE")', SOURCE)
        self.assertIn("build_hand_finger_details(collection, armature)", SOURCE)

    def test_runtime_validation_proves_all_thirty_finger_segments_deform(self):
        self.assertIn("def evaluated_object_vertex_positions(obj):", SOURCE)
        self.assertIn("def validate_finger_deformation(armature):", SOURCE)
        self.assertIn('finger_names = ("thumb", "index", "middle", "ring", "pinky")', SOURCE)
        self.assertIn('for side in ("L", "R"):', SOURCE)
        self.assertIn("for segment in range(1, 4):", SOURCE)
        self.assertIn('bone_name = f"finger.{finger}.{segment:02d}.{side}"', SOURCE)
        self.assertIn("bone.rotation_euler[0] = math.radians(28)", SOURCE)
        self.assertIn("tested_segments != 30", SOURCE)
        self.assertIn("ALBIRUNI_FINGER_SEGMENT_DEFORMATION_VALIDATED", SOURCE)
        self.assertIn("ALBIRUNI_ALL_FINGERS_DEFORMATION_VALIDATED", SOURCE)
        self.assertIn("validate_finger_deformation(armature)", SOURCE)

    def test_runtime_validation_checks_both_feet_against_world_ground(self):
        self.assertIn("def validate_foot_ground_contact(mesh):", SOURCE)
        self.assertIn('mesh.vertex_groups.get(f"foot.{side}")', SOURCE)
        self.assertIn('("L", 1), ("R", -1)', SOURCE)
        self.assertIn("point.z <= 0.20", SOURCE)
        self.assertIn("not -0.02 <= sole_min_z <= 0.035", SOURCE)
        self.assertIn("ALBIRUNI_FOOT_GROUND_CONTACT_VALIDATED", SOURCE)
        self.assertIn("validate_foot_ground_contact(mesh)", SOURCE)

    def test_runtime_validation_checks_every_facial_detail_rig_attachment(self):
        self.assertIn('obj.get("asset_stage") == "facial-detail-prototype"', SOURCE)
        self.assertIn('detail.parent != armature', SOURCE)
        self.assertIn('"head" not in detail.vertex_groups', SOURCE)
        self.assertIn('modifier.object == armature', SOURCE)
        self.assertIn('detail.get("production_ready") is not False', SOURCE)


    def test_seated_leg_ik_is_applied_and_runtime_validated(self):
        self.assertIn("def apply_seated_leg_ik(armature):", SOURCE)
        self.assertIn('constraint.name = f"Seated_Leg_IK_{side}"', SOURCE)
        self.assertIn('foot.constraints.new("IK")', SOURCE)
        self.assertIn('constraint.chain_count = 3', SOURCE)
        self.assertIn("def validate_seated_leg_pose(armature, targets):", SOURCE)
        self.assertIn("ALBIRUNI_SEATED_LEG_IK_VALIDATED", SOURCE)
        self.assertIn("apply_seated_leg_ik(armature)", SOURCE)
        self.assertIn("validate_seated_leg_pose(armature, seated_leg_targets)", SOURCE)

    def test_seated_torso_forward_lean_pose_is_applied(self):
        self.assertIn("def apply_seated_torso_pose(armature):", SOURCE)
        self.assertIn('("pelvis", 3.0), ("spine", 5.0), ("chest", 2.0)', SOURCE)
        self.assertIn('armature["torso_pose_profile"] = "seated-forward-lean-prototype"', SOURCE)
        self.assertIn("apply_seated_torso_pose(armature)", SOURCE)

    def test_all_ten_fingertips_are_checked_against_keyboard_envelope(self):
        self.assertIn("def validate_fingertip_keyboard_envelope(armature):", SOURCE)
        self.assertIn('f"finger.{finger}.03.{side}"', SOURCE)
        self.assertIn("ALBIRUNI_FINGERTIP_KEYBOARD_ENVELOPE_VALIDATED", SOURCE)
        self.assertIn("ALBIRUNI_ALL_FINGERTIPS_KEYBOARD_ENVELOPE_VALIDATED", SOURCE)
        self.assertIn("validate_fingertip_keyboard_envelope(armature)", SOURCE)
        self.assertIn('"max_surface_gap": 0.18', SOURCE)

    def test_keyboard_reach_uses_real_blender_two_bone_ik(self):
        self.assertIn("def apply_keyboard_ik_targets(armature):", SOURCE)
        self.assertIn('pose_forearm.constraints.new("IK")', SOURCE)
        self.assertIn("constraint.chain_count = 2", SOURCE)
        self.assertIn("constraint.pole_target = pole", SOURCE)
        self.assertIn("ALBIRUNI_KEYBOARD_IK_POSE_VALIDATED", SOURCE)
        self.assertIn("apply_keyboard_ik_targets(armature)", SOURCE)


if __name__ == "__main__":
    unittest.main()
