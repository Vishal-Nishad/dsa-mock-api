from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from dsa_mock_api.modules.mocks import repository
from dsa_mock_api.modules.mocks.schemas import MockCreate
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
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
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
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No eligible active topics exist for this collection",
            )

        available_count = repository.count_eligible_questions(
            db,
            data.collection,
            selected_topic_ids,
        )
        if available_count < data.question_count:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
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
