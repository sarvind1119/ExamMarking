from __future__ import annotations

import logging
from pathlib import Path

from src.llm.base import LLMProvider
from src.models import QuestionResult, RubricQuestion
from src.utils.retry import retry_with_backoff

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE_PATH = Path("prompts/subjective_scoring.txt")


def _load_prompt_template() -> str:
    return PROMPT_TEMPLATE_PATH.read_text(encoding="utf-8")


class SubjectiveScorer:
    """LLM-based scorer for subjective questions."""

    def __init__(self, provider: LLMProvider, max_retries: int = 3, retry_backoff: float = 2.0):
        self.provider = provider
        self.max_retries = max_retries
        self.retry_backoff = retry_backoff
        self._template = _load_prompt_template()

    def score(self, question: RubricQuestion, student_answer: str) -> QuestionResult:
        max_marks = question.max_marks

        if not student_answer or student_answer.strip().lower() in ("", "none", "null", "nan"):
            return QuestionResult(
                status="incorrect",
                score=0.0,
                max_score=max_marks,
                reasoning="No answer provided.",
            )

        prompt = self._template.format(
            question_text=question.question_text,
            max_marks=max_marks,
            rubric=question.rubric or "No specific rubric provided. Score based on correctness and completeness.",
            answer_key=question.answer_key or "No model answer provided.",
            mandatory_concepts=question.mandatory_concepts or "None specified.",
            deduction_rules=question.deduction_rules or "None specified.",
            student_answer=student_answer,
        )

        try:
            raw = retry_with_backoff(
                fn=lambda: self.provider.complete(prompt),
                max_retries=self.max_retries,
                backoff=self.retry_backoff,
            )
            data = LLMProvider.extract_json(raw)

            score = float(data.get("score", 0))
            score = max(0.0, min(score, max_marks))  # clamp

            status = data.get("status", "incorrect")
            if status not in ("correct", "partial", "incorrect"):
                status = "partial" if 0 < score < max_marks else ("correct" if score >= max_marks else "incorrect")

            return QuestionResult(
                status=status,
                score=round(score, 2),
                max_score=max_marks,
                reasoning=data.get("reasoning", ""),
            )

        except Exception as e:
            logger.error(f"Subjective scoring failed for Q{question.question_id}: {e}")
            return QuestionResult(
                status="flagged",
                score=0.0,
                max_score=max_marks,
                reasoning=f"LLM scoring failed: {e}",
                uncertainty_flag=True,
            )
