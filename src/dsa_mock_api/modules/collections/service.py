from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.modules.collections import repository


COLLECTION_DESCRIPTIONS = {
    CollectionType.ALL: "All active questions across active topics.",
    CollectionType.BLIND_75: "The curated Blind 75 interview question collection.",
    CollectionType.TOP_150: "The curated LeetCode Top Interview 150 question collection.",
    CollectionType.NEETCODE_150: "The curated NeetCode 150 question collection.",
}


def parse_collection_name(name: str) -> CollectionType:
    try:
        return CollectionType(name.strip().upper())
    except ValueError as exc:
        supported = ", ".join(item.value for item in CollectionType)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown collection. Supported collections: {supported}",
        ) from exc


def list_collections(db: Session) -> list[dict]:
    return [
        {
            "name": collection,
            "description": COLLECTION_DESCRIPTIONS[collection],
            "total_questions": repository.count_questions(db, collection),
        }
        for collection in CollectionType
    ]


def get_collection(db: Session, collection: CollectionType) -> dict:
    return {
        "name": collection,
        "description": COLLECTION_DESCRIPTIONS[collection],
        "total_questions": repository.count_questions(db, collection),
    }


def list_collection_questions(
    db: Session,
    collection: CollectionType,
    *,
    offset: int,
    limit: int,
    topic_id: int | None = None,
    difficulty: Difficulty | None = None,
) -> dict:
    return {
        "items": repository.list_questions(
            db,
            collection,
            offset=offset,
            limit=limit,
            topic_id=topic_id,
            difficulty=difficulty,
        ),
        "total": repository.count_questions(
            db,
            collection,
            topic_id=topic_id,
            difficulty=difficulty,
        ),
        "offset": offset,
        "limit": limit,
    }


def get_collection_stats(db: Session, collection: CollectionType) -> dict:
    counts = repository.difficulty_counts(db, collection)
    return {
        "name": collection,
        "total_questions": repository.count_questions(db, collection),
        "easy": counts.get(Difficulty.EASY, 0),
        "medium": counts.get(Difficulty.MEDIUM, 0),
        "hard": counts.get(Difficulty.HARD, 0),
        "topic_breakdown": repository.topic_counts(db, collection),
    }
