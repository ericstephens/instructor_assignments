"""Link users to instructors

Revision ID: 004
Revises: 003
Create Date: 2026-12-08

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Backfill existing users by case-insensitive email match.
BACKFILL_SQL = """
UPDATE users SET instructor_id = i.id
FROM instructors i
WHERE lower(users.email) = lower(i.email)
"""


def upgrade() -> None:
    op.add_column("users", sa.Column("instructor_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_users_instructor_id", "users", "instructors",
        ["instructor_id"], ["id"], ondelete="SET NULL",
    )
    op.create_unique_constraint("uq_users_instructor_id", "users", ["instructor_id"])
    op.execute(BACKFILL_SQL)


def downgrade() -> None:
    op.drop_constraint("uq_users_instructor_id", "users", type_="unique")
    op.drop_constraint("fk_users_instructor_id", "users", type_="foreignkey")
    op.drop_column("users", "instructor_id")
