from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from dsa_mock_api.common.enums import (
    AttemptStatus,
    MockSessionStatus,
    SubmissionStatus,
)
from dsa_mock_api.database.models import (
    Attempt,
    MockSession,
    Question,
    QuestionTestCase,
    SessionQuestion,
    Submission,
)
from dsa_mock_api.modules.submissions.harness import (
    answer_order_is_free,
    canonical_expected_output,
    uses_harness,
    wrap_source,
)
from dsa_mock_api.modules.submissions.onlinecompiler import execute_test_cases
from dsa_mock_api.modules.submissions.schemas import (
    CodeExecutionRequest,
    CodeExecutionResponse,
    TestCaseResult,
)


def _get_question_and_cases(
    db: Session, question_id: int, *, include_hidden: bool
) -> tuple[Question, list[QuestionTestCase]]:
    question = db.get(Question, question_id)
    if question is None or not question.is_active:
        raise HTTPException(status_code=404, detail="Question not found")

    statement = select(QuestionTestCase).where(
        QuestionTestCase.question_id == question_id
    )
    if not include_hidden:
        statement = statement.where(QuestionTestCase.is_sample.is_(True))
    statement = statement.order_by(QuestionTestCase.position.asc())
    cases = list(db.scalars(statement).all())
    if not cases:
        message = (
            "No test cases are configured for this question"
            if include_hidden
            else "No sample test cases are configured for this question"
        )
        raise HTTPException(status_code=422, detail=message)
    return question, cases


def _validate_session_question(
    db: Session,
    *,
    user_id: int,
    question_id: int,
    session_question_id: int | None,
) -> SessionQuestion | None:
    if session_question_id is None:
        return None
    session_question = db.scalar(
        select(SessionQuestion)
        .join(SessionQuestion.session)
        .where(
            SessionQuestion.id == session_question_id,
            SessionQuestion.question_id == question_id,
            MockSession.user_id == user_id,
        )
    )
    if session_question is None:
        raise HTTPException(status_code=404, detail="Mock question not found")
    if session_question.session.status != MockSessionStatus.IN_PROGRESS:
        raise HTTPException(status_code=409, detail="Mock session is not in progress")
    return session_question


def _run_cases(
    db: Session,
    *,
    data: CodeExecutionRequest,
    include_hidden: bool,
) -> CodeExecutionResponse:
    question, cases = _get_question_and_cases(
        db, data.question_id, include_hidden=include_hidden
    )
    source_code = data.source_code
    judge_cases: list = cases
    if uses_harness(data.language, source_code, question.code_signature):
        # LeetCode-style `class Solution`: add the driver that reads the input
        # and prints the method's result.
        signature = dict(question.code_signature)
        if answer_order_is_free(question.description):
            # "Return the answer in any order": the driver prints the answer
            # sorted, and the expected outputs are sorted the same way.
            signature["unordered"] = True
            judge_cases = [
                SimpleNamespace(
                    input_data=case.input_data,
                    expected_output=canonical_expected_output(case.expected_output),
                    is_hidden=case.is_hidden,
                )
                for case in cases
            ]
        source_code = wrap_source(data.language, source_code, signature)
    judged = execute_test_cases(
        language=data.language,
        source_code=source_code,
        cases=judge_cases,
    )

    results: list[TestCaseResult] = []
    total_time = 0
    max_memory: int | None = None
    last_stdout = None
    last_stderr = None
    for case, result in zip(cases, judged.tests, strict=True):
        if result.execution_time_ms is not None:
            total_time += result.execution_time_ms
        if result.memory_kb is not None:
            max_memory = max(max_memory or 0, result.memory_kb)
        if not case.is_hidden:
            last_stdout = result.stdout
            last_stderr = result.stderr

        results.append(
            TestCaseResult(
                position=case.position,
                status=result.status,
                passed=result.status == SubmissionStatus.ACCEPTED,
                actual_output=None if case.is_hidden else result.stdout,
                error_message=None if case.is_hidden else result.stderr,
                execution_time_ms=None if case.is_hidden else result.execution_time_ms,
                memory_kb=None if case.is_hidden else result.memory_kb,
            )
        )

    return CodeExecutionResponse(
        status=judged.status,
        passed_test_cases=judged.passed,
        total_test_cases=judged.total,
        execution_time_ms=total_time or None,
        memory_kb=max_memory,
        stdout=last_stdout if not include_hidden else None,
        stderr=last_stderr if not include_hidden else None,
        compile_output=judged.compile_error if not include_hidden else None,
        error_message=judged.summary,
        test_results=results,
    )


def run_samples(
    db: Session, *, user_id: int, data: CodeExecutionRequest
) -> CodeExecutionResponse:
    _validate_session_question(
        db,
        user_id=user_id,
        question_id=data.question_id,
        session_question_id=data.session_question_id,
    )
    return _run_cases(db, data=data, include_hidden=False)


def submit_solution(
    db: Session, *, user_id: int, data: CodeExecutionRequest
) -> Submission:
    _validate_session_question(
        db,
        user_id=user_id,
        question_id=data.question_id,
        session_question_id=data.session_question_id,
    )
    result = _run_cases(db, data=data, include_hidden=True)

    submission = Submission(
        user_id=user_id,
        question_id=data.question_id,
        session_question_id=data.session_question_id,
        language=data.language,
        source_code=data.source_code,
        status=result.status,
        execution_time_ms=result.execution_time_ms,
        memory_kb=result.memory_kb,
        passed_test_cases=result.passed_test_cases,
        total_test_cases=result.total_test_cases,
        test_results=[item.model_dump() for item in result.test_results],
        stdout=result.stdout,
        stderr=result.stderr,
        compile_output=result.compile_output,
        error_message=result.error_message,
        judged_at=datetime.now(timezone.utc),
    )
    try:
        db.add(submission)
        # Keep the existing progress system compatible: attempts are the source
        # of attempted/solved metrics. For a mock question, its unique attempt is
        # updated; for practice, each Submit creates a separate attempt.
        attempt_status = (
            AttemptStatus.SOLVED
            if result.status == SubmissionStatus.ACCEPTED
            else AttemptStatus.NOT_SOLVED
        )
        if data.session_question_id is not None:
            attempt = db.scalar(
                select(Attempt).where(
                    Attempt.session_question_id == data.session_question_id
                )
            )
            if attempt is None:
                attempt = Attempt(
                    user_id=user_id,
                    question_id=data.question_id,
                    session_question_id=data.session_question_id,
                    status=attempt_status,
                )
                db.add(attempt)
            elif attempt.status != AttemptStatus.SOLVED:
                attempt.status = attempt_status
        else:
            db.add(
                Attempt(
                    user_id=user_id,
                    question_id=data.question_id,
                    status=attempt_status,
                )
            )
        db.commit()
        db.refresh(submission)
        return submission
    except Exception:
        db.rollback()
        raise


def list_submissions(
    db: Session, *, user_id: int, question_id: int | None, offset: int, limit: int
) -> list[Submission]:
    statement = select(Submission).where(Submission.user_id == user_id)
    if question_id is not None:
        statement = statement.where(Submission.question_id == question_id)
    return list(
        db.scalars(
            statement.order_by(Submission.submitted_at.desc(), Submission.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


def get_submission(db: Session, *, user_id: int, submission_id: int) -> Submission:
    submission = db.scalar(
        select(Submission).where(
            Submission.id == submission_id,
            Submission.user_id == user_id,
        )
    )
    if submission is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    return submission
