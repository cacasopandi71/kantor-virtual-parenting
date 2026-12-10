import ast
import json
import struct
import tempfile
import unittest
from pathlib import Path

from scripts.validate_albiruni_character_glb import ValidationError, validate_glb


def make_glb(path, animations=None, external_image=False, omit_skin_attributes=False,
             invalid_inverse_bind=False):
    attributes = {"POSITION": 0}
    if not omit_skin_attributes:
        attributes.update({"JOINTS_0": 1, "WEIGHTS_0": 2})
    document = {
        "asset": {"version": "2.0"},
        "nodes": ([{"name": f"joint-{i}"} for i in range(15)]
                  + [{"name": "EmployeeMesh", "mesh": 0, "skin": 0}]),
        "meshes": [{"primitives": [{"attributes": attributes}]}],
        "skins": [{
            "joints": list(range(15)),
            "inverseBindMatrices": 3,
        }],
        "accessors": [
            {"componentType": 5126, "type": "VEC3", "count": 4},
            {"componentType": 5123, "type": "VEC4", "count": 4},
            {"componentType": 5126, "type": "VEC4", "count": 4},
            {"componentType": 5126, "type": "MAT4",
             "count": 14 if invalid_inverse_bind else 15},
        ],
        "animations": animations if animations is not None else [
            {"name": name} for name in
            ("Idle", "Walk", "Sit", "Typing", "Talk", "StandToSit", "SitToStand")
        ],
        "materials": [{"pbrMetallicRoughness": {"roughnessFactor": 0.7}}],
        "images": [{"uri": "textures/skin.png"}] if external_image else [],
    }
    payload = json.dumps(document, separators=(",", ":")).encode("utf-8")
    payload += b" " * ((4 - len(payload) % 4) % 4)
    total = 12 + 8 + len(payload)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<II", len(payload), 0x4E4F534A)
        + payload
    )


class AlbiruniGlbValidatorTests(unittest.TestCase):
    def test_blender_blockout_generator_has_syntax_and_validation_gate(self):
        generator = (
            Path(__file__).resolve().parents[1]
            / "scripts" / "blender" / "create_albiruni_rigged_blockout.py"
        )
        source = generator.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(generator))
        function_names = {
            node.name for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        self.assertIn("validate_generated_character", function_names)
        main_function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        calls = {
            node.func.id for node in ast.walk(main_function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        self.assertIn("validate_generated_character", calls)
        validation_function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "validate_generated_character"
        )
        validation_source = ast.get_source_segment(source, validation_function)
        self.assertIn("math.isfinite", validation_source)
        self.assertIn("orphan_groups", validation_source)
        self.assertIn("weights are not normalized", validation_source)
        self.assertIn("evaluated_vertex_positions(mesh)", validation_source)
        evaluated_function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == "evaluated_vertex_positions"
        )
        evaluated_source = ast.get_source_segment(source, evaluated_function)
        self.assertIn("to_mesh_clear", evaluated_source)
        self.assertIn("os.path.abspath(\"albiruni-rigged-blockout.blend\")", source)
        self.assertIn("assign_smooth_bone_weights", source)
        self.assertIn('remesh.mode = "VOXEL"', source)
        self.assertIn("remesh.voxel_size = 0.035", source)
        self.assertIn("transform_apply(location=True, rotation=True, scale=True)", source)
        self.assertIn('"distance-blended-two-bone-prototype"', source)

    def test_accepts_structural_glb_with_production_clips_and_skinning(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path)
            self.assertEqual(validate_glb(path, "production-v1"), [])

    def test_rejects_missing_walk_clip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path, animations=[{"name": "Idle"}])
            with self.assertRaisesRegex(ValidationError, "missing animation clips: Walk"):
                validate_glb(path, "production-v1")

    def test_rejects_missing_talk_clip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path, animations=[
                {"name": name} for name in
                ("Idle", "Walk", "Sit", "Typing", "StandToSit", "SitToStand")
            ])
            with self.assertRaisesRegex(ValidationError, "missing animation clips: Talk"):
                validate_glb(path, "production-v1")

    def test_rejects_missing_skin_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path, omit_skin_attributes=True)
            with self.assertRaisesRegex(ValidationError, "no skinned mesh node"):
                validate_glb(path)

    def test_rejects_incomplete_inverse_bind_matrices(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path, invalid_inverse_bind=True)
            with self.assertRaisesRegex(ValidationError, "one matrix per joint"):
                validate_glb(path)

    def test_rejects_external_texture_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            make_glb(path, external_image=True)
            with self.assertRaisesRegex(ValidationError, "external image URI"):
                validate_glb(path)

    def test_rejects_invalid_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "employee.glb"
            path.write_bytes(b"not a glb")
            with self.assertRaisesRegex(ValidationError, "too small"):
                validate_glb(path)


if __name__ == "__main__":
    unittest.main()
