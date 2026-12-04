"""Commit dan push satu manifes Publisher ke branch main."""

import os
import re
import subprocess
import sys
from pathlib import Path


GIT_ACTIONS_NAME = "github-actions[bot]"
GIT_ACTIONS_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"


def jalankan(perintah):
    return subprocess.run(
        perintah,
        check=False,
        text=True,
        capture_output=True,
    )


def siapkan_identitas_git(root):
    """Tetapkan identitas commit lokal yang stabil untuk runner GitHub Actions."""
    for key, value in (
        ("user.name", GIT_ACTIONS_NAME),
        ("user.email", GIT_ACTIONS_EMAIL),
    ):
        hasil = jalankan(
            ["git", "-C", str(root), "config", "--local", key, value]
        )
        if hasil.returncode != 0:
            print(hasil.stderr)
            return hasil.returncode
    return 0


def stage_satu_manifes(root, content_id):
    """Stage hanya manifest target; tolak index yang sudah berisi perubahan lain."""
    if not isinstance(content_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", content_id
    ):
        print("ERROR: CONTENT_ID tidak valid.")
        return 1

    target = f"state/manifests/{content_id}.json"
    if not (root / target).is_file():
        print("ERROR: Manifes target tidak ditemukan.")
        return 1

    staged_awal = jalankan(
        ["git", "-C", str(root), "diff", "--cached", "--quiet"]
    )
    if staged_awal.returncode == 1:
        print("ERROR: Index Git sudah berisi perubahan staged; commit dibatalkan.")
        return 1
    if staged_awal.returncode != 0:
        print(staged_awal.stderr)
        return staged_awal.returncode

    tambah = jalankan(["git", "-C", str(root), "add", "--", target])
    if tambah.returncode != 0:
        print(tambah.stderr)
        return tambah.returncode

    daftar = jalankan(
        ["git", "-C", str(root), "diff", "--cached", "--name-only"]
    )
    if daftar.returncode != 0:
        print(daftar.stderr)
        return daftar.returncode
    nama = [line for line in daftar.stdout.splitlines() if line]
    if nama != [target]:
        print("ERROR: Index tidak terbatas pada manifes target; commit dibatalkan.")
        return 1
    return 0


def main():
    root = Path(__file__).resolve().parent.parent

    if not (root / ".git").exists():
        print("ERROR: Direktori Git tidak ditemukan.")
        return 1

    cabang = jalankan(
        ["git", "-C", str(root), "branch", "--show-current"]
    )
    if cabang.returncode != 0:
        print(cabang.stderr)
        return cabang.returncode
    if cabang.stdout.strip() != "main":
        print("ERROR: Publisher hanya boleh berjalan di branch main.")
        return 1

    content_id = os.environ.get("CONTENT_ID", "")
    staged = stage_satu_manifes(root, content_id)
    if staged != 0:
        return staged

    perubahan = jalankan(
        ["git", "-C", str(root), "diff", "--cached", "--quiet"]
    )
    if perubahan.returncode == 0:
        print("Tidak ada perubahan manifes untuk di-commit.")
        return 0
    if perubahan.returncode != 1:
        print(perubahan.stderr)
        return perubahan.returncode

    identitas = siapkan_identitas_git(root)
    if identitas != 0:
        print("ERROR: Identitas Git Actions gagal dikonfigurasi; commit dibatalkan.")
        return identitas

    commit = jalankan(
        [
            "git", "-C", str(root),
            "commit", "-m",
            f"chore: simpan status Publisher YouTube {content_id}",
        ]
    )
    if commit.returncode != 0:
        print(commit.stdout)
        print(commit.stderr)
        return commit.returncode
    print(commit.stdout)

    push = jalankan(
        ["git", "-C", str(root), "push", "origin", "HEAD:main"]
    )
    if push.returncode != 0:
        print(push.stdout)
        print(push.stderr)
        return push.returncode

    print(push.stdout)
    print("Status Publisher berhasil disimpan ke main.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
