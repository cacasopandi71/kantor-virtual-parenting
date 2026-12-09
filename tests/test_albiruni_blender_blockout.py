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


if __name__ == "__main__":
    unittest.main()
