from sqlalchemy import select

from dsa_mock_api.common.enums import MockSessionStatus
from dsa_mock_api.database.models import MockSession

PASSWORD = "StrongPassword123"


def register_and_login(client, email="lifecycle-user@example.com"):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Lifecycle",
            "last_name": "Tester",
        },
    )
    assert registration.status_code == 201, registration.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def create_mock(client, db_session, token, *, count=1, email_suffix="one"):
    from dsa_mock_api.database.models import Question, Topic

    topic = Topic(
        name=f"Lifecycle Arrays {email_suffix}",
        description="Lifecycle test topic",
        is_active=True,
    )
    db_session.add(topic)
    db_session.flush()

    for index in range(count):
        db_session.add(
            Question(
                title=f"Lifecycle Question {email_suffix} {index + 1}",
                description="Question description",
                leetcode_id=90000 + (len(email_suffix) * 100) + index,
                difficulty="EASY",
                topic_id=topic.id,
                is_blind_75=True,
                is_top_150=True,
                is_active=True,
            )
        )
    db_session.commit()

    response = client.post(
        "/api/v1/mocks/",
        json={
            "collection": "ALL",
            "question_count": count,
            "topic_ids": [topic.id],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def submit(client, token, session_id, session_question_id, **overrides):
    payload = {
        "status": "SOLVED",
        "time_taken_seconds": 120,
        "notes": "Explained the approach and complexity",
    }
    payload.update(overrides)
    return client.post(
        f"/api/v1/mocks/{session_id}/questions/{session_question_id}/submit",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )


def test_user_can_submit_answer_for_session_question(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question = mock["session_questions"][0]

    response = submit(
        client, token, mock["id"], session_question["id"],
        status="PARTIALLY_SOLVED",
        time_taken_seconds=240,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["question_id"] == session_question["question_id"]
    assert body["session_question_id"] == session_question["id"]
    assert body["status"] == "PARTIALLY_SOLVED"
    assert body["time_taken_seconds"] == 240


def test_session_answer_submission_requires_authentication(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question = mock["session_questions"][0]

    response = client.post(
        f"/api/v1/mocks/{mock['id']}/questions/{session_question['id']}/submit",
        json={"status": "SOLVED"},
    )

    assert response.status_code == 401


def test_user_cannot_submit_to_another_users_mock(client, db_session):
    owner_token = register_and_login(client, "lifecycle-owner@example.com")
    visitor_token = register_and_login(client, "lifecycle-visitor@example.com")
    mock = create_mock(client, db_session, owner_token, email_suffix="owner")
    session_question = mock["session_questions"][0]

    response = submit(
        client, visitor_token, mock["id"], session_question["id"]
    )

    assert response.status_code == 404


def test_session_question_must_belong_to_requested_mock(client, db_session):
    token = register_and_login(client)
    first_mock = create_mock(
        client, db_session, token, email_suffix="first"
    )
    second_mock = create_mock(
        client, db_session, token, email_suffix="second"
    )

    response = submit(
        client,
        token,
        first_mock["id"],
        second_mock["session_questions"][0]["id"],
    )

    assert response.status_code == 404


def test_duplicate_session_question_submission_returns_conflict(
    client, db_session
):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question_id = mock["session_questions"][0]["id"]

    first = submit(client, token, mock["id"], session_question_id)
    second = submit(client, token, mock["id"], session_question_id)

    assert first.status_code == 201, first.text
    assert second.status_code == 409


def test_mock_cannot_be_completed_until_every_question_has_an_outcome(
    client, db_session
):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token, count=2)
    first_question_id = mock["session_questions"][0]["id"]
    submit(client, token, mock["id"], first_question_id)

    response = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert "1 question(s)" in response.json()["detail"]


def test_result_is_not_available_before_completion(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)

    response = client.get(
        f"/api/v1/mocks/{mock['id']}/result",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409


def test_complete_mock_calculates_score_and_returns_question_results(
    client, db_session
):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token, count=4)
    headers = {"Authorization": f"Bearer {token}"}
    statuses = ["SOLVED", "PARTIALLY_SOLVED", "NOT_SOLVED", "SKIPPED"]

    for item, attempt_status in zip(mock["session_questions"], statuses):
        response = submit(
            client,
            token,
            mock["id"],
            item["id"],
            status=attempt_status,
            time_taken_seconds=60,
        )
        assert response.status_code == 201, response.text

    completed = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers=headers,
    )

    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "COMPLETED"
    assert body["total_questions"] == 4
    assert body["submitted_questions"] == 4
    assert body["remaining_questions"] == 0
    assert body["solved_count"] == 1
    assert body["partially_solved_count"] == 1
    assert body["not_solved_count"] == 1
    assert body["skipped_count"] == 1
    assert body["score_percentage"] == 25.0
    assert body["total_time_taken_seconds"] == 240
    assert body["completed_at"] is not None
    assert [item["position"] for item in body["questions"]] == [1, 2, 3, 4]
    assert [item["attempt"]["status"] for item in body["questions"]] == statuses

    result_response = client.get(
        f"/api/v1/mocks/{mock['id']}/result",
        headers=headers,
    )
    assert result_response.status_code == 200, result_response.text
    assert result_response.json()["score_percentage"] == 25.0

    session = db_session.scalar(
        select(MockSession).where(MockSession.id == mock["id"])
    )
    assert session.status == MockSessionStatus.COMPLETED
    assert session.completed_at is not None


def test_completing_already_completed_mock_is_idempotent(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question_id = mock["session_questions"][0]["id"]
    submit(client, token, mock["id"], session_question_id)

    first = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {token}"},
    )
    second = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert first.status_code == second.status_code == 200
    assert first.json()["completed_at"] == second.json()["completed_at"]
    assert first.json()["score_percentage"] == second.json()["score_percentage"]


def test_completed_mock_rejects_further_submissions(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question_id = mock["session_questions"][0]["id"]
    assert submit(client, token, mock["id"], session_question_id).status_code == 201
    assert client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200

    response = submit(client, token, mock["id"], session_question_id)

    assert response.status_code == 409


def test_mock_result_is_private_to_session_owner(client, db_session):
    owner_token = register_and_login(client, "result-owner@example.com")
    visitor_token = register_and_login(client, "result-visitor@example.com")
    mock = create_mock(client, db_session, owner_token, email_suffix="result")
    session_question_id = mock["session_questions"][0]["id"]
    submit(client, owner_token, mock["id"], session_question_id)
    completed = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert completed.status_code == 200

    response = client.get(
        f"/api/v1/mocks/{mock['id']}/result",
        headers={"Authorization": f"Bearer {visitor_token}"},
    )

    assert response.status_code == 404


def test_abandoned_mock_cannot_be_completed(client, db_session):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session = db_session.scalar(
        select(MockSession).where(MockSession.id == mock["id"])
    )
    session.status = MockSessionStatus.ABANDONED
    db_session.commit()

    response = client.post(
        f"/api/v1/mocks/{mock['id']}/complete",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409


def test_legacy_attempt_endpoint_also_rejects_duplicate_session_link(
    client, db_session
):
    token = register_and_login(client)
    mock = create_mock(client, db_session, token)
    session_question = mock["session_questions"][0]
    payload = {
        "question_id": session_question["question_id"],
        "session_question_id": session_question["id"],
        "status": "SOLVED",
    }
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post("/api/v1/attempts/", json=payload, headers=headers)
    second = client.post("/api/v1/attempts/", json=payload, headers=headers)

    assert first.status_code == 201, first.text
    assert second.status_code == 409


def test_mock_detail_reports_each_questions_attempt_status(client, db_session):
    token = register_and_login(client, "status-user@example.com")
    session = create_mock(client, db_session, token, count=2, email_suffix="status")
    first, second = sorted(session["session_questions"], key=lambda q: q["position"])
    assert first["attempt_status"] is None and second["attempt_status"] is None

    response = submit(client, token, session["id"], first["id"], status="SKIPPED")
    assert response.status_code in (200, 201), response.text

    detail = client.get(
        f"/api/v1/mocks/{session['id']}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    statuses = {q["id"]: q["attempt_status"] for q in detail["session_questions"]}
    assert statuses == {first["id"]: "SKIPPED", second["id"]: None}
