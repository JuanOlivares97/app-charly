"""cache de boletas en PDF

Revision ID: 7b2e9d41c0a5
Revises: 1253f4c0ec13
Create Date: 2026-12-18 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7b2e9d41c0a5'
down_revision: Union[str, Sequence[str], None] = '1253f4c0ec13'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('purchase_document_cache',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('order_id', sa.Integer(), nullable=False),
    sa.Column('filename', sa.String(length=120), nullable=False),
    sa.Column('pdf', sa.LargeBinary(), nullable=False),
    sa.Column('png', sa.LargeBinary(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('customer_id', 'order_id')
    )


def downgrade() -> None:
    op.drop_table('purchase_document_cache')
