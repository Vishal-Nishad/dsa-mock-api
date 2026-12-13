from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import Question, QuestionTestCase
from dsa_mock_api.modules.auth.dependencies import require_permission
from dsa_mock_api.modules.test_cases.schemas import (
    TestCaseAdminResponse,
    TestCaseReplace,
)

router = APIRouter(prefix="/questions", tags=["Question Test Cases"])


@router.get(
    "/{question_id}/test-cases",
    response_model=list[TestCaseAdminResponse],
)
def list_question_test_cases(
    question_id: int,
    db: Annotated[Session, Depends(get_db)],
    _admin=Depends(require_permission("questions", "update")),
):
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return list(
        db.scalars(
            select(QuestionTestCase)
            .where(QuestionTestCase.question_id == question_id)
            .order_by(QuestionTestCase.position)
        ).all()
    )


@router.put(
    "/{question_id}/test-cases",
    response_model=list[TestCaseAdminResponse],
)
def replace_question_test_cases(
    question_id: int,
    data: TestCaseReplace,
    db: Annotated[Session, Depends(get_db)],
    _admin=Depends(require_permission("questions", "update")),
):
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    try:
        db.query(QuestionTestCase).filter(
            QuestionTestCase.question_id == question_id
        ).delete(synchronize_session=False)
        rows = [
            QuestionTestCase(question_id=question_id, **item.model_dump())
            for item in data.test_cases
        ]
        db.add_all(rows)
        db.commit()
        return list(
            db.scalars(
                select(QuestionTestCase)
                .where(QuestionTestCase.question_id == question_id)
                .order_by(QuestionTestCase.position)
            ).all()
        )
    except Exception:
        db.rollback()
        raise
