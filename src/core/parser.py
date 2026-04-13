from __future__ import annotations

import re
from pathlib import Path

from openpyxl import load_workbook

from src.models import QuestionType, RubricQuestion, StudentResponse

# Expected rubric column names (case-insensitive matching)
RUBRIC_REQUIRED = {"questionid", "questiontype", "maxmarks", "answerkey"}
RUBRIC_OPTIONAL = {
    "questiontext", "rubric", "tolerance", "mandatoryconcepts", "deductionrules"
}

# Pattern for detecting response columns in student file
RESPONSE_COL_PATTERN = re.compile(r"^Response\s+(.+)$", re.IGNORECASE)


def _normalize_header(h: str) -> str:
    return re.sub(r"[_\s]+", "", h.strip()).lower()


def _build_column_map(headers: list[str], required: set[str], optional: set[str]) -> dict[str, int]:
    """Map normalized column names to their 0-based index."""
    col_map: dict[str, int] = {}
    for idx, h in enumerate(headers):
        norm = _normalize_header(h)
        if norm in required or norm in optional:
            col_map[norm] = idx
    missing = required - set(col_map.keys())
    if missing:
        raise ValueError(
            f"Rubric file is missing required columns: {', '.join(sorted(missing))}. "
            f"Found columns: {', '.join(headers)}"
        )
    return col_map


def parse_rubric(file_path: Path) -> list[RubricQuestion]:
    """Parse the answer-key/rubric Excel file into RubricQuestion objects."""
    wb = load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if len(rows) < 2:
        raise ValueError("Rubric file must have a header row and at least one question row.")

    headers = [str(c) if c is not None else "" for c in rows[0]]
    col_map = _build_column_map(headers, RUBRIC_REQUIRED, RUBRIC_OPTIONAL)

    def _get(row: tuple, key: str) -> str:
        idx = col_map.get(key)
        if idx is None or idx >= len(row) or row[idx] is None:
            return ""
        return str(row[idx]).strip()

    questions: list[RubricQuestion] = []
    for row_num, row in enumerate(rows[1:], start=2):
        qid = _get(row, "questionid")
        if not qid:
            continue  # skip blank rows

        qtype_raw = _get(row, "questiontype").lower()
        if qtype_raw not in ("objective", "subjective"):
            raise ValueError(
                f"Row {row_num}: QuestionType must be 'objective' or 'subjective', got '{qtype_raw}'."
            )

        max_marks_raw = _get(row, "maxmarks")
        try:
            max_marks = float(max_marks_raw)
        except ValueError:
            raise ValueError(f"Row {row_num}: MaxMarks must be a number, got '{max_marks_raw}'.")

        questions.append(RubricQuestion(
            question_id=qid,
            question_text=_get(row, "questiontext"),
            question_type=QuestionType(qtype_raw),
            max_marks=max_marks,
            answer_key=_get(row, "answerkey"),
            rubric=_get(row, "rubric"),
            tolerance=_get(row, "tolerance"),
            mandatory_concepts=_get(row, "mandatoryconcepts"),
            deduction_rules=_get(row, "deductionrules"),
        ))

    if not questions:
        raise ValueError("Rubric file contains no valid question rows.")

    return questions


def parse_student_responses(file_path: Path, question_ids: list[str]) -> list[StudentResponse]:
    """Parse student response Excel file.

    Detects identity columns (everything that doesn't match 'Response <QID>')
    and response columns. Returns structured StudentResponse objects.
    """
    wb = load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if len(rows) < 2:
        raise ValueError("Student response file must have a header row and at least one student row.")

    headers = [str(c) if c is not None else "" for c in rows[0]]

    # Classify columns as identity or response
    identity_cols: list[tuple[int, str]] = []  # (index, header_name)
    response_cols: list[tuple[int, str]] = []  # (index, question_id)

    for idx, h in enumerate(headers):
        match = RESPONSE_COL_PATTERN.match(h.strip())
        if match:
            response_cols.append((idx, match.group(1).strip()))
        elif h.strip():
            identity_cols.append((idx, h.strip()))

    if not response_cols:
        raise ValueError(
            "No response columns found. Expected columns named 'Response <QuestionID>' "
            f"(e.g., 'Response Q1'). Found columns: {', '.join(headers)}"
        )

    # Validate that response columns match rubric question IDs
    response_qids = {qid for _, qid in response_cols}
    expected_qids = set(question_ids)
    missing_in_responses = expected_qids - response_qids
    if missing_in_responses:
        raise ValueError(
            f"Student response file is missing columns for questions: "
            f"{', '.join(sorted(missing_in_responses))}. "
            f"Expected 'Response <QID>' columns for each question in the rubric."
        )

    students: list[StudentResponse] = []
    for row_idx, row in enumerate(rows[1:], start=2):
        # Skip completely empty rows
        if all(c is None or str(c).strip() == "" for c in row):
            continue

        identity = {}
        for col_idx, col_name in identity_cols:
            val = row[col_idx] if col_idx < len(row) else None
            identity[col_name] = str(val).strip() if val is not None else ""

        responses = {}
        for col_idx, qid in response_cols:
            val = row[col_idx] if col_idx < len(row) else None
            responses[qid] = str(val).strip() if val is not None else ""

        students.append(StudentResponse(
            row_index=row_idx,
            identity=identity,
            responses=responses,
        ))

    if not students:
        raise ValueError("Student response file contains no student data rows.")

    return students
