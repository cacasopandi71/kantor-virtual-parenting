"""Blok `production` pada manifes: jejak produksi yang wajib ada sebelum video masuk review.
status_tool.py tidak menolak bidang tambahan dan tidak menerbitkannya ke status.json."""
import hashlib, json

TAHAP_REVIEW = ("arsip", "ceo", "publisher", "analis")
KUNCI_QA = ("kehangatan", "akurasi", "kesesuaian_usia")


def sha256_berkas(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def periksa_produksi(m, ambang=4):
    """Mengembalikan daftar masalah untuk manifes yang sudah mencapai tahap review."""
    if m.get("stage") not in TAHAP_REVIEW:
        return []
    p, pr = [], m.get("production") or {}
    for k in ("script_sha256", "llm_provider", "tts_provider", "music_id", "credits"):
        if not pr.get(k):
            p.append(f"production.{k} wajib")
    klip = pr.get("clips") or []
    if not klip:
        p.append("production.clips wajib berisi jejak klip")
    for c in klip:
        if not all(c.get(k) for k in ("provider", "id", "url")):
            p.append("production.clips: tiap klip butuh provider, id, url")
            break
    qa = pr.get("qa") or {}
    for k in KUNCI_QA:
        v = qa.get(k)
        if type(v) not in (int, float) or not 1 <= v <= 5:
            p.append(f"production.qa.{k} harus 1 sampai 5")
        elif v < ambang:
            p.append(f"production.qa.{k} {v} di bawah ambang {ambang}")
    return p


def sha256_skrip(skrip):
    """Checksum skrip yang kanonik (urutan kunci tetap) untuk production.script_sha256."""
    return hashlib.sha256(json.dumps(skrip, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
