from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from dsa_mock_api.common.enums import AttemptStatus, Difficulty


class AttemptCreate(BaseModel):
    question_id: int = Field(gt=0)
    status: AttemptStatus
    time_taken_seconds: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=5000)
    session_question_id: int | None = Field(default=None, gt=0)

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class AttemptQuestionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    difficulty: Difficulty
    topic_id: int


class AttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    question: AttemptQuestionSummary
    session_question_id: int | None
    status: AttemptStatus
    time_taken_seconds: int | None
    notes: str | None
    attempted_at: datetime
