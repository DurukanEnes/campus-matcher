"""Keep reports when an account is deleted (FR-25, FR-29).

The report rows were deleted together with either member. Now the reference becomes
NULL, so an open report and its evidence stay until an administrator handles it.

Revision ID: b7d41c9e5a20
Revises: 9e0f96d3d2f9
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7d41c9e5a20"
down_revision: str | Sequence[str] | None = "9e0f96d3d2f9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("reporter_id", "reported_user_id")


def _replace_foreign_key(column: str, ondelete: str) -> None:
    name = f"reports_{column}_fkey"  # PostgreSQL's name for the unnamed key of the first migration
    op.drop_constraint(name, "reports", type_="foreignkey")
    op.create_foreign_key(name, "reports", "users", [column], ["id"], ondelete=ondelete)


def upgrade() -> None:
    for column in COLUMNS:
        op.alter_column("reports", column, existing_type=sa.Integer(), nullable=True)
        _replace_foreign_key(column, "SET NULL")


def downgrade() -> None:
    # The old schema cannot hold these rows; it would have deleted them with the account.
    op.execute("DELETE FROM reports WHERE reporter_id IS NULL OR reported_user_id IS NULL")
    for column in COLUMNS:
        _replace_foreign_key(column, "CASCADE")
        op.alter_column("reports", column, existing_type=sa.Integer(), nullable=False)
