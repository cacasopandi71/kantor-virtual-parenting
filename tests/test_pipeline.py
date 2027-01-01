
import copy
import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.script_schema import periksa_skrip
from pipeline.credits import bangun_kredit
from pipeline.llm_router import Router, RouterError
from pipeline.production import (
    periksa_produksi,
    sha256_berkas,
    sha256_skrip,
)


SKRIP = {
    "id": "s1",
    "pilar": "kenapa_anak_begitu",
    "usia": "2-3 tahun",
    "judul": "Kenapa balita tantrum?",
    "hook": "Tantrum itu wajar.",
    "rujukan_profesional": (
        "Jika berlangsung terus, konsultasikan ke dokter anak."
    ),
    "sumber": [
        {
            "id": "a",
            "lembaga": "IDAI",
            "url": "https://www.idai.or.id/artikel/x",
        }
    ],
    "adegan": [
        {
            "narasi": "Balita belum pandai mengatur emosi.",
            "kata_kunci_visual": "toddler crying",
            "klaim": [
                {
                    "teks": "regulasi emosi masih berkembang",
                    "sumber_id": "a",
                }
            ],
        }
    ],
}


KLIP_PIXABAY = [
    {
        "provider": "pixabay",
        "id": "12345",
        "url": "https://pixabay.com/videos/example-12345/",
        "pembuat": "Kreator Pixabay",
    }
]


LISENSI = {
    "m1": {
        "judul": "Lagu Latar",
        "berkas": "lagu.mp3",
        "lisensi": "Lisensi penggunaan komersial",
        "atribusi": "Sumber musik",
        "commercial_use": True,
        "sumber_url": "https://example.com/license",
    }
}


def manifes_produksi():
    return {
        "stage": "ceo",
        "production": {
            "script_sha256": "a" * 64,
            "llm_provider": "groq",
            "tts_provider": "edge_tts",
            "music_id": "m1",
            "credits": "Video: Pixabay, Kreator Pixabay",
            "clips": copy.deepcopy(KLIP_PIXABAY),
            "qa": {
                "kehangatan": 5,
                "akurasi": 5,
                "kesesuaian_usia": 4,
            },
        },
    }


class TestScriptSchema(unittest.TestCase):

    def test_skrip_valid(self):
        self.assertEqual(periksa_skrip(SKRIP), [])

    def test_skrip_bukan_objek_ditolak(self):
        self.assertTrue(periksa_skrip(None))
        self.assertTrue(periksa_skrip([]))
        self.assertTrue(periksa_skrip("skrip"))

    def test_field_wajib_ditolak_jika_kosong(self):
        for field in ("id", "judul", "hook", "usia"):
            with self.subTest(field=field):
                s = copy.deepcopy(SKRIP)
                s[field] = "   "
                self.assertTrue(periksa_skrip(s))

    def test_pilar_tidak_dikenal_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["pilar"] = "pilar_tidak_dikenal"

        self.assertTrue(periksa_skrip(s))

    def test_adegan_kosong_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"] = []

        self.assertTrue(periksa_skrip(s))

    def test_klaim_tanpa_sumber_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["klaim"][0]["sumber_id"] = "zzz"

        self.assertTrue(periksa_skrip(s))

    def test_domain_sumber_tidak_resmi_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["sumber"][0]["url"] = "https://contoh.com/artikel"

        self.assertTrue(periksa_skrip(s))

    def test_domain_palsu_yang_meniru_domain_resmi_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["sumber"][0]["url"] = (
            "https://idai.or.id.contoh.com/artikel"
        )

        self.assertTrue(periksa_skrip(s))

    def test_http_sumber_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["sumber"][0]["url"] = "http://www.idai.or.id/artikel/x"

        self.assertTrue(periksa_skrip(s))

    def test_klaim_diagnosis_pasti_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["narasi"] = "Ini pasti autis."

        self.assertTrue(periksa_skrip(s))

    def test_kata_terlarang_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["narasi"] = (
            "Obat ampuh ini dijamin sembuh tanpa perlu ke dokter."
        )

        self.assertTrue(periksa_skrip(s))

    def test_rujukan_profesional_wajib(self):
        s = copy.deepcopy(SKRIP)
        del s["rujukan_profesional"]

        self.assertTrue(periksa_skrip(s))

    def test_narasi_kosong_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["narasi"] = " "

        self.assertTrue(periksa_skrip(s))

    def test_kata_kunci_visual_wajib(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["kata_kunci_visual"] = ""

        self.assertTrue(periksa_skrip(s))

    def test_narasi_melebihi_batas_ditolak(self):
        s = copy.deepcopy(SKRIP)
        s["adegan"][0]["narasi"] = "kata " * 200

        self.assertTrue(periksa_skrip(s))


class TestCredits(unittest.TestCase):

    def test_kredit_pixabay(self):
        hasil = bangun_kredit(
            KLIP_PIXABAY,
            "m1",
            LISENSI,
        )

        self.assertIn(
            "Video: Pixabay, Kreator Pixabay",
            hasil,
        )
        self.assertIn("Musik: Lagu Latar", hasil)

    def test_provider_pexels_tetap_didukung(self):
        klip = [
            {
                "provider": "pexels",
                "id": "1",
                "url": "https://www.pexels.com/video/1/",
                "pembuat": "Budi",
            }
        ]

        hasil = bangun_kredit(klip, "m1", LISENSI)

        self.assertIn("Video: Pexels, Budi", hasil)

    def test_provider_mixkit_didukung(self):
        klip = [
            {
                "provider": "mixkit",
                "id": "2",
                "url": "https://mixkit.co/free-stock-video/example/",
                "pembuat": "Kreator Mixkit",
            }
        ]

        hasil = bangun_kredit(klip, "m1", LISENSI)

        self.assertIn("Video: Mixkit, Kreator Mixkit", hasil)

    def test_daftar_klip_kosong_ditolak(self):
        with self.assertRaises(ValueError):
            bangun_kredit([], "m1", LISENSI)

    def test_musik_tidak_dikenal_ditolak(self):
        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "tidak-ada", LISENSI)

    def test_pembuat_kosong_ditolak(self):
        klip = [
            dict(KLIP_PIXABAY[0], pembuat="")
        ]

        with self.assertRaises(ValueError):
            bangun_kredit(klip, "m1", LISENSI)

    def test_provider_tidak_dikenal_ditolak(self):
        klip = [
            dict(KLIP_PIXABAY[0], provider="provider-palsu")
        ]

        with self.assertRaises(ValueError):
            bangun_kredit(klip, "m1", LISENSI)

    def test_domain_sumber_klip_palsu_ditolak(self):
        klip = [
            dict(
                KLIP_PIXABAY[0],
                url="https://pixabay.com.contoh.com/video/1/",
            )
        ]

        with self.assertRaises(ValueError):
            bangun_kredit(klip, "m1", LISENSI)

    def test_http_url_klip_ditolak(self):
        klip = [
            dict(
                KLIP_PIXABAY[0],
                url="http://pixabay.com/videos/example/",
            )
        ]

        with self.assertRaises(ValueError):
            bangun_kredit(klip, "m1", LISENSI)

    def test_musik_tidak_boleh_digunakan_komersial(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["commercial_use"] = False

        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

    def test_musik_commercial_use_harus_boolean_true(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["commercial_use"] = 1

        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

    def test_url_lisensi_musik_wajib_https(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["sumber_url"] = (
            "http://example.com/license"
        )

        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

    def test_placeholder_metadata_musik_ditolak(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["judul"] = "GANTI judul"

        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

    def test_judul_musik_wajib(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["judul"] = ""

        with self.assertRaises(ValueError):
            bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

    def test_atribusi_musik_opsional(self):
        lisensi = copy.deepcopy(LISENSI)
        lisensi["m1"]["atribusi"] = ""

        hasil = bangun_kredit(KLIP_PIXABAY, "m1", lisensi)

        self.assertIn("Video: Pixabay", hasil)
        self.assertNotIn("Musik:", hasil)


class TestLLMRouter(unittest.TestCase):

    def test_fallback_ke_provider_kedua(self):
        def gagal(sistem, prompt):
            raise TimeoutError("provider pertama timeout")

        def berhasil(sistem, prompt):
            return "halo"

        with tempfile.TemporaryDirectory() as d:
            router = Router(
                [("a", gagal), ("b", berhasil)],
                d,
            )

            self.assertEqual(
                router.tanya("x"),
                ("halo", "b"),
            )

    def test_cache_digunakan_saat_provider_mati(self):
        def berhasil(sistem, prompt):
            return "halo"

        with tempfile.TemporaryDirectory() as d:
            router1 = Router([("a", berhasil)], d)

            self.assertEqual(
                router1.tanya("x")[0],
                "halo",
            )

            def gagal(sistem, prompt):
                raise TimeoutError()

            router2 = Router([("b", gagal)], d)

            hasil = router2.tanya("x")

            self.assertEqual(hasil[0], "halo")
            self.assertIn("(cache)", hasil[1])

    def test_semua_provider_gagal(self):
        def gagal(sistem, prompt):
            raise TimeoutError()

        with tempfile.TemporaryDirectory() as d:
            router = Router([("a", gagal)], d)

            with self.assertRaises(RouterError):
                router.tanya("x")

    def test_keluaran_tidak_valid_ditolak(self):
        with tempfile.TemporaryDirectory() as d:
            router = Router(
                [("b", lambda sistem, prompt: "jelek")],
                d,
            )

            with self.assertRaises(RouterError):
                router.tanya(
                    "x",
                    valid=lambda teks: teks == "bagus",
                )

    def test_keluaran_tidak_valid_tidak_disimpan_ke_cache(self):
        with tempfile.TemporaryDirectory() as d:
            router = Router(
                [("a", lambda sistem, prompt: "jelek")],
                d,
            )

            with self.assertRaises(RouterError):
                router.tanya(
                    "x",
                    valid=lambda teks: teks == "bagus",
                )

            jumlah_cache = list(Path(d).glob("*.json"))

            self.assertEqual(jumlah_cache, [])

    def test_cache_dengan_validasi_tidak_cocok_diabaikan(self):
        with tempfile.TemporaryDirectory() as d:
            router1 = Router(
                [("a", lambda sistem, prompt: "lama")],
                d,
            )
            router1.tanya("x")

            router2 = Router(
                [("b", lambda sistem, prompt: "baru")],
                d,
            )

            hasil = router2.tanya(
                "x",
                valid=lambda teks: teks == "baru",
            )

            self.assertEqual(hasil, ("baru", "b"))

    def test_cache_rusak_diabaikan(self):
        with tempfile.TemporaryDirectory() as d:
            router = Router(
                [("a", lambda sistem, prompt: "hasil baru")],
                d,
            )

            kunci = hashlib.sha256(
                json.dumps(
                    ["", "x"],
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()

            (Path(d) / f"{kunci}.json").write_text(
                "{json rusak",
                encoding="utf-8",
            )

            self.assertEqual(
                router.tanya("x"),
                ("hasil baru", "a"),
            )

    def test_pesan_error_menyamarkan_bearer_token(self):
        from pipeline.llm_router import _bersihkan_pesan

        hasil = _bersihkan_pesan(
            "Authorization: Bearer rahasia123"
        )

        self.assertNotIn("rahasia123", hasil)
        self.assertIn("[REDACTED]", hasil)

    def test_pesan_error_menyamarkan_api_key(self):
        from pipeline.llm_router import _bersihkan_pesan

        hasil = _bersihkan_pesan(
            "api_key=rahasia123"
        )

        self.assertNotIn("rahasia123", hasil)
        self.assertIn("[REDACTED]", hasil)

    def test_pesan_error_dibatasi_panjang(self):
        from pipeline.llm_router import _bersihkan_pesan

        hasil = _bersihkan_pesan("x" * 1000)

        self.assertLessEqual(len(hasil), 700)


class TestProductionManifest(unittest.TestCase):

    def test_manifes_produksi_valid(self):
        self.assertEqual(
            periksa_produksi(manifes_produksi()),
            [],
        )

    def test_qa_di_bawah_ambang_ditolak(self):
        m = manifes_produksi()
        m["production"]["qa"]["akurasi"] = 3

        self.assertTrue(periksa_produksi(m))

    def test_qa_di_luar_rentang_ditolak(self):
        for nilai in (0, 6, -1):
            with self.subTest(nilai=nilai):
                m = manifes_produksi()
                m["production"]["qa"]["akurasi"] = nilai

                self.assertTrue(periksa_produksi(m))

    def test_qa_boolean_ditolak(self):
        m = manifes_produksi()
        m["production"]["qa"]["akurasi"] = True

        self.assertTrue(periksa_produksi(m))

    def test_qa_nan_ditolak(self):
        m = manifes_produksi()
        m["production"]["qa"]["akurasi"] = math.nan

        self.assertTrue(periksa_produksi(m))

    def test_field_produksi_wajib(self):
        for field in (
            "script_sha256",
            "llm_provider",
            "tts_provider",
            "music_id",
            "credits",
        ):
            with self.subTest(field=field):
                m = manifes_produksi()
                del m["production"][field]

                self.assertTrue(periksa_produksi(m))

    def test_jejak_klip_wajib(self):
        m = manifes_produksi()
        m["production"]["clips"] = []

        self.assertTrue(periksa_produksi(m))

    def test_jejak_klip_wajib_memiliki_provider_id_url(self):
        for field in ("provider", "id", "url"):
            with self.subTest(field=field):
                m = manifes_produksi()
                del m["production"]["clips"][0][field]

                self.assertTrue(periksa_produksi(m))

    def test_tahap_sebelum_review_tidak_diperiksa(self):
        self.assertEqual(
            periksa_produksi({"stage": "penulis"}),
            [],
        )

    def test_tahap_ceo_tanpa_production_ditolak(self):
        self.assertTrue(
            periksa_produksi({"stage": "ceo"})
        )

    def test_tahap_review_lain_juga_diperiksa(self):
        for stage in ("arsip", "publisher", "analis"):
            with self.subTest(stage=stage):
                m = manifes_produksi()
                m["stage"] = stage

                self.assertEqual(periksa_produksi(m), [])


class TestProductionHash(unittest.TestCase):

    def test_sha256_berkas(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "contoh.txt"
            path.write_bytes(b"konten pengujian")

            hasil = sha256_berkas(path)
            perkiraan = hashlib.sha256(
                b"konten pengujian"
            ).hexdigest()

            self.assertEqual(hasil, perkiraan)

    def test_sha256_skrip_konsisten(self):
        hasil1 = sha256_skrip(SKRIP)
        hasil2 = sha256_skrip(copy.deepcopy(SKRIP))

        self.assertEqual(hasil1, hasil2)

    def test_sha256_skrip_membedakan_perubahan_konten(self):
        skrip_baru = copy.deepcopy(SKRIP)
        skrip_baru["judul"] = "Judul berbeda"

        self.assertNotEqual(
            sha256_skrip(SKRIP),
            sha256_skrip(skrip_baru),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
