"""Pengisi Suara. Tiap adegan disintesis terpisah, sehingga durasinya pasti dari berkas audio
(dibaca ffprobe) dan tidak bergantung pada format event waktu pustaka TTS."""
import asyncio

SUARA_BAWAAN = "id-ID-ArdiNeural"  # alternatif perempuan: id-ID-GadisNeural


def edge_tts_sintesis(teks, path, suara=SUARA_BAWAAN, rate="+0%"):
    import edge_tts  # pip install edge-tts (versi tidak saya verifikasi, cek layanan masih berfungsi)
    asyncio.run(edge_tts.Communicate(teks, suara, rate=rate).save(str(path)))


def jalankan_rantai(rantai, teks, path):
    """rantai: [(nama, fn(teks, path))]. Mengembalikan nama penyedia yang berhasil."""
    galat = []
    for nama, fn in rantai:
        try:
            fn(teks, path)
            return nama
        except Exception as e:
            galat.append(f"{nama}: {type(e).__name__}")
    raise RuntimeError("semua penyedia suara gagal: " + "; ".join(galat))
