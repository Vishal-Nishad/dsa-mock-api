import logging

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import CollectionType, Difficulty
from dsa_mock_api.database.models import Question, Topic
from dsa_mock_api.modules.questions import repository
from dsa_mock_api.modules.questions.importer import import_question_details
from dsa_mock_api.modules.questions.schemas import QuestionCreate, QuestionUpdate


def _get_active_topic(db: Session, topic_id: int) -> Topic:
    topic = db.get(Topic, topic_id)
    if topic is None or not topic.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active topic not found",
        )
    return topic


def _check_unique_leetcode_id(
    db: Session,
    leetcode_id: int | None,
    *,
    exclude_question_id: int | None = None,
) -> None:
    if leetcode_id is None:
        return
    existing = repository.get_question_by_leetcode_id(
        db,
        leetcode_id,
        exclude_question_id=exclude_question_id,
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A question with this LeetCode ID already exists",
        )


def create_question(db: Session, data: QuestionCreate) -> Question:
    _get_active_topic(db, data.topic_id)
    _check_unique_leetcode_id(db, data.leetcode_id)

    try:
        question = repository.create_question(
            db,
            **data.model_dump(),
        )
        db.commit()
        return repository.get_question_by_id(db, question.id)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Question conflicts with an existing record",
        ) from exc
    except Exception:
        db.rollback()
        raise


def list_questions(
    db: Session,
    *,
    offset: int = 0,
    limit: int = 50,
    topic_id: int | None = None,
    difficulty: Difficulty | None = None,
    collection: CollectionType | None = None,
) -> list[Question]:
    return repository.list_active_questions(
        db,
        offset=offset,
        limit=limit,
        topic_id=topic_id,
        difficulty=difficulty,
        collection=collection,
    )


def get_question(db: Session, question_id: int) -> Question:
    question = repository.get_active_question(db, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    # Lazily enrich legacy/incomplete questions on first open.
    # Successful imports are cached, even when no public examples exist
    if question.problem_url and question.details_imported_at is None:
        try:
            import_question_details(db, question)
            db.commit()
        except Exception:
            db.rollback()
            logging.getLogger(__name__).exception(
                "Automatic question enrichment failed for question_id=%s",
                question_id,
            )
        question = repository.get_active_question(db, question_id)
        if question is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Question not found",
            )
    return question


def update_question(
    db: Session,
    question_id: int,
    data: QuestionUpdate,
) -> Question:
    question = repository.get_question_by_id(db, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )

    values = data.model_dump(exclude_unset=True)
    if "topic_id" in values:
        _get_active_topic(db, values["topic_id"])
    if "leetcode_id" in values:
        _check_unique_leetcode_id(
            db,
            values["leetcode_id"],
            exclude_question_id=question.id,
        )

    try:
        repository.update_question(db, question, values)
        db.commit()
        return repository.get_question_by_id(db, question.id)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Question conflicts with an existing record",
        ) from exc
    except Exception:
        db.rollback()
        raise


def delete_question(db: Session, question_id: int) -> None:
    question = repository.get_question_by_id(db, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found",
        )
    if question.is_active:
        repository.deactivate_question(db, question)
        db.commit()
