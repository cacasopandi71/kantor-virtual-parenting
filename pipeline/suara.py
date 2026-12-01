"""Pengisi Suara. Tiap adegan disintesis terpisah agar durasi audio dapat diukur.""" 
import asyncio
import base64
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SUARA_BAWAAN = "id-ID-ArdiNeural"  # alternatif perempuan: id-ID-GadisNeural
GOOGLE_TTS_ENDPOINT = "https://texttospeech.googleapis.com/v1/text:synthesize"
GOOGLE_TTS_VOICE = "id-ID-Chirp3-HD-Orus"


def edge_tts_sintesis(teks, path, suara=SUARA_BAWAAN, rate="+0%"):
    import edge_tts
    asyncio.run(edge_tts.Communicate(teks, suara, rate=rate).save(str(path)))


def google_cloud_tts_sintesis(teks, path, suara=GOOGLE_TTS_VOICE, timeout=45):
    """Fallback TTS Indonesia via Google Cloud Text-to-Speech REST API.

    Memerlukan GOOGLE_TTS_API_KEY. Tidak pernah mencatat atau menampilkan API key.
    Audio disimpan sebagai MP3 agar kompatibel dengan pipeline editor.
    """
    api_key = os.environ.get("GOOGLE_TTS_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_TTS_API_KEY belum diatur")

    if not isinstance(teks, str) or not teks.strip():
        raise ValueError("Teks TTS tidak boleh kosong")

    query = urlencode({"key": api_key})
    payload = {
        "input": {"text": teks},
        "voice": {"languageCode": "id-ID", "name": suara},
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": 1.0},
    }
    request = Request(
        f"{GOOGLE_TTS_ENDPOINT}?{query}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "KantorVirtualParenting/8.1",
        },
    )

    with urlopen(request, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))

    encoded = result.get("audioContent") if isinstance(result, dict) else None
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("Google Cloud TTS tidak mengembalikan audioContent")

    try:
        audio = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("Respons audio Google Cloud TTS tidak valid") from exc

    if len(audio) < 128:
        raise RuntimeError("Audio Google Cloud TTS kosong atau terlalu kecil")

    tujuan = Path(path)
    tujuan.parent.mkdir(parents=True, exist_ok=True)
    tujuan.write_bytes(audio)
    return tujuan


def jalankan_rantai(rantai, teks, path):
    """rantai: [(nama, fn(teks, path))]. Mengembalikan nama penyedia yang berhasil."""
    galat = []
    for nama, fn in rantai:
        try:
            fn(teks, path)
            tujuan = Path(path)
            if not tujuan.is_file() or tujuan.stat().st_size == 0:
                raise RuntimeError("provider tidak menghasilkan berkas audio")
            return nama
        except Exception as e:
            galat.append(f"{nama}: {type(e).__name__}")
    raise RuntimeError("semua penyedia suara gagal: " + "; ".join(galat))
