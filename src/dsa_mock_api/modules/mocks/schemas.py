from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

from dsa_mock_api.common.enums import (
    CollectionType,
    Difficulty,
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


class MockSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    collection: CollectionType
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
