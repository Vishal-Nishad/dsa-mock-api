from sqlalchemy import select

from dsa_mock_api.database.models import (
    AuthGroup,
    AuthMembership,
    AuthUser,
    Question,
    Topic,
)


PASSWORD = "StrongPassword123"


def register_and_login(client, email="collection-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Collection",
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
    db_session.add(AuthMembership(user_id=user.id, group_id=admin_group.id))
    db_session.commit()


def admin_token(client, db_session):
    email = "collection-admin@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)
    return token


def create_topic(db_session, name="Arrays", is_active=True):
    topic = Topic(name=name, description="DSA topic", is_active=is_active)
    db_session.add(topic)
    db_session.commit()
    db_session.refresh(topic)
    return topic


def add_question(
    db_session,
    topic_id,
    *,
    title,
    leetcode_id,
    difficulty="EASY",
    blind=True,
    top=True,
    neet=False,
    active=True,
):
    question = Question(
        title=title,
        description=f"Description for {title}",
        leetcode_id=leetcode_id,
        difficulty=difficulty,
        topic_id=topic_id,
        problem_url=None,
        is_blind_75=blind,
        is_top_150=top,
        is_neetcode_150=neet,
        is_active=active,
    )
    db_session.add(question)
    db_session.commit()
    db_session.refresh(question)
    return question


def test_user_can_list_fixed_collections(client):
    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert {item["name"] for item in response.json()} == {
        "ALL", "BLIND_75", "TOP_150", "NEETCODE_150"
    }


def test_user_can_get_collection_details(client, db_session):
    topic = create_topic(db_session)
    add_question(db_session, topic.id, title="Two Sum", leetcode_id=1)

    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/blind_75",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "BLIND_75"
    assert response.json()["total_questions"] == 1


def test_user_can_list_collection_questions(client, db_session):
    topic = create_topic(db_session)
    add_question(db_session, topic.id, title="Two Sum", leetcode_id=1)
    add_question(
        db_session, topic.id, title="Valid Anagram", leetcode_id=242,
        blind=False, top=True,
    )
    add_question(
        db_session, topic.id, title="Inactive", leetcode_id=999,
        active=False,
    )

    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/BLIND_75/questions",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["title"] for item in body["items"]] == ["Two Sum"]


def test_all_collection_includes_questions_from_active_topics_only(
    client, db_session
):
    active_topic = create_topic(db_session, "Arrays")
    inactive_topic = create_topic(db_session, "Archived", is_active=False)
    add_question(
        db_session, active_topic.id, title="Two Sum", leetcode_id=1
    )
    add_question(
        db_session, inactive_topic.id, title="Archived question", leetcode_id=2
    )

    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/ALL/questions",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Two Sum"


def test_collection_questions_support_filters_and_pagination(
    client, db_session
):
    arrays = create_topic(db_session, "Arrays")
    strings = create_topic(db_session, "Strings")
    add_question(
        db_session, arrays.id, title="Two Sum", leetcode_id=1,
        difficulty="EASY",
    )
    add_question(
        db_session, strings.id, title="Longest Substring", leetcode_id=3,
        difficulty="MEDIUM",
    )

    token = register_and_login(client)
    response = client.get(
        f"/api/v1/collections/ALL/questions?topic_id={arrays.id}"
        "&difficulty=EASY&offset=0&limit=1",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["offset"] == 0
    assert body["limit"] == 1
    assert body["items"][0]["title"] == "Two Sum"


def test_collection_stats_include_difficulty_and_topic_counts(
    client, db_session
):
    arrays = create_topic(db_session, "Arrays")
    strings = create_topic(db_session, "Strings")
    add_question(
        db_session, arrays.id, title="Two Sum", leetcode_id=1,
        difficulty="EASY",
    )
    add_question(
        db_session, strings.id, title="Longest Substring", leetcode_id=3,
        difficulty="MEDIUM",
    )

    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/BLIND_75/stats",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total_questions"] == 2
    assert body["easy"] == 1
    assert body["medium"] == 1
    assert body["hard"] == 0
    assert {item["topic_name"] for item in body["topic_breakdown"]} == {
        "Arrays", "Strings"
    }


def test_unknown_collection_returns_404(client):
    token = register_and_login(client)
    response = client.get(
        "/api/v1/collections/UNKNOWN",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 404


def test_collection_endpoints_require_authentication(client):
    response = client.get("/api/v1/collections/")
    assert response.status_code == 401


def test_user_cannot_create_collections(client):
    token = register_and_login(client)
    response = client.post(
        "/api/v1/collections/",
        json={"name": "MY_COLLECTION"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 405


def test_admin_can_read_collections(client, db_session):
    token = admin_token(client, db_session)
    response = client.get(
        "/api/v1/collections/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200


def test_neetcode_150_collection_lists_only_its_questions(client, db_session):
    topic = create_topic(db_session)
    add_question(db_session, topic.id, title="Two Sum", leetcode_id=1, neet=True)
    add_question(
        db_session, topic.id, title="Car Fleet", leetcode_id=853,
        blind=False, top=False, neet=True,
    )
    add_question(db_session, topic.id, title="Candy", leetcode_id=135, blind=False)

    token = register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    detail = client.get("/api/v1/collections/neetcode_150", headers=headers)
    listing = client.get("/api/v1/collections/NEETCODE_150/questions", headers=headers)
    questions = client.get(
        "/api/v1/questions/", params={"collection": "NEETCODE_150"}, headers=headers
    )

    assert detail.status_code == 200
    assert detail.json()["total_questions"] == 2
    assert sorted(item["title"] for item in listing.json()["items"]) == [
        "Car Fleet", "Two Sum"
    ]
    assert questions.status_code == 200
