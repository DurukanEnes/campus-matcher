"""merge chat and moderation migration heads

Revision ID: 75287000ae49
Revises: d3a9f61b2e47, d52b8e14f6a3
Create Date: 2026-12-09 17:52:08.805015

"""
from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = '75287000ae49'
down_revision: str | Sequence[str] | None = ('d3a9f61b2e47', 'd52b8e14f6a3')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
