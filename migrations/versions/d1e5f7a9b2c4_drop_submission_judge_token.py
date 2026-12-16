"""drop unused submissions.judge_token (left over from the Judge0 client)

Code execution uses the OnlineCompiler run-tests API, which is synchronous and
returns no token, so this column was never written.

Revision ID: d1e5f7a9b2c4
Revises: b8d4e6f1a2c3
Create Date: 2026-12-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d1e5f7a9b2c4"
down_revision: Union[str, Sequence[str], None] = "b8d4e6f1a2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("uq_submissions_judge_token", "submissions", type_="unique")
    op.drop_column("submissions", "judge_token")


def downgrade() -> None:
    op.add_column(
        "submissions",
        sa.Column("judge_token", sa.String(length=128), nullable=True),
    )
    op.create_unique_constraint(
        "uq_submissions_judge_token", "submissions", ["judge_token"]
    )
