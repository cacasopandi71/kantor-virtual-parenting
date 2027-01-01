"""Commit hanya state manifes preview pada branch khusus CEO preview."""
import os
import re
import subprocess
from pathlib import Path

BRANCH = "feat/youtube-private-ceo-review"


def run(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=False, text=True, capture_output=True,
    )


def main():
    root = Path(__file__).resolve().parent.parent
    if not (root / ".git").exists():
        print("ERROR: direktori Git tidak ditemukan.")
        return 1
    branch = run(root, "branch", "--show-current")
    if branch.returncode or branch.stdout.strip() != BRANCH:
        print("ERROR: penyimpanan state hanya diizinkan pada branch preview khusus.")
        return 1
    content_id = os.environ.get("CONTENT_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", content_id):
        print("ERROR: CONTENT_ID tidak valid.")
        return 1
    target = f"state/manifests/{content_id}.json"
    if not (root / target).is_file():
        print("ERROR: manifes target tidak ditemukan.")
        return 1
    staged = run(root, "diff", "--cached", "--quiet")
    if staged.returncode == 1:
        print("ERROR: index sudah berisi perubahan staged.")
        return 1
    if staged.returncode != 0:
        print(staged.stderr)
        return staged.returncode
    add = run(root, "add", "--", target)
    if add.returncode:
        print(add.stderr)
        return add.returncode
    names = run(root, "diff", "--cached", "--name-only")
    if names.returncode or names.stdout.splitlines() != [target]:
        print("ERROR: commit dibatalkan karena staged files bukan hanya manifes target.")
        return 1
    diff = run(root, "diff", "--cached", "--quiet")
    if diff.returncode == 0:
        print("Tidak ada perubahan state preview.")
        return 0
    if diff.returncode != 1:
        print(diff.stderr)
        return diff.returncode
    for key, value in (
        ("user.name", "github-actions[bot]"),
        ("user.email", "41898282+github-actions[bot]@users.noreply.github.com"),
    ):
        result = run(root, "config", "--local", key, value)
        if result.returncode:
            print(result.stderr)
            return result.returncode
    commit = run(root, "commit", "-m", f"chore: simpan state preview {content_id}")
    if commit.returncode:
        print(commit.stdout, commit.stderr)
        return commit.returncode
    push = run(root, "push", "origin", f"HEAD:{BRANCH}")
    if push.returncode:
        print(push.stdout, push.stderr)
        return push.returncode
    print("State preview tersimpan pada branch khusus.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
