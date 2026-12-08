from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import AttemptStatus

from dsa_mock_api.database.models import (
    Attempt,
    MockSession,
    Question,
    SessionQuestion,
    Topic,
)


def get_active_question(db: Session, question_id: int) -> Question | None:
    statement = (
        select(Question)
        .join(Question.topic)
        .where(
            Question.id == question_id,
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )
    return db.scalar(statement)


def get_session_question(
    db: Session,
    session_question_id: int,
) -> SessionQuestion | None:
    statement = (
        select(SessionQuestion)
        .options(selectinload(SessionQuestion.session))
        .where(SessionQuestion.id == session_question_id)
    )
    return db.scalar(statement)



def lock_user_mock_session(
    db: Session,
    *,
    user_id: int,
    session_id: int,
) -> MockSession | None:
    statement = (
        select(MockSession)
        .where(
            MockSession.id == session_id,
            MockSession.user_id == user_id,
        )
        .with_for_update()
    )
    return db.scalar(statement)


def create_attempt(
    db: Session,
    *,
    user_id: int,
    question_id: int,
    status: AttemptStatus,
    time_taken_seconds: int | None,
    notes: str | None,
    session_question_id: int | None,
) -> Attempt:
    attempt = Attempt(
        user_id=user_id,
        question_id=question_id,
        status=status,
        time_taken_seconds=time_taken_seconds,
        notes=notes,
        session_question_id=session_question_id,
    )
    db.add(attempt)
    db.flush()
    return attempt


def _attempt_query():
    return select(Attempt).options(selectinload(Attempt.question))


def list_user_attempts(
    db: Session,
    *,
    user_id: int,
    offset: int,
    limit: int,
    question_id: int | None = None,
    attempt_status: AttemptStatus | None = None,
) -> list[Attempt]:
    statement = _attempt_query().where(Attempt.user_id == user_id)
    if question_id is not None:
        statement = statement.where(Attempt.question_id == question_id)
    if attempt_status is not None:
        statement = statement.where(Attempt.status == attempt_status)
    statement = (
        statement.order_by(Attempt.attempted_at.desc(), Attempt.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def get_user_attempt(
    db: Session,
    *,
    user_id: int,
    attempt_id: int,
) -> Attempt | None:
    statement = _attempt_query().where(
        Attempt.id == attempt_id,
        Attempt.user_id == user_id,
    )
    return db.scalar(statement)
