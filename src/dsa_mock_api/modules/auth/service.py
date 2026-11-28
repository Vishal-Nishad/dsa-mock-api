
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dsa_mock_api.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from dsa_mock_api.modules.auth import repository
from dsa_mock_api.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)
from dsa_mock_api.modules.auth.token_service import (
    create_refresh_token_record,
)
from dsa_mock_api.database.models import AuthUser


def register_user(
    db: Session,
    data: RegisterRequest,
) -> AuthUser:
    email = str(data.email).strip().lower()

    existing_user = repository.get_user_by_email(
        db,
        email,
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user_group = repository.get_group_by_role(
        db,
        "USER",
    )

    if user_group is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Registration is temporarily unavailable",
        )

    try:
        user = repository.create_user(
            db,
            email=email,
            password_hash=hash_password(data.password),
            first_name=data.first_name,
            last_name=data.last_name,
        )

        repository.add_user_to_group(
            db,
            user_id=user.id,
            group_id=user_group.id,
        )

        db.commit()
        db.refresh(user)

        return user

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    except Exception:
        db.rollback()
        raise


def login_user(
    db: Session,
    data: LoginRequest,
) -> tuple[TokenResponse, str]:
    email = str(data.email).strip().lower()

    user = repository.get_user_by_email(
        db,
        email,
    )

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if user is None:
        raise invalid_credentials

    if not verify_password(
        data.password,
        user.password_hash,
    ):
        raise invalid_credentials

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    try:
        access_token = create_access_token(user.id)

        refresh_token, _ = create_refresh_token_record(
            db,
            user_id=user.id,
        )

        db.commit()

        return (
            TokenResponse(access_token=access_token),
            refresh_token,
        )

    except Exception:
        db.rollback()
        raise
