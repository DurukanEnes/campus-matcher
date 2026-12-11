"""Account deletion, with a guard until report evidence retention is integrated."""

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.activities import matches
from app.auth.passwords import verify_password
from app.auth.service import AuthError
from app.database.models import (
    ActivityPost,
    EmailVerification,
    JoinRequest,
    Match,
    Report,
    User,
)


def delete_account(db: Session, member: User, password: str) -> None:
    user = db.scalar(select(User).where(User.id == member.id).with_for_update())
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError(401, "INVALID_CREDENTIALS", "Password is incorrect.")

    # The current schema cascades reports when either user is deleted. Do not
    # silently destroy open reports while FR-29 evidence retention is absent.
    report = db.scalar(select(Report.id).where(
        or_(Report.reporter_id == user.id, Report.reported_user_id == user.id),
        Report.status.in_(("PENDING", "REVIEWING")),
    ).limit(1))
    if report is not None:
        raise AuthError(409, "ACCOUNT_DELETION_UNAVAILABLE", "Account deletion is temporarily unavailable.")

    post_ids = db.scalars(
        select(ActivityPost.id)
        .join(Match, Match.activity_id == ActivityPost.id)
        .join(JoinRequest, JoinRequest.id == Match.join_request_id)
        .where(or_(ActivityPost.owner_id == user.id, JoinRequest.requester_id == user.id))
        .order_by(ActivityPost.id)
    ).all()
    notices = []
    for post_id in post_ids:
        post = db.scalar(select(ActivityPost).where(ActivityPost.id == post_id).with_for_update())
        match = db.scalar(select(Match).where(Match.activity_id == post_id).with_for_update())
        if post is not None and match is not None:
            notices.append(matches.cancel_locked(db, post, match, user.id, enforce_start=False))
    db.execute(delete(EmailVerification).where(EmailVerification.email == user.email))
    db.delete(user)
    db.commit()
    for recipient, data in notices:
        matches.notify_cancelled(db, recipient, data)
