"""Router LLM: rantai cadangan, cache hasil, dan catatan penyedia. Tanpa jaringan di sini;
tiap penyedia adalah fungsi (sistem, prompt) -> teks yang Anda sambungkan sendiri."""
import hashlib, json
from pathlib import Path


class RouterError(Exception):
    def __init__(self, percobaan):
        super().__init__("semua penyedia gagal: " + "; ".join(f"{a['penyedia']}: {a['galat']}" for a in percobaan))
        self.percobaan = percobaan


class Router:
    def __init__(self, rantai, cache_dir):
        self.rantai, self.cache = list(rantai), Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)

    def tanya(self, prompt, sistem="", valid=None):
        """Mengembalikan (teks, nama_penyedia). Hasil yang gagal `valid` tidak disimpan di cache."""
        kunci = hashlib.sha256(json.dumps([sistem, prompt], ensure_ascii=False).encode()).hexdigest()
        f = self.cache / f"{kunci}.json"
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            if valid is None or valid(d["teks"]):
                return d["teks"], d["penyedia"] + " (cache)"
        percobaan = []
        for nama, fn in self.rantai:
            try:
                teks = fn(sistem, prompt)
                if valid is not None and not valid(teks):
                    percobaan.append({"penyedia": nama, "galat": "keluaran tidak lolos pemeriksaan"})
                    continue
            except Exception as e:  # kuota, timeout, kunci kosong: lanjut ke cadangan
                percobaan.append({"penyedia": nama, "galat": type(e).__name__})
                continue
            f.write_text(json.dumps({"penyedia": nama, "teks": teks}, ensure_ascii=False), encoding="utf-8")
            return teks, nama
        raise RouterError(percobaan)
