"""Activity post rules and persistence (WBS-4.2, FR-06 to FR-08). FastAPI-free,
so the feed (WBS-5.1) and the join-request service (WBS-5.2) can reuse it."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.activities.schemas import ActivityCreate, ActivityOut, ActivityUpdate, VenueOut
from app.database.models import ActivityPost, Category, Match, User, Venue

OPEN = "OPEN"

# FR-06: the categories a member can post in.
POST_CATEGORIES = ("Library", "Gym", "Cafeteria")

# Turkey has had no daylight saving time since 2016, so a fixed offset is exact
# and needs no tz database in the container.
ISTANBUL = timezone(timedelta(hours=3))

_HALF_DAY_MINUTES = 12 * 60


class ActivityError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message


NOT_FOUND = (404, "POST_NOT_FOUND", "This post does not exist.")
POST_NOT_OPEN = (409, "POST_NOT_OPEN", "Only an open post can be changed or deleted.")
UNKNOWN_CATEGORY = (422, "UNKNOWN_CATEGORY", "Choose library, gym, or cafeteria as the category.")
UNKNOWN_VENUE = (422, "UNKNOWN_VENUE", "Choose a venue from the list.")
VENUE_CATEGORY_MISMATCH = (422, "VENUE_CATEGORY_MISMATCH", "This venue does not belong to the chosen category.")
PAST_WINDOW = (422, "PAST_WINDOW", "This time window has already passed. Choose a later time.")
START_IN_PAST = (422, "START_IN_PAST", "The start time has already passed. Choose a time from now on.")
INVALID_WINDOW = (422, "INVALID_WINDOW", "The end time must be after the start time.")
CROSSES_MIDNIGHT = (422, "CROSSES_MIDNIGHT", "The activity must end by 23:59 of the planned day.")
OVERLAPPING_POST = (409, "OVERLAPPING_POST", "You already have an open post in this time window.")


def now_local() -> datetime:
    return datetime.now(ISTANBUL)


def _minute(value: time) -> time:
    return value.replace(second=0, microsecond=0)


def _minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def validate_window(planned_date: date, start: time, end: time, now: datetime) -> None:
    """FR-07: reject a window that is over, starts in the past, has no length,
    or crosses midnight. All times are Istanbul time."""
    start, end = _minute(start), _minute(end)
    if end <= start:
        # An end "before" the start reads as an overnight plan when it would be at
        # most 12 hours long (22:00-01:00); otherwise it is a mistyped window.
        overnight = _minutes(end) + 24 * 60 - _minutes(start)
        if end < start and overnight <= _HALF_DAY_MINUTES:
            raise ActivityError(*CROSSES_MIDNIGHT)
        raise ActivityError(*INVALID_WINDOW)

    now = now.astimezone(ISTANBUL).replace(second=0, microsecond=0)
    if datetime.combine(planned_date, end, tzinfo=ISTANBUL) <= now:
        raise ActivityError(*PAST_WINDOW)
    if datetime.combine(planned_date, start, tzinfo=ISTANBUL) < now:
        raise ActivityError(*START_IN_PAST)


def windows_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """Windows that only touch (one ends when the other starts) do not overlap."""
    return start_a < end_b and start_b < end_a


def _lock_owner(db: Session, owner_id: int) -> None:
    """One member's posts are checked and saved one at a time until the commit;
    otherwise two requests at once would both pass the overlap check (FR-35).
    Taken before any post lock."""
    db.execute(select(User.id).where(User.id == owner_id).with_for_update(key_share=True))


def _check_no_overlap(
    db: Session,
    owner_id: int,
    planned_date: date,
    start: time,
    end: time,
    ignore_id: int | None = None,
) -> None:
    others = db.scalars(
        select(ActivityPost).where(
            ActivityPost.owner_id == owner_id,
            ActivityPost.planned_date == planned_date,
            ActivityPost.status == OPEN,
        )
    )
    for other in others:
        if other.id != ignore_id and windows_overlap(start, end, other.start_time, other.end_time):
            status_code, code, _ = OVERLAPPING_POST
            raise ActivityError(
                status_code,
                code,
                f"You already have an open post in this time window: post {other.id}, "
                f"{other.start_time:%H:%M}-{other.end_time:%H:%M}. Change the time or edit that post.",
            )


def _resolve_category_and_venue(db: Session, category_name: str, venue_id: int) -> tuple[Category, Venue]:
    category = None
    if category_name in POST_CATEGORIES:
        category = db.scalar(select(Category).where(Category.name == category_name))
    if category is None:
        raise ActivityError(*UNKNOWN_CATEGORY)
    venue = db.get(Venue, venue_id)
    if venue is None:
        raise ActivityError(*UNKNOWN_VENUE)
    if venue.category_id != category.id:
        raise ActivityError(*VENUE_CATEGORY_MISMATCH)
    return category, venue


def to_out(db: Session, post: ActivityPost) -> ActivityOut:
    category = db.get(Category, post.category_id)
    venue = db.get(Venue, post.venue_id)
    return ActivityOut(
        id=post.id,
        category=category.name,
        venue=VenueOut(id=venue.id, name=venue.name),
        planned_date=post.planned_date,
        start_time=post.start_time,
        end_time=post.end_time,
        note=post.note,
        status=post.status,
        created_at=post.created_at,
        updated_at=post.updated_at,
    )


def create_post(db: Session, owner: User, data: ActivityCreate) -> ActivityOut:
    category, venue = _resolve_category_and_venue(db, data.category, data.venue_id)
    start, end = _minute(data.start_time), _minute(data.end_time)
    validate_window(data.planned_date, start, end, now_local())
    _lock_owner(db, owner.id)
    _check_no_overlap(db, owner.id, data.planned_date, start, end)

    post = ActivityPost(
        owner_id=owner.id,
        category_id=category.id,
        venue_id=venue.id,
        planned_date=data.planned_date,
        start_time=start,
        end_time=end,
        note=data.note,
    )
    db.add(post)
    db.commit()
    return to_out(db, post)


def list_own_posts(db: Session, owner: User) -> list[ActivityOut]:
    posts = db.scalars(
        select(ActivityPost)
        .where(ActivityPost.owner_id == owner.id)
        .order_by(ActivityPost.planned_date, ActivityPost.start_time, ActivityPost.id)
    )
    return [to_out(db, post) for post in posts]


def _own_post(db: Session, owner: User, post_id: int) -> ActivityPost:
    post = db.get(ActivityPost, post_id)
    # Someone else's post answers like a missing one, so ids do not leak.
    if post is None or post.owner_id != owner.id:
        raise ActivityError(*NOT_FOUND)
    return post


def get_own_post(db: Session, owner: User, post_id: int) -> ActivityOut:
    return to_out(db, _own_post(db, owner, post_id))


def update_post(db: Session, owner: User, post_id: int, data: ActivityUpdate) -> ActivityOut:
    post = _own_post(db, owner, post_id)
    if post.status != OPEN:
        raise ActivityError(*POST_NOT_OPEN)
    _lock_owner(db, owner.id)
    # Read again under the lock: a request may have been accepted meanwhile.
    post = db.scalar(
        select(ActivityPost)
        .where(ActivityPost.id == post_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if post is None:
        raise ActivityError(*NOT_FOUND)
    if post.status != OPEN:
        raise ActivityError(*POST_NOT_OPEN)
    changed = data.model_fields_set

    category_name = data.category if "category" in changed else db.get(Category, post.category_id).name
    venue_id = data.venue_id if "venue_id" in changed else post.venue_id
    category, venue = _resolve_category_and_venue(db, category_name, venue_id)

    planned_date = data.planned_date if "planned_date" in changed else post.planned_date
    start = _minute(data.start_time) if "start_time" in changed else post.start_time
    end = _minute(data.end_time) if "end_time" in changed else post.end_time
    if changed & {"planned_date", "start_time", "end_time"}:
        # Only a changed window is checked against the clock, so the note of a
        # running activity can still be edited.
        validate_window(planned_date, start, end, now_local())
        _check_no_overlap(db, owner.id, planned_date, start, end, ignore_id=post.id)

    post.category_id = category.id
    post.venue_id = venue.id
    post.planned_date = planned_date
    post.start_time = start
    post.end_time = end
    if "note" in changed:
        post.note = data.note
    db.commit()
    return to_out(db, post)


def delete_post(db: Session, owner: User, post_id: int) -> None:
    """Delete the post and its data, notifying a matched member first."""
    from app.activities import matches
    from app.chat.live import chat_ids_of_post, push_chat_changes

    post = db.scalar(select(ActivityPost).where(ActivityPost.id == post_id).with_for_update())
    if post is None or post.owner_id != owner.id:
        raise ActivityError(*NOT_FOUND)
    chat_ids = chat_ids_of_post(db, post.id)
    notice = None
    match = db.scalar(select(Match).where(Match.activity_id == post.id).with_for_update())
    if match is not None:
        try:
            notice = matches.cancel_locked(db, post, match, owner.id, enforce_start=False)
        except matches.MatchError as exc:
            raise ActivityError(exc.status_code, exc.code, exc.message) from exc
        db.flush()
    db.delete(post)
    db.commit()
    push_chat_changes(db, chat_ids)
    if notice is not None:
        matches.notify_cancelled(db, *notice)
