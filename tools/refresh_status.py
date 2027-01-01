"""Bangun ulang status dashboard dari manifes setelah review/publisher.

Status dashboard adalah proyeksi baca-saja; sumber keputusan tetap Google Drive.
Jadwal berikutnya menunjukkan siklus rekonsiliasi Publisher (15 menit).
"""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.status_tool import build, load, write_atomic

WIB = timezone(timedelta(hours=7))
INTERVAL_REKONSILIASI = timedelta(minutes=15)


def refresh(manifests_dir, config_path, output_path, now=None):
    now = now or datetime.now(WIB)
    if now.tzinfo is None:
        raise ValueError("now harus memiliki zona waktu")

    config = load(config_path)
    folder_id = str(config.get("menunggu", "")).strip()
    # GitHub cron berjalan pada menit 00, 15, 30, dan 45.
    next_tick = (int(now.timestamp() // 900) + 1) * 900
    next_run = datetime.fromtimestamp(next_tick, tz=now.tzinfo)
    run = {
        "next_run_at": next_run.isoformat(timespec="seconds"),
        "services": {},
        "agents": {
            "publisher": {
                "state": "idle",
                "note": "Status diperbarui setelah rekonsiliasi Publisher"
            }
        }
    }
    if folder_id and not folder_id.startswith("GANTI"):
        run["review_folder"] = (
            "https://drive.google.com/drive/folders/" + folder_id
        )

    folder = Path(manifests_dir)
    if not folder.is_dir():
        raise FileNotFoundError(f"Folder manifes tidak ditemukan: {folder}")

    manifests = [load(p) for p in sorted(folder.glob("*.json"))]
    snapshot = build(manifests, run, now)
    write_atomic(output_path, snapshot)
    return snapshot


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", default="state/manifests")
    parser.add_argument("--config", default="config/drive.json")
    parser.add_argument("--out", default="private/status.json")
    args = parser.parse_args(argv)

    snapshot = refresh(args.manifests, args.config, args.out)
    print(
        "OK: status dashboard diperbarui "
        f"({len(snapshot['videos'])} video; "
        f"{snapshot['summary']['waiting_total']} menunggu review)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
