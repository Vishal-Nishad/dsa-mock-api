"""persist per-test-case submission results

Revision ID: a7b3c9d1e2f4
Revises: 4f9c2d7a1b30
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b3c9d1e2f4"
down_revision: Union[str, Sequence[str], None] = "4f9c2d7a1b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("submissions", sa.Column("test_results", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("submissions", "test_results")
