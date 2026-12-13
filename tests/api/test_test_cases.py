from sqlalchemy import select

from dsa_mock_api.database.models import (
    AuthGroup,
    AuthMembership,
    AuthUser,
    Question,
    QuestionTestCase,
    Topic,
)

PASSWORD = "StrongPassword123"


def register_login(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Test",
            "last_name": "User",
        },
    )
    assert response.status_code == 201
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    return response.json()["access_token"]


def make_question(db_session):
    topic = Topic(name="Arrays", description="Array problems", is_active=True)
    db_session.add(topic)
    db_session.flush()
    question = Question(
        title="Two Sum",
        description="Return indices of two values.",
        difficulty="EASY",
        topic_id=topic.id,
        is_active=True,
    )
    db_session.add(question)
    db_session.flush()
    db_session.add_all(
        [
            QuestionTestCase(
                question_id=question.id,
                position=1,
                input_data="2 7 9 11",
                expected_output="0 1",
                is_sample=True,
                is_hidden=False,
            ),
            QuestionTestCase(
                question_id=question.id,
                position=2,
                input_data="3 2 4 6",
                expected_output="1 2",
                is_sample=False,
                is_hidden=True,
            ),
        ]
    )
    db_session.commit()
    db_session.refresh(question)
    return question


def test_question_response_only_exposes_sample_cases(client, db_session):
    question = make_question(db_session)
    token = register_login(client, "sample-cases@example.com")
    response = client.get(
        f"/api/v1/questions/{question.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    cases = response.json()["sample_test_cases"]
    assert len(cases) == 1
    assert cases[0]["input_data"] == "2 7 9 11"
    assert "3 2 4 6" not in response.text


def test_admin_can_replace_test_cases(client, db_session):
    question = make_question(db_session)
    email = "test-case-admin@example.com"
    token = register_login(client, email)
    user = db_session.scalar(select(AuthUser).where(AuthUser.email == email))
    group = db_session.scalar(select(AuthGroup).where(AuthGroup.role == "ADMIN"))
    db_session.add(AuthMembership(user_id=user.id, group_id=group.id))
    db_session.commit()

    response = client.put(
        f"/api/v1/questions/{question.id}/test-cases",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "test_cases": [
                {
                    "position": 1,
                    "input_data": "1 2 3",
                    "expected_output": "0 1",
                    "is_sample": True,
                    "is_hidden": False,
                },
                {
                    "position": 2,
                    "input_data": "hidden input",
                    "expected_output": "hidden output",
                    "is_sample": False,
                    "is_hidden": True,
                },
            ]
        },
    )
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_regular_user_cannot_read_hidden_test_cases(client, db_session):
    question = make_question(db_session)
    token = register_login(client, "test-case-user@example.com")
    response = client.get(
        f"/api/v1/questions/{question.id}/test-cases",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
