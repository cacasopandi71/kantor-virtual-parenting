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


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m pipeline.public_activity <stage> <state>")
    ok = kirim_aktivitas(sys.argv[1], sys.argv[2])
    if not ok:
        raise SystemExit(1)
