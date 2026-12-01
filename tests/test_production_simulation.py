"""End-to-end synthetic approval and publisher recovery simulation.

All external boundaries are replaced with in-memory fakes. This test must never
instantiate the real Drive or YouTube clients and must never access credentials.
"""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from pipeline.publisher import (
    PersetujuanTidakSah,
    publikasikan,
    simulasikan,
)
from pipeline.review import antar_ke_review, rekonsiliasi
from test_review import CFG, PROD, FakeDrive


WAKTU = "2026-12-01T10:00:00+07:00"


class FakeYouTube:
    """In-memory YouTube boundary; no network or credentials."""

    def __init__(self, interrupt_after_acceptance=False):
        self.videos = {}
        self.upload_calls = 0
        self.interrupt_after_acceptance = interrupt_after_acceptance
        self.status_calls = []

    def unggah(self, path, judul, deskripsi, **kwargs):
        self.upload_calls += 1
        video_id = f"synthetic-{self.upload_calls}"
        self.videos[video_id] = {
            "judul": judul,
            "deskripsi": deskripsi,
            "privasi": "private",
            "unggah": "processed",
        }
        if self.interrupt_after_acceptance:
            self.interrupt_after_acceptance = False
            raise TimeoutError("synthetic interruption after server acceptance")
        return video_id

    def cari_ref(self, ref):
        marker = f"(ref: {ref})"
        matches = [
            video_id
            for video_id, video in self.videos.items()
            if marker in video["deskripsi"].splitlines()
        ]
        if len(matches) > 1:
            from pipeline.youtube import RefYouTubeDuplikat
            raise RefYouTubeDuplikat(ref, matches)
        return matches[0] if matches else None

    def status(self, video_id):
        self.status_calls.append(video_id)
        video = self.videos.get(video_id)
        if video is None:
            return None
        return {
            "privasi": video["privasi"],
            "unggah": video["unggah"],
        }


class EndToEndApprovalRecovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kvp-e2e-synthetic-")
        self.addCleanup(self.temp.cleanup)
        self.workdir = Path(self.temp.name)
        self.video_path = self.workdir / "synthetic-review.mp4"
        self.video_path.write_bytes(b"SYNTHETIC VIDEO CONTENT - NOT A REAL FAMILY VIDEO")
        self.drive = FakeDrive()
        self.saved_manifests = []
        self.youtube = FakeYouTube()

        initial = {
            "id": "e2e-synthetic-001",
            "title": "Konten Uji Sintetis",
            "stage": "arsip",
            "status": "ok",
            "updated_at": WAKTU,
            "production": dict(PROD),
        }
        self.waiting_manifest = antar_ke_review(
            initial,
            self.video_path,
            self.drive,
            CFG["menunggu"],
            WAKTU,
        )

    def approve_in_drive(self):
        self.drive.pindah(
            self.waiting_manifest["video"]["file_id"],
            CFG["disetujui"],
        )
        approved, action = rekonsiliasi(
            self.waiting_manifest,
            self.drive,
            CFG,
            self.workdir,
            WAKTU,
        )
        self.assertEqual(action, "disetujui")
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["stage"], "publisher")
        return approved

    def test_approved_review_to_private_upload_simulation(self):
        approved = self.approve_in_drive()

        before = dict(approved)
        simulated, action = simulasikan(
            approved, self.drive, CFG, self.workdir
        )
        self.assertEqual(action, "siap_disimulasikan")
        self.assertEqual(simulated, before)
        self.assertEqual(approved, before)
        self.assertEqual(self.youtube.upload_calls, 0)
        self.assertEqual(self.youtube.videos, {})

        published, action = publikasikan(
            approved,
            self.drive,
            self.youtube,
            CFG,
            self.workdir,
            self.saved_manifests.append,
            WAKTU,
        )
        self.assertEqual(action, "diunggah")
        self.assertEqual(published["status"], "scheduled")
        self.assertEqual(published["publikasi"]["status"], "selesai")
        self.assertEqual(published["youtube_id"], "synthetic-1")
        self.assertEqual(self.youtube.videos["synthetic-1"]["privasi"], "private")
        self.assertEqual(self.youtube.upload_calls, 1)
        self.assertEqual(
            [item["publikasi"]["status"] for item in self.saved_manifests],
            ["mengunggah", "selesai"],
        )
        self.assertEqual(self.youtube.status_calls, ["synthetic-1"])

    def test_ceo_rejection_never_reaches_publisher(self):
        self.drive.pindah(
            self.waiting_manifest["video"]["file_id"],
            CFG["ditolak"],
        )
        rejected, action = rekonsiliasi(
            self.waiting_manifest,
            self.drive,
            CFG,
            self.workdir,
            WAKTU,
        )
        self.assertEqual(action, "ditolak")
        self.assertEqual(rejected["status"], "rejected")
        self.assertEqual(rejected["approval"]["decision"], "rejected")
        with self.assertRaises(PersetujuanTidakSah):
            simulasikan(rejected, self.drive, CFG, self.workdir)
        self.assertEqual(self.youtube.upload_calls, 0)
        self.assertEqual(self.youtube.videos, {})

    def test_interrupted_upload_is_adopted_without_duplicate_upload(self):
        approved = self.approve_in_drive()
        self.youtube.interrupt_after_acceptance = True

        with self.assertRaises(TimeoutError):
            publikasikan(
                approved,
                self.drive,
                self.youtube,
                CFG,
                self.workdir,
                self.saved_manifests.append,
                WAKTU,
            )

        interrupted_manifest = self.saved_manifests[-1]
        self.assertEqual(
            interrupted_manifest["publikasi"]["status"],
            "mengunggah",
        )
        self.assertEqual(self.youtube.upload_calls, 1)
        self.assertEqual(len(self.youtube.videos), 1)

        recovered, action = publikasikan(
            interrupted_manifest,
            self.drive,
            self.youtube,
            CFG,
            self.workdir,
            self.saved_manifests.append,
            WAKTU,
        )
        self.assertEqual(action, "diadopsi")
        self.assertEqual(recovered["youtube_id"], "synthetic-1")
        self.assertEqual(recovered["publikasi"]["status"], "selesai")
        self.assertEqual(self.youtube.upload_calls, 1)
        self.assertEqual(len(self.youtube.videos), 1)
        self.assertEqual(self.youtube.videos["synthetic-1"]["privasi"], "private")


if __name__ == "__main__":
    unittest.main()
