import pytest

from src.core.scorer_objective import ObjectiveScorer
from src.models import QuestionType, RubricQuestion


@pytest.fixture
def scorer():
    return ObjectiveScorer()


def _make_q(answer_key: str, max_marks: float = 2.0, tolerance: str = "") -> RubricQuestion:
    return RubricQuestion(
        question_id="Q1",
        question_text="Test question",
        question_type=QuestionType.OBJECTIVE,
        max_marks=max_marks,
        answer_key=answer_key,
        tolerance=tolerance,
    )


class TestExactMatch:
    def test_exact_match(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "Paris")
        assert result.status == "correct"
        assert result.score == 2.0

    def test_case_insensitive(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "paris")
        assert result.status == "correct"

    def test_whitespace_handling(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "  Paris  ")
        assert result.status == "correct"


class TestNormalizedMatch:
    def test_articles_removed(self, scorer):
        q = _make_q("mitochondria")
        result = scorer.score(q, "the mitochondria")
        assert result.status == "correct"

    def test_punctuation_removed(self, scorer):
        q = _make_q("Newtons law")
        result = scorer.score(q, "Newton's law")
        assert result.status == "correct"


class TestEmptyAnswer:
    def test_empty_string(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "")
        assert result.status == "incorrect"
        assert result.score == 0.0

    def test_none_like(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "None")
        assert result.status == "incorrect"


class TestRegexMatch:
    def test_regex_match(self, scorer):
        q = _make_q("H2O", tolerance="regex:h2o|H2O|h₂o")
        result = scorer.score(q, "h2o")
        assert result.status == "correct"


class TestMultiSelect:
    def test_all_correct(self, scorer):
        q = _make_q("A,B,C", max_marks=3.0)
        result = scorer.score(q, "A, B, C")
        assert result.status == "correct"
        assert result.score == 3.0

    def test_partial_correct(self, scorer):
        q = _make_q("A,B,C", max_marks=3.0)
        result = scorer.score(q, "A, B")
        assert result.status == "partial"
        assert result.score > 0

    def test_reordered(self, scorer):
        q = _make_q("A,B,C", max_marks=3.0)
        result = scorer.score(q, "C, A, B")
        assert result.status == "correct"

    def test_with_wrong_selections(self, scorer):
        q = _make_q("A,B,C", max_marks=3.0)
        result = scorer.score(q, "A, D")
        # 1 correct, 1 wrong -> net 0
        assert result.score < 3.0


class TestNumericTolerance:
    def test_exact_numeric(self, scorer):
        q = _make_q("4", max_marks=1.0, tolerance="0.5")
        result = scorer.score(q, "4")
        assert result.status == "correct"

    def test_within_tolerance(self, scorer):
        q = _make_q("4", max_marks=1.0, tolerance="0.5")
        result = scorer.score(q, "4.3")
        assert result.status == "correct"

    def test_outside_tolerance(self, scorer):
        q = _make_q("4", max_marks=1.0, tolerance="0.1")
        result = scorer.score(q, "5")
        assert result.status == "incorrect"


class TestWrongAnswer:
    def test_wrong_answer(self, scorer):
        q = _make_q("Paris")
        result = scorer.score(q, "London")
        assert result.status == "incorrect"
        assert result.score == 0.0
        assert not result.uncertainty_flag
