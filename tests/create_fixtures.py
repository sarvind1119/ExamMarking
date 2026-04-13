"""Script to generate test fixture Excel files."""
from pathlib import Path
from openpyxl import Workbook


FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURES_DIR.mkdir(exist_ok=True)


def create_rubric():
    wb = Workbook()
    ws = wb.active
    ws.title = "Rubric"

    headers = [
        "QuestionID", "QuestionText", "QuestionType", "MaxMarks",
        "AnswerKey", "Rubric", "Tolerance", "MandatoryConcepts", "DeductionRules"
    ]
    ws.append(headers)

    # Objective - exact match
    ws.append(["Q1", "What is the capital of France?", "objective", 2, "Paris", "", "", "", ""])
    # Objective - numeric with tolerance
    ws.append(["Q2", "What is 2+2?", "objective", 1, "4", "", "0.5", "", ""])
    # Objective - multi-select
    ws.append(["Q3", "Which are prime numbers: 2,3,4,5?", "objective", 4, "2,3,5", "", "", "", ""])
    # Objective - regex
    ws.append(["Q4", "Write the chemical formula for water", "objective", 1, "H2O", "", "regex:h2o|H2O|h₂o", "", ""])
    # Subjective
    ws.append(["Q5", "Explain photosynthesis in 2-3 sentences.", "subjective", 5,
               "Photosynthesis is the process by which plants convert sunlight into energy.",
               "Award marks for: mentioning sunlight, CO2, water, glucose, oxygen. Partial credit for incomplete explanations.",
               "", "sunlight, CO2, glucose, oxygen",
               "Deduct 1 mark if oxygen is not mentioned as a byproduct."])
    # Subjective
    ws.append(["Q6", "Describe Newton's second law of motion.", "subjective", 3,
               "F = ma. Force equals mass times acceleration.",
               "Must state the formula and explain each variable.",
               "", "F=ma, force, mass, acceleration", ""])

    wb.save(FIXTURES_DIR / "rubric.xlsx")
    wb.close()


def create_student_responses():
    wb = Workbook()
    ws = wb.active
    ws.title = "Responses"

    headers = [
        "Name", "Roll Number", "Response Q1", "Response Q2",
        "Response Q3", "Response Q4", "Response Q5", "Response Q6"
    ]
    ws.append(headers)

    # Student 1: mostly correct
    ws.append([
        "Alice Smith", "101",
        "Paris", "4", "2, 3, 5", "H2O",
        "Photosynthesis is when plants use sunlight to convert CO2 and water into glucose and oxygen.",
        "F = ma. Force is the product of mass and acceleration."
    ])

    # Student 2: mixed
    ws.append([
        "Bob Jones", "102",
        "London", "4.3", "2, 4", "h2o",
        "Plants make food from the sun.",
        "Newton said objects in motion stay in motion."
    ])

    # Student 3: mostly wrong / empty
    ws.append([
        "Charlie Brown", "103",
        "", "5", "1, 2", "NaCl",
        "",
        "Force equals mass times velocity."
    ])

    wb.save(FIXTURES_DIR / "responses.xlsx")
    wb.close()


def create_malformed_rubric():
    wb = Workbook()
    ws = wb.active
    # Missing required columns
    ws.append(["QuestionID", "QuestionText"])
    ws.append(["Q1", "Some question"])
    wb.save(FIXTURES_DIR / "rubric_malformed.xlsx")
    wb.close()


def create_malformed_responses():
    wb = Workbook()
    ws = wb.active
    # No Response columns
    ws.append(["Name", "Roll Number", "Grade"])
    ws.append(["Alice", "101", "A"])
    wb.save(FIXTURES_DIR / "responses_malformed.xlsx")
    wb.close()


if __name__ == "__main__":
    create_rubric()
    create_student_responses()
    create_malformed_rubric()
    create_malformed_responses()
    print(f"Fixtures created in {FIXTURES_DIR}")
