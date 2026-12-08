from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.mocks import service
from dsa_mock_api.modules.attempts.schemas import AttemptResponse
from dsa_mock_api.modules.mocks.schemas import (
    MockAnswerSubmit,
    MockCreate,
    MockSessionListResponse,
    MockSessionResponse,
    MockSessionResultResponse,
)


router = APIRouter(prefix="/mocks", tags=["Mocks"])


@router.post(
    "/",
    response_model=MockSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_mock(
    data: MockCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "create")),
    ],
):
    return service.create_mock(db, current_user.id, data)


@router.get("/", response_model=MockSessionListResponse)
def list_mocks(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "read")),
    ],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    items = service.list_mocks(
        db,
        current_user.id,
        offset=offset,
        limit=limit,
    )
    return {"items": items, "offset": offset, "limit": limit}


@router.get("/{session_id}", response_model=MockSessionResponse)
def get_mock(
    session_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "read")),
    ],
):
    return service.get_mock(db, current_user.id, session_id)


@router.post(
    "/{session_id}/questions/{session_question_id}/submit",
    response_model=AttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_mock_answer(
    session_id: int,
    session_question_id: int,
    data: MockAnswerSubmit,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "create")),
    ],
):
    return service.submit_mock_answer(
        db,
        user_id=current_user.id,
        session_id=session_id,
        session_question_id=session_question_id,
        data=data,
    )


@router.post(
    "/{session_id}/complete",
    response_model=MockSessionResultResponse,
)
def complete_mock(
    session_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "create")),
    ],
):
    return service.complete_mock(
        db, user_id=current_user.id, session_id=session_id
    )


@router.get(
    "/{session_id}/result",
    response_model=MockSessionResultResponse,
)
def get_mock_result(
    session_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("mocks", "read")),
    ],
):
    return service.get_mock_result(
        db, user_id=current_user.id, session_id=session_id
    )
