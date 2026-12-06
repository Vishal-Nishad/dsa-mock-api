from datetime import datetime

from pydantic import BaseModel

from dsa_mock_api.common.enums import (
    AttemptStatus,
    CollectionType,
    MockSessionStatus,
)


class QuestionProgress(BaseModel):
    total_questions: int
    attempted_questions: int
    solved_questions: int
    unattempted_questions: int
    attempted_not_solved_questions: int
    completion_percentage: float


class MockSessionProgress(BaseModel):
    total_sessions: int
    completed_sessions: int
    in_progress_sessions: int
    abandoned_sessions: int


class RecentAttemptResponse(BaseModel):
    id: int
    question_id: int
    question_title: str
    topic_name: str
    status: AttemptStatus
    time_taken_seconds: int | None
    attempted_at: datetime


class ProgressOverviewResponse(BaseModel):
    question_progress: QuestionProgress
    mock_sessions: MockSessionProgress
    total_attempts: int
    recent_attempts: list[RecentAttemptResponse]


class CollectionProgressResponse(BaseModel):
    collection: CollectionType
    total_questions: int
    attempted_questions: int
    solved_questions: int
    unattempted_questions: int
    attempted_not_solved_questions: int
    completion_percentage: float


class TopicProgressResponse(BaseModel):
    topic_id: int
    topic_name: str
    total_questions: int
    attempted_questions: int
    solved_questions: int
    unattempted_questions: int
    attempted_not_solved_questions: int
    completion_percentage: float
