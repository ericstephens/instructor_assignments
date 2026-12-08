"""Require admin verification of user accounts

Revision ID: 005
Revises: 004
Create Date: 2026-12-08

Every existing user starts unverified. Admins regain access with
`python -m src.api.create_admin --email ...`, which marks them verified.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "is_verified")
