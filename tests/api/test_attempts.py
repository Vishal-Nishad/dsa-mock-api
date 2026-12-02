from sqlalchemy import select

from dsa_mock_api.common.enums import CollectionType, MockSessionStatus
from dsa_mock_api.database.models import AuthUser, MockSession, Question, SessionQuestion, Topic

PASSWORD = "StrongPassword123"


def register_and_login(client, email="attempt-user@example.com"):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Attempt",
            "last_name": "Tester",
        },
    )
    assert registered.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def create_question(db_session, title="Two Sum", leetcode_id=1):
    topic = Topic(name=f"Arrays-{leetcode_id}", description="Array problems")
    db_session.add(topic)
    db_session.flush()
    question = Question(
        title=title,
        description="Question description",
        leetcode_id=leetcode_id,
        difficulty="EASY",
        topic_id=topic.id,
        is_active=True,
    )
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)
    return question


def payload(question_id, **overrides):
    data = {
        "question_id": question_id,
        "status": "SOLVED",
        "time_taken_seconds": 420,
        "notes": "Used a hash map",
    }
    data.update(overrides)
    return data


def test_user_can_create_attempt(client, db_session):
    question = create_question(db_session)
    token = register_and_login(client)
    response = client.post(
        "/api/v1/attempts/",
        json=payload(question.id),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["question"]["title"] == "Two Sum"
    assert body["status"] == "SOLVED"
    assert body["time_taken_seconds"] == 420
    assert body["session_question_id"] is None


def test_attempt_creation_requires_authentication(client, db_session):
    question = create_question(db_session)
    response = client.post("/api/v1/attempts/", json=payload(question.id))
    assert response.status_code == 401


def test_attempt_requires_active_question(client):
    token = register_and_login(client)
    response = client.post(
        "/api/v1/attempts/",
        json=payload(99999),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404


def test_user_can_list_only_own_attempts(client, db_session):
    question = create_question(db_session)
    first_token = register_and_login(client, "first@example.com")
    second_token = register_and_login(client, "second@example.com")
    first = client.post(
        "/api/v1/attempts/", json=payload(question.id),
        headers={"Authorization": f"Bearer {first_token}"},
    )
    second = client.post(
        "/api/v1/attempts/", json=payload(question.id, status="NOT_SOLVED"),
        headers={"Authorization": f"Bearer {second_token}"},
    )
    assert first.status_code == second.status_code == 201
    response = client.get(
        "/api/v1/attempts/",
        headers={"Authorization": f"Bearer {first_token}"},
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "SOLVED"


def test_attempt_list_filters_by_question_and_status(client, db_session):
    question = create_question(db_session)
    token = register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/api/v1/attempts/", json=payload(question.id), headers=headers)
    client.post(
        "/api/v1/attempts/",
        json=payload(question.id, status="NOT_SOLVED"),
        headers=headers,
    )
    response = client.get(
        f"/api/v1/attempts/?question_id={question.id}&status=NOT_SOLVED",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "NOT_SOLVED"


def test_user_cannot_read_another_users_attempt(client, db_session):
    question = create_question(db_session)
    owner_token = register_and_login(client, "owner@example.com")
    visitor_token = register_and_login(client, "visitor@example.com")
    created = client.post(
        "/api/v1/attempts/", json=payload(question.id),
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    response = client.get(
        f"/api/v1/attempts/{created.json()['id']}",
        headers={"Authorization": f"Bearer {visitor_token}"},
    )
    assert response.status_code == 404


def test_attempt_can_be_linked_to_owned_in_progress_session_question(client, db_session):
    question = create_question(db_session)
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "attempt-user@example.com")
    )
    mock_session = MockSession(
        user_id=user.id,
        collection=CollectionType.ALL,
        total_questions=1,
        status=MockSessionStatus.IN_PROGRESS,
    )
    db_session.add(mock_session)
    db_session.flush()
    session_question = SessionQuestion(
        session_id=mock_session.id, question_id=question.id, position=1
    )
    db_session.add(session_question)
    db_session.commit()
    db_session.refresh(session_question)
    response = client.post(
        "/api/v1/attempts/",
        json=payload(question.id, session_question_id=session_question.id),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    assert response.json()["session_question_id"] == session_question.id


def test_session_question_must_match_question(client, db_session):
    first = create_question(db_session, leetcode_id=1)
    second = create_question(db_session, "Valid Anagram", leetcode_id=2)
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "attempt-user@example.com")
    )
    mock_session = MockSession(
        user_id=user.id,
        collection=CollectionType.ALL,
        total_questions=1,
        status=MockSessionStatus.IN_PROGRESS,
    )
    db_session.add(mock_session)
    db_session.flush()
    session_question = SessionQuestion(
        session_id=mock_session.id, question_id=first.id, position=1
    )
    db_session.add(session_question)
    db_session.commit()
    response = client.post(
        "/api/v1/attempts/",
        json=payload(second.id, session_question_id=session_question.id),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 400


def test_user_cannot_attach_attempt_to_another_users_session(client, db_session):
    question = create_question(db_session)
    register_and_login(client, "session-owner@example.com")
    visitor_token = register_and_login(client, "session-visitor@example.com")
    owner = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "session-owner@example.com")
    )
    mock_session = MockSession(
        user_id=owner.id,
        collection=CollectionType.ALL,
        total_questions=1,
        status=MockSessionStatus.IN_PROGRESS,
    )
    db_session.add(mock_session)
    db_session.flush()
    session_question = SessionQuestion(
        session_id=mock_session.id, question_id=question.id, position=1
    )
    db_session.add(session_question)
    db_session.commit()
    response = client.post(
        "/api/v1/attempts/",
        json=payload(question.id, session_question_id=session_question.id),
        headers={"Authorization": f"Bearer {visitor_token}"},
    )
    assert response.status_code == 404


def test_negative_time_taken_is_rejected(client, db_session):
    question = create_question(db_session)
    token = register_and_login(client)
    response = client.post(
        "/api/v1/attempts/",
        json=payload(question.id, time_taken_seconds=-1),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
