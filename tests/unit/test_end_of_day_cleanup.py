"""End-of-day deletion (FR-09, FR-29, NFR-11, UC-14)."""

import asyncio
import sys
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace

import pytest

from app.activities import cleanup
from app.database.models import (
    ActivityPost,
    Chat,
    JoinRequest,
    Match,
    Message,
    Report,
)
from app.moderation import service as moderation

TODAY = date(2026, 12, 4)


def make_post(db, owner, venue, planned_date, status="OPEN"):
    post = ActivityPost(
        owner_id=owner.id,
        category_id=venue.category_id,
        venue_id=venue.id,
        planned_date=planned_date,
        start_time=time(10, 0),
        end_time=time(11, 0),
        status=status,
    )
    db.add(post)
    db.commit()
    return post


def make_matched_chat(db, post, requester):
    request = JoinRequest(
        activity_id=post.id, requester_id=requester.id, request_message="hi", status="ACCEPTED"
    )
    db.add(request)
    db.flush()
    match = Match(activity_id=post.id, join_request_id=request.id)
    db.add(match)
    db.flush()
    chat = Chat(join_request_id=request.id)
    db.add(chat)
    db.flush()
    db.add(Message(chat_id=chat.id, sender_id=requester.id, content="hello"))
    db.commit()


def test_nothing_to_delete_returns_zero(db):
    assert cleanup.delete_expired_posts(db, TODAY) == 0


def test_todays_post_is_deleted_and_later_posts_are_kept(db, make_user, make_venue):
    owner = make_user()
    venue = make_venue()
    today_post = make_post(db, owner, venue, TODAY)
    tomorrow_post = make_post(db, owner, venue, TODAY + timedelta(days=1))
    later_post = make_post(db, owner, venue, TODAY + timedelta(days=4))
    today_id = today_post.id

    assert cleanup.delete_expired_posts(db, TODAY) == 1

    remaining = {post.id for post in db.query(ActivityPost).all()}
    assert remaining == {tomorrow_post.id, later_post.id}
    assert today_id not in remaining


def test_requests_match_chat_and_messages_go_with_the_post(db, make_user, make_venue):
    owner = make_user()
    requester = make_user(email="other@itu.edu.tr")
    post = make_post(db, owner, make_venue(), TODAY, status="CLOSED")
    make_matched_chat(db, post, requester)
    pending_post = make_post(db, owner, make_venue(name="Central Library"), TODAY)
    db.add(JoinRequest(activity_id=pending_post.id, requester_id=requester.id, request_message="x"))
    db.commit()

    assert cleanup.delete_expired_posts(db, TODAY) == 2

    for model in (ActivityPost, JoinRequest, Match, Chat, Message):
        assert db.query(model).count() == 0, model.__name__


def test_missed_days_are_deleted_on_the_next_run(db, make_user, make_venue):
    """NFR-11: a server that was down over 23:59 catches up when it starts."""
    owner = make_user()
    venue = make_venue()
    make_post(db, owner, venue, TODAY - timedelta(days=2))
    make_post(db, owner, venue, TODAY - timedelta(days=1))
    keep = make_post(db, owner, venue, TODAY + timedelta(days=1))

    assert cleanup.delete_expired_posts(db, TODAY - timedelta(days=1)) == 2

    assert [post.id for post in db.query(ActivityPost).all()] == [keep.id]


def test_report_evidence_survives_the_run(db, make_user, make_venue):
    owner = make_user()
    reporter = make_user(email="reporter@itu.edu.tr")
    make_post(db, owner, make_venue(), TODAY)
    report = Report(
        reporter_id=reporter.id,
        reported_user_id=owner.id,
        reason="SPAM",
        details="Evidence snapshot",
    )
    db.add(report)
    db.commit()

    cleanup.delete_expired_posts(db, TODAY)

    kept = db.query(Report).one()
    assert kept.details == "Evidence snapshot"


def make_report(db, reporter, reported, created_at, evidence=None, status="PENDING"):
    report = Report(
        reporter_id=reporter.id,
        reported_user_id=reported.id,
        reason="SPAM",
        evidence=evidence if evidence is not None else {"post": None, "messages": []},
        status=status,
        created_at=created_at,
    )
    db.add(report)
    db.commit()
    return report


def test_end_of_day_run_keeps_the_evidence_of_a_fresh_report(db, make_user, make_venue):
    """FR-09 / FR-29: the post is deleted at 23:59, the evidence stays."""
    owner = make_user()
    reporter = make_user(email="reporter@itu.edu.tr")
    make_post(db, owner, make_venue(), TODAY)
    now = datetime(2026, 12, 4, 20, 59, tzinfo=UTC)
    make_report(db, reporter, owner, now - timedelta(hours=3))

    cleanup.delete_expired_posts(db, TODAY)
    assert cleanup.purge_report_evidence(db, now) == 0

    assert db.query(ActivityPost).count() == 0
    assert db.query(Report).one().evidence is not None


def test_evidence_older_than_seven_days_is_deleted_but_the_report_stays(db, make_user):
    owner = make_user()
    reporter = make_user(email="reporter@itu.edu.tr")
    now = datetime.now(UTC)
    old = make_report(db, reporter, owner, now - timedelta(days=7, minutes=1))
    fresh = make_report(db, reporter, owner, now - timedelta(days=6, hours=23))

    assert moderation.purge_expired_evidence(db, now) == 1

    db.expire_all()
    assert db.get(Report, old.id).evidence is None
    assert db.get(Report, fresh.id).evidence is not None
    assert db.query(Report).count() == 2


def test_evidence_purge_is_idempotent_and_ignores_old_reports_without_evidence(db, make_user):
    owner = make_user()
    reporter = make_user(email="reporter@itu.edu.tr")
    now = datetime.now(UTC)
    make_report(db, reporter, owner, now - timedelta(days=9))
    report = Report(reporter_id=reporter.id, reported_user_id=owner.id, reason="SPAM", created_at=now - timedelta(days=9))
    db.add(report)
    db.commit()

    assert moderation.purge_expired_evidence(db, now) == 1
    assert moderation.purge_expired_evidence(db, now) == 0


def test_a_failing_purge_does_not_stop_run_once(db, monkeypatch):
    calls = []

    def failing_purge(db, now=None):
        calls.append(now)
        return 1 / 0

    monkeypatch.setattr(cleanup, "purge_expired_evidence", failing_purge)
    assert cleanup.purge_report_evidence(db) == 0
    assert calls == [None]  # the purge was reached and its error swallowed


def test_run_is_idempotent(db, make_user, make_venue):
    make_post(db, make_user(), make_venue(), TODAY)
    assert cleanup.delete_expired_posts(db, TODAY) == 1
    assert cleanup.delete_expired_posts(db, TODAY) == 0


def test_one_failing_post_does_not_block_the_rest(db, make_user, make_venue, monkeypatch):
    """UC-14 E2: each post is deleted in its own transaction; the rest on retry."""
    owner = make_user()
    venue = make_venue()
    first_id = make_post(db, owner, venue, TODAY).id
    second_id = make_post(db, owner, venue, TODAY).id
    real_delete = cleanup._delete_post
    calls = []

    def flaky(session, post_id):
        calls.append(post_id)
        if post_id == first_id:
            raise RuntimeError("boom")
        real_delete(session, post_id)

    monkeypatch.setattr(cleanup, "_delete_post", flaky)

    assert cleanup.delete_expired_posts(db, TODAY) == 1
    assert [post.id for post in db.query(ActivityPost).all()] == [first_id]
    assert second_id in calls

    monkeypatch.setattr(cleanup, "_delete_post", real_delete)
    assert cleanup.delete_expired_posts(db, TODAY) == 1
    assert db.query(ActivityPost).count() == 0


def test_seconds_until_next_run_targets_2359_istanbul():
    ist = cleanup.ISTANBUL
    assert cleanup.seconds_until_next_run(datetime(2026, 12, 4, 23, 58, 0, tzinfo=ist)) == 60
    # Just after 23:59 the next run is the following day.
    after = datetime(2026, 12, 4, 23, 59, 30, tzinfo=ist)
    assert cleanup.seconds_until_next_run(after) == 24 * 3600 - 30
    midday = datetime(2026, 12, 4, 12, 0, tzinfo=UTC).astimezone(ist)
    assert cleanup.seconds_until_next_run(midday) == (23 - 15) * 3600 + 59 * 60


def test_run_once_never_raises_when_the_database_is_unreachable(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert cleanup.run_once(TODAY) == 0


def test_scheduler_catches_up_first_then_runs_at_2359(monkeypatch):
    """NFR-11: the first run covers every day before today; the next one uses the
    day of the 23:59 target, not the wake-up time."""
    ten_am = datetime(2026, 12, 4, 10, 0, tzinfo=cleanup.ISTANBUL)
    monkeypatch.setattr(cleanup, "now_local", lambda: ten_am)
    runs = []
    monkeypatch.setattr(cleanup, "run_once", lambda through: runs.append(through))
    slept = []

    async def fake_sleep(seconds):
        slept.append(seconds)
        if len(slept) == 2:
            raise asyncio.CancelledError

    async def inline(function, *args):
        return function(*args)

    monkeypatch.setattr(cleanup, "asyncio", SimpleNamespace(sleep=fake_sleep))
    monkeypatch.setattr(cleanup, "run_in_threadpool", inline)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(cleanup.run_forever())

    assert runs == [date(2026, 12, 3), date(2026, 12, 4)]
    assert slept == [13 * 3600 + 59 * 60] * 2


def test_run_once_still_deletes_posts_when_the_evidence_purge_fails(db, make_user, make_venue, monkeypatch):
    make_post(db, make_user(), make_venue(), TODAY)
    calls = []

    def failing_purge(db, now=None):
        calls.append(now)
        return 1 / 0

    monkeypatch.setattr(cleanup, "purge_expired_evidence", failing_purge)
    # run_once opens its own session; hand it the test session.
    fake_session_module = SimpleNamespace(SessionLocal=lambda: db)
    monkeypatch.setitem(sys.modules, "app.database.session", fake_session_module)
    monkeypatch.setattr(db, "close", lambda: None)

    assert cleanup.run_once(TODAY) == 1
    assert calls == [None]
    assert db.query(ActivityPost).count() == 0
