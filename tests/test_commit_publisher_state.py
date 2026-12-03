import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.commit_publisher_state import (
    GIT_ACTIONS_EMAIL,
    GIT_ACTIONS_NAME,
    siapkan_identitas_git,
)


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

            name = subprocess.run(
                ["git", "-C", str(root), "config", "--local", "--get", "user.name"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            email = subprocess.run(
                ["git", "-C", str(root), "config", "--local", "--get", "user.email"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()

            self.assertEqual(name, GIT_ACTIONS_NAME)
            self.assertEqual(email, GIT_ACTIONS_EMAIL)

    def test_identity_configuration_failure_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Bukan repositori Git: git config harus gagal secara tertutup.
            self.assertNotEqual(siapkan_identitas_git(root), 0)


if __name__ == "__main__":
    unittest.main()
