import json
import pytest
from pathlib import Path

from openpyxl import load_workbook

from src.core.output_writer import write_results
from src.core.parser import parse_rubric, parse_student_responses
from src.models import QuestionResult, StudentResult

FIXTURES = Path(__file__).parent / "fixtures"


class TestOutputWriter:
    def test_preserves_original_columns(self, tmp_path):
        rubric = parse_rubric(FIXTURES / "rubric.xlsx")
        qids = [q.question_id for q in rubric]
        students_raw = parse_student_responses(FIXTURES / "responses.xlsx", qids)

        # Create mock results
        results = []
        for s in students_raw:
            qr = {}
            for qid in qids:
                qr[qid] = QuestionResult(
                    status="correct", score=1.0, max_score=2.0, reasoning="Test"
                )
            results.append(StudentResult(
                row_index=s.row_index,
                identity=s.identity,
                question_results=qr,
                total_score=6.0,
                flagged_questions=[],
            ))

        output = tmp_path / "output.xlsx"
        write_results(FIXTURES / "responses.xlsx", results, rubric, output)

        # Verify output
        wb = load_workbook(output)
        ws = wb.active
        headers = [cell.value for cell in ws[1]]

        # Original columns preserved
        assert "Name" in headers
        assert "Roll Number" in headers
        assert "Response Q1" in headers

        # New columns added
        assert "Right answer Q1" in headers
        assert "Total_Score" in headers
        assert "Flagged_Questions" in headers

        # Check that original data is intact
        assert ws.cell(row=2, column=1).value == "Alice Smith"
        assert str(ws.cell(row=2, column=2).value) == "101"

        # Check result JSON is valid
        right_ans_col = headers.index("Right answer Q1") + 1
        json_str = ws.cell(row=2, column=right_ans_col).value
        data = json.loads(json_str)
        assert data["Status"] == "correct"
        assert data["Score"] == 1.0

        # Check total score
        total_col = headers.index("Total_Score") + 1
        assert ws.cell(row=2, column=total_col).value == 6.0

        wb.close()

    def test_handles_flagged_questions(self, tmp_path):
        rubric = parse_rubric(FIXTURES / "rubric.xlsx")
        qids = [q.question_id for q in rubric]

        results = [StudentResult(
            row_index=2,
            identity={"Name": "Alice"},
            question_results={
                qid: QuestionResult(status="flagged", score=0, max_score=2, reasoning="Flag", uncertainty_flag=True)
                for qid in qids
            },
            total_score=0.0,
            flagged_questions=qids,
        )]

        output = tmp_path / "output_flagged.xlsx"
        write_results(FIXTURES / "responses.xlsx", results, rubric, output)

        wb = load_workbook(output)
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        flagged_col = headers.index("Flagged_Questions") + 1
        val = ws.cell(row=2, column=flagged_col).value
        assert "Q1" in val
        assert "Q5" in val
        wb.close()
