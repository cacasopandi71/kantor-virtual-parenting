import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import export_production_media_bundle as exporter


class ProductionMediaBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.work = self.root / ".kerja" / "job-001"
        self.work.mkdir(parents=True)
        self.manifests = self.root / "state" / "manifests"
        self.manifests.mkdir(parents=True)
        self.music = self.root / "musik" / "track.mp3"
        self.music.parent.mkdir(parents=True)
        self.music.write_bytes(b"licensed-music")
        for name in ("job-001.mp4", "klip0.mp4", "suara0.mp3", "sub.ass"):
            (self.work / name).write_bytes(("fixture-" + name).encode())
        self.manifest_path = self.manifests / "job-001.json"
        self.manifest_path.write_text(json.dumps({
            "id": "job-001",
            "title": "Materi uji",
            "updated_at": "2026-12-28T00:00:00+00:00",
            "stage": "ceo",
            "status": "waiting",
            "script": {"narasi": "Contoh"},
            "production": {
                "clips": [{"source": "pixabay", "id": "clip-1"}],
                "music_id": "track-1",
                "tts_provider": "edge-tts",
                "credits": ["Pixabay"],
                "sumber_fakta": [],
                "qc_teknis": {"passed": True}
            }
        }), encoding="utf-8")
        self.catalog = {"track-1": {"berkas": "track.mp3", "license": "royalty-free"}}
        self.output = self.root / "out"
        self.root_patch = patch.object(exporter, "ROOT", self.root)
        self.root_patch.start()

    def tearDown(self):
        self.root_patch.stop()
        self.temp.cleanup()

    def test_exports_self_contained_zip_with_hashes_and_real_asset_bytes(self):
        result = exporter.export_job(self.manifest_path, self.output, self.catalog)
        archive = Path(result["archive"])
        self.assertTrue(archive.is_file())
        self.assertEqual(result["assets"], 8)
        with zipfile.ZipFile(archive) as bundle:
            names = set(bundle.namelist())
            self.assertIn("job-001/ffmpeg-master.mp4", names)
            self.assertIn("job-001/media/scene-01-footage.mp4", names)
            self.assertIn("job-001/media/scene-01-narration.mp3", names)
            self.assertIn("job-001/media/track.mp3", names)
            self.assertIn("job-001/sub.ass", names)
            metadata = json.loads(bundle.read("job-001/bundle-manifest.json"))
            self.assertEqual(metadata["scene_count"], 1)
            self.assertEqual(len(metadata["assets"]), 8)
            self.assertTrue(all(item["sha256"] for item in metadata["assets"]))
            self.assertEqual(bundle.read("job-001/media/track.mp3"), b"licensed-music")

    def test_exports_valid_bundle_when_production_has_no_background_music(self):
        data = json.loads(self.manifest_path.read_text())
        data["production"]["music_id"] = "none-no-background-music"
        self.manifest_path.write_text(json.dumps(data))
        result = exporter.export_job(self.manifest_path, self.output, self.catalog)
        self.assertEqual(result["assets"], 7)
        with zipfile.ZipFile(result["archive"]) as bundle:
            names = set(bundle.namelist())
            self.assertNotIn("job-001/music-license-entry.json", names)
            metadata = json.loads(bundle.read("job-001/bundle-manifest.json"))
            self.assertEqual(metadata["background_music"], "none")
            self.assertEqual(metadata["music_license"], None)

    def test_rejects_unreviewed_manifest_and_unknown_music(self):
        data = json.loads(self.manifest_path.read_text())
        data["stage"] = "produksi"
        self.manifest_path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "completed QC/review"):
            exporter.export_job(self.manifest_path, self.output, self.catalog)
        data["stage"] = "ceo"
        data["production"]["music_id"] = "missing"
        self.manifest_path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "Unknown licensed music"):
            exporter.export_job(self.manifest_path, self.output, self.catalog)

    def test_rejects_music_path_traversal(self):
        catalog = {"track-1": {"berkas": "../../outside.mp3", "license": "unknown"}}
        with self.assertRaises((ValueError, OSError)):
            exporter.export_job(self.manifest_path, self.output, catalog)

    def test_manifest_selection_ignores_non_completed_and_old_entries(self):
        pending = self.manifests / "pending.json"
        pending.write_text(json.dumps({
            "updated_at": "2026-12-28T00:00:00+00:00",
            "stage": "produksi", "status": "running"
        }))
        old = self.manifests / "old.json"
        old.write_text(json.dumps({
            "updated_at": "2020-01-01T00:00:00+00:00",
            "stage": "ceo", "status": "waiting"
        }))
        remotion = self.manifests / "remotion-pilot.json"
        remotion.write_text(json.dumps({
            "updated_at": "2026-12-28T00:00:00+00:00",
            "stage": "ceo", "status": "waiting",
            "production": {"renderer": "Remotion"}
        }))
        selected = exporter.select_manifests(self.manifests, 1798416000)
        self.assertEqual(selected, [self.manifest_path])


if __name__ == "__main__":
    unittest.main()
