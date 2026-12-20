"""WBS-10.2b: real lock contention on PostgreSQL (PostgreSQL only; SQLite ignores FOR UPDATE).

The application locks an activity row before it accepts or creates a join request
(app/routers/join_requests.py). These tests PROVE the lock is taken and works:

1. a separate connection holds `SELECT ... FOR UPDATE` on the post row;
2. two requests are sent at the same moment (a barrier releases both threads together);
3. the test waits until PostgreSQL itself reports two backends waiting for a lock
   (pg_stat_activity.wait_event_type = 'Lock') and checks that neither request has finished;
4. the lock is released, and exactly one request wins: one match, one 409.

A run in which the requests were merely sequential could not pass step 3.
"""

import threading
import time
from contextlib import contextmanager

import pg_support
import pytest
from sqlalchemy import text

from app.database.models import ActivityPost, JoinRequest, Match
from e2e.e2e_support import ALI, MERT, TOMORROW, ZEYNEP, count, rows

pytestmark = pytest.mark.skipif(
    not pg_support.enabled(), reason="needs PostgreSQL row locks: set TEST_DATABASE_URL (tests/pg_run.ps1)"
)


@contextmanager
def held_post_lock(db, post_id):
    """Another connection holds the row lock of the post until the block ends."""
    connection = db.get_bind().connect()
    transaction = connection.begin()
    try:
        connection.execute(text("SELECT id FROM activity_posts WHERE id = :id FOR UPDATE"), {"id": post_id})
        yield
    finally:
        transaction.rollback()
        connection.close()


def lock_waiters(db) -> int:
    with db.get_bind().connect() as connection:
        return connection.execute(
            text(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        ).scalar_one()


def wait_for_lock_waiters(db, expected, seconds=10.0) -> int:
    deadline = time.monotonic() + seconds
    while True:
        waiting = lock_waiters(db)
        if waiting >= expected or time.monotonic() >= deadline:
            return waiting
        time.sleep(0.05)


def send_together(calls):
    """Starts one thread per call, released by a barrier. Returns (threads, results, finished)."""
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)
    finished = [threading.Event() for _ in calls]

    def run(index, call):
        barrier.wait(timeout=30)
        results[index] = call()
        finished[index].set()

    threads = [threading.Thread(target=run, args=(i, c), daemon=True) for i, c in enumerate(calls)]
    for thread in threads:
        thread.start()
    return threads, results, finished


def test_two_accepts_wait_for_the_post_lock_and_then_make_exactly_one_match(api, db, signup, venues):
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    post = zeynep.create_post("Library", venues.library)
    first = mert.request_to_join(post["id"], "first").json()
    second = ali.request_to_join(post["id"], "second").json()

    with held_post_lock(db, post["id"]):
        threads, results, finished = send_together(
            [
                lambda: zeynep.post(f"/requests/{first['id']}/accept"),
                lambda: zeynep.post(f"/requests/{second['id']}/accept"),
            ]
        )
        assert wait_for_lock_waiters(db, 2) >= 2, "PostgreSQL does not show two requests waiting for the lock"
        assert not any(event.is_set() for event in finished), "a request finished while the post was locked"
    for thread in threads:
        thread.join(timeout=60)
    assert all(event.is_set() for event in finished)

    assert sorted(r.status_code for r in results) == [200, 409], [(r.status_code, r.text) for r in results]
    assert count(db, Match) == 1
    assert sorted(r.status for r in rows(db, JoinRequest)) == ["ACCEPTED", "REJECTED"]


def test_two_identical_requests_wait_for_the_post_lock_and_then_make_one_request(api, db, signup, venues):
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    post = zeynep.create_post("Library", venues.library)

    with held_post_lock(db, post["id"]):
        threads, results, finished = send_together(
            [lambda: mert.request_to_join(post["id"], "once"), lambda: mert.request_to_join(post["id"], "twice")]
        )
        assert wait_for_lock_waiters(db, 2) >= 2, "PostgreSQL does not show two requests waiting for the lock"
        assert not any(event.is_set() for event in finished)
    for thread in threads:
        thread.join(timeout=60)

    assert sorted(r.status_code for r in results) == [201, 409], [(r.status_code, r.text) for r in results]
    assert count(db, JoinRequest) == 1


def test_two_overlapping_posts_at_once_make_exactly_one_post(api, db, signup, venues):
    """FR-35: the owner row is locked before the overlap check, so the second request sees the
    first post. Another connection holds that row, so both requests are in flight together."""
    zeynep = signup(ZEYNEP)
    body = {"category": "Library", "venue_id": venues.library.id, "planned_date": TOMORROW.isoformat(),
            "start_time": "10:00", "end_time": "11:00"}
    connection = db.get_bind().connect()
    transaction = connection.begin()
    try:
        connection.execute(text("SELECT id FROM users WHERE id = :id FOR NO KEY UPDATE"), {"id": zeynep.id})
        threads, results, finished = send_together([lambda: zeynep.post("/activities", json=body)] * 2)
        assert wait_for_lock_waiters(db, 2) >= 2, "PostgreSQL does not show two requests waiting for the lock"
        assert not any(event.is_set() for event in finished)
    finally:
        transaction.rollback()
        connection.close()
    for thread in threads:
        thread.join(timeout=60)

    assert sorted(r.status_code for r in results) == [201, 409], [(r.status_code, r.text) for r in results]
    assert count(db, ActivityPost) == 1
