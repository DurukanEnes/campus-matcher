"""E2E-10 and E2E-11: the end-of-day deletion of FR-09, FR-16, and NFR-11.

The first journey runs the job the way the scheduler does at 23:59; the second
starts the real application after a day was missed (server down over 23:59).
"""

import time

from app.activities import cleanup
from app.database.models import ActivityPost, Chat, JoinRequest, Match, Message, Report
from e2e.e2e_support import ALI, MERT, TODAY, TOMORROW, ZEYNEP, count, rows


def _populate(signup, venues):
    """Three posts today (open with a pending request, matched, empty) and one for
    tomorrow with a pending request and a match-free chat."""
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    open_today = zeynep.create_post("Library", venues.library, start="16:00", end="17:00")
    matched_today = zeynep.create_post("Gym", venues.gym, start="18:00", end="19:00")
    empty_today = zeynep.create_post("Cafeteria", venues.cafeteria, start="12:00", end="13:00")
    tomorrow = zeynep.create_post("Library", venues.library, day=TOMORROW, start="16:00", end="17:00")
    pending = mert.request_to_join(open_today["id"], "Pending today").json()
    matched = ali.request_to_join(matched_today["id"], "Matched today").json()
    zeynep.post(f"/requests/{matched['id']}/accept")
    later = mert.request_to_join(tomorrow["id"], "Pending tomorrow").json()
    return zeynep, mert, ali, (open_today, matched_today, empty_today, tomorrow), (pending, matched, later)


# E2E-10
def test_2359_deletes_the_days_activities_and_keeps_later_days_and_open_reports(
    api, db, sessions, signup, venues, admin, clock
):
    zeynep, mert, ali, posts, requests = _populate(signup, venues)
    _, matched_today, _, tomorrow = posts
    pending, matched, later = requests
    report_id = mert.report(post_id=matched_today["id"]).json()["id"]  # an open report about today's post
    evidence = admin.get(f"/admin/reports/{report_id}").json()["evidence"]

    clock.set(TODAY, 23, 58)
    assert cleanup.seconds_until_next_run(clock.current) == 60  # the scheduler waits for 23:59
    clock.set(TODAY, 23, 59)
    session = sessions()
    try:
        assert cleanup.delete_expired_posts(session, TODAY) == 3
        assert cleanup.delete_expired_posts(session, TODAY) == 0  # idempotent
    finally:
        session.close()

    # Everything of today is gone: posts, requests, matches, chats, messages ...
    assert [p.id for p in rows(db, ActivityPost)] == [tomorrow["id"]]
    assert [r.id for r in rows(db, JoinRequest)] == [later["id"]]
    assert count(db, Match) == 0
    assert [c.join_request_id for c in rows(db, Chat)] == [later["id"]]
    assert [m.content for m in rows(db, Message)] == ["Pending tomorrow"]
    for chat_id in (pending["chat_id"], matched["chat_id"]):
        assert zeynep.chat_status(chat_id).status_code == 404  # the app shows "activity ended"
    # ... tomorrow's post is untouched and still in the feed ...
    clock.set(TOMORROW, 8, 0)
    assert tomorrow["id"] in ali.feed_ids()
    assert mert.chat_status(later["chat_id"]).json()["can_write"] is True
    # ... and the open report still has its evidence (FR-09, FR-29).
    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] == evidence
    assert rows(db, Report)[0].status == "PENDING"


# E2E-11
def test_a_missed_2359_run_is_made_up_when_the_server_starts_again(
    api, db, signup, venues, admin, clock, start_app
):
    _, mert, _, posts, requests = _populate(signup, venues)
    open_today, _, _, tomorrow = posts
    report_id = mert.report(post_id=open_today["id"]).json()["id"]
    assert count(db, ActivityPost) == 4

    # The server is down over 23:59 and starts again at 00:30 (NFR-11).
    clock.set(TOMORROW, 0, 30)
    with start_app(scheduler=True):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and count(db, ActivityPost) > 1:
            time.sleep(0.05)
        # The catch-up deleted yesterday's activities and nothing else.
        assert [p.id for p in rows(db, ActivityPost)] == [tomorrow["id"]]
        assert [r.id for r in rows(db, JoinRequest)] == [requests[2]["id"]]
        assert count(db, Match) == 0
    # The open report was not touched by the run.
    assert [r.status for r in rows(db, Report)] == ["PENDING"]
    assert rows(db, Report)[0].evidence is not None
    assert report_id == rows(db, Report)[0].id
