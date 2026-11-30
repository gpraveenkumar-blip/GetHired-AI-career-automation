"""Add career objective and project role fields.

Revision ID: 3a91d2e7f640
Revises: 6f92b2a1c4d8
Create Date: 2026-11-29 02:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "3a91d2e7f640"
down_revision: Union[str, None] = "6f92b2a1c4d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("career_profiles", sa.Column("career_objective", sa.Text(), nullable=True))
    op.add_column("projects", sa.Column("role", sa.String(length=160), nullable=True))


def downgrade() -> None:
    op.drop_column("projects", "role")
    op.drop_column("career_profiles", "career_objective")
