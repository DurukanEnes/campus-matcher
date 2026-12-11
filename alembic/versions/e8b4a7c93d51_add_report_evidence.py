"""Add report evidence (WBS-4.4)

Revision ID: e8b4a7c93d51
Revises: 75287000ae49
Create Date: 2026-12-10 12:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'e8b4a7c93d51'
down_revision: str | Sequence[str] | None = '75287000ae49'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'reports',
        sa.Column('evidence', postgresql.JSONB(astext_type=sa.Text(), none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('reports', 'evidence')
