# Remotion word-boundary subtitle cues (isolated research)

This helper synthesizes one Indonesian narration track with Edge-TTS and creates
subtitle cue frames from Edge-TTS `WordBoundary` metadata. It deliberately fails
when the provider does not return timing metadata; it does not estimate timings
from text length.

## Run locally

From the repository root, with the existing Python dependencies installed:

```bash
python scripts/create_edge_tts_word_cues.py \
  --text "Ajak anak memilih pakaian yang nyaman." \
  --audio public/remotion-test/narration-scene-01.mp3 \
  --cues out/remotion-test/scene-01-cues.json \
  --voice id-ID-ArdiNeural \
  --rate +0%
```

The output JSON has a `cues` array. Each cue has the exact shape consumed by
`TimedCue` in `remotion/DynamicMediaContract.tsx`:

- `text`
- `startFrame`
- `durationFrames`

Copy that array into the corresponding test-only scene's `cues` property and
use the generated MP3 as that scene's `narration` asset. The existing Remotion
contract already places the narration and cue sequences on the same scene
timeline. Frame rate defaults to 30 and can be changed with `--fps`.

## Scope and safety

- Research branch only; no production integration.
- Writes only to the two explicit output paths.
- Does not access Drive, YouTube, publishing manifests, or orchestration.
- No API key or paid TTS provider is required by this helper.
- Audio naturalness still requires human listening/QC; successful synthesis is
  not a quality approval.
