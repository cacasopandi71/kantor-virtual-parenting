import base64
import json
import unittest
from unittest.mock import patch

from pipeline.github_manifest import load_authoritative_ceo_manifest


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def response_for(content_id="content-123", **overrides):
    manifest = {"id": content_id, "status": "waiting", "stage": "ceo"}
    payload = {
        "type": "file",
        "path": f"state/manifests/{content_id}.json",
        "encoding": "base64",
        "sha": "a" * 40,
        "content": base64.b64encode(json.dumps(manifest).encode()).decode(),
    }
    payload.update(overrides)
    return payload


class AuthoritativeGitHubManifestLoaderTests(unittest.TestCase):
    def test_loads_only_fixed_repo_main_manifest_and_returns_blob_identity(self):
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            seen["accept"] = request.get_header("Accept")
            seen["timeout"] = timeout
            return FakeResponse(response_for())

        result = load_authoritative_ceo_manifest("content-123", token="test-token", opener=opener)
        self.assertEqual(result["manifest"]["id"], "content-123")
        self.assertEqual(result["repository"], "cacasopandi71/kantor-virtual-parenting")
        self.assertEqual(result["branch"], "main")
        self.assertEqual(result["path"], "state/manifests/content-123.json")
        self.assertEqual(result["blob_sha"], "a" * 40)
        self.assertIn("ref=main", seen["url"])
        self.assertIn("/repos/cacasopandi71/kantor-virtual-parenting/contents/", seen["url"])
        self.assertEqual(seen["auth"], "Bearer test-token")
        self.assertEqual(seen["timeout"], 10)

    def test_rejects_invalid_content_id_before_network(self):
        called = []
        with self.assertRaises(ValueError):
            load_authoritative_ceo_manifest("../secrets", token="test-token",
                                            opener=lambda *a, **k: called.append(True))
        self.assertEqual(called, [])

    def test_requires_token(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GITHUB_TOKEN_MISSING"):
                load_authoritative_ceo_manifest("content-123")

    def test_rejects_wrong_path_and_wrong_manifest_identity(self):
        wrong_path = response_for(path="state/manifests/other.json")
        with self.assertRaisesRegex(RuntimeError, "GITHUB_MANIFEST_RESPONSE_INVALID"):
            load_authoritative_ceo_manifest("content-123", token="x",
                                            opener=lambda *a, **k: FakeResponse(wrong_path))

        wrong_id = response_for()
        wrong_id["content"] = base64.b64encode(
            json.dumps({"id": "another-id"}).encode()
        ).decode()
        with self.assertRaisesRegex(RuntimeError, "GITHUB_MANIFEST_ID_MISMATCH"):
            load_authoritative_ceo_manifest("content-123", token="x",
                                            opener=lambda *a, **k: FakeResponse(wrong_id))

    def test_rejects_invalid_base64_and_invalid_json(self):
        for content in ("%%%not-base64%%%", base64.b64encode(b"{").decode()):
            payload = response_for(content=content)
            with self.subTest(content=content), self.assertRaisesRegex(
                RuntimeError, "GITHUB_MANIFEST_CONTENT_INVALID"
            ):
                load_authoritative_ceo_manifest("content-123", token="x",
                                                opener=lambda *a, **k: FakeResponse(payload))

    def test_does_not_accept_non_file_or_unexpected_encoding(self):
        for changes in ({"type": "dir"}, {"encoding": "utf-8"}, {"sha": "bad"}):
            payload = response_for(**changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(
                RuntimeError, "GITHUB_MANIFEST_RESPONSE_INVALID"
            ):
                load_authoritative_ceo_manifest("content-123", token="x",
                                                opener=lambda *a, **k: FakeResponse(payload))


if __name__ == "__main__":
    unittest.main()
