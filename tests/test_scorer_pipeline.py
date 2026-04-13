import json
import pytest
from pathlib import Path

from src.core.scorer_pipeline import ScoringPipeline
from src.config import Settings
from src.models import QuestionType, RubricQuestion, StudentResponse
from tests.test_scorer_subjective import MockLLMProvider


def _make_rubric() -> list[RubricQuestion]:
    return [
        RubricQuestion(
            question_id="Q1", question_text="Capital of France?",
            question_type=QuestionType.OBJECTIVE, max_marks=2.0, answer_key="Paris",
        ),
        RubricQuestion(
            question_id="Q2", question_text="Explain gravity.",
            question_type=QuestionType.SUBJECTIVE, max_marks=5.0,
            answer_key="Gravity is the force of attraction between masses.",
            rubric="Must mention force, masses, attraction.",
            mandatory_concepts="force, mass, attraction",
        ),
    ]


def _make_students() -> list[StudentResponse]:
    return [
        StudentResponse(
            row_index=2,
            identity={"Name": "Alice", "Roll": "101"},
            responses={"Q1": "Paris", "Q2": "Gravity pulls things down."},
        ),
        StudentResponse(
            row_index=3,
            identity={"Name": "Bob", "Roll": "102"},
            responses={"Q1": "London", "Q2": "F = mg."},
        ),
    ]


class TestScoringPipeline:
    def test_basic_run(self, tmp_path):
        mock = MockLLMProvider({"status": "partial", "score": 3, "reasoning": "Incomplete"})
        settings = Settings(
            checkpoint_dir=tmp_path / "checkpoints",
            dual_pass_threshold=0.15,
            max_retries=1,
        )
        pipeline = ScoringPipeline(provider=mock, settings=settings)
        results = pipeline.run(_make_rubric(), _make_students(), "test-job")

        assert len(results) == 2

        # Alice: Q1 correct (objective), Q2 partial (subjective)
        alice = results[0]
        assert alice.question_results["Q1"].status == "correct"
        assert alice.question_results["Q1"].score == 2.0
        assert alice.total_score > 0

        # Bob: Q1 incorrect, Q2 partial
        bob = results[1]
        assert bob.question_results["Q1"].status == "incorrect"
        assert bob.question_results["Q1"].score == 0.0

    def test_dual_pass_flagging(self, tmp_path):
        """When dual-pass scores diverge, result should be flagged."""
        call_count = 0
        scores = [5.0, 1.0]  # Big divergence

        class DivergentMock(MockLLMProvider):
            def complete(self, prompt, system="", temperature=0):
                nonlocal call_count
                s = scores[call_count % 2]
                call_count += 1
                return json.dumps({"status": "partial", "score": s, "reasoning": f"Score {s}"})

        settings = Settings(
            checkpoint_dir=tmp_path / "checkpoints",
            dual_pass_threshold=0.15,
            max_retries=1,
        )
        pipeline = ScoringPipeline(provider=DivergentMock(), settings=settings)

        rubric = [RubricQuestion(
            question_id="Q1", question_text="Explain X",
            question_type=QuestionType.SUBJECTIVE, max_marks=5.0,
            answer_key="X is Y", rubric="Explain clearly",
        )]
        students = [StudentResponse(
            row_index=2, identity={"Name": "Test"}, responses={"Q1": "Some answer"},
        )]

        results = pipeline.run(rubric, students, "diverge-test")
        assert results[0].question_results["Q1"].uncertainty_flag is True
        assert results[0].flagged_questions == ["Q1"]

    def test_checkpoint_resume(self, tmp_path):
        """Pipeline should resume from checkpoint."""
        mock = MockLLMProvider({"status": "correct", "score": 5, "reasoning": "Good"})
        settings = Settings(
            checkpoint_dir=tmp_path / "checkpoints",
            checkpoint_interval=1,
            dual_pass_threshold=0.15,
            max_retries=1,
        )

        # First run - score all students
        pipeline = ScoringPipeline(provider=mock, settings=settings)
        results1 = pipeline.run(_make_rubric(), _make_students(), "resume-test")
        assert len(results1) == 2

        # Checkpoint should exist
        cp = tmp_path / "checkpoints" / "resume-test.json"
        assert cp.exists()

        # Second run with same job_id should resume (and produce same results)
        mock2 = MockLLMProvider({"status": "correct", "score": 5, "reasoning": "Good"})
        pipeline2 = ScoringPipeline(provider=mock2, settings=settings)
        results2 = pipeline2.run(_make_rubric(), _make_students(), "resume-test")
        assert len(results2) == 2
        # mock2 should NOT have been called since checkpoint covers all students
        assert mock2.call_count == 0

    def test_progress_callback(self, tmp_path):
        mock = MockLLMProvider({"status": "correct", "score": 5, "reasoning": "Ok"})
        settings = Settings(
            checkpoint_dir=tmp_path / "checkpoints",
            dual_pass_threshold=0.15,
            max_retries=1,
        )

        progress_log = []
        pipeline = ScoringPipeline(
            provider=mock,
            settings=settings,
            progress_callback=lambda done, total: progress_log.append((done, total)),
        )
        pipeline.run(_make_rubric(), _make_students(), "progress-test")

        assert len(progress_log) == 2
        assert progress_log[-1] == (2, 2)
