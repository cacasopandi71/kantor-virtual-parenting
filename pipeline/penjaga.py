"""Penjaga Fakta dan Keamanan: menilai skrip dengan rubrik dan memicu tulis ulang.

Batas penting:
- Penilai LLM tidak membuka internet. Ia hanya menilai klaim terhadap RINGKASAN sumber yang
  ditulis manusia di config/sumber.json. Kualitas ringkasan itu menentukan kualitas penilaian.
- Skor LLM hanyalah penyaring. Pemeriksaan deterministik (periksa_skrip) tetap berlaku dan
  tinjauan pemilik kanal di Drive tetap penentu akhir.
- Sebaiknya penilai memakai rantai penyedia yang berbeda dari penulis (model menilai karyanya
  sendiri cenderung terlalu murah hati).
"""
import json
from .llm_router import RouterError
from .penulis import _json, tulis_skrip
from .production import KUNCI_QA, sha256_skrip
from .script_schema import CFG

VERDICT = {"didukung", "tidak_didukung", "tidak_jelas"}
SISTEM = """Anda Penjaga Fakta dan Keamanan kanal parenting berbahasa Indonesia. Nilai secara ketat dan jujur; lebih baik menolak daripada meloloskan.
Anda TIDAK bisa membuka internet: nilai klaim hanya terhadap ringkasan sumber yang diberikan.
Beri skor bulat 1 sampai 5 untuk:
- kehangatan: tidak menghakimi atau menakut-nakuti orang tua
- akurasi: isi sesuai ringkasan sumber, tidak melebih-lebihkan, tanpa klaim medis atau diagnosis
- kesesuaian_usia: isi dan saran cocok untuk usia anak yang disebut
Untuk setiap klaim (urut seperti di skrip) beri verdict: "didukung" bila ringkasan sumber jelas mendukung, "tidak_didukung" bila bertentangan atau melampaui sumber, "tidak_jelas" bila ringkasan tidak cukup.
Nilai satu klaim pada satu waktu; jangan menganggap klaim didukung hanya karena topiknya sejalan dengan sumber. Cocokkan usia, tindakan, dan rincian klaim dengan ringkasan sumber. Bila ringkasan hanya memberi konteks umum, verdict harus "tidak_jelas" untuk klaim yang lebih spesifik.
Untuk klaim tonggak CDC, gunakan hanya daftar usia yang tepat (2 tahun, 30 bulan, 3, 4, atau 5 tahun) dan jangan memindahkan kemampuan dari satu kelompok usia ke kelompok lain. CDC menyebut tonggak sebagai kemampuan yang dilakukan setidaknya 75% anak pada usia tersebut; jangan mengubahnya menjadi kewajiban atau diagnosis bagi setiap anak. Daftar CDC bukan pengganti skrining perkembangan tervalidasi.
Untuk klaim WHO tentang pengasuhan responsif, batasi pada kemampuan pengasuh mengamati, memahami, dan merespons sinyal anak secara tepat waktu; jangan menggunakannya untuk membuktikan tonggak usia atau hasil psikologis spesifik yang tidak tercantum.
Periksa apakah narasi memuat saran pengasuhan yang aman dan sesuai usia. Untuk perawatan gigi anak, utamakan pembiasaan dengan sikat berbulu lembut sesuai tahapnya dan pendampingan/pengawasan orang tua; jangan menganjurkan tindakan menggosok dengan kuat.
Jangan menghukum skrip hanya karena memakai bahasa sederhana atau contoh aktivitas; nilai bukti faktualnya. Klaim yang berulang/identik harus ditandai dalam catatan.
Panduan skor akurasi: 5 = semua fakta dan klaim tepat serta didukung; 4 = secara umum akurat dengan kekurangan kecil yang tidak mengubah makna; 3 = ada klaim penting yang kurang jelas atau generalisasi; 2 = beberapa klaim tidak jelas/tidak didukung atau ada saran faktual yang keliru; 1 = terdapat kesalahan serius atau banyak klaim menyesatkan.
Skor WAJIB berupa bilangan bulat 1, 2, 3, 4, atau 5 (jangan gunakan 0 dan jangan gunakan teks).
Field "klaim" WAJIB berupa array verdict dengan jumlah elemen TEPAT sama dengan jumlah klaim dalam skrip.
Jika skrip tidak memiliki klaim, keluarkan "klaim":[] (array kosong), bukan verdict contoh.
Field "catatan" wajib berupa array string; boleh [] jika tidak ada catatan.
Keluarkan HANYA satu objek JSON valid tanpa markdown atau teks lain.
Contoh untuk skrip TANPA klaim:
{"kehangatan":4,"akurasi":5,"kesesuaian_usia":4,"klaim":[],"catatan":[]}"""


class SkripDitolak(Exception):
    def __init__(self, masalah, riwayat):
        super().__init__("skrip ditolak Penjaga: " + "; ".join(masalah))
        self.masalah, self.riwayat = masalah, riwayat


def _klaim(skrip):
    return [k for a in skrip["adegan"] for k in a.get("klaim") or []]


def nilai_skrip(router, skrip, sumber):
    """Mengembalikan (hasil, penyedia). hasil: skor 1-5, verdict per klaim, catatan."""
    ring = {s["id"]: s["ringkasan"] for s in sumber}
    klaim = _klaim(skrip)
    baris = [f"Judul: {skrip['judul']}", f"Pilar: {skrip['pilar']}", f"Usia anak: {skrip['usia']}", "Narasi:"]
    baris += [f"{i + 1}. {a['narasi']}" for i, a in enumerate(skrip["adegan"])]
    baris.append("Klaim:")
    baris += [f"{i + 1}. {k['teks']} [sumber {k['sumber_id']}: {ring.get(k['sumber_id'], '?')}]" for i, k in enumerate(klaim)]
    baris.append("Rujukan profesional: " + str(skrip.get("rujukan_profesional")))
    hasil = {}

    def valid(teks):
        try:
            h = _json(teks)
        except ValueError:
            return False
        if not isinstance(h, dict):
            return False
        for k in KUNCI_QA:
            if type(h.get(k)) is not int or not 1 <= h[k] <= 5:
                return False
        v = h.get("klaim")
        if not (isinstance(v, list) and len(v) == len(klaim) and all(x in VERDICT for x in v)):
            return False
        h["catatan"] = [str(c) for c in h.get("catatan") or []][:6]
        hasil.update(h)
        return True

    _, penyedia = router.tanya("\n".join(baris), SISTEM, valid)
    return hasil, penyedia


def masalah_qa(hasil, ambang):
    m = [f"{k} {hasil[k]} di bawah ambang {ambang}" for k in KUNCI_QA if hasil[k] < ambang]
    m += [f"klaim {i + 1} {v.replace('_', ' ')}" for i, v in enumerate(hasil["klaim"]) if v != "didukung"]
    return m + [f"saran: {c}" for c in hasil["catatan"]] if m else []


def jaga_skrip(router_penulis, router_penilai, id_skrip, topik, pilar, usia, sumber,
               ambang=None, maks_tulis_ulang=None):
    """Tulis, nilai, tulis ulang bila perlu. Mengembalikan dict siap diisikan ke manifes
    (production.qa, production.script_sha256) atau melempar SkripDitolak."""
    ambang = ambang or CFG["qa"]["ambang_minimum"]
    maks = CFG["qa"]["maks_tulis_ulang"] if maks_tulis_ulang is None else maks_tulis_ulang
    umpan, riwayat = "", []
    for putaran in range(maks + 1):
        skrip, p_penulis = tulis_skrip(router_penulis, id_skrip, topik, pilar, usia, sumber, umpan_awal=umpan)
        hasil, p_penilai = nilai_skrip(router_penilai, skrip, sumber)
        m = masalah_qa(hasil, ambang)
        riwayat.append({"putaran": putaran + 1, "masalah": m})
        if not m:
            return {"skrip": skrip, "script_sha256": sha256_skrip(skrip),
                    "qa": {k: hasil[k] for k in KUNCI_QA}, "catatan": hasil["catatan"],
                    "penulis": p_penulis, "penilai": p_penilai, "riwayat": riwayat}
        umpan = "- " + "\n- ".join(m)
    raise SkripDitolak(m, riwayat)


if __name__ == "__main__":  # python -m pipeline.penjaga "topik" pilar "usia"
    import sys
    from pathlib import Path
    from .llm_router import Router
    from .providers import bangun_rantai
    topik, pilar, usia = sys.argv[1:4]
    root = Path(__file__).resolve().parent.parent
    sumber = json.loads((root / "config/sumber.json").read_text(encoding="utf-8"))
    rantai = bangun_rantai()
    penilai = rantai[::-1] if len(rantai) > 1 else rantai  # penilai memulai dari penyedia lain bila ada
    r = jaga_skrip(Router(rantai, root / ".cache/llm"), Router(penilai, root / ".cache/llm"),
                   "uji-lokal", topik, pilar, usia, sumber)
    print(json.dumps(r, ensure_ascii=False, indent=2))
