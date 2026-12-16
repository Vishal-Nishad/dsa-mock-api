from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.coach import service, talk
from dsa_mock_api.modules.coach.catalog import algo_catalog
from dsa_mock_api.modules.coach.schemas import (
    AlgoExplanationResponse,
    AlgoGroup,
    ChatRequest,
    ChatResponse,
    CoachQuotaResponse,
    DebriefResponse,
    HintListResponse,
    HintRequest,
    HintResponse,
    InsightResponse,
    QuizAnswer,
    QuizCreate,
    QuizResponse,
    QuizSummary,
    QuizTopic,
    ReviewResponse,
)
from dsa_mock_api.modules.mocks.schemas import MockSessionResponse

router = APIRouter(prefix="/coach", tags=["AI Coach"])

ProgressReader = Annotated[AuthUser, Depends(require_permission("progress", "read"))]
MockReader = Annotated[AuthUser, Depends(require_permission("mocks", "read"))]
MockCreator = Annotated[AuthUser, Depends(require_permission("mocks", "create"))]
DB = Annotated[Session, Depends(get_db)]


@router.get("/insights", response_model=InsightResponse)
def get_insights(db: DB, current_user: ProgressReader):
    """The dashboard's AI overview. Rewritten only after new attempts."""
    return service.get_insight(db, current_user.id)


@router.post("/insights/refresh", response_model=InsightResponse)
def refresh_insights(db: DB, current_user: ProgressReader):
    """Rewrite the overview now (once per cooldown)."""
    return service.get_insight(db, current_user.id, force=True)


@router.get("/quota", response_model=CoachQuotaResponse)
def get_quota(db: DB, current_user: MockReader):
    return {
        **service.get_quota(db, current_user.id),
        **talk.usage(db, current_user.id),
    }


@router.post(
    "/sessions",
    response_model=MockSessionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "An unfinished AI session was resumed"}},
)
def start_session(db: DB, current_user: MockCreator, response: Response):
    """Start an AI session of 3 picked questions, or resume the unfinished one."""
    mock_session, created = service.start_session(db, current_user.id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return mock_session


@router.get(
    "/sessions/{session_id}/questions/{session_question_id}/hints",
    response_model=HintListResponse,
)
def list_hints(
    session_id: int, session_question_id: int, db: DB, current_user: MockReader
):
    return service.list_hints(db, current_user.id, session_id, session_question_id)


@router.post(
    "/sessions/{session_id}/questions/{session_question_id}/hints",
    response_model=HintResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_hint(
    session_id: int,
    session_question_id: int,
    data: HintRequest,
    db: DB,
    current_user: MockCreator,
):
    return service.request_hint(
        db,
        current_user.id,
        session_id,
        session_question_id,
        source_code=data.source_code,
        language=data.language.value if data.language else None,
    )


@router.get("/sessions/{session_id}/debrief", response_model=DebriefResponse)
def get_debrief(session_id: int, db: DB, current_user: MockReader):
    return service.get_debrief(db, current_user.id, session_id)


@router.get("/submissions/{submission_id}/review", response_model=ReviewResponse)
def get_review(submission_id: int, db: DB, current_user: MockReader):
    return service.get_review(db, current_user.id, submission_id)


@router.post("/submissions/{submission_id}/review", response_model=ReviewResponse)
def request_review(submission_id: int, db: DB, current_user: MockCreator):
    """Review a submission of an AI session (stored; one per submission)."""
    return service.request_review(db, current_user.id, submission_id)


# --------------------------------------------------------------------------
# AI chat, Algo Talk, AI Mock Quiz
# --------------------------------------------------------------------------


@router.post("/chat", response_model=ChatResponse)
def chat(data: ChatRequest, db: DB, current_user: MockCreator):
    """Answer the last user message of a conversation (kept by the client)."""
    return talk.chat(
        db,
        current_user.id,
        [message.model_dump() for message in data.messages],
        data.topic_key,
    )


@router.get("/algo-talk/topics", response_model=list[AlgoGroup])
def list_algo_topics(current_user: MockReader):
    return algo_catalog()


@router.get("/algo-talk/topics/{key}", response_model=AlgoExplanationResponse)
def get_algo_explanation(key: str, db: DB, current_user: MockCreator):
    """A short explanation, written once by the AI and shared by all users."""
    return talk.algo_explanation(db, current_user.id, key)


@router.get("/quizzes/topics", response_model=list[QuizTopic])
def list_quiz_topics(current_user: MockReader):
    return talk.quiz_topics()


@router.post(
    "/quizzes", response_model=QuizResponse, status_code=status.HTTP_201_CREATED
)
def create_quiz(data: QuizCreate, db: DB, current_user: MockCreator):
    return talk.create_quiz(
        db,
        current_user.id,
        topic_key=data.topic,
        difficulty=data.difficulty,
        count=data.count,
    )


@router.get("/quizzes", response_model=list[QuizSummary])
def list_quizzes(
    db: DB, current_user: MockReader, limit: int = Query(default=10, ge=1, le=50)
):
    return talk.list_quizzes(db, current_user.id, limit)


@router.get("/quizzes/{quiz_id}", response_model=QuizResponse)
def get_quiz(quiz_id: int, db: DB, current_user: MockReader):
    return talk.get_quiz(db, current_user.id, quiz_id)


@router.post("/quizzes/{quiz_id}/answers", response_model=QuizResponse)
def answer_quiz(quiz_id: int, data: QuizAnswer, db: DB, current_user: MockCreator):
    """Answer one question; its correct option and explanation are revealed."""
    return talk.answer_quiz(
        db, current_user.id, quiz_id, index=data.index, choice=data.choice
    )
