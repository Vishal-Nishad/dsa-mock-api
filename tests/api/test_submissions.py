from sqlalchemy import select

from dsa_mock_api.common.enums import SubmissionStatus
from dsa_mock_api.database.models import Attempt, Question, QuestionTestCase, Submission, Topic
from dsa_mock_api.modules.submissions.onlinecompiler import JudgedTest, TestSuiteResult

PASSWORD = "StrongPassword123"


def register_login(client):
    email = "submission-user@example.com"
    response = client.post("/api/v1/auth/register", json={
        "email": email, "password": PASSWORD,
        "first_name": "Submission", "last_name": "Tester",
    })
    assert response.status_code == 201
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    return response.json()["access_token"]


def make_question(db_session):
    topic = Topic(name="Strings", description="String problems", is_active=True)
    db_session.add(topic)
    db_session.flush()
    question = Question(
        title="Reverse String", description="Reverse the input string.",
        difficulty="EASY", topic_id=topic.id, is_active=True,
    )
    db_session.add(question)
    db_session.flush()
    db_session.add_all([
        QuestionTestCase(
            question_id=question.id, position=1, input_data="abc",
            expected_output="cba", is_sample=True, is_hidden=False,
        ),
        QuestionTestCase(
            question_id=question.id, position=2, input_data="hello",
            expected_output="olleh", is_sample=False, is_hidden=True,
        ),
    ])
    db_session.commit()
    return question


def fake_judger(cases, *, wrong=False):
    tests = []
    for case in cases:
        tests.append(JudgedTest(
            status=SubmissionStatus.WRONG_ANSWER if wrong else SubmissionStatus.ACCEPTED,
            hidden=case.is_hidden,
            stdout=None if case.is_hidden else ("wrong\\n" if wrong else ("cba\\n" if case.input_data == "abc" else "olleh\\n")),
            execution_time_ms=10,
            memory_kb=1000,
        ))
    return TestSuiteResult(
        status=SubmissionStatus.WRONG_ANSWER if wrong else SubmissionStatus.ACCEPTED,
        passed=0 if wrong else len(cases),
        total=len(cases),
        tests=tests,
    )


def test_run_executes_only_public_samples(client, db_session, monkeypatch):
    question = make_question(db_session)
    token = register_login(client)
    calls = []

    def fake_execute_test_cases(*, language, source_code, cases):
        calls.extend(case.input_data for case in cases)
        return fake_judger(cases)

    monkeypatch.setattr("dsa_mock_api.modules.submissions.service.execute_test_cases", fake_execute_test_cases)
    response = client.post("/api/v1/submissions/run", headers={"Authorization": f"Bearer {token}"}, json={
        "question_id": question.id, "language": "python", "source_code": "print('cba')",
    })
    assert response.status_code == 200
    assert response.json()["status"] == "ACCEPTED"
    assert calls == ["abc"]
    assert db_session.scalar(select(Submission)) is None
    assert db_session.scalar(select(Attempt)) is None


def test_submit_executes_hidden_cases_and_persists_accepted_attempt(client, db_session, monkeypatch):
    question = make_question(db_session)
    token = register_login(client)
    calls = []

    def fake_execute_test_cases(*, language, source_code, cases):
        calls.extend(case.input_data for case in cases)
        return fake_judger(cases)

    monkeypatch.setattr("dsa_mock_api.modules.submissions.service.execute_test_cases", fake_execute_test_cases)
    response = client.post("/api/v1/submissions/submit", headers={"Authorization": f"Bearer {token}"}, json={
        "question_id": question.id, "language": "python", "source_code": "print('reverse')",
    })
    assert response.status_code == 201
    assert response.json()["status"] == "ACCEPTED"
    assert response.json()["passed_test_cases"] == 2
    assert calls == ["abc", "hello"]
    assert response.json()["test_results"][1]["actual_output"] is None
    assert db_session.scalar(select(Submission)) is not None
    assert db_session.scalar(select(Attempt)).status.value == "SOLVED"


def test_submit_wrong_answer_does_not_mark_solved(client, db_session, monkeypatch):
    question = make_question(db_session)
    token = register_login(client)

    def fake_execute_test_cases(*, language, source_code, cases):
        return fake_judger(cases, wrong=True)

    monkeypatch.setattr("dsa_mock_api.modules.submissions.service.execute_test_cases", fake_execute_test_cases)
    response = client.post("/api/v1/submissions/submit", headers={"Authorization": f"Bearer {token}"}, json={
        "question_id": question.id, "language": "python", "source_code": "print('wrong')",
    })
    assert response.status_code == 201
    assert response.json()["status"] == "WRONG_ANSWER"
    assert db_session.scalar(select(Attempt)).status.value == "NOT_SOLVED"


def test_run_wraps_leetcode_style_code_in_driver(client, db_session, monkeypatch):
    question = make_question(db_session)
    question.code_signature = {
        "method": "reverse",
        "params": [{"name": "s", "type": "str"}],
        "returns": "str",
    }
    db_session.commit()
    token = register_login(client)
    sources = []

    def fake_execute_test_cases(*, language, source_code, cases):
        sources.append(source_code)
        return fake_judger(cases)

    monkeypatch.setattr("dsa_mock_api.modules.submissions.service.execute_test_cases", fake_execute_test_cases)
    headers = {"Authorization": f"Bearer {token}"}
    solution = "class Solution:\n    def reverse(self, s: str) -> str:\n        return s[::-1]\n"
    client.post("/api/v1/submissions/run", headers=headers, json={
        "question_id": question.id, "language": "python", "source_code": solution,
    })
    client.post("/api/v1/submissions/run", headers=headers, json={
        "question_id": question.id, "language": "python", "source_code": "print(input()[::-1])",
    })

    assert "driver (added by the judge)" in sources[0] and solution in sources[0]
    assert sources[1] == "print(input()[::-1])"
