"""Read-only activity feed endpoints (WBS-5.1)."""

import base64
import json
from datetime import datetime, time
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import and_, exists, or_, select

from app.auth.dependencies import CurrentUser
from app.database.dependencies import DbSession
from app.database.models import ActivityPost, Block, Category, UserProfile, Venue

ISTANBUL = ZoneInfo("Europe/Istanbul")
FEED_PAGE_SIZE = 20

router = APIRouter(prefix="/activities", tags=["activities"])


class FeedItem(BaseModel):
    id: int
    owner_id: int
    owner_name: str | None
    category: str
    venue: str
    planned_date: str
    start_time: str
    end_time: str
    note: str | None


class FeedPage(BaseModel):
    items: list[FeedItem]
    next_cursor: str | None
    has_more: bool


def _validation_error(code: str, message: str) -> HTTPException:
    return HTTPException(status_code=422, detail={"code": code, "message": message})


def _encode_cursor(created_at: datetime, post_id: int) -> str:
    """Encode the stable sort position of the final post in a page."""
    payload = json.dumps(
        {"created_at": created_at.isoformat(), "id": post_id},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, int]:
    """Decode only cursors returned by this API; reject malformed values."""
    try:
        padding = "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(cursor + padding))
        created_at = datetime.fromisoformat(payload["created_at"])
        post_id = payload["id"]
        if isinstance(post_id, bool) or not isinstance(post_id, int) or post_id < 1:
            raise ValueError("cursor id is invalid")
    except (KeyError, TypeError, ValueError, UnicodeDecodeError) as exc:
        raise _validation_error("INVALID_CURSOR", "The cursor is not valid.") from exc
    return created_at, post_id


def _unexpired_post_filter(now: datetime):
    """Keep future posts and today's posts whose time window has not ended."""
    local_time = now.timetz().replace(tzinfo=None)
    return or_(
        ActivityPost.planned_date > now.date(),
        and_(
            ActivityPost.planned_date == now.date(),
            ActivityPost.end_time > local_time,
        ),
    )


def _blocked_between_members_filter(viewer_id: int):
    """A block in either direction hides the owner's posts (FR-20)."""
    return exists(
        select(1).where(
            or_(
                and_(
                    Block.blocker_id == viewer_id,
                    Block.blocked_id == ActivityPost.owner_id,
                ),
                and_(
                    Block.blocker_id == ActivityPost.owner_id,
                    Block.blocked_id == viewer_id,
                ),
            )
        )
    )


@router.get("", response_model=FeedPage)
def get_activity_feed(
    user: CurrentUser,
    db: DbSession,
    category: Annotated[str | None, Query(max_length=100)] = None,
    from_hour: Annotated[int | None, Query(alias="from", ge=0, le=23)] = None,
    to_hour: Annotated[int | None, Query(alias="to", ge=1, le=24)] = None,
    venue: Annotated[str | None, Query(max_length=150)] = None,
    cursor: Annotated[
        str | None,
        Query(
            description=(
                "Opaque cursor returned as next_cursor. It encodes the final "
                "item's created_at and id; pass it unchanged to load the next page."
            )
        ),
    ] = None,
) -> FeedPage:
    """Return a cursor-paginated feed of other members' available posts.

    Results are ordered by ``created_at DESC, id DESC``. Hour filters apply
    to a post's start time and use the half-open interval ``[from, to)``;
    ``to=24`` represents the end of the day. The cursor is opaque and remains
    stable even when several posts share the same creation time.
    """
    if from_hour is not None and to_hour is not None and from_hour >= to_hour:
        raise _validation_error(
            "INVALID_HOUR_RANGE", "The 'from' hour must be earlier than 'to'."
        )

    category_id = None
    if category is not None:
        category_id = db.scalar(select(Category.id).where(Category.name == category))
        if category_id is None:
            raise _validation_error("UNKNOWN_CATEGORY", "The category does not exist.")

    venue_id = None
    if venue is not None:
        venue_id = db.scalar(select(Venue.id).where(Venue.name == venue))
        if venue_id is None:
            raise _validation_error("UNKNOWN_VENUE", "The venue does not exist.")

    cursor_position = _decode_cursor(cursor) if cursor is not None else None

    now = datetime.now(ISTANBUL)
    statement = (
        select(
            ActivityPost,
            Category.name.label("category_name"),
            Venue.name.label("venue_name"),
            UserProfile.full_name.label("owner_name"),
        )
        .join(Category, Category.id == ActivityPost.category_id)
        .join(Venue, Venue.id == ActivityPost.venue_id)
        .outerjoin(UserProfile, UserProfile.user_id == ActivityPost.owner_id)
        .where(
            ActivityPost.status == "OPEN",
            ActivityPost.owner_id != user.id,
            _unexpired_post_filter(now),
            ~_blocked_between_members_filter(user.id),
        )
    )

    if category_id is not None:
        statement = statement.where(ActivityPost.category_id == category_id)
    if venue_id is not None:
        statement = statement.where(ActivityPost.venue_id == venue_id)
    if from_hour is not None:
        statement = statement.where(ActivityPost.start_time >= time(from_hour))
    if to_hour is not None and to_hour < 24:
        statement = statement.where(ActivityPost.start_time < time(to_hour))
    if cursor_position is not None:
        cursor_created_at, cursor_id = cursor_position
        statement = statement.where(
            or_(
                ActivityPost.created_at < cursor_created_at,
                and_(
                    ActivityPost.created_at == cursor_created_at,
                    ActivityPost.id < cursor_id,
                ),
            )
        )

    rows = db.execute(
        statement.order_by(ActivityPost.created_at.desc(), ActivityPost.id.desc())
        .limit(FEED_PAGE_SIZE + 1)
    ).all()
    has_more = len(rows) > FEED_PAGE_SIZE
    page_rows = rows[:FEED_PAGE_SIZE]
    next_cursor = (
        _encode_cursor(page_rows[-1][0].created_at, page_rows[-1][0].id)
        if has_more
        else None
    )

    return FeedPage(
        items=[
            FeedItem(
                id=activity.id,
                owner_id=activity.owner_id,
                owner_name=owner_name,
                category=category_name,
                venue=venue_name,
                planned_date=activity.planned_date.isoformat(),
                start_time=activity.start_time.isoformat(),
                end_time=activity.end_time.isoformat(),
                note=activity.note,
            )
            for activity, category_name, venue_name, owner_name in page_rows
        ],
        next_cursor=next_cursor,
        has_more=has_more,
    )
