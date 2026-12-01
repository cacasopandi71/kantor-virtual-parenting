"""Pengirim status aktivitas publik yang aman dan tidak memuat data pekerjaan privat."""
import json
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def kirim_aktivitas(stage, state, now=None):
    """Kirim status tahap ke endpoint privat. Kegagalan monitoring tidak menggagalkan produksi."""
    endpoint = os.environ.get("PUBLIC_ACTIVITY_INGEST_URL", "").strip()
    secret = os.environ.get("PUBLIC_ACTIVITY_INGEST_SECRET", "")
    if not endpoint or not secret:
        return False
    payload = {
        "stage": stage,
        "state": state,
        "at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + secret,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            return 200 <= response.status < 300
    except (HTTPError, URLError, TimeoutError, OSError):
        # Jangan pernah mencetak token, body respons, judul, atau metadata pekerjaan.
        print(f"PERINGATAN: pembaruan aktivitas {stage} tidak terkirim.")
        return False


def sinkronkan_review(manifests_dir):
    """Terbitkan status tahap CEO/Publisher/Analis dari manifes yang sudah direkonsiliasi."""
    import json
    from pathlib import Path

    manifests = []
    for file in sorted(Path(manifests_dir).glob("*.json")):
        try:
            manifests.append(json.loads(file.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    waiting = any(m.get("stage") == "ceo" and m.get("status") == "waiting" for m in manifests)
    approved = any(m.get("status") in ("approved", "scheduled") for m in manifests)
    publishing = any(m.get("stage") == "publisher" and m.get("status") in ("approved", "scheduled") for m in manifests)
    published = any(m.get("status") == "published" for m in manifests)
    kirim_aktivitas("ceo", "waiting" if waiting else "idle")
    kirim_aktivitas("publisher", "working" if publishing else "idle")
    kirim_aktivitas("analis", "working" if published else "idle")


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] != "sync-review":
        ok = kirim_aktivitas(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "sync-review":
        sinkronkan_review(sys.argv[2])
        ok = True
    else:
        raise SystemExit("usage: python -m pipeline.public_activity <stage> <state> | sync-review <manifests_dir>")
    if not ok:
        raise SystemExit(1)
