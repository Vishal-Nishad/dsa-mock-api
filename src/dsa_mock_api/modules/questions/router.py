
from typing import Annotated

from fastapi import APIRouter, Depends

from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import require_permission


router = APIRouter(
    prefix="/questions",
    tags=["Questions"],
)


@router.get("/")
def get_questions(
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("questions", "read")),
    ],
):
    return {
        "message": "Questions retrieved successfully",
        "requested_by": current_user.email,
    }


@router.post("/")
def create_question(
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("questions", "create")),
    ],
):
    return {
        "message": "Question creation authorized",
        "requested_by": current_user.email,
    }


@router.delete("/{question_id}")
def delete_question(
    question_id: int,
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("questions", "delete")),
    ],
):
    return {
        "message": "Question deletion authorized",
        "question_id": question_id,
        "requested_by": current_user.email,
    }
