"""Account deletion (WBS-5.4, FR-25)."""

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.activities import matches
from app.auth.passwords import verify_password
from app.auth.service import AuthError
from app.chat.live import chat_ids_of_member, push_chat_changes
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

    # An open report stays with its evidence until it is handled (FR-29); the database
    # sets its reference to this account to NULL. Handled reports go with the account.
    db.execute(delete(Report).where(
        or_(Report.reporter_id == user.id, Report.reported_user_id == user.id),
        Report.status.not_in(("PENDING", "REVIEWING")),
    ))

    post_ids = db.scalars(
        select(ActivityPost.id)
        .join(Match, Match.activity_id == ActivityPost.id)
        .join(JoinRequest, JoinRequest.id == Match.join_request_id)
        .where(or_(ActivityPost.owner_id == user.id, JoinRequest.requester_id == user.id))
        .order_by(ActivityPost.id)
    ).all()
    chat_ids = chat_ids_of_member(db, user.id)
    notices = []
    for post_id in post_ids:
        post = db.scalar(select(ActivityPost).where(ActivityPost.id == post_id).with_for_update())
        match = db.scalar(select(Match).where(Match.activity_id == post_id).with_for_update())
        if post is not None and match is not None:
            notice = matches.cancel_or_clear(db, post, match, user.id)
            if notice is not None:
                notices.append(notice)
    db.execute(delete(EmailVerification).where(EmailVerification.email == user.email))
    db.delete(user)
    db.commit()
    push_chat_changes(db, chat_ids)
    for recipient, data in notices:
        matches.notify_cancelled(db, recipient, data)
