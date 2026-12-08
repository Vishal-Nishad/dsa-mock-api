
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.common.enums import AttemptStatus
from dsa_mock_api.database.base import Base
# from dsa_mock_api.database.models.auth import AuthUser
# from dsa_mock_api.database.models.mock_session import SessionQuestion
# from dsa_mock_api.database.models.question import Question


class Attempt(Base):
    __tablename__ = "attempts"

    __table_args__ = (
        UniqueConstraint(
            "session_question_id",
            name="uq_attempts_session_question_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    session_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("session_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[AttemptStatus] = mapped_column(
        Enum(AttemptStatus, native_enum=False, create_constraint=True),
        nullable=False,
    )

    time_taken_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(Text)

    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    question: Mapped["Question"] = relationship(
        back_populates="attempts",
    )

    session_question: Mapped["SessionQuestion | None"] = relationship(
        back_populates="attempts",
    )

    user: Mapped["AuthUser"] = relationship(
        back_populates="attempts",
    )
