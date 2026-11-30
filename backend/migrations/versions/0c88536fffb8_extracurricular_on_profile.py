"""extracurricular on profile

Revision ID: 0c88536fffb8
Revises: 545e0b1cb813
Create Date: 2026-11-28 16:58:00.574263
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0c88536fffb8'
down_revision: Union[str, None] = '545e0b1cb813'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the extracurricular column without breaking existing rows.

    Adding a NOT NULL column with no server default fails on any table that
    already holds a profile ("contains null values"), which is exactly what
    happens on an upgraded database. Add it nullable, backfill, then enforce.
    """
    op.add_column("career_profiles", sa.Column("extracurricular", sa.JSON(), nullable=True))
    op.execute("UPDATE career_profiles SET extracurricular = '[]' WHERE extracurricular IS NULL")
    with op.batch_alter_table("career_profiles") as batch_op:
        batch_op.alter_column("extracurricular", existing_type=sa.JSON(), nullable=False)


def downgrade() -> None:
    op.drop_column("career_profiles", "extracurricular")
