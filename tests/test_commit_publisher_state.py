import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.commit_publisher_state import (
    GIT_ACTIONS_EMAIL,
    GIT_ACTIONS_NAME,
    siapkan_identitas_git,
    stage_satu_manifes,
)


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def repository(root):
    subprocess.run(
        ["git", "init", "-q", "-b", "main", str(root)],
        check=True,
        capture_output=True,
        text=True,
    )
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.com")
    (root / "state/manifests").mkdir(parents=True)
    (root / "state/manifests/a.json").write_text('{"id":"a"}\n', encoding="utf-8")
    (root / "state/manifests/b.json").write_text('{"id":"b"}\n', encoding="utf-8")
    git(root, "add", "state/manifests")
    git(root, "commit", "-m", "baseline")


class PublisherGitIdentityTests(unittest.TestCase):
    def test_sets_local_github_actions_commit_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(
                ["git", "init", "-q", str(root)],
                check=True,
                capture_output=True,
                text=True,
            )

            self.assertEqual(siapkan_identitas_git(root), 0)
            name = git(root, "config", "--local", "--get", "user.name").stdout.strip()
            email = git(root, "config", "--local", "--get", "user.email").stdout.strip()
            self.assertEqual(name, GIT_ACTIONS_NAME)
            self.assertEqual(email, GIT_ACTIONS_EMAIL)

    def test_identity_configuration_failure_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertNotEqual(siapkan_identitas_git(Path(directory)), 0)


class PublisherManifestStagingTests(unittest.TestCase):
    def test_only_requested_manifest_is_staged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository(root)
            (root / "state/manifests/a.json").write_text('{"id":"a","status":"approved"}\n', encoding="utf-8")
            (root / "state/manifests/b.json").write_text('{"id":"b","status":"waiting"}\n', encoding="utf-8")

            self.assertEqual(stage_satu_manifes(root, "a"), 0)
            staged = git(root, "diff", "--cached", "--name-only").stdout.splitlines()
            self.assertEqual(staged, ["state/manifests/a.json"])

    def test_pre_staged_unrelated_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository(root)
            (root / "unrelated.txt").write_text("do not commit\n", encoding="utf-8")
            git(root, "add", "unrelated.txt")
            (root / "state/manifests/a.json").write_text('{"id":"a","status":"approved"}\n', encoding="utf-8")

            self.assertNotEqual(stage_satu_manifes(root, "a"), 0)
            staged = git(root, "diff", "--cached", "--name-only").stdout.splitlines()
            self.assertEqual(staged, ["unrelated.txt"])

    def test_invalid_or_missing_content_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository(root)
            self.assertNotEqual(stage_satu_manifes(root, "../a"), 0)
            self.assertNotEqual(stage_satu_manifes(root, "missing"), 0)


if __name__ == "__main__":
    unittest.main()
