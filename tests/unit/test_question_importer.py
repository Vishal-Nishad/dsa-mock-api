import pytest
from fastapi import HTTPException

from dsa_mock_api.modules.questions.importer import (
    ImportedQuestion,
    _extract_json,
    normalize_problem_url,
)


def test_normalize_leetcode_description_url():
    assert normalize_problem_url(
        "https://leetcode.com/problems/two-sum/description/"
    ) == "https://leetcode.com/problems/two-sum/"


def test_extract_json_accepts_markdown_fence():
    assert _extract_json('```json\n{"title": "Two Sum"}\n```') == {
        "title": "Two Sum"
    }


def test_extract_json_rejects_invalid_response():
    with pytest.raises(HTTPException) as error:
        _extract_json("not json")
    assert error.value.status_code == 502


def test_imported_question_preserves_power_notation():
    question = ImportedQuestion(
        title="Two Sum",
        description="Problem statement",
        constraints=["2 <= nums.length <= 10^4", "-10^9 <= nums[i] <= 10^9"],
    )
    assert "10^4" in question.constraints[0]
    assert "10^9" in question.constraints[1]
