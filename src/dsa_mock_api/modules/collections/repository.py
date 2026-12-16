from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.database.models import Question, Topic


def _base_question_statement(collection: CollectionType):
    statement = (
        select(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )

    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))

    return statement


def count_questions(
    db: Session,
    collection: CollectionType,
    *,
    topic_id: int | None = None,
    difficulty: Difficulty | None = None,
) -> int:
    statement = (
        select(func.count(Question.id))
        .select_from(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )

    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))

    if topic_id is not None:
        statement = statement.where(Question.topic_id == topic_id)
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)

    return int(db.scalar(statement) or 0)


def list_questions(
    db: Session,
    collection: CollectionType,
    *,
    offset: int,
    limit: int,
    topic_id: int | None = None,
    difficulty: Difficulty | None = None,
) -> list[Question]:
    statement = _base_question_statement(collection).options(
        selectinload(Question.topic)
    )

    if topic_id is not None:
        statement = statement.where(Question.topic_id == topic_id)
    if difficulty is not None:
        statement = statement.where(Question.difficulty == difficulty)

    statement = (
        statement.order_by(Question.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def difficulty_counts(
    db: Session,
    collection: CollectionType,
) -> dict[Difficulty, int]:
    statement = (
        select(Question.difficulty, func.count(Question.id))
        .select_from(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
        .group_by(Question.difficulty)
    )

    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))

    return {difficulty: int(count) for difficulty, count in db.execute(statement)}


def topic_counts(
    db: Session,
    collection: CollectionType,
) -> list[dict]:
    statement = (
        select(
            Topic.id,
            Topic.name,
            func.count(Question.id).label("question_count"),
        )
        .select_from(Question)
        .join(Question.topic)
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
        .group_by(Topic.id, Topic.name)
        .order_by(Topic.name.asc())
    )

    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))

    return [
        {
            "topic_id": topic_id,
            "topic_name": topic_name,
            "question_count": int(question_count),
        }
        for topic_id, topic_name, question_count in db.execute(statement)
    ]
