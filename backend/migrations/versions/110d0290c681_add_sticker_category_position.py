"""add_sticker_category_position

Revision ID: 110d0290c681
Revises: 87047274fb2d
Create Date: 2026-12-01 15:48:39.380163
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = '110d0290c681'
down_revision = '87047274fb2d'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('sticker_categories', sa.Column('position', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('sticker_categories', 'position')
