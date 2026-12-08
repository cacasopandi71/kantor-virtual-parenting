# Evaluasi kualitas naskah (Promptfoo + DeepEval)

Integrasi ini merupakan lapisan evaluasi pengembangan, bukan bagian dari workflow produksi.

## Batas keselamatan

- Evaluasi CI menggunakan provider fixture lokal; tidak ada prompt yang dikirim ke Gemini, Groq, OpenRouter, atau layanan eksternal.
- Tidak membutuhkan API key atau akun Confident AI.
- DeepEval dipakai melalui custom metric deterministik; tidak menjalankan LLM-as-a-judge.
- Dependensi DeepEval dipisahkan di `requirements-eval.txt`, bukan `requirements.txt` produksi.
- Workflow hanya berjalan pada perubahan berkas evaluasi atau pemicu manual.
- Hasil evaluasi belum menggantikan QA pipeline. Ambang QA produksi tetap 4/5 dan maksimal dua rewrite.

## Promptfoo

`evals/promptfooconfig.yaml` menguji kontrak prompt dan contoh naskah melalui provider Python lokal. Fixture ini memvalidasi sumber dan klaim absolut yang dilarang. Untuk membandingkan provider AI nyata, konfigurasi provider harus ditambahkan dalam PR terpisah setelah persetujuan khusus untuk panggilan eksternal dan biaya.

## DeepEval

`ParentingScriptGuardrailMetric` memeriksa batas kata, keberadaan sumber pada fixture, dan frasa klaim absolut. Pemeriksaan ini objektif dan tidak dapat membuktikan kebenaran medis atau kualitas editorial secara semantik. Pemeriksaan fakta tetap memerlukan sumber primer dan review manusia.

## Cara menjalankan

```bash
npx promptfoo@0.127.0 eval -c evals/promptfooconfig.yaml --no-cache
python -m pip install -r requirements-eval.txt
python -m pytest -q evals/test_content_quality_deepeval.py
```

Catat baseline terlebih dahulu sebelum menjadikan metrik apa pun sebagai gate wajib.
