import hashlib, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import status_tool as st
from pipeline.review import PintuTerbuka, SiapKirimGagal, antar_ke_review, rekonsiliasi

CFG = {"menunggu": "F_WAIT", "disetujui": "F_OK", "ditolak": "F_NO", "pemilik": "pemilik"}
NOW = datetime.fromisoformat("2026-11-29T07:43:00+07:00")
RUN = st.load(ROOT / "contoh/run.json")
PROD = {"script_sha256": "x", "llm_provider": "groq", "tts_provider": "edge_tts", "music_id": "m1", "credits": "k",
        "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5},
        "clips": [{"provider": "pexels", "id": "1", "url": "https://www.pexels.com/video/1/"}]}


class FakeDrive:
    def __init__(self, tulis=()):
        self.f, self.n, self.tulis = {}, 0, set(tulis)

    def unggah(self, path, folder, nama, deskripsi=""):
        self.n += 1; i = f"id{self.n}"
        b = Path(path).read_bytes()
        self.f[i] = {"parents": [folder], "description": deskripsi, "b": b, "trashed": False}
        return {"id": i, "md5": hashlib.md5(b).hexdigest()}

    def info(self, i):
        f = self.f[i]
        return {"id": i, "parents": f["parents"], "description": f["description"], "trashed": f["trashed"],
                "md5Checksum": hashlib.md5(f["b"]).hexdigest()}

    def unduh(self, i, path): Path(path).write_bytes(self.f[i]["b"])
    def folder_bisa_ditulis(self, folder): return folder in self.tulis
    def pindah(self, i, folder): self.f[i]["parents"] = [folder]


class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "v.mp4").write_bytes(b"isi video")
        self.drive = FakeDrive()
        m = {"id": "v1", "title": "Judul", "stage": "arsip", "status": "ok", "updated_at": "2026-11-29T07:00:00+07:00",
             "production": PROD}
        self.m = antar_ke_review(m, self.d / "v.mp4", self.drive, CFG["menunggu"], "2026-11-29T07:10:00+07:00")

    def rek(self, m=None, **kw):
        return rekonsiliasi(m or self.m, self.drive, CFG, self.d, "2026-11-29T07:40:00+07:00", **kw)

    def test_antar(self):
        self.assertEqual((self.m["stage"], self.m["status"]), ("ceo", "waiting"))
        self.assertTrue(self.m["url"].startswith("https://drive.google.com/file/d/"))
        st.build([self.m], RUN, NOW)
        with self.assertRaises(SiapKirimGagal):
            antar_ke_review({"id": "x", "stage": "arsip", "status": "ok"}, self.d / "v.mp4", self.drive, "F_WAIT")

    def test_masih_menunggu(self):
        self.assertEqual(self.rek()[1], "menunggu")

    def test_disetujui_lolos_status_tool(self):
        self.drive.pindah(self.m["video"]["file_id"], "F_OK")
        baru, aksi = self.rek()
        self.assertEqual((aksi, baru["status"], baru["stage"]), ("disetujui", "approved", "publisher"))
        st.build([baru], RUN, NOW)
        self.assertEqual(self.rek(baru)[1], "lewati")

    def test_berkas_berubah_tidak_disetujui(self):
        i = self.m["video"]["file_id"]
        self.drive.f[i]["b"] = b"video diganti"; self.drive.pindah(i, "F_OK")
        baru, aksi = self.rek()
        self.assertEqual((aksi, baru["status"]), ("berubah", "error"))
        self.assertNotIn("approval", baru)

    def test_pintu_terbuka_gagal_tertutup(self):
        self.drive.tulis = {"F_OK"}; self.drive.pindah(self.m["video"]["file_id"], "F_OK")
        with self.assertRaises(PintuTerbuka):
            self.rek()
        baru, aksi = self.rek(izin_longgar=True)
        self.assertEqual(baru["approval"]["tingkat"], "longgar")
        st.build([baru], RUN, NOW)

    def test_ditolak_dengan_alasan(self):
        i = self.m["video"]["file_id"]
        self.drive.f[i]["description"] = "Fakta usia belum jelas"; self.drive.pindah(i, "F_NO")
        baru, aksi = self.rek()
        self.assertEqual((aksi, baru["approval"]["reason"]), ("ditolak", "Fakta usia belum jelas"))
        st.build([baru], RUN, NOW)
        self.drive.f[i]["description"] = ""
        self.assertIn("tanpa alasan", self.rek()[0]["approval"]["reason"])

    def test_sampah_dan_folder_asing(self):
        i = self.m["video"]["file_id"]
        self.drive.f[i]["trashed"] = True
        self.assertEqual(self.rek()[1], "error")
        self.drive.f[i]["trashed"] = False; self.drive.pindah(i, "F_LAIN")
        self.assertEqual(self.rek()[1], "error")


if __name__ == "__main__":
    unittest.main()
