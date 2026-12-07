"""Authorization seam of the chat service (WBS-6.1, NFR-04).

The chat service asks one question, `resolve_chat_access`, on connect and before
every message. The business rules behind it (read-only chats after a cancelled
match, blocked or suspended members, and so on) belong to "Connects chat access
rules to join requests and matches" (Mohammed Alashi): replace or extend the body
of `resolve_chat_access`; nothing else in `app/chat` has to change.

The baseline below only answers who the two members of a chat are.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import ActivityPost, Chat, JoinRequest, Match, User


@dataclass(frozen=True)
class ChatAccess:
    can_read: bool
    can_write: bool
    reason_code: str | None = None


def get_chat_participants(db: Session, chat_id: int) -> tuple[int, int] | None:
    """(post owner id, requester id) of the chat's match, or None if no such chat."""
    row = db.execute(
        select(ActivityPost.owner_id, JoinRequest.requester_id)
        .select_from(Chat)
        .join(Match, Chat.match_id == Match.id)
        .join(ActivityPost, Match.activity_id == ActivityPost.id)
        .join(JoinRequest, Match.join_request_id == JoinRequest.id)
        .where(Chat.id == chat_id)
    ).first()
    return None if row is None else (row[0], row[1])


def resolve_chat_access(db: Session, chat_id: int, user_id: int) -> ChatAccess | None:
    """None when the chat does not exist; otherwise what the user may do in it."""
    participants = get_chat_participants(db, chat_id)
    if participants is None:
        return None
    if user_id not in participants:
        return ChatAccess(can_read=False, can_write=False, reason_code="NOT_A_PARTICIPANT")
    user = db.get(User, user_id)
    if user is None or user.status != "ACTIVE":
        return ChatAccess(can_read=False, can_write=False, reason_code="ACCOUNT_NOT_ACTIVE")
    return ChatAccess(can_read=True, can_write=True)
