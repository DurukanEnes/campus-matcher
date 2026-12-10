"""Authorization of the chat service (WBS-6.1, NFR-04, FR-16, FR-20, FR-23, FR-27).

The chat service asks one question, `resolve_chat_access`, on connect, before every
message, and for the message history. A chat exists only for a successful match
(`Chat.match_id` is required and the chat is created when the owner accepts a
join request), and this module decides what each member may still do in it.

Rules, in this order:
 1. no chat (or no match behind it): None.
 2. not the post owner or the requester: no access (NOT_A_PARTICIPANT).
 3. the member's account is not active: no access (ACCOUNT_NOT_ACTIVE). A suspension
    that has run out counts as ended, as at login (auth.service).
 4. a block between the two members: no access (BLOCKED).
 5. the request is not ACCEPTED or the post is not MATCHED (a cancelled match):
    read-only (MATCH_NOT_ACTIVE).
 6. the other member's account is not active: read-only (PARTNER_NOT_ACTIVE).
 7. otherwise: read and write.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import ActivityPost, Chat, JoinRequest, Match, User
from app.moderation.service import is_blocked_between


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


def _is_active(user: User | None, now: datetime) -> bool:
    """ACTIVE, or SUSPENDED with an end time that has passed (like auth.service)."""
    if user is None:
        return False
    if user.status == "ACTIVE":
        return True
    ends = user.suspended_until
    if user.status == "SUSPENDED" and ends is not None:
        return (ends if ends.tzinfo else ends.replace(tzinfo=UTC)) <= now
    return False


def resolve_chat_access(db: Session, chat_id: int, user_id: int) -> ChatAccess | None:
    """None when the chat does not exist; otherwise what the user may do in it."""
    row = db.execute(
        select(ActivityPost, JoinRequest)
        .select_from(Chat)
        .join(Match, Chat.match_id == Match.id)
        .join(ActivityPost, Match.activity_id == ActivityPost.id)
        .join(JoinRequest, Match.join_request_id == JoinRequest.id)
        .where(Chat.id == chat_id)
    ).first()
    if row is None:
        return None
    post, request = row
    owner_id, requester_id = post.owner_id, request.requester_id

    if user_id not in (owner_id, requester_id):
        return ChatAccess(can_read=False, can_write=False, reason_code="NOT_A_PARTICIPANT")
    now = datetime.now(UTC)
    if not _is_active(db.get(User, user_id), now):
        return ChatAccess(can_read=False, can_write=False, reason_code="ACCOUNT_NOT_ACTIVE")
    partner_id = requester_id if user_id == owner_id else owner_id
    if is_blocked_between(db, user_id, partner_id):
        return ChatAccess(can_read=False, can_write=False, reason_code="BLOCKED")
    if request.status != "ACCEPTED" or post.status != "MATCHED":
        return ChatAccess(can_read=True, can_write=False, reason_code="MATCH_NOT_ACTIVE")
    if not _is_active(db.get(User, partner_id), now):
        return ChatAccess(can_read=True, can_write=False, reason_code="PARTNER_NOT_ACTIVE")
    return ChatAccess(can_read=True, can_write=True)
