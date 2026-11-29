"""Sutradara Visual: mencari klip Pexels per adegan dan mencatat ID, URL halaman, serta pembuat.
Jaringan disuntikkan (ambil_json, unduh) agar bisa diuji tanpa internet."""
import json, os, urllib.parse, urllib.request

H_MIN = 1920
API = "https://api.pexels.com/videos/search"


class TanpaFootage(Exception):
    """Tidak ada klip layak. Pemanggil beralih ke cadangan (Pixabay atau ilustrasi AI) atau menandai error."""


def _ambil_json(url, header):
    req = urllib.request.Request(url, headers=header)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pilih_berkas(video):
    """Pilih berkas mp4 potret; utamakan tinggi minimal 1920 (tanpa upscale) yang paling kecil, bila tidak ada ambil yang terbesar."""
    mp4 = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4"
           and f.get("link") and (f.get("height") or 0) > (f.get("width") or 0)]
    bagus = sorted((f for f in mp4 if f["height"] >= H_MIN), key=lambda f: f["height"])
    return bagus[0] if bagus else (max(mp4, key=lambda f: f["height"]) if mp4 else None)


def cari_klip(kata_kunci, dipakai=(), ambil_json=_ambil_json, kunci=None, min_durasi=3):
    kunci = kunci or os.environ.get("PEXELS_API_KEY")
    if not kunci:
        raise TanpaFootage("PEXELS_API_KEY belum diisi")
    q = urllib.parse.urlencode({"query": kata_kunci, "orientation": "portrait", "per_page": 15})
    for v in ambil_json(f"{API}?{q}", {"Authorization": kunci, "User-Agent": "kantor-virtual"}).get("videos", []):
        f = pilih_berkas(v)
        if f and str(v.get("id")) not in {str(x) for x in dipakai} and (v.get("duration") or 0) >= min_durasi:
            return {"provider": "pexels", "id": str(v["id"]), "url": v.get("url"),
                    "pembuat": (v.get("user") or {}).get("name"), "file_url": f["link"]}
    raise TanpaFootage(f"tidak ada klip untuk {kata_kunci!r}")


def unduh(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": "kantor-virtual"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return path
