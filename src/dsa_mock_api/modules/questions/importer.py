import json
import re
from urllib.parse import urlsplit, urlunsplit

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from dsa_mock_api.core.config import settings
from dsa_mock_api.database.models import Question, QuestionTestCase
from dsa_mock_api.common.enums import Difficulty


class ImportedExample(BaseModel):
    input: str = Field(min_length=1, max_length=20000)
    output: str = Field(min_length=1, max_length=20000)
    explanation: str | None = Field(default=None, max_length=5000)


class ImportedQuestion(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=20000)
    constraints: list[str] = Field(default_factory=list, max_length=100)
    difficulty: str | None = None
    examples: list[ImportedExample] = Field(default_factory=list, max_length=32)


def normalize_problem_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise HTTPException(status_code=422, detail="A valid HTTP(S) problem URL is required")
    path = re.sub(r"/description/?$", "/", parts.path)
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.I)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini returned an invalid structured response. Retry the import.",
        ) from exc
    if not isinstance(value, dict):
        raise HTTPException(status_code=502, detail="Gemini returned an invalid question payload")
    return value


def retrieve_question_details(url: str) -> ImportedQuestion:
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini is not configured. Set GEMINI_API_KEY in the backend .env file.",
        )

    try:
        from google import genai

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.interactions.create(
            model=settings.GEMINI_MODEL,
            input=(
                "Use URL Context to read this programming problem page: " + url + "\n"
                "Return ONLY a JSON object with keys: title, description, constraints, "
                "difficulty, examples. constraints must be an array of exact strings. "
                "examples must be an array of objects with input, output, explanation. "
                "Extract only examples visibly published on the problem page. Do not "
                "invent, infer, solve, or generate examples. If none are available, use []. "
                "Copy mathematical constraints exactly. Preserve powers and subscripts "
                "using explicit notation such as 10^4 and 10^9; never flatten superscripts "
                "into 104 or 109. Preserve code formatting and line breaks in input/output. "
                "If a field is unavailable, use an empty string (or [] for arrays); "
                "difficulty must be EASY, MEDIUM, HARD, or null."
            ),
            tools=[{"type": "url_context"}],
            store=False,
        )
        payload = _extract_json(response.output_text or "")
        if not payload.get("title") or not payload.get("description"):
            raise HTTPException(
                status_code=502,
                detail="The source page did not provide a usable title and description.",
            )
        return ImportedQuestion.model_validate(payload)
    except HTTPException:
        raise
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="Gemini returned question data that failed validation.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Gemini could not retrieve this page. Check the URL and try again.",
        ) from exc


def import_question_details(db: Session, question: Question) -> Question:
    if not question.problem_url:
        raise HTTPException(status_code=422, detail="Question has no problem_url configured")

    imported = retrieve_question_details(normalize_problem_url(question.problem_url))
    question.title = imported.title.strip()
    question.description = imported.description.strip()
    question.constraints = "\n".join(item.strip() for item in imported.constraints if item.strip()) or None

    if imported.difficulty:
        difficulty = imported.difficulty.upper()
        if difficulty in {"EASY", "MEDIUM", "HARD"}:
            from dsa_mock_api.common.enums import Difficulty
            question.difficulty = Difficulty(difficulty)

    # Replace only imported public samples; any separately managed test cases remain untouched.
    if imported.examples:
        db.execute(
            delete(QuestionTestCase).where(
                QuestionTestCase.question_id == question.id,
                QuestionTestCase.is_sample.is_(True),
            )
        )
        next_position = (
            db.scalar(
                select(func.coalesce(func.max(QuestionTestCase.position), 0)).where(
                    QuestionTestCase.question_id == question.id
                )
            )
            or 0
        ) + 1
        for position, example in enumerate(imported.examples, start=next_position):
            db.add(
                QuestionTestCase(
                    question_id=question.id,
                    position=position,
                    input_data=example.input,
                    expected_output=example.output,
                    is_sample=True,
                    is_hidden=False,
                )
            )
    db.flush()
    return question


def create_question_from_url(db: Session, *, problem_url: str, topic_id: int,
                             leetcode_id: int | None = None,
                             is_blind_75: bool = False,
                             is_top_150: bool = False) -> Question:
    normalized_url = normalize_problem_url(problem_url)
    imported = retrieve_question_details(normalized_url)
    if not imported.difficulty or imported.difficulty.upper() not in {"EASY", "MEDIUM", "HARD"}:
        raise HTTPException(
            status_code=502,
            detail="The source did not provide a recognized difficulty; question was not created.",
        )

    question = Question(
        title=imported.title.strip(),
        description=imported.description.strip(),
        constraints="\n".join(
            item.strip() for item in imported.constraints if item.strip()
        ) or None,
        leetcode_id=leetcode_id,
        difficulty=Difficulty(imported.difficulty.upper()),
        topic_id=topic_id,
        problem_url=normalized_url,
        is_blind_75=is_blind_75,
        is_top_150=is_top_150,
        is_active=True,
    )
    db.add(question)
    db.flush()
    for position, example in enumerate(imported.examples, start=1):
        db.add(
            QuestionTestCase(
                question_id=question.id,
                position=position,
                input_data=example.input,
                expected_output=example.output,
                is_sample=True,
                is_hidden=False,
            )
        )
    db.flush()
    return question
