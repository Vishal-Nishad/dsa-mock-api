import json
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from dsa_mock_api.common.enums import SubmissionStatus
from dsa_mock_api.core.config import settings
from dsa_mock_api.database.models import (
    Attempt,
    AuthUser,
    CoachHint,
    MockSession,
    Question,
    QuestionTestCase,
    Topic,
)
from dsa_mock_api.modules.coach import llm
from dsa_mock_api.modules.submissions.onlinecompiler import JudgedTest, TestSuiteResult

PASSWORD = "StrongPassword123"


def login(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Coach",
            "last_name": "Tester",
        },
    )
    assert response.status_code == 201, response.text
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def user_id(db_session, email):
    return db_session.scalar(select(AuthUser.id).where(AuthUser.email == email))


def seed_questions(db_session):
    """Arrays: 2 Easy, 1 Medium, 1 Hard. Graphs: 1 Easy, 1 Medium."""
    arrays = Topic(name="Arrays", description="Arrays", is_active=True)
    graphs = Topic(name="Graphs", description="Graphs", is_active=True)
    db_session.add_all([arrays, graphs])
    db_session.flush()
    specs = [
        ("Two Sum", "EASY", arrays),
        ("Contains Duplicate", "EASY", arrays),
        ("Product of Array Except Self", "MEDIUM", arrays),
        ("Trapping Rain Water", "HARD", arrays),
        ("Flood Fill", "EASY", graphs),
        ("Number of Islands", "MEDIUM", graphs),
    ]
    questions = {}
    for title, difficulty, topic in specs:
        question = Question(
            title=title,
            description=f"{title} description",
            difficulty=difficulty,
            topic_id=topic.id,
            is_active=True,
        )
        db_session.add(question)
        db_session.flush()
        db_session.add(
            QuestionTestCase(
                question_id=question.id,
                position=1,
                input_data="1",
                expected_output="1",
                is_sample=True,
                is_hidden=False,
            )
        )
        questions[title] = question
    db_session.commit()
    return questions


def add_attempt(db_session, uid, question, status, seconds=None):
    db_session.add(
        Attempt(
            user_id=uid,
            question_id=question.id,
            status=status,
            time_taken_seconds=seconds,
        )
    )
    db_session.commit()


def fake_ai(monkeypatch, reply):
    calls = []

    def chat(messages, **kwargs):
        calls.append({"messages": messages, **kwargs})
        return reply(len(calls)) if callable(reply) else reply

    monkeypatch.setattr(llm, "chat", chat)
    return calls


# --------------------------------------------------------------------------
# Dashboard overview
# --------------------------------------------------------------------------


def test_insight_without_attempts_recommends_a_start_without_ai(
    client, db_session, monkeypatch
):
    seed_questions(db_session)
    headers = login(client, "coach-new@example.com")
    calls = fake_ai(monkeypatch, "unused")

    response = client.get("/api/v1/coach/insights", headers=headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "starter"
    assert body["retry"] is None
    assert body["next_up"]["title"] == "Two Sum"
    assert body["next_up"]["target_minutes"] == 15
    assert "No attempts yet" in body["summary"]
    assert calls == []


def test_insight_is_written_by_ai_once_and_again_after_new_attempts(
    client, db_session, monkeypatch
):
    questions = seed_questions(db_session)
    email = "coach-ai@example.com"
    headers = login(client, email)
    uid = user_id(db_session, email)
    add_attempt(db_session, uid, questions["Two Sum"], "SOLVED", 300)
    add_attempt(db_session, uid, questions["Flood Fill"], "SKIPPED", 4)
    calls = fake_ai(monkeypatch, lambda n: f'"You did well, round {n}."')

    first = client.get("/api/v1/coach/insights", headers=headers).json()
    second = client.get("/api/v1/coach/insights", headers=headers).json()

    assert first["source"] == "ai"
    assert first["summary"] == "You did well, round 1."
    assert second["summary"] == "You did well, round 1."
    assert len(calls) == 1
    facts = calls[0]["messages"][1]["content"]
    assert "Flood Fill" in facts and "Two Sum" in facts
    assert calls[0]["model"] == settings.COACH_MODEL
    assert first["retry"]["title"] == "Flood Fill"
    assert first["retry"]["reason"] == "Retry: skipped after 4s last time"
    # Graphs has an unsolved attempt, so it is the weak topic.
    assert first["next_up"]["title"] == "Number of Islands"

    add_attempt(db_session, uid, questions["Flood Fill"], "SOLVED", 200)
    third = client.get("/api/v1/coach/insights", headers=headers).json()
    assert third["summary"] == "You did well, round 2."
    assert third["retry"] is None


def test_insight_falls_back_to_plain_text_when_ai_is_down(client, db_session):
    questions = seed_questions(db_session)
    email = "coach-down@example.com"
    headers = login(client, email)
    add_attempt(db_session, user_id(db_session, email), questions["Two Sum"], "SOLVED")

    body = client.get("/api/v1/coach/insights", headers=headers).json()

    assert body["source"] == "fallback"
    assert body["ai_error"] == "Live AI disabled in tests"
    assert body["summary"].startswith("You've solved 1 of 6 questions.")


def test_insight_refresh_has_a_cooldown(client, db_session, monkeypatch):
    questions = seed_questions(db_session)
    email = "coach-refresh@example.com"
    headers = login(client, email)
    add_attempt(db_session, user_id(db_session, email), questions["Two Sum"], "SOLVED")
    fake_ai(monkeypatch, "Fresh words.")

    assert client.get("/api/v1/coach/insights", headers=headers).status_code == 200
    response = client.post("/api/v1/coach/insights/refresh", headers=headers)

    assert response.status_code == 429
    assert "refresh the overview again" in response.json()["detail"]


def test_insight_is_private_to_each_user(client, db_session, monkeypatch):
    questions = seed_questions(db_session)
    email = "coach-a@example.com"
    headers_a = login(client, email)
    add_attempt(
        db_session, user_id(db_session, email), questions["Flood Fill"], "NOT_SOLVED"
    )
    fake_ai(monkeypatch, "Summary.")
    headers_b = login(client, "coach-b@example.com")

    a = client.get("/api/v1/coach/insights", headers=headers_a).json()
    b = client.get("/api/v1/coach/insights", headers=headers_b).json()

    assert a["retry"]["title"] == "Flood Fill"
    assert b["retry"] is None
    assert b["source"] == "starter"


def test_insights_require_login(client):
    assert client.get("/api/v1/coach/insights").status_code == 401


# --------------------------------------------------------------------------
# AI sessions
# --------------------------------------------------------------------------


def test_ai_session_picks_fix_learn_and_stretch(client, db_session):
    questions = seed_questions(db_session)
    email = "coach-session@example.com"
    headers = login(client, email)
    uid = user_id(db_session, email)
    add_attempt(db_session, uid, questions["Two Sum"], "SOLVED", 300)
    add_attempt(db_session, uid, questions["Flood Fill"], "PARTIALLY_SOLVED", 56)

    response = client.post("/api/v1/coach/sessions", headers=headers)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["kind"] == "AI_COACH"
    picks = [
        (item["pick_slot"], item["question"]["title"], item["pick_reason"])
        for item in body["session_questions"]
    ]
    assert picks == [
        ("FIX", "Flood Fill", "Retry: partial after 56s last time"),
        ("LEARN", "Number of Islands", "Weak spot: Graphs (0 of 2 solved)"),
        (
            "STRETCH",
            "Product of Array Except Self",
            "Stretch: a Medium in Arrays, where you're strongest",
        ),
    ]
    assert all(item["hints_used"] == 0 for item in body["session_questions"])


def test_unfinished_ai_session_is_resumed_not_counted_twice(client, db_session):
    seed_questions(db_session)
    headers = login(client, "coach-resume@example.com")

    first = client.post("/api/v1/coach/sessions", headers=headers)
    second = client.post("/api/v1/coach/sessions", headers=headers)
    quota = client.get("/api/v1/coach/quota", headers=headers).json()

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert quota["used"] == 1
    assert quota["remaining"] == settings.COACH_DAILY_SESSION_LIMIT - 1
    assert quota["active_session_id"] == first.json()["id"]


def test_ai_sessions_are_limited_per_24_hours(client, db_session, monkeypatch):
    seed_questions(db_session)
    monkeypatch.setattr(settings, "COACH_DAILY_SESSION_LIMIT", 1)
    headers = login(client, "coach-limit@example.com")

    session = client.post("/api/v1/coach/sessions", headers=headers).json()
    db_session.get(MockSession, session["id"]).status = "COMPLETED"
    db_session.commit()

    response = client.post("/api/v1/coach/sessions", headers=headers)
    quota = client.get("/api/v1/coach/quota", headers=headers).json()

    assert response.status_code == 429
    assert "AI sessions for the last 24 hours" in response.json()["detail"]
    assert quota["remaining"] == 0
    assert quota["next_available_at"] is not None

    # A session older than 24 hours no longer counts.
    db_session.get(MockSession, session["id"]).created_at = datetime.now(
        UTC
    ) - timedelta(hours=25)
    db_session.commit()
    assert client.post("/api/v1/coach/sessions", headers=headers).status_code == 201


# --------------------------------------------------------------------------
# Hints
# --------------------------------------------------------------------------


def start(client, headers):
    body = client.post("/api/v1/coach/sessions", headers=headers).json()
    return body["id"], body["session_questions"][0]["id"]


def test_hints_unlock_one_level_at_a_time(client, db_session, monkeypatch):
    seed_questions(db_session)
    headers = login(client, "coach-hints@example.com")
    session_id, sq_id = start(client, headers)
    calls = fake_ai(monkeypatch, lambda n: f"Hint text {n}")
    url = f"/api/v1/coach/sessions/{session_id}/questions/{sq_id}/hints"

    levels = []
    for _ in range(3):
        response = client.post(
            url,
            headers=headers,
            json={"source_code": "def f(): pass", "language": "python"},
        )
        assert response.status_code == 201, response.text
        levels.append(response.json()["level"])
    fourth = client.post(url, headers=headers, json={})
    listed = client.get(url, headers=headers).json()
    detail = client.get(f"/api/v1/mocks/{session_id}", headers=headers).json()

    assert levels == [1, 2, 3]
    assert fourth.status_code == 409
    assert "all 3 hints" in fourth.json()["detail"]
    assert [hint["content"] for hint in listed["hints"]] == [
        "Hint text 1",
        "Hint text 2",
        "Hint text 3",
    ]
    assert listed["max_hints"] == 3
    assert detail["session_questions"][0]["hints_used"] == 3
    # Later hints see the earlier ones and the user's code.
    assert "Hint 1: Hint text 1" in calls[1]["messages"][1]["content"]
    assert "def f(): pass" in calls[0]["messages"][1]["content"]


def test_hint_is_not_used_up_when_ai_is_down(client, db_session):
    seed_questions(db_session)
    headers = login(client, "coach-hint-down@example.com")
    session_id, sq_id = start(client, headers)

    response = client.post(
        f"/api/v1/coach/sessions/{session_id}/questions/{sq_id}/hints",
        headers=headers,
        json={},
    )

    assert response.status_code == 503
    assert db_session.scalar(select(CoachHint)) is None


def test_hints_are_private_and_only_for_ai_sessions(client, db_session, monkeypatch):
    seed_questions(db_session)
    headers = login(client, "coach-owner@example.com")
    session_id, sq_id = start(client, headers)
    fake_ai(monkeypatch, "hint")
    other = login(client, "coach-other@example.com")

    stolen = client.post(
        f"/api/v1/coach/sessions/{session_id}/questions/{sq_id}/hints",
        headers=other,
        json={},
    )
    normal = client.post(
        "/api/v1/mocks/",
        headers=other,
        json={"collection": "ALL", "question_count": 1},
    ).json()
    normal_hint = client.post(
        f"/api/v1/coach/sessions/{normal['id']}/questions/"
        f"{normal['session_questions'][0]['id']}/hints",
        headers=other,
        json={},
    )

    assert stolen.status_code == 404
    assert normal["kind"] == "NORMAL"
    assert normal_hint.status_code == 409


# --------------------------------------------------------------------------
# Review and debrief
# --------------------------------------------------------------------------


def accept_all(*, language, source_code, cases):
    return TestSuiteResult(
        status=SubmissionStatus.ACCEPTED,
        passed=len(cases),
        total=len(cases),
        tests=[
            JudgedTest(
                status=SubmissionStatus.ACCEPTED,
                hidden=False,
                stdout="1\n",
                execution_time_ms=5,
                memory_kb=100,
            )
            for _ in cases
        ],
    )


def submit_code(client, headers, question_id, session_question_id=None):
    payload = {
        "question_id": question_id,
        "language": "python",
        "source_code": "print(1)",
    }
    if session_question_id:
        payload["session_question_id"] = session_question_id
    response = client.post("/api/v1/submissions/submit", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()["id"]


REVIEW = {
    "time_complexity": "O(n)",
    "space_complexity": "O(1)",
    "summary": "Correct and efficient.",
    "edge_cases": ["empty input", "  "],
    "better_approach": "null",
}


def test_review_of_ai_session_submission_is_stored(client, db_session, monkeypatch):
    seed_questions(db_session)
    headers = login(client, "coach-review@example.com")
    session = client.post("/api/v1/coach/sessions", headers=headers).json()
    item = session["session_questions"][0]
    monkeypatch.setattr(
        "dsa_mock_api.modules.submissions.service.execute_test_cases", accept_all
    )
    submission_id = submit_code(client, headers, item["question_id"], item["id"])
    calls = fake_ai(monkeypatch, json.dumps(REVIEW))
    url = f"/api/v1/coach/submissions/{submission_id}/review"

    assert client.get(url, headers=headers).status_code == 404
    first = client.post(url, headers=headers)
    again = client.post(url, headers=headers)
    fetched = client.get(url, headers=headers)

    assert first.status_code == 200, first.text
    review = first.json()["review"]
    assert review["time_complexity"] == "O(n)"
    assert review["edge_cases"] == ["empty input"]
    assert review["better_approach"] is None
    assert first.json()["reviews_used"] == 1
    assert again.json() == first.json()
    assert fetched.json() == first.json()
    assert len(calls) == 1
    assert calls[0]["model"] == settings.COACH_REVIEW_MODEL
    assert "print(1)" in calls[0]["messages"][1]["content"]

    other = login(client, "coach-review-other@example.com")
    assert client.post(url, headers=other).status_code == 404


def test_review_is_refused_outside_ai_sessions(client, db_session, monkeypatch):
    questions = seed_questions(db_session)
    headers = login(client, "coach-practice@example.com")
    monkeypatch.setattr(
        "dsa_mock_api.modules.submissions.service.execute_test_cases", accept_all
    )
    submission_id = submit_code(client, headers, questions["Two Sum"].id)

    response = client.post(
        f"/api/v1/coach/submissions/{submission_id}/review", headers=headers
    )

    assert response.status_code == 409


def complete_session(client, headers, session):
    for item in session["session_questions"]:
        response = client.post(
            f"/api/v1/mocks/{session['id']}/questions/{item['id']}/submit",
            headers=headers,
            json={"status": "SKIPPED"},
        )
        assert response.status_code == 201, response.text
    response = client.post(f"/api/v1/mocks/{session['id']}/complete", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_debrief_after_completion_is_written_once(client, db_session, monkeypatch):
    seed_questions(db_session)
    headers = login(client, "coach-debrief@example.com")
    session = client.post("/api/v1/coach/sessions", headers=headers).json()
    url = f"/api/v1/coach/sessions/{session['id']}/debrief"

    assert client.get(url, headers=headers).status_code == 409

    result = complete_session(client, headers, session)
    assert result["kind"] == "AI_COACH"
    assert result["questions"][0]["pick_slot"] is not None

    calls = fake_ai(
        monkeypatch,
        json.dumps(
            {"went_well": "You tried.", "revise": "Arrays.", "next_step": "Go."}
        ),
    )
    first = client.get(url, headers=headers).json()
    second = client.get(url, headers=headers).json()

    assert first["source"] == "ai"
    assert first["debrief"] == {
        "went_well": "You tried.",
        "revise": "Arrays.",
        "next_step": "Go.",
    }
    assert second == first
    assert len(calls) == 1
    assert [item["status"] for item in first["questions"]] == ["SKIPPED"] * 3


def test_debrief_falls_back_without_ai_and_is_retried_later(client, db_session):
    seed_questions(db_session)
    headers = login(client, "coach-debrief-down@example.com")
    session = client.post("/api/v1/coach/sessions", headers=headers).json()
    complete_session(client, headers, session)

    body = client.get(
        f"/api/v1/coach/sessions/{session['id']}/debrief", headers=headers
    ).json()

    assert body["source"] == "fallback"
    assert body["debrief"]["revise"].startswith("Revisit ")
    assert db_session.get(MockSession, session["id"]).debrief is None
