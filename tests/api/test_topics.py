from sqlalchemy import select

from dsa_mock_api.database.models import AuthGroup, AuthMembership, AuthUser


def register_and_login(client, email="topic-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "first_name": "Topic",
            "last_name": "Tester",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def assign_admin(db_session, email):
    user = db_session.scalar(
        select(AuthUser).where(AuthUser.email == email)
    )
    admin_group = db_session.scalar(
        select(AuthGroup).where(AuthGroup.role == "ADMIN")
    )
    assert user is not None
    assert admin_group is not None

    db_session.add(
        AuthMembership(user_id=user.id, group_id=admin_group.id)
    )
    db_session.commit()


def test_user_can_list_topics(client):
    token = register_and_login(client)
    response = client.get(
        "/api/v1/topics/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_user_cannot_create_topic(client):
    token = register_and_login(client)
    response = client.post(
        "/api/v1/topics/",
        json={"name": "Arrays"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_admin_can_create_topic(client, db_session):
    email = "admin-topic@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)

    response = client.post(
        "/api/v1/topics/",
        json={"name": "Arrays", "description": "Array problems"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Arrays"
    assert response.json()["is_active"] is True


def test_admin_cannot_create_duplicate_topic(client, db_session):
    email = "admin-duplicate-topic@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post(
        "/api/v1/topics/", json={"name": "Arrays"}, headers=headers
    )
    second = client.post(
        "/api/v1/topics/", json={"name": "Arrays"}, headers=headers
    )
    assert first.status_code == 201
    assert second.status_code == 409


def test_admin_can_update_topic(client, db_session):
    email = "admin-update-topic@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/topics/", json={"name": "Arrays"}, headers=headers
    )
    topic_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/topics/{topic_id}",
        json={"name": "Array and Hashing", "description": "Updated"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Array and Hashing"
    assert updated.json()["description"] == "Updated"


def test_user_cannot_update_topic(client, db_session):
    admin_email = "admin-create-for-user@example.com"
    admin_token = register_and_login(client, admin_email)
    assign_admin(db_session, admin_email)
    created = client.post(
        "/api/v1/topics/",
        json={"name": "Trees"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    topic_id = created.json()["id"]

    user_token = register_and_login(client, "normal-topic-user@example.com")
    response = client.patch(
        f"/api/v1/topics/{topic_id}",
        json={"name": "Updated Trees"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 403


def test_admin_can_soft_delete_topic(client, db_session):
    email = "admin-delete-topic@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/topics/", json={"name": "Graphs"}, headers=headers
    )
    topic_id = created.json()["id"]

    deleted = client.delete(
        f"/api/v1/topics/{topic_id}", headers=headers
    )
    assert deleted.status_code == 204

    get_response = client.get(
        f"/api/v1/topics/{topic_id}", headers=headers
    )
    assert get_response.status_code == 404

    list_response = client.get("/api/v1/topics/", headers=headers)
    assert all(item["id"] != topic_id for item in list_response.json())


def test_topic_name_must_not_be_blank(client, db_session):
    email = "admin-blank-topic@example.com"
    token = register_and_login(client, email)
    assign_admin(db_session, email)

    response = client.post(
        "/api/v1/topics/",
        json={"name": "   "},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422
