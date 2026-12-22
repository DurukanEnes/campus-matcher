"""Block, report, and suspension logic (WBS-8.1, FR-20 to FR-23, FR-30). FastAPI-free.

Other services check blocks with `is_blocked_between` or `blocked_pair_filter`.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.activities import matches
from app.auth import service as auth_service
from app.auth.service import ACTIVE, SUSPENDED, AuthError, counts_as_active
from app.chat.live import chat_ids_of_member, chat_ids_of_requests, push_chat_changes
from app.database.models import (
    ActivityPost,
    Block,
    Category,
    Chat,
    JoinRequest,
    Match,
    Message,
    Report,
    User,
    Venue,
)
from app.moderation.schemas import (
    BlockedMemberOut,
    EarlierReportOut,
    EvidenceMessageOut,
    EvidenceProfileOut,
    MemberSummary,
    ReportDetailOut,
    ReportedMemberOut,
    ReportedPostOut,
    ReportEvidenceOut,
    ReportOut,
    ReportRequest,
    SuspensionOut,
)
from app.notifications.schemas import NotificationPayload
from app.notifications.service import send_to_user
from app.profiles.service import profile_view

logger = logging.getLogger(__name__)

OPEN_REPORT = ("PENDING", "REVIEWING")
# Report evidence (FR-29) is deleted when the report is handled, and at the latest this
# long after the report was submitted (NFR-12).
EVIDENCE_RETENTION = timedelta(days=7)
SUSPENSION_LENGTH = {"1_DAY": timedelta(days=1), "7_DAYS": timedelta(days=7), "PERMANENT": None}

USER_NOT_FOUND = (404, "USER_NOT_FOUND", "This member was not found.")
POST_NOT_FOUND = (404, "POST_NOT_FOUND", "This activity was not found.")
REPORT_NOT_FOUND = (404, "REPORT_NOT_FOUND", "This report was not found.")
CANNOT_BLOCK_SELF = (400, "CANNOT_BLOCK_SELF", "You cannot block yourself.")
CANNOT_REPORT_SELF = (400, "CANNOT_REPORT_SELF", "You cannot report yourself.")
POST_OWNER_MISMATCH = (400, "POST_OWNER_MISMATCH", "The post does not belong to this member.")
REPORT_ALREADY_HANDLED = (409, "REPORT_ALREADY_HANDLED", "This report has already been handled.")
CANNOT_SUSPEND_ADMIN = (400, "CANNOT_SUSPEND_ADMIN", "Administrators cannot be suspended.")
NOT_SUSPENDED = (409, "NOT_SUSPENDED", "This account is not suspended.")


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def _aware(moment: datetime) -> datetime:
    """SQLite returns naive datetimes; the application stores UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _notify(db: Session, user_id: int, payload: NotificationPayload) -> None:
    """Best effort, after the change is committed."""
    try:
        send_to_user(db, user_id, payload)
    except Exception:
        logger.exception("Notification delivery failed for user %s", user_id)


# --- Block check for other services (FR-20) -------------------------------------------


def blocked_pair_filter(first_id, second_id):
    """SQL condition: a block exists in either direction between the two ids
    (columns or values), e.g. for the feed: blocked_pair_filter(viewer_id, ActivityPost.owner_id)."""
    return (
        select(Block.blocker_id)
        .where(
            or_(
                and_(Block.blocker_id == first_id, Block.blocked_id == second_id),
                and_(Block.blocker_id == second_id, Block.blocked_id == first_id),
            )
        )
        .exists()
    )


def is_blocked_between(db: Session, first_id: int, second_id: int) -> bool:
    return bool(db.scalar(select(blocked_pair_filter(first_id, second_id))))


def has_blocked(db: Session, blocker_id: int, blocked_id: int) -> bool:
    return db.get(Block, (blocker_id, blocked_id)) is not None


# --- Blocks (FR-20, FR-30) -------------------------------------------------------------


def _requests_between(first_id: int, second_id: int):
    """Join requests where one member asked to join the other's post."""
    return (
        select(JoinRequest, ActivityPost)
        .join(ActivityPost, ActivityPost.id == JoinRequest.activity_id)
        .where(
            or_(
                and_(JoinRequest.requester_id == first_id, ActivityPost.owner_id == second_id),
                and_(JoinRequest.requester_id == second_id, ActivityPost.owner_id == first_id),
            )
        )
        .order_by(JoinRequest.id)
    )


def _delete_match(db: Session, match: Match) -> None:
    chat_ids = select(Chat.id).where(Chat.join_request_id == match.join_request_id)
    db.execute(delete(Message).where(Message.chat_id.in_(chat_ids)))
    db.execute(delete(Chat).where(Chat.join_request_id == match.join_request_id))
    db.delete(match)


def block(db: Session, blocker: User, blocked_id: int, now: datetime | None = None) -> bool:
    """Blocks a member. At the moment of the block, pending requests between
    the two are declined, and a match between them is cancelled: the request is
    CANCELLED, the match and its chat are deleted, and the post is open again.
    The blocked member is not told about the block; they only see a declined
    request or a cancelled match. Returns False if the block already existed."""
    now = _now(now)
    if blocked_id == blocker.id:
        raise AuthError(*CANNOT_BLOCK_SELF)
    if db.get(User, blocked_id) is None:
        raise AuthError(*USER_NOT_FOUND)
    if has_blocked(db, blocker.id, blocked_id):
        return False

    db.add(Block(blocker_id=blocker.id, blocked_id=blocked_id, created_at=now))
    try:
        db.flush()
    except IntegrityError:  # the same block was sent twice at once
        db.rollback()
        return False
    # Requests are sent, answered, and cancelled under the lock of their post, so the
    # requests read below cannot change (e.g. be accepted) before this commit.
    db.execute(
        select(ActivityPost.id)
        .where(ActivityPost.owner_id.in_((blocker.id, blocked_id)))
        .order_by(ActivityPost.id)
        .with_for_update()
    ).all()
    notices = []
    between = db.execute(_requests_between(blocker.id, blocked_id)).all()
    chat_ids_between = chat_ids_of_requests(db, [request.id for request, _ in between])
    for request, post in between:
        chat_ids = select(Chat.id).where(Chat.join_request_id == request.id)
        db.execute(delete(Message).where(Message.chat_id.in_(chat_ids)))
        db.execute(delete(Chat).where(Chat.join_request_id == request.id))
        if request.status == "PENDING":
            request.status = "REJECTED"
            request.responded_at = now
            if request.requester_id == blocked_id:
                notices.append((request, post, "REJECTED"))
        elif request.status == "ACCEPTED":
            match = db.scalars(select(Match).where(Match.join_request_id == request.id)).one_or_none()
            if match is not None:
                _delete_match(db, match)
            request.status = "CANCELLED"
            request.responded_at = now
            if post.status == "MATCHED":
                post.status = "OPEN"
            notices.append((request, post, "CANCELLED"))
    try:
        db.commit()
    except IntegrityError:  # the same block was sent twice at once
        db.rollback()
        return False
    push_chat_changes(db, chat_ids_between)

    for request, post, outcome in notices:
        body = "Your request was declined." if outcome == "REJECTED" else "Your match was cancelled."
        _notify(
            db,
            blocked_id,
            NotificationPayload(
                type="REQUEST_RESPONSE",
                title="Activity request update",
                body=body,
                data={"request_id": str(request.id), "activity_id": str(post.id), "status": outcome},
            ),
        )
    return True


def unblock(db: Session, blocker: User, blocked_id: int) -> None:
    """FR-30. Requests and chats deleted by the block are not restored."""
    db.execute(delete(Block).where(Block.blocker_id == blocker.id, Block.blocked_id == blocked_id))
    db.commit()


def blocked_members(db: Session, blocker: User) -> list[BlockedMemberOut]:
    rows = db.execute(
        select(Block, User)
        .join(User, User.id == Block.blocked_id)
        .where(Block.blocker_id == blocker.id)
        .order_by(Block.created_at.desc())
    ).all()
    return [
        BlockedMemberOut(user_id=user.id, display_name=user.display_name, blocked_at=block_row.created_at)
        for block_row, user in rows
    ]


# --- Reports (FR-21) --------------------------------------------------------------------


def _messages_between(db: Session, first_id: int, second_id: int) -> list[EvidenceMessageOut]:
    """Messages from all request chats between two members, oldest first."""
    rows = db.scalars(
        select(Message)
        .join(Chat, Chat.id == Message.chat_id)
        .join(JoinRequest, JoinRequest.id == Chat.join_request_id)
        .join(ActivityPost, ActivityPost.id == JoinRequest.activity_id)
        .where(
            or_(
                and_(JoinRequest.requester_id == first_id, ActivityPost.owner_id == second_id),
                and_(JoinRequest.requester_id == second_id, ActivityPost.owner_id == first_id),
            )
        )
        .order_by(Message.created_at, Message.id)
    )
    return [
        EvidenceMessageOut(sender_id=m.sender_id, content=m.content, sent_at=m.created_at) for m in rows
    ]


def _build_evidence(
    db: Session, reporter_id: int, reported: User, post_id: int | None
) -> ReportEvidenceOut:
    """FR-29: a self-contained copy of the reported post, the reported member's
    public profile (no e-mail address), and the messages between the two members."""
    profile = profile_view(reported)
    return ReportEvidenceOut(
        post=_post_out(db, post_id),
        reported_member_profile=EvidenceProfileOut(
            user_id=profile.user_id,
            display_name=profile.display_name,
            faculty=profile.faculty,
            department=profile.department,
            interests=profile.interests,
        ),
        messages=_messages_between(db, reporter_id, reported.id),
    )


def create_report(db: Session, reporter: User, body: ReportRequest, now: datetime | None = None) -> Report:
    """The reported member is not told about the report. The evidence (FR-29)
    is saved once, when the report is submitted, and never changed afterwards: it
    is still there after the 23:59 deletion or a block, until the report is handled
    or 7 days old. Limitation: a block deletes the chat (FR-20), so a member who
    blocks first and reports later leaves no messages to save."""
    now = _now(now)
    reported_id = body.reported_user_id
    if body.post_id is not None:
        post = db.get(ActivityPost, body.post_id)
        if post is None:
            raise AuthError(*POST_NOT_FOUND)
        if reported_id is not None and reported_id != post.owner_id:
            raise AuthError(*POST_OWNER_MISMATCH)
        reported_id = post.owner_id
    if reported_id == reporter.id:
        raise AuthError(*CANNOT_REPORT_SELF)
    reported = db.get(User, reported_id)
    if reported is None:
        raise AuthError(*USER_NOT_FOUND)
    # Serialize report creation with account deletion so an open report cannot
    # be inserted between its retention check and deletion of a member.
    locked = db.scalars(select(User.id).where(User.id.in_((reporter.id, reported_id))).order_by(User.id).with_for_update()).all()
    if len(locked) != 2:
        raise AuthError(*USER_NOT_FOUND)
    evidence = _build_evidence(db, reporter.id, reported, body.post_id)

    report = Report(
        reporter_id=reporter.id,
        reported_user_id=reported_id,
        reported_post_id=body.post_id,
        reason=body.reason,
        details=body.details,
        evidence=evidence.model_dump(mode="json"),
        status="PENDING",
        created_at=now,
    )
    db.add(report)
    db.commit()
    return report


# --- Admin: reports (FR-22) ---------------------------------------------------------------


def _post_out(db: Session, post_id: int | None) -> ReportedPostOut | None:
    post = db.get(ActivityPost, post_id) if post_id is not None else None
    if post is None:
        return None
    return ReportedPostOut(
        id=post.id,
        category=db.get(Category, post.category_id).name,
        venue=db.get(Venue, post.venue_id).name,
        planned_date=post.planned_date,
        start_time=post.start_time,
        end_time=post.end_time,
        note=post.note,
        status=post.status,
    )


def _live_evidence(report: Report, now: datetime) -> ReportEvidenceOut | None:
    """None once the report is handled or 7 days old, even if the 23:59 job has not
    deleted the evidence yet (FR-29, NFR-12)."""
    if report.evidence is None or report.status not in OPEN_REPORT:
        return None
    if now - _aware(report.created_at) >= EVIDENCE_RETENTION:
        return None
    return ReportEvidenceOut.model_validate(report.evidence)


def purge_expired_evidence(db: Session, now: datetime | None = None) -> int:
    """Deletes the evidence of reports submitted 7 days ago or earlier; the reports
    stay. Run by the end-of-day job (UT-03). Returns how many were cleared."""
    cutoff = _now(now) - EVIDENCE_RETENTION
    result = db.execute(
        update(Report)
        .where(Report.evidence.is_not(None), Report.created_at <= cutoff)
        .values(evidence=None)
    )
    db.commit()
    return result.rowcount


def _member(db: Session, user_id: int | None) -> User | None:
    """None for a member who deleted their account (FR-25)."""
    return db.get(User, user_id) if user_id is not None else None


def _report_counts(db: Session, member_ids: set[int]) -> dict[int, int]:
    """How many reports there are about each member."""
    rows = db.execute(
        select(Report.reported_user_id, func.count())
        .where(Report.reported_user_id.in_(member_ids))
        .group_by(Report.reported_user_id)
    )
    return {member_id: count for member_id, count in rows}


def _report_out(db: Session, report: Report, now: datetime, counts: dict[int, int]) -> dict:
    reporter = _member(db, report.reporter_id)
    reported = _member(db, report.reported_user_id)
    # A suspension whose time is over has ended, even before the member logs in again (FR-23).
    active = counts_as_active(reported, now)
    evidence = _live_evidence(report, now)
    return {
        "id": report.id,
        "reason": report.reason,
        "details": report.details,
        "status": report.status,
        "created_at": report.created_at,
        "reviewed_at": report.reviewed_at,
        "reporter": MemberSummary(user_id=reporter.id, display_name=reporter.display_name)
        if reporter
        else None,
        "reported_member": ReportedMemberOut(
            user_id=reported.id,
            display_name=reported.display_name,
            email=reported.email,
            status=ACTIVE if active else reported.status,
            suspended_until=None if active else reported.suspended_until,
        )
        if reported
        else None,
        "post": _post_out(db, report.reported_post_id) or (evidence.post if evidence else None),
        # The count includes this report.
        "earlier_report_count": counts.get(reported.id, 1) - 1 if reported else 0,
    }


def _load_for_reports(db: Session, reports: list[Report]) -> list:
    """Reads everything `_report_out` looks up, in a fixed number of queries. The
    session finds these rows by ID while the caller keeps the returned list."""
    user_ids = {r.reporter_id for r in reports} | {r.reported_user_id for r in reports}
    post_ids = {r.reported_post_id for r in reports}
    users = db.scalars(
        select(User).where(User.id.in_(user_ids - {None})).options(selectinload(User.profile))
    ).all()
    posts = db.scalars(select(ActivityPost).where(ActivityPost.id.in_(post_ids - {None}))).all()
    categories = db.scalars(select(Category).where(Category.id.in_({p.category_id for p in posts}))).all()
    venues = db.scalars(select(Venue).where(Venue.id.in_({p.venue_id for p in posts}))).all()
    return [*users, *posts, *categories, *venues]


def list_reports(db: Session, state: str = "open", now: datetime | None = None) -> list[ReportOut]:
    """open: PENDING and REVIEWING, oldest first; handled: RESOLVED and
    DISMISSED, newest first; all: every report, newest first."""
    now = _now(now)
    query = select(Report)
    if state == "open":
        query = query.where(Report.status.in_(OPEN_REPORT)).order_by(Report.created_at, Report.id)
    else:
        if state == "handled":
            query = query.where(Report.status.not_in(OPEN_REPORT))
        query = query.order_by(Report.created_at.desc(), Report.id.desc())
    reports = db.scalars(query).all()
    loaded = _load_for_reports(db, reports)
    counts = _report_counts(db, {r.reported_user_id for r in reports} - {None})
    result = [ReportOut(**_report_out(db, report, now, counts)) for report in reports]
    del loaded  # kept until here, see _load_for_reports
    return result


def _get_report(db: Session, report_id: int) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise AuthError(*REPORT_NOT_FOUND)
    return report


def report_detail(db: Session, report_id: int, now: datetime | None = None) -> ReportDetailOut:
    now = _now(now)
    report = _get_report(db, report_id)
    reported = _member(db, report.reported_user_id)
    # Reports about deleted accounts have no member, so they are not matched to each other.
    earlier = db.scalars(
        select(Report)
        .where(Report.reported_user_id == reported.id, Report.id != report.id)
        .order_by(Report.created_at.desc())
    ).all() if reported else []
    return ReportDetailOut(
        **_report_out(db, report, now, {reported.id: len(earlier) + 1} if reported else {}),
        reported_member_profile=profile_view(reported) if reported else None,
        evidence=_live_evidence(report, now),
        earlier_reports=[
            EarlierReportOut(id=r.id, reason=r.reason, status=r.status, created_at=r.created_at)
            for r in earlier
        ],
    )


def _close_report(db: Session, admin: User, report: Report, status: str, now: datetime) -> None:
    if report.status not in OPEN_REPORT:
        raise AuthError(*REPORT_ALREADY_HANDLED)
    report.status = status
    report.reviewed_by_admin_id = admin.id
    report.reviewed_at = now
    report.evidence = None  # FR-29: the evidence is deleted when the report is handled


def dismiss_report(db: Session, admin: User, report_id: int, now: datetime | None = None) -> ReportDetailOut:
    now = _now(now)
    _close_report(db, admin, _get_report(db, report_id), "DISMISSED", now)
    db.commit()
    return report_detail(db, report_id)


# --- Admin: suspension (FR-22, FR-23) --------------------------------------------------------


def _suspension_out(user: User) -> SuspensionOut:
    return SuspensionOut(user_id=user.id, status=user.status, suspended_until=user.suspended_until)


def suspend_user(
    db: Session, admin: User, user_id: int, duration: str, now: datetime | None = None
) -> SuspensionOut:
    """Suspend the account, cancel its matches and end its sessions. A suspension that
    already ends later stays as it is: a second report cannot shorten it (to shorten one,
    lift it first)."""
    now = _now(now)
    user = db.get(User, user_id)
    if user is None:
        raise AuthError(*USER_NOT_FOUND)
    if user.role == "ADMIN":
        raise AuthError(*CANNOT_SUSPEND_ADMIN)
    length = SUSPENSION_LENGTH[duration]
    chat_ids = chat_ids_of_member(db, user.id)
    until = now + length if length else None
    if user.status == SUSPENDED and not counts_as_active(user, now):
        current = user.suspended_until
        if current is None or (until is not None and _aware(current) > until):
            until = current
    user.status = SUSPENDED
    user.suspended_until = until
    activity_ids = db.scalars(
        select(ActivityPost.id)
        .join(Match, Match.activity_id == ActivityPost.id)
        .join(JoinRequest, JoinRequest.id == Match.join_request_id)
        .where(or_(ActivityPost.owner_id == user.id, JoinRequest.requester_id == user.id))
        .order_by(ActivityPost.id)
    ).all()
    notices = []
    for activity_id in activity_ids:
        post = db.scalar(select(ActivityPost).where(ActivityPost.id == activity_id).with_for_update())
        match = db.scalar(select(Match).where(Match.activity_id == activity_id).with_for_update())
        if post is not None and match is not None:
            notice = matches.cancel_or_clear(db, post, match, user.id)
            if notice is not None:
                notices.append(notice)
    # Remove pending requests sent by the member and all their open posts;
    # cascades remove the corresponding requests, chats and messages.
    db.execute(delete(JoinRequest).where(JoinRequest.requester_id == user.id, JoinRequest.status == "PENDING"))
    db.flush()
    db.execute(delete(ActivityPost).where(ActivityPost.owner_id == user.id, ActivityPost.status == "OPEN"))
    auth_service.revoke_all_sessions(db, user.id, now)  # commits
    push_chat_changes(db, chat_ids)
    for recipient, data in notices:
        matches.notify_cancelled(db, recipient, data)
    return _suspension_out(user)


def suspend_from_report(
    db: Session, admin: User, report_id: int, duration: str, now: datetime | None = None
) -> ReportDetailOut:
    """Suspends the reported member and marks the report RESOLVED."""
    now = _now(now)
    report = _get_report(db, report_id)
    if report.status not in OPEN_REPORT:
        raise AuthError(*REPORT_ALREADY_HANDLED)
    if report.reported_user_id is None:  # the account was deleted; the report can be dismissed
        raise AuthError(*USER_NOT_FOUND)
    suspend_user(db, admin, report.reported_user_id, duration, now)
    _close_report(db, admin, report, "RESOLVED", now)
    db.commit()
    return report_detail(db, report_id)


def lift_suspension(db: Session, admin: User, user_id: int) -> SuspensionOut:
    """Ends a suspension early; the member can log in again."""
    user = db.get(User, user_id)
    if user is None:
        raise AuthError(*USER_NOT_FOUND)
    auth_service.lift_expired_suspension(user)
    if user.status != SUSPENDED:
        db.commit()
        raise AuthError(*NOT_SUSPENDED)
    user.status = ACTIVE
    user.suspended_until = None
    db.commit()
    return _suspension_out(user)
