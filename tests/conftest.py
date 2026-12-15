import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.base import Base
from dsa_mock_api.database.models import (
    AuthGroup,
    AuthPermission,
)
from dsa_mock_api.main import app


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()

    try:
        user_group = AuthGroup(role="USER", description="User role")
        admin_group = AuthGroup(role="ADMIN", description="Admin role")
        db.add_all([user_group, admin_group])
        db.flush()

        permissions = [
            (user_group, "questions", "read"),
            (admin_group, "questions", "read"),
            (admin_group, "questions", "create"),
            (admin_group, "questions", "delete"),
            (admin_group, "questions", "update"),
            (user_group, "topics", "read"),
            (admin_group, "topics", "read"),
            (admin_group, "topics", "create"),
            (admin_group, "topics", "update"),
            (admin_group, "topics", "delete"),
            (user_group, "collections", "read"),
            (admin_group, "collections", "read"),
            (user_group, "attempts", "create"),
            (user_group, "attempts", "read"),
            (admin_group, "attempts", "create"),
            (admin_group, "attempts", "read"),
            (user_group, "mocks", "create"),
            (user_group, "mocks", "read"),
            (admin_group, "mocks", "create"),
            (admin_group, "mocks", "read"),
            (user_group, "progress", "read"),
            (admin_group, "progress", "read"),
        ]

        for group, resource, action in permissions:
            db.add(
                AuthPermission(
                    group_id=group.id,
                    resource=resource,
                    action=action,
                )
            )

        db.commit()
        yield db

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def prevent_live_gemini_calls_in_tests(monkeypatch):
    from fastapi import HTTPException
    from dsa_mock_api.modules.questions import importer

    def no_live_gemini(_url):
        raise HTTPException(status_code=503, detail="Gemini disabled in tests")

    monkeypatch.setattr(importer, "retrieve_question_details", no_live_gemini)
