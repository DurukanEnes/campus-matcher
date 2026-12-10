"""Add messages.client_message_id for chat de-duplication (WBS-6.1)

Revision ID: d52b8e14f6a3
Revises: c41e9b2d7a10
Create Date: 2026-12-07 12:00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd52b8e14f6a3'
down_revision: str | Sequence[str] | None = 'c41e9b2d7a10'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Nullable: existing rows and server-created messages have no client id,
    # and NULLs do not collide in the unique constraint.
    op.add_column('messages', sa.Column('client_message_id', sa.String(length=64), nullable=True))
    op.create_unique_constraint(
        'uq_messages_chat_sender_client_message',
        'messages',
        ['chat_id', 'sender_id', 'client_message_id'],
    )
    op.create_index('ix_messages_chat_id_id', 'messages', ['chat_id', 'id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_messages_chat_id_id', table_name='messages')
    op.drop_constraint('uq_messages_chat_sender_client_message', 'messages', type_='unique')
    op.drop_column('messages', 'client_message_id')
