"""Membuat kredit deskripsi dari jejak klip dan musik. Gagal jika jejak tidak lengkap."""
from urllib.parse import urlparse

HOST = {"pexels": "pexels.com", "pixabay": "pixabay.com", "mixkit": "mixkit.co"}


def _ok(url, dom):
    u = urlparse(url) if isinstance(url, str) else None
    h = (u.hostname or "") if u else ""
    return bool(u) and u.scheme == "https" and (h == dom or h.endswith("." + dom))


def bangun_kredit(klip, musik_id, lisensi):
    """klip: [{provider,id,url,pembuat}]; lisensi: isi licenses.json {id: {judul,lisensi,atribusi}}."""
    if not klip:
        raise ValueError("daftar klip kosong")
    baris, pembuat = [], []
    for k in klip:
        prov = k.get("provider")
        if prov not in HOST:
            raise ValueError(f"klip {k.get('id')}: provider {prov!r} tidak dikenal")
        if not k.get("id") or not _ok(k.get("url"), HOST[prov]):
            raise ValueError(f"klip {k.get('id')}: id atau url sumber tidak sah")
        if not k.get("pembuat"):
            raise ValueError(f"klip {k['id']}: nama pembuat wajib dicatat")
        pembuat.append((prov.capitalize(), k["pembuat"]))
    for prov, nama in dict.fromkeys(pembuat):
        baris.append(f"Video: {prov}, {nama}")
    m = lisensi.get(musik_id)
    if not m or not m.get("lisensi"):
        raise ValueError(f"musik {musik_id!r} tidak ada di licenses.json")
    if any("GANTI" in str(m.get(k, "")).upper() for k in ("judul", "berkas", "lisensi", "sumber_url")):
        raise ValueError(f"musik {musik_id!r}: metadata masih berisi placeholder")
    if m.get("commercial_use") is not True:
        raise ValueError(f"musik {musik_id!r}: commercial_use harus secara eksplisit true")
    sumber_musik = m.get("sumber_url", "")
    u = urlparse(sumber_musik) if isinstance(sumber_musik, str) else None
    if not u or u.scheme != "https" or not u.hostname:
        raise ValueError(f"musik {musik_id!r}: sumber_url HTTPS wajib dicatat")
    if not m.get("judul"):
        raise ValueError(f"musik {musik_id!r}: judul wajib dicatat")
    if m.get("atribusi"):
        baris.append(f"Musik: {m['judul']} ({m['atribusi']})")
    return "\n".join(baris)
