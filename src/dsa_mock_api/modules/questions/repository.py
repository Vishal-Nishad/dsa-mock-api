from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.database.models import Question, Topic


def get_question_by_id(db: Session, question_id: int) -> Question | None:
    statement = (
        select(Question)
        .options(selectinload(Question.topic), selectinload(Question.test_cases))
        .where(Question.id == question_id)
    )
    return db.scalar(statement)


def get_question_by_leetcode_id(
    db: Session,
    leetcode_id: int,
    *,
    exclude_question_id: int | None = None,
) -> Question | None:
    statement = select(Question).where(Question.leetcode_id == leetcode_id)
    if exclude_question_id is not None:
        statement = statement.where(Question.id != exclude_question_id)
    return db.scalar(statement)


def list_active_questions(
    db: Session,
    *,
    offset: int,
    limit: int,
    topic_id: int | None = None,
    difficulty: Difficulty | None = None,
    collection: CollectionType | None = None,
) -> list[Question]:
    statement = (
        select(Question)
        .join(Question.topic)
        .options(selectinload(Question.topic), selectinload(Question.test_cases))
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )

    if topic_id is not None:
        statement = statement.where(Question.topic_id == topic_id)
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)
    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))

    statement = (
        statement.order_by(Question.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def get_active_question(db: Session, question_id: int) -> Question | None:
    statement = (
        select(Question)
        .join(Question.topic)
        .options(selectinload(Question.topic), selectinload(Question.test_cases))
        .where(
            Question.id == question_id,
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )
    return db.scalar(statement)


def create_question(db: Session, **values) -> Question:
    question = Question(**values)
    db.add(question)
    db.flush()
    return question


def update_question(
    db: Session,
    question: Question,
    values: dict,
) -> Question:
    for field, value in values.items():
        setattr(question, field, value)
    db.flush()
    return question


def deactivate_question(db: Session, question: Question) -> None:
    question.is_active = False
    db.flush()
