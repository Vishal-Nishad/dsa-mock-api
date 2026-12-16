from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from dsa_mock_api.common.enums import (
    CoachPickSlot,
    Difficulty,
    ProgrammingLanguage,
)


class RecommendedQuestion(BaseModel):
    question_id: int
    title: str
    difficulty: Difficulty
    topic_name: str
    target_minutes: int
    reason: str


class InsightResponse(BaseModel):
    summary: str
    # "ai", "fallback" (written without AI) or "starter" (no attempts yet).
    source: str
    generated_at: datetime
    attempts_considered: int
    next_up: RecommendedQuestion | None
    retry: RecommendedQuestion | None
    # Earliest time a manual refresh is accepted.
    refresh_available_at: datetime
    # Set when the AI could not be reached and the summary was built without it.
    ai_error: str | None = None


class CoachQuotaResponse(BaseModel):
    # AI Curated Questions Mock sessions.
    daily_limit: int
    used: int
    remaining: int
    # When the oldest session in the 24-hour window stops counting.
    next_available_at: datetime | None
    active_session_id: int | None
    hints_per_question: int
    reviews_per_question: int
    # AI chat (incl. Algo Talk) and quizzes.
    chat_daily_limit: int
    chat_remaining: int
    quiz_daily_limit: int
    quiz_remaining: int


class HintRequest(BaseModel):
    # The current editor content, so the hint fits the user's attempt.
    source_code: str | None = Field(default=None, max_length=50000)
    language: ProgrammingLanguage | None = None


class HintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: int
    content: str
    created_at: datetime


class HintListResponse(BaseModel):
    hints: list[HintResponse]
    max_hints: int


class ReviewContent(BaseModel):
    time_complexity: str = Field(max_length=120)
    space_complexity: str = Field(max_length=120)
    summary: str = Field(max_length=600)
    edge_cases: list[str] = Field(default_factory=list, max_length=4)
    better_approach: str | None = Field(default=None, max_length=600)


class ReviewResponse(BaseModel):
    submission_id: int
    review: ReviewContent
    created_at: datetime
    reviews_used: int
    max_reviews: int


class DebriefQuestion(BaseModel):
    session_question_id: int
    position: int
    title: str
    difficulty: Difficulty
    topic_name: str
    pick_slot: CoachPickSlot | None
    status: str | None
    hints_used: int


class DebriefContent(BaseModel):
    went_well: str = Field(max_length=600)
    revise: str = Field(max_length=600)
    next_step: str = Field(max_length=600)


class DebriefResponse(BaseModel):
    session_id: int
    debrief: DebriefContent
    source: str
    questions: list[DebriefQuestion]


class AIUsage(BaseModel):
    chat_daily_limit: int
    chat_remaining: int
    quiz_daily_limit: int
    quiz_remaining: int


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    # Algo Talk follow-ups: the catalog topic being discussed.
    topic_key: str | None = Field(default=None, max_length=80)


class ChatResponse(AIUsage):
    reply: str


class AlgoTopic(BaseModel):
    key: str
    name: str


class AlgoGroup(BaseModel):
    track: str
    group: str
    topics: list[AlgoTopic]


class AlgoExplanationResponse(BaseModel):
    key: str
    name: str
    group: str
    track: str
    content: str


class QuizTopic(BaseModel):
    key: str
    label: str


class QuizCreate(BaseModel):
    topic: str = Field(max_length=50)
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    count: Literal[5, 10] = 5


class QuizAnswer(BaseModel):
    index: int = Field(ge=0, le=49)
    choice: int = Field(ge=0, le=3)


class QuizQuestion(BaseModel):
    index: int
    question: str
    code: str | None
    options: list[str]
    chosen_index: int | None
    # Revealed once the question is answered.
    answer_index: int | None
    explanation: str | None
    correct: bool | None


class QuizSummary(BaseModel):
    id: int
    topic: str
    topic_label: str
    difficulty: str
    total: int
    answered: int
    score: int
    completed: bool
    created_at: datetime


class QuizResponse(QuizSummary):
    questions: list[QuizQuestion]
