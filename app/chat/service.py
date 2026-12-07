"""Chat persistence (WBS-6.1, FR-17, NFR-10)."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import Message


def save_message(
    db: Session,
    chat_id: int,
    sender_id: int,
    client_message_id: str,
    content: str,
) -> tuple[Message, bool]:
    """Stores a message once per (chat, sender, client_message_id).

    Returns (message, duplicate). The unique constraint decides, so two resends
    that race each other still produce one row. Raises IntegrityError when the
    insert fails for another reason (for example the chat was just deleted).
    """
    message = Message(
        chat_id=chat_id,
        sender_id=sender_id,
        client_message_id=client_message_id,
        content=content,
    )
    db.add(message)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.sender_id == sender_id,
                Message.client_message_id == client_message_id,
            )
        )
        if existing is None:
            raise
        return existing, True
    db.refresh(message)
    return message, False


def list_messages(
    db: Session,
    chat_id: int,
    after_id: int = 0,
    limit: int = 100,
) -> list[Message]:
    """Messages of a chat in sending order, after the given message id."""
    return list(
        db.scalars(
            select(Message)
            .where(Message.chat_id == chat_id, Message.id > after_id)
            .order_by(Message.id)
            .limit(limit)
        )
    )
