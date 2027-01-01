import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.manajer import id_job, judul_terbaru, aman_slug
from pipeline.peneliti import teliti, RisetDitolak
from pipeline.llm_router import Router

SUMBER = [{"id": "idai-1", "lembaga": "IDAI", "url": "https://www.idai.or.id/artikel/contoh",
           "ringkasan": "Ringkasan yang ditulis manusia setelah membaca artikel."}]


def brief(sid="idai-1", pilar="kenapa_anak_begitu"):
    return json.dumps({"topik": "Mengapa balita mengalami tantrum?", "pilar": pilar, "usia": "2-3 tahun",
                       "sudut_bahasan": "Mendampingi emosi anak dengan tenang.",
                       "poin_berdasar_sumber": [{"teks": "Regulasi emosi berkembang bertahap.", "sumber_id": sid}],
                       "hal_yang_harus_dihindari": ["Diagnosis"], "kata_kunci_visual": ["parent toddler"]})


class TestV8(unittest.TestCase):
    def test_job_id_unik_dan_slug(self):
        self.assertNotEqual(id_job(), id_job())
        self.assertEqual(aman_slug("Kalimat Ajaib!"), "kalimat-ajaib")

    def test_judul_terbaru(self):
        self.assertEqual(judul_terbaru([{"title": "A"}, {"title": "B"}], 1), ["A"])

    def test_peneliti_lolos_dengan_sumber_katalog(self):
        with tempfile.TemporaryDirectory() as d:
            r = Router([("mock", lambda s, p: brief())], d)
            out = teliti(r, SUMBER, "Tantrum", "kenapa_anak_begitu", "2-3 tahun")
        self.assertEqual(out["sumber_terpakai"][0]["id"], "idai-1")

    def test_peneliti_tolak_sumber_karangan(self):
        with tempfile.TemporaryDirectory() as d:
            r = Router([("mock", lambda s, p: brief("karangan"))], d)
            with self.assertRaises(RisetDitolak):
                teliti(r, SUMBER, "Tantrum", "kenapa_anak_begitu", "2-3 tahun")

    def test_peneliti_tolak_konfigurasi_placeholder(self):
        with tempfile.TemporaryDirectory() as d:
            r = Router([("mock", lambda s, p: brief())], d)
            with self.assertRaises(RisetDitolak):
                teliti(r, [{**SUMBER[0], "url": "https://GANTI"}], "Tantrum", "kenapa_anak_begitu")


if __name__ == "__main__":
    unittest.main()
