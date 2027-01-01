"""Verifikasi OAuth YouTube baca-saja untuk kanal Publisher.

Hanya memanggil channels.list(mine=True). Tidak mengunggah atau mengubah video.
Nilai rahasia dan pesan exception tidak pernah dicetak.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.youtube import YouTubeNyata


CHANNEL_ID_PATTERN = re.compile(r"^UC[A-Za-z0-9_-]{22}$")


def check(env=None, youtube_cls=YouTubeNyata):
    env = os.environ if env is None else env
    names = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "YT_EXPECTED_CHANNEL_ID")
    missing = [name for name in names if not env.get(name)]
    if missing:
        return False, "Konfigurasi OAuth/ID kanal belum lengkap: " + ", ".join(missing)

    expected = env["YT_EXPECTED_CHANNEL_ID"].strip()
    if not CHANNEL_ID_PATTERN.fullmatch(expected):
        return False, "YT_EXPECTED_CHANNEL_ID bukan format ID kanal YouTube yang valid."

    try:
        client = youtube_cls(
            env["YT_CLIENT_ID"],
            env["YT_CLIENT_SECRET"],
            env["YT_REFRESH_TOKEN"],
            expected,
        )
        # Satu-satunya panggilan API live: channels.list(mine=True), bersifat GET/read-only.
        channel = client._verifikasi_kanal()
        actual = str(channel.get("id") or "").strip()
        if actual != expected:
            return False, "ID kanal OAuth tidak cocok dengan YT_EXPECTED_CHANNEL_ID."
        return True, actual
    except Exception as exc:
        # Jangan mencetak pesan exception karena dapat memuat detail autentikasi.
        return False, "Verifikasi OAuth gagal: " + type(exc).__name__


def main():
    ok, detail = check()
    if ok:
        print("PASS: OAuth YouTube terautentikasi dan ID kanal cocok.")
        print("Channel ID:", detail)
        print("Operasi: channels.list (read-only); tidak ada upload atau perubahan video.")
        return 0
    print("FAIL:", detail)
    return 1


if __name__ == "__main__":
    sys.exit(main())
