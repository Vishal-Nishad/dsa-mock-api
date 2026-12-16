from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import CollectionType
from dsa_mock_api.database.models import (
    Attempt,
    MockSession,
    Question,
    SessionQuestion,
    Topic,
)


def _apply_collection_filter(statement, collection: CollectionType):
    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))
    return statement


def _eligible_question_statement(collection: CollectionType, topic_ids: list[int]):
    statement = (
        select(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
            Question.topic_id.in_(topic_ids),
        )
    )
    return _apply_collection_filter(statement, collection)


def get_eligible_topic_ids(
    db: Session,
    collection: CollectionType,
) -> list[int]:
    statement = (
        select(Question.topic_id)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
        .distinct()
        .order_by(Question.topic_id.asc())
    )
    statement = _apply_collection_filter(statement, collection)
    return list(db.scalars(statement).all())


def count_eligible_questions(
    db: Session,
    collection: CollectionType,
    topic_ids: list[int],
) -> int:
    statement = (
        select(func.count(Question.id))
        .select_from(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
            Question.topic_id.in_(topic_ids),
        )
    )
    statement = _apply_collection_filter(statement, collection)
    return int(db.scalar(statement) or 0)


def _latest_attempts_subquery(user_id: int):
    return (
        select(
            Attempt.question_id.label("question_id"),
            func.max(Attempt.attempted_at).label("last_attempted_at"),
        )
        .where(Attempt.user_id == user_id)
        .group_by(Attempt.question_id)
        .subquery()
    )


def select_unattempted_questions(
    db: Session,
    *,
    user_id: int,
    collection: CollectionType,
    topic_ids: list[int],
    limit: int,
) -> list[Question]:
    latest_attempts = _latest_attempts_subquery(user_id)
    statement = (
        _eligible_question_statement(collection, topic_ids)
        .outerjoin(
            latest_attempts,
            latest_attempts.c.question_id == Question.id,
        )
        .where(latest_attempts.c.question_id.is_(None))
        .options(selectinload(Question.topic))
        # PostgreSQL RANDOM(); SQLite RANDOM() in tests.
        .order_by(func.random())
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def select_previously_attempted_questions(
    db: Session,
    *,
    user_id: int,
    collection: CollectionType,
    topic_ids: list[int],
    limit: int,
) -> list[Question]:
    latest_attempts = _latest_attempts_subquery(user_id)
    statement = (
        _eligible_question_statement(collection, topic_ids)
        .join(
            latest_attempts,
            latest_attempts.c.question_id == Question.id,
        )
        .options(selectinload(Question.topic))
        .order_by(
            latest_attempts.c.last_attempted_at.asc(),
            Question.id.asc(),
        )
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def create_mock_session(
    db: Session,
    *,
    user_id: int,
    collection: CollectionType,
    question_count: int,
    selected_topic_ids: list[int],
) -> MockSession:
    mock_session = MockSession(
        user_id=user_id,
        collection=collection,
        total_questions=question_count,
        selected_topic_ids=selected_topic_ids,
    )
    db.add(mock_session)
    db.flush()
    return mock_session


def add_session_questions(
    db: Session,
    *,
    session_id: int,
    questions: list[Question],
) -> None:
    db.add_all(
        [
            SessionQuestion(
                session_id=session_id,
                question_id=question.id,
                position=position,
            )
            for position, question in enumerate(questions, start=1)
        ]
    )
    db.flush()


def get_user_mock_session(
    db: Session,
    *,
    user_id: int,
    session_id: int,
) -> MockSession | None:
    statement = (
        select(MockSession)
        .options(
            selectinload(MockSession.session_questions)
            .selectinload(SessionQuestion.question)
            .selectinload(Question.topic),
            selectinload(MockSession.session_questions)
            .selectinload(SessionQuestion.attempts),
            selectinload(MockSession.session_questions)
            .selectinload(SessionQuestion.hints),
        )
        .where(
            MockSession.id == session_id,
            MockSession.user_id == user_id,
        )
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


def get_session_question(
    db: Session,
    *,
    session_id: int,
    session_question_id: int,
) -> SessionQuestion | None:
    statement = select(SessionQuestion).where(
        SessionQuestion.id == session_question_id,
        SessionQuestion.session_id == session_id,
    )
    return db.scalar(statement)



def get_session_question_attempt(
    db: Session,
    session_question_id: int,
) -> Attempt | None:
    statement = select(Attempt).where(
        Attempt.session_question_id == session_question_id
    )
    return db.scalar(statement)


def count_submitted_questions(db: Session, session_id: int) -> int:
    statement = (
        select(func.count(Attempt.id))
        .join(Attempt.session_question)
        .where(SessionQuestion.session_id == session_id)
    )
    return int(db.scalar(statement) or 0)


def list_user_mock_sessions(
    db: Session,
    *,
    user_id: int,
    offset: int,
    limit: int,
) -> list[MockSession]:
    statement = (
        select(MockSession)
        .where(MockSession.user_id == user_id)
        .order_by(MockSession.started_at.desc(), MockSession.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())
