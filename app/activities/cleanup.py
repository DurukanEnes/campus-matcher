"""End-of-day deletion (WBS-4.2, FR-09, NFR-11, UC-14).

Every day at 23:59 Istanbul time the posts planned for that day are deleted;
the database cascade removes their join requests, matches, chats, and messages.
Report evidence (FR-29) is a copy kept in `reports.evidence` without a link to a post, so
the deletion does not touch it; the same run clears the evidence of reports submitted 7
days ago or earlier.

The run is stateless: it deletes every post planned on or before a given day, so
a run that was missed while the server was down is made up at the next start.
"""

import asyncio
import logging
from datetime import date, datetime, timedelta

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.activities.service import ISTANBUL, now_local
from app.auth.service import delete_old_security_records
from app.chat.manager import chat_manager
from app.database.models import ActivityPost, Chat, JoinRequest
from app.moderation.service import purge_expired_evidence

logger = logging.getLogger(__name__)

RUN_HOUR = 23
RUN_MINUTE = 59


def _chat_ids_of_post(db: Session, post_id: int) -> list[int]:
    return list(
        db.scalars(
            select(Chat.id)
            .join(JoinRequest, Chat.join_request_id == JoinRequest.id)
            .where(JoinRequest.activity_id == post_id)
        )
    )


def _delete_post(db: Session, post_id: int) -> None:
    db.execute(delete(ActivityPost).where(ActivityPost.id == post_id))


def delete_expired_posts(db: Session, through: date) -> int:
    """Deletes the posts planned on or before `through`; returns how many.

    Each post goes in its own transaction (UC-14 E2): one failure is logged and
    the others are still deleted, and the failed one is retried by the next run.
    """
    post_ids = db.scalars(
        select(ActivityPost.id).where(ActivityPost.planned_date <= through)
    ).all()
    deleted = 0
    for post_id in post_ids:
        try:
            chat_ids = _chat_ids_of_post(db, post_id)
            _delete_post(db, post_id)
            db.commit()
            deleted += 1
            # Open chat screens are told that the activity has ended (FR-16).
            chat_manager.notify_activity_ended_threadsafe(chat_ids)
        except Exception:
            db.rollback()
            logger.exception("End-of-day deletion failed for post %s", post_id)
    logger.info(
        "End-of-day deletion through %s: %s of %s posts deleted",
        through,
        deleted,
        len(post_ids),
    )
    return deleted


def purge_report_evidence(db: Session, now: datetime | None = None) -> int:
    """Clears report evidence older than 7 days (NFR-12); never raises.

    `now` is for tests; production leaves it None and the real clock is used."""
    try:
        cleared = purge_expired_evidence(db, now)
        logger.info("Report evidence retention: %s cleared", cleared)
        return cleared
    except Exception:
        db.rollback()
        logger.exception("Report evidence retention failed")
        return 0


def purge_security_records(db: Session) -> int:
    """Deletes old login failures, codes, and sessions (WBS-2.4); never raises."""
    try:
        deleted = delete_old_security_records(db)
        logger.info("Security record retention: %s rows deleted", deleted)
        return deleted
    except Exception:
        db.rollback()
        logger.exception("Security record retention failed")
        return 0


def next_run_at(now: datetime) -> datetime:
    now = now.astimezone(ISTANBUL)
    target = now.replace(hour=RUN_HOUR, minute=RUN_MINUTE, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    return target


def seconds_until_next_run(now: datetime) -> float:
    return (next_run_at(now) - now).total_seconds()


def run_once(through: date) -> int:
    """Opens its own session; never raises, so the scheduler keeps running."""
    try:
        # Imported lazily: app.database.session needs DATABASE_URL at import time.
        from app.database.session import SessionLocal

        db = SessionLocal()
        try:
            deleted = delete_expired_posts(db, through)
            purge_report_evidence(db)
            purge_security_records(db)
            return deleted
        finally:
            db.close()
    except Exception:
        logger.exception("End-of-day deletion could not run")
        return 0


async def run_forever() -> None:
    """Catches up at start (every day before today is over), then runs at 23:59."""
    await run_in_threadpool(run_once, now_local().date() - timedelta(days=1))
    while True:
        target = next_run_at(now_local())
        await asyncio.sleep(max(0.0, (target - now_local()).total_seconds()))
        # The day comes from the target, not the clock: a late wake-up after
        # midnight must not delete the new day's posts.
        await run_in_threadpool(run_once, target.date())
