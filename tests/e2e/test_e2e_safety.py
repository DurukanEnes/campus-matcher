"""E2E-05 to E2E-07: blocking, suspension, and account deletion across features.

FR-20, FR-22, FR-23, FR-25 (without an open report), FR-30, NFR-04 (third member).
Evidence retention has its own journeys in test_e2e_report_evidence.py.
"""

from app.database.models import (
    ActivityPost,
    Chat,
    JoinRequest,
    Match,
    Message,
    Report,
    User,
)
from e2e.e2e_support import (
    ALI,
    MERT,
    SELIN,
    TODAY,
    TOMORROW,
    ZEYNEP,
    count,
    error_code,
    rows,
)


# E2E-05
def test_blocking_mid_conversation_cleans_up_both_sides_without_telling_the_blocked_member(
    api, db, signup, venues, pushes
):
    zeynep, mert, ali, selin = signup(ZEYNEP), signup(MERT), signup(ALI), signup(SELIN)
    for member in (zeynep, mert, ali, selin):
        member.register_device()
    matched_post = zeynep.create_post("Library", venues.library, start="16:00", end="17:00")
    open_post = zeynep.create_post("Gym", venues.gym, start="18:00", end="19:00")
    matched = mert.request_to_join(matched_post["id"], "Hi").json()
    pending = mert.request_to_join(open_post["id"], "And this one?").json()
    kept = ali.request_to_join(open_post["id"], "Ali here").json()
    zeynep.post(f"/requests/{matched['id']}/accept")
    mert_post = mert.create_post("Cafeteria", venues.cafeteria, start="12:00", end="13:00")
    pushes.sent.clear()

    # FR-20: the block cancels the match, declines the pending request, deletes both chats.
    assert zeynep.block(mert).status_code == 201
    assert pushes.statuses(mert) == ["CANCELLED", "REJECTED"]  # only a cancelled match / declined request
    assert all("block" not in p.body.lower() for p in pushes.to(mert))  # never told about the block
    assert zeynep.get("/activities/mine").json()[0]["status"] == "OPEN"  # the post is open again
    assert count(db, Match) == 0
    assert rows(db, JoinRequest, JoinRequest.id == matched["id"])[0].status == "CANCELLED"
    assert rows(db, JoinRequest, JoinRequest.id == pending["id"])[0].status == "REJECTED"
    for chat_id in (matched["chat_id"], pending["chat_id"]):
        assert zeynep.chat_status(chat_id).status_code == 404
        assert mert.chat_status(chat_id).status_code == 404
    assert ali.chat_status(kept["chat_id"]).json()["can_write"] is True  # other members unaffected

    # Neither sees the other's posts, and neither can contact the other (both directions).
    assert not {matched_post["id"], open_post["id"]} & set(mert.feed_ids())
    assert mert_post["id"] not in zeynep.feed_ids()
    assert mert.request_to_join(open_post["id"]).status_code == 403
    assert zeynep.request_to_join(mert_post["id"]).status_code == 403
    assert mert.get(f"/users/{zeynep.id}/profile").status_code == 404  # no profile view either
    assert ali.feed_ids().count(open_post["id"]) == 1  # third members still see the post

    # FR-30: the block list, and unblocking, which restores visibility but not chats or requests.
    assert [b["user_id"] for b in zeynep.get("/blocks").json()] == [mert.id]
    assert zeynep.delete(f"/blocks/{mert.id}").status_code == 204
    assert zeynep.get("/blocks").json() == []
    assert open_post["id"] in mert.feed_ids()
    assert mert.chat_status(matched["chat_id"]).status_code == 404
    assert rows(db, JoinRequest, JoinRequest.id == matched["id"])[0].status == "CANCELLED"


# E2E-06
def test_report_to_suspension_ends_sessions_cancels_matches_and_ends_on_time(
    api, db, signup, venues, pushes, clock, admin
):
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    for member in (zeynep, mert, ali):
        member.register_device()

    # Mert, a reported member, has a post, a pending request, and a running match.
    mert_open = mert.create_post("Library", venues.library, day=TOMORROW, start="09:00", end="10:00")
    zeynep_post = zeynep.create_post("Gym", venues.gym, start="10:30", end="12:00")
    match_request = mert.request_to_join(zeynep_post["id"], "Gym together").json()
    zeynep.post(f"/requests/{match_request['id']}/accept")
    ali_post = ali.create_post("Cafeteria", venues.cafeteria, start="12:00", end="13:00")
    mert_pending = mert.request_to_join(ali_post["id"], "Lunch?").json()
    clock.set(TODAY, 11, 0)  # the match is already running (cancellation by the system is allowed)
    mert.renew()  # a live session, so the suspension has something to end
    pushes.sent.clear()

    # FR-21, FR-22: Zeynep reports Mert; the administrator reviews and suspends for 7 days.
    report_id = zeynep.report(mert, reason="HARASSMENT").json()["id"]
    suspended = admin.post(f"/admin/reports/{report_id}/suspend", json={"duration": "7_DAYS"})
    assert suspended.status_code == 200
    assert suspended.json()["status"] == "RESOLVED"
    assert rows(db, Report)[0].evidence is None  # handled: the evidence is deleted

    # FR-23: signed out everywhere, cannot log in, posts and pending requests deleted,
    # the running match is cancelled, the other member is told and has an open post again.
    assert error_code(mert.get("/auth/me")) == "SESSION_REVOKED"
    assert mert.post("/auth/refresh", json={"refresh_token": mert.refresh_token}).status_code == 401
    refused = mert.login()
    assert refused.status_code == 403 and error_code(refused) == "ACCOUNT_SUSPENDED"
    assert count(db, ActivityPost, ActivityPost.id == mert_open["id"]) == 0
    assert count(db, JoinRequest, JoinRequest.id == mert_pending["id"]) == 0
    assert ali.incoming(ali_post["id"]) == []
    assert pushes.statuses(zeynep) == ["CANCELLED"]
    assert zeynep.get("/activities/mine").json()[0]["status"] == "OPEN"
    assert zeynep_post["id"] in ali.feed_ids()

    # Early lift (FR-22) lets the member in again; the suspension also ends by itself (FR-23).
    assert admin.post(f"/admin/users/{mert.id}/lift-suspension").status_code == 200
    assert mert.login().status_code == 200
    assert admin.post(f"/admin/users/{mert.id}/suspend", json={"duration": "1_DAY"}).status_code == 200
    assert mert.login().status_code == 403
    clock.advance(hours=23)
    assert mert.login().status_code == 403
    clock.advance(hours=2)
    assert mert.login().status_code == 200
    # A permanent suspension never ends.
    admin.post(f"/admin/users/{mert.id}/suspend", json={"duration": "PERMANENT"})
    clock.advance(days=365)
    assert error_code(mert.login()) == "ACCOUNT_SUSPENDED"


# E2E-07
def test_account_deletion_removes_the_member_and_cancels_the_match(api, db, signup, venues, pushes, admin):
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    for member in (zeynep, mert):
        member.register_device()
    post = zeynep.create_post("Library", venues.library, day=TOMORROW, start="10:00", end="11:00")
    request = mert.request_to_join(post["id"], "Study together?").json()
    zeynep.post(f"/requests/{request['id']}/accept")
    mert_post = mert.create_post("Gym", venues.gym, day=TOMORROW, start="08:00", end="09:00")
    pushes.sent.clear()

    # FR-25: password confirmation, then everything of the member is deleted.
    assert error_code(mert.call("DELETE", "/users/me", json={"password": "wrong-pass1"})) == "INVALID_CREDENTIALS"
    assert mert.call("DELETE", "/users/me", json={"password": mert.password}).status_code == 204
    assert pushes.statuses(zeynep) == ["CANCELLED"]
    assert zeynep.get("/activities/mine").json()[0]["status"] == "OPEN"
    assert count(db, User, User.email == mert.email) == 0
    assert count(db, ActivityPost, ActivityPost.id == mert_post["id"]) == 0
    assert mert_post["id"] not in zeynep.feed_ids()
    assert mert.login().status_code == 401
    assert (count(db, Match), count(db, Chat), count(db, Message)) == (0, 0, 0)

    # A report that an administrator has already handled does not stop a deletion either.
    selin = signup(SELIN)
    report_id = zeynep.report(selin).json()["id"]
    assert admin.post(f"/admin/reports/{report_id}/dismiss").status_code == 200
    assert selin.call("DELETE", "/users/me", json={"password": selin.password}).status_code == 204
