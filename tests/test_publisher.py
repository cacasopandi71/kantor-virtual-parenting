
import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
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
    antar_ke_review,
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
            "privasi": "public",
            "publish_at": publish_at,
            "unggah": "processed",
            "pemrosesan": "succeeded",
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
                baris.strip() == penanda
                for baris in v["deskripsi"].splitlines()
            )
        ]

        if len(cocok) > 1:
            raise RefYouTubeDuplikat(ref, cocok)

        return cocok[0] if cocok else None

    def status(self, i):
        self.status_calls.append(i)

        if self.status_error:
            raise self.status_error

        if self.status_override != "default":
            return self.status_override

        v = self.v.get(i)

        if not v:
            return None

        return {
            "privasi": v["privasi"],
            "unggah": v["unggah"],
            "pemrosesan": v.get("pemrosesan", "succeeded"),
        }


class FakeRequest:
    def __init__(self, hasil):
        self.hasil = hasil

    def execute(self, num_retries=None):
        if isinstance(self.hasil, Exception):
            raise self.hasil

        return self.hasil


class FakeResource:
    def __init__(self, pembuat):
        self.pembuat = pembuat

    def list(self, **kwargs):
        return self.pembuat(**kwargs)


class FakeYouTubeService:
    """Fake service untuk menguji pagination cari_ref()."""

    def __init__(self, halaman):
        self.halaman = halaman

    def channels(self):
        return FakeResource(
            lambda **kwargs: FakeRequest({
                "items": [
                    {
                        "id": "UC_TARGET_TEST",
                        "contentDetails": {
                            "relatedPlaylists": {
                                "uploads": "playlist-upload",
                            }
                        }
                    }
                ]
            })
        )

    def playlistItems(self):
        def buat_hasil(**kwargs):
            token = kwargs.get("pageToken")
            hasil = self.halaman.get(token)

            if hasil is None:
                raise AssertionError(
                    f"Halaman tidak dikenal: {token}"
                )

            return FakeRequest(hasil)

        return FakeResource(buat_hasil)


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

        self.drive.pindah(
            m["manifest_drive"]["file_id"],
            "F_OK",
        )
        # Fixture meniru hasil endpoint dashboard CEO: pasangan file sudah
        # dipindahkan dan manifest lokal sudah ditandatangani secara HMAC.
        self.m = dict(
            m,
            stage="publisher",
            status="approved",
            updated_at=WAKTU,
        )
        secret = "unit-test-approval-secret-at-least-32-bytes"
        os.environ["CEO_APPROVAL_SIGNING_SECRET"] = secret
        event = {
            "content_id": self.m["id"],
            "decision": "approved",
            "decided_at": WAKTU,
            "decided_by": "caca.sopandi@gmail.com",
            "file_id": self.m["video"]["file_id"],
            "manifest_file_id": self.m["manifest_drive"]["file_id"],
            "method": "dashboard",
            "sha256": self.m["video"]["sha256"],
        }
        payload = json.dumps(
            event,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        signature = hmac.new(
            secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()
        self.m["approval"] = {**event, "signature": signature}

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

    def manifes_selesai(self, youtube_id="yt-lama"):
        return dict(
            self.m,
            youtube_id=youtube_id,
            status="scheduled",
            publikasi={
                "status": "selesai",
                "ref": "kv-v1",
            },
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

        self.assertEqual(aksi, "siap_disimulasikan")
        self.assertEqual(baru, sebelum)
        self.assertEqual(self.m, sebelum)
        self.assertEqual(len(self.disimpan), jumlah_simpan)
        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.yt.v, {})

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

        self.assertEqual(self.m, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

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

        self.assertEqual(self.m, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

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

        self.assertEqual(m, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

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

        self.assertEqual(m, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_video_selesai_dan_konsisten_dilewati(self):
        m = self.manifes_selesai()
        sebelum = deepcopy(m)

        baru, aksi = simulasikan(
            m,
            self.drive,
            CFG,
            self.d,
        )

        self.assertEqual(aksi, "sudah_memiliki_youtube_id")
        self.assertEqual(baru, sebelum)
        self.assertEqual(m, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_menolak_youtube_id_tanpa_catatan_publikasi(self):
        m = dict(
            self.m,
            youtube_id="yt-lama",
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_menolak_status_publikasi_bukan_selesai(self):
        m = dict(
            self.manifes_selesai(),
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
            },
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_menolak_ref_publikasi_yang_tidak_cocok(self):
        m = dict(
            self.manifes_selesai(),
            publikasi={
                "status": "selesai",
                "ref": "ref-lain",
            },
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_menolak_youtube_id_hanya_spasi(self):
        m = dict(
            self.manifes_selesai(),
            youtube_id="   ",
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            simulasikan(
                m,
                self.drive,
                CFG,
                self.d,
            )

        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_simulasi_tidak_menganggap_kapabilitas_pemilik_bridge_sebagai_hak_publisher(self):
        self.drive.tulis = {"F_OK"}

        sebelum = deepcopy(self.m)
        baru, aksi = simulasikan(
            self.m,
            self.drive,
            CFG,
            self.d,
        )

        self.assertEqual(aksi, "siap_disimulasikan")
        self.assertEqual(baru, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)

    # ---------------------------------------------------------
    # PENGUJIAN PUBLISHER
    # ---------------------------------------------------------

    def test_jalan_normal_dan_lolos_status_tool(self):
        baru, aksi = self.pub()

        self.assertEqual(
            (aksi, baru["status"], baru["youtube_id"]),
            ("diunggah", "scheduled", "yt1"),
        )

        self.assertEqual(
            self.yt.v["yt1"]["privasi"],
            "public",
        )
        self.assertEqual(self.yt.status_calls, ["yt1"])

        self.assertEqual(
            self.disimpan[0]["publikasi"]["status"],
            "mengunggah",
        )

        self.assertEqual(
            self.disimpan[-1]["publikasi"]["status"],
            "selesai",
        )

        st.build([baru], RUN, NOW)

        self.assertEqual(
            self.pub(baru)[1],
            "sudah",
        )

        self.assertEqual(len(self.yt.v), 1)
        self.assertEqual(self.yt.jumlah_unggah, 1)

    def test_pemrosesan_lama_disimpan_dan_dapat_dilanjutkan_tanpa_upload_ulang(self):
        processing = {
            "privasi": "public",
            "unggah": "uploaded",
            "pemrosesan": "processing",
        }
        succeeded = {
            "privasi": "public",
            "unggah": "processed",
            "pemrosesan": "succeeded",
        }

        with patch("pipeline.publisher.time.sleep"):
            with patch.object(self.yt, "status", return_value=processing):
                pending, aksi = self.pub()

        self.assertEqual(aksi, "menunggu_pemrosesan")
        self.assertEqual(pending["status"], "approved")
        self.assertEqual(pending["youtube_id"], "yt1")
        self.assertEqual(pending["publikasi"]["status"], "menunggu_pemrosesan")
        self.assertEqual(self.yt.jumlah_unggah, 1)

        with patch("pipeline.publisher.time.sleep"):
            with patch.object(self.yt, "status", side_effect=[processing, succeeded]):
                selesai, aksi = self.pub(pending)

        self.assertEqual(aksi, "dilanjutkan")
        self.assertEqual(selesai["publikasi"]["status"], "selesai")
        self.assertEqual(selesai["youtube_id"], "yt1")
        self.assertEqual(self.yt.jumlah_unggah, 1)

    def test_unggahan_tidak_diselesaikan_jika_privasi_unlisted(self):
        self.yt.status_override = {
            "privasi": "unlisted",
            "unggah": "processed",
        }

        with self.assertRaises(VerifikasiYouTubeGagal):
            self.pub()

        self.assertEqual(self.yt.jumlah_unggah, 1)
        self.assertEqual(
            self.disimpan[-1]["publikasi"]["status"],
            "menunggu_pemrosesan",
        )
        self.assertEqual(self.disimpan[-1]["youtube_id"], "yt1")

    def test_unggahan_ditolak_jika_status_pemrosesan_gagal(self):
        status_gagal = (
            "failed",
            "rejected",
            "deleted",
            "processing",
            "unknown",
        )

        for status in status_gagal:
            with self.subTest(status=status):
                self.yt = FakeYT()
                self.disimpan = []

                self.yt.status_override = {
                    "privasi": "public",
                    "unggah": status,
                    "pemrosesan": "succeeded",
                }

                with self.assertRaises(VerifikasiYouTubeGagal):
                    self.pub()

                self.assertEqual(
                    self.yt.jumlah_unggah,
                    1,
                )

                self.assertEqual(
                    self.disimpan[-1]["publikasi"]["status"],
                    "menunggu_pemrosesan",
                )

                self.assertEqual(
                    self.disimpan[-1]["youtube_id"],
                    "yt1",
                )

    def test_unggahan_tidak_diselesaikan_jika_status_youtube_tidak_ditemukan(self):
        self.yt.status_override = None

        with self.assertRaises(VerifikasiYouTubeGagal):
            self.pub()

        self.assertEqual(self.yt.jumlah_unggah, 1)
        self.assertEqual(
            self.disimpan[-1]["publikasi"]["status"],
            "menunggu_pemrosesan",
        )
        self.assertEqual(self.disimpan[-1]["youtube_id"], "yt1")

    def test_gagal_api_status_youtube_tidak_menyelesaikan_manifes(self):
        self.yt.status_error = RuntimeError("API status gagal")

        with self.assertRaises(VerifikasiYouTubeGagal):
            self.pub()

        self.assertEqual(self.yt.jumlah_unggah, 1)
        self.assertEqual(
            self.disimpan[-1]["publikasi"]["status"],
            "menunggu_pemrosesan",
        )
        self.assertEqual(self.disimpan[-1]["youtube_id"], "yt1")
        self.assertIn("perlu dilanjutkan", self.disimpan[-1]["note"])

    def test_adopsi_video_wajib_lolos_verifikasi_public(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
                "mulai": WAKTU,
            },
        )

        self.yt.v["yt-sebelumnya"] = {
            "judul": "Video lama",
            "deskripsi": "Isi video\n(ref: kv-v1)",
            "privasi": "unlisted",
            "publish_at": None,
            "unggah": "processed",
        }

        with self.assertRaises(VerifikasiYouTubeGagal):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.disimpan[-1]["youtube_id"], "yt-sebelumnya")
        self.assertEqual(self.disimpan[-1]["publikasi"]["status"], "menunggu_pemrosesan")

    def test_adopsi_video_tidak_ditemukan_statusnya_gagal_tertutup(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
                "mulai": WAKTU,
            },
        )

        self.yt.v["yt-sebelumnya"] = {
            "judul": "Video lama",
            "deskripsi": "Isi video\n(ref: kv-v1)",
            "privasi": "public",
            "publish_at": None,
            "unggah": "processed",
        }

        self.yt.status_override = None

        with self.assertRaises(VerifikasiYouTubeGagal):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.disimpan[-1]["youtube_id"], "yt-sebelumnya")
        self.assertEqual(self.disimpan[-1]["publikasi"]["status"], "menunggu_pemrosesan")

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
        """Checksum hasil unduhan yang berubah harus ditolak."""

        self.drive.f[
            self.m["video"]["file_id"]
        ]["b"] = b"diganti"

        with self.assertRaisesRegex(
            PersetujuanTidakSah,
            "sha256",
        ):
            self.pub()

        # Tidak boleh ada video yang dikirim ke YouTube.
        self.assertEqual(self.yt.v, {})
        self.assertEqual(self.yt.jumlah_unggah, 0)

        # Niat unggah tidak boleh disimpan.
        self.assertEqual(self.disimpan, [])

        # Berkas sementara harus dibersihkan.
        self.assertFalse(
            (self.d / "v1.unggah.mp4").exists()
        )

    def test_kapabilitas_pemilik_bridge_tidak_memblokir_publisher(self):
        self.drive.tulis = {"F_OK"}

        baru, aksi = self.pub()

        self.assertEqual(aksi, "diunggah")
        self.assertEqual(baru["youtube_id"], "yt1")
        self.assertEqual(self.yt.jumlah_unggah, 1)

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

        self.assertEqual(self.yt.jumlah_unggah, 1)

        baru, aksi = self.pub(terputus)

        self.assertEqual(
            (aksi, baru["youtube_id"], len(self.yt.v)),
            ("diadopsi", "yt1", 1),
        )

        self.assertEqual(
            baru["publikasi"]["status"],
            "selesai",
        )

        self.assertEqual(self.yt.jumlah_unggah, 1)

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

    def test_api_pencarian_gagal_tidak_dianggap_video_tidak_ada(self):
        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
                "mulai": WAKTU,
            },
        )

        self.yt.cari_ref_error = RuntimeError(
            "YouTube API sementara tidak tersedia"
        )

        with self.assertRaises(RuntimeError):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.yt.v, {})

    def test_ref_ganda_menghentikan_proses(self):
        ref = "kv-v1"

        for i in ("yt-duplikat-1", "yt-duplikat-2"):
            self.yt.v[i] = {
                "judul": "Video duplikat",
                "deskripsi": f"Isi video\n(ref: {ref})",
                "privasi": "public",
                "publish_at": None,
                "unggah": "processed",
            }

        m = dict(
            self.m,
            publikasi={
                "status": "mengunggah",
                "ref": ref,
                "mulai": WAKTU,
            },
        )

        with self.assertRaises(RefYouTubeDuplikat):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(len(self.yt.v), 2)

    
    def test_youtube_id_valid_dilewati_tanpa_unggah_ulang(self):
        m = self.manifes_selesai()
        sebelum = deepcopy(m)

        baru, aksi = self.pub(m)

        self.assertEqual(aksi, "sudah")
        self.assertEqual(baru, sebelum)
        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.disimpan, [])

    def test_youtube_id_tanpa_status_selesai_ditolak(self):
        m = dict(
            self.manifes_selesai(),
            publikasi={
                "status": "mengunggah",
                "ref": "kv-v1",
            },
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.disimpan, [])

    def test_youtube_id_kosong_ditolak(self):
        m = dict(
            self.manifes_selesai(),
            youtube_id="",
        )

        with self.assertRaisesRegex(
            StatusPublikasiTidakSah,
            "youtube_id kosong atau tidak valid",
        ):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.disimpan, [])


    def test_youtube_id_dengan_ref_salah_ditolak(self):
        m = dict(
            self.manifes_selesai(),
            publikasi={
                "status": "selesai",
                "ref": "ref-lain",
            },
        )

        with self.assertRaises(StatusPublikasiTidakSah):
            self.pub(m)

        self.assertEqual(self.yt.jumlah_unggah, 0)

    def test_publish_at_ditolak_sebelum_simpan_dan_unggah(self):
        with self.assertRaisesRegex(ValueError, "dinonaktifkan"):
            self.pub(publish_at="2026-12-01T01:00:00Z")

        self.assertEqual(self.disimpan, [])
        self.assertEqual(self.yt.jumlah_unggah, 0)
        self.assertEqual(self.yt.v, {})

    def test_sinkron(self):
        baru, _ = self.pub()

        self.assertEqual(
            sinkron_tayang(baru, self.yt)[1],
            "tayang",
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

    def test_sinkron_menolak_privasi_unlisted(self):
        baru, _ = self.pub()
        self.yt.v["yt1"]["privasi"] = "unlisted"

        hasil, aksi = sinkron_tayang(
            baru,
            self.yt,
            WAKTU,
        )

        self.assertEqual(aksi, "status_youtube_tidak_sah")
        self.assertEqual(hasil["status"], "error")
        self.assertIn("PUBLIC", hasil["note"])

    def test_sinkron_tidak_menetapkan_published_jika_upload_belum_processed(self):
        baru, _ = self.pub()
        self.yt.v["yt1"]["unggah"] = "uploaded"

        hasil, aksi = sinkron_tayang(
            baru,
            self.yt,
            WAKTU,
        )

        self.assertEqual(aksi, "status_youtube_tidak_sah")
        self.assertEqual(hasil["status"], "error")
        self.assertIn("uploadStatus processed", hasil["note"])

    def test_sinkron_tidak_menetapkan_published_jika_upload_status_kosong(self):
        baru, _ = self.pub()
        self.yt.v["yt1"]["unggah"] = None

        hasil, aksi = sinkron_tayang(
            baru,
            self.yt,
            WAKTU,
        )

        self.assertEqual(aksi, "status_youtube_tidak_sah")
        self.assertEqual(hasil["status"], "error")
        self.assertNotEqual(hasil["status"], "published")

    # ---------------------------------------------------------
    # PENGUJIAN KLIEN YOUTUBE NYATA DENGAN FAKE SERVICE
    # ---------------------------------------------------------

    def test_klien_youtube_nyata_menolak_publish_at(self):
        yt = YouTubeNyata.__new__(YouTubeNyata)

        with self.assertRaisesRegex(ValueError, "dinonaktifkan"):
            yt.unggah(
                "video.mp4",
                "Judul",
                "Deskripsi",
                publish_at="2026-12-01T01:00:00Z",
            )

    def test_cari_ref_menemukan_video_di_halaman_kedua(self):
        halaman = {
            None: {
                "items": [],
                "nextPageToken": "halaman-2",
            },
            "halaman-2": {
                "items": [
                    {
                        "snippet": {
                            "description": "Deskripsi\n(ref: kv-v1)",
                            "resourceId": {
                                "videoId": "yt-halaman-2",
                            },
                        }
                    }
                ],
            },
        }

        yt = YouTubeNyata.__new__(YouTubeNyata)
        yt.expected_channel_id = "UC_TARGET_TEST"
        yt._channel_info = None
        yt.s = FakeYouTubeService(halaman)

        self.assertEqual(
            yt.cari_ref("kv-v1"),
            "yt-halaman-2",
        )

    def test_cari_ref_mendeteksi_duplikasi_lintas_halaman(self):
        halaman = {
            None: {
                "items": [
                    {
                        "snippet": {
                            "description": "(ref: kv-v1)",
                            "resourceId": {
                                "videoId": "yt-1",
                            },
                        }
                    }
                ],
                "nextPageToken": "halaman-2",
            },
            "halaman-2": {
                "items": [
                    {
                        "snippet": {
                            "description": "(ref: kv-v1)",
                            "resourceId": {
                                "videoId": "yt-2",
                            },
                        }
                    }
                ],
            },
        }

        yt = YouTubeNyata.__new__(YouTubeNyata)
        yt.expected_channel_id = "UC_TARGET_TEST"
        yt._channel_info = None
        yt.s = FakeYouTubeService(halaman)

        with self.assertRaises(RefYouTubeDuplikat) as konteks:
            yt.cari_ref("kv-v1")

        self.assertEqual(
            set(konteks.exception.video_ids),
            {"yt-1", "yt-2"},
        )

    def test_cari_ref_harus_cocok_satu_baris_penuh(self):
        halaman = {
            None: {
                "items": [
                    {
                        "snippet": {
                            "description": "Deskripsi (ref: kv-v10)",
                            "resourceId": {"videoId": "yt-prefix"},
                        }
                    },
                    {
                        "snippet": {
                            "description": "teks (ref: kv-v1) tambahan",
                            "resourceId": {"videoId": "yt-inline"},
                        }
                    },
                ],
            },
        }

        yt = YouTubeNyata.__new__(YouTubeNyata)
        yt.expected_channel_id = "UC_TARGET_TEST"
        yt._channel_info = None
        yt.s = FakeYouTubeService(halaman)

        self.assertIsNone(yt.cari_ref("kv-v1"))

    def test_cari_ref_api_gagal_meneruskan_error(self):
        halaman = {
            None: RuntimeError("API YouTube gagal"),
        }

        yt = YouTubeNyata.__new__(YouTubeNyata)
        yt.expected_channel_id = "UC_TARGET_TEST"
        yt._channel_info = None
        yt.s = FakeYouTubeService(halaman)

        with self.assertRaisesRegex(
            RuntimeError,
            "API YouTube gagal",
        ):
            yt.cari_ref("kv-v1")


if __name__ == "__main__":
    unittest.main()
