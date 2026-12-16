from datetime import datetime
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    model_validator,
)

from dsa_mock_api.common.enums import (
    AttemptStatus,
    CoachPickSlot,
    CollectionType,
    Difficulty,
    MockSessionKind,
    MockSessionStatus,
)


class MockCreate(BaseModel):
    collection: CollectionType
    question_count: int = Field(ge=1, le=150)
    # Omit topic_ids to include every topic represented in this collection.
    topic_ids: list[PositiveInt] | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def topic_ids_must_be_unique(self):
        if self.topic_ids is not None and len(set(self.topic_ids)) != len(
            self.topic_ids
        ):
            raise ValueError("topic_ids must not contain duplicates")
        return self


class MockQuestionTopic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MockQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    difficulty: Difficulty
    topic_id: int
    topic: MockQuestionTopic
    problem_url: str | None


class SessionQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    position: int
    question: MockQuestionResponse
    # Set once the question has a code submission or was skipped.
    attempt_status: AttemptStatus | None = None
    # AI sessions only: why the question was picked, and hints taken.
    pick_slot: CoachPickSlot | None = None
    pick_reason: str | None = None
    hints_used: int = 0


class MockSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection: CollectionType
    kind: MockSessionKind = MockSessionKind.NORMAL
    total_questions: int
    selected_topic_ids: list[int] | None
    status: MockSessionStatus
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime


class MockSessionResponse(MockSessionSummary):
    session_questions: list[SessionQuestionResponse]


class MockSessionListResponse(BaseModel):
    items: list[MockSessionSummary]
    offset: int
    limit: int


class MockAnswerSubmit(BaseModel):
    status: AttemptStatus
    time_taken_seconds: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class MockAttemptResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: AttemptStatus
    time_taken_seconds: int | None
    notes: str | None
    attempted_at: datetime


class MockSessionResultQuestion(BaseModel):
    session_question_id: int
    question_id: int
    position: int
    question: MockQuestionResponse
    attempt: MockAttemptResult | None
    pick_slot: CoachPickSlot | None = None
    pick_reason: str | None = None
    hints_used: int = 0


class MockSessionResultResponse(BaseModel):
    id: int
    collection: CollectionType
    kind: MockSessionKind = MockSessionKind.NORMAL
    status: MockSessionStatus
    total_questions: int
    submitted_questions: int
    remaining_questions: int
    solved_count: int
    partially_solved_count: int
    not_solved_count: int
    skipped_count: int
    score_percentage: float
    total_time_taken_seconds: int
    started_at: datetime
    completed_at: datetime | None
    questions: list[MockSessionResultQuestion]
