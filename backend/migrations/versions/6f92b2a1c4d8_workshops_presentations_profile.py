"""Add workshops and presentations to career profile.

Revision ID: 6f92b2a1c4d8
Revises: 0c88536fffb8
Create Date: 2026-11-29 01:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6f92b2a1c4d8"
down_revision: Union[str, None] = "0c88536fffb8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "career_profiles",
        sa.Column("workshops_presentations", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )


def downgrade() -> None:
    op.drop_column("career_profiles", "workshops_presentations")
