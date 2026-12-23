"""Join-request and match endpoints (WBS-5.2)."""

import logging
from datetime import UTC, date, datetime, time

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.activities import matches
from app.activities.service import ISTANBUL
from app.auth.dependencies import CurrentUser, auth_exception
from app.auth.schemas import ErrorResponse
from app.chat.live import chat_ids_of_requests, push_chat_changes
from app.database.dependencies import DbSession
from app.database.models import (
    ActivityPost,
    Block,
    Category,
    Chat,
    JoinRequest,
    Match,
    Message,
    User,
    UserProfile,
    Venue,
)
from app.notifications.schemas import NotificationPayload
from app.notifications.service import send_to_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Join Requests"])

_errors = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


class JoinRequestCreate(BaseModel):
    request_message: str = Field(max_length=1000)

    @field_validator("request_message")
    @classmethod
    def request_message_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Request message must not be empty.")
        return value


class RequestActivityDetails(BaseModel):
    """The plan associated with a request, including after it leaves the feed."""

    id: int
    owner_id: int
    owner_name: str | None
    category: str
    venue: str
    planned_date: date
    start_time: time
    end_time: time


class JoinRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activity_id: int
    requester_id: int
    request_message: str
    status: str
    created_at: datetime
    responded_at: datetime | None
    chat_id: int | None = None
    match_id: int | None = None
    activity: RequestActivityDetails


class RequesterProfileResponse(BaseModel):
    full_name: str | None
    faculty: str | None
    department: str | None


class IncomingJoinRequestResponse(JoinRequestResponse):
    requester_profile: RequesterProfileResponse


class AcceptedJoinRequestResponse(BaseModel):
    message: str
    request_id: int
    match_id: int
    chat_id: int


class RejectedJoinRequestResponse(BaseModel):
    message: str
    request_id: int


def _now() -> datetime:
    return datetime.now(UTC)


def _activity_details(activity: ActivityPost, category: str, venue: str, owner_name: str | None) -> RequestActivityDetails:
    return RequestActivityDetails(
        id=activity.id, owner_id=activity.owner_id, owner_name=owner_name,
        category=category, venue=venue, planned_date=activity.planned_date,
        start_time=activity.start_time, end_time=activity.end_time,
    )


def _load_activity_details(db: Session, activity: ActivityPost) -> RequestActivityDetails:
    category, venue, owner_name = db.execute(
        select(Category.name, Venue.name, UserProfile.full_name)
        .select_from(ActivityPost)
        .join(Category, Category.id == ActivityPost.category_id)
        .join(Venue, Venue.id == ActivityPost.venue_id)
        .outerjoin(UserProfile, UserProfile.user_id == ActivityPost.owner_id)
        .where(ActivityPost.id == activity.id)
    ).one()
    return _activity_details(activity, category, venue, owner_name)


def _has_ended(activity: ActivityPost) -> bool:
    return _now() >= datetime.combine(activity.planned_date, activity.end_time, tzinfo=ISTANBUL)


def _response(request: JoinRequest, chat_id: int | None, activity: RequestActivityDetails,
              match_id: int | None = None) -> JoinRequestResponse:
    return JoinRequestResponse(
        id=request.id, activity_id=request.activity_id, requester_id=request.requester_id,
        request_message=request.request_message, status=request.status, created_at=request.created_at,
        responded_at=request.responded_at, chat_id=chat_id, match_id=match_id, activity=activity,
    )


def _error(status_code: int, code: str, message: str) -> HTTPException:
    """Use the same structured error body as the authentication endpoints."""
    return auth_exception(status_code, code, message)


def _ensure_not_blocked(db: Session, first_user_id: int, second_user_id: int) -> None:
    blocked = db.scalar(
        select(Block.blocker_id).where(
            ((Block.blocker_id == first_user_id) & (Block.blocked_id == second_user_id))
            | ((Block.blocker_id == second_user_id) & (Block.blocked_id == first_user_id))
        )
    )
    if blocked is not None:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "JOIN_REQUEST_NOT_ALLOWED",
            "You cannot send or respond to a request involving a blocked member.",
        )


def _notify_safely(db: Session, user_id: int, payload: NotificationPayload) -> None:
    """Notifications run after a committed business transaction and are best effort."""
    try:
        send_to_user(db, user_id, payload)
    except Exception:
        db.rollback()
        logger.exception("Notification delivery failed for user %s", user_id)


def _load_pending_request_for_owner(
    request_id: int,
    current_user: User,
    db: Session,
) -> tuple[JoinRequest, ActivityPost]:
    """Lock an activity before any of its requests to serialize decisions.

    All state-changing request endpoints use this order. It prevents two
    decisions for requests on the same activity from deadlocking or producing
    two matches when PostgreSQL row locking is in effect.
    """
    activity_id = db.scalar(
        select(JoinRequest.activity_id).where(JoinRequest.id == request_id)
    )
    if activity_id is None:
        raise _error(status.HTTP_404_NOT_FOUND, "REQUEST_NOT_FOUND", "Request not found.")

    activity = db.scalar(
        select(ActivityPost)
        .where(ActivityPost.id == activity_id)
        .with_for_update()
    )
    if activity is None:
        raise _error(status.HTTP_404_NOT_FOUND, "ACTIVITY_NOT_FOUND", "Activity not found.")

    request = db.scalar(
        select(JoinRequest)
        .where(JoinRequest.id == request_id)
        .with_for_update()
    )
    if request is None:
        raise _error(status.HTTP_404_NOT_FOUND, "REQUEST_NOT_FOUND", "Request not found.")

    if activity.owner_id != current_user.id:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "NOT_ACTIVITY_OWNER",
            "Only the activity owner can respond to this request.",
        )
    if request.status != "PENDING":
        raise _error(
            status.HTTP_409_CONFLICT,
            "REQUEST_NOT_PENDING",
            "This request has already been processed.",
        )
    if activity.status != "OPEN":
        raise _error(
            status.HTTP_409_CONFLICT,
            "ACTIVITY_NOT_OPEN",
            "This activity is no longer open for requests.",
        )

    _ensure_not_blocked(db, current_user.id, request.requester_id)

    requester = db.get(User, request.requester_id)
    if requester is None or requester.status != "ACTIVE":
        raise _error(
            status.HTTP_409_CONFLICT,
            "REQUESTER_NOT_ACTIVE",
            "The requester no longer has an active account.",
        )

    return request, activity


@router.post(
    "/activities/{activity_id}/requests",
    response_model=JoinRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses=_errors,
)
def create_join_request(
    activity_id: int,
    body: JoinRequestCreate,
    current_user: CurrentUser,
    db: DbSession,
) -> JoinRequestResponse:
    # Every operation that changes an activity starts by locking it. This also
    # serializes duplicate-request checks with an accept/reject decision.
    activity = db.scalar(
        select(ActivityPost)
        .where(ActivityPost.id == activity_id)
        .with_for_update()
    )
    if activity is None:
        raise _error(status.HTTP_404_NOT_FOUND, "ACTIVITY_NOT_FOUND", "Activity not found.")
    if activity.owner_id == current_user.id:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "CANNOT_REQUEST_OWN_ACTIVITY",
            "You cannot request to join your own activity.",
        )
    if activity.status != "OPEN":
        raise _error(
            status.HTTP_409_CONFLICT,
            "ACTIVITY_NOT_OPEN",
            "This activity is no longer open for requests.",
        )
    # The feed hides a post once its window has ended (FR-10); an app that still shows it
    # must not be able to join it either.
    if _has_ended(activity):
        raise _error(
            status.HTTP_409_CONFLICT,
            "ACTIVITY_NOT_OPEN",
            "This activity has already ended.",
        )

    _ensure_not_blocked(db, current_user.id, activity.owner_id)

    existing_request = db.scalar(
        select(JoinRequest.id).where(
            JoinRequest.activity_id == activity_id,
            JoinRequest.requester_id == current_user.id,
            JoinRequest.status == "PENDING",
        )
    )
    if existing_request is not None:
        raise _error(
            status.HTTP_409_CONFLICT,
            "REQUEST_ALREADY_EXISTS",
            "You have already sent a request for this activity.",
        )

    request = JoinRequest(
        activity_id=activity_id,
        requester_id=current_user.id,
        request_message=body.request_message,
        status="PENDING",
    )
    db.add(request)
    try:
        db.flush()
        chat = Chat(join_request_id=request.id)
        db.add(chat)
        db.flush()
        db.add(Message(chat_id=chat.id, sender_id=current_user.id, content=request.request_message))
        request_out = _response(request, chat.id, _load_activity_details(db, activity))
        owner_id = activity.owner_id
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _error(
            status.HTTP_409_CONFLICT,
            "REQUEST_ALREADY_EXISTS",
            "You have already sent a request for this activity.",
        ) from exc

    _notify_safely(
        db,
        owner_id,
        NotificationPayload(
            type="JOIN_REQUEST",
            title="New join request",
            body="Someone sent you a request to join your activity.",
            data={"activity_id": str(activity_id), "request_id": str(request_out.id), "chat_id": str(request_out.chat_id)},
        ),
    )
    return request_out


@router.get("/requests/sent", response_model=list[JoinRequestResponse], responses=_errors)
def get_sent_requests(current_user: CurrentUser, db: DbSession) -> list[JoinRequestResponse]:
    rows = db.execute(
        select(JoinRequest, Chat.id, Match.id, ActivityPost, Category.name, Venue.name, UserProfile.full_name)
        .join(ActivityPost, ActivityPost.id == JoinRequest.activity_id)
        .join(Category, Category.id == ActivityPost.category_id)
        .join(Venue, Venue.id == ActivityPost.venue_id)
        .outerjoin(UserProfile, UserProfile.user_id == ActivityPost.owner_id)
        .outerjoin(Chat, Chat.join_request_id == JoinRequest.id)
        .outerjoin(Match, Match.join_request_id == JoinRequest.id)
        .where(JoinRequest.requester_id == current_user.id)
        .order_by(JoinRequest.created_at.desc(), JoinRequest.id.desc())
    ).all()
    return [
        _response(request, chat_id, _activity_details(activity, category, venue, owner_name), match_id)
        for request, chat_id, match_id, activity, category, venue, owner_name in rows
    ]


@router.delete("/requests/{request_id}", status_code=204, responses=_errors)
def withdraw_request(request_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    activity_id = db.scalar(select(JoinRequest.activity_id).where(JoinRequest.id == request_id))
    if activity_id is None:
        raise _error(404, "REQUEST_NOT_FOUND", "Request not found.")
    db.scalar(select(ActivityPost).where(ActivityPost.id == activity_id).with_for_update())
    request = db.scalar(select(JoinRequest).where(JoinRequest.id == request_id).with_for_update())
    if request is None or request.requester_id != current_user.id:
        raise _error(404, "REQUEST_NOT_FOUND", "Request not found.")
    if request.status != "PENDING":
        raise _error(409, "REQUEST_NOT_PENDING", "Only pending requests can be withdrawn.")
    chat_ids = chat_ids_of_requests(db, [request.id])
    db.delete(request)
    db.commit()
    push_chat_changes(db, chat_ids)
    return Response(status_code=204)


@router.post("/matches/{match_id}/cancel", status_code=204, responses=_errors)
def cancel_match(match_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    activity_id = db.scalar(select(Match.activity_id).where(Match.id == match_id))
    if activity_id is None:
        raise _error(404, "MATCH_NOT_FOUND", "Match not found.")
    post = db.scalar(select(ActivityPost).where(ActivityPost.id == activity_id).with_for_update())
    match = db.scalar(select(Match).where(Match.id == match_id).with_for_update())
    if post is None or match is None:
        raise _error(404, "MATCH_NOT_FOUND", "Match not found.")
    try:
        recipient, data = matches.cancel_locked(db, post, match, current_user.id)
    except matches.MatchError as exc:
        raise _error(exc.status_code, exc.code, exc.message) from exc
    db.commit()
    if "chat_id" in data:
        push_chat_changes(db, [int(data["chat_id"])])
    matches.notify_cancelled(db, recipient, data)
    return Response(status_code=204)


def _incoming_response(
    request: JoinRequest,
    profile: UserProfile | None,
    chat_id: int | None,
    match_id: int | None,
    activity: RequestActivityDetails,
) -> IncomingJoinRequestResponse:
    return IncomingJoinRequestResponse(
        id=request.id,
        activity_id=request.activity_id,
        requester_id=request.requester_id,
        request_message=request.request_message,
        status=request.status,
        created_at=request.created_at,
        responded_at=request.responded_at,
        chat_id=chat_id,
        match_id=match_id,
        activity=activity,
        requester_profile=RequesterProfileResponse(
            full_name=profile.full_name if profile else None,
            faculty=profile.faculty if profile else None,
            department=profile.department if profile else None,
        ),
    )


@router.get("/requests/incoming", response_model=list[IncomingJoinRequestResponse], responses=_errors)
def get_all_incoming_requests(current_user: CurrentUser, db: DbSession) -> list[IncomingJoinRequestResponse]:
    """The requests for every post of the member in one answer (FR-14): posts by date and
    start time as in GET /activities/mine, and the newest request of a post first."""
    owner = current_user.display_name
    rows = db.execute(
        select(JoinRequest, UserProfile, Chat.id, Match.id, ActivityPost, Category.name, Venue.name)
        .join(ActivityPost, ActivityPost.id == JoinRequest.activity_id)
        .join(Category, Category.id == ActivityPost.category_id)
        .join(Venue, Venue.id == ActivityPost.venue_id)
        .outerjoin(UserProfile, UserProfile.user_id == JoinRequest.requester_id)
        .outerjoin(Chat, Chat.join_request_id == JoinRequest.id)
        .outerjoin(Match, Match.join_request_id == JoinRequest.id)
        .where(ActivityPost.owner_id == current_user.id)
        .order_by(
            ActivityPost.planned_date,
            ActivityPost.start_time,
            ActivityPost.id,
            JoinRequest.created_at.desc(),
            JoinRequest.id.desc(),
        )
    ).all()
    return [
        _incoming_response(
            request, profile, chat_id, match_id, _activity_details(activity, category, venue, owner)
        )
        for request, profile, chat_id, match_id, activity, category, venue in rows
    ]


@router.get(
    "/activities/{activity_id}/requests",
    response_model=list[IncomingJoinRequestResponse],
    responses=_errors,
)
def get_incoming_requests(
    activity_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> list[IncomingJoinRequestResponse]:
    activity = db.get(ActivityPost, activity_id)
    if activity is None:
        raise _error(status.HTTP_404_NOT_FOUND, "ACTIVITY_NOT_FOUND", "Activity not found.")
    if activity.owner_id != current_user.id:
        raise _error(
            status.HTTP_403_FORBIDDEN,
            "NOT_ACTIVITY_OWNER",
            "Only the activity owner can view incoming requests.",
        )

    activity_details = _load_activity_details(db, activity)

    rows = db.execute(
        select(JoinRequest, UserProfile, Chat.id, Match.id)
        .outerjoin(UserProfile, UserProfile.user_id == JoinRequest.requester_id)
        .outerjoin(Chat, Chat.join_request_id == JoinRequest.id)
        .outerjoin(Match, Match.join_request_id == JoinRequest.id)
        .where(JoinRequest.activity_id == activity_id)
        .order_by(JoinRequest.created_at.desc())
    ).all()

    return [
        _incoming_response(request, profile, chat_id, match_id, activity_details)
        for request, profile, chat_id, match_id in rows
    ]


@router.post(
    "/requests/{request_id}/accept",
    response_model=AcceptedJoinRequestResponse,
    responses=_errors,
)
def accept_join_request(
    request_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> AcceptedJoinRequestResponse:
    request, activity = _load_pending_request_for_owner(request_id, current_user, db)
    # A match for a plan that is over helps nobody and could not be cancelled (FR-27).
    if _has_ended(activity):
        raise _error(
            status.HTTP_409_CONFLICT,
            "ACTIVITY_NOT_OPEN",
            "This activity has already ended.",
        )
    now = _now()

    # Lock every pending request only after the activity lock. The selected
    # request is included, and no other request can become pending meanwhile.
    pending_requests = list(
        db.scalars(
            select(JoinRequest)
            .where(
                JoinRequest.activity_id == activity.id,
                JoinRequest.status == "PENDING",
            )
            .with_for_update()
        )
    )

    notifications: list[tuple[int, int, str]] = []
    for pending_request in pending_requests:
        if pending_request.id == request.id:
            pending_request.status = "ACCEPTED"
            outcome = "ACCEPTED"
        else:
            pending_request.status = "REJECTED"
            outcome = "REJECTED"
        pending_request.responded_at = now
        notifications.append((pending_request.requester_id, pending_request.id, outcome))

    declined_ids = [item.id for item in pending_requests if item.id != request.id]
    activity.status = "MATCHED"
    match = Match(activity_id=activity.id, join_request_id=request.id)
    db.add(match)

    try:
        db.flush()
        chat = db.scalar(select(Chat).where(Chat.join_request_id == request.id))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _error(
            status.HTTP_409_CONFLICT,
            "MATCH_CREATION_CONFLICT",
            "The activity was matched by another request.",
        ) from exc
    # The other requests were declined: their chats became read-only.
    push_chat_changes(db, chat_ids_of_requests(db, declined_ids))

    for requester_id, pending_request_id, outcome in notifications:
        notified_chat_id = db.scalar(select(Chat.id).where(Chat.join_request_id == pending_request_id))
        _notify_safely(
            db,
            requester_id,
            NotificationPayload(
                type="REQUEST_RESPONSE",
                title="Activity request update",
                body=(
                    "Your request was accepted."
                    if outcome == "ACCEPTED"
                    else "The activity was matched with another member."
                ),
                data={
                    "request_id": str(pending_request_id),
                    "activity_id": str(activity.id),
                    "status": outcome,
                    **({"chat_id": str(notified_chat_id)} if notified_chat_id is not None else {}),
                },
            ),
        )

    return AcceptedJoinRequestResponse(
        message="REQUEST_ACCEPTED",
        request_id=request.id,
        match_id=match.id,
        chat_id=chat.id,
    )


@router.post(
    "/requests/{request_id}/reject",
    response_model=RejectedJoinRequestResponse,
    responses=_errors,
)
def reject_join_request(
    request_id: int,
    current_user: CurrentUser,
    db: DbSession,
) -> RejectedJoinRequestResponse:
    request, activity = _load_pending_request_for_owner(request_id, current_user, db)
    request.status = "REJECTED"
    request.responded_at = _now()
    db.commit()

    chat_id = db.scalar(select(Chat.id).where(Chat.join_request_id == request.id))
    if chat_id is not None:
        push_chat_changes(db, [chat_id])
    _notify_safely(
        db,
        request.requester_id,
        NotificationPayload(
            type="REQUEST_RESPONSE",
            title="Activity request update",
            body="Your request was declined.",
            data={
                "request_id": str(request.id),
                "activity_id": str(activity.id),
                "status": "REJECTED",
                **({"chat_id": str(chat_id)} if chat_id is not None else {}),
            },
        ),
    )
    return RejectedJoinRequestResponse(message="REQUEST_REJECTED", request_id=request.id)
