from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi import HTTPException
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import AttemptStatus
from dsa_mock_api.database.models import Attempt
from dsa_mock_api.modules.attempts.schemas import AttemptCreate
from dsa_mock_api.modules.attempts.service import create_attempt


def test_postgres_schema_has_required_constraints(pg_engine):
    inspector = inspect(pg_engine)

    required_tables = {
        "auth_user",
        "auth_refresh_token",
        "topics",
        "questions",
        "mock_sessions",
        "session_questions",
        "attempts",
    }
    assert required_tables.issubset(set(inspector.get_table_names()))

    unique_constraints = inspector.get_unique_constraints("attempts")
    assert any(
        constraint["name"] == "uq_attempts_session_question_id"
        and constraint["column_names"] == ["session_question_id"]
        for constraint in unique_constraints
    )

    attempt_foreign_keys = inspector.get_foreign_keys("attempts")
    assert any(
        fk["constrained_columns"] == ["session_question_id"]
        and fk["referred_table"] == "session_questions"
        for fk in attempt_foreign_keys
    )


def test_concurrent_api_service_submissions_allow_only_one(
    pg_engine, postgres_mock_scenario
):
    """Exercise the parent-row FOR UPDATE lock and service conflict handling."""
    ids = postgres_mock_scenario
    barrier = Barrier(2)

    def submit():
        with Session(pg_engine) as db:
            barrier.wait(timeout=15)
            try:
                create_attempt(
                    db,
                    user_id=ids["user_id"],
                    data=AttemptCreate(
                        question_id=ids["question_id"],
                        session_question_id=ids["session_question_id"],
                        status=AttemptStatus.SOLVED,
                    ),
                )
                return "created"
            except HTTPException as exc:
                if exc.status_code == 409:
                    return "conflict"
                raise

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: submit(), range(2)))

    assert outcomes.count("created") == 1
    assert outcomes.count("conflict") == 1

    with Session(pg_engine) as db:
        attempts = db.scalars(
            select(Attempt).where(
                Attempt.session_question_id == ids["session_question_id"]
            )
        ).all()
        assert len(attempts) == 1


def test_postgres_unique_constraint_rejects_racing_duplicate_inserts(
    pg_engine, postgres_mock_scenario
):
    """Prove the database constraint protects writes even without app locks."""
    ids = postgres_mock_scenario
    barrier = Barrier(2)

    def insert_directly():
        with Session(pg_engine) as db:
            barrier.wait(timeout=15)
            db.add(
                Attempt(
                    user_id=ids["user_id"],
                    question_id=ids["question_id"],
                    session_question_id=ids["session_question_id"],
                    status=AttemptStatus.SOLVED,
                )
            )
            try:
                db.commit()
                return "created"
            except IntegrityError:
                db.rollback()
                return "unique-conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: insert_directly(), range(2)))

    assert outcomes.count("created") == 1
    assert outcomes.count("unique-conflict") == 1

    with Session(pg_engine) as db:
        attempts = db.scalars(
            select(Attempt).where(
                Attempt.session_question_id == ids["session_question_id"]
            )
        ).all()
        assert len(attempts) == 1
