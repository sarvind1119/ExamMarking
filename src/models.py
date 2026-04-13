from __future__ import annotations

import json
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class QuestionType(str, Enum):
    OBJECTIVE = "objective"
    SUBJECTIVE = "subjective"


class RubricQuestion(BaseModel):
    question_id: str
    question_text: str = ""
    question_type: QuestionType
    max_marks: float
    answer_key: str = ""
    rubric: str = ""
    tolerance: str = ""
    mandatory_concepts: str = ""
    deduction_rules: str = ""


class StudentResponse(BaseModel):
    row_index: int
    identity: dict[str, str]
    responses: dict[str, str]  # QuestionID -> answer text


class QuestionResult(BaseModel):
    status: Literal["correct", "partial", "incorrect", "flagged"] = "incorrect"
    score: float = 0.0
    max_score: float = 0.0
    reasoning: str = ""
    uncertainty_flag: bool = False

    def to_json_str(self) -> str:
        return json.dumps({
            "Status": self.status,
            "Score": self.score,
            "Reasoning": self.reasoning,
            "Uncertainty_Flag": self.uncertainty_flag,
        })


class StudentResult(BaseModel):
    row_index: int
    identity: dict[str, str]
    question_results: dict[str, QuestionResult]  # QuestionID -> result
    total_score: float = 0.0
    max_total: float = 0.0
    flagged_questions: list[str] = Field(default_factory=list)


class JobStatus(BaseModel):
    job_id: str
    status: Literal["pending", "uploading", "processing", "complete", "failed"] = "pending"
    progress: int = 0
    total: int = 0
    error: str = ""
    result_file: str = ""
