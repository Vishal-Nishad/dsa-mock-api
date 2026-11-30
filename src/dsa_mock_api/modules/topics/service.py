from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dsa_mock_api.database.models import Topic
from dsa_mock_api.modules.topics import repository
from dsa_mock_api.modules.topics.schemas import TopicCreate, TopicUpdate


def create_topic(db: Session, data: TopicCreate) -> Topic:
    existing = repository.get_topic_by_name(db, data.name)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A topic with this name already exists",
        )

    try:
        topic = repository.create_topic(
            db,
            name=data.name,
            description=data.description,
        )
        db.commit()
        db.refresh(topic)
        return topic
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A topic with this name already exists",
        ) from exc
    except Exception:
        db.rollback()
        raise


def list_topics(
    db: Session,
    *,
    offset: int = 0,
    limit: int = 50,
) -> list[Topic]:
    return repository.list_active_topics(db, offset=offset, limit=limit)


def get_topic(db: Session, topic_id: int) -> Topic:
    topic = repository.get_topic_by_id(db, topic_id)
    if topic is None or not topic.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic not found",
        )
    return topic


def update_topic(
    db: Session,
    topic_id: int,
    data: TopicUpdate,
) -> Topic:
    topic = repository.get_topic_by_id(db, topic_id)
    if topic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic not found",
        )

    values = data.model_dump(exclude_unset=True)

    if "name" in values:
        existing = repository.get_topic_by_name(db, values["name"])
        if existing is not None and existing.id != topic.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A topic with this name already exists",
            )

    try:
        repository.update_topic(db, topic, values)
        db.commit()
        db.refresh(topic)
        return topic
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A topic with this name already exists",
        ) from exc
    except Exception:
        db.rollback()
        raise


def delete_topic(db: Session, topic_id: int) -> None:
    topic = repository.get_topic_by_id(db, topic_id)
    if topic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic not found",
        )

    # Soft-delete: questions retain their topic relationship and history.
    if topic.is_active:
        repository.deactivate_topic(db, topic)
        db.commit()
