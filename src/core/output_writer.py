from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from src.models import RubricQuestion, StudentResult


def write_results(
    original_file: Path,
    students: list[StudentResult],
    rubric: list[RubricQuestion],
    output_path: Path,
) -> Path:
    """Write scored results to a new Excel file, preserving all original columns.

    Appends per-question 'Right answer <QID>' JSON columns,
    plus Total_Score and Flagged_Questions aggregate columns.
    """
    wb = load_workbook(original_file)
    ws = wb.active

    # Build a map from row_index to StudentResult for fast lookup
    result_by_row: dict[int, StudentResult] = {s.row_index: s for s in students}

    # Determine the first empty column (after all existing columns)
    header_row = list(ws.iter_rows(min_row=1, max_row=1, values_only=True))[0]
    next_col = len(header_row) + 1

    # Write headers for result columns
    question_col_map: dict[str, int] = {}  # QuestionID -> column index
    for i, q in enumerate(rubric):
        col = next_col + i
        ws.cell(row=1, column=col, value=f"Right answer {q.question_id}")
        question_col_map[q.question_id] = col

    total_col = next_col + len(rubric)
    flagged_col = total_col + 1
    ws.cell(row=1, column=total_col, value="Total_Score")
    ws.cell(row=1, column=flagged_col, value="Flagged_Questions")

    # Write result data for each student row
    for row_idx in range(2, ws.max_row + 1):
        result = result_by_row.get(row_idx)
        if result is None:
            continue

        # Per-question JSON
        for qid, col in question_col_map.items():
            qr = result.question_results.get(qid)
            if qr:
                ws.cell(row=row_idx, column=col, value=qr.to_json_str())
            else:
                ws.cell(row=row_idx, column=col, value="")

        # Aggregates
        ws.cell(row=row_idx, column=total_col, value=result.total_score)
        flagged = ", ".join(result.flagged_questions) if result.flagged_questions else ""
        ws.cell(row=row_idx, column=flagged_col, value=flagged)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    wb.close()
    return output_path
