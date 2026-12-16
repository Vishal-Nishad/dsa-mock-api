from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.database.base import Base


class UserInsight(Base):
    """The dashboard's AI overview text, one per user, cached between visits."""

    __tablename__ = "user_insights"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    # "ai" when Groq wrote it, "fallback" when it was built without AI.
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    # Newest attempt id the summary was written from; a newer attempt makes
    # the summary stale.
    latest_attempt_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempts_considered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class CoachHint(Base):
    """A hint given for a question of an AI session (levels 1 to 3)."""

    __tablename__ = "coach_hints"
    __table_args__ = (
        UniqueConstraint(
            "session_question_id", "level", name="uq_coach_hints_question_level"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_question_id: Mapped[int] = mapped_column(
        ForeignKey("session_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session_question: Mapped["SessionQuestion"] = relationship(  # noqa: F821
        back_populates="hints",
    )


class SubmissionReview(Base):
    """The AI review of one submission (at most one per submission)."""

    __tablename__ = "submission_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    session_question_id: Mapped[int] = mapped_column(
        ForeignKey("session_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CoachUsageEvent(Base):
    """One AI chat message (or generated explanation), for the daily limit."""

    __tablename__ = "coach_usage_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CoachQuiz(Base):
    """An AI-generated multiple-choice quiz. Answers stay on the server."""

    __tablename__ = "coach_quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic: Mapped[str] = mapped_column(String(50), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False)
    # [{question, code, options[4], answer_index, explanation}]
    questions: Mapped[list[dict]] = mapped_column(JSON, nullable=False)
    # The user's choice per question (None until answered).
    answers: Mapped[list] = mapped_column(JSON, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AlgoExplanation(Base):
    """Algo Talk explanation of one catalog topic, shared by all users."""

    __tablename__ = "algo_explanations"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_key: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
