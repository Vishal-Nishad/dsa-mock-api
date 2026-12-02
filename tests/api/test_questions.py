from sqlalchemy import select

from dsa_mock_api.database.models import (
    AuthGroup,
    AuthMembership,
    AuthUser,
    Question,
    Topic,
)


PASSWORD = "StrongPassword123"


def register_and_login(client, email="question-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Question",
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


def assign_admin(db_session, email):
    user = db_session.scalar(select(AuthUser).where(AuthUser.email == email))
    admin_group = db_session.scalar(
        select(AuthGroup).where(AuthGroup.role == "ADMIN")
    )
    assert user is not None and admin_group is not None
    db_session.add(AuthMembership(user_id=user.id, group_id=admin_group.id))
    db_session.commit()


def create_topic(db_session, name="Arrays"):
    topic = Topic(name=name, description="DSA topic", is_active=True)
    db_session.add(topic)
    db_session.commit()
    db_session.refresh(topic)
    return topic


def question_payload(topic_id, **overrides):
    payload = {
        "title": "Two Sum",
        "description": "Given an array of integers, return indices of two numbers that add up to target.",
        "leetcode_id": 1,
        "difficulty": "EASY",
        "topic_id": topic_id,
        "problem_url": "https://leetcode.com/problems/two-sum/",
        "is_blind_75": True,
        "is_top_150": True,
    }
    payload.update(overrides)
    return payload


def admin_token(client, db_session, email="question-admin@example.com"):
    token = register_and_login(client, email)
    assign_admin(db_session, email)
    return token


def test_user_can_list_questions(client, db_session):
    topic = create_topic(db_session)
    db_session.add(Question(**question_payload(topic.id)))
    db_session.commit()

    token = register_and_login(client)
    response = client.get(
        "/api/v1/questions/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["topic"]["name"] == "Arrays"


def test_user_cannot_create_question(client, db_session):
    topic = create_topic(db_session)
    token = register_and_login(client)
    response = client.post(
        "/api/v1/questions/",
        json=question_payload(topic.id),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_can_create_question(client, db_session):
    topic = create_topic(db_session)
    token = admin_token(client, db_session)
    response = client.post(
        "/api/v1/questions/",
        json=question_payload(topic.id),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Two Sum"
    assert body["topic_id"] == topic.id
    assert body["topic"]["name"] == "Arrays"
    assert body["difficulty"] == "EASY"


def test_question_requires_active_topic(client, db_session):
    token = admin_token(client, db_session)
    response = client.post(
        "/api/v1/questions/",
        json=question_payload(99999),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404


def test_admin_cannot_create_duplicate_leetcode_id(client, db_session):
    topic = create_topic(db_session)
    token = admin_token(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    first = client.post(
        "/api/v1/questions/", json=question_payload(topic.id), headers=headers
    )
    second = client.post(
        "/api/v1/questions/",
        json=question_payload(topic.id, title="Duplicate Two Sum"),
        headers=headers,
    )
    assert first.status_code == 201
    assert second.status_code == 409


def test_admin_can_get_question_details(client, db_session):
    topic = create_topic(db_session)
    question = Question(**question_payload(topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = register_and_login(client)
    response = client.get(
        f"/api/v1/questions/{question.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["topic"]["id"] == topic.id


def test_admin_can_update_question_and_topic(client, db_session):
    first_topic = create_topic(db_session, "Arrays")
    second_topic = create_topic(db_session, "Strings")
    question = Question(**question_payload(first_topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = admin_token(client, db_session)
    response = client.patch(
        f"/api/v1/questions/{question.id}",
        json={"title": "Two Sum Updated", "topic_id": second_topic.id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Two Sum Updated"
    assert response.json()["topic"]["name"] == "Strings"


def test_user_cannot_update_question(client, db_session):
    topic = create_topic(db_session)
    question = Question(**question_payload(topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = register_and_login(client)
    response = client.patch(
        f"/api/v1/questions/{question.id}",
        json={"title": "Unauthorized update"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_can_soft_delete_question(client, db_session):
    topic = create_topic(db_session)
    question = Question(**question_payload(topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = admin_token(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}
    deleted = client.delete(f"/api/v1/questions/{question.id}", headers=headers)
    fetched = client.get(f"/api/v1/questions/{question.id}", headers=headers)
    listed = client.get("/api/v1/questions/", headers=headers)

    assert deleted.status_code == 204
    assert fetched.status_code == 404
    assert all(item["id"] != question.id for item in listed.json())


def test_question_list_filters_by_topic_difficulty_and_collection(client, db_session):
    arrays = create_topic(db_session, "Arrays")
    strings = create_topic(db_session, "Strings")
    db_session.add_all(
        [
            Question(**question_payload(arrays.id)),
            Question(
                **question_payload(
                    strings.id,
                    title="Valid Anagram",
                    leetcode_id=242,
                    difficulty="EASY",
                    is_blind_75=False,
                    is_top_150=True,
                )
            ),
        ]
    )
    db_session.commit()

    token = register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get(
        f"/api/v1/questions/?topic_id={arrays.id}&difficulty=EASY&collection=BLIND_75",
        headers=headers,
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Two Sum"


def test_blank_question_title_is_rejected(client, db_session):
    topic = create_topic(db_session)
    token = admin_token(client, db_session)
    response = client.post(
        "/api/v1/questions/",
        json=question_payload(topic.id, title="   "),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
