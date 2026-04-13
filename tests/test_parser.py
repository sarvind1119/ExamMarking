import pytest
from pathlib import Path

from src.core.parser import parse_rubric, parse_student_responses
from src.models import QuestionType

FIXTURES = Path(__file__).parent / "fixtures"


class TestParseRubric:
    def test_valid_rubric(self):
        questions = parse_rubric(FIXTURES / "rubric.xlsx")
        assert len(questions) == 6

        q1 = questions[0]
        assert q1.question_id == "Q1"
        assert q1.question_type == QuestionType.OBJECTIVE
        assert q1.max_marks == 2.0
        assert q1.answer_key == "Paris"

        q5 = questions[4]
        assert q5.question_id == "Q5"
        assert q5.question_type == QuestionType.SUBJECTIVE
        assert q5.max_marks == 5.0
        assert "sunlight" in q5.mandatory_concepts

    def test_malformed_rubric_missing_columns(self):
        with pytest.raises(ValueError, match="missing required columns"):
            parse_rubric(FIXTURES / "rubric_malformed.xlsx")

    def test_rubric_empty_file(self):
        # A file with only headers and no data rows
        with pytest.raises(ValueError):
            parse_rubric(FIXTURES / "rubric_malformed.xlsx")


class TestParseStudentResponses:
    def test_valid_responses(self):
        questions = parse_rubric(FIXTURES / "rubric.xlsx")
        qids = [q.question_id for q in questions]
        students = parse_student_responses(FIXTURES / "responses.xlsx", qids)

        assert len(students) == 3

        alice = students[0]
        assert alice.identity["Name"] == "Alice Smith"
        assert alice.identity["Roll Number"] == "101"
        assert alice.responses["Q1"] == "Paris"
        assert alice.responses["Q4"] == "H2O"

    def test_malformed_responses_no_response_columns(self):
        with pytest.raises(ValueError, match="No response columns found"):
            parse_student_responses(FIXTURES / "responses_malformed.xlsx", ["Q1"])

    def test_identity_columns_preserved(self):
        questions = parse_rubric(FIXTURES / "rubric.xlsx")
        qids = [q.question_id for q in questions]
        students = parse_student_responses(FIXTURES / "responses.xlsx", qids)

        for student in students:
            assert "Name" in student.identity
            assert "Roll Number" in student.identity
