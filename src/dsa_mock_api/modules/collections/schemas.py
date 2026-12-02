from pydantic import BaseModel

from dsa_mock_api.common.enums import CollectionType
from dsa_mock_api.modules.questions.schemas import QuestionResponse


class CollectionSummary(BaseModel):
    name: CollectionType
    description: str
    total_questions: int


class TopicQuestionCount(BaseModel):
    topic_id: int
    topic_name: str
    question_count: int


class CollectionStats(BaseModel):
    name: CollectionType
    total_questions: int
    easy: int
    medium: int
    hard: int
    topic_breakdown: list[TopicQuestionCount]


class CollectionQuestionsResponse(BaseModel):
    items: list[QuestionResponse]
    total: int
    offset: int
    limit: int


class CollectionNameResponse(BaseModel):
    name: CollectionType
    description: str
    total_questions: int
