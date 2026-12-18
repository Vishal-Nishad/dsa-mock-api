
from sqlalchemy import select

from dsa_mock_api.database.models import (
    AuthGroup,
    AuthMembership,
    AuthUser,
)


def register_user(client, email="user@example.com"):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123",
            "first_name": "Test",
            "last_name": "User",
        },
    )


def login_user(client, email="user@example.com"):
    return client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "StrongPassword123",
        },
    )


def test_register_user(client):
    response = register_user(client)

    assert response.status_code == 201
    assert response.json()["email"] == "user@example.com"
    assert "password_hash" not in response.json()


def test_duplicate_registration(client):
    register_user(client)

    response = register_user(client)

    assert response.status_code == 409


def test_login_success(client):
    register_user(client)

    response = login_user(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_invalid_password(client):
    register_user(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "user@example.com",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401


def test_me_requires_authentication(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_me_returns_current_user(client):
    register_user(client)
    token = login_user(client).json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"


# def test_user_cannot_create_question(client):
#     register_user(client)
#     token = login_user(client).json()["access_token"]

#     response = client.post(
#         "/api/v1/questions/",
#         headers={"Authorization": f"Bearer {token}"},
#     )

#     assert response.status_code == 403


# def test_user_can_read_questions(client):
#     register_user(client)
#     token = login_user(client).json()["access_token"]

#     response = client.get(
#         "/api/v1/questions/",
#         headers={"Authorization": f"Bearer {token}"},
#     )

#     assert response.status_code == 200


# def test_admin_can_create_question(client, db_session):
#     register_user(client, "admin@example.com")

#     user = db_session.scalar(
#         select(AuthUser).where(AuthUser.email == "admin@example.com")
#     )
#     admin_group = db_session.scalar(
#         select(AuthGroup).where(AuthGroup.role == "ADMIN")
#     )

#     db_session.add(
#         AuthMembership(
#             user_id=user.id,
#             group_id=admin_group.id,
#         )
#     )
#     db_session.commit()

#     token = login_user(client, "admin@example.com").json()["access_token"]

#     response = client.post(
#         "/api/v1/questions/",
#         headers={"Authorization": f"Bearer {token}"},
#     )

#     assert response.status_code == 200
#     assert response.json()["message"] == "Question creation authorized"


# def test_admin_can_delete_question(client, db_session):
#     register_user(client, "admin@example.com")

#     user = db_session.scalar(
#         select(AuthUser).where(AuthUser.email == "admin@example.com")
#     )
#     admin_group = db_session.scalar(
#         select(AuthGroup).where(AuthGroup.role == "ADMIN")
#     )

#     db_session.add(
#         AuthMembership(
#             user_id=user.id,
#             group_id=admin_group.id,
#         )
#     )
#     db_session.commit()

#     token = login_user(client, "admin@example.com").json()["access_token"]

#     response = client.delete(
#         "/api/v1/questions/123",
#         headers={"Authorization": f"Bearer {token}"},
#     )

#     assert response.status_code == 200



def test_refresh_rotates_token(client):
    register_user(client)

    login_response = login_user(client)
    assert login_response.status_code == 200

    old_refresh_token = client.cookies.get("refresh_token")
    assert old_refresh_token

    refresh_response = client.post("/api/v1/auth/refresh")

    assert refresh_response.status_code == 200
    assert refresh_response.json()["access_token"]

    new_refresh_token = client.cookies.get("refresh_token")

    assert new_refresh_token
    assert new_refresh_token != old_refresh_token


def test_logout_revokes_refresh_token(client):
    register_user(client)
    login_user(client)

    old_refresh_token = client.cookies.get("refresh_token")
    assert old_refresh_token

    logout_response = client.post("/api/v1/auth/logout")

    assert logout_response.status_code == 200

    # Restore the old cookie to simulate someone trying to reuse it.
    client.cookies.set(
        "refresh_token",
        old_refresh_token,
        path="/api/v1/auth",
    )

    refresh_response = client.post("/api/v1/auth/refresh")

    assert refresh_response.status_code == 401


def test_refresh_token_reuse_revokes_token_family(client):
    register_user(client)

    # Login: receive refresh token A.
    login_user(client)
    old_token = client.cookies.get("refresh_token")

    assert old_token

    # Rotate A -> B.
    first_refresh = client.post("/api/v1/auth/refresh")
    assert first_refresh.status_code == 200

    new_token = client.cookies.get("refresh_token")

    assert new_token
    assert new_token != old_token

    # Remove all automatically stored cookies so the request
    # contains only the old token A.
    client.cookies.clear()

    reuse_response = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"refresh_token={old_token}"},
    )

    assert reuse_response.status_code == 401

    # Reuse detection should have revoked the entire token family,
    # including the replacement token B.
    second_refresh = client.post(
        "/api/v1/auth/refresh",
        headers={"Cookie": f"refresh_token={new_token}"},
    )

    assert second_refresh.status_code == 401


def test_session_ends_at_fixed_time_after_login(client, db_session):
    from datetime import UTC, datetime, timedelta

    from dsa_mock_api.core.config import settings
    from dsa_mock_api.database.models import AuthRefreshToken
    from dsa_mock_api.modules.auth.token_service import get_utc_datetime

    register_user(client)
    login_user(client)

    first = db_session.scalars(select(AuthRefreshToken)).one()
    login_expiry = get_utc_datetime(first.expires_at)
    lifetime = login_expiry - datetime.now(UTC)
    assert timedelta(hours=settings.REFRESH_TOKEN_EXPIRE_HOURS) - lifetime < timedelta(
        minutes=1
    )

    # Refreshing issues a new token but keeps the login's end time.
    for _ in range(2):
        assert client.post("/api/v1/auth/refresh").status_code == 200
    db_session.expire_all()
    tokens = db_session.scalars(select(AuthRefreshToken)).all()
    assert len(tokens) == 3
    assert {get_utc_datetime(token.expires_at) for token in tokens} == {login_expiry}

    # Once that time has passed, refresh fails and the user must sign in again.
    current = next(token for token in tokens if token.revoked_at is None)
    current.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert client.post("/api/v1/auth/refresh").status_code == 401
