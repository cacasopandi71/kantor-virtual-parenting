
import hashlib
import json
import sys
import tempfile
import unittest

from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import status_tool as st

from pipeline.review import (
    PintuTerbuka,
    SiapKirimGagal,
    antar_ke_review,
    rekonsiliasi,
)


CFG = {
    "menunggu": "F_WAIT",
    "disetujui": "F_OK",
    "ditolak": "F_NO",
    "pemilik": "caca.sopandi@gmail.com",
}

NOW = datetime.fromisoformat("2026-11-29T07:43:00+07:00")

RUN = st.load(ROOT / "contoh/run.json")

PROD = {
    "script_sha256": "x",
    "llm_provider": "groq",
    "tts_provider": "edge_tts",
    "music_id": "m1",
    "credits": "k",
    "qa": {
        "kehangatan": 5,
        "akurasi": 5,
        "kesesuaian_usia": 5,
    },
    "clips": [
        {
            "provider": "pexels",
            "id": "1",
            "url": "https://www.pexels.com/video/1/",
        }
    ],
}


class FakeDrive:
    """Simulasi Google Drive untuk pengujian review."""

    def __init__(self, tulis=(), gagal_upload=()):
        self.f = {}
        self.n = 0
        self.tulis = set(tulis)
        self.gagal_upload = set(gagal_upload)
        self.riwayat_upload = []

    def unggah(self, path, folder, nama, deskripsi=""):
        path = Path(path)

        if path.suffix.lower() in self.gagal_upload:
            raise IOError(
                f"Simulasi kegagalan upload {path.suffix}"
            )

        self.n += 1
        i = f"id{self.n}"

        b = path.read_bytes()

        self.f[i] = {
            "name": nama,
            "parents": [folder],
            "description": deskripsi,
            "b": b,
            "trashed": False,
        }

        self.riwayat_upload.append({
            "id": i,
            "name": nama,
            "folder": folder,
            "size": len(b),
        })

        return {
            "id": i,
            "md5": hashlib.md5(b).hexdigest(),
        }

    def info(self, i):
        f = self.f[i]

        return {
            "id": i,
            "name": f["name"],
            "parents": f["parents"],
            "description": f["description"],
            "trashed": f["trashed"],
            "md5Checksum": hashlib.md5(
                f["b"]
            ).hexdigest(),
            "lastModifyingUser": {
                "emailAddress": f.get("last_modifying_user"),
            } if f.get("last_modifying_user") else None,
        }

    def unduh(self, i, path):
        Path(path).write_bytes(self.f[i]["b"])

    def folder_bisa_ditulis(self, folder):
        return folder in self.tulis

    def pindah(self, i, folder, actor="caca.sopandi@gmail.com"):
        previous = list(self.f[i]["parents"])
        self.f[i]["parents"] = [folder]
        self.f[i]["last_modifying_user"] = actor
        activity = self.f[i].setdefault("activity", [])
        timestamp = datetime(2026, 11, 29, 7, 40) + timedelta(minutes=len(activity))
        activity.append({
            "actor_is_bridge_owner": actor == "caca.sopandi@gmail.com",
            "added_parents": [folder],
            "removed_parents": previous,
            "timestamp": timestamp.isoformat() + "+00:00",
        })

    def approval_activity(self, file_id):
        file_info = self.info(file_id)
        return {
            "bridge_owner_is_ceo": True,
            "events": self.f[file_id].get("activity", []),
        }


class T(unittest.TestCase):

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

        self.video_path = self.d / "v.mp4"
        self.video_path.write_bytes(b"isi video")

        self.drive = FakeDrive()

        self.manifest_awal = {
            "id": "v1",
            "title": "Judul",
            "stage": "arsip",
            "status": "ok",
            "updated_at": "2026-11-29T07:00:00+07:00",
            "production": PROD,
        }

        self.m = antar_ke_review(
            self.manifest_awal,
            self.video_path,
            self.drive,
            CFG["menunggu"],
            "2026-11-29T07:10:00+07:00",
        )

    def rek(self, m=None, **kw):
        return rekonsiliasi(
            m or self.m,
            self.drive,
            CFG,
            self.d,
            "2026-11-29T07:40:00+07:00",
            **kw,
        )

    # --------------------------------------------------
    # PENGIRIMAN VIDEO DAN MANIFEST
    # --------------------------------------------------

    def test_antar(self):
        self.assertEqual(
            (self.m["stage"], self.m["status"]),
            ("ceo", "waiting"),
        )

        self.assertTrue(
            self.m["url"].startswith(
                "https://drive.google.com/file/d/"
            )
        )

        self.assertIn("manifest_drive", self.m)

        self.assertTrue(
            self.m["manifest_drive"]["url"].startswith(
                "https://drive.google.com/file/d/"
            )
        )

        self.assertEqual(len(self.drive.f), 2)

        st.build([self.m], RUN, NOW)

        with self.assertRaises(SiapKirimGagal):
            antar_ke_review(
                {
                    "id": "x",
                    "stage": "arsip",
                    "status": "ok",
                },
                self.video_path,
                self.drive,
                "F_WAIT",
            )

    def test_upload_mp4_berhasil(self):
        video_id = self.m["video"]["file_id"]

        self.assertIn(video_id, self.drive.f)

        berkas = self.drive.f[video_id]

        self.assertEqual(
            berkas["name"],
            "v1.mp4",
        )

        self.assertEqual(
            berkas["parents"],
            ["F_WAIT"],
        )

        self.assertEqual(
            berkas["b"],
            b"isi video",
        )

        self.assertEqual(
            self.m["video"]["md5"],
            hashlib.md5(
                b"isi video"
            ).hexdigest(),
        )

    def test_upload_manifest_json_berhasil(self):
        manifest_id = self.m["manifest_drive"]["file_id"]

        self.assertIn(manifest_id, self.drive.f)

        berkas = self.drive.f[manifest_id]

        self.assertEqual(
            berkas["name"],
            "v1.json",
        )

        self.assertEqual(
            berkas["parents"],
            ["F_WAIT"],
        )

        isi = json.loads(
            berkas["b"].decode("utf-8")
        )

        self.assertEqual(isi["id"], "v1")
        self.assertEqual(isi["stage"], "ceo")
        self.assertEqual(isi["status"], "waiting")

        self.assertEqual(
            isi["video"]["file_id"],
            self.m["video"]["file_id"],
        )

        self.assertEqual(
            isi["video"]["sha256"],
            self.m["video"]["sha256"],
        )

    def test_upload_manifest_json_gagal(self):
        drive = FakeDrive(
            gagal_upload={".json"}
        )

        with self.assertRaisesRegex(
            SiapKirimGagal,
            "Gagal mengunggah manifest JSON",
        ):
            antar_ke_review(
                self.manifest_awal,
                self.video_path,
                drive,
                "F_WAIT",
                "2026-11-29T07:10:00+07:00",
            )

        # Video mungkin sudah terunggah sebelum JSON gagal.
        self.assertEqual(len(drive.f), 1)

        video = next(iter(drive.f.values()))

        self.assertEqual(
            video["name"],
            "v1.mp4",
        )

        self.assertEqual(
            video["parents"],
            ["F_WAIT"],
        )

    def test_upload_mp4_gagal(self):
        drive = FakeDrive(
            gagal_upload={".mp4"}
        )

        with self.assertRaisesRegex(
            SiapKirimGagal,
            "Gagal mengunggah video",
        ):
            antar_ke_review(
                self.manifest_awal,
                self.video_path,
                drive,
                "F_WAIT",
            )

        self.assertEqual(len(drive.f), 0)

    # --------------------------------------------------
    # REKONSILIASI DAN STATUS
    # --------------------------------------------------

    def test_masih_menunggu(self):
        baru, aksi = self.rek()

        self.assertEqual(aksi, "menunggu")
        self.assertEqual(baru["status"], "waiting")
        self.assertEqual(baru["stage"], "ceo")
        self.assertNotIn("approval", baru)

    def test_manifest_pendamping_harus_cocok_dengan_video(self):
        manifest_id = self.m["manifest_drive"]["file_id"]
        isi = json.loads(self.drive.f[manifest_id]["b"].decode("utf-8"))
        isi["video"]["file_id"] = "video-lain"
        self.drive.f[manifest_id]["b"] = json.dumps(isi).encode("utf-8")

        self.drive.pindah(self.m["video"]["file_id"], "F_OK")
        baru, aksi = self.rek()

        self.assertEqual(aksi, "manifest_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

    def test_manifest_pendamping_harus_tetap_di_folder_menunggu(self):
        manifest_id = self.m["manifest_drive"]["file_id"]
        self.drive.pindah(manifest_id, "F_OK")
        self.drive.pindah(self.m["video"]["file_id"], "F_OK")

        baru, aksi = self.rek()

        self.assertEqual(aksi, "manifest_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

    def test_disetujui_lolos_status_tool(self):
        self.drive.pindah(
            self.m["video"]["file_id"],
            "F_OK",
        )

        baru, aksi = self.rek()

        self.assertEqual(
            (
                aksi,
                baru["status"],
                baru["stage"],
            ),
            (
                "disetujui",
                "approved",
                "publisher",
            ),
        )

        self.assertIn("approval", baru)

        st.build([baru], RUN, NOW)

        self.assertEqual(
            self.rek(baru)[1],
            "lewati",
        )

    def test_hanya_akun_ceo_yang_dapat_menyetujui_atau_menolak(self):
        video_id = self.m["video"]["file_id"]
        self.drive.pindah(video_id, "F_OK", actor="orang-lain@example.com")
        baru, aksi = self.rek()
        self.assertEqual(aksi, "aktor_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

        # Keputusan penolakan juga harus berasal dari akun CEO.
        self.drive.pindah(video_id, "F_NO", actor="orang-lain@example.com")
        baru, aksi = self.rek()
        self.assertEqual(aksi, "aktor_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

    def test_event_ceo_lama_tidak_cukup_jika_move_terakhir_bukan_ceo(self):
        video_id = self.m["video"]["file_id"]
        self.drive.pindah(video_id, "F_OK")
        self.drive.pindah(video_id, "F_WAIT", actor="orang-lain@example.com")
        self.drive.pindah(video_id, "F_OK", actor="orang-lain@example.com")

        baru, aksi = self.rek()

        self.assertEqual(aksi, "aktor_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

    def test_identitas_pemindah_yang_tidak_tersedia_gagal_tertutup(self):
        video_id = self.m["video"]["file_id"]
        self.drive.pindah(video_id, "F_OK", actor=None)
        baru, aksi = self.rek()
        self.assertEqual(aksi, "aktor_tidak_sah")
        self.assertEqual(baru["status"], "error")
        self.assertNotIn("approval", baru)

    def test_berkas_berubah_tidak_disetujui(self):
        i = self.m["video"]["file_id"]

        self.drive.f[i]["b"] = b"video diganti"
        self.drive.pindah(i, "F_OK")

        baru, aksi = self.rek()

        self.assertEqual(
            (aksi, baru["status"]),
            ("berubah", "error"),
        )

        self.assertNotIn(
            "approval",
            baru,
        )

    def test_berkas_berubah_setelah_dikirim_ditolak(self):
        i = self.m["video"]["file_id"]

        self.drive.f[i]["b"] = b"video diganti"
        self.drive.pindah(i, "F_NO")

        baru, aksi = self.rek()

        self.assertEqual(
            (aksi, baru["status"]),
            ("berubah", "error"),
        )

        self.assertNotIn(
            "approval",
            baru,
        )

    # --------------------------------------------------
    # KEAMANAN HAK AKSES FOLDER KEPUTUSAN
    # --------------------------------------------------

    def test_robot_bisa_menulis_folder_disetujui_ditolak(self):
        for folder in ("F_OK", "F_NO"):
            with self.subTest(folder=folder):
                drive = FakeDrive(tulis={folder})

                m = antar_ke_review(
                    self.manifest_awal,
                    self.video_path,
                    drive,
                    CFG["menunggu"],
                    "2026-11-29T07:10:00+07:00",
                )

                drive.pindah(
                    m["video"]["file_id"],
                    folder,
                )

                with tempfile.TemporaryDirectory() as tmp:
                    with self.assertRaises(PintuTerbuka):
                        rekonsiliasi(
                            m,
                            drive,
                            CFG,
                            Path(tmp),
                            "2026-11-29T07:40:00+07:00",
                        )

    def test_pintu_terbuka_gagal_tertutup(self):
        self.drive.tulis = {"F_OK"}

        self.drive.pindah(
            self.m["video"]["file_id"],
            "F_OK",
        )

        with self.assertRaises(PintuTerbuka):
            self.rek()

        baru, aksi = self.rek(
            izin_longgar=True
        )

        self.assertEqual(aksi, "disetujui")
        self.assertEqual(
            baru["approval"]["tingkat"],
            "longgar",
        )

        st.build([baru], RUN, NOW)

    # --------------------------------------------------
    # PENOLAKAN OLEH PEMILIK
    # --------------------------------------------------

    def test_ditolak_dengan_alasan(self):
        i = self.m["video"]["file_id"]

        self.drive.f[i]["description"] = (
            "Fakta usia belum jelas"
        )

        self.drive.pindah(i, "F_NO")

        baru, aksi = self.rek()

        self.assertEqual(
            (
                aksi,
                baru["status"],
                baru["stage"],
                baru["approval"]["reason"],
            ),
            (
                "ditolak",
                "rejected",
                "ceo",
                "Fakta usia belum jelas",
            ),
        )

        st.build([baru], RUN, NOW)

        # Keputusan yang sudah ditolak tidak diproses ulang.
        self.drive.f[i]["description"] = ""

        hasil, aksi = self.rek(baru)

        self.assertEqual(aksi, "lewati")
        self.assertEqual(hasil["status"], "rejected")
        self.assertEqual(
            hasil["approval"]["reason"],
            "Fakta usia belum jelas",
        )

    def test_ditolak_tanpa_alasan(self):
        i = self.m["video"]["file_id"]

        # Kosongkan deskripsi agar tidak menggunakan judul
        # sebagai alasan penolakan.
        self.drive.f[i]["description"] = ""

        self.drive.pindah(i, "F_NO")

        baru, aksi = self.rek()

        self.assertEqual(aksi, "ditolak")
        self.assertEqual(baru["status"], "rejected")
        self.assertEqual(baru["stage"], "ceo")

        self.assertEqual(
            baru["approval"]["decision"],
            "rejected",
        )

        self.assertEqual(
            baru["approval"]["reason"],
            "Dipindahkan ke folder Ditolak tanpa alasan tertulis",
        )

        self.assertNotEqual(
            baru["status"],
            "approved",
        )

    # --------------------------------------------------
    # LOKASI BERKAS DAN KONDISI DRIVE
    # --------------------------------------------------

    def test_sampah_dan_folder_asing(self):
        i = self.m["video"]["file_id"]

        self.drive.f[i]["trashed"] = True

        self.assertEqual(
            self.rek()[1],
            "error",
        )

        self.drive.f[i]["trashed"] = False

        self.drive.pindah(
            i,
            "F_LAIN",
        )

        self.assertEqual(
            self.rek()[1],
            "error",
        )


if __name__ == "__main__":
    unittest.main()
