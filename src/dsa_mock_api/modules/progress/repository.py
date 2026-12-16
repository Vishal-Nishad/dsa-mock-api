from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from dsa_mock_api.common.enums import (
    AttemptStatus,
    CollectionType,
    MockSessionStatus,
)
from dsa_mock_api.database.models import Attempt, MockSession, Question, Topic


def _attempt_stats_subquery(user_id: int):
    """
    One row per question attempted by this user.

    solved_ever is true if the user has at least one SOLVED attempt for the
    question. Repeated attempts therefore do not inflate question progress.
    """
    return (
        select(
            Attempt.question_id.label("question_id"),
            func.count(Attempt.id).label("attempt_count"),
            func.max(
                case(
                    (Attempt.status == AttemptStatus.SOLVED, 1),
                    else_=0,
                )
            ).label("solved_ever"),
            func.max(Attempt.attempted_at).label("last_attempted_at"),
        )
        .where(Attempt.user_id == user_id)
        .group_by(Attempt.question_id)
        .subquery()
    )


def _apply_collection_filter(statement, collection: CollectionType):
    if collection == CollectionType.BLIND_75:
        statement = statement.where(Question.is_blind_75.is_(True))
    elif collection == CollectionType.TOP_150:
        statement = statement.where(Question.is_top_150.is_(True))
    elif collection == CollectionType.NEETCODE_150:
        statement = statement.where(Question.is_neetcode_150.is_(True))
    return statement


def _question_metrics_statement(
    user_id: int,
    collection: CollectionType,
):
    attempt_stats = _attempt_stats_subquery(user_id)

    statement = (
        select(
            func.count(Question.id).label("total_questions"),
            func.coalesce(
                func.sum(
                    case(
                        (attempt_stats.c.question_id.is_not(None), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("attempted_questions"),
            func.coalesce(
                func.sum(
                    case(
                        (attempt_stats.c.solved_ever == 1, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("solved_questions"),
        )
        .select_from(Question)
        .join(Question.topic)
        .outerjoin(
            attempt_stats,
            attempt_stats.c.question_id == Question.id,
        )
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
    )

    return _apply_collection_filter(statement, collection)


def get_question_metrics(
    db: Session,
    *,
    user_id: int,
    collection: CollectionType = CollectionType.ALL,
) -> dict[str, int]:
    row = db.execute(
        _question_metrics_statement(user_id, collection)
    ).one()

    total = int(row.total_questions or 0)
    attempted = int(row.attempted_questions or 0)
    solved = int(row.solved_questions or 0)

    return {
        "total_questions": total,
        "attempted_questions": attempted,
        "solved_questions": solved,
        "unattempted_questions": total - attempted,
        "attempted_not_solved_questions": attempted - solved,
    }


def get_topic_metrics(
    db: Session,
    *,
    user_id: int,
    collection: CollectionType,
) -> list[dict[str, int | str]]:
    attempt_stats = _attempt_stats_subquery(user_id)

    statement = (
        select(
            Topic.id.label("topic_id"),
            Topic.name.label("topic_name"),
            func.count(Question.id).label("total_questions"),
            func.coalesce(
                func.sum(
                    case(
                        (attempt_stats.c.question_id.is_not(None), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("attempted_questions"),
            func.coalesce(
                func.sum(
                    case(
                        (attempt_stats.c.solved_ever == 1, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("solved_questions"),
        )
        .select_from(Question)
        .join(Question.topic)
        .outerjoin(
            attempt_stats,
            attempt_stats.c.question_id == Question.id,
        )
        .where(
            Question.is_active.is_(True),
            Topic.is_active.is_(True),
        )
        .group_by(Topic.id, Topic.name)
        .order_by(Topic.name.asc())
    )
    statement = _apply_collection_filter(statement, collection)

    results = []
    for row in db.execute(statement):
        total = int(row.total_questions or 0)
        attempted = int(row.attempted_questions or 0)
        solved = int(row.solved_questions or 0)
        results.append(
            {
                "topic_id": row.topic_id,
                "topic_name": row.topic_name,
                "total_questions": total,
                "attempted_questions": attempted,
                "solved_questions": solved,
                "unattempted_questions": total - attempted,
                "attempted_not_solved_questions": attempted - solved,
            }
        )
    return results


def get_mock_session_metrics(
    db: Session,
    *,
    user_id: int,
) -> dict[str, int]:
    statement = (
        select(
            func.count(MockSession.id).label("total_sessions"),
            func.coalesce(
                func.sum(
                    case(
                        (MockSession.status == MockSessionStatus.COMPLETED, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("completed_sessions"),
            func.coalesce(
                func.sum(
                    case(
                        (MockSession.status == MockSessionStatus.IN_PROGRESS, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("in_progress_sessions"),
            func.coalesce(
                func.sum(
                    case(
                        (MockSession.status == MockSessionStatus.ABANDONED, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("abandoned_sessions"),
        )
        .where(MockSession.user_id == user_id)
    )
    row = db.execute(statement).one()
    return {
        "total_sessions": int(row.total_sessions or 0),
        "completed_sessions": int(row.completed_sessions or 0),
        "in_progress_sessions": int(row.in_progress_sessions or 0),
        "abandoned_sessions": int(row.abandoned_sessions or 0),
    }


def count_user_attempts(db: Session, *, user_id: int) -> int:
    statement = select(func.count(Attempt.id)).where(
        Attempt.user_id == user_id
    )
    return int(db.scalar(statement) or 0)


def get_recent_attempts(
    db: Session,
    *,
    user_id: int,
    limit: int,
) -> list[dict]:
    statement = (
        select(Attempt)
        .options(
            selectinload(Attempt.question).selectinload(Question.topic)
        )
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.attempted_at.desc(), Attempt.id.desc())
        .limit(limit)
    )

    attempts = db.scalars(statement).all()
    return [
        {
            "id": attempt.id,
            "question_id": attempt.question_id,
            "question_title": attempt.question.title,
            "topic_name": attempt.question.topic.name,
            "status": attempt.status,
            "time_taken_seconds": attempt.time_taken_seconds,
            "attempted_at": attempt.attempted_at,
        }
        for attempt in attempts
    ]
