
import base64
import hashlib
import hmac
import json
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.drive import (
    DriveAppsScript,
    DriveBridgeError,
    _mime_type_berkas,
)


URL = "https://script.google.com/macros/s/test/exec"
SECRET = "test-secret"


def response_json(data):
    response = Mock()
    response.json.return_value = data
    response.raise_for_status.return_value = None
    return response


class TestDriveAppsScript(unittest.TestCase):

    def setUp(self):
        self.client = DriveAppsScript(URL, SECRET)

    # --------------------------------------------------
    # KONFIGURASI
    # --------------------------------------------------

    def test_requires_url_and_secret(self):
        with self.assertRaises(DriveBridgeError):
            DriveAppsScript(url="", secret="")

    def test_rejects_non_google_script_url(self):
        with self.assertRaisesRegex(
            DriveBridgeError,
            "URL HTTPS Google Apps Script",
        ):
            DriveAppsScript(
                "https://example.com/bridge",
                SECRET,
            )

    def test_rejects_http_url(self):
        with self.assertRaises(DriveBridgeError):
            DriveAppsScript(
                "http://script.google.com/macros/s/test/exec",
                SECRET,
            )

    # --------------------------------------------------
    # HMAC DAN AUTENTIKASI
    # --------------------------------------------------

    @patch("pipeline.drive.requests.post")
    def test_signed_request_envelope(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"status": "ok"},
        })

        self.assertEqual(
            self.client.health()["status"],
            "ok",
        )

        envelope = post.call_args.kwargs["json"]

        message = (
            f"{envelope['timestamp']}\n"
            f"{envelope['nonce']}\n"
            f"{envelope['payload']}"
        ).encode()

        expected = hmac.new(
            SECRET.encode(),
            message,
            hashlib.sha256,
        ).hexdigest()

        self.assertEqual(
            envelope["signature"],
            expected,
        )

        payload = json.loads(envelope["payload"])

        self.assertEqual(
            payload["action"],
            "health",
        )

        self.assertTrue(envelope["timestamp"])
        self.assertTrue(envelope["nonce"])

    @patch("pipeline.drive.requests.post")
    def test_bridge_error_is_not_silenced(self, post):
        post.return_value = response_json({
            "ok": False,
            "error": "Signature tidak valid",
        })

        with self.assertRaisesRegex(
            DriveBridgeError,
            "Signature tidak valid",
        ):
            self.client.health()

    @patch("pipeline.drive.requests.post")
    def test_invalid_result_structure(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": [],
        })

        with self.assertRaisesRegex(
            DriveBridgeError,
            "bukan objek JSON",
        ):
            self.client.health()

    @patch("pipeline.drive.requests.post")
    def test_invalid_response_structure(self, post):
        post.return_value = response_json([])

        with self.assertRaisesRegex(
            DriveBridgeError,
            "bukan objek JSON",
        ):
            self.client.health()

    @patch("pipeline.drive.requests.post")
    def test_invalid_json_response(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.side_effect = ValueError("Invalid JSON")
        post.return_value = response

        with self.assertRaisesRegex(
            DriveBridgeError,
            "bukan JSON",
        ):
            self.client.health()

    @patch("pipeline.drive.requests.post")
    def test_timeout_is_reported(self, post):
        import requests

        post.side_effect = requests.exceptions.Timeout()

        with self.assertRaises(DriveBridgeError) as context:
            self.client.health()

        pesan_error = str(context.exception).casefold()

        self.assertIn("waktu tunggu", pesan_error)
        self.assertIn("apps script bridge", pesan_error)

    # --------------------------------------------------
    # MIME TYPE
    # --------------------------------------------------

    def test_mime_mp4(self):
        self.assertEqual(
            _mime_type_berkas("video.mp4"),
            "video/mp4",
        )

    def test_mime_json(self):
        self.assertEqual(
            _mime_type_berkas("manifest.json"),
            "application/json",
        )

    def test_mime_unknown(self):
        self.assertEqual(
            _mime_type_berkas("file.xyz_unknown"),
            "application/octet-stream",
        )

    # --------------------------------------------------
    # UPLOAD
    # --------------------------------------------------

    @patch("pipeline.drive.requests.put")
    @patch("pipeline.drive.requests.post")
    def test_upload_mp4_berhasil(self, post, put):
        post.side_effect = [
            response_json({"ok": True, "result": {"upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test"}}),
            response_json({"ok": True, "result": {"completed": True, "file_id": "video123"}}),
        ]

        put.return_value = response_json({
            "id": "video123",
            "md5Checksum": "abc123",
        })

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"isi video")

            hasil = self.client.unggah(
                path,
                "F_WAIT",
                "video.mp4",
                "Video pengujian",
            )

        self.assertEqual(
            hasil,
            {
                "id": "video123",
                "md5": "abc123",
                "reused": False,
            },
        )

        payload = json.loads(
            post.call_args_list[0].kwargs["json"]["payload"]
        )

        self.assertEqual(
            payload["action"],
            "create_upload",
        )

        self.assertEqual(
            payload["mime_type"],
            "video/mp4",
        )

        self.assertEqual(
            payload["folder_id"],
            "F_WAIT",
        )

        self.assertEqual(payload["sha256"], hashlib.sha256(b"isi video").hexdigest())
        self.assertEqual(
            payload["idempotency_key"],
            hashlib.sha256(
                f"F_WAIT\\nvideo.mp4\\n{hashlib.sha256(b'isi video').hexdigest()}".encode("utf-8")
            ).hexdigest(),
        )

        self.assertEqual(
            put.call_args.kwargs["headers"]["Content-Type"],
            "video/mp4",
        )

    @patch("pipeline.drive.requests.put")
    @patch("pipeline.drive.requests.post")
    def test_upload_uses_existing_file_without_second_put(self, post, put):
        post.return_value = response_json({
            "ok": True,
            "result": {"existing_file": {"id": "existing-video", "md5Checksum": "md5-existing"}},
        })
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"isi video")
            result = self.client.unggah(path, "F_WAIT", "video.mp4")
        self.assertEqual(result, {
            "id": "existing-video", "md5": "md5-existing", "reused": True
        })
        put.assert_not_called()
        payload = json.loads(post.call_args.kwargs["json"]["payload"])
        self.assertEqual(payload["action"], "create_upload")
        self.assertTrue(payload["idempotency_key"])

    @patch("pipeline.drive.requests.put")
    @patch("pipeline.drive.requests.post")
    def test_upload_json_berhasil(self, post, put):
        post.side_effect = [
            response_json({"ok": True, "result": {"upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test"}}),
            response_json({"ok": True, "result": {"completed": True, "file_id": "manifest123"}}),
        ]

        put.return_value = response_json({
            "id": "manifest123",
            "md5Checksum": "md5json",
        })

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "manifest.json"
            path.write_text(
                '{"id":"v1","status":"waiting"}',
                encoding="utf-8",
            )

            hasil = self.client.unggah(
                path,
                "F_WAIT",
                "manifest.json",
            )

        self.assertEqual(
            hasil["id"],
            "manifest123",
        )

        payload = json.loads(
            post.call_args_list[0].kwargs["json"]["payload"]
        )

        self.assertEqual(
            payload["mime_type"],
            "application/json",
        )

        self.assertEqual(
            put.call_args.kwargs["headers"]["Content-Type"],
            "application/json",
        )

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_uses_server_acknowledged_chunk_offsets(self, put):
        import hashlib
        content = b"x" * 300000
        key = hashlib.sha256(
            f"F_WAIT\\nvideo.mp4\\n{hashlib.sha256(content).hexdigest()}".encode()
        ).hexdigest()
        session = {"status": "active", "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
                   "next_offset": 0, "size": len(content), "name": "video.mp4",
                   "mime_type": "video/mp4", "sha256": hashlib.sha256(content).hexdigest(),
                   "md5": hashlib.md5(content, usedforsecurity=False).hexdigest(),
                   "idempotency_key": key}
        response_308 = Mock(status_code=308, headers={"Range": "bytes=0-262143"})
        response_final = response_json({"id": "resumed-video", "md5Checksum": session["md5"]})
        response_final.status_code = 200
        response_final.headers = {}
        put.side_effect = [response_308, response_final]
        with patch.object(self.client, "resume_upload", return_value=session), \
             patch.object(self.client, "_call", return_value={"completed": True, "file_id": "resumed-video"}):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                result = self.client.resume_unggah(path, "F_WAIT", "video.mp4", chunk_size=262144)
        self.assertEqual(result["id"], "resumed-video")
        self.assertEqual([call.kwargs["headers"]["Content-Range"] for call in put.call_args_list],
                         ["bytes 0-262143/300000", "bytes 262144-299999/300000"])
        self.assertEqual(len(put.call_args_list[0].kwargs["data"]), 262144)
        self.assertEqual(len(put.call_args_list[1].kwargs["data"]), 37856)

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_rejects_malformed_range_acknowledgement(self, put):
        import hashlib
        content = b"x" * 300000
        sha = hashlib.sha256(content).hexdigest()
        md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
        key = hashlib.sha256(f"F_WAIT\\nvideo.mp4\\n{sha}".encode()).hexdigest()
        session = {"status": "active", "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
                   "next_offset": 0, "size": len(content), "name": "video.mp4",
                   "mime_type": "video/mp4", "sha256": sha, "md5": md5,
                   "idempotency_key": key}
        put.return_value = Mock(status_code=308, headers={"Range": "bytes=0-262143trailing"})
        with patch.object(self.client, "resume_upload", return_value=session), \
             patch.object(self.client, "_call") as bridge_call:
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                with self.assertRaisesRegex(DriveBridgeError, "acknowledgement"):
                    self.client.resume_unggah(path, "F_WAIT", "video.mp4", chunk_size=262144)
        self.assertEqual(put.call_count, 1)
        bridge_call.assert_not_called()

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_timeout_reprobes_before_sending_more_bytes(self, put):
        import hashlib
        import requests
        content = b"y" * 300000
        sha = hashlib.sha256(content).hexdigest()
        md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
        key = hashlib.sha256(f"F_WAIT\\nvideo.mp4\\n{sha}".encode()).hexdigest()
        def session(offset):
            return {"status": "active", "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
                    "next_offset": offset, "size": len(content), "name": "video.mp4",
                    "mime_type": "video/mp4", "sha256": sha, "md5": md5,
                    "idempotency_key": key}
        final = response_json({"id": "timeout-recovered", "md5Checksum": md5})
        final.status_code = 201
        final.headers = {}
        put.side_effect = [requests.exceptions.Timeout(), final]
        with patch.object(self.client, "resume_upload", side_effect=[session(0), session(262144)]) as probe, \
             patch.object(self.client, "_call", return_value={"completed": True, "file_id": "timeout-recovered"}):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                result = self.client.resume_unggah(path, "F_WAIT", "video.mp4", chunk_size=262144)
        self.assertEqual(result["id"], "timeout-recovered")
        self.assertEqual(probe.call_count, 2)
        self.assertEqual(put.call_args.kwargs["headers"]["Content-Range"], "bytes 262144-299999/300000")
        self.assertEqual(len(put.call_args.kwargs["data"]), 37856)

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_reconciles_lost_final_response_by_verifying_drive_bytes(self, put):
        import hashlib
        import tempfile
        from pathlib import Path
        content = b"completed-on-drive"
        sha = hashlib.sha256(content).hexdigest()
        md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
        key = hashlib.sha256(f"F_WAIT\\nvideo.mp4\\n{sha}".encode()).hexdigest()
        reservation = {"name": "video.mp4", "mime_type": "video/mp4", "size": len(content),
                       "sha256": sha, "md5": md5}
        inspection = {"status": "verified_completed_pending", "reservation": reservation,
                      "matching_files": [{"id": "already-finished"}]}
        with patch.object(self.client, "resume_upload",
                          side_effect=DriveBridgeError("session completed")), \
             patch.object(self.client, "inspect_upload", return_value=inspection), \
             patch.object(self.client, "unduh",
                          side_effect=lambda file_id, target: Path(target).write_bytes(content)), \
             patch.object(self.client, "_call",
                          return_value={"completed": True, "file_id": "already-finished"}) as call:
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                result = self.client.resume_unggah(path, "F_WAIT", "video.mp4")
        self.assertEqual(result, {"id": "already-finished", "md5": md5, "reused": True})
        put.assert_not_called()
        self.assertEqual(call.call_args.args[0], "complete_upload")

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_expired_or_unknown_session_does_not_create_new_upload(self, put):
        import hashlib
        content = b"still-pending"
        sha = hashlib.sha256(content).hexdigest()
        with patch.object(self.client, "resume_upload",
                          side_effect=DriveBridgeError("session expired")), \
             patch.object(self.client, "inspect_upload",
                          return_value={"status": "pending_no_completed_file_session_unknown"}):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                with self.assertRaises(DriveBridgeError):
                    self.client.resume_unggah(path, "F_WAIT", "video.mp4")
        put.assert_not_called()

    def test_unggah_retries_pending_reservation_through_resume_without_new_session(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"resume-existing")
            with patch.object(self.client, "_call",
                              side_effect=DriveBridgeError("Upload dengan idempotency key ini masih pending")), \
                 patch.object(self.client, "resume_unggah",
                              return_value={"id": "resumed-id", "md5": "verified-md5", "reused": False}) as resume:
                result = self.client.unggah(path, "F_WAIT", "video.mp4")
        self.assertEqual(result["id"], "resumed-id")
        resume.assert_called_once_with(path, "F_WAIT", "video.mp4", "", guard=None)

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_stops_after_repeated_timeouts_without_progress(self, put):
        import hashlib
        import requests
        content = b"no-progress"
        sha = hashlib.sha256(content).hexdigest()
        md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
        key = hashlib.sha256(f"F_WAIT\\nvideo.mp4\\n{sha}".encode()).hexdigest()
        session = {"status": "active", "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
                   "next_offset": 0, "size": len(content), "name": "video.mp4",
                   "mime_type": "video/mp4", "sha256": sha, "md5": md5,
                   "idempotency_key": key}
        put.side_effect = [requests.exceptions.Timeout() for _ in range(5)]
        with patch.object(self.client, "resume_upload", return_value=session) as probe, \
             patch.object(self.client, "inspect_upload",
                          return_value={"status": "pending_no_completed_file_session_unknown"}):
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "video.mp4"
                path.write_bytes(content)
                with self.assertRaisesRegex(DriveBridgeError, "lima probe ulang"):
                    self.client.resume_unggah(path, "F_WAIT", "video.mp4")
        self.assertEqual(put.call_count, 5)
        self.assertEqual(probe.call_count, 6)

    @patch("pipeline.drive.requests.put")
    def test_resume_unggah_rechecks_lease_before_each_chunk(self, put):
        import hashlib
        content = b"z" * 300000
        sha = hashlib.sha256(content).hexdigest()
        md5 = hashlib.md5(content, usedforsecurity=False).hexdigest()
        key = hashlib.sha256(f"F_WAIT\\nvideo.mp4\\n{sha}".encode()).hexdigest()
        session = {"status": "active", "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
                   "next_offset": 0, "size": len(content), "name": "video.mp4",
                   "mime_type": "video/mp4", "sha256": sha, "md5": md5,
                   "idempotency_key": key}
        class Lease:
            def __init__(self):
                self.calls = 0
            def assert_active(self):
                self.calls += 1
                if self.calls >= 2:
                    raise RuntimeError("lease lost before next chunk")
        put.return_value = Mock(status_code=308, headers={"Range": "bytes=0-262143"})
        lease = Lease()
        with patch.object(self.client, "resume_upload", return_value=session), \
             tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(content)
            with self.assertRaisesRegex(RuntimeError, "lease lost"):
                self.client.resume_unggah(path, "F_WAIT", "video.mp4",
                                          chunk_size=262144, guard=lease)
        self.assertEqual(put.call_count, 1)
        self.assertEqual(lease.calls, 2)

    def test_upload_file_tidak_ditemukan(self):
        with self.assertRaisesRegex(
            DriveBridgeError,
            "tidak ditemukan",
        ):
            self.client.unggah(
                "/tmp/file-tidak-ada.mp4",
                "F_WAIT",
                "video.mp4",
            )

    def test_upload_file_kosong(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "kosong.mp4"
            path.write_bytes(b"")

            with self.assertRaisesRegex(
                DriveBridgeError,
                "Berkas kosong",
            ):
                self.client.unggah(
                    path,
                    "F_WAIT",
                    "kosong.mp4",
                )

    @patch("pipeline.drive.requests.post")
    def test_resume_upload_rejects_https_url_outside_google_drive(self, post):
        key = "d" * 64
        post.return_value = response_json({"ok": True, "result": {
            "status": "active", "upload_url": "https://evil.example/session",
            "next_offset": 0, "size": 100, "idempotency_key": key,
        }})
        with self.assertRaisesRegex(DriveBridgeError, "URL HTTPS"):
            self.client.resume_upload(key)

    @patch("pipeline.drive.requests.post")
    def test_upload_url_harus_https(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {
                "upload_url": "http://upload.example.com/session",
            },
        })

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"isi video")

            with self.assertRaisesRegex(
                DriveBridgeError,
                "URL HTTPS",
            ):
                self.client.unggah(
                    path,
                    "F_WAIT",
                    "video.mp4",
                )

    @patch("pipeline.drive.requests.put")
    @patch("pipeline.drive.requests.post")
    def test_upload_tanpa_id_gagal(self, post, put):
        post.return_value = response_json({
            "ok": True,
            "result": {
                "upload_url": "https://www.googleapis.com/upload/drive/v3/files?upload_id=test",
            },
        })

        put.return_value = response_json({
            "md5Checksum": "abc",
        })

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "video.mp4"
            path.write_bytes(b"isi video")

            with self.assertRaisesRegex(
                DriveBridgeError,
                "tidak mengembalikan ID file",
            ):
                self.client.unggah(
                    path,
                    "F_WAIT",
                    "video.mp4",
                )

    @patch("pipeline.drive.requests.post")
    def test_inspect_upload_is_read_only(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"status": "pending_no_completed_file_session_unknown",
                       "reservation_present": True, "matching_files": [],
                       "session_state": "unknown_not_recorded"},
        })
        key = "a" * 64
        result = self.client.inspect_upload(key)
        self.assertEqual(result["status"], "pending_no_completed_file_session_unknown")
        payload = json.loads(post.call_args.kwargs["json"]["payload"])
        self.assertEqual(payload, {"action": "inspect_upload", "idempotency_key": key})

    def test_inspect_upload_rejects_invalid_key_without_network(self):
        with patch("pipeline.drive.requests.post") as post:
            with self.assertRaisesRegex(DriveBridgeError, "64 karakter"):
                self.client.inspect_upload("invalid")
            post.assert_not_called()

    # --------------------------------------------------
    # DOWNLOAD
    # --------------------------------------------------

    @patch("pipeline.drive.requests.post")
    def test_download_berhasil(self, post):
        isi = b"isi video untuk pengujian"
        panjang = len(isi)

        post.side_effect = [
            response_json({
                "ok": True,
                "result": {
                    "size": panjang,
                },
            }),
            response_json({
                "ok": True,
                "result": {
                    "data_b64": base64.b64encode(
                        isi
                    ).decode(),
                    "start": 0,
                    "end": panjang - 1,
                    "size": panjang,
                },
            }),
        ]

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hasil.mp4"

            self.client.unduh(
                "video123",
                path,
            )

            self.assertEqual(
                path.read_bytes(),
                isi,
            )

    @patch("pipeline.drive.requests.post")
    def test_download_chunk_tidak_melebihi_batas_bridge(self, post):
        isi = b"x" * 300_000
        potongan = [isi[i:i + 256 * 1024] for i in range(0, len(isi), 256 * 1024)]
        post.side_effect = [
            response_json({"ok": True, "result": {"size": len(isi)}}),
            *[
                response_json({
                    "ok": True,
                    "result": {
                        "data_b64": base64.b64encode(chunk).decode(),
                        "start": start,
                        "end": start + len(chunk) - 1,
                    },
                })
                for start, chunk in (
                    (0, potongan[0]),
                    (len(potongan[0]), potongan[1]),
                )
            ],
        ]

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hasil.mp4"
            self.client.unduh("video123", path)
            self.assertEqual(path.read_bytes(), isi)

        requests = [
            json.loads(call.kwargs["json"]["payload"])
            for call in post.call_args_list[1:]
        ]
        self.assertEqual([item["length"] for item in requests], [262144, 37856])
        self.assertTrue(all(item["length"] <= 262144 for item in requests))

    @patch("pipeline.drive.requests.post")
    def test_download_base64_tidak_valid(self, post):
        post.side_effect = [
            response_json({
                "ok": True,
                "result": {"size": 10},
            }),
            response_json({
                "ok": True,
                "result": {
                    "data_b64": "%%%",
                    "start": 0,
                    "end": 9,
                    "size": 10,
                },
            }),
        ]

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hasil.mp4"

            with self.assertRaisesRegex(
                DriveBridgeError,
                "Base64 tidak valid",
            ):
                self.client.unduh(
                    "video123",
                    path,
                )

            self.assertFalse(path.exists())

    @patch("pipeline.drive.requests.post")
    def test_download_chunk_terlalu_panjang(self, post):
        isi_berlebih = b"lebih panjang"

        post.side_effect = [
            response_json({
                "ok": True,
                "result": {"size": 3},
            }),
            response_json({
                "ok": True,
                "result": {
                    "data_b64": base64.b64encode(
                        isi_berlebih
                    ).decode(),
                    "start": 0,
                    "end": len(isi_berlebih) - 1,
                    "size": 3,
                },
            }),
        ]

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hasil.mp4"

            with self.assertRaisesRegex(
                DriveBridgeError,
                "Ukuran potongan unduhan tidak sesuai",
            ):
                self.client.unduh(
                    "video123",
                    path,
                )

            self.assertFalse(path.exists())

    @patch("pipeline.drive.requests.post")
    def test_download_ukuran_nol_ditolak(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"size": 0},
        })

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "hasil.mp4"

            with self.assertRaisesRegex(
                DriveBridgeError,
                "Ukuran berkas",
            ):
                self.client.unduh(
                    "video123",
                    path,
                )

    # --------------------------------------------------
    # KEAMANAN FOLDER KEPUTUSAN
    # --------------------------------------------------

    @patch("pipeline.drive.requests.post")
    def test_folder_keputusan_tidak_bisa_ditulis(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {
                "id": "F_OK",
                "name": "Disetujui",
            },
        })

        self.assertFalse(
            self.client.folder_bisa_ditulis("F_OK")
        )

        payload = json.loads(
            post.call_args.kwargs["json"]["payload"]
        )

        self.assertEqual(
            payload["action"],
            "folder_info",
        )

    @patch("pipeline.drive.requests.post")
    def test_folder_bisa_ditulis_mengikuti_kapabilitas_drive(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"id": "F_OK", "name": "Menunggu-Review", "canAddChildren": True},
        })

        self.assertTrue(self.client.folder_bisa_ditulis("F_OK"))

        payload = json.loads(post.call_args.kwargs["json"]["payload"])
        self.assertEqual(payload["action"], "folder_info")

    @patch("pipeline.drive.requests.post")
    def test_folder_tidak_dapat_ditulis_jika_kapabilitas_tidak_ada(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"id": "F_OK", "name": "Menunggu-Review", "canAddChildren": False},
        })

        self.assertFalse(self.client.folder_bisa_ditulis("F_OK"))

    @patch("pipeline.drive.requests.post")
    def test_hapus_file_uji(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {"deleted": True},
        })

        hasil = self.client.hapus_file_uji(
            "__drive-test-123"
        )

        self.assertTrue(hasil["deleted"])

        payload = json.loads(
            post.call_args.kwargs["json"]["payload"]
        )

        self.assertEqual(
            payload["action"],
            "delete_test_file",
        )


    # --------------------------------------------------
    # PERSETUJUAN CEO — PEMINDAHAN PASANGAN VIDEO + JSON
    # --------------------------------------------------

    @patch("pipeline.drive.requests.post")
    def test_approve_and_move_pair_sends_exact_package_references(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": {
                "content_id": "paket-123",
                "video_file_id": "drive-video",
                "manifest_file_id": "drive-json",
                "destination": "approved",
                "video_moved": True,
                "manifest_moved": True,
                "already_moved": False,
            },
        })

        result = self.client.approve_and_move_pair(
            "paket-123",
            "drive-video",
            "drive-json",
            "a" * 64,
        )

        self.assertTrue(result["video_moved"])
        self.assertTrue(result["manifest_moved"])
        payload = json.loads(post.call_args.kwargs["json"]["payload"])
        self.assertEqual(payload, {
            "action": "approve_and_move_pair",
            "content_id": "paket-123",
            "video_file_id": "drive-video",
            "manifest_file_id": "drive-json",
            "sha256": "a" * 64,
        })

    @patch("pipeline.drive.requests.post")
    def test_approve_and_move_pair_does_not_silence_bridge_rejection(self, post):
        post.return_value = response_json({
            "ok": False,
            "error": "Isi JSON pendamping tidak cocok",
        })

        with self.assertRaisesRegex(
            DriveBridgeError,
            "JSON pendamping tidak cocok",
        ):
            self.client.approve_and_move_pair(
                "paket-123",
                "drive-video",
                "drive-json",
                "a" * 64,
            )

    @patch("pipeline.drive.requests.post")
    def test_approve_and_move_pair_requires_bridge_success_response(self, post):
        post.return_value = response_json({
            "ok": True,
            "result": [],
        })

        with self.assertRaisesRegex(DriveBridgeError, "bukan objek JSON"):
            self.client.approve_and_move_pair(
                "paket-123",
                "drive-video",
                "drive-json",
                "a" * 64,
            )


if __name__ == "__main__":
    unittest.main()
