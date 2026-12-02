from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import Difficulty
from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.collections import service
from dsa_mock_api.modules.collections.schemas import (
    CollectionNameResponse,
    CollectionQuestionsResponse,
    CollectionStats,
    CollectionSummary,
)
from dsa_mock_api.modules.questions.schemas import QuestionResponse


router = APIRouter(prefix="/collections", tags=["Collections"])


@router.get("/", response_model=list[CollectionSummary])
def list_collections(
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("collections", "read")),
):
    return service.list_collections(db)


@router.get("/{collection_name}", response_model=CollectionNameResponse)
def get_collection(
    collection_name: str,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("collections", "read")),
):
    collection = service.parse_collection_name(collection_name)
    return service.get_collection(db, collection)


@router.get(
    "/{collection_name}/questions",
    response_model=CollectionQuestionsResponse,
)
def list_collection_questions(
    collection_name: str,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("collections", "read")),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    topic_id: int | None = Query(default=None, gt=0),
    difficulty: Difficulty | None = None,
):
    collection = service.parse_collection_name(collection_name)
    return service.list_collection_questions(
        db,
        collection,
        offset=offset,
        limit=limit,
        topic_id=topic_id,
        difficulty=difficulty,
    )


@router.get("/{collection_name}/stats", response_model=CollectionStats)
def get_collection_stats(
    collection_name: str,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("collections", "read")),
):
    collection = service.parse_collection_name(collection_name)
    return service.get_collection_stats(db, collection)
