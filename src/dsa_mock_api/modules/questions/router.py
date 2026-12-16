from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.questions import service
from dsa_mock_api.modules.questions.importer import (
    create_question_from_url,
    import_question_details,
)
from dsa_mock_api.modules.questions.repository import (
    get_question_by_id,
    get_question_by_leetcode_id,
)
from dsa_mock_api.modules.questions.schemas import (
    QuestionCreate,
    QuestionImportRequest,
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


@router.post("/import", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
def import_question_from_url_endpoint(
    data: QuestionImportRequest,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "create")),
):
    try:
        question = create_question_from_url(
            db,
            problem_url=data.problem_url,
            topic_id=data.topic_id,
            leetcode_id=data.leetcode_id,
            difficulty_fallback=data.difficulty,
            is_blind_75=data.is_blind_75,
            is_top_150=data.is_top_150,
            is_neetcode_150=data.is_neetcode_150,
        )
        db.commit()
        db.refresh(question)
        return question
    except Exception:
        db.rollback()
        raise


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


@router.post("/{question_id}/import-details", response_model=QuestionResponse)
def import_question_details_from_source(
    question_id: int,
    db: Annotated[Session, Depends(get_db)],
    _admin=Depends(require_permission("questions", "update")),
):
    question = get_question_by_id(db, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    try:
        import_question_details(db, question)
        db.commit()
        return get_question_by_id(db, question_id)
    except Exception:
        db.rollback()
        raise


@router.get("/{question_id}", response_model=QuestionResponse)
def get_question(
    question_id: int,
    db: Annotated[Session, Depends(get_db)],
    _current_user=Depends(require_permission("questions", "read")),
    retry_import: bool = Query(
        default=False,
        description=(
            "If the details were never imported, try now even when the last "
            "automatic attempt failed recently."
        ),
    ),
):
    return service.get_question(db, question_id, retry_import=retry_import)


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
