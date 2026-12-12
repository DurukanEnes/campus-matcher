"""Add login_failures for the login lock (WBS-2.4, NFR-15).

Revision ID: 9e0f96d3d2f9
Revises: e1302a7d9c41
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9e0f96d3d2f9"
down_revision: str | Sequence[str] | None = "e1302a7d9c41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "login_failures",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_login_failures_email_created_at", "login_failures", ["email", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_login_failures_email_created_at", table_name="login_failures")
    op.drop_table("login_failures")
