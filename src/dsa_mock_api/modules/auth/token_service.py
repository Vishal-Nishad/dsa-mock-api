
import hashlib
import secrets
import uuid

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from dsa_mock_api.core.config import settings
from dsa_mock_api.core.security import create_access_token
from dsa_mock_api.database.models import AuthRefreshToken, AuthUser
from dsa_mock_api.modules.auth.schemas import TokenResponse


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_refresh_token_record(
    db: Session,
    user_id: int,
    family_id: str | None = None,
    expires_at: datetime | None = None,
) -> tuple[str, AuthRefreshToken]:

    raw_token = secrets.token_urlsafe(48)

    record = AuthRefreshToken(
        user_id=user_id,
        token_hash=hash_refresh_token(raw_token),
        family_id=family_id or str(uuid.uuid4()),
        expires_at=expires_at
        or datetime.now(timezone.utc)
        + timedelta(hours=settings.REFRESH_TOKEN_EXPIRE_HOURS),
    )

    db.add(record)
    db.flush()

    return raw_token, record


def unauthorized():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )


def rotate_refresh_token(
    db: Session,
    raw_token: str,
) -> tuple[TokenResponse, str]:

    token_hash = hash_refresh_token(raw_token)

    record = db.scalar(
        select(AuthRefreshToken)
        .where(AuthRefreshToken.token_hash == token_hash)
        .with_for_update()
    )

    if record is None:
        raise unauthorized()

    now = datetime.now(timezone.utc)

    # Reuse of an already-rotated token:
    # revoke every token in that token family.
    if record.revoked_at is not None:
        db.execute(
            update(AuthRefreshToken)
            .where(
                AuthRefreshToken.family_id == record.family_id,
                AuthRefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.commit()
        raise unauthorized()
    expires_at = get_utc_datetime(record.expires_at)

    if expires_at <= now:
        record.revoked_at = now
        db.commit()
        raise unauthorized()

    user = db.get(AuthUser, record.user_id)

    if user is None or not user.is_active:
        record.revoked_at = now
        db.commit()
        raise unauthorized()

    # Revoke the old token before issuing its replacement.
    record.revoked_at = now

    # The replacement keeps the login's end time, so the session lasts
    # REFRESH_TOKEN_EXPIRE_HOURS from sign-in however often it is refreshed.
    # (min() also shortens tokens issued under a longer earlier setting.)
    new_raw_token, new_record = create_refresh_token_record(
        db,
        user_id=user.id,
        family_id=record.family_id,
        expires_at=min(
            expires_at,
            now + timedelta(hours=settings.REFRESH_TOKEN_EXPIRE_HOURS),
        ),
    )

    record.replaced_by_id = new_record.id

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return (
        TokenResponse(access_token=create_access_token(user.id)),
        new_raw_token,
    )


def revoke_refresh_token_family(
    db: Session,
    raw_token: str | None,
) -> None:

    if not raw_token:
        return

    token_hash = hash_refresh_token(raw_token)

    record = db.scalar(
        select(AuthRefreshToken)
        .where(AuthRefreshToken.token_hash == token_hash)
        .with_for_update()
    )

    if record is None:
        return

    now = datetime.now(timezone.utc)

    db.execute(
        update(AuthRefreshToken)
        .where(
            AuthRefreshToken.family_id == record.family_id,
            AuthRefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    db.commit()


def get_utc_datetime(value: datetime) -> datetime:
    """
    Ensure datetime is timezone-aware and normalized to UTC.
    SQLite may return timezone-naive datetimes.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)