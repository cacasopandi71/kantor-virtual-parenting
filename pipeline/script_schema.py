"""Pemeriksa skrip video (JSON). Hanya memeriksa struktur, sumber, dan kata terlarang.
Tidak membuktikan klaim itu benar: Penjaga Fakta tetap harus membuka sumbernya,
dan pemilik kanal tetap meninjau.

Bentuk skrip:
{"id","pilar","usia","judul","hook","rujukan_profesional",
 "sumber":[{"id","lembaga","url"}],
 "adegan":[{"narasi","kata_kunci_visual","klaim":[{"teks","sumber_id"}]}]}
"""
import json, re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config/pipeline.json").read_text(encoding="utf-8"))
TERLARANG = re.compile(
    r"\b(mendiagnosis|didiagnosis|diagnosis pasti|pasti autis|pasti adhd|menyembuhkan|"
    r"mengobati|obat ampuh|dijamin sembuh|tanpa perlu ke dokter)\b", re.I)


def _host_ok(url, domains):
    u = urlparse(url) if isinstance(url, str) else None
    h = (u.hostname or "") if u else ""
    return bool(u) and u.scheme == "https" and any(h == d or h.endswith("." + d) for d in domains)


def periksa_skrip(s):
    """Mengembalikan daftar masalah. Daftar kosong berarti lolos pemeriksaan struktur."""
    p = []
    if not isinstance(s, dict):
        return ["skrip harus objek"]
    for k in ("id", "judul", "hook", "usia"):
        if not (isinstance(s.get(k), str) and s[k].strip()):
            p.append(f"{k} wajib diisi")
    pilar = s.get("pilar")
    if pilar not in CFG["pilar"]:
        p.append(f"pilar {pilar!r} tidak dikenal")
    adegan = s.get("adegan")
    if not (isinstance(adegan, list) and adegan):
        return p + ["adegan wajib berisi minimal satu"]
    sumber = {}
    for x in s.get("sumber") or []:
        sid, lem, url = x.get("id"), x.get("lembaga"), x.get("url")
        if lem not in CFG["sumber_fakta"]:
            p.append(f"sumber {sid}: lembaga {lem!r} bukan IDAI/WHO/CDC")
        elif not _host_ok(url, CFG["sumber_fakta"][lem]):
            p.append(f"sumber {sid}: url tidak cocok dengan domain resmi {lem}")
        sumber[sid] = x
    kata, klaim_n = 0, 0
    for i, a in enumerate(adegan):
        n = a.get("narasi") if isinstance(a, dict) else None
        if not (isinstance(n, str) and n.strip()):
            p.append(f"adegan[{i}].narasi wajib diisi")
            continue
        kata += len(n.split())
        if TERLARANG.search(n):
            p.append(f"adegan[{i}]: memuat klaim medis/diagnosis")
        if not a.get("kata_kunci_visual"):
            p.append(f"adegan[{i}].kata_kunci_visual wajib diisi")
        for k in a.get("klaim") or []:
            klaim_n += 1
            if k.get("sumber_id") not in sumber:
                p.append(f"adegan[{i}]: klaim tanpa sumber yang terdaftar")
    if kata > CFG["skrip"]["maks_kata"]:
        p.append(f"narasi {kata} kata, melebihi batas {CFG['skrip']['maks_kata']}")
    if pilar in CFG["skrip"]["pilar_wajib_sumber"]:
        if klaim_n == 0:
            p.append("pilar ini wajib punya klaim bersumber")
        if not (isinstance(s.get("rujukan_profesional"), str) and s["rujukan_profesional"].strip()):
            p.append("rujukan_profesional (arahkan ke dokter/psikolog) wajib diisi")
    return p
