"""Pemroses antrean Publisher YouTube PRIVATE secara bertahap.

Hanya memilih manifes approved tahap publisher yang belum mulai diunggah,
atau sudah memiliki youtube_id dan sedang menunggu pemrosesan. Status
mengunggah tanpa youtube_id selalu dikecualikan untuk rekonsiliasi manual.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

BATAS_MAKSIMAL_PER_RUN = 5


def pilih_kandidat(direktori, limit=BATAS_MAKSIMAL_PER_RUN):
    """Pilih kandidat aman dan kembalikan (id, alasan) untuk audit ringkas."""
    if not isinstance(limit, int) or not 1 <= limit <= BATAS_MAKSIMAL_PER_RUN:
        raise ValueError(f"limit harus 1 sampai {BATAS_MAKSIMAL_PER_RUN}")

    kandidat = []
    dilewati = []
    for path in sorted(Path(direktori).glob("*.json")):
        try:
            m = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            dilewati.append((path.stem, "manifes_tidak_dapat_dibaca"))
            continue

        if not isinstance(m, dict) or m.get("id") != path.stem:
            dilewati.append((path.stem, "identitas_manifes_tidak_cocok"))
            continue
        if m.get("stage") != "publisher" or m.get("status") != "approved":
            continue

        pub = m.get("publikasi") or {}
        if not isinstance(pub, dict):
            dilewati.append((path.stem, "catatan_publikasi_tidak_valid"))
            continue
        status = pub.get("status")
        yid = m.get("youtube_id")
        ref = f"kv-{path.stem}"

        if yid is None and status in (None, ""):
            kandidat.append((path.stem, "unggah_baru"))
        elif (
            isinstance(yid, str) and yid.strip()
            and status == "menunggu_pemrosesan"
            and pub.get("ref") == ref
        ):
            kandidat.append((path.stem, "lanjutkan_pemrosesan"))
        elif yid is None and status == "mengunggah":
            dilewati.append((path.stem, "perlu_rekonsiliasi_tidak_unggah_ulang"))
        elif yid is not None and status == "selesai":
            dilewati.append((path.stem, "sudah_selesai"))
        else:
            dilewati.append((path.stem, "status_publikasi_tidak_memenuhi_syarat"))

    return kandidat[:limit], kandidat[limit:], dilewati


def main(argv=None):
    ap = argparse.ArgumentParser(description="Antrean unggah YouTube PRIVATE")
    ap.add_argument("--manifests", required=True)
    ap.add_argument("--config", default="config/drive.json")
    ap.add_argument("--limit", type=int, default=BATAS_MAKSIMAL_PER_RUN)
    args = ap.parse_args(argv)

    try:
        kandidat, sisa, dilewati = pilih_kandidat(args.manifests, args.limit)
    except ValueError as exc:
        print(f"Konfigurasi antrean ditolak: {exc}", file=sys.stderr)
        return 2

    print("=== RINGKASAN ANTREAN YOUTUBE PRIVATE ===")
    print(f"Kandidat diproses: {len(kandidat)} (maksimum {args.limit})")
    print(f"Kandidat tersisa untuk siklus berikutnya: {len(sisa)}")
    print(f"Manifes dilewati/ditahan: {len(dilewati)}")
    for content_id, reason in dilewati:
        print(f"{content_id}: DILEWATI - {reason}")

    if not kandidat:
        print("Tidak ada video yang memenuhi syarat unggah/lanjut proses.")
        return 0

    gagal = []
    for content_id, reason in kandidat:
        print(f"\n--- {content_id}: {reason} ---")
        env = os.environ.copy()
        env["CONTENT_ID"] = content_id
        command = [
            sys.executable, "-m", "pipeline.publisher", "unggah",
            "--manifests", args.manifests,
            "--config", args.config,
            "--id", content_id,
            "--setelah-simpan", "python scripts/commit_publisher_state.py",
        ]
        result = subprocess.run(command, env=env, check=False)
        if result.returncode == 0:
            print(f"{content_id}: proses Publisher selesai.")
        else:
            print(
                f"{content_id}: Publisher berhenti dengan kode {result.returncode}; "
                "kandidat lain akan tetap diperiksa. Periksa manifes sebelum retry.",
                file=sys.stderr,
            )
            gagal.append(content_id)

    print("\n=== HASIL ANTREAN ===")
    print(f"Berhasil/tidak perlu tindakan: {len(kandidat) - len(gagal)}")
    print(f"Gagal/perlu pemeriksaan: {len(gagal)}")
    if gagal:
        print("ID perlu pemeriksaan: " + ", ".join(gagal), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
