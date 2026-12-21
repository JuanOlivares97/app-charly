"""imagen propia de cada oferta para la app

Revision ID: d19f6b3c7e52
Revises: a4c8e2f61b37
Create Date: 2026-12-20 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd19f6b3c7e52'
down_revision: Union[str, Sequence[str], None] = 'a4c8e2f61b37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('offers', sa.Column('art_path', sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column('offers', 'art_path')
