"""Attach chats to join requests and allow new requests after rejection.

Revision ID: e1302a7d9c41
Revises: 75287000ae49
"""

import sqlalchemy as sa

from alembic import op

revision = "e1302a7d9c41"
down_revision = "75287000ae49"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("chats", sa.Column("join_request_id", sa.Integer(), nullable=True))
    op.execute("UPDATE chats SET join_request_id = matches.join_request_id FROM matches WHERE chats.match_id = matches.id")
    # Pending requests have no match, so allow them to be backfilled before
    # the obsolete match column is removed below.
    op.alter_column("chats", "match_id", nullable=True)
    op.execute("""
        INSERT INTO chats (join_request_id, created_at)
        SELECT r.id, r.created_at FROM join_requests r
        WHERE r.status IN ('PENDING', 'ACCEPTED')
          AND NOT EXISTS (SELECT 1 FROM chats c WHERE c.join_request_id = r.id)
    """)
    op.execute("""
        INSERT INTO messages (chat_id, sender_id, content, created_at)
        SELECT c.id, r.requester_id, r.request_message, r.created_at
        FROM chats c JOIN join_requests r ON r.id = c.join_request_id
        WHERE NOT EXISTS (SELECT 1 FROM messages m WHERE m.chat_id = c.id)
    """)
    op.alter_column("chats", "join_request_id", nullable=False)
    op.create_foreign_key("fk_chats_join_request_id", "chats", "join_requests", ["join_request_id"], ["id"], ondelete="CASCADE")
    op.create_unique_constraint("uq_chats_join_request_id", "chats", ["join_request_id"])
    op.drop_constraint("chats_match_id_fkey", "chats", type_="foreignkey")
    op.drop_constraint("chats_match_id_key", "chats", type_="unique")
    op.drop_column("chats", "match_id")
    op.drop_constraint("uq_join_requests_activity_requester", "join_requests", type_="unique")
    op.create_index("uq_join_requests_pending_activity_requester", "join_requests", ["activity_id", "requester_id"], unique=True, postgresql_where=sa.text("status = 'PENDING'"))


def downgrade() -> None:
    raise RuntimeError("Downgrading would discard request chats and duplicate request history; restore a backup instead.")
