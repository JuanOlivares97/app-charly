"""si cada producto tiene stock en la sala (los agotados no se muestran en la app)

Revision ID: e5a07c4d9b18
Revises: d19f6b3c7e52
Create Date: 2026-12-22 19:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e5a07c4d9b18'
down_revision: Union[str, Sequence[str], None] = 'd19f6b3c7e52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('products', sa.Column('in_stock', sa.Boolean(), server_default=sa.true(), nullable=False))


def downgrade() -> None:
    op.drop_column('products', 'in_stock')
