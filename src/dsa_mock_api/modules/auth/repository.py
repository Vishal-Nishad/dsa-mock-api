
from sqlalchemy import select
from sqlalchemy.orm import Session

from dsa_mock_api.database.models import (
    AuthGroup,
    AuthMembership,
    AuthPermission,
    AuthUser,
)


def get_user_by_email(
    db: Session,
    email: str,
) -> AuthUser | None:
    return db.scalar(
        select(AuthUser).where(AuthUser.email == email)
    )


def get_user_by_id(
    db: Session,
    user_id: int,
) -> AuthUser | None:
    return db.get(AuthUser, user_id)


def get_group_by_role(
    db: Session,
    role: str,
) -> AuthGroup | None:
    return db.scalar(
        select(AuthGroup).where(AuthGroup.role == role)
    )


def create_user(
    db: Session,
    *,
    email: str,
    password_hash: str,
    first_name: str | None,
    last_name: str | None,
) -> AuthUser:
    user = AuthUser(
        email=email,
        password_hash=password_hash,
        first_name=first_name,
        last_name=last_name,
        is_active=True,
    )

    db.add(user)
    db.flush()

    return user


def add_user_to_group(
    db: Session,
    user_id: int,
    group_id: int,
) -> AuthMembership:
    membership = AuthMembership(
        user_id=user_id,
        group_id=group_id,
    )

    db.add(membership)
    db.flush()

    return membership


def user_has_permission(
    db: Session,
    user_id: int,
    resource: str,
    action: str,
) -> bool:
    statement = (
        select(AuthPermission.id)
        .join(
            AuthMembership,
            AuthMembership.group_id == AuthPermission.group_id,
        )
        .where(
            AuthMembership.user_id == user_id,
            AuthPermission.resource == resource,
            AuthPermission.action == action,
        )
        .limit(1)
    )

    return db.scalar(statement) is not None



def get_user_roles_and_permissions(
    db: Session,
    user_id: int,
) -> tuple[list[str], list[str]]:
    roles = db.scalars(
        select(AuthGroup.role)
        .join(AuthMembership, AuthMembership.group_id == AuthGroup.id)
        .where(AuthMembership.user_id == user_id)
        .order_by(AuthGroup.role)
    ).all()
    permission_rows = db.execute(
        select(AuthPermission.resource, AuthPermission.action)
        .join(
            AuthMembership,
            AuthMembership.group_id == AuthPermission.group_id,
        )
        .where(AuthMembership.user_id == user_id)
        .distinct()
    ).all()
    permissions = sorted(f"{resource}:{action}" for resource, action in permission_rows)
    return list(roles), permissions
