from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dsa_mock_api.database.base import Base


class QuestionTestCase(Base):
    __tablename__ = "question_test_cases"
    __table_args__ = (
        UniqueConstraint("question_id", "position", name="uq_question_test_cases_question_position"),
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint("NOT (is_sample AND is_hidden)", name="sample_not_hidden"),
        Index("ix_question_test_cases_question_visibility", "question_id", "is_hidden", "position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    input_data: Mapped[str] = mapped_column(Text, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    question: Mapped["Question"] = relationship(back_populates="test_cases")
