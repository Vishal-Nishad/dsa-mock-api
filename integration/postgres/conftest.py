from __future__ import annotations

import os
import uuid

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, delete, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from dsa_mock_api.database.models import (
    Attempt,
    AuthUser,
    MockSession,
    Question,
    SessionQuestion,
    Topic,
)


EXPECTED_DATABASE = "tech_arena_test"


@pytest.fixture(scope="session")
def pg_engine():
    raw_url = os.environ.get("TEST_DATABASE_URL")
    if not raw_url:
        pytest.fail(
            "TEST_DATABASE_URL is not set. Set it in PowerShell before running "
            "the PostgreSQL suite."
        )

    url = make_url(raw_url)
    if url.get_backend_name() != "postgresql":
        pytest.fail("TEST_DATABASE_URL must use PostgreSQL.")
    if url.database != EXPECTED_DATABASE:
        pytest.fail(
            f"Safety stop: expected database {EXPECTED_DATABASE!r}, "
            f"received {url.database!r}."
        )

    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            actual_database = connection.scalar(text("SELECT current_database()"))
            if actual_database != EXPECTED_DATABASE:
                pytest.fail(
                    f"Safety stop: PostgreSQL reports {actual_database!r}, "
                    f"not {EXPECTED_DATABASE!r}."
                )

            current_heads = set(
                MigrationContext.configure(connection).get_current_heads()
            )

        config = Config("alembic.ini")
        expected_heads = set(ScriptDirectory.from_config(config).get_heads())
        if current_heads != expected_heads:
            pytest.fail(
                "PostgreSQL test database is not at the current Alembic head. "
                "Run `uv run python scripts/upgrade_test_db.py` first. "
                f"Current heads={sorted(current_heads)}, "
                f"expected heads={sorted(expected_heads)}."
            )

        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def postgres_mock_scenario(pg_engine):
    """Create isolated committed rows visible to independent worker sessions."""
    marker = uuid.uuid4().hex
    ids: dict[str, int] = {}

    try:
        with Session(pg_engine) as db:
            user = AuthUser(
                email=f"pg-integration-{marker}@example.invalid",
                password_hash="not-used-by-this-test",
                is_active=True,
            )
            topic = Topic(name=f"pg-integration-{marker}", is_active=True)
            db.add_all([user, topic])
            db.flush()

            question = Question(
                title=f"PostgreSQL concurrency test {marker}",
                description="Integration-test fixture question",
                difficulty="EASY",
                topic_id=topic.id,
                is_blind_75=False,
                is_top_150=False,
                is_active=True,
            )
            db.add(question)
            db.flush()

            mock = MockSession(
                user_id=user.id,
                collection="ALL",
                total_questions=1,
                selected_topic_ids=[topic.id],
                status="IN_PROGRESS",
            )
            db.add(mock)
            db.flush()

            session_question = SessionQuestion(
                session_id=mock.id,
                question_id=question.id,
                position=1,
            )
            db.add(session_question)
            db.commit()

            ids.update(
                user_id=user.id,
                topic_id=topic.id,
                question_id=question.id,
                session_id=mock.id,
                session_question_id=session_question.id,
            )

        yield ids
    finally:
        if ids:
            with Session(pg_engine) as cleanup:
                cleanup.execute(
                    delete(Attempt).where(Attempt.user_id == ids["user_id"])
                )
                cleanup.execute(
                    delete(MockSession).where(
                        MockSession.id == ids["session_id"]
                    )
                )
                cleanup.execute(
                    delete(Question).where(Question.id == ids["question_id"])
                )
                cleanup.execute(
                    delete(Topic).where(Topic.id == ids["topic_id"])
                )
                cleanup.execute(
                    delete(AuthUser).where(AuthUser.id == ids["user_id"])
                )
                cleanup.commit()
