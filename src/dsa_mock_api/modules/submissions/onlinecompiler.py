from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException, status

from dsa_mock_api.common.enums import ProgrammingLanguage, SubmissionStatus
from dsa_mock_api.core.config import settings

ONLINECOMPILER_URL = "https://api.onlinecompiler.io/api/run-tests/"

COMPILER_IDS = {
    ProgrammingLanguage.PYTHON: "python-3.14",
    ProgrammingLanguage.JAVASCRIPT: "nodejs-24",
    ProgrammingLanguage.JAVA: "openjdk-25",
    ProgrammingLanguage.CPP: "g++-15",
}

VERDICT_MAP = {
    "accepted": SubmissionStatus.ACCEPTED,
    "wrong_answer": SubmissionStatus.WRONG_ANSWER,
    "time_limit_exceeded": SubmissionStatus.TIME_LIMIT_EXCEEDED,
    "memory_limit_exceeded": SubmissionStatus.MEMORY_LIMIT_EXCEEDED,
    "compilation_error": SubmissionStatus.COMPILATION_ERROR,
    "runtime_error": SubmissionStatus.RUNTIME_ERROR,
    "output_limit_exceeded": SubmissionStatus.RUNTIME_ERROR,
    "internal_error": SubmissionStatus.INTERNAL_ERROR,
    "skipped": SubmissionStatus.INTERNAL_ERROR,
}


@dataclass
class JudgedTest:
    status: SubmissionStatus
    hidden: bool
    stdout: str | None = None
    stderr: str | None = None
    execution_time_ms: int | None = None
    memory_kb: int | None = None


@dataclass
class TestSuiteResult:
    __test__ = False  # Prevent pytest from treating this result dataclass as a test class.
    status: SubmissionStatus
    passed: int
    total: int
    tests: list[JudgedTest]
    compile_error: str | None = None
    summary: str | None = None


def _to_int(value: Any, *, multiplier: float = 1.0) -> int | None:
    if value is None:
        return None
    try:
        return round(float(value) * multiplier)
    except (TypeError, ValueError):
        return None


def _map_verdict(value: str | None) -> SubmissionStatus:
    mapped = VERDICT_MAP.get(value or "")
    if mapped is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OnlineCompiler returned an unknown verdict.",
        )
    return mapped


def execute_test_cases(
    *,
    language: ProgrammingLanguage,
    source_code: str,
    cases: list[Any],
) -> TestSuiteResult:
    if not settings.ONLINECOMPILER_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Code execution is not configured. Set ONLINECOMPILER_API_KEY in the backend environment.",
        )
    if not cases:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No test cases are configured for this question.",
        )
    if len(cases) > settings.ONLINECOMPILER_MAX_TESTS_PER_REQUEST:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"This question has {len(cases)} test cases, exceeding the configured per-request limit of {settings.ONLINECOMPILER_MAX_TESTS_PER_REQUEST}.",
        )

    payload = {
        "compiler": COMPILER_IDS[language],
        "code": source_code,
        "tests": [
            {
                "input": case.input_data,
                "expected_output": case.expected_output,
                "hidden": bool(case.is_hidden),
            }
            for case in cases
        ],
        "checker": "trim",
        "time_limit": settings.ONLINECOMPILER_TIME_LIMIT_SECONDS,
        "stop_on_failure": False,
    }
    headers = {
        "Authorization": settings.ONLINECOMPILER_API_KEY,
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=settings.ONLINECOMPILER_REQUEST_TIMEOUT_SECONDS) as client:
            response = client.post(ONLINECOMPILER_URL, headers=headers, json=payload)
            if response.status_code == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="OnlineCompiler rate limit reached. Please wait and try again.",
                    headers={"Retry-After": response.headers.get("Retry-After", "10")},
                )
            response.raise_for_status()
            data = response.json()
    except HTTPException:
        raise
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Code execution service timed out. Please try again.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OnlineCompiler rejected the execution request (HTTP {exc.response.status_code}).",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not get a valid response from OnlineCompiler.",
        ) from exc

    if not isinstance(data, dict) or not isinstance(data.get("tests"), list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OnlineCompiler returned an invalid test result.",
        )

    verdict = data.get("verdict")
    if verdict == "incomplete":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OnlineCompiler could not start every test. Please retry your submission.",
        )
    overall = _map_verdict(verdict)
    judged_tests: list[JudgedTest] = []
    for index, item in enumerate(data["tests"]):
        if index >= len(cases) or not isinstance(item, dict):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="OnlineCompiler returned a mismatched test result list.",
            )
        hidden = bool(cases[index].is_hidden)
        judged_tests.append(
            JudgedTest(
                status=_map_verdict(item.get("verdict")),
                hidden=hidden,
                stdout=None if hidden else item.get("output"),
                stderr=None if hidden else item.get("error"),
                execution_time_ms=None if hidden else _to_int(item.get("time"), multiplier=1000),
                memory_kb=None if hidden else _to_int(item.get("memory")),
            )
        )

    if len(judged_tests) != len(cases):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OnlineCompiler did not return a result for every test case.",
        )

    return TestSuiteResult(
        status=overall,
        passed=int(data.get("passed", 0)),
        total=int(data.get("total", len(cases))),
        tests=judged_tests,
        compile_error=data.get("compile_error"),
        summary=data.get("summary"),
    )
