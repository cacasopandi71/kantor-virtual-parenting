
"""Router LLM: rantai cadangan, cache hasil, dan diagnostik error."""

import hashlib
import json
import re
import time
from pathlib import Path

from .langfuse_telemetry import record_llm_call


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
    def __init__(self, rantai, cache_dir):
        self.rantai = list(rantai)
        self.cache = Path(cache_dir)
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
            started = time.perf_counter()
            try:
                teks = fungsi_provider(sistem, prompt)

                if not isinstance(teks, str) or not teks.strip():
                    record_llm_call(
                        nama, (time.perf_counter() - started) * 1000,
                        "empty_output"
                    )
                    percobaan.append({
                        "penyedia": nama,
                        "galat": "provider mengembalikan teks kosong"
                    })
                    continue

                if valid is not None and not valid(teks):
                    record_llm_call(
                        nama, (time.perf_counter() - started) * 1000,
                        "qa_rejected"
                    )
                    percobaan.append({
                        "penyedia": nama,
                        "galat": "keluaran tidak lolos pemeriksaan"
                    })
                    continue

            except Exception as exc:
                record_llm_call(
                    nama, (time.perf_counter() - started) * 1000,
                    "provider_error", type(exc).__name__
                )
                detail = _detail_error(exc)

                percobaan.append({
                    "penyedia": nama,
                    "galat": f"{type(exc).__name__}: {detail}"
                })

                continue

            record_llm_call(
                nama, (time.perf_counter() - started) * 1000, "success"
            )

            # Simpan hanya keluaran yang berhasil dan valid.
            file_cache.write_text(
                json.dumps(
                    {
                        "penyedia": nama,
                        "teks": teks
                    },
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )

            return teks, nama

        raise RouterError(percobaan)
