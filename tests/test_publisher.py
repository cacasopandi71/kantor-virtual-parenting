
import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import status_tool as st

from pipeline.publisher import (
    PersetujuanTidakSah,
    StatusPublikasiTidakSah,
    UnggahPerluRekonsiliasi,
    VerifikasiYouTubeGagal,
    bangun_deskripsi,
    bangun_judul,
    publikasikan,
    simulasikan,
    sinkron_tayang,
)

from pipeline.youtube import (
    RefYouTubeDuplikat,
    YouTubeNyata,
)

from pipeline.review import (
    PintuTerbuka,
    antar_ke_review,
    rekonsiliasi,
)

from test_review import CFG, PROD, FakeDrive


NOW = datetime.fromisoformat("2026-11-29T07:43:00+07:00")
RUN = st.load(ROOT / "contoh/run.json")
WAKTU = "2026-11-29T07:40:00+07:00"


class FakeYT:
    def __init__(self, putus_setelah_terima=False):
        self.v = {}
        self.putus = putus_setelah_terima
        self.jumlah_unggah = 0
        self.cari_ref_error = None
        self.status_override = "default"
        self.status_error = None
        self.status_calls = []

    def unggah(
        self,
        path,
        judul,
        deskripsi,
        publish_at=None,
        kategori="26",
        untuk_anak=False,
    ):
        self.jumlah_unggah += 1

        i = f"yt{len(self.v) + 1}"

        self.v[i] = {
            "judul": judul,
            "deskripsi": deskripsi,
            "privasi": "private",
            "publish_at": publish_at,
            "unggah": "processed",
        }

        if self.putus:
            self.putus = False
            raise TimeoutError(
                "Koneksi terputus setelah server menerima video"
            )

        return i

    def cari_ref(self, ref):
        if self.cari_ref_error:
            raise self.cari_ref_error

        penanda = f"(ref: {ref})"

        cocok = [
            i
            for i, v in self.v.items()
            if any(
