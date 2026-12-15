"""track successful automatic question-detail imports

Revision ID: b8d4e6f1a2c3
Revises: a7b3c9d1e2f4
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b8d4e6f1a2c3"
down_revision: Union[str, Sequence[str], None] = "a7b3c9d1e2f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("details_imported_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("questions", "details_imported_at")
