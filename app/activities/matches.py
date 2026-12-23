"""Cancellation of an accepted request, shared by the matching flows."""

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activities.service import ISTANBUL
from app.database.models import ActivityPost, Chat, JoinRequest, Match
from app.notifications.schemas import NotificationPayload
from app.notifications.service import send_to_user

logger = logging.getLogger(__name__)


class MatchError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code, self.code, self.message = status_code, code, message
        super().__init__(message)


def cancel_locked(db: Session, post: ActivityPost, match: Match, actor_id: int,
                  *, enforce_start: bool = True) -> tuple[int, dict[str, str]]:
    """Cancel while the caller holds the post lock; the caller commits."""
    request = db.scalar(select(JoinRequest).where(JoinRequest.id == match.join_request_id).with_for_update())
    if request is None or request.status != "ACCEPTED" or post.status != "MATCHED":
        raise MatchError(409, "MATCH_NOT_ACTIVE", "This match is no longer active.")
    if actor_id not in (post.owner_id, request.requester_id):
        raise MatchError(403, "MATCH_FORBIDDEN", "You are not a participant in this match.")
    if enforce_start and datetime.now(ISTANBUL) >= datetime.combine(post.planned_date, post.start_time, tzinfo=ISTANBUL):
        raise MatchError(409, "ACTIVITY_STARTED", "The match cannot be cancelled after the activity starts.")
    chat_id = db.scalar(select(Chat.id).where(Chat.join_request_id == request.id))
    recipient = request.requester_id if actor_id == post.owner_id else post.owner_id
    data = {"request_id": str(request.id), "activity_id": str(post.id), "status": "CANCELLED"}
    if chat_id is not None:
        data["chat_id"] = str(chat_id)
    request.status = "CANCELLED"
    request.responded_at = datetime.now(UTC)
    post.status = "OPEN"
    db.delete(match)
    return recipient, data


def cancel_or_clear(db: Session, post: ActivityPost, match: Match, actor_id: int) -> tuple[int, dict[str, str]] | None:
    """For deletions and suspensions, which must not fail: cancels the match at any time. A
    match whose request is no longer accepted is only removed, and None is returned: the
    other member already knows. The caller holds the post lock and commits."""
    try:
        return cancel_locked(db, post, match, actor_id, enforce_start=False)
    except MatchError as exc:
        if exc.code != "MATCH_NOT_ACTIVE":
            raise
        db.delete(match)
        if post.status == "MATCHED":
            post.status = "OPEN"
        return None


def notify_cancelled(db: Session, recipient: int, data: dict[str, str]) -> None:
    try:
        send_to_user(db, recipient, NotificationPayload(
            type="REQUEST_RESPONSE", title="Activity request update",
            body="Your match was cancelled.", data=data,
        ))
    except Exception:
        db.rollback()
        logger.exception("Match cancellation notification failed for user %s", recipient)
