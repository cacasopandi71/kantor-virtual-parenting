"""Pemeriksaan integrasi baca-saja untuk Google Drive, YouTube, dan Pixabay.

Tidak mengunggah, menghapus, memindahkan, mengubah privasi, atau mengedit data.
Nilai kredensial tidak pernah dicetak ke log.
"""
import json
import os
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.drive import DriveAppsScript
from pipeline.youtube import YouTubeNyata
from pipeline.sutradara import API as PIXABAY_API, _ambil_json


def check_drive(env=None, config_path="config/drive.json", adapter_cls=DriveAppsScript):
    env = os.environ if env is None else env
    if not env.get("DRIVE_BRIDGE_URL") or not env.get("DRIVE_BRIDGE_SECRET"):
        return "SKIP", "secret/variable Drive Bridge belum lengkap"
    try:
        cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        drive = adapter_cls(
            url=env["DRIVE_BRIDGE_URL"],
            secret=env["DRIVE_BRIDGE_SECRET"],
        )
        health = drive.health()
        if not isinstance(health, dict):
            raise RuntimeError("health response invalid")
        checked = 0
        for key in ("menunggu", "disetujui", "ditolak"):
            folder_id = cfg.get(key)
            if not isinstance(folder_id, str) or not folder_id.strip():
                raise RuntimeError("folder config invalid")
            result = drive.folder_info(folder_id)
            if not isinstance(result, dict):
                raise RuntimeError("folder metadata invalid")
            checked += 1
        owner = cfg.get("pemilik")
        if not isinstance(owner, str) or not owner.strip():
            raise RuntimeError("owner config invalid")
        return "OK", f"health + {checked} metadata folder + email pemilik terkonfigurasi"
    except Exception as exc:
        return "FAIL", type(exc).__name__


def _youtube_ids(manifests_dir, limit=10):
    ids = []
    seen = set()
    for path in sorted(Path(manifests_dir).glob("*.json")):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        video_id = manifest.get("youtube_id") if isinstance(manifest, dict) else None
        if isinstance(video_id, str) and video_id.strip() and video_id not in seen:
            seen.add(video_id)
            ids.append(video_id)
            if len(ids) >= limit:
                break
    return ids


def check_youtube(env=None, manifests_dir="state/manifests", youtube_cls=YouTubeNyata):
    env = os.environ if env is None else env
    keys = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    if not all(env.get(key) for key in keys):
        return "SKIP", "kredensial YouTube belum lengkap"
    try:
        yt = youtube_cls(*(env[key] for key in keys))
        # channels.list is a read-only API call that validates owner-channel access.
        response = (
            yt.s.channels()
            .list(part="id", mine=True, maxResults=1)
            .execute(num_retries=1)
        )
        if not (response.get("items") or []):
            raise RuntimeError("owner channel not found")
        ids = _youtube_ids(manifests_dir)
        checked = 0
        not_visible_on_owner_channel = 0
        for video_id in ids:
            status = yt.status(video_id)
            if status is None:
                # A video can belong to a different YouTube channel. A missing
                # status here is not proof that the video was deleted.
                not_visible_on_owner_channel += 1
            elif not isinstance(status, dict):
                raise RuntimeError("video status response invalid")
            else:
                checked += 1
        return "OK", (
            f"kanal pemilik terautentikasi; {checked} status video dapat dibaca; "
            f"{not_visible_on_owner_channel} ID tidak terlihat pada kanal ini "
            "(dapat berasal dari kanal lain; perlu verifikasi kanal, bukan asumsi video terhapus)"
        )
    except Exception as exc:
        return "FAIL", type(exc).__name__


def check_pixabay(env=None, fetch_json=_ambil_json):
    env = os.environ if env is None else env
    api_key = env.get("PIXABAY_API_KEY")
    if not api_key:
        return "SKIP", "secret Pixabay belum tersedia"
    try:
        query = urllib.parse.urlencode({
            "key": api_key,
            "q": "parenting family",
            "lang": "en",
            "safesearch": "true",
            "order": "popular",
            "per_page": 3,
        })
        payload = fetch_json(
            f"{PIXABAY_API}?{query}",
            {"User-Agent": "kantor-virtual-parenting-readonly-diagnostics/1"},
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("hits"), list):
            raise RuntimeError("Pixabay response invalid")
        total = payload.get("totalHits", len(payload["hits"]))
        return "OK", f"API merespons; {len(payload['hits'])} hasil sampel (total {total})"
    except Exception as exc:
        return "FAIL", type(exc).__name__


def main():
    results = [
        ("Google Drive", check_drive()),
        ("YouTube", check_youtube()),
        ("Pixabay", check_pixabay()),
    ]
    print("DIAGNOSTIK INTEGRASI BACA-SAJA — KANTOR VIRTUAL PARENTING")
    print("Tidak ada operasi upload, delete, publish, atau perubahan metadata.")
    for name, (state, detail) in results:
        print(f"{name}: {state} — {detail}")
    failed = [name for name, (state, _) in results if state == "FAIL"]
    skipped = [name for name, (state, _) in results if state == "SKIP"]
    if failed:
        print("HASIL: GAGAL — periksa koneksi layanan yang terkonfigurasi.")
        return 1
    if skipped:
        print("HASIL: SEBAGIAN — layanan yang belum memiliki secret dilewati.")
    else:
        print("HASIL: SEMUA PEMERIKSAAN BACA-SAJA BERHASIL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
