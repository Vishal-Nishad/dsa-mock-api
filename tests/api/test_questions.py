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



def test_admin_can_import_question_from_url(client, db_session, monkeypatch):
    from dsa_mock_api.modules.questions import importer

    topic = create_topic(db_session)
    token = admin_token(client, db_session, "question-import-admin@example.com")

    monkeypatch.setattr(
        importer,
        "retrieve_question_details",
        lambda _url, leetcode_id=None: importer.ImportedQuestion(
            title="Two Sum",
            description="Given nums and target, return the indices.",
            constraints=["2 <= nums.length <= 10^4"],
            difficulty="EASY",
            examples=[
                importer.ImportedExample(
                    input="nums = [2,7,11,15], target = 9",
                    output="[0,1]",
                    explanation="2 + 7 = 9",
                )
            ],
        ),
    )

    response = client.post(
        "/api/v1/questions/import",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "problem_url": "https://leetcode.com/problems/two-sum/description/",
            "topic_id": topic.id,
            "leetcode_id": 1,
            "difficulty": "MEDIUM",
            "is_blind_75": True,
            "is_top_150": True,
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Two Sum"
    assert body["difficulty"] == "EASY"  # Source difficulty takes precedence.
    assert body["problem_url"] == "https://leetcode.com/problems/two-sum/"
    assert len(body["sample_test_cases"]) == 1
    assert body["sample_test_cases"][0]["expected_output"] == "[0,1]"


def test_import_requires_question_create_permission(client, db_session):
    topic = create_topic(db_session)
    token = register_and_login(client, "question-import-user@example.com")
    response = client.post(
        "/api/v1/questions/import",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "problem_url": "https://leetcode.com/problems/two-sum/",
            "topic_id": topic.id,
            "difficulty": "EASY",
        },
    )
    assert response.status_code == 403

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


def test_opening_question_automatically_imports_details_once(
    client, db_session, monkeypatch
):
    from dsa_mock_api.modules.questions import importer

    topic = create_topic(db_session)
    question = Question(**question_payload(topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = register_and_login(client, "question-auto-import@example.com")
    calls = []

    def fake_retrieve(url, leetcode_id=None):
        calls.append(url)
        return importer.ImportedQuestion(
            title="Trapping Rain Water",
            description="Given n non-negative integers representing an elevation map, compute trapped rainwater.",
            constraints=["1 <= height.length <= 2 * 10^4"],
            difficulty="HARD",
            examples=[
                importer.ImportedExample(
                    input="height = [0,1,0,2,1,0,1,3,2,1,2,1]",
                    output="6",
                )
            ],
        )

    monkeypatch.setattr(importer, "retrieve_question_details", fake_retrieve)
    headers = {"Authorization": f"Bearer {token}"}

    first = client.get(f"/api/v1/questions/{question.id}", headers=headers)
    second = client.get(f"/api/v1/questions/{question.id}", headers=headers)

    assert first.status_code == 200, first.text
    assert first.json()["description"].startswith("Given n non-negative")
    assert len(first.json()["sample_test_cases"]) == 1
    assert second.status_code == 200
    assert len(calls) == 1


def test_failed_automatic_import_is_not_retried_during_cooldown(
    client, db_session, monkeypatch
):
    from fastapi import HTTPException

    from dsa_mock_api.modules.questions import importer, service

    topic = create_topic(db_session)
    question = Question(**question_payload(topic.id))
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)

    token = register_and_login(client, "question-import-cooldown@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    calls = []

    def failing_retrieve(url, leetcode_id=None):
        calls.append(url)
        raise HTTPException(status_code=502, detail="source blocked")

    monkeypatch.setattr(importer, "retrieve_question_details", failing_retrieve)

    first = client.get(f"/api/v1/questions/{question.id}", headers=headers)
    second = client.get(f"/api/v1/questions/{question.id}", headers=headers)

    # The question still opens; the failed import is only retried after cooldown.
    assert first.status_code == 200, first.text
    assert second.status_code == 200
    assert len(calls) == 1

    # An explicit retry (the UI's Retry button) skips the cooldown.
    retried = client.get(
        f"/api/v1/questions/{question.id}",
        params={"retry_import": "true"},
        headers=headers,
    )
    assert retried.status_code == 200
    assert len(calls) == 2

    monkeypatch.setattr(
        service.settings, "QUESTION_IMPORT_RETRY_COOLDOWN_SECONDS", 0
    )
    client.get(f"/api/v1/questions/{question.id}", headers=headers)
    assert len(calls) == 3


def test_me_lists_roles_and_permissions_for_admin_and_user(client, db_session):
    user_token = register_and_login(client, "plain-user@example.com")
    admin = admin_token(client, db_session, "roles-admin@example.com")

    user_me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {user_token}"}
    ).json()
    admin_me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {admin}"}
    ).json()

    assert user_me["roles"] == ["USER"]
    assert "questions:read" in user_me["permissions"]
    assert "questions:update" not in user_me["permissions"]
    assert "ADMIN" in admin_me["roles"]
    assert "questions:update" in admin_me["permissions"]
    assert "topics:create" in admin_me["permissions"]
