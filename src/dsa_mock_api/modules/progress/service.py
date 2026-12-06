from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType
from dsa_mock_api.modules.progress import repository


def _with_percentage(metrics: dict) -> dict:
    total = metrics["total_questions"]
    solved = metrics["solved_questions"]
    metrics["completion_percentage"] = (
        round((solved / total) * 100, 2) if total else 0.0
    )
    return metrics


def get_overview(
    db: Session,
    user_id: int,
    *,
    recent_limit: int = 10,
) -> dict:
    question_progress = _with_percentage(
        repository.get_question_metrics(
            db,
            user_id=user_id,
            collection=CollectionType.ALL,
        )
    )

    return {
        "question_progress": question_progress,
        "mock_sessions": repository.get_mock_session_metrics(
            db,
            user_id=user_id,
        ),
        "total_attempts": repository.count_user_attempts(
            db,
            user_id=user_id,
        ),
        "recent_attempts": repository.get_recent_attempts(
            db,
            user_id=user_id,
            limit=recent_limit,
        ),
    }


def get_collection_progress(
    db: Session,
    user_id: int,
) -> list[dict]:
    results = []
    for collection in CollectionType:
        metrics = repository.get_question_metrics(
            db,
            user_id=user_id,
            collection=collection,
        )
        results.append(
            {
                "collection": collection,
                **_with_percentage(metrics),
            }
        )
    return results


def get_topic_progress(
    db: Session,
    user_id: int,
    *,
    collection: CollectionType = CollectionType.ALL,
) -> list[dict]:
    results = repository.get_topic_metrics(
        db,
        user_id=user_id,
        collection=collection,
    )
    return [_with_percentage(topic) for topic in results]
