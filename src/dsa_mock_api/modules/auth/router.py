
from typing import Annotated

from fastapi import APIRouter, Depends, status, HTTPException, Response, Cookie
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth import repository as auth_repository
from dsa_mock_api.modules.auth.dependencies import get_current_user
from dsa_mock_api.modules.auth.schemas import (
    CurrentUserResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from dsa_mock_api.modules.auth.service import (
    login_user,
    register_user,
)
from dsa_mock_api.core.config import settings
from dsa_mock_api.modules.auth.token_service import (
    rotate_refresh_token,
    revoke_refresh_token_family,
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


@router.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    tokens, refresh_token = login_user(db, data)

    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.REFRESH_TOKEN_COOKIE_SECURE,
        samesite="lax",
        path="/api/v1/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    return tokens

# Security note: For a production frontend, configure CORS with your exact frontend origin and credentials enabled. If the frontend and API are cross-site, cookie settings will need SameSite=None; Secure, plus CSRF protection. Also, logout revokes refresh tokens; an already-issued access token remains valid until its short expiry unless you add access-token revocation.

@router.post("/refresh", response_model=TokenResponse)
def refresh(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: str | None = Cookie(default=None),
):
    if not refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Refresh token missing",
        )

    tokens, new_refresh_token = rotate_refresh_token(
        db,
        refresh_token,
    )

    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        secure=settings.REFRESH_TOKEN_COOKIE_SECURE,
        samesite="lax",
        path="/api/v1/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    return tokens


@router.get(
    "/me",
    response_model=CurrentUserResponse,
)
def get_me(
    current_user: Annotated[
        AuthUser,
        Depends(get_current_user),
    ],
    db: Annotated[Session, Depends(get_db)],
):
    roles, permissions = auth_repository.get_user_roles_and_permissions(
        db, current_user.id
    )
    return CurrentUserResponse.model_validate(
        {
            **UserResponse.model_validate(current_user).model_dump(),
            "roles": roles,
            "permissions": permissions,
        }
    )


@router.post("/logout")
def logout(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: str | None = Cookie(default=None),
):
    revoke_refresh_token_family(db, refresh_token)

    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth",
        httponly=True,
        secure=settings.REFRESH_TOKEN_COOKIE_SECURE,
        samesite="lax",
    )

    return {"message": "Logged out successfully"}