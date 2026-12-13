from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException, status

from dsa_mock_api.common.enums import ProgrammingLanguage, SubmissionStatus
from dsa_mock_api.core.config import settings

LANGUAGE_IDS = {
    ProgrammingLanguage.PYTHON: 71,      # Python 3.8.1
    ProgrammingLanguage.JAVASCRIPT: 63,  # Node.js 12.14.0
    ProgrammingLanguage.JAVA: 62,        # Java 13.0.1
    ProgrammingLanguage.CPP: 54,         # GCC 9.2.0
}


@dataclass
class JudgeResult:
    status: SubmissionStatus
    stdout: str | None
    stderr: str | None
    compile_output: str | None
    error_message: str | None
    execution_time_ms: int | None
    memory_kb: int | None


def _status_from_judge0(payload: dict[str, Any]) -> SubmissionStatus:
    status_id = (payload.get("status") or {}).get("id")
    if status_id == 3:
        return SubmissionStatus.ACCEPTED
    if status_id == 4:
        return SubmissionStatus.WRONG_ANSWER
    if status_id == 5:
        return SubmissionStatus.TIME_LIMIT_EXCEEDED
    if status_id == 6:
        return SubmissionStatus.COMPILATION_ERROR
    if status_id in {7, 8, 9, 10, 11, 12}:
        return SubmissionStatus.RUNTIME_ERROR
    return SubmissionStatus.INTERNAL_ERROR


def execute_source(
    *, language: ProgrammingLanguage, source_code: str, stdin: str
) -> JudgeResult:
    if not settings.JUDGE0_BASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Code execution is not configured. Set JUDGE0_BASE_URL.",
        )

    base_url = settings.JUDGE0_BASE_URL.rstrip("/")
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if settings.JUDGE0_AUTH_TOKEN:
        headers["X-Auth-Token"] = settings.JUDGE0_AUTH_TOKEN
    if settings.JUDGE0_AUTH_USER:
        headers["X-Auth-User"] = settings.JUDGE0_AUTH_USER

    payload = {
        "language_id": LANGUAGE_IDS[language],
        "source_code": source_code,
        "stdin": stdin,
        "cpu_time_limit": settings.JUDGE0_CPU_TIME_LIMIT_SECONDS,
        "memory_limit": settings.JUDGE0_MEMORY_LIMIT_KB,
    }

    try:
        with httpx.Client(timeout=settings.JUDGE0_REQUEST_TIMEOUT_SECONDS) as client:
            response = client.post(
                f"{base_url}/submissions",
                params={"base64_encoded": "false", "wait": "true"},
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Code execution service timed out. Please try again.",
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not get a valid response from the code execution service.",
        ) from exc

    if not isinstance(result, dict) or not isinstance(result.get("status"), dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Code execution service returned an invalid response.",
        )

    return JudgeResult(
        status=_status_from_judge0(result),
        stdout=result.get("stdout"),
        stderr=result.get("stderr"),
        compile_output=result.get("compile_output"),
        error_message=result.get("message"),
        execution_time_ms=(
            round(float(result["time"]) * 1000)
            if result.get("time") is not None
            else None
        ),
        memory_kb=result.get("memory"),
    )
