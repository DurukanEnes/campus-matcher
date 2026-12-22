"""Tells open chat screens about changes made outside the chat (WBS-6.1, FR-16, FR-20).

A cancelled match, a declined or withdrawn request, a deleted post or account, a block,
or a suspension changes what the members may do in a chat. Without this, an open chat
screen learned it only when the member tried to send a message, and that message was lost.

Usage, in the code that makes the change:

    chat_ids = chat_ids_of_post(db, post.id)   # before the change: deleted chats are gone after
    ... change and commit ...
    push_chat_changes(db, chat_ids)            # after the commit

Each open connection of those chats is checked again with the chat rules (app/chat/access.py):
a chat the member can only read gets {"type": "chat_read_only"}, a chat they can no longer
read is closed with CLOSE_FORBIDDEN, and a chat that is gone with CLOSE_CHAT_NOT_FOUND.
"""

import logging
from collections.abc import Iterable

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.chat.manager import AccessChange, chat_manager
from app.chat.schemas import CLOSE_CHAT_NOT_FOUND, CLOSE_FORBIDDEN
from app.database.models import ActivityPost, Chat, JoinRequest

logger = logging.getLogger(__name__)


def chat_ids_of_requests(db: Session, request_ids: Iterable[int]) -> list[int]:
    ids = list(request_ids)
    if not ids:
        return []
    return list(db.scalars(select(Chat.id).where(Chat.join_request_id.in_(ids))))


def chat_ids_of_post(db: Session, post_id: int) -> list[int]:
    return list(
        db.scalars(
            select(Chat.id)
            .join(JoinRequest, Chat.join_request_id == JoinRequest.id)
            .where(JoinRequest.activity_id == post_id)
        )
    )


def chat_ids_of_member(db: Session, user_id: int) -> list[int]:
    """Every chat the member takes part in, as post owner or as requester."""
    return list(
        db.scalars(
            select(Chat.id)
            .join(JoinRequest, Chat.join_request_id == JoinRequest.id)
            .join(ActivityPost, JoinRequest.activity_id == ActivityPost.id)
            .where(or_(ActivityPost.owner_id == user_id, JoinRequest.requester_id == user_id))
        )
    )


def push_chat_changes(db: Session, chat_ids: Iterable[int]) -> None:
    """Call after the commit. Never raises: the change itself has already succeeded."""
    try:
        open_ids = sorted({chat_id for chat_id in chat_ids if chat_manager.has_room(chat_id)})
        if not open_ids:
            return
        # Imported here: the chat rules import the moderation service, which uses this module.
        from app.chat.access import resolve_chat_access

        changes: list[AccessChange] = []
        for chat_id in open_ids:
            for websocket, user_id in chat_manager.members(chat_id):
                access = resolve_chat_access(db, chat_id, user_id)
                if access is None:
                    changes.append((chat_id, websocket, CLOSE_CHAT_NOT_FOUND))
                elif not access.can_read:
                    changes.append((chat_id, websocket, CLOSE_FORBIDDEN))
                elif not access.can_write:
                    changes.append((chat_id, websocket, None))
        chat_manager.apply_access_changes_threadsafe(changes)
    except Exception:
        logger.exception("Could not tell the open chats %s about a change", list(chat_ids))
