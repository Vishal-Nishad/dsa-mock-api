from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.common.enums import (
    AttemptStatus,
    CoachPickSlot,
    CollectionType,
    MockSessionKind,
    MockSessionStatus,
)
from dsa_mock_api.database.base import Base


class MockSession(Base):
    __tablename__ = "mock_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    collection: Mapped[CollectionType] = mapped_column(
        Enum(CollectionType, native_enum=False, create_constraint=True),
        nullable=False,
    )

    total_questions: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Snapshot of the topic filter used when this mock was generated.
    # NULL is retained only for mock sessions created before this field existed.
    selected_topic_ids: Mapped[list[int] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    status: Mapped[MockSessionStatus] = mapped_column(
        Enum(MockSessionStatus, native_enum=False, create_constraint=True),
        default=MockSessionStatus.IN_PROGRESS,
        nullable=False,
    )

    kind: Mapped[MockSessionKind] = mapped_column(
        Enum(
            MockSessionKind,
            native_enum=False,
            create_constraint=True,
            name="mocksessionkind",
        ),
        default=MockSessionKind.NORMAL,
        server_default=MockSessionKind.NORMAL.value,
        nullable=False,
    )

    # AI session only: the end-of-session debrief, written once.
    debrief: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    session_questions: Mapped[list["SessionQuestion"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="SessionQuestion.position",
    )

    user: Mapped["AuthUser"] = relationship(
        back_populates="mock_sessions",
    )


class SessionQuestion(Base):
    __tablename__ = "session_questions"

    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "position",
            name="uq_session_questions_session_position",
        ),
        UniqueConstraint(
            "session_id",
            "question_id",
            name="uq_session_questions_session_question",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    session_id: Mapped[int] = mapped_column(
        ForeignKey("mock_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )

    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # AI session only: why this question was picked.
    pick_slot: Mapped[CoachPickSlot | None] = mapped_column(
        Enum(
            CoachPickSlot,
            native_enum=False,
            create_constraint=True,
            name="coachpickslot",
        ),
        nullable=True,
    )
    pick_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    session: Mapped["MockSession"] = relationship(
        back_populates="session_questions",
    )

    question: Mapped["Question"] = relationship(
        back_populates="session_questions",
    )

    attempts: Mapped[list["Attempt"]] = relationship(
        back_populates="session_question",
    )

    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="session_question",
    )

    hints: Mapped[list["CoachHint"]] = relationship(
        back_populates="session_question",
        cascade="all, delete-orphan",
        order_by="CoachHint.level",
    )

    @property
    def hints_used(self) -> int:
        return len(self.hints)

    @property
    def attempt_status(self) -> AttemptStatus | None:
        """Outcome recorded for this question (one attempt at most), or None."""
        return self.attempts[0].status if self.attempts else None
