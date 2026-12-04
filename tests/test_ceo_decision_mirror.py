import hashlib
import hmac
import json
import unittest

from pipeline.ceo_decision_mirror import build_verified_ceo_receipt
from pipeline.queue import QueueError


SECRET = "test-only-secret-that-is-at-least-32-bytes"
CEO = "caca.sopandi@gmail.com"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def fixture():
    event = {
        "content_id": "content-123",
        "decision": "approved",
        "decided_at": "2026-12-04T05:00:00+07:00",
        "decided_by": CEO,
        "file_id": "drive-video-1",
        "manifest_file_id": "drive-manifest-1",
        "method": "dashboard",
        "sha256": "a" * 64,
    }
    signature = hmac.new(SECRET.encode(), canonical(event), hashlib.sha256).hexdigest()
    return {
        "id": "content-123",
        "status": "approved",
        "stage": "publisher",
        "video": {"file_id": "drive-video-1", "sha256": "a" * 64},
        "manifest_drive": {"file_id": "drive-manifest-1"},
        "approval": {**event, "signature": signature},
    }


class CEOManifestMirrorVerificationTests(unittest.TestCase):
    def verify(self, manifest=None, **kwargs):
        return build_verified_ceo_receipt(
            manifest or fixture(), signing_secret=SECRET,
            expected_ceo_email=CEO, **kwargs,
        )

    def test_valid_hmac_manifest_produces_stable_receipt(self):
        first = self.verify()
        second = self.verify()
        self.assertEqual(first, second)
        self.assertEqual(first["source_system"], "github_manifest_hmac")
        self.assertEqual(first["authenticated_actor"], CEO)
        self.assertEqual(first["decision"], "approved")
        self.assertTrue(first["source_decision_id"])
        self.assertTrue(first["idempotency_key"].startswith("ceo-manifest-v1:"))

    def test_tampered_event_is_rejected(self):
        manifest = fixture()
        manifest["approval"]["decision"] = "rejected"
        with self.assertRaises(QueueError) as raised:
            self.verify(manifest)
        self.assertEqual(raised.exception.code, "INVALID_SOURCE_SIGNATURE")

    def test_actor_must_match_ceo_allowlist(self):
        manifest = fixture()
        manifest["approval"]["decided_by"] = "other@example.com"
        # The HMAC is now also invalid; identity check fails closed first.
        with self.assertRaises(QueueError) as raised:
            self.verify(manifest)
        self.assertEqual(raised.exception.code, "INVALID_SOURCE_RECEIPT")

    def test_package_binding_is_required(self):
        manifest = fixture()
        manifest["video"]["sha256"] = "b" * 64
        with self.assertRaises(QueueError) as raised:
            self.verify(manifest)
        self.assertEqual(raised.exception.code, "SOURCE_PACKAGE_MISMATCH")

    def test_timezone_aware_timestamp_is_required(self):
        manifest = fixture()
        manifest["approval"]["decided_at"] = "2026-12-04T05:00:00"
        manifest["approval"]["signature"] = hmac.new(
            SECRET.encode(), canonical({k: manifest["approval"][k] for k in (
                "content_id", "decision", "decided_at", "decided_by", "file_id",
                "manifest_file_id", "method", "sha256")}), hashlib.sha256
        ).hexdigest()
        with self.assertRaises(QueueError) as raised:
            self.verify(manifest)
        self.assertEqual(raised.exception.code, "INVALID_SOURCE_RECEIPT")

    def test_wrong_secret_and_short_secret_are_rejected(self):
        manifest = fixture()
        with self.assertRaises(QueueError) as raised:
            build_verified_ceo_receipt(manifest, signing_secret="x" * 40, expected_ceo_email=CEO)
        self.assertEqual(raised.exception.code, "INVALID_SOURCE_SIGNATURE")
        with self.assertRaises(QueueError) as raised:
            build_verified_ceo_receipt(manifest, signing_secret="short", expected_ceo_email=CEO)
        self.assertEqual(raised.exception.code, "CONFIG_MISSING")

    def test_replay_identity_changes_when_signed_source_event_changes(self):
        original = self.verify()
        changed = fixture()
        changed["approval"]["reason"] = "new reason"  # not part of the signed event
        self.assertEqual(original["source_decision_id"], self.verify(changed)["source_decision_id"])
        changed = fixture()
        changed["approval"]["decided_at"] = "2026-12-04T05:01:00+07:00"
        changed["approval"]["signature"] = hmac.new(
            SECRET.encode(), canonical({k: changed["approval"][k] for k in (
                "content_id", "decision", "decided_at", "decided_by", "file_id",
                "manifest_file_id", "method", "sha256")}), hashlib.sha256
        ).hexdigest()
        self.assertNotEqual(original["source_decision_id"], self.verify(changed)["source_decision_id"])


if __name__ == "__main__":
    unittest.main()
