import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.editor import buat_ass, pecah_narasi
from pipeline.produksi import produksi_video
from pipeline.suara import jalankan_rantai
from pipeline.sutradara import TanpaFootage, cari_klip

ADA_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")
HASIL = {"hits": [
    {"id": 1, "pageURL": "https://pixabay.com/videos/id-1/", "duration": 10, "user": "Budi",
     "videos": {"large": {"width": 1920, "height": 1080, "url": "https://cdn.pixabay.com/v1.mp4"},
                "medium": {"width": 1080, "height": 1920, "url": "https://cdn.pixabay.com/v1-potret.mp4"}}},
    {"id": 2, "pageURL": "https://pixabay.com/videos/id-2/", "duration": 8, "user": "Sari",
     "videos": {"large": {"width": 1920, "height": 1080, "url": "https://cdn.pixabay.com/v2.mp4"}}}]}


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *a], check=True)


class T(unittest.TestCase):
    def test_cari_pixabay_prioritaskan_potret_dan_hindari_ulang(self):
        with tempfile.TemporaryDirectory() as d:
            panggilan = []
            def fake(url, header):
                panggilan.append(url)
                return HASIL
            k = cari_klip("toddler", ambil_json=fake, kunci="k", cache_dir=d, fallback_path=f"{d}/kosong.json")
            self.assertEqual((k["id"], k["pembuat"], k["url"], k["provider"]),
                             ("1", "Budi", "https://pixabay.com/videos/id-1/", "pixabay"))
            self.assertEqual(k["orientasi_sumber"], "potret")
            k2 = cari_klip("toddler", ["1"], ambil_json=fake, kunci="k", cache_dir=d,
                           fallback_path=f"{d}/kosong.json")
            self.assertEqual(k2["id"], "2")
            self.assertEqual(len(panggilan), 1, "hasil pencarian harus memakai cache 24 jam")
            with self.assertRaises(TanpaFootage):
                cari_klip("toddler", ["1", "2"], ambil_json=fake, kunci="k", cache_dir=d,
                          fallback_path=f"{d}/kosong.json")

    def test_mixkit_manual_hanya_free_license_dan_file_lokal(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); folder = root / "assets" / "mixkit"; folder.mkdir(parents=True)
            (folder / "klip.mp4").write_bytes(b"video")
            cfg = root / "mixkit.json"
            cfg.write_text(json.dumps({"clips": [{"id": "klip-1", "kata_kunci": ["parent", "toddler"],
                "file": "assets/mixkit/klip.mp4", "url": "https://mixkit.co/free-stock-video/example/",
                "pembuat": "Kreator", "lisensi": "Mixkit Free License", "commercial_use": True}]}), encoding="utf-8")
            k = cari_klip("parent toddler", kunci="", fallback_path=cfg, root=root)
            self.assertEqual(k["provider"], "mixkit")
            self.assertEqual(k["id"], "mixkit:klip-1")
            tujuan = root / "hasil.mp4"
            from pipeline.sutradara import unduh
            unduh(k["file_url"], tujuan)
            self.assertEqual(tujuan.read_bytes(), b"video")

    def test_mixkit_menolak_restricted_license(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); folder = root / "assets" / "mixkit"; folder.mkdir(parents=True)
            (folder / "klip.mp4").write_bytes(b"video")
            cfg = root / "mixkit.json"
            cfg.write_text(json.dumps({"clips": [{"id": "klip-1", "kata_kunci": ["parent"],
                "file": "assets/mixkit/klip.mp4", "url": "https://mixkit.co/item/1/",
                "pembuat": "Kreator", "lisensi": "Restricted License", "commercial_use": True}]}), encoding="utf-8")
            with self.assertRaises(TanpaFootage):
                cari_klip("parent", kunci="", fallback_path=cfg, root=root)

    def test_ass(self):
        self.assertEqual(pecah_narasi("a b c d e f"), ["a b c d", "e f"])
        ass = buat_ass([{"narasi": "Halo {bunda} \\N dunia yang indah sekali", "seg": 3.0}])
        self.assertNotIn("{bunda}", ass)
        self.assertIn("Dialogue: 0,0:00:00.00", ass)

    def test_rantai_suara_cadangan(self):
        def mati(t, p): raise TimeoutError()
        self.assertEqual(jalankan_rantai([("a", mati), ("b", lambda t, p: None)], "x", "y"), "b")
        with self.assertRaises(RuntimeError):
            jalankan_rantai([("a", mati)], "x", "y")

    @unittest.skipUnless(ADA_FFMPEG, "butuh ffmpeg")
    def test_produksi_ujung_ke_ujung(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24", "-t", "2", "-pix_fmt", "yuv420p", str(d / "sumber.mp4"))
            ff("-f", "lavfi", "-i", "sine=frequency=220:duration=40", str(d / "musik.wav"))
            (d / "musik").mkdir(); shutil.copy(d / "musik.wav", d / "musik/m1.wav")

            def tts(teks, path):  # suara palsu: 0,3 detik per kata
                ff("-f", "lavfi", "-i", f"sine=frequency=440:duration={0.3 * len(teks.split()):.2f}", str(path))
            skrip = {"id": "v1", "adegan": [
                {"narasi": "Balita belum pandai mengatur emosinya sendiri.", "kata_kunci_visual": "toddler"},
                {"narasi": "Temani dulu dengan tenang, lalu beri nama pada perasaannya.", "kata_kunci_visual": "mother child"}]}
            n = [0]
            def cari(q, dipakai):
                n[0] += 1
                return {"provider": "pixabay", "id": str(n[0]), "url": f"https://pixabay.com/videos/id-{n[0]}/",
                        "pembuat": "Budi", "file_url": "x"}
            def unduh(u, p): shutil.copy(d / "sumber.mp4", p); return p
            lis = {"m1": {"judul": "Lagu", "lisensi": "CC0", "atribusi": "", "commercial_use": True, "sumber_url": "https://example.com/license", "berkas": "m1.wav"}}
            r = produksi_video(skrip, d / "kerja", "m1", lis, cari, unduh, [("palsu", tts)], folder_musik=d / "musik")
            from pipeline.editor import probe
            info = probe(r["video_path"])
            v = next(s for s in info["streams"] if s["codec_type"] == "video")
            self.assertEqual((v["width"], v["height"]), (1080, 1920))
            self.assertTrue(any(s["codec_type"] == "audio" for s in info["streams"]))
            self.assertAlmostEqual(r["durasi"], 0.3 * 7 + 0.3 * 10 + 0.7, delta=0.6)
            self.assertEqual(r["production"]["credits"], "Video: Pixabay, Budi")
            self.assertEqual([c["id"] for c in r["production"]["clips"]], ["1", "2"])
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", r["video_path"], "-frames:v", "1", "/tmp/frame.png"], check=True)


if __name__ == "__main__":
    unittest.main()
