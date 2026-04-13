import json
import pytest

from src.core.scorer_subjective import SubjectiveScorer
from src.llm.base import LLMProvider
from src.models import QuestionType, RubricQuestion


class MockLLMProvider(LLMProvider):
    """Mock LLM that returns pre-configured responses."""

    def __init__(self, response: dict | str | None = None, should_fail: bool = False):
        self._response = response
        self._should_fail = should_fail
        self.call_count = 0

    def complete(self, prompt: str, system: str = "", temperature: float = 0) -> str:
        self.call_count += 1
        if self._should_fail:
            raise RuntimeError("LLM is unavailable")
        if isinstance(self._response, dict):
            return json.dumps(self._response)
        if isinstance(self._response, str):
            return self._response
        return json.dumps({"status": "correct", "score": 5, "reasoning": "Good answer"})

    def complete_with_image(self, prompt: str, image_b64: str, mime_type: str = "image/png", temperature: float = 0) -> str:
        return self.complete(prompt, temperature=temperature)


def _make_subjective_q(max_marks: float = 5.0) -> RubricQuestion:
    return RubricQuestion(
        question_id="Q5",
        question_text="Explain photosynthesis.",
        question_type=QuestionType.SUBJECTIVE,
        max_marks=max_marks,
        answer_key="Photosynthesis converts sunlight to energy.",
        rubric="Award marks for mentioning sunlight, CO2, glucose, oxygen.",
        mandatory_concepts="sunlight, CO2, glucose, oxygen",
    )


class TestSubjectiveScorer:
    def test_correct_answer(self):
        mock = MockLLMProvider({"status": "correct", "score": 5, "reasoning": "All concepts covered"})
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q()
        result = scorer.score(q, "Plants use sunlight to convert CO2 and water into glucose and oxygen.")
        assert result.status == "correct"
        assert result.score == 5.0
        assert not result.uncertainty_flag

    def test_partial_answer(self):
        mock = MockLLMProvider({"status": "partial", "score": 3, "reasoning": "Missing oxygen"})
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q()
        result = scorer.score(q, "Plants make food from sunlight.")
        assert result.status == "partial"
        assert result.score == 3.0

    def test_empty_answer(self):
        mock = MockLLMProvider()
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q()
        result = scorer.score(q, "")
        assert result.status == "incorrect"
        assert result.score == 0.0
        assert mock.call_count == 0  # Should not call LLM for empty answers

    def test_llm_failure_flags_result(self):
        mock = MockLLMProvider(should_fail=True)
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q()
        result = scorer.score(q, "Some answer")
        assert result.status == "flagged"
        assert result.uncertainty_flag is True
        assert result.score == 0.0

    def test_score_clamped_to_max(self):
        mock = MockLLMProvider({"status": "correct", "score": 999, "reasoning": "Over-scored"})
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q(max_marks=5.0)
        result = scorer.score(q, "Answer")
        assert result.score == 5.0

    def test_json_in_markdown_fences(self):
        mock = MockLLMProvider('```json\n{"status": "correct", "score": 4, "reasoning": "Good"}\n```')
        scorer = SubjectiveScorer(provider=mock, max_retries=1)
        q = _make_subjective_q()
        result = scorer.score(q, "Answer")
        assert result.score == 4.0
