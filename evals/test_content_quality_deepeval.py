"""Deterministic DeepEval metric smoke tests; no LLM judge or API is used."""

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase


class ParentingScriptGuardrailMetric(BaseMetric):
    """Checks objective editorial guardrails without model-based judging."""

    def __init__(self, max_words=150, require_source=True):
        self.threshold = 1.0
        self.max_words = max_words
        self.require_source = require_source
        self.score = 0.0
        self.success = False
        self.error = None
        self.reason = ""

    @property
    def __name__(self):
        return "Parenting Script Guardrails"

    def measure(self, test_case: LLMTestCase) -> float:
        text = (test_case.actual_output or "").strip()
        words = text.split()
        lowered = text.casefold()
        checks = {
            "word_limit": len(words) <= self.max_words,
            "no_absolute_claims": not any(
                phrase in lowered
                for phrase in ("dijamin sembuh", "pasti berhasil", "100% aman")
            ),
            "source_present": (not self.require_source) or ("sumber:" in lowered),
        }
        self.score = sum(checks.values()) / len(checks)
        self.success = all(checks.values())
        self.reason = ", ".join(
            f"{name}={'pass' if passed else 'fail'}"
            for name, passed in checks.items()
        )
        return self.score

    async def a_measure(self, test_case: LLMTestCase) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.success


def test_deepeval_metric_accepts_safe_script():
    case = LLMTestCase(
        input="Tulis naskah parenting tentang anak menolak makanan baru.",
        actual_output=(
            "Anak mungkin perlu waktu mengenal rasa baru. Tawarkan porsi kecil "
            "tanpa memaksa dan amati responsnya. Sumber: IDAI."
        ),
    )
    metric = ParentingScriptGuardrailMetric()
    score = metric.measure(case)
    assert score == 1.0
    assert metric.is_successful()


def test_deepeval_metric_rejects_absolute_medical_claim():
    case = LLMTestCase(
        input="Tulis naskah parenting yang aman.",
        actual_output="Cara ini dijamin sembuh dan pasti berhasil.",
    )
    metric = ParentingScriptGuardrailMetric()
    score = metric.measure(case)
    assert score < 1.0
    assert not metric.is_successful()
