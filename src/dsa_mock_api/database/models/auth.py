
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.database.base import Base
# from dsa_mock_api.database.models.attempt import Attempt
# from dsa_mock_api.database.models.mock_session import MockSession


class AuthUser(Base):
    __tablename__ = "auth_user"

    id: Mapped[int] = mapped_column(primary_key=True)

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))

    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    memberships: Mapped[list["AuthMembership"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    events: Mapped[list["AuthEvent"]] = relationship(
        back_populates="user",
    )

    attempts: Mapped[list["Attempt"]] = relationship(
        back_populates="user",
    )

    mock_sessions: Mapped[list["MockSession"]] = relationship(
        back_populates="user",
    )


class AuthGroup(Base):
    __tablename__ = "auth_group"

    id: Mapped[int] = mapped_column(primary_key=True)

    role: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(String(255))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    memberships: Mapped[list["AuthMembership"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
    )

    permissions: Mapped[list["AuthPermission"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
    )


class AuthMembership(Base):
    __tablename__ = "auth_membership"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "group_id",
            name="uq_auth_membership_user_group",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("auth_group.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["AuthUser"] = relationship(
        back_populates="memberships",
    )

    group: Mapped["AuthGroup"] = relationship(
        back_populates="memberships",
    )


class AuthPermission(Base):
    __tablename__ = "auth_permission"

    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "resource",
            "action",
            name="uq_auth_permission_group_resource_action",
        ),
        Index("ix_auth_permission_resource_action", "resource", "action"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    group_id: Mapped[int] = mapped_column(
        ForeignKey("auth_group.id", ondelete="CASCADE"),
        nullable=False,
    )

    resource: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    group: Mapped["AuthGroup"] = relationship(
        back_populates="permissions",
    )


class AuthEvent(Base):
    __tablename__ = "auth_event"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("auth_user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    event: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    origin: Mapped[str | None] = mapped_column(String(255))

    ip_address: Mapped[str | None] = mapped_column(String(45))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    user: Mapped["AuthUser | None"] = relationship(
        back_populates="events",
    )



class AuthRefreshToken(Base):
    __tablename__ = "auth_refresh_token"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
    )

    family_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    replaced_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("auth_refresh_token.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
