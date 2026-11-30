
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
    bangun_deskripsi,
    bangun_judul,
    publikasikan,
    simulasikan,
    sinkron_tayang,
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
        return next(
            (
                i
                for i, v in self.v.items()
                if f"(ref: {ref})" in v["deskripsi"]
            ),
            None,
        )

    def status(self, i):
        v = self.v.get(i)

        if not v:
            return None

        return {
            "privasi": v["privasi"],
            "unggah": v["unggah"],
        }


class T(unittest.TestCase):

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

        (self.d / "v.mp4").write_bytes(b"isi video")

        self.drive = FakeDrive()
        self.yt = FakeYT()
        self.disimpan = []

        prod = dict(
            PROD,
            sumber_fakta=[
                {
                    "lembaga": "IDAI",
                    "url": "https://www.idai.or.id/artikel/x",
                }
            ],
        )

        m = {
            "id": "v1",
            "title": "Kenapa balita tantrum?",
            "stage": "arsip",
            "status": "ok",
            "updated_at": "2026-11-29T07:00:00+07:00",
            "production": prod,
        }

        m = antar_ke_review(
            m,
            self.d / "v.mp4",
            self.drive,
            CFG["menunggu"],
            WAKTU,
        )

        self.drive.pindah(
            m["video"]["file_id"],
            "F_OK",
        )

        self.m, _ = rekonsiliasi(
            m,
            self.drive,
            CFG,
            self.d,
            WAKTU,
        )

    def pub(self, m=None, **kw):
        return publikasikan(
            m or self.m,
            self.drive,
            self.yt,
            CFG,
            self.d,
            self.disimpan.append,
            WAKTU,
            **kw,
        )

    # ---------------------------------------------------------
    # PENGUJIAN SIMULASI
    # ---------------------------------------------------------

    def test_simulasi_berhasil_tanpa_mengubah_manifes(self):
        sebelum = deepcopy(self.m)
        jumlah_simpan = len(self.disimpan)

        baru, aksi = simulasikan(
            self.m,
            self.drive,
            CFG,
            self.d,
        )

        self.assertEqual(
            aksi,
            "siap_disimulasikan",
        )

        self.assertEqual(
            baru,
            sebelum,
        )

        self.assertEqual(
            self.m,
            sebelum,
        )

        self.assertEqual(
            len(self.disimpan),
            jumlah_simpan,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

        self.assertEqual(
            self.yt.v,
            {},
        )

    def test_simulasi_menolak_persetujuan_drive_tidak_sah(self):
        self.drive.pindah(
            self.m["video"]["file_id"],
            "F_WAIT",
        )

        sebelum = deepcopy(self.m)

        with self.assertRaises(PersetujuanTidakSah):
            simulasikan(
                self.m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(
            self.m,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    def test_simulasi_menolak_berkas_yang_checksum_berubah(self):
        self.drive.f[
            self.m["video"]["file_id"]
        ]["b"] = b"berkas sudah berubah"

        sebelum = deepcopy(self.m)

        with self.assertRaises(PersetujuanTidakSah):
            simulasikan(
                self.m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(
            self.m,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    def test_simulasi_status_mengunggah_memerlukan_rekonsiliasi(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
                "mulai": WAKTU,
            },
        )

        sebelum = deepcopy(m)

        with self.assertRaises(UnggahPerluRekonsiliasi):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(
            m,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    def test_simulasi_ref_berbeda_ditolak(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "ref-lain",
                "mulai": WAKTU,
            },
        )

        sebelum = deepcopy(m)

        with self.assertRaises(StatusPublikasiTidakSah):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(
            m,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    def test_simulasi_tidak_memproses_manifes_yang_sudah_memiliki_youtube_id(self):
        m = dict(
            self.m,
            youtube_id="yt-sudah-ada",
        )

        sebelum = deepcopy(m)

        baru, aksi = simulasikan(
            m,
            self.drive,
            CFG,
            self.d,
        )

        self.assertEqual(
            aksi,
            "sudah_memiliki_youtube_id",
        )

        self.assertEqual(
            baru,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    def test_simulasi_menolak_pintu_drive_terbuka(self):
        self.drive.tulis = {"F_OK"}

        sebelum = deepcopy(self.m)

        with self.assertRaises(PintuTerbuka):
            simulasikan(
                self.m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(
            self.m,
            sebelum,
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            0,
        )

    # ---------------------------------------------------------
    # PENGUJIAN PUBLISHER YANG SUDAH ADA
    # ---------------------------------------------------------

    def test_jalan_normal_dan_lolos_status_tool(self):
        baru, aksi = self.pub()

        self.assertEqual(
            (aksi, baru["status"], baru["youtube_id"]),
            ("diunggah", "scheduled", "yt1"),
        )

        self.assertEqual(
            self.yt.v["yt1"]["privasi"],
            "private",
        )

        self.assertEqual(
            self.disimpan[0]["publikasi"]["status"],
            "mengunggah",
        )

        st.build([baru], RUN, NOW)

        self.assertEqual(
            self.pub(baru)[1],
            "sudah",
        )

        self.assertEqual(len(self.yt.v), 1)
        self.assertEqual(self.yt.jumlah_unggah, 1)

    def test_deskripsi_dan_judul(self):
        d = bangun_deskripsi(
            self.m,
            "kv-v1",
        )

        for s in (
            "k",
            "IDAI: https://www.idai.or.id/artikel/x",
            "bukan pengganti konsultasi",
            "(ref: kv-v1)",
        ):
            self.assertIn(s, d)

        self.assertLessEqual(
            len(
                bangun_judul(
                    dict(self.m, title="x" * 150)
                )
            ),
            100,
        )

        self.assertNotIn(
            "<",
            bangun_judul(
                dict(self.m, title="a <b> c")
            ),
        )

    def test_manifes_dipalsukan_tidak_diunggah(self):
        palsu = dict(self.m)

        self.drive.pindah(
            self.m["video"]["file_id"],
            "F_WAIT",
        )

        with self.assertRaises(PersetujuanTidakSah):
            self.pub(palsu)

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_berkas_berubah_tidak_diunggah(self):
        self.drive.f[
            self.m["video"]["file_id"]
        ]["b"] = b"diganti"

        with self.assertRaises(PersetujuanTidakSah):
            self.pub()

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_pintu_terbuka(self):
        self.drive.tulis = {"F_OK"}

        with self.assertRaises(PintuTerbuka):
            self.pub()

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_gagal_simpan_berarti_tidak_ada_unggahan(self):
        def rusak(m):
            raise OSError("push gagal")

        with self.assertRaises(OSError):
            publikasikan(
                self.m,
                self.drive,
                self.yt,
                CFG,
                self.d,
                rusak,
                WAKTU,
            )

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_putus_di_tengah_lalu_diadopsi(self):
        self.yt.putus = True

        with self.assertRaises(TimeoutError):
            self.pub()

        terputus = self.disimpan[-1]

        self.assertEqual(
            terputus["publikasi"]["status"],
            "mengunggah",
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            1,
        )

        baru, aksi = self.pub(terputus)

        self.assertEqual(
            (aksi, baru["youtube_id"], len(self.yt.v)),
            ("diadopsi", "yt1", 1),
        )

        self.assertEqual(
            self.yt.jumlah_unggah,
            1,
        )

    def test_putus_sebelum_server_menerima_tidak_diunggah_ulang(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
                "mulai": WAKTU,
            },
        )

        with self.assertRaises(UnggahPerluRekonsiliasi):
            self.pub(m)

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_ref_berbeda_memerlukan_rekonsiliasi(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "ref-lain",
                "mulai": WAKTU,
            },
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            self.pub(m)

        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_publish_at(self):
        baru, _ = self.pub(
            publish_at="2026-12-01T01:00:00Z"
        )

        self.assertEqual(
            self.yt.v["yt1"]["publish_at"],
            "2026-12-01T01:00:00Z",
        )

        self.assertIn(
            "terjadwal",
            baru["note"],
        )

    def test_sinkron(self):
        baru, _ = self.pub()

        self.assertEqual(
            sinkron_tayang(baru, self.yt)[1],
            "belum",
        )

        self.yt.v["yt1"]["privasi"] = "public"

        tayang, aksi = sinkron_tayang(
            baru,
            self.yt,
            WAKTU,
        )

        self.assertEqual(
            (aksi, tayang["status"]),
            ("tayang", "published"),
        )

        st.build(
            [tayang],
            RUN,
            NOW,
        )

        self.yt.v.clear()

        self.assertEqual(
            sinkron_tayang(baru, self.yt)[1],
            "hilang",
        )


if __name__ == "__main__":
    unittest.main()
