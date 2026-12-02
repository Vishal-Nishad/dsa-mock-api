from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import AttemptStatus, MockSessionStatus
from dsa_mock_api.modules.attempts import repository
from dsa_mock_api.modules.attempts.schemas import AttemptCreate


def create_attempt(db: Session, user_id: int, data: AttemptCreate):
    question = repository.get_active_question(db, data.question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active question not found",
        )

    if data.session_question_id is not None:
        session_question = repository.get_session_question(
            db, data.session_question_id
        )
        # Conceal another user's session-question identifiers.
        if (
            session_question is None
            or session_question.session.user_id != user_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session question not found",
            )
        if session_question.question_id != data.question_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question does not match the selected session question",
            )
        if session_question.session.status != MockSessionStatus.IN_PROGRESS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Attempts can only be added to an in-progress mock session",
            )

    try:
        attempt = repository.create_attempt(
            db,
            user_id=user_id,
            question_id=data.question_id,
            status=data.status,
            time_taken_seconds=data.time_taken_seconds,
            notes=data.notes,
            session_question_id=data.session_question_id,
        )
        db.commit()
        return repository.get_user_attempt(
            db, user_id=user_id, attempt_id=attempt.id
        )
    except Exception:
        db.rollback()
        raise


def list_attempts(
    db: Session,
    user_id: int,
    *,
    offset: int = 0,
    limit: int = 50,
    question_id: int | None = None,
    attempt_status: AttemptStatus | None = None,
):
    return repository.list_user_attempts(
        db,
        user_id=user_id,
        offset=offset,
        limit=limit,
        question_id=question_id,
        attempt_status=attempt_status,
    )


def get_attempt(db: Session, user_id: int, attempt_id: int):
    attempt = repository.get_user_attempt(
        db, user_id=user_id, attempt_id=attempt_id
    )
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attempt not found",
        )
    return attempt
