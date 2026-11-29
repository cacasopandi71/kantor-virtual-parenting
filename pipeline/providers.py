"""Penyedia LLM berformat OpenAI-kompatibel (Groq, Cerebras, Mistral) memakai urllib saja.
Kunci dibaca dari variabel lingkungan dan tidak pernah dicatat; Router hanya mencatat jenis galat."""
import json, os, urllib.request
from .script_schema import CFG


def openai_compat(base_url, kunci_env, model, timeout=60):
    def fn(sistem, prompt):
        kunci = os.environ.get(kunci_env)
        if not kunci:
            raise RuntimeError("kunci belum diisi")
        isi = json.dumps({"model": model, "temperature": 0.7,
                          "messages": [{"role": "system", "content": sistem},
                                       {"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=isi, method="POST",
                                     headers={"Content-Type": "application/json",
                                              "Authorization": "Bearer " + kunci})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)["choices"][0]["message"]["content"]
    return fn


def bangun_rantai(cfg=CFG):
    """Rantai (nama, fungsi) sesuai urutan `rantai_llm`; penyedia tanpa model nyata dilewati."""
    rantai = []
    for nama in cfg["rantai_llm"]:
        p = cfg.get("penyedia", {}).get(nama)
        if p and p["model"] != "GANTI":
            rantai.append((nama, openai_compat(p["base_url"], p["kunci_env"], p["model"])))
    return rantai
