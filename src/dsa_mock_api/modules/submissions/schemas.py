from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from dsa_mock_api.common.enums import ProgrammingLanguage, SubmissionStatus


class CodeExecutionRequest(BaseModel):
    question_id: int = Field(gt=0)
    language: ProgrammingLanguage
    source_code: str = Field(min_length=1, max_length=50000)
    session_question_id: int | None = Field(default=None, gt=0)


class TestCaseResult(BaseModel):
    position: int
    status: SubmissionStatus
    passed: bool
    actual_output: str | None = None
    error_message: str | None = None
    execution_time_ms: int | None = None
    memory_kb: int | None = None


class CodeExecutionResponse(BaseModel):
    status: SubmissionStatus
    passed_test_cases: int
    total_test_cases: int
    execution_time_ms: int | None = None
    memory_kb: int | None = None
    stdout: str | None = None
    stderr: str | None = None
    compile_output: str | None = None
    error_message: str | None = None
    test_results: list[TestCaseResult]


class SubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    session_question_id: int | None
    language: ProgrammingLanguage
    source_code: str
    status: SubmissionStatus
    execution_time_ms: int | None
    memory_kb: int | None
    passed_test_cases: int | None
    total_test_cases: int | None
    test_results: list[TestCaseResult] = Field(default_factory=list)
    stdout: str | None
    stderr: str | None
    compile_output: str | None
    error_message: str | None
    submitted_at: datetime
    judged_at: datetime | None
