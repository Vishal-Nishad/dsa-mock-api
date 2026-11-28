
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.orm import Session

from dsa_mock_api.core.dependencies import get_db
from dsa_mock_api.core.security import decode_access_token
from dsa_mock_api.database.models import AuthUser
from dsa_mock_api.modules.auth import repository


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AuthUser:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    user_id = decode_access_token(credentials.credentials)

    if user_id is None:
        raise credentials_exception

    user = repository.get_user_by_id(db, user_id)

    if user is None or not user.is_active:
        raise credentials_exception

    return user


def require_permission(resource: str, action: str):
    def permission_checker(
        current_user: Annotated[
            AuthUser,
            Depends(get_current_user),
        ],
        db: Annotated[Session, Depends(get_db)],
    ) -> AuthUser:

        has_permission = repository.user_has_permission(
            db=db,
            user_id=current_user.id,
            resource=resource,
            action=action,
        )

        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )

        return current_user

    return permission_checker
