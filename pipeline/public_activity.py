"""Pengirim status aktivitas publik yang aman dan tidak memuat data pekerjaan privat."""
import json
import os
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def kirim_aktivitas(stage, state, now=None, attempts=3):
    """Kirim status tahap dengan retry terbatas; kegagalan monitoring tidak menggagalkan produksi."""
    endpoint = os.environ.get("PUBLIC_ACTIVITY_INGEST_URL", "").strip()
    secret = os.environ.get("PUBLIC_ACTIVITY_INGEST_SECRET", "")
    missing = []
    if not endpoint:
        missing.append("PUBLIC_ACTIVITY_INGEST_URL")
    if not secret:
        missing.append("PUBLIC_ACTIVITY_INGEST_SECRET")
    if missing:
        print(
            "PERINGATAN: telemetri aktivitas tidak dikonfigurasi; "
            "variabel belum tersedia: " + ", ".join(missing) + "."
        )
        return False
    if not isinstance(attempts, int) or attempts < 1 or attempts > 5:
        raise ValueError("attempts harus antara 1 dan 5")
    payload = {
        "stage": stage,
        "state": state,
        "at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    }
    body = json.dumps(payload).encode("utf-8")
    last_error = None
    for attempt in range(attempts):
        request = Request(
            endpoint,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + secret,
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=8) as response:
                if 200 <= response.status < 300:
                    return True
                last_error = f"HTTP {response.status}"
                retryable = response.status == 429 or response.status >= 500
        except HTTPError as exc:
            last_error = f"HTTP {exc.code}"
            retryable = exc.code == 429 or exc.code >= 500
        except (URLError, TimeoutError, OSError) as exc:
            last_error = type(exc).__name__
            retryable = True
        if not retryable:
            break
        if attempt + 1 < attempts:
            time.sleep(0.25 * (2 ** attempt))
    # Hanya nama tahap dan kelas error; jangan cetak token, body, atau metadata pekerjaan.
    print(f"PERINGATAN: pembaruan aktivitas {stage} gagal setelah {attempt + 1} percobaan ({last_error}).")
    return False


def sinkronkan_review(manifests_dir):
    """Terbitkan status tahap CEO/Publisher/Analis dari manifes yang sudah direkonsiliasi."""
    from pathlib import Path

    manifests = []
    for file in sorted(Path(manifests_dir).glob("*.json")):
        try:
            manifests.append(json.loads(file.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    waiting = any(m.get("stage") == "ceo" and m.get("status") == "waiting" for m in manifests)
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
