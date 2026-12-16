from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import AttemptStatus, MockSessionStatus
from dsa_mock_api.modules.attempts import repository as attempts_repository
from dsa_mock_api.modules.mocks import repository
from dsa_mock_api.modules.mocks.schemas import MockAnswerSubmit, MockCreate
from dsa_mock_api.modules.mocks.selection import mock_selection_engine


def create_mock(db: Session, user_id: int, data: MockCreate):
    try:
        eligible_topic_ids = repository.get_eligible_topic_ids(
            db,
            data.collection,
        )

        if data.topic_ids is None:
            selected_topic_ids = eligible_topic_ids
        else:
            requested_topic_ids = set(data.topic_ids)
            invalid_topic_ids = requested_topic_ids - set(eligible_topic_ids)
            if invalid_topic_ids:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail={
                        "message": (
                            "Every selected topic must be active and contain "
                            "eligible questions in the selected collection"
                        ),
                        "invalid_topic_ids": sorted(invalid_topic_ids),
                    },
                )
            selected_topic_ids = sorted(requested_topic_ids)

        if not selected_topic_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No eligible active topics exist for this collection",
            )

        available_count = repository.count_eligible_questions(
            db,
            data.collection,
            selected_topic_ids,
        )
        if available_count < data.question_count:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Requested {data.question_count} questions, but only "
                    f"{available_count} eligible questions are available "
                    "for the selected collection and topics"
                ),
            )

        selected_questions = mock_selection_engine.select_questions(
            db,
            user_id=user_id,
            collection=data.collection,
            topic_ids=selected_topic_ids,
            question_count=data.question_count,
        )

        if len(selected_questions) != data.question_count:
            # Protect against concurrent question/topic changes between count
            # and selection; never persist a partial mock.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "The eligible question pool changed while creating the "
                    "mock. Please retry."
                ),
            )

        mock_session = repository.create_mock_session(
            db,
            user_id=user_id,
            collection=data.collection,
            question_count=data.question_count,
            selected_topic_ids=selected_topic_ids,
        )
        repository.add_session_questions(
            db,
            session_id=mock_session.id,
            questions=selected_questions,
        )

        session_id = mock_session.id
        db.commit()

        result = repository.get_user_mock_session(
            db,
            user_id=user_id,
            session_id=session_id,
        )
        if result is None:
            raise RuntimeError("Created mock session could not be reloaded")
        return result

    except Exception:
        db.rollback()
        raise


def get_mock(db: Session, user_id: int, session_id: int):
    mock_session = repository.get_user_mock_session(
        db,
        user_id=user_id,
        session_id=session_id,
    )
    if mock_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock session not found",
        )
    return mock_session


def list_mocks(
    db: Session,
    user_id: int,
    *,
    offset: int,
    limit: int,
):
    return repository.list_user_mock_sessions(
        db,
        user_id=user_id,
        offset=offset,
        limit=limit,
    )


def submit_mock_answer(
    db: Session,
    *,
    user_id: int,
    session_id: int,
    session_question_id: int,
    data: MockAnswerSubmit,
):
    mock_session = repository.lock_user_mock_session(
        db, user_id=user_id, session_id=session_id
    )
    if mock_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock session not found",
        )

    if mock_session.status != MockSessionStatus.IN_PROGRESS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Answers can only be submitted to an in-progress mock session",
        )

    session_question = repository.get_session_question(
        db,
        session_id=session_id,
        session_question_id=session_question_id,
    )
    if session_question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question does not belong to this mock session",
        )

    existing_attempt = repository.get_session_question_attempt(
        db, session_question_id
    )
    if existing_attempt is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This mock question has already been submitted",
        )

    try:
        attempt = attempts_repository.create_attempt(
            db,
            user_id=user_id,
            question_id=session_question.question_id,
            status=data.status,
            time_taken_seconds=data.time_taken_seconds,
            notes=data.notes,
            session_question_id=session_question.id,
        )
        attempt_id = attempt.id
        db.commit()
        return attempts_repository.get_user_attempt(
            db, user_id=user_id, attempt_id=attempt_id
        )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This mock question has already been submitted",
        ) from exc
    except Exception:
        db.rollback()
        raise


def _build_mock_result(mock_session):
    question_results = []
    counts = {status_value: 0 for status_value in AttemptStatus}
    submitted_questions = 0
    total_time_taken_seconds = 0

    for session_question in mock_session.session_questions:
        attempts = session_question.attempts
        attempt = attempts[0] if attempts else None
        if attempt is not None:
            submitted_questions += 1
            counts[attempt.status] += 1
            total_time_taken_seconds += attempt.time_taken_seconds or 0

        question_results.append(
            {
                "session_question_id": session_question.id,
                "question_id": session_question.question_id,
                "position": session_question.position,
                "question": session_question.question,
                "attempt": attempt,
                "pick_slot": session_question.pick_slot,
                "pick_reason": session_question.pick_reason,
                "hints_used": session_question.hints_used,
            }
        )

    total_questions = mock_session.total_questions
    solved_count = counts[AttemptStatus.SOLVED]
    score_percentage = (
        round((solved_count / total_questions) * 100, 2)
        if total_questions
        else 0.0
    )

    return {
        "id": mock_session.id,
        "collection": mock_session.collection,
        "kind": mock_session.kind,
        "status": mock_session.status,
        "total_questions": total_questions,
        "submitted_questions": submitted_questions,
        "remaining_questions": max(total_questions - submitted_questions, 0),
        "solved_count": solved_count,
        "partially_solved_count": counts[AttemptStatus.PARTIALLY_SOLVED],
        "not_solved_count": counts[AttemptStatus.NOT_SOLVED],
        "skipped_count": counts[AttemptStatus.SKIPPED],
        "score_percentage": score_percentage,
        "total_time_taken_seconds": total_time_taken_seconds,
        "started_at": mock_session.started_at,
        "completed_at": mock_session.completed_at,
        "questions": question_results,
    }


def complete_mock(db: Session, *, user_id: int, session_id: int):
    mock_session = repository.lock_user_mock_session(
        db, user_id=user_id, session_id=session_id
    )
    if mock_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock session not found",
        )

    if mock_session.status == MockSessionStatus.COMPLETED:
        db.rollback()
        return get_mock_result(db, user_id=user_id, session_id=session_id)

    if mock_session.status == MockSessionStatus.ABANDONED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An abandoned mock session cannot be completed",
        )

    submitted_questions = repository.count_submitted_questions(db, session_id)
    if submitted_questions != mock_session.total_questions:
        remaining = mock_session.total_questions - submitted_questions
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot complete the mock session: {remaining} question(s) "
                "still need an outcome. Submit SKIPPED for unanswered questions."
            ),
        )

    mock_session.status = MockSessionStatus.COMPLETED
    mock_session.completed_at = datetime.now(timezone.utc)
    db.commit()
    return get_mock_result(db, user_id=user_id, session_id=session_id)


def get_mock_result(db: Session, *, user_id: int, session_id: int):
    mock_session = repository.get_user_mock_session(
        db, user_id=user_id, session_id=session_id
    )
    if mock_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock session not found",
        )
    if mock_session.status != MockSessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mock session results are available after completion",
        )
    return _build_mock_result(mock_session)
