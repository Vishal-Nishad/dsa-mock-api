"""Add the NeetCode 150 collection.

Adds questions.is_neetcode_150 and allows NEETCODE_150 in mock_sessions.collection
(a VARCHAR(8) with a CHECK constraint; the new value needs 12 characters).

Revision ID: b8d4f2a6c1e9
Revises: a7c3e9f1b2d4
Create Date: 2026-12-16
"""

import sqlalchemy as sa
from alembic import op

revision = "b8d4f2a6c1e9"
down_revision = "a7c3e9f1b2d4"
branch_labels = None
depends_on = None

OLD_VALUES = ("ALL", "BLIND_75", "TOP_150")
NEW_VALUES = (*OLD_VALUES, "NEETCODE_150")


def _check(values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"collection IN ({quoted})"


def upgrade() -> None:
    with op.batch_alter_table("questions") as batch:
        batch.add_column(
            sa.Column(
                "is_neetcode_150",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )

    with op.batch_alter_table("mock_sessions") as batch:
        batch.drop_constraint("collectiontype", type_="check")
        batch.alter_column(
            "collection",
            existing_type=sa.String(length=8),
            type_=sa.String(length=12),
            existing_nullable=False,
        )
        batch.create_check_constraint("collectiontype", _check(NEW_VALUES))


def downgrade() -> None:
    op.execute(
        "UPDATE mock_sessions SET collection = 'ALL' WHERE collection = 'NEETCODE_150'"
    )
    with op.batch_alter_table("mock_sessions") as batch:
        batch.drop_constraint("collectiontype", type_="check")
        batch.alter_column(
            "collection",
            existing_type=sa.String(length=12),
            type_=sa.String(length=8),
            existing_nullable=False,
        )
        batch.create_check_constraint("collectiontype", _check(OLD_VALUES))

    with op.batch_alter_table("questions") as batch:
        batch.drop_column("is_neetcode_150")
