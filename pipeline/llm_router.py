
"""Router LLM: rantai cadangan, cache hasil, dan diagnostik error."""

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path


def _bersihkan_pesan(pesan):
    """Samarkan kredensial yang mungkin muncul dalam pesan error."""
    pesan = str(pesan or "")

    pola = [
        (r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]"),
        (
            r"(?i)(api[_-]?key[\"'\s:=]+)[A-Za-z0-9._\-]+",
            r"\1[REDACTED]"
        ),
        (
            r"(?i)(authorization[\"'\s:=]+)[^,}\s]+",
            r"\1[REDACTED]"
        ),
    ]

    for pattern, replacement in pola:
        pesan = re.sub(pattern, replacement, pesan)

    return pesan[:700]


def _detail_error(exc):
    """Ambil kode HTTP dan pesan provider tanpa membocorkan kredensial."""
    status = (
        getattr(exc, "status_code", None)
        or getattr(exc, "code", None)
    )

    response = getattr(exc, "response", None)

    if response is not None:
        status = (
            status
            or getattr(response, "status_code", None)
        )

        body = getattr(response, "text", None)

        if not body:
            try:
                body = response.json()
            except Exception:
                body = None

        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)

        if body:
            return (
                f"HTTP {status}: {_bersihkan_pesan(body)}"
                if status else _bersihkan_pesan(body)
            )

    # Mendukung urllib.error.HTTPError.
    if hasattr(exc, "read"):
        try:
            body = exc.read(2000).decode(
                "utf-8",
                errors="replace"
            )
            if body:
                return (
                    f"HTTP {status}: {_bersihkan_pesan(body)}"
                    if status else _bersihkan_pesan(body)
                )
        except Exception:
            pass

    pesan = _bersihkan_pesan(
        getattr(exc, "reason", None) or str(exc)
    )

    if status:
        return f"HTTP {status}: {pesan}"

    return pesan or type(exc).__name__



TRANSIENT_HTTP_STATUSES = {408, 425, 429, 500, 502, 503, 504}


def _status_code(exc):
    status = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    response = getattr(exc, "response", None)
    return status or (getattr(response, "status_code", None) if response is not None else None)


def _retry_after_seconds(exc):
    headers = getattr(exc, "headers", None)
    response = getattr(exc, "response", None)
    if headers is None and response is not None:
        headers = getattr(response, "headers", None)
    value = headers.get("Retry-After") if headers is not None and hasattr(headers, "get") else None
    if not value:
        return None
    try:
        return max(0.0, min(float(value), 10.0))
    except (TypeError, ValueError):
        try:
            target = parsedate_to_datetime(value)
            if target.tzinfo is None:
                target = target.replace(tzinfo=timezone.utc)
            return max(0.0, min((target - datetime.now(timezone.utc)).total_seconds(), 10.0))
        except (TypeError, ValueError, OverflowError):
            return None


def _is_transient(exc):
    status = _status_code(exc)
    if status in TRANSIENT_HTTP_STATUSES:
        return True
    reason = getattr(exc, "reason", None)
    return isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError)


class RouterError(Exception):
    def __init__(self, percobaan):
        self.percobaan = percobaan

        if percobaan:
            ringkasan = "; ".join(
                f"{item['penyedia']}: {item['galat']}"
                for item in percobaan
            )
        else:
            ringkasan = "tidak ada provider yang aktif"

        super().__init__("semua penyedia gagal: " + ringkasan)


class Router:
    def __init__(self, rantai, cache_dir, provider_attempts=3, retry_base_seconds=1.0):
        self.rantai = list(rantai)
        self.cache = Path(cache_dir)
        if not isinstance(provider_attempts, int) or not 1 <= provider_attempts <= 4:
            raise ValueError("provider_attempts harus antara 1 dan 4")
        self.provider_attempts = provider_attempts
        self.retry_base_seconds = max(0.0, min(float(retry_base_seconds), 5.0))
        self.cache.mkdir(parents=True, exist_ok=True)

    def tanya(self, prompt, sistem="", valid=None):
        """
        Mengembalikan (teks, nama_penyedia).

        Jika provider gagal, router mencoba provider berikutnya.
        Keluaran yang tidak lolos validasi tidak disimpan ke cache.
        """

        kunci = hashlib.sha256(
            json.dumps(
                [sistem, prompt],
                ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()

        file_cache = self.cache / f"{kunci}.json"

        # Periksa cache.
        if file_cache.exists():
            try:
                data = json.loads(
                    file_cache.read_text(encoding="utf-8")
                )

                teks_cache = data["teks"]
                penyedia_cache = data["penyedia"]

                if valid is None or valid(teks_cache):
                    return teks_cache, penyedia_cache + " (cache)"

            except (OSError, ValueError, KeyError, TypeError):
                # Cache rusak atau tidak sesuai format: lanjut ke provider.
                pass

        percobaan = []

        for nama, fungsi_provider in self.rantai:
            teks = None
            for attempt in range(self.provider_attempts):
                try:
                    teks = fungsi_provider(sistem, prompt)
                    if not isinstance(teks, str) or not teks.strip():
                        percobaan.append({"penyedia": nama, "galat": "provider mengembalikan teks kosong"})
                        teks = None
                        break
                    if valid is not None and not valid(teks):
                        percobaan.append({"penyedia": nama, "galat": "keluaran tidak lolos pemeriksaan"})
                        teks = None
                        break
                    break
                except Exception as exc:
                    if _is_transient(exc) and attempt + 1 < self.provider_attempts:
                        delay = _retry_after_seconds(exc)
                        if delay is None:
                            delay = min(self.retry_base_seconds * (2 ** attempt), 10.0)
                        time.sleep(delay)
                        continue
                    percobaan.append({
                        "penyedia": nama,
                        "galat": f"{type(exc).__name__}: {_detail_error(exc)}"
                    })
                    teks = None
                    break

            if teks is None:
                continue

            file_cache.write_text(
                json.dumps({"penyedia": nama, "teks": teks}, ensure_ascii=False),
                encoding="utf-8"
            )
            return teks, nama

        raise RouterError(percobaan)
