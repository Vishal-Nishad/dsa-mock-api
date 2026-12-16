from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from dsa_mock_api.common.enums import Difficulty
from dsa_mock_api.modules.test_cases.schemas import PublicTestCaseResponse

SUPPORTED_STARTER_CODE_LANGUAGES = {"python", "javascript", "java", "cpp"}


def validate_starter_code(value: dict[str, str] | None) -> dict[str, str] | None:
    if value is None:
        return None

    unsupported = set(value) - SUPPORTED_STARTER_CODE_LANGUAGES
    if unsupported:
        raise ValueError(
            "Unsupported starter-code language(s): " + ", ".join(sorted(unsupported))
        )

    for language, code in value.items():
        if not isinstance(code, str):
            raise ValueError(f"Starter code for {language} must be a string")
        if len(code) > 50000:
            raise ValueError(f"Starter code for {language} exceeds 50000 characters")

    return value


class QuestionImportRequest(BaseModel):
    problem_url: str = Field(min_length=1, max_length=500)
    topic_id: int = Field(gt=0)
    leetcode_id: int | None = Field(default=None, gt=0)
    difficulty: Difficulty
    is_blind_75: bool = False
    is_top_150: bool = False
    is_neetcode_150: bool = False

    @field_validator("problem_url")
    @classmethod
    def normalize_problem_url(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("problem_url cannot be empty")
        return value


class QuestionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=20000)
    constraints: str | None = Field(default=None, max_length=10000)
    starter_code: dict[str, str] | None = None
    leetcode_id: int | None = Field(default=None, gt=0)
    difficulty: Difficulty
    topic_id: int = Field(gt=0)
    problem_url: str | None = Field(default=None, max_length=500)
    is_blind_75: bool = False
    is_top_150: bool = False
    is_neetcode_150: bool = False

    @field_validator("title", "description")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("starter_code")
    @classmethod
    def validate_starter_code_languages(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        return validate_starter_code(value)

    @field_validator("constraints")
    @classmethod
    def normalize_constraints(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("problem_url")
    @classmethod
    def normalize_problem_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class QuestionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1, max_length=20000)
    constraints: str | None = Field(default=None, max_length=10000)
    starter_code: dict[str, str] | None = None
    leetcode_id: int | None = Field(default=None, gt=0)
    difficulty: Difficulty | None = None
    topic_id: int | None = Field(default=None, gt=0)
    problem_url: str | None = Field(default=None, max_length=500)
    is_blind_75: bool | None = None
    is_top_150: bool | None = None
    is_neetcode_150: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        required_fields = (
            "title",
            "description",
            "difficulty",
            "topic_id",
            "is_blind_75",
            "is_top_150",
            "is_neetcode_150",
            "is_active",
        )
        for field in required_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

    @field_validator("title", "description")
    @classmethod
    def normalize_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("starter_code")
    @classmethod
    def validate_starter_code_languages(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        return validate_starter_code(value)

    @field_validator("constraints")
    @classmethod
    def normalize_constraints(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("problem_url")
    @classmethod
    def normalize_problem_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class TopicSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class QuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    constraints: str | None
    starter_code: dict[str, str] | None
    leetcode_id: int | None
    difficulty: Difficulty
    topic_id: int
    topic: TopicSummary
    problem_url: str | None
    is_blind_75: bool
    is_top_150: bool
    is_neetcode_150: bool = False
    is_active: bool
    created_at: datetime
    updated_at: datetime
    details_imported_at: datetime | None = None
    sample_test_cases: list[PublicTestCaseResponse] = Field(default_factory=list)
