from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.common.enums import ProgrammingLanguage, SubmissionStatus
from dsa_mock_api.database.base import Base


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        Index("ix_submissions_user_question_submitted", "user_id", "question_id", "submitted_at"),
        Index("ix_submissions_session_question", "session_question_id"),
        Index("ix_submissions_status_submitted", "status", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("auth_user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    session_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("session_questions.id", ondelete="SET NULL"), nullable=True
    )
    language: Mapped[ProgrammingLanguage] = mapped_column(
        Enum(ProgrammingLanguage, native_enum=False, create_constraint=True), nullable=False
    )
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(SubmissionStatus, native_enum=False, create_constraint=True),
        default=SubmissionStatus.PENDING,
        nullable=False,
    )
    judge_token: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    execution_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    memory_kb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passed_test_cases: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_test_cases: Mapped[int | None] = mapped_column(Integer, nullable=True)
    test_results: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    stdout: Mapped[str | None] = mapped_column(Text, nullable=True)
    stderr: Mapped[str | None] = mapped_column(Text, nullable=True)
    compile_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    judged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["AuthUser"] = relationship()
    question: Mapped["Question"] = relationship(back_populates="submissions")
    session_question: Mapped["SessionQuestion | None"] = relationship(back_populates="submissions")
