from datetime import datetime, timezone

from sqlalchemy import select

from dsa_mock_api.common.enums import AttemptStatus, CollectionType
from dsa_mock_api.database.models import (
    Attempt,
    AuthUser,
    MockSession,
    Question,
    Topic,
)


PASSWORD = "StrongPassword123"


def register_and_login(client, email="progress-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Progress",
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
    topic = Topic(
        name=name,
        description=f"{name} problems",
        is_active=True,
    )
    db_session.add(topic)
    db_session.flush()
    return topic


def create_question(
    db_session,
    topic_id,
    *,
    title,
    leetcode_id,
    blind=False,
    top=False,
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


def add_attempt(
    db_session,
    user_id,
    question_id,
    status,
    day,
):
    attempt = Attempt(
        user_id=user_id,
        question_id=question_id,
        status=status,
        attempted_at=datetime(2026, 12, day, tzinfo=timezone.utc),
    )
    db_session.add(attempt)
    db_session.flush()
    return attempt


def test_progress_overview_counts_unique_questions_and_recent_attempts(
    client,
    db_session,
):
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "progress-user@example.com")
    )
    arrays = create_topic(db_session, "Arrays")
    q1 = create_question(
        db_session, arrays.id, title="Two Sum", leetcode_id=1
    )
    q2 = create_question(
        db_session, arrays.id, title="Best Time to Buy", leetcode_id=2
    )
    create_question(
        db_session, arrays.id, title="Contains Duplicate", leetcode_id=3
    )

    # Repeated attempts must not inflate the unique-question counters.
    add_attempt(db_session, user.id, q1.id, AttemptStatus.NOT_SOLVED, 1)
    add_attempt(db_session, user.id, q1.id, AttemptStatus.SOLVED, 2)
    add_attempt(db_session, user.id, q2.id, AttemptStatus.NOT_SOLVED, 3)
    db_session.commit()

    response = client.get(
        "/api/v1/progress/overview",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    progress = body["question_progress"]

    assert progress == {
        "total_questions": 3,
        "attempted_questions": 2,
        "solved_questions": 1,
        "unattempted_questions": 1,
        "attempted_not_solved_questions": 1,
        "completion_percentage": 33.33,
    }
    assert body["total_attempts"] == 3
    assert len(body["recent_attempts"]) == 3
    assert body["recent_attempts"][0]["question_id"] == q2.id
    assert body["mock_sessions"]["total_sessions"] == 0


def test_collection_progress_respects_collection_membership(
    client,
    db_session,
):
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "progress-user@example.com")
    )
    arrays = create_topic(db_session, "Arrays")

    both = create_question(
        db_session,
        arrays.id,
        title="Both collections",
        leetcode_id=1,
        blind=True,
        top=True,
    )
    blind_only = create_question(
        db_session,
        arrays.id,
        title="Blind only",
        leetcode_id=2,
        blind=True,
    )
    create_question(
        db_session,
        arrays.id,
        title="Top only",
        leetcode_id=3,
        top=True,
    )
    create_question(
        db_session,
        arrays.id,
        title="All only",
        leetcode_id=4,
    )

    add_attempt(db_session, user.id, both.id, AttemptStatus.SOLVED, 1)
    add_attempt(db_session, user.id, blind_only.id, AttemptStatus.NOT_SOLVED, 2)
    db_session.commit()

    response = client.get(
        "/api/v1/progress/collections",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    results = {item["collection"]: item for item in response.json()}

    assert results["ALL"]["total_questions"] == 4
    assert results["ALL"]["attempted_questions"] == 2
    assert results["ALL"]["solved_questions"] == 1

    assert results["BLIND_75"]["total_questions"] == 2
    assert results["BLIND_75"]["attempted_questions"] == 2
    assert results["BLIND_75"]["solved_questions"] == 1

    assert results["TOP_150"]["total_questions"] == 2
    assert results["TOP_150"]["attempted_questions"] == 1
    assert results["TOP_150"]["solved_questions"] == 1


def test_topic_progress_can_be_filtered_by_collection(client, db_session):
    token = register_and_login(client)
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "progress-user@example.com")
    )
    arrays = create_topic(db_session, "Arrays")
    trees = create_topic(db_session, "Trees")

    array_question = create_question(
        db_session,
        arrays.id,
        title="Two Sum",
        leetcode_id=1,
        blind=True,
    )
    create_question(
        db_session,
        trees.id,
        title="Invert Tree",
        leetcode_id=2,
        top=True,
    )
    add_attempt(
        db_session,
        user.id,
        array_question.id,
        AttemptStatus.SOLVED,
        1,
    )
    db_session.commit()

    response = client.get(
        "/api/v1/progress/topics?collection=BLIND_75",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    assert len(response.json()) == 1
    assert response.json()[0]["topic_name"] == "Arrays"
    assert response.json()[0]["solved_questions"] == 1
    assert response.json()[0]["completion_percentage"] == 100.0


def test_inactive_questions_and_topics_are_excluded_from_progress(
    client,
    db_session,
):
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
        title="Inactive topic question",
        leetcode_id=3,
    )
    db_session.commit()

    response = client.get(
        "/api/v1/progress/overview",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["question_progress"]["total_questions"] == 1


def test_progress_requires_authentication(client):
    response = client.get("/api/v1/progress/overview")
    assert response.status_code == 401


def test_user_progress_does_not_include_other_users_attempts(
    client,
    db_session,
):
    owner_token = register_and_login(client, "owner-progress@example.com")
    other_token = register_and_login(client, "other-progress@example.com")

    owner = db_session.scalar(
        select(AuthUser).where(AuthUser.email == "owner-progress@example.com")
    )
    topic = create_topic(db_session, "Arrays")
    question = create_question(
        db_session,
        topic.id,
        title="Two Sum",
        leetcode_id=1,
    )
    add_attempt(
        db_session,
        owner.id,
        question.id,
        AttemptStatus.SOLVED,
        1,
    )
    db_session.commit()

    response = client.get(
        "/api/v1/progress/overview",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert response.status_code == 200
    assert response.json()["question_progress"]["attempted_questions"] == 0
    assert response.json()["question_progress"]["solved_questions"] == 0
