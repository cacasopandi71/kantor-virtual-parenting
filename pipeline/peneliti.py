"""Peneliti konten. Hanya memakai katalog sumber yang sudah dikurasi manusia.
LLM boleh merangkum sudut bahasan, tetapi tidak boleh membuat URL atau sumber baru.
"""
import re
import json
from urllib.parse import urlparse
from .penulis import _json
from .llm_router import RouterError
from .script_schema import CFG

SISTEM = """Anda adalah Peneliti kanal YouTube Shorts parenting berbahasa Indonesia.
Gunakan HANYA katalog sumber yang diberikan. Anda tidak dapat membuka internet; jangan mengaku telah
memverifikasi isi halaman. Jangan membuat fakta, URL, kutipan, atau sumber baru. Bedakan ide aktivitas
umum dari klaim perkembangan/kesehatan. Hindari diagnosis dan klaim medis. Untuk kasus serius,
rekomendasikan konsultasi dokter anak atau psikolog.
Keluarkan hanya JSON: {\"topik\":\"...\",\"pilar\":\"...\",\"usia\":\"...\",\"sudut_bahasan\":\"...\",\"poin_berdasar_sumber\":[{\"teks\":\"...\",\"sumber_id\":\"...\"}],\"hal_yang_harus_dihindari\":[\"...\"],\"kata_kunci_visual\":[\"...\"]}"""


class RisetDitolak(Exception):
    pass


def _sumber_siapsaji(sumber):
    if not isinstance(sumber, list) or not sumber:
        raise RisetDitolak("config/sumber.json harus berisi daftar sumber terkurasi")
    seen = set()
    for s in sumber:
        if not isinstance(s, dict) or not all(isinstance(s.get(k), str) and s[k].strip() for k in ("id", "lembaga", "url", "ringkasan")):
            raise RisetDitolak("setiap sumber wajib memiliki id, lembaga, url, dan ringkasan non-kosong")
        if s["id"] in seen:
            raise RisetDitolak(f"id sumber ganda: {s['id']}")
        seen.add(s["id"])
        if re.search(
            r"(?<![A-Z])GANTI(?![A-Z])",
            (str(s.get("url", "")) + " " + str(s.get("ringkasan", ""))).upper()
        ):
            raise RisetDitolak(f"sumber {s['id']} masih berisi placeholder")
        domains = CFG["sumber_fakta"].get(s["lembaga"])
        u = urlparse(s["url"])
        if not domains or u.scheme != "https" or not any(u.hostname == d or (u.hostname or "").endswith("." + d) for d in domains):
            raise RisetDitolak(f"URL sumber {s['id']} bukan domain resmi yang diizinkan untuk {s['lembaga']}")
    return sumber


def teliti(router, sumber, topik="", pilar="", usia="2-5 tahun", judul_sebelumnya=()):
    sumber = _sumber_siapsaji(sumber)
    ids = {s["id"] for s in sumber}
    if pilar and pilar not in CFG["pilar"]:
        raise RisetDitolak(f"pilar tidak dikenal: {pilar}")
    katalog = "\n".join(f"- id={s['id']} | lembaga={s['lembaga']} | URL={s['url']} | ringkasan={s['ringkasan']}" for s in sumber)
    sebelumnya = "\n".join(f"- {x}" for x in judul_sebelumnya) or "(belum ada)"
    prompt = (f"Topik yang diminta: {topik or 'Pilih satu topik yang bermanfaat dan spesifik'}\n"
              f"Pilar yang diminta: {pilar or 'Pilih salah satu pilar yang tersedia'}\n"
              f"Pilar tersedia: {', '.join(CFG['pilar'])}\nUsia sasaran: {usia}\n"
              f"Judul yang sudah pernah diproduksi (hindari kemiripan):\n{sebelumnya}\n"
              f"Katalog sumber yang boleh dipakai:\n{katalog}\n"
              "Buat research brief singkat. Jika topik tidak membutuhkan klaim perkembangan, poin bersumber boleh kosong. "
              "Jika membuat poin faktual, setiap sumber_id harus berasal dari katalog.")
    hasil = {}

    def valid(teks):
        try:
            d = _json(teks)
        except (ValueError, TypeError):
            return False
        if not isinstance(d, dict):
            return False
        if not all(isinstance(d.get(k), str) and d[k].strip() for k in ("topik", "pilar", "usia", "sudut_bahasan")):
            return False
        if d["pilar"] not in CFG["pilar"] or (pilar and d["pilar"] != pilar):
            return False
        points = d.get("poin_berdasar_sumber")
        if not isinstance(points, list):
            return False
        if any(not isinstance(p, dict) or not p.get("teks") or p.get("sumber_id") not in ids for p in points):
            return False
        if not isinstance(d.get("hal_yang_harus_dihindari", []), list):
            return False
        if not isinstance(d.get("kata_kunci_visual", []), list):
            return False
        hasil.update(d)
        return True

    try:
        _, provider = router.tanya(prompt, SISTEM, valid)
    except RouterError as e:
        raise RisetDitolak(str(e)) from e
    hasil["sumber_terpakai"] = [s for s in sumber if s["id"] in {p["sumber_id"] for p in hasil["poin_berdasar_sumber"]}]
    hasil["penyedia"] = provider
    return hasil
