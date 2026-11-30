from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.topics import service
from dsa_mock_api.modules.topics.schemas import (
    TopicCreate,
    TopicResponse,
    TopicUpdate,
)


router = APIRouter(prefix="/topics", tags=["Topics"])


@router.post(
    "/",
    response_model=TopicResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_topic(
    data: TopicCreate,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("topics", "create")),
):
    return service.create_topic(db, data)


@router.get(
    "/",
    response_model=list[TopicResponse],
)
def list_topics(
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("topics", "read")),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    return service.list_topics(db, offset=offset, limit=limit)


@router.get(
    "/{topic_id}",
    response_model=TopicResponse,
)
def get_topic(
    topic_id: int,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("topics", "read")),
):
    return service.get_topic(db, topic_id)


@router.patch(
    "/{topic_id}",
    response_model=TopicResponse,
)
def update_topic(
    topic_id: int,
    data: TopicUpdate,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("topics", "update")),
):
    return service.update_topic(db, topic_id, data)


@router.delete(
    "/{topic_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_topic(
    topic_id: int,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("topics", "delete")),
) -> Response:
    service.delete_topic(db, topic_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
