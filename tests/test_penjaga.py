import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.llm_router import Router, RouterError
from pipeline.penjaga import SkripDitolak, jaga_skrip, nilai_skrip
from pipeline.production import periksa_produksi, sha256_skrip
from test_penulis import SUMBER, keluaran


def nilai(k=5, a=5, u=5, klaim=("didukung",), catatan=()):
    return json.dumps({"kehangatan": k, "akurasi": a, "kesesuaian_usia": u, "klaim": list(klaim), "catatan": list(catatan)})


class T(unittest.TestCase):
    def jalan(self, penulis, penilai, **kw):
        a, b = iter(penulis), iter(penilai)
        with tempfile.TemporaryDirectory() as d:
            rp = Router([("p", lambda s, p: next(a))], d + "/1")
            rn = Router([("n", lambda s, p: next(b))], d + "/2")
            return jaga_skrip(rp, rn, "s1", "tantrum", "kenapa_anak_begitu", "2-3 tahun", SUMBER, **kw)

    def test_lolos(self):
        r = self.jalan([keluaran()], [nilai()])
        self.assertEqual(r["qa"], {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 5})
        self.assertEqual(r["script_sha256"], sha256_skrip(r["skrip"]))
        m = {"stage": "ceo", "production": {"script_sha256": r["script_sha256"], "llm_provider": "p", "tts_provider": "t",
             "music_id": "m", "credits": "k", "qa": r["qa"],
             "clips": [{"provider": "pexels", "id": "1", "url": "https://www.pexels.com/video/1/"}]}}
        self.assertEqual(periksa_produksi(m), [])

    def test_tulis_ulang_karena_akurasi(self):
        r = self.jalan([keluaran("Versi satu."), keluaran("Versi dua.")], [nilai(a=3, catatan=["terlalu pasti"]), nilai()])
        self.assertEqual(len(r["riwayat"]), 2)
        self.assertIn("Versi dua.", json.dumps(r["skrip"]))

    def test_klaim_tidak_didukung_menolak(self):
        with self.assertRaises(SkripDitolak) as c:
            self.jalan([keluaran(f"V{i}.") for i in range(3)], [nilai(klaim=("tidak_didukung",))] * 3)
        self.assertEqual(len(c.exception.riwayat), 3)

    def test_klaim_tidak_jelas_bukan_lolos(self):
        with self.assertRaises(SkripDitolak):
            self.jalan([keluaran("A."), keluaran("B.")], [nilai(klaim=("tidak_jelas",))] * 2, maks_tulis_ulang=1)

    def test_penilaian_skrip_tanpa_klaim_menerima_array_kosong(self):
        skrip = json.loads(keluaran())
        skrip.update(id="s", pilar="permainan_5_menit")
        skrip["adegan"][0]["klaim"] = []
        with tempfile.TemporaryDirectory() as d:
            output = nilai( klaim=() )
            router = Router([("n", lambda s, p: output)], d)
            hasil, provider = nilai_skrip(router, skrip, SUMBER)
            self.assertEqual(hasil["klaim"], [])
            self.assertEqual(hasil["kehangatan"], 5)
            self.assertEqual(provider, "n")

    def test_prompt_penilai_menegaskan_skala_dan_klaim_kosong(self):
        from pipeline.penjaga import SISTEM
        self.assertIn("1, 2, 3, 4, atau 5", SISTEM)
        self.assertIn('"klaim":[]', SISTEM)
        self.assertIn("jumlah elemen TEPAT", SISTEM)
        self.assertIn("Cocokkan usia, tindakan, dan rincian klaim", SISTEM)
        self.assertIn("Panduan skor akurasi", SISTEM)
        self.assertIn("sikat berbulu lembut", SISTEM)
        self.assertIn("setidaknya 75% anak", SISTEM)
        self.assertIn("jangan memindahkan kemampuan", SISTEM)
        self.assertIn("pengasuhan responsif", SISTEM)

    def test_keluaran_penilai_rusak(self):
        with tempfile.TemporaryDirectory() as d:
            r = Router([("n", lambda s, p: "bukan json")], d)
            skrip = json.loads(keluaran()); skrip.update(id="s", pilar="kenapa_anak_begitu")
            with self.assertRaises(RouterError):
                nilai_skrip(r, skrip, SUMBER)
            skrip2 = skrip
            r2 = Router([("n", lambda s, p: nilai(klaim=("didukung", "didukung")))], d + "/x")  # jumlah klaim salah
            with self.assertRaises(RouterError):
                nilai_skrip(r2, skrip2, SUMBER)


    def test_regresi_bukti_perkembangan_mengikat_ringkasan_ke_usia_tepat(self):
        sumber = json.loads((ROOT / "config/sumber.json").read_text(encoding="utf-8"))
        skrip = json.loads(keluaran())
        skrip.update(id="s-regresi", pilar="kenapa_anak_begitu", usia="2-5 tahun")
        ids_bukti = ["cdc-milestones-2-years", "cdc-milestones-30-months",
                     "cdc-milestones-3-years", "cdc-milestones-4-years",
                     "cdc-milestones-5-years", "who-responsive-caregiving-practice-guide"]
        skrip["adegan"][0]["klaim"] = [
            {"teks": "klaim uji " + sid, "sumber_id": sid} for sid in ids_bukti
        ]
        tangkapan = {}

        def nilai_palsu(sistem, prompt):
            tangkapan["prompt"] = prompt
            tangkapan["sistem"] = sistem
            return nilai(klaim=("didukung",) * len(ids_bukti))

        with tempfile.TemporaryDirectory() as d:
            router = Router([("n", nilai_palsu)], d)
            hasil, _ = nilai_skrip(router, skrip, sumber)

        self.assertEqual(hasil["akurasi"], 5)
        prompt = tangkapan["prompt"]
        for sid in ("cdc-milestones-2-years", "cdc-milestones-30-months",
                    "cdc-milestones-3-years", "cdc-milestones-4-years",
                    "cdc-milestones-5-years"):
            item = next(x for x in sumber if x["id"] == sid)
            self.assertIn(item["ringkasan"], prompt)
        who = next(x for x in sumber if x["id"] == "who-responsive-caregiving-practice-guide")
        self.assertIn(who["ringkasan"], prompt)
        self.assertIn("jangan memindahkan kemampuan dari satu kelompok usia ke kelompok usia lain", tangkapan["sistem"])

    def test_regresi_sumber_umum_tidak_dapat_mengesahkan_klaim_usia_spesifik(self):
        skrip = json.loads(keluaran())
        skrip.update(id="s-regresi", pilar="kenapa_anak_begitu", usia="2-5 tahun")
        sumber_umum = [
            {"id": "who-nurturing-care", "lembaga": "WHO",
             "ringkasan": "Kerangka pengasuhan umum; tidak menyebut kemampuan atau tonggak usia tertentu."}
        ]
        skrip["adegan"][0]["klaim"][0]["sumber_id"] = "who-nurturing-care"
        prompt = {}
        with tempfile.TemporaryDirectory() as d:
            router = Router([("n", lambda sistem, teks: (prompt.update(teks=teks) or nilai(klaim=("tidak_jelas",))))], d)
            hasil, _ = nilai_skrip(router, skrip, sumber_umum)
        self.assertIn("tidak menyebut kemampuan atau tonggak usia tertentu", prompt["teks"])
        self.assertEqual(masalah_qa(hasil, 4)[0], "klaim 1 tidak jelas")

    def test_regresi_saran_sikat_gigi_harus_lembut_dan_didampingi(self):
        from pipeline.penjaga import SISTEM
        self.assertIn("jangan menganjurkan tindakan menggosok dengan kuat", SISTEM)
        self.assertIn("sikat berbulu lembut", SISTEM)
        self.assertIn("pendampingan/pengawasan orang tua", SISTEM)

    def test_regresi_penolakan_tetap_berlaku_setelah_dua_tulis_ulang(self):
        with self.assertRaises(SkripDitolak) as c:
            self.jalan(
                [keluaran("Versi awal."), keluaran("Tulis ulang satu."), keluaran("Tulis ulang dua.")],
                [nilai(a=3), nilai(a=3), nilai(a=3)],
                maks_tulis_ulang=2,
            )
        self.assertEqual(len(c.exception.riwayat), 3)
        self.assertTrue(all("akurasi 3 di bawah ambang 4" in x["masalah"]
                            for x in c.exception.riwayat))


if __name__ == "__main__":
    unittest.main()
