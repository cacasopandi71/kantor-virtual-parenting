"""Penulis Skrip. Sumber fakta HANYA boleh diambil dari daftar sumber yang sudah dipilih manusia
(config/sumber.json). URL buatan LLM dibuang dan diganti entri daftar berdasarkan id, sehingga
model tidak bisa mengarang rujukan. Hasil diperiksa periksa_skrip dan ditulis ulang bila gagal."""
import json, re
from .llm_router import Router, RouterError
from .script_schema import CFG, periksa_skrip

SISTEM = """Anda Penulis Skrip kanal parenting berbahasa Indonesia untuk YouTube Shorts.
Nada hangat, tidak menyalahkan orang tua, narasi total maksimal {maks} kata.
Aturan wajib:
1. Tidak ada klaim medis atau diagnosis. Untuk kasus serius, arahkan ke dokter atau psikolog lewat "rujukan_profesional".
2. Setiap fakta perkembangan anak masuk ke "klaim" dengan "sumber_id" yang diambil HANYA dari daftar sumber yang diberikan. Jangan membuat sumber atau URL baru.
3. Setiap klaim harus berupa satu fakta yang spesifik, jelas, dapat diperiksa, dan benar-benar didukung oleh ringkasan sumber yang ditempelkan. Jangan mengubah saran umum menjadi kepastian ilmiah atau klaim sebab-akibat.
4. Jangan mengulang klaim yang sama pada adegan berbeda. Setiap klaim harus menyumbang informasi baru; hindari dua klaim yang hanya berbeda susunan kata.
5. Jangan mencantumkan fakta perkembangan dalam narasi jika tidak ada klaim yang sesuai dan bersumber.
6. Cocokkan fakta dengan rentang usia yang tertulis pada sumber. Jangan mengarang angka, batas usia, atau tonggak perkembangan.
7. Untuk anak usia 2-5 tahun, jelaskan bahwa tonggak perkembangan adalah panduan, bukan target wajib setiap anak. Hindari membandingkan atau memberi label pada anak.
8. Untuk perawatan diri seperti menyikat gigi, gunakan bahasa lembut dan tekankan pendampingan orang tua; jangan menyuruh anak menggosok gigi dengan kuat atau mengklaim anak sudah sepenuhnya mandiri.
Keluarkan HANYA satu objek JSON tanpa teks lain, bentuk:
{{"judul": "", "hook": "", "usia": "", "rujukan_profesional": "",
  "adegan": [{{"narasi": "", "kata_kunci_visual": "bahasa Inggris, 2-4 kata",
              "klaim": [{{"teks": "", "sumber_id": ""}}]}}]}}"""


def _json(teks):
    t = re.sub(r"^```(?:json)?|```$", "", teks.strip(), flags=re.M).strip()
    a, b = t.find("{"), t.rfind("}")
    return json.loads(t[a:b + 1])



# Stopwords ringan untuk membandingkan inti klaim tanpa menganggap topik yang sama
# sebagai duplikasi. Ambang konservatif mengurangi false positive.
_STOP_KLAIM = {
    "anak", "pada", "usia", "yang", "dan", "dapat", "bisa", "mulai",
    "dalam", "untuk", "dengan", "saat", "ketika", "atau", "adalah",
    "ini", "itu", "sebuah", "lebih", "dari", "ke", "di", "oleh",
    "sebagai", "juga", "serta", "mereka", "orang", "tua", "agar",
    "akan", "telah", "sudah", "belum", "mulai", "membantu"
}


def _token_klaim(teks):
    """Ambil kata bermakna untuk mendeteksi klaim berulang dengan parafrasa ringan."""
    return {
        token for token in re.findall(r"[a-z0-9]+", str(teks).lower())
        if len(token) > 2 and token not in _STOP_KLAIM
    }


def _pasangan_klaim_berulang(klaim):
    """Kembalikan pasangan indeks klaim yang identik atau hampir identik.

    Pemeriksaan semantik ini sengaja konservatif: sedikitnya empat kata inti
    harus bertumpang tindih dan minimal 86% kata pada klaim yang lebih pendek
    harus muncul pada klaim lainnya.
    """
    pasangan = []
    normal = [
        re.sub(r"[^a-z0-9]+", " ", str(teks).lower()).strip()
        for teks in klaim
    ]
    token = [_token_klaim(teks) for teks in klaim]
    for i in range(len(klaim)):
        for j in range(i + 1, len(klaim)):
            if not normal[i] or not normal[j]:
                continue
            if normal[i] == normal[j]:
                pasangan.append((i, j))
                continue
            if len(token[i]) < 4 or len(token[j]) < 4:
                continue
            overlap = len(token[i] & token[j]) / min(len(token[i]), len(token[j]))
            if overlap >= 0.86:
                pasangan.append((i, j))
    return pasangan


def tulis_skrip(router, id_skrip, topik, pilar, usia, sumber, maks_percobaan=3, umpan_awal=""):
    """Mengembalikan (skrip, penyedia). Gagal dengan RouterError jika tetap tidak lolos."""
    daftar = {s["id"]: s for s in sumber}
    sistem = SISTEM.format(maks=CFG["skrip"]["maks_kata"])
    ringkas = "\n".join(f'- {s["id"]} ({s["lembaga"]}): {s["ringkasan"]}' for s in sumber)
    masalah, hasil = [], {}

    def valid(teks):
        masalah.clear()
        try:
            s = _json(teks)
        except ValueError:
            masalah.append("keluaran bukan JSON yang sah")
            return False
        if not isinstance(s, dict):
            masalah.append("keluaran harus objek JSON")
            return False
        s.update(id=id_skrip, pilar=pilar)
        dipakai = {k.get("sumber_id") for a in s.get("adegan") or [] if isinstance(a, dict)
                   for k in a.get("klaim") or [] if isinstance(k, dict)}
        s["sumber"] = [{k: daftar[i][k] for k in ("id", "lembaga", "url")} for i in dipakai if i in daftar]
        masalah.extend(periksa_skrip(s))
        klaim = [
            k.get("teks", "") for a in s.get("adegan") or []
            if isinstance(a, dict) for k in a.get("klaim") or []
            if isinstance(k, dict)
        ]
        berulang = _pasangan_klaim_berulang(klaim)
        if berulang:
            nomor = ", ".join(f"{i + 1} dan {j + 1}" for i, j in berulang)
            masalah.append(
                "klaim duplikat atau parafrasa terlalu mirip pada nomor "
                + nomor
                + "; setiap klaim harus menyumbang fakta berbeda"
            )
        hasil["s"] = s
        return not masalah

    dasar = ("\n\nCatatan perbaikan dari penilai:\n" + umpan_awal) if umpan_awal else ""
    umpan = dasar
    for _ in range(maks_percobaan):
        prompt = f"Topik: {topik}\nPilar: {pilar}\nUsia anak: {usia}\nSumber yang boleh dipakai:\n{ringkas}{umpan}"
        try:
            _, penyedia = router.tanya(prompt, sistem, valid)
            return hasil["s"], penyedia
        except RouterError as e:
            umpan = dasar + "\n\nPerbaiki masalah berikut dari percobaan sebelumnya:\n- " + "\n- ".join(masalah or ["tidak diketahui"])
            galat = e
    raise galat


if __name__ == "__main__":  # python -m pipeline.penulis "topik" pilar "usia"
    import sys
    from pathlib import Path
    from .providers import bangun_rantai
    topik, pilar, usia = sys.argv[1:4]
    root = Path(__file__).resolve().parent.parent
    sumber = json.loads((root / "config/sumber.json").read_text(encoding="utf-8"))
    r = Router(bangun_rantai(), root / ".cache/llm")
    skrip, penyedia = tulis_skrip(r, "uji-lokal", topik, pilar, usia, sumber)
    print(json.dumps(skrip, ensure_ascii=False, indent=2), file=sys.stdout)
    print("penyedia:", penyedia, file=sys.stderr)
