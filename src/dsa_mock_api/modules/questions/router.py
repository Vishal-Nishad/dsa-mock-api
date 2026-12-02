from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.questions import service
from dsa_mock_api.modules.questions.schemas import (
    QuestionCreate,
    QuestionResponse,
    QuestionUpdate,
)


router = APIRouter(prefix="/questions", tags=["Questions"])


@router.post(
    "/",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    data: QuestionCreate,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "create")),
):
    return service.create_question(db, data)


@router.get("/", response_model=list[QuestionResponse])
def list_questions(
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "read")),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    topic_id: int | None = Query(default=None, gt=0),
    difficulty: Difficulty | None = None,
    collection: CollectionType | None = None,
):
    return service.list_questions(
        db,
        offset=offset,
        limit=limit,
        topic_id=topic_id,
        difficulty=difficulty,
        collection=collection,
    )


@router.get("/{question_id}", response_model=QuestionResponse)
def get_question(
    question_id: int,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "read")),
):
    return service.get_question(db, question_id)


@router.patch("/{question_id}", response_model=QuestionResponse)
def update_question(
    question_id: int,
    data: QuestionUpdate,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "update")),
):
    return service.update_question(db, question_id, data)


@router.delete(
    "/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_question(
    question_id: int,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "delete")),
) -> Response:
    service.delete_question(db, question_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
