import copy, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.script_schema import periksa_skrip
from pipeline.credits import bangun_kredit
from pipeline.llm_router import Router, RouterError
from pipeline.production import periksa_produksi

SKRIP = {"id": "s1", "pilar": "kenapa_anak_begitu", "usia": "2-3 tahun", "judul": "Kenapa balita tantrum?",
         "hook": "Tantrum itu wajar.", "rujukan_profesional": "Jika berlangsung terus, konsultasikan ke dokter anak.",
         "sumber": [{"id": "a", "lembaga": "IDAI", "url": "https://www.idai.or.id/artikel/x"}],
         "adegan": [{"narasi": "Balita belum pandai mengatur emosi.", "kata_kunci_visual": "toddler crying",
                     "klaim": [{"teks": "regulasi emosi masih berkembang", "sumber_id": "a"}]}]}
KLIP = [{"provider": "pexels", "id": "1", "url": "https://www.pexels.com/video/1/", "pembuat": "Budi"}]
LIS = {"m1": {"judul": "Lagu", "lisensi": "CC0", "atribusi": "", "commercial_use": True, "sumber_url": "https://example.com/license"}}


class T(unittest.TestCase):
    def test_skrip_valid(self):
        self.assertEqual(periksa_skrip(SKRIP), [])

    def test_skrip_ditolak(self):
        s = copy.deepcopy(SKRIP); s["adegan"][0]["klaim"][0]["sumber_id"] = "zzz"
        self.assertTrue(periksa_skrip(s))
        s = copy.deepcopy(SKRIP); s["sumber"][0]["url"] = "https://contoh.com/x"
        self.assertTrue(periksa_skrip(s))
        s = copy.deepcopy(SKRIP); s["adegan"][0]["narasi"] = "Ini pasti autis."
        self.assertTrue(periksa_skrip(s))
        s = copy.deepcopy(SKRIP); del s["rujukan_profesional"]
        self.assertTrue(periksa_skrip(s))
        s = copy.deepcopy(SKRIP); s["adegan"][0]["narasi"] = "kata " * 200
        self.assertTrue(periksa_skrip(s))

    def test_kredit(self):
        self.assertEqual(bangun_kredit(KLIP, "m1", LIS), "Video: Pexels, Budi")
        with self.assertRaises(ValueError): bangun_kredit(KLIP, "tidak-ada", LIS)
        with self.assertRaises(ValueError): bangun_kredit([dict(KLIP[0], pembuat="")], "m1", LIS)
        with self.assertRaises(ValueError): bangun_kredit([dict(KLIP[0], url="https://evil.com/1")], "m1", LIS)
        with self.assertRaises(ValueError): bangun_kredit(KLIP, "m1", {"m1": {**LIS["m1"], "commercial_use": False}})
        with self.assertRaises(ValueError): bangun_kredit(KLIP, "m1", {"m1": {**LIS["m1"], "sumber_url": "http://example.com/license"}})
        with self.assertRaises(ValueError): bangun_kredit(KLIP, "m1", {"m1": {**LIS["m1"], "judul": "GANTI judul"}})

    def test_router(self):
        def gagal(s, p): raise TimeoutError()
        with tempfile.TemporaryDirectory() as d:
            r = Router([("a", gagal), ("b", lambda s, p: "halo")], d)
            self.assertEqual(r.tanya("x"), ("halo", "b"))
            r2 = Router([("a", gagal)], d)  # cache dipakai walau penyedia mati
            self.assertEqual(r2.tanya("x")[0], "halo")
            with self.assertRaises(RouterError): r2.tanya("y")
            r3 = Router([("b", lambda s, p: "jelek")], d)
            with self.assertRaises(RouterError): r3.tanya("z", valid=lambda t: t == "bagus")

    def test_produksi(self):
        m = {"stage": "ceo", "production": {"script_sha256": "x", "llm_provider": "groq", "tts_provider": "edge_tts",
             "music_id": "m1", "credits": "k", "clips": KLIP, "qa": {"kehangatan": 5, "akurasi": 5, "kesesuaian_usia": 4}}}
        self.assertEqual(periksa_produksi(m), [])
        m["production"]["qa"]["akurasi"] = 3
        self.assertTrue(periksa_produksi(m))
        self.assertEqual(periksa_produksi({"stage": "penulis"}), [])
        self.assertTrue(periksa_produksi({"stage": "ceo"}))


if __name__ == "__main__":
    unittest.main()
