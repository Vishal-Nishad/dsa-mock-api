from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, JSON, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.common.enums import Difficulty
from dsa_mock_api.database.base import Base


class Question(Base):
    __tablename__ = "questions"

    __table_args__ = (
        Index("ix_questions_topic_difficulty", "topic_id", "difficulty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    starter_code: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    # LeetCode-style method signature ({"method", "params", "returns"}), taken
    # from the source's Python solution. When set, Run/Submit wrap the user's
    # `class Solution` in a driver (modules/submissions/harness.py).
    code_signature: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    leetcode_id: Mapped[int | None] = mapped_column(unique=True, nullable=True)
    difficulty: Mapped[Difficulty] = mapped_column(
        Enum(Difficulty, native_enum=False, create_constraint=True), nullable=False
    )
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    problem_url: Mapped[str | None] = mapped_column(String(500))
    is_blind_75: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_top_150: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_neetcode_150: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    details_imported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    topic: Mapped["Topic"] = relationship(back_populates="questions")
    attempts: Mapped[list["Attempt"]] = relationship(back_populates="question")
    session_questions: Mapped[list["SessionQuestion"]] = relationship(back_populates="question")
    test_cases: Mapped[list["QuestionTestCase"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionTestCase.position"
    )
    submissions: Mapped[list["Submission"]] = relationship(back_populates="question")

    @property
    def sample_test_cases(self):
        return [case for case in self.test_cases if case.is_sample and not case.is_hidden]
