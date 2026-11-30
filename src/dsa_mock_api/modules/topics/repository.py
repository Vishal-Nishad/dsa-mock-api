from sqlalchemy import select
from sqlalchemy.orm import Session

from dsa_mock_api.database.models import Topic


def get_topic_by_id(db: Session, topic_id: int) -> Topic | None:
    return db.get(Topic, topic_id)


def get_topic_by_name(db: Session, name: str) -> Topic | None:
    statement = select(Topic).where(Topic.name == name)
    return db.scalar(statement)


def list_active_topics(
    db: Session,
    *,
    offset: int,
    limit: int,
) -> list[Topic]:
    statement = (
        select(Topic)
        .where(Topic.is_active.is_(True))
        .order_by(Topic.name.asc(), Topic.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def create_topic(
    db: Session,
    *,
    name: str,
    description: str | None,
) -> Topic:
    topic = Topic(name=name, description=description)
    db.add(topic)
    db.flush()
    return topic


def update_topic(db: Session, topic: Topic, values: dict) -> Topic:
    for field, value in values.items():
        setattr(topic, field, value)
    db.flush()
    return topic


def deactivate_topic(db: Session, topic: Topic) -> None:
    topic.is_active = False
    db.flush()
