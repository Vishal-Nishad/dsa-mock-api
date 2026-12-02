from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import AttemptStatus
from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.attempts import service
from dsa_mock_api.modules.attempts.schemas import AttemptCreate, AttemptResponse
from dsa_mock_api.modules.auth.dependencies import require_permission


router = APIRouter(prefix="/attempts", tags=["Attempts"])


@router.post(
    "/",
    response_model=AttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_attempt(
    data: AttemptCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser, Depends(require_permission("attempts", "create"))
    ],
):
    return service.create_attempt(db, current_user.id, data)


@router.get("/", response_model=list[AttemptResponse])
def list_attempts(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser, Depends(require_permission("attempts", "read"))
    ],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    question_id: int | None = Query(default=None, gt=0),
    attempt_status: AttemptStatus | None = Query(default=None, alias="status"),
):
    return service.list_attempts(
        db,
        current_user.id,
        offset=offset,
        limit=limit,
        question_id=question_id,
        attempt_status=attempt_status,
    )


@router.get("/{attempt_id}", response_model=AttemptResponse)
def get_attempt(
    attempt_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        AuthUser, Depends(require_permission("attempts", "read"))
    ],
):
    return service.get_attempt(db, current_user.id, attempt_id)
