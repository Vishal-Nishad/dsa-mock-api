"""add problem test cases and code submissions

Revision ID: 4f9c2d7a1b30
Revises: 22d6f4e92fcd
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4f9c2d7a1b30"
down_revision: Union[str, Sequence[str], None] = "22d6f4e92fcd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("constraints", sa.Text(), nullable=True))
    op.add_column("questions", sa.Column("starter_code", sa.JSON(), nullable=True))

    op.create_table(
        "question_test_cases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("input_data", sa.Text(), nullable=False),
        sa.Column("expected_output", sa.Text(), nullable=False),
        sa.Column("is_sample", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("position >= 1", name="position_positive"),
        sa.CheckConstraint("NOT (is_sample AND is_hidden)", name="sample_not_hidden"),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", "position", name="uq_question_test_cases_question_position"),
    )
    op.create_index(
        "ix_question_test_cases_question_visibility",
        "question_test_cases",
        ["question_id", "is_hidden", "position"],
        unique=False,
    )

    op.create_table(
        "submissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("session_question_id", sa.Integer(), nullable=True),
        sa.Column("language", sa.Enum("python", "javascript", "java", "cpp", name="programminglanguage", native_enum=False, create_constraint=True), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "PROCESSING", "ACCEPTED", "WRONG_ANSWER", "TIME_LIMIT_EXCEEDED", "MEMORY_LIMIT_EXCEEDED", "RUNTIME_ERROR", "COMPILATION_ERROR", "INTERNAL_ERROR", name="submissionstatus", native_enum=False, create_constraint=True), server_default="PENDING", nullable=False),
        sa.Column("judge_token", sa.String(length=128), nullable=True),
        sa.Column("execution_time_ms", sa.Integer(), nullable=True),
        sa.Column("memory_kb", sa.Integer(), nullable=True),
        sa.Column("passed_test_cases", sa.Integer(), nullable=True),
        sa.Column("total_test_cases", sa.Integer(), nullable=True),
        sa.Column("stdout", sa.Text(), nullable=True),
        sa.Column("stderr", sa.Text(), nullable=True),
        sa.Column("compile_output", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("judged_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["auth_user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["session_question_id"], ["session_questions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("judge_token", name="uq_submissions_judge_token"),
    )
    op.create_index("ix_submissions_user_id", "submissions", ["user_id"], unique=False)
    op.create_index("ix_submissions_question_id", "submissions", ["question_id"], unique=False)
    op.create_index("ix_submissions_user_question_submitted", "submissions", ["user_id", "question_id", "submitted_at"], unique=False)
    op.create_index("ix_submissions_session_question", "submissions", ["session_question_id"], unique=False)
    op.create_index("ix_submissions_status_submitted", "submissions", ["status", "submitted_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_submissions_status_submitted", table_name="submissions")
    op.drop_index("ix_submissions_session_question", table_name="submissions")
    op.drop_index("ix_submissions_user_question_submitted", table_name="submissions")
    op.drop_index("ix_submissions_question_id", table_name="submissions")
    op.drop_index("ix_submissions_user_id", table_name="submissions")
    op.drop_table("submissions")

    op.drop_index("ix_question_test_cases_question_visibility", table_name="question_test_cases")
    op.drop_table("question_test_cases")

    op.drop_column("questions", "starter_code")
    op.drop_column("questions", "constraints")
