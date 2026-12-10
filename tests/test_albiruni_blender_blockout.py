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
    def test_runtime_validation_checks_every_facial_detail_rig_attachment(self):
        self.assertIn('obj.get("asset_stage") == "facial-detail-prototype"', SOURCE)
        self.assertIn('detail.parent != armature', SOURCE)
        self.assertIn('"head" not in detail.vertex_groups', SOURCE)
        self.assertIn('modifier.object == armature', SOURCE)
        self.assertIn('detail.get("production_ready") is not False', SOURCE)


if __name__ == "__main__":
    unittest.main()
