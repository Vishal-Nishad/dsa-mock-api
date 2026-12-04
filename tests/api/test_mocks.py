from datetime import datetime, timezone

from sqlalchemy import select

from dsa_mock_api.common.enums import AttemptStatus
from dsa_mock_api.database.models import (
    Attempt,
    AuthUser,
    MockSession,
    Question,
    Topic,
)


PASSWORD = "StrongPassword123"


def register_and_login(client, email="mock-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Mock",
            "last_name": "Tester",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def create_topic(db_session, name):
    topic = Topic(name=name, description=f"{name} topic", is_active=True)
    db_session.add(topic)
    db_session.flush()
    return topic


def create_question(
    db_session,
    topic_id,
    *,
    title,
    leetcode_id,
    blind=True,
    top=True,
    active=True,
):
    question = Question(
        title=title,
        description=f"Description for {title}",
        leetcode_id=leetcode_id,
        difficulty="EASY",
        topic_id=topic_id,
        is_blind_75=blind,
        is_top_150=top,
        is_active=active,
    )
    db_session.add(question)
    db_session.flush()
    return question


def add_attempt(db_session, user_id, question_id, attempted_at):
    db_session.add(
        Attempt(
            user_id=user_id,
            question_id=question_id,
            status=AttemptStatus.SOLVED,
            attempted_at=attempted_at,
        )
    )
    db_session.flush()


def test_create_mock_prioritizes_random_unattempted_then_oldest_attempts(
    client,
    db_session,
):
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "mock-user@example.com")
    )

    arrays = create_topic(db_session, "Arrays")
    q1 = create_question(
        db_session, arrays.id, title="Q1", leetcode_id=1
    )
    q2 = create_question(
        db_session, arrays.id, title="Q2", leetcode_id=2
    )
    q3 = create_question(
        db_session, arrays.id, title="Q3", leetcode_id=3
    )
    q4 = create_question(
        db_session, arrays.id, title="Q4", leetcode_id=4
    )
    q5 = create_question(
        db_session, arrays.id, title="Q5", leetcode_id=5
    )
    q6 = create_question(
        db_session, arrays.id, title="Q6", leetcode_id=6
    )

    # Q1-Q3 are unattempted. Q4-Q6 are fallback candidates.
    add_attempt(
        db_session,
        user.id,
        q4.id,
        datetime(2026, 11, 20, tzinfo=timezone.utc),
    )
    add_attempt(
        db_session,
        user.id,
        q5.id,
        datetime(2026, 11, 10, tzinfo=timezone.utc),
    )
    # The most recent attempt for Q4 is Nov 28, not Nov 20.
    add_attempt(
        db_session,
        user.id,
        q4.id,
        datetime(2026, 11, 28, tzinfo=timezone.utc),
    )
    add_attempt(
        db_session,
        user.id,
        q6.id,
        datetime(2026, 11, 15, tzinfo=timezone.utc),
    )
    db_session.commit()

    response = client.post(
        "/api/v1/mocks/",
        json={
            "collection": "BLIND_75",
            "question_count": 6,
            "topic_ids": [arrays.id],
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    selected_ids = [item["question_id"] for item in body["session_questions"]]

    # All three unattempted questions are selected first.
    assert set(selected_ids[:3]) == {q1.id, q2.id, q3.id}

    # Fallback uses each question's latest attempt timestamp:
    # Q5 (Nov 10), Q6 (Nov 15), then Q4 (Nov 28).
    assert selected_ids[3:] == [q5.id, q6.id, q4.id]

    assert [item["position"] for item in body["session_questions"]] == [
        1, 2, 3, 4, 5, 6
    ]
    assert body["total_questions"] == 6
    assert body["selected_topic_ids"] == [arrays.id]
    assert body["status"] == "IN_PROGRESS"


def test_create_mock_defaults_to_all_eligible_topics(client, db_session):
    token = register_and_login(client)
    arrays = create_topic(db_session, "Arrays")
    trees = create_topic(db_session, "Trees")
    create_question(
        db_session, arrays.id, title="Two Sum", leetcode_id=1
    )
    create_question(
        db_session, trees.id, title="Invert Tree", leetcode_id=2
    )

    response = client.post(
        "/api/v1/mocks/",
        json={"collection": "ALL", "question_count": 2},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["selected_topic_ids"] == sorted(
        [arrays.id, trees.id]
    )
    assert {
        item["question"]["topic_id"]
        for item in response.json()["session_questions"]
    } == {arrays.id, trees.id}


def test_create_mock_rejects_topic_not_in_collection(client, db_session):
    token = register_and_login(client)
    arrays = create_topic(db_session, "Arrays")
    create_question(
        db_session,
        arrays.id,
        title="Top 150 only",
        leetcode_id=1,
        blind=False,
        top=True,
    )

    response = client.post(
        "/api/v1/mocks/",
        json={
            "collection": "BLIND_75",
            "question_count": 1,
            "topic_ids": [arrays.id],
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


def test_create_mock_rejects_insufficient_questions_without_partial_session(
    client,
    db_session,
):
    token = register_and_login(client)
    arrays = create_topic(db_session, "Arrays")
    create_question(
        db_session, arrays.id, title="Only question", leetcode_id=1
    )

    response = client.post(
        "/api/v1/mocks/",
        json={
            "collection": "ALL",
            "question_count": 2,
            "topic_ids": [arrays.id],
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422
    assert db_session.scalar(select(MockSession)) is None


def test_mock_history_and_detail_are_scoped_to_current_user(
    client,
    db_session,
):
    topic = create_topic(db_session, "Arrays")
    create_question(
        db_session, topic.id, title="Two Sum", leetcode_id=1
    )

    owner_token = register_and_login(client, "owner@example.com")
    other_token = register_and_login(client, "other@example.com")

    created = client.post(
        "/api/v1/mocks/",
        json={"collection": "ALL", "question_count": 1},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert created.status_code == 201
    session_id = created.json()["id"]

    history = client.get(
        "/api/v1/mocks/",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert history.status_code == 200
    assert len(history.json()["items"]) == 1

    own_detail = client.get(
        f"/api/v1/mocks/{session_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert own_detail.status_code == 200
    assert len(own_detail.json()["session_questions"]) == 1

    other_detail = client.get(
        f"/api/v1/mocks/{session_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_detail.status_code == 404


def test_mock_endpoints_require_authentication(client):
    response = client.get("/api/v1/mocks/")
    assert response.status_code == 401


def test_topic_ids_must_be_unique(client, db_session):
    token = register_and_login(client)
    topic = create_topic(db_session, "Arrays")
    create_question(
        db_session, topic.id, title="Two Sum", leetcode_id=1
    )

    response = client.post(
        "/api/v1/mocks/",
        json={
            "collection": "ALL",
            "question_count": 1,
            "topic_ids": [topic.id, topic.id],
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


def test_inactive_questions_and_topics_are_excluded(client, db_session):
    token = register_and_login(client)
    active_topic = create_topic(db_session, "Arrays")
    inactive_topic = Topic(
        name="Archived",
        description="Inactive topic",
        is_active=False,
    )
    db_session.add(inactive_topic)
    db_session.flush()

    create_question(
        db_session,
        active_topic.id,
        title="Active question",
        leetcode_id=1,
    )
    create_question(
        db_session,
        active_topic.id,
        title="Inactive question",
        leetcode_id=2,
        active=False,
    )
    create_question(
        db_session,
        inactive_topic.id,
        title="Question in inactive topic",
        leetcode_id=3,
    )
    db_session.commit()

    response = client.post(
        "/api/v1/mocks/",
        json={"collection": "ALL", "question_count": 1},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201, response.text
    assert len(response.json()["session_questions"]) == 1
    assert response.json()["session_questions"][0]["question"]["title"] == (
        "Active question"
    )
