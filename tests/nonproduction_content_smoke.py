"""Non-production content pipeline smoke test: research -> script -> QA only.

Uses synthetic, non-factual input. Never renders media or contacts Drive/YouTube.
Only provider names and validation metadata are printed; generated text stays in memory
and the LLM cache is removed with the temporary directory.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.llm_router import Router
from pipeline.penjaga import jaga_skrip
from pipeline.peneliti import teliti
from pipeline.providers import bangun_rantai
from pipeline.script_schema import periksa_skrip

TOPIK = "Petualangan mencari benda berwarna di rumah"
PILAR = "permainan_5_menit"
USIA = "3-5 tahun"

# This synthetic entry is deliberately NOT a factual source. It exists only because
# the research module requires a non-empty catalog. The prompt explicitly forbids
# factual claims and citations for this imaginative play activity.
SYNTHETIC_CATALOG = [{
    "id": "synthetic-nonfactual-smoke",
    "lembaga": "IDAI",
    "url": "https://www.idai.or.id/",
    "ringkasan": (
        "ENTRI SINTETIS UNTUK UJI TEKNIS SAJA. Bukan sumber fakta dan tidak "
        "mendukung klaim perkembangan, kesehatan, atau medis. Buat aktivitas "
        "imajinatif tanpa klaim faktual dan tanpa mengutip entri ini."
    ),
}]


def main():
    chain = bangun_rantai()
    if not chain:
        raise SystemExit("Tidak ada provider LLM aktif.")

    with tempfile.TemporaryDirectory(prefix="kvp-content-smoke-") as temp:
        cache = Path(temp) / "cache"
        research_router = Router(chain, cache / "research")
        writer_router = Router(chain, cache / "writer")
        # Mirror production policy: start QA from the reverse provider order.
        qa_router = Router(chain[::-1] if len(chain) > 1 else chain, cache / "qa")

        brief = teliti(
            research_router,
            SYNTHETIC_CATALOG,
            topik=TOPIK,
            pilar=PILAR,
            usia=USIA,
        )
        if brief["pilar"] != PILAR or brief["usia"] != USIA:
            raise SystemExit("Research brief tidak mempertahankan pilar/usia uji.")
        if brief.get("poin_berdasar_sumber"):
            raise SystemExit("Research brief membuat poin faktual dari katalog sintetis.")

        konteks = (
            brief["topik"]
            + "\nSudut bahasan: " + brief["sudut_bahasan"]
            + "\nPoin dari sumber terkurasi: []"
            + "\nHindari: " + json.dumps(
                brief.get("hal_yang_harus_dihindari", []), ensure_ascii=False
            )
            + "\nBATAS UJI: permainan imajinatif saja; tanpa klaim fakta, medis, "
              "perkembangan, diagnosis, atau kutipan sumber."
        )
        result = jaga_skrip(
            writer_router,
            qa_router,
            "nonproduction-content-smoke",
            konteks,
            PILAR,
            USIA,
            SYNTHETIC_CATALOG,
        )
        problems = periksa_skrip(result["skrip"])
        if problems:
            raise SystemExit("Skrip gagal validasi deterministik: " + "; ".join(problems))
        if any(scene.get("klaim") for scene in result["skrip"]["adegan"]):
            raise SystemExit("Skrip uji memuat klaim; uji ini hanya mengizinkan permainan nonfaktual.")
        if min(result["qa"].values()) < 4:
            raise SystemExit("Skor QA di bawah ambang minimum.")

        print("Research brief: PASS")
        print("Script generation: PASS")
        print("Deterministic script validation: PASS")
        print("Guardian QA: PASS")
        print("Provider research: " + brief["penyedia"])
        print("Provider writer: " + result["penulis"])
        print("Provider guardian: " + result["penilai"])
        print("QA scores: " + json.dumps(result["qa"], sort_keys=True))
        print("Claims: 0 (synthetic non-factual test)")
        print("Media rendering: NOT RUN")
        print("Google Drive / YouTube: NOT ACCESSED")
        print("Non-production content pipeline smoke test: PASS")


if __name__ == "__main__":
    main()
