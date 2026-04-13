from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Callable

from src.config import Settings
from src.core.scorer_objective import ObjectiveScorer
from src.core.scorer_subjective import SubjectiveScorer
from src.llm.base import LLMProvider
from src.models import (
    JobStatus,
    QuestionResult,
    QuestionType,
    RubricQuestion,
    StudentResponse,
    StudentResult,
)

logger = logging.getLogger(__name__)


class ScoringPipeline:
    """Orchestrates scoring: routes to objective/subjective, dual-pass, checkpoints."""

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings,
        progress_callback: Callable[[int, int], None] | None = None,
    ):
        self.objective_scorer = ObjectiveScorer()
        self.subjective_scorer = SubjectiveScorer(
            provider=provider,
            max_retries=settings.max_retries,
            retry_backoff=settings.retry_backoff,
        )
        self.dual_pass_threshold = settings.dual_pass_threshold
        self.checkpoint_dir = settings.checkpoint_dir
        self.checkpoint_interval = settings.checkpoint_interval
        self.progress_callback = progress_callback

    def run(
        self,
        rubric: list[RubricQuestion],
        students: list[StudentResponse],
        job_id: str,
    ) -> list[StudentResult]:
        """Score all students against the rubric. Returns list of StudentResult."""
        rubric_map = {q.question_id: q for q in rubric}
        total = len(students)

        # Load checkpoint if exists
        completed_results, start_idx = self._load_checkpoint(job_id)

        for i in range(start_idx, total):
            student = students[i]
            result = self._score_student(student, rubric_map)
            completed_results.append(result)

            if self.progress_callback:
                self.progress_callback(len(completed_results), total)

            # Checkpoint periodically
            if len(completed_results) % self.checkpoint_interval == 0:
                self._save_checkpoint(job_id, completed_results)

        # Final checkpoint
        self._save_checkpoint(job_id, completed_results)
        return completed_results

    def _score_student(
        self,
        student: StudentResponse,
        rubric_map: dict[str, RubricQuestion],
    ) -> StudentResult:
        question_results: dict[str, QuestionResult] = {}
        flagged: list[str] = []
        total_score = 0.0
        max_total = 0.0

        for qid, answer in student.responses.items():
            question = rubric_map.get(qid)
            if question is None:
                continue

            max_total += question.max_marks

            if question.question_type == QuestionType.OBJECTIVE:
                qr = self.objective_scorer.score(question, answer)
            else:
                qr = self._score_subjective_dual_pass(question, answer)

            question_results[qid] = qr
            total_score += qr.score
            if qr.uncertainty_flag:
                flagged.append(qid)

        return StudentResult(
            row_index=student.row_index,
            identity=student.identity,
            question_results=question_results,
            total_score=round(total_score, 2),
            max_total=round(max_total, 2),
            flagged_questions=flagged,
        )

    def _score_subjective_dual_pass(
        self,
        question: RubricQuestion,
        answer: str,
    ) -> QuestionResult:
        """Run subjective scoring twice, flag if scores diverge."""
        pass1 = self.subjective_scorer.score(question, answer)
        pass2 = self.subjective_scorer.score(question, answer)

        # If either pass flagged (LLM failure), return the flagged one
        if pass1.uncertainty_flag:
            return pass1
        if pass2.uncertainty_flag:
            return pass2

        max_score = question.max_marks
        if max_score > 0:
            divergence = abs(pass1.score - pass2.score) / max_score
        else:
            divergence = 0.0

        if divergence > self.dual_pass_threshold:
            avg_score = round((pass1.score + pass2.score) / 2, 2)
            status = "partial" if 0 < avg_score < max_score else ("correct" if avg_score >= max_score else "incorrect")
            return QuestionResult(
                status=status,
                score=avg_score,
                max_score=max_score,
                reasoning=(
                    f"[FLAGGED: dual-pass divergence {divergence:.0%}] "
                    f"Pass 1 ({pass1.score}): {pass1.reasoning} | "
                    f"Pass 2 ({pass2.score}): {pass2.reasoning}"
                ),
                uncertainty_flag=True,
            )

        # Consistent — use pass 1
        return pass1

    def _checkpoint_path(self, job_id: str) -> Path:
        return self.checkpoint_dir / f"{job_id}.json"

    def _save_checkpoint(self, job_id: str, results: list[StudentResult]) -> None:
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        path = self._checkpoint_path(job_id)
        data = {
            "completed_count": len(results),
            "results": [r.model_dump() for r in results],
        }
        path.write_text(json.dumps(data), encoding="utf-8")

    def _load_checkpoint(self, job_id: str) -> tuple[list[StudentResult], int]:
        """Load checkpoint if it exists. Returns (completed_results, start_index)."""
        path = self._checkpoint_path(job_id)
        if not path.exists():
            return [], 0

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            results = [StudentResult(**r) for r in data["results"]]
            start_idx = data["completed_count"]
            logger.info(f"Resuming from checkpoint: {start_idx} students already scored.")
            return results, start_idx
        except Exception as e:
            logger.warning(f"Failed to load checkpoint, starting fresh: {e}")
            return [], 0

    def cleanup_checkpoint(self, job_id: str) -> None:
        path = self._checkpoint_path(job_id)
        if path.exists():
            path.unlink()
