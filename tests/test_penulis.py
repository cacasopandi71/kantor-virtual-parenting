import json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.llm_router import Router, RouterError
from pipeline.penulis import tulis_skrip
from pipeline.providers import bangun_rantai
from pipeline.script_schema import CFG, periksa_skrip

SUMBER = [{"id": "a", "lembaga": "IDAI", "url": "https://www.idai.or.id/artikel/asli", "ringkasan": "tantrum wajar"}]


def keluaran(narasi="Balita belum pandai mengatur emosi.", sid="a", url="https://karangan.example/x"):
    return json.dumps({"judul": "Tantrum", "hook": "Tantrum itu wajar.", "usia": "2-3 tahun",
                       "rujukan_profesional": "Konsultasikan ke dokter anak bila berlanjut.",
                       "sumber": [{"id": sid, "lembaga": "IDAI", "url": url}],
                       "adegan": [{"narasi": narasi, "kata_kunci_visual": "toddler crying",
                                   "klaim": [{"teks": "emosi masih berkembang", "sumber_id": sid}]}]})


class T(unittest.TestCase):
    def jalan(self, outs, **kw):
        it = iter(outs)
        with tempfile.TemporaryDirectory() as d:
            r = Router([("palsu", lambda s, p: next(it))], d)
            return tulis_skrip(r, "s1", "tantrum", "kenapa_anak_begitu", "2-3 tahun", SUMBER, **kw)

    def test_lolos_dan_url_diganti(self):
        s, p = self.jalan([keluaran()])
        self.assertEqual(periksa_skrip(s), [])
        self.assertEqual(s["sumber"][0]["url"], SUMBER[0]["url"])

    def test_tulis_ulang(self):
        s, _ = self.jalan(["bukan json", keluaran("Ini pasti autis."), keluaran()])
        self.assertEqual(periksa_skrip(s), [])

    def test_sumber_karangan_ditolak(self):
        with self.assertRaises(RouterError):
            self.jalan([keluaran(sid="zzz")] * 3)

    def test_gagal_setelah_batas(self):
        with self.assertRaises(RouterError):
            self.jalan(["x"] * 3, maks_percobaan=3)

    def test_klaim_duplikat_ditolak_dan_meminta_tulis_ulang(self):
        data = json.loads(keluaran())
        data["adegan"].append({
            "narasi": "Contoh kedua.",
            "kata_kunci_visual": "parent child",
            "klaim": [{"teks": "emosi masih berkembang", "sumber_id": "a"}],
        })
        with self.assertRaises(RouterError):
            self.jalan([json.dumps(data, ensure_ascii=False)] * 3)

    def test_prompt_penulis_mewajibkan_klaim_spesifik_dan_unik(self):
        from pipeline.penulis import SISTEM
        self.assertIn("satu fakta yang spesifik", SISTEM)
        self.assertIn("Jangan mengulang klaim yang sama", SISTEM)
        self.assertIn("pendampingan orang tua", SISTEM)

    def test_rantai_llm_memiliki_provider_fallback_terkonfigurasi(self):
        names = [n for n, _ in bangun_rantai(CFG)]
        self.assertEqual(names, ["groq", "gemini", "openrouter"])
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
