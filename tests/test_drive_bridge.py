import hashlib, hmac, json, unittest
from unittest.mock import Mock, patch
from pipeline.drive import DriveAppsScript, DriveBridgeError

class TestDriveAppsScript(unittest.TestCase):
    def test_requires_url_and_secret(self):
        with self.assertRaises(DriveBridgeError):
            DriveAppsScript(url="", secret="")

    @patch("pipeline.drive.requests.post")
    def test_signed_request_envelope(self, post):
        response = Mock()
        response.json.return_value = {"ok": True, "result": {"status": "ok"}}
        response.raise_for_status.return_value = None
        post.return_value = response
        client = DriveAppsScript("https://script.google.com/macros/s/test/exec", "test-secret")
        self.assertEqual(client.health()["status"], "ok")
        envelope = post.call_args.kwargs["json"]
        message = f"{envelope['timestamp']}\n{envelope['nonce']}\n{envelope['payload']}".encode()
        expected = hmac.new(b"test-secret", message, hashlib.sha256).hexdigest()
        self.assertEqual(envelope["signature"], expected)
        self.assertEqual(json.loads(envelope["payload"])["action"], "health")

    @patch("pipeline.drive.requests.post")
    def test_bridge_error_is_not_silenced(self, post):
        response = Mock()
        response.json.return_value = {"ok": False, "error": "Signature tidak valid"}
        response.raise_for_status.return_value = None
        post.return_value = response
        client = DriveAppsScript("https://script.google.com/macros/s/test/exec", "test-secret")
        with self.assertRaisesRegex(DriveBridgeError, "Signature tidak valid"):
            client.health()

if __name__ == "__main__": unittest.main()
