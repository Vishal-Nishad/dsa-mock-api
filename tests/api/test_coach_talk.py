import json

from sqlalchemy import func, select

from dsa_mock_api.core.config import settings
from dsa_mock_api.database.models import AlgoExplanation, CoachQuiz, CoachUsageEvent
from dsa_mock_api.modules.coach import llm

PASSWORD = "StrongPassword123"


def login(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "first_name": "Talk",
            "last_name": "Tester",
        },
    )
    assert response.status_code == 201, response.text
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def fake_ai(monkeypatch, reply):
    calls = []

    def chat(messages, **kwargs):
        calls.append({"messages": messages, **kwargs})
        return reply(len(calls)) if callable(reply) else reply

    monkeypatch.setattr(llm, "chat", chat)
    return calls


# --------------------------------------------------------------------------
# Chat
# --------------------------------------------------------------------------


def test_chat_answers_the_conversation(client, monkeypatch):
    headers = login(client, "chat@example.com")
    calls = fake_ai(monkeypatch, "Use a **hash map**.")

    response = client.post(
        "/api/v1/coach/chat",
        headers=headers,
        json={
            "messages": [
                {"role": "assistant", "content": "Hi! Ask me anything."},
                {"role": "user", "content": "How do I solve Two Sum?"},
                {"role": "assistant", "content": "Think about lookups."},
                {"role": "user", "content": "Which data structure?"},
            ]
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["reply"] == "Use a **hash map**."
    assert body["chat_remaining"] == settings.COACH_CHAT_DAILY_LIMIT - 1
    sent = calls[0]["messages"]
    assert sent[0]["role"] == "system"
    # The greeting before the first user message is dropped.
    assert [m["role"] for m in sent[1:]] == ["user", "assistant", "user"]
    assert calls[0]["model"] == settings.COACH_CHAT_MODEL


def test_chat_needs_a_user_message_last(client, monkeypatch):
    headers = login(client, "chat-order@example.com")
    fake_ai(monkeypatch, "x")

    response = client.post(
        "/api/v1/coach/chat",
        headers=headers,
        json={"messages": [{"role": "assistant", "content": "Hello"}]},
    )

    assert response.status_code == 422


def test_chat_is_limited_per_day_and_failures_are_free(client, db_session, monkeypatch):
    headers = login(client, "chat-limit@example.com")
    monkeypatch.setattr(settings, "COACH_CHAT_DAILY_LIMIT", 1)
    payload = {"messages": [{"role": "user", "content": "Explain BFS"}]}

    # AI down: 503 and nothing counted.
    down = client.post("/api/v1/coach/chat", headers=headers, json=payload)
    assert down.status_code == 503
    assert db_session.scalar(select(func.count(CoachUsageEvent.id))) == 0

    fake_ai(monkeypatch, "BFS explores level by level.")
    assert (
        client.post("/api/v1/coach/chat", headers=headers, json=payload).status_code
        == 200
    )
    limited = client.post("/api/v1/coach/chat", headers=headers, json=payload)

    assert limited.status_code == 429
    assert "AI chat messages" in limited.json()["detail"]


def test_algo_talk_follow_up_mentions_the_topic(client, monkeypatch):
    headers = login(client, "chat-topic@example.com")
    calls = fake_ai(monkeypatch, "Because of the heap.")

    client.post(
        "/api/v1/coach/chat",
        headers=headers,
        json={
            "messages": [{"role": "user", "content": "Why log V?"}],
            "topic_key": "dijkstra-s-algorithm",
        },
    )

    assert "Dijkstra's Algorithm" in calls[0]["messages"][0]["content"]


# --------------------------------------------------------------------------
# Algo Talk
# --------------------------------------------------------------------------


def test_algo_catalog_has_dsa_ml_and_dl(client):
    headers = login(client, "algo-catalog@example.com")

    groups = client.get("/api/v1/coach/algo-talk/topics", headers=headers).json()

    tracks = {group["track"] for group in groups}
    assert tracks == {"DSA", "Machine Learning", "Deep Learning"}
    sorting = next(group for group in groups if group["group"] == "Sorting")
    assert {"key": "merge-sort", "name": "Merge Sort"} in sorting["topics"]


def test_algo_explanation_is_generated_once_and_shared(client, db_session, monkeypatch):
    headers_a = login(client, "algo-a@example.com")
    headers_b = login(client, "algo-b@example.com")
    calls = fake_ai(monkeypatch, "## Merge Sort\n**In one line:** divide and merge.")

    first = client.get("/api/v1/coach/algo-talk/topics/merge-sort", headers=headers_a)
    second = client.get("/api/v1/coach/algo-talk/topics/merge-sort", headers=headers_b)

    assert first.status_code == 200, first.text
    assert first.json()["content"].startswith("## Merge Sort")
    assert first.json()["group"] == "Sorting"
    assert second.json() == first.json()
    assert len(calls) == 1
    assert calls[0]["model"] == settings.COACH_QUIZ_MODEL
    assert "Complexity" in calls[0]["messages"][1]["content"]
    assert db_session.scalar(select(func.count(AlgoExplanation.id))) == 1


def test_unknown_algo_topic_is_404(client, monkeypatch):
    headers = login(client, "algo-unknown@example.com")
    calls = fake_ai(monkeypatch, "x")

    response = client.get("/api/v1/coach/algo-talk/topics/not-a-topic", headers=headers)

    assert response.status_code == 404
    assert calls == []


# --------------------------------------------------------------------------
# AI Mock Quiz
# --------------------------------------------------------------------------


def quiz_replies(count=5, wrong=()):
    """Generator reply, then the checker's reply (agreeing except for `wrong`)."""
    checks = json.dumps(
        {
            "answers": [
                {"index": n, "answer": 1 if n in wrong else 0} for n in range(count + 3)
            ]
        }
    )
    return lambda call: quiz_json(count + 3) if call % 2 == 1 else checks


def quiz_json(count=5):
    return json.dumps(
        {
            "questions": [
                {
                    "question": f"Question {n}?",
                    "code": "null",
                    "options": [
                        f"right {n}",
                        f"wrong a{n}",
                        f"wrong b{n}",
                        f"wrong c{n}",
                    ],
                    "answer_index": 0,
                    "explanation": f"Because {n}.",
                }
                for n in range(count)
            ]
        }
    )


def test_quiz_hides_answers_until_each_question_is_answered(client, monkeypatch):
    headers = login(client, "quiz@example.com")
    calls = fake_ai(monkeypatch, quiz_replies())

    created = client.post(
        "/api/v1/coach/quizzes",
        headers=headers,
        json={"topic": "graphs", "difficulty": "HARD", "count": 5},
    )

    assert created.status_code == 201, created.text
    quiz = created.json()
    assert quiz["topic_label"] == "Graphs"
    assert quiz["total"] == 5
    assert calls[0]["model"] == settings.COACH_QUIZ_MODEL
    assert "hard" in calls[0]["messages"][1]["content"]
    for question in quiz["questions"]:
        assert question["answer_index"] is None
        assert question["explanation"] is None
        assert question["code"] is None
        assert sorted(question["options"])[0].startswith("right")

    score = 0
    for question in quiz["questions"]:
        right = next(
            i
            for i, option in enumerate(question["options"])
            if option.startswith("right")
        )
        choice = right if question["index"] % 2 == 0 else (right + 1) % 4
        score += choice == right
        response = client.post(
            f"/api/v1/coach/quizzes/{quiz['id']}/answers",
            headers=headers,
            json={"index": question["index"], "choice": choice},
        )
        assert response.status_code == 200, response.text
        answered = response.json()["questions"][question["index"]]
        assert answered["answer_index"] == right
        assert answered["correct"] is (choice == right)
        assert answered["explanation"] == f"Because {question['index']}."

    final = client.get(f"/api/v1/coach/quizzes/{quiz['id']}", headers=headers).json()
    assert final["completed"] is True
    assert final["score"] == score == 3
    again = client.post(
        f"/api/v1/coach/quizzes/{quiz['id']}/answers",
        headers=headers,
        json={"index": 0, "choice": 1},
    )
    assert again.status_code == 409

    listed = client.get("/api/v1/coach/quizzes", headers=headers).json()
    assert [(item["id"], item["score"], item["completed"]) for item in listed] == [
        (quiz["id"], 3, True)
    ]


def test_quiz_options_are_shuffled(client, monkeypatch):
    headers = login(client, "quiz-shuffle@example.com")
    fake_ai(monkeypatch, quiz_replies(10))

    quiz = client.post(
        "/api/v1/coach/quizzes",
        headers=headers,
        json={"topic": "mixed", "count": 10},
    ).json()

    positions = {
        next(i for i, option in enumerate(q["options"]) if option.startswith("right"))
        for q in quiz["questions"]
    }
    assert len(positions) > 1


def test_quiz_is_private(client, monkeypatch):
    headers = login(client, "quiz-owner@example.com")
    fake_ai(monkeypatch, quiz_replies())
    quiz = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "trees"}
    ).json()
    other = login(client, "quiz-other@example.com")

    assert (
        client.get(f"/api/v1/coach/quizzes/{quiz['id']}", headers=other).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/coach/quizzes/{quiz['id']}/answers",
            headers=other,
            json={"index": 0, "choice": 0},
        ).status_code
        == 404
    )


def test_invalid_ai_quiz_is_rejected_and_not_saved(client, db_session, monkeypatch):
    headers = login(client, "quiz-bad@example.com")
    bad = json.dumps(
        {
            "questions": [
                {"question": "Q?", "options": ["a", "a", "b", "c"], "answer_index": 7}
            ]
        }
    )
    fake_ai(monkeypatch, bad)

    response = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "graphs"}
    )

    assert response.status_code == 503
    assert db_session.scalar(select(func.count(CoachQuiz.id))) == 0


def test_quiz_rejects_unknown_topic_and_is_limited(client, monkeypatch):
    headers = login(client, "quiz-limit@example.com")
    fake_ai(monkeypatch, quiz_replies())
    monkeypatch.setattr(settings, "COACH_QUIZ_DAILY_LIMIT", 1)

    unknown = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "astrology"}
    )
    first = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "heaps"}
    )
    second = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "heaps"}
    )
    quota = client.get("/api/v1/coach/quota", headers=headers).json()

    assert unknown.status_code == 422
    assert first.status_code == 201
    assert second.status_code == 429
    assert quota["quiz_remaining"] == 0
    assert quota["chat_remaining"] == settings.COACH_CHAT_DAILY_LIMIT


def test_quiz_drops_questions_the_checker_disagrees_with(client, monkeypatch):
    headers = login(client, "quiz-checked@example.com")
    calls = fake_ai(monkeypatch, quiz_replies(5, wrong={0, 2}))

    quiz = client.post(
        "/api/v1/coach/quizzes", headers=headers, json={"topic": "graphs"}
    ).json()

    # 8 written, 2 rejected by the checker, first 5 of the rest kept.
    assert [q["question"] for q in quiz["questions"]] == [
        "Question 1?",
        "Question 3?",
        "Question 4?",
        "Question 5?",
        "Question 6?",
    ]
    # The checker never sees the answer key.
    assert "answer_index" not in calls[1]["messages"][1]["content"]
    assert "right 1" in calls[1]["messages"][1]["content"]
