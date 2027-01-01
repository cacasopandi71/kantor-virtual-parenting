"""Sutradara Visual: Pixabay API sebagai sumber utama dan Mixkit lokal sebagai cadangan manual.

Hasil pencarian Pixabay di-cache 24 jam sesuai dokumentasi resmi. Mixkit hanya dipakai
jika metadata lokal menyatakan Free License dan file sudah diunduh/diperiksa manusia.
"""
import hashlib
import json
import os
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .footage_queries import perluas_query_visual

API = "https://pixabay.com/api/videos/"
CACHE_TTL = 24 * 60 * 60


class TanpaFootage(Exception):
    """Tidak ada klip layak dari Pixabay maupun katalog Mixkit manual."""


def _ambil_json(url, header=None):
    req = urllib.request.Request(url, headers=header or {"User-Agent": "kantor-virtual-parenting/8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _cache_file(kata_kunci, cache_dir):
    # API key tidak dimasukkan ke nama cache maupun isi metadata cache.
    identitas = json.dumps({"q": kata_kunci, "lang": "en", "safesearch": "true",
                            "order": "popular", "per_page": 20}, sort_keys=True)
    digest = hashlib.sha256(identitas.encode("utf-8")).hexdigest()
    return Path(cache_dir) / f"pixabay-{digest}.json"


def _cari_pixabay(kata_kunci, dipakai=(), ambil_json=_ambil_json, kunci=None,
                  min_durasi=3, cache_dir=".cache/pixabay", sekarang=None):
    kunci = kunci or os.environ.get("PIXABAY_API_KEY")
    if not kunci:
        raise TanpaFootage("PIXABAY_API_KEY belum diisi")

    cache = _cache_file(kata_kunci, cache_dir)
    sekarang = time.time() if sekarang is None else sekarang
    payload = None
    if cache.is_file():
        try:
            tersimpan = json.loads(cache.read_text(encoding="utf-8"))
            if sekarang - float(tersimpan["cached_at"]) < CACHE_TTL:
                payload = tersimpan["payload"]
        except (OSError, ValueError, KeyError, TypeError):
            payload = None

    if payload is None:
        params = urllib.parse.urlencode({"key": kunci, "q": kata_kunci[:100], "lang": "en",
                                         "safesearch": "true", "order": "popular", "per_page": 20})
        try:
            payload = ambil_json(f"{API}?{params}", {"User-Agent": "kantor-virtual-parenting/8"})
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise TanpaFootage("kuota Pixabay tercapai (HTTP 429); gunakan cache atau Mixkit manual") from None
            raise TanpaFootage(f"Pixabay mengembalikan HTTP {e.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise TanpaFootage(f"Pixabay tidak dapat diakses ({type(e).__name__})") from None
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps({"cached_at": sekarang, "payload": payload}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(cache)

    hits = payload.get("hits", []) if isinstance(payload, dict) else []
    kandidat = []
    dipakai = {str(x) for x in dipakai}
    for v in hits:
        vid = str(v.get("id", ""))
        if not vid or vid in dipakai or float(v.get("duration") or 0) < min_durasi:
            continue
        renditions = []
        for nama, f in (v.get("videos") or {}).items():
            if f.get("url") and int(f.get("width") or 0) > 0 and int(f.get("height") or 0) > 0:
                renditions.append((nama, f))
        if not renditions:
            continue
        portrait = [(n, f) for n, f in renditions if f["height"] > f["width"]]
        pilihan = portrait or renditions
        # Resolusi terbesar dipilih; FFmpeg akan crop ke 9:16 jika sumber lanskap.
        nama, berkas = max(pilihan, key=lambda x: int(x[1]["width"]) * int(x[1]["height"]))
        page = v.get("pageURL", "")
        page_url = urllib.parse.urlparse(page)
        file_url = urllib.parse.urlparse(str(berkas.get("url", "")))
        if (
            page_url.scheme != "https"
            or page_url.hostname != "pixabay.com"
            or page_url.username
            or page_url.password
            or page_url.port not in (None, 443)
        ):
            continue
        if (
            file_url.scheme != "https"
            or file_url.hostname != "cdn.pixabay.com"
            or file_url.username
            or file_url.password
            or file_url.port not in (None, 443)
        ):
            continue
        kandidat.append((bool(portrait), int(berkas["width"]) * int(berkas["height"]), v, nama, berkas))

    if not kandidat:
        raise TanpaFootage(f"Pixabay tidak menemukan klip yang layak untuk {kata_kunci!r}")
    # Dahulukan potret, kemudian resolusi terbesar.
    _, _, v, ukuran, berkas = max(kandidat, key=lambda x: (x[0], x[1]))
    return {"provider": "pixabay", "id": str(v["id"]), "url": v["pageURL"],
            "pembuat": v.get("user"), "file_url": berkas["url"],
            "license_url": "https://pixabay.com/service/license-summary/",
            "resolusi_sumber": f"{berkas['width']}x{berkas['height']}",
            "orientasi_sumber": "potret" if berkas["height"] > berkas["width"] else "lanskap",
            "lisensi": "Pixabay Content License"}


def _cari_mixkit_manual(kata_kunci, dipakai=(), fallback_path="config/mixkit_fallback.json",
                        root="."):
    path = Path(fallback_path)
    if not path.is_file():
        raise TanpaFootage("katalog cadangan Mixkit belum tersedia")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise TanpaFootage("katalog cadangan Mixkit tidak dapat dibaca") from None

    root_path = Path(root).resolve()
    dipakai = {str(x) for x in dipakai}
    kata = {x.lower() for x in kata_kunci.replace(",", " ").split() if len(x) > 2}
    cocok = []
    for item in data.get("clips", []):
        ident = str(item.get("id", ""))
        if not ident or f"mixkit:{ident}" in dipakai:
            continue
        nama_lisensi = str(item.get("lisensi", "")).lower()
        if item.get("commercial_use") is not True or "restricted" in nama_lisensi or "free" not in nama_lisensi:
            continue
        if "GANTI" in json.dumps(item, ensure_ascii=False).upper():
            continue
        url = item.get("url", "")
        page_url = urllib.parse.urlparse(url) if isinstance(url, str) else None
        if (
            not page_url
            or page_url.scheme != "https"
            or page_url.hostname not in ("mixkit.co", "www.mixkit.co")
            or page_url.username
            or page_url.password
            or page_url.port not in (None, 443)
        ):
            continue
        if not item.get("pembuat") or not item.get("lisensi"):
            continue
        license_url = item.get("license_url", "https://mixkit.co/license/")
        license_parsed = urllib.parse.urlparse(license_url) if isinstance(license_url, str) else None
        if (
            not license_parsed
            or license_parsed.scheme != "https"
            or license_parsed.hostname not in ("mixkit.co", "www.mixkit.co")
            or license_parsed.username
            or license_parsed.password
            or license_parsed.port not in (None, 443)
        ):
            continue
        file_rel = Path(str(item.get("file", "")))
        file_abs = (root_path / file_rel).resolve()
        try:
            file_abs.relative_to((root_path / "assets" / "mixkit").resolve())
        except ValueError:
            continue
        if not file_abs.is_file() or file_abs.stat().st_size == 0:
            continue
        tags = {str(x).lower() for x in item.get("kata_kunci", [])}
        skor = len(kata & tags)
        if skor:
            cocok.append((skor, item, file_abs))
    if not cocok:
        raise TanpaFootage("tidak ada klip Mixkit Free License yang cocok dan tersedia secara lokal")
    _, item, file_abs = max(cocok, key=lambda x: x[0])
    return {"provider": "mixkit", "id": f"mixkit:{item['id']}", "url": item["url"],
            "pembuat": item["pembuat"], "file_url": str(file_abs),
            "lisensi": item["lisensi"], "license_url": item.get("license_url", "https://mixkit.co/license/")}


def cari_klip(kata_kunci, dipakai=(), ambil_json=_ambil_json, kunci=None, min_durasi=3,
              cache_dir=".cache/pixabay", fallback_path="config/mixkit_fallback.json", root="."):
    """Pixabay otomatis; jika gagal, gunakan katalog Mixkit yang sudah diunduh manual."""
    alasan = None
    try:
        query_pixabay = perluas_query_visual(kata_kunci)
        return _cari_pixabay(query_pixabay, dipakai, ambil_json, kunci, min_durasi, cache_dir)
    except TanpaFootage as e:
        alasan = str(e)
    try:
        return _cari_mixkit_manual(kata_kunci, dipakai, fallback_path, root)
    except TanpaFootage as e:
        raise TanpaFootage(f"{alasan}; cadangan Mixkit: {e}") from None


class _PixabayRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Tolak redirect sebelum request berikutnya keluar ke host lain."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "cdn.pixabay.com"
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
        ):
            raise ValueError("Redirect footage keluar dari CDN HTTPS Pixabay")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def unduh(url, path):
    """Unduh hanya dari CDN HTTPS Pixabay atau salin aset Mixkit lokal."""
    url = str(url)
    tujuan = Path(path)
    tujuan.parent.mkdir(parents=True, exist_ok=True)

    # Mixkit hanya boleh berasal dari file lokal yang telah dipilih manusia.
    if "://" not in url:
        sumber = Path(url)
        if not sumber.is_file():
            raise FileNotFoundError(f"aset footage lokal tidak ditemukan: {sumber}")
        shutil.copyfile(sumber, tujuan)
        return path

    parsed = urllib.parse.urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "cdn.pixabay.com"
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise ValueError("URL footage jarak jauh harus HTTPS dari cdn.pixabay.com")

    req = urllib.request.Request(url, headers={"User-Agent": "kantor-virtual-parenting/8"})
    opener = urllib.request.build_opener(_PixabayRedirectHandler())
    try:
        with opener.open(req, timeout=120) as r:
            final_url = urllib.parse.urlparse(r.geturl())
            if (
                final_url.scheme != "https"
                or final_url.hostname != "cdn.pixabay.com"
                or final_url.username
                or final_url.password
                or final_url.port not in (None, 443)
            ):
                raise ValueError("Redirect footage keluar dari CDN HTTPS Pixabay")
            with tujuan.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
    except Exception:
        tujuan.unlink(missing_ok=True)
        raise

    if not tujuan.is_file() or tujuan.stat().st_size == 0:
        tujuan.unlink(missing_ok=True)
        raise IOError("Unduhan footage menghasilkan berkas kosong")
    return path
