"""add AI coach: session kind, pick reasons, hints, reviews, insights

Revision ID: f4b8d2e6a1c3
Revises: e3a7c9d1f5b8
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f4b8d2e6a1c3"
down_revision: str | Sequence[str] | None = "e3a7c9d1f5b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "mock_sessions",
        sa.Column(
            "kind",
            sa.Enum(
                "NORMAL",
                "AI_COACH",
                name="mocksessionkind",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="NORMAL",
            nullable=False,
        ),
    )
    op.add_column("mock_sessions", sa.Column("debrief", sa.JSON(), nullable=True))
    op.add_column(
        "session_questions",
        sa.Column(
            "pick_slot",
            sa.Enum(
                "FIX",
                "LEARN",
                "STRETCH",
                "EXTRA",
                name="coachpickslot",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
    )
    op.add_column(
        "session_questions",
        sa.Column("pick_reason", sa.String(length=255), nullable=True),
    )

    op.create_table(
        "user_insights",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("latest_attempt_id", sa.Integer(), nullable=True),
        sa.Column("attempts_considered", sa.Integer(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["auth_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "coach_hints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_question_id", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["session_question_id"], ["session_questions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "session_question_id", "level", name="uq_coach_hints_question_level"
        ),
    )
    op.create_index(
        "ix_coach_hints_session_question_id", "coach_hints", ["session_question_id"]
    )

    op.create_table(
        "submission_reviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("session_question_id", sa.Integer(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"], ["submissions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["session_question_id"], ["session_questions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_id"),
    )
    op.create_index(
        "ix_submission_reviews_session_question_id",
        "submission_reviews",
        ["session_question_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_submission_reviews_session_question_id", table_name="submission_reviews"
    )
    op.drop_table("submission_reviews")
    op.drop_index("ix_coach_hints_session_question_id", table_name="coach_hints")
    op.drop_table("coach_hints")
    op.drop_table("user_insights")
    op.drop_column("session_questions", "pick_reason")
    op.drop_column("session_questions", "pick_slot")
    op.drop_column("mock_sessions", "debrief")
    op.drop_column("mock_sessions", "kind")
