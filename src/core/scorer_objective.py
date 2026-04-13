from __future__ import annotations

import re

from src.models import QuestionResult, RubricQuestion
from src.utils.normalize import normalize_numeric, normalize_options, normalize_text


class ObjectiveScorer:
    """Deterministic scorer for objective questions."""

    def score(self, question: RubricQuestion, student_answer: str) -> QuestionResult:
        max_marks = question.max_marks
        answer_key = question.answer_key
        tolerance = question.tolerance

        # Empty or null answer
        if not student_answer or student_answer.lower() in ("", "none", "null", "nan"):
            return QuestionResult(
                status="incorrect",
                score=0.0,
                max_score=max_marks,
                reasoning="No answer provided.",
            )

        # 1. Exact match (case-insensitive, stripped)
        if student_answer.strip().lower() == answer_key.strip().lower():
            return QuestionResult(
                status="correct",
                score=max_marks,
                max_score=max_marks,
                reasoning="Exact match with answer key.",
            )

        # 2. Normalized text match
        if normalize_text(student_answer) == normalize_text(answer_key):
            return QuestionResult(
                status="correct",
                score=max_marks,
                max_score=max_marks,
                reasoning="Match after text normalization.",
            )

        # 3. Regex match (if tolerance starts with 'regex:')
        if tolerance.lower().startswith("regex:"):
            pattern = tolerance[6:].strip()
            try:
                if re.fullmatch(pattern, student_answer.strip(), re.IGNORECASE):
                    return QuestionResult(
                        status="correct",
                        score=max_marks,
                        max_score=max_marks,
                        reasoning=f"Matched regex pattern: {pattern}",
                    )
            except re.error:
                pass  # Invalid regex, skip this check

        # 4. Multi-select option mapping (partial credit)
        if "," in answer_key or ";" in answer_key:
            expected = normalize_options(answer_key)
            given = normalize_options(student_answer)
            if expected and given:
                correct_count = len(expected & given)
                extra_count = len(given - expected)
                total_expected = len(expected)

                # Deduct for wrong selections
                net_correct = max(0, correct_count - extra_count)
                partial_score = round((net_correct / total_expected) * max_marks, 2)

                if given == expected:
                    return QuestionResult(
                        status="correct",
                        score=max_marks,
                        max_score=max_marks,
                        reasoning="All options correctly selected.",
                    )
                elif correct_count > 0:
                    return QuestionResult(
                        status="partial",
                        score=partial_score,
                        max_score=max_marks,
                        reasoning=(
                            f"Partial credit: {correct_count}/{total_expected} correct options. "
                            f"{extra_count} incorrect selections."
                        ),
                    )

        # 5. Numeric tolerance
        num_answer = normalize_numeric(student_answer)
        num_key = normalize_numeric(answer_key)
        num_tol = normalize_numeric(tolerance) if tolerance and not tolerance.lower().startswith("regex:") else None

        if num_answer is not None and num_key is not None:
            tol_value = num_tol if num_tol is not None else 0.0
            if abs(num_answer - num_key) <= tol_value:
                return QuestionResult(
                    status="correct",
                    score=max_marks,
                    max_score=max_marks,
                    reasoning=f"Numeric match within tolerance ({tol_value}).",
                )

        # No match
        return QuestionResult(
            status="incorrect",
            score=0.0,
            max_score=max_marks,
            reasoning=f"Answer '{student_answer}' does not match expected '{answer_key}'.",
        )
