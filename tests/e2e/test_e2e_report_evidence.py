"""E2E-08 and E2E-09: report evidence (FR-21, FR-22, FR-29, NFR-04, NFR-12).

Two separate rules, tested separately:
  E2E-08  an OPEN report keeps its evidence after the activity, its chat, and the
          day are gone, for at most 7 days;
  E2E-09  a HANDLED report has its evidence deleted at once.
"""

from datetime import timedelta

import pytest

from app.activities import cleanup
from app.database.models import ActivityPost, Chat, Message, Report
from e2e.e2e_support import MERT, TODAY, TOMORROW, ZEYNEP, count, rows


def _matched_pair_with_chat(signup, venues, day=TODAY):
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    post = zeynep.create_post("Library", venues.library, day=day, start="16:00", end="18:00")
    request = mert.request_to_join(post["id"], "Can I join?").json()
    zeynep.post(f"/requests/{request['id']}/accept")
    with zeynep.chat(request["chat_id"]) as ws:
        assert ws.say("z-1", "Meet at the entrance")["type"] == "ack"
    return zeynep, mert, post, request


def _end_of_day(sessions, day):
    session = sessions()
    try:
        deleted = cleanup.delete_expired_posts(session, day)
        cleanup.purge_report_evidence(session)
        return deleted
    finally:
        session.close()


# E2E-08
def test_open_report_keeps_its_evidence_after_the_day_ends_for_at_most_seven_days(
    api, db, sessions, signup, venues, admin, clock
):
    zeynep, mert, post, _ = _matched_pair_with_chat(signup, venues)
    report_id = mert.report(post_id=post["id"], reason="SPAM").json()["id"]
    evidence = admin.get(f"/admin/reports/{report_id}").json()["evidence"]
    assert evidence["post"]["id"] == post["id"]
    assert evidence["reported_member_profile"]["display_name"] == "Zeynep"
    assert "email" not in evidence["reported_member_profile"]  # no e-mail address in evidence
    assert [m["content"] for m in evidence["messages"]] == ["Can I join?", "Meet at the entrance"]

    # 23:59: the activity and its chat are deleted, the evidence is not.
    clock.set(TODAY, 23, 59)
    assert _end_of_day(sessions, TODAY) == 1
    assert count(db, ActivityPost) == 0 and count(db, Chat) == 0 and count(db, Message) == 0
    clock.set(TOMORROW, 9, 0)
    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] == evidence
    assert [r["id"] for r in admin.get("/admin/reports").json()] == [report_id]

    # Only administrators can read it (NFR-04): the reporter and the reported member cannot.
    for member in (mert, zeynep):
        assert member.get(f"/admin/reports/{report_id}").status_code == 403

    # Day 6: still there, also after further daily runs.
    clock.set(TODAY + timedelta(days=6), 12, 0)
    _end_of_day(sessions, clock.today)
    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] == evidence
    assert rows(db, Report)[0].evidence is not None

    # Day 7: gone for the administrator even before the daily job has run (live check) ...
    clock.set(TODAY + timedelta(days=7), 10, 0)
    detail = admin.get(f"/admin/reports/{report_id}").json()
    assert detail["evidence"] is None
    assert rows(db, Report)[0].evidence is not None  # not yet purged from the database
    # ... and removed from the database by the daily job; the report itself stays open.
    _end_of_day(sessions, clock.today)
    assert rows(db, Report)[0].evidence is None
    assert rows(db, Report)[0].status == "PENDING"
    assert [r["id"] for r in admin.get("/admin/reports").json()] == [report_id]


# E2E-08
def test_evidence_is_a_snapshot_that_later_changes_do_not_alter(api, db, signup, venues, admin):
    zeynep, mert, _, request = _matched_pair_with_chat(signup, venues)
    report_id = mert.report(zeynep).json()["id"]
    before = admin.get(f"/admin/reports/{report_id}").json()["evidence"]

    # The chat continues and is then deleted by a block, and the post changes owner state.
    with mert.chat(request["chat_id"]) as ws:
        assert ws.say("m-1", "A later message")["type"] == "ack"
    assert zeynep.block(mert).status_code == 201
    zeynep.patch("/users/me/profile", json={"faculty": "Changed after the report"})

    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] == before
    assert "A later message" not in [m["content"] for m in before["messages"]]


@pytest.mark.parametrize("action", ["dismiss", "suspend"])
# E2E-09
def test_handled_report_deletes_its_evidence_at_once(
    api, db, sessions, signup, venues, admin, action
):
    _, mert, post, _ = _matched_pair_with_chat(signup, venues)
    report_id = mert.report(post_id=post["id"]).json()["id"]
    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] is not None

    if action == "dismiss":
        handled = admin.post(f"/admin/reports/{report_id}/dismiss")
    else:
        handled = admin.post(f"/admin/reports/{report_id}/suspend", json={"duration": "1_DAY"})
    assert handled.status_code == 200
    assert handled.json()["status"] == ("DISMISSED" if action == "dismiss" else "RESOLVED")
    assert handled.json()["evidence"] is None
    assert rows(db, Report)[0].evidence is None  # deleted from the database, not only hidden

    # A handled report cannot be handled again, and the evidence does not come back.
    assert admin.post(f"/admin/reports/{report_id}/dismiss").status_code == 409
    _end_of_day(sessions, TODAY)
    assert rows(db, Report)[0].evidence is None
    assert admin.get(f"/admin/reports/{report_id}").json()["evidence"] is None
    assert admin.get("/admin/reports").json() == []  # no longer in the open list
    assert [r["id"] for r in admin.get("/admin/reports", params={"status": "handled"}).json()] == [report_id]
