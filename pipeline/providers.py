
"""Penyedia LLM OpenAI-kompatibel: Groq, Cerebras, dan Mistral."""

import json
import os
import urllib.request

from .script_schema import CFG


def openai_compat(base_url, kunci_env, model, timeout=60):
    def fn(sistem, prompt):
        kunci = os.environ.get(kunci_env)

        if not kunci:
            raise RuntimeError(f"{kunci_env} belum diisi")

        isi = json.dumps({
            "model": model,
            "temperature": 0.7,
            "messages": [
                {"role": "system", "content": sistem},
                {"role": "user", "content": prompt}
            ]
        }).encode("utf-8")

        req = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=isi,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": "Bearer " + kunci,
                "User-Agent": "KantorVirtualParenting/8.1"
            }
        )

        with urllib.request.urlopen(req, timeout=timeout) as response:
            hasil = json.load(response)

        return hasil["choices"][0]["message"]["content"]

    return fn


def bangun_rantai(cfg=CFG):
    """Membangun rantai LLM sesuai urutan konfigurasi."""

    rantai = []

    for nama in cfg["rantai_llm"]:
        penyedia = cfg.get("penyedia", {}).get(nama)

        if not penyedia:
            continue

        model = penyedia.get("model", "")

        if not model or model == "GANTI":
            continue

        rantai.append((
            nama,
            openai_compat(
                penyedia["base_url"],
                penyedia["kunci_env"],
                model
            )
        ))

    return rantai
