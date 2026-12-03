"""Commit dan push perubahan manifes Publisher ke branch main."""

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


def main():
    root = Path(__file__).resolve().parent.parent

    # Pastikan skrip dijalankan dari repositori yang benar.
    if not (root / ".git").exists():
        print("ERROR: Direktori Git tidak ditemukan.")
        return 1

    # Publisher hanya boleh menyimpan perubahan ke main.
    cabang = jalankan(
        ["git", "-C", str(root), "branch", "--show-current"]
    )

    if cabang.returncode != 0:
        print(cabang.stderr)
        return cabang.returncode

    if cabang.stdout.strip() != "main":
        print("ERROR: Publisher hanya boleh berjalan di branch main.")
        return 1

    # Hanya stage manifes Publisher.
    tambah = jalankan(
        ["git", "-C", str(root), "add", "--", "state/manifests"]
    )

    if tambah.returncode != 0:
        print(tambah.stderr)
        return tambah.returncode

    # Periksa apakah ada perubahan yang perlu disimpan.
    perubahan = jalankan(
        ["git", "-C", str(root), "diff", "--cached", "--quiet"]
    )

    if perubahan.returncode == 0:
        print("Tidak ada perubahan manifes untuk di-commit.")
        return 0

    if perubahan.returncode != 1:
        print(perubahan.stderr)
        return perubahan.returncode

    # Konfigurasi identitas harus berhasil sebelum commit; fail-closed.
    identitas = siapkan_identitas_git(root)
    if identitas != 0:
        print("ERROR: Identitas Git Actions gagal dikonfigurasi; commit dibatalkan.")
        return identitas

    # Commit perubahan manifes.
    commit = jalankan(
        [
            "git", "-C", str(root),
            "commit", "-m",
            "chore: simpan status Publisher YouTube",
        ]
    )

    if commit.returncode != 0:
        print(commit.stdout)
        print(commit.stderr)
        return commit.returncode

    print(commit.stdout)

    # Push ke branch main.
    push = jalankan(
        [
            "git", "-C", str(root),
            "push", "origin", "HEAD:main",
        ]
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
