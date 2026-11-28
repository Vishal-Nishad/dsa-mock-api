
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth.dependencies import get_current_user
from dsa_mock_api.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from dsa_mock_api.modules.auth.service import (
    login_user,
    register_user,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return register_user(db, data)


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return login_user(db, data)


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: Annotated[
        AuthUser,
        Depends(get_current_user),
    ],
):
    return current_user
