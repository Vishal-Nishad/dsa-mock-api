from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import get_current_user
from dsa_mock_api.modules.submissions import service
from dsa_mock_api.modules.submissions.schemas import (
    CodeExecutionRequest,
    CodeExecutionResponse,
    SubmissionResponse,
)

router = APIRouter(prefix="/submissions", tags=["Submissions"])


@router.post("/run", response_model=CodeExecutionResponse)
def run_code(
    data: CodeExecutionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    return service.run_samples(db, user_id=current_user.id, data=data)


@router.post(
    "/submit",
    response_model=SubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_code(
    data: CodeExecutionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    return service.submit_solution(db, user_id=current_user.id, data=data)


@router.get("/", response_model=list[SubmissionResponse])
def list_submissions(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[AuthUser, Depends(get_current_user)],
    question_id: int | None = Query(default=None, gt=0),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    return service.list_submissions(
        db,
        user_id=current_user.id,
        question_id=question_id,
        offset=offset,
        limit=limit,
    )


@router.get("/{submission_id}", response_model=SubmissionResponse)
def get_submission(
    submission_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    return service.get_submission(
        db, user_id=current_user.id, submission_id=submission_id
    )
