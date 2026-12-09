import json
import struct
import tempfile
import unittest
from pathlib import Path

from scripts.validate_albiruni_character_glb import ValidationError, validate_glb


def make_glb(path, animations=None, external_image=False):
    document = {
        "asset": {"version": "2.0"},
        "nodes": [{"name": f"joint-{i}"} for i in range(15)],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "skins": [{"joints": list(range(15))}],
        "animations": animations if animations is not None else [
            {"name": name} for name in
            ("Idle", "Walk", "Sit", "Type", "StandToSit", "SitToStand")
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
    def test_accepts_structural_glb_with_production_clips(self):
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
