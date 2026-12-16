"""add questions.code_signature (LeetCode-style method signature)

Revision ID: e3a7c9d1f5b8
Revises: d1e5f7a9b2c4
Create Date: 2026-12-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e3a7c9d1f5b8"
down_revision: Union[str, Sequence[str], None] = "d1e5f7a9b2c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("code_signature", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("questions", "code_signature")
