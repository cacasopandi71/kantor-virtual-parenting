
import hashlib
import urllib.request
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.editor import buat_ass, pecah_narasi, probe
from pipeline.produksi import produksi_video
from pipeline.suara import jalankan_rantai
from pipeline.sutradara import TanpaFootage, cari_klip, unduh, _PixabayRedirectHandler


ADA_FFMPEG = bool(
    shutil.which("ffmpeg") and shutil.which("ffprobe")
)

HASIL = {
    "hits": [
        {
            "id": 1,
            "pageURL": "https://pixabay.com/videos/id-1/",
            "duration": 10,
            "user": "Budi",
            "videos": {
                "large": {
                    "width": 1920,
                    "height": 1080,
                    "url": "https://cdn.pixabay.com/v1.mp4"
                },
                "medium": {
                    "width": 1080,
                    "height": 1920,
                    "url": "https://cdn.pixabay.com/v1-potret.mp4"
                }
            }
        },
        {
            "id": 2,
            "pageURL": "https://pixabay.com/videos/id-2/",
            "duration": 8,
            "user": "Sari",
            "videos": {
                "large": {
                    "width": 1920,
                    "height": 1080,
                    "url": "https://cdn.pixabay.com/v2.mp4"
                }
            }
        }
    ]
}


def ff(*args):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *args
        ],
        check=True
    )


class T(unittest.TestCase):

    def test_cari_pixabay_prioritaskan_potret_dan_hindari_ulang(self):
        with tempfile.TemporaryDirectory() as d:
            panggilan = []

            def fake(url, header):
                panggilan.append(url)
                return HASIL

            k = cari_klip(
                "toddler",
                ambil_json=fake,
                kunci="k",
                cache_dir=d,
                fallback_path=f"{d}/kosong.json"
            )

            self.assertEqual(
                (
                    k["id"],
                    k["pembuat"],
                    k["url"],
                    k["provider"]
                ),
                (
                    "1",
                    "Budi",
                    "https://pixabay.com/videos/id-1/",
                    "pixabay"
                )
            )

            self.assertEqual(k["orientasi_sumber"], "potret")

            k2 = cari_klip(
                "toddler",
                ["1"],
                ambil_json=fake,
                kunci="k",
                cache_dir=d,
                fallback_path=f"{d}/kosong.json"
            )

            self.assertEqual(k2["id"], "2")
            self.assertEqual(len(panggilan), 1)

            with self.assertRaises(TanpaFootage):
                cari_klip(
                    "toddler",
                    ["1", "2"],
                    ambil_json=fake,
                    kunci="k",
                    cache_dir=d,
                    fallback_path=f"{d}/kosong.json"
                )

    def test_mixkit_manual_hanya_free_license_dan_file_lokal(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            folder = root / "assets" / "mixkit"
            folder.mkdir(parents=True)

            (folder / "klip.mp4").write_bytes(b"video")

            cfg = root / "mixkit.json"

            cfg.write_text(
                json.dumps({
                    "clips": [{
                        "id": "klip-1",
                        "kata_kunci": ["parent", "toddler"],
                        "file": "assets/mixkit/klip.mp4",
                        "url": "https://mixkit.co/free-stock-video/example/",
                        "pembuat": "Kreator",
                        "lisensi": "Mixkit Free License",
                        "commercial_use": True
                    }]
                }),
                encoding="utf-8"
            )

            k = cari_klip(
                "parent toddler",
                kunci="",
                fallback_path=cfg,
                root=root
            )

            self.assertEqual(k["provider"], "mixkit")
            self.assertEqual(k["id"], "mixkit:klip-1")

            tujuan = root / "hasil.mp4"

            from pipeline.sutradara import unduh

            unduh(k["file_url"], tujuan)

            self.assertEqual(
                tujuan.read_bytes(),
                b"video"
            )

    def test_pixabay_menolak_url_cdn_palsu(self):
        with tempfile.TemporaryDirectory() as d:
            payload = json.loads(json.dumps(HASIL))
            for hit in payload["hits"]:
                for rendition in hit["videos"].values():
                    rendition["url"] = (
                        "https://cdn.pixabay.com.attacker.example/video.mp4"
                    )
            with self.assertRaises(TanpaFootage):
                cari_klip(
                    "toddler",
                    ambil_json=lambda url, header: payload,
                    kunci="k",
                    cache_dir=d,
                    fallback_path=f"{d}/kosong.json",
                )

    def test_pixabay_menolak_url_halaman_palsu(self):
        with tempfile.TemporaryDirectory() as d:
            payload = json.loads(json.dumps(HASIL))
            for hit in payload["hits"]:
                hit["pageURL"] = (
                    "https://pixabay.com.attacker.example/videos/id/"
                )
            with self.assertRaises(TanpaFootage):
                cari_klip(
                    "toddler",
                    ambil_json=lambda url, header: payload,
                    kunci="k",
                    cache_dir=d,
                    fallback_path=f"{d}/kosong.json",
                )

    def test_unduh_menolak_host_jarak_jauh_tidak_tepercaya(self):
        with tempfile.TemporaryDirectory() as d:
            tujuan = Path(d) / "hasil.mp4"
            for url in (
                "http://cdn.pixabay.com/video.mp4",
                "https://example.com/video.mp4",
                "https://cdn.pixabay.com.attacker.example/video.mp4",
            ):
                with self.subTest(url=url):
                    with self.assertRaises(ValueError):
                        unduh(url, tujuan)
                    self.assertFalse(tujuan.exists())

    def test_redirect_pixabay_ditolak_sebelum_request_lanjutan(self):
        handler = _PixabayRedirectHandler()
        request = urllib.request.Request("https://cdn.pixabay.com/video.mp4")
        with self.assertRaisesRegex(ValueError, "Redirect footage keluar"):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://169.254.169.254/latest/meta-data/",
            )

    def test_redirect_pixabay_ke_cdn_tepercaya_diizinkan(self):
        handler = _PixabayRedirectHandler()
        request = urllib.request.Request("https://cdn.pixabay.com/video.mp4")
        redirect = handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://cdn.pixabay.com/video-final.mp4",
        )
        self.assertEqual(redirect.full_url, "https://cdn.pixabay.com/video-final.mp4")

    def test_mixkit_menolak_license_url_http(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "assets" / "mixkit"
            folder.mkdir(parents=True)
            (folder / "klip.mp4").write_bytes(b"video")
            cfg = root / "mixkit.json"
            cfg.write_text(
                json.dumps({
                    "clips": [{
                        "id": "klip-1",
                        "kata_kunci": ["parent", "toddler"],
                        "file": "assets/mixkit/klip.mp4",
                        "url": "https://mixkit.co/item/1/",
                        "license_url": "http://mixkit.co/license/",
                        "pembuat": "Kreator",
                        "lisensi": "Mixkit Free License",
                        "commercial_use": True
                    }]
                }),
                encoding="utf-8",
            )
            with self.assertRaises(TanpaFootage):
                cari_klip(
                    "parent toddler",
                    kunci="",
                    fallback_path=cfg,
                    root=root,
                )

    def test_mixkit_menolak_restricted_license(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            folder = root / "assets" / "mixkit"
            folder.mkdir(parents=True)

            (folder / "klip.mp4").write_bytes(b"video")

            cfg = root / "mixkit.json"

            cfg.write_text(
                json.dumps({
                    "clips": [{
                        "id": "klip-1",
                        "kata_kunci": ["parent"],
                        "file": "assets/mixkit/klip.mp4",
                        "url": "https://mixkit.co/item/1/",
                        "pembuat": "Kreator",
                        "lisensi": "Restricted License",
                        "commercial_use": True
                    }]
                }),
                encoding="utf-8"
            )

            with self.assertRaises(TanpaFootage):
                cari_klip(
                    "parent",
                    kunci="",
                    fallback_path=cfg,
                    root=root
                )

    def test_ass(self):
        self.assertEqual(
            pecah_narasi("a b c d e f"),
            ["a b c d", "e f"]
        )

        self.assertEqual(
            pecah_narasi(""),
            []
        )

        ass = buat_ass([
            {
                "narasi": "Halo {bunda} \\N dunia yang indah sekali",
                "seg": 3.0
            }
        ])

        self.assertNotIn("{bunda}", ass)
        self.assertIn("Dialogue: 0,0:00:00.00", ass)

    def test_rantai_suara_cadangan(self):
        def mati(teks, path):
            raise TimeoutError()

        self.assertEqual(
            jalankan_rantai(
                [
                    ("a", mati),
                    ("b", lambda teks, path: Path(path).write_bytes(b"audio" * 64))
                ],
                "x",
                "y"
            ),
            "b"
        )

        with self.assertRaises(RuntimeError):
            jalankan_rantai(
                [("a", mati)],
                "x",
                "y"
            )

    @unittest.skipUnless(ADA_FFMPEG, "butuh ffmpeg dan ffprobe")
    def test_produksi_ujung_ke_ujung(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)

            sumber = d / "sumber.mp4"
            musik_asli = d / "musik.wav"

            # Membuat footage pengujian lokal.
            ff(
                "-f", "lavfi",
                "-i", "testsrc2=size=1280x720:rate=24",
                "-t", "2",
                "-pix_fmt", "yuv420p",
                str(sumber)
            )

            # Membuat musik pengujian lokal.
            ff(
                "-f", "lavfi",
                "-i", "sine=frequency=220:duration=40",
                str(musik_asli)
            )

            folder_musik = d / "musik"
            folder_musik.mkdir()

            shutil.copy(
                musik_asli,
                folder_musik / "m1.wav"
            )

            def tts(teks, path):
                durasi_suara = 0.3 * len(teks.split())

                ff(
                    "-f", "lavfi",
                    "-i",
                    f"sine=frequency=440:duration={durasi_suara:.2f}",
                    str(path)
                )

            skrip = {
                "id": "v1",
                "adegan": [
                    {
                        "narasi": "Balita belum pandai mengatur emosinya sendiri.",
                        "kata_kunci_visual": "toddler"
                    },
                    {
                        "narasi": "Temani dulu dengan tenang, lalu beri nama pada perasaannya.",
                        "kata_kunci_visual": "mother child"
                    }
                ]
            }

            nomor = [0]

            def cari(query, dipakai):
                nomor[0] += 1

                return {
                    "provider": "pixabay",
                    "id": str(nomor[0]),
                    "url": (
                        f"https://pixabay.com/videos/id-{nomor[0]}/"
                    ),
                    "pembuat": "Budi",
                    "file_url": "file-pengujian"
                }

            def unduh(url, tujuan):
                shutil.copy(sumber, tujuan)
                return tujuan

            lisensi = {
                "m1": {
                    "judul": "Lagu",
                    "lisensi": "CC0",
                    "atribusi": "",
                    "commercial_use": True,
                    "sumber_url": "https://example.com/license",
                    "berkas": "m1.wav"
                }
            }

            aktivitas = []
            hasil = produksi_video(
                skrip,
                d / "kerja",
                "m1",
                lisensi,
                cari,
                unduh,
                [("palsu", tts)],
                folder_musik=folder_musik,
                on_stage=lambda stage, state: aktivitas.append((stage, state))
            )
            self.assertEqual(aktivitas, [
                ("sutradara", "working"),
                ("pengisi_suara", "working"),
                ("sutradara", "idle"),
                ("pengisi_suara", "idle"),
                ("lisensi", "working"),
                ("lisensi", "idle"),
                ("editor", "working"),
                ("editor", "idle"),
            ])

            # Pemeriksaan lokasi dan keberadaan video.
            video = Path(hasil["video_path"])

            self.assertTrue(video.is_absolute())
            self.assertTrue(video.is_file())
            self.assertGreaterEqual(video.stat().st_size, 1024)

            # Pemeriksaan metadata video.
            info = probe(video)

            stream_video = next(
                s for s in info["streams"]
                if s["codec_type"] == "video"
            )

            self.assertEqual(
                (
                    stream_video["width"],
                    stream_video["height"]
                ),
                (1080, 1920)
            )

            self.assertTrue(
                any(
                    s["codec_type"] == "audio"
                    for s in info["streams"]
                )
            )

            # Pemeriksaan durasi.
            self.assertAlmostEqual(
                hasil["durasi"],
                0.3 * 7 + 0.3 * 10 + 0.7,
                delta=0.6
            )

            # Pemeriksaan kredit dan jejak footage.
            self.assertEqual(
                hasil["production"]["credits"],
                "Video: Pixabay, Budi"
            )

            self.assertEqual(
                [
                    c["id"]
                    for c in hasil["production"]["clips"]
                ],
                ["1", "2"]
            )

            # Pemeriksaan SHA-256 hasil video.
            hash_lokal = hashlib.sha256(
                video.read_bytes()
            ).hexdigest()

            self.assertEqual(
                hasil["video_sha256"],
                hash_lokal
            )

            self.assertEqual(
                len(hasil["video_sha256"]),
                64
            )

            # Menguji ekstraksi satu frame di folder sementara.
            frame = d / "frame.png"

            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss", "1",
                    "-i", str(video),
                    "-frames:v", "1",
                    str(frame)
                ],
                check=True
            )

            self.assertTrue(frame.is_file())
            self.assertGreater(frame.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
