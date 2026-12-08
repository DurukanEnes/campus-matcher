"""Add suspension end and reported post (WBS-8.1)

Revision ID: d3a9f61b2e47
Revises: c41e9b2d7a10
Create Date: 2026-12-08 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd3a9f61b2e47'
down_revision: str | Sequence[str] | None = 'c41e9b2d7a10'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('suspended_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column('reports', sa.Column('reported_post_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'reports_reported_post_id_fkey',
        'reports',
        'activity_posts',
        ['reported_post_id'],
        ['id'],
        ondelete='SET NULL',
    )


def downgrade() -> None:
    op.drop_constraint('reports_reported_post_id_fkey', 'reports', type_='foreignkey')
    op.drop_column('reports', 'reported_post_id')
    op.drop_column('users', 'suspended_until')
