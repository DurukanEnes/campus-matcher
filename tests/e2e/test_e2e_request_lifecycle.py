"""E2E-02 to E2E-04: what happens to a request, its chat, and its post over time.

FR-13, FR-15, FR-16 (updated chat behaviour), FR-18, FR-26, FR-27, FR-28, FR-08.
"""

from app.database.models import ActivityPost, Chat, JoinRequest, Match, Message
from e2e.e2e_support import ALI, MERT, TODAY, TOMORROW, ZEYNEP, count, error_code, rows


# E2E-02
def test_pending_chat_rejection_new_request_and_withdrawal(api, db, signup, venues, pushes):
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    zeynep.register_device(), mert.register_device()
    post = zeynep.create_post("Gym", venues.gym)

    # The chat exists and is writable for both while the request is pending (FR-16).
    first = mert.request_to_join(post["id"], "First try").json()
    with zeynep.chat(first["chat_id"]) as owner_ws:
        assert owner_ws.say("z-1", "Which hour?")["type"] == "ack"
    assert mert.chat_status(first["chat_id"]).json()["can_write"] is True

    # Rejection: the post stays open, the chat becomes read-only for BOTH, history stays.
    assert zeynep.post(f"/requests/{first['id']}/reject").status_code == 200
    assert pushes.statuses(mert)[-1] == "REJECTED"
    assert post["id"] in mert.feed_ids()
    for member in (zeynep, mert):
        assert member.chat_status(first["chat_id"]).json()["can_write"] is False
        assert member.history(first["chat_id"]) == ["First try", "Which hour?"]
    with mert.chat(first["chat_id"]) as requester_ws:
        assert requester_ws.receive() == {"type": "chat_read_only"}
        assert requester_ws.say("m-1", "Hello?")["code"] == "CHAT_READ_ONLY"
    assert error_code(zeynep.post(f"/requests/{first['id']}/accept")) == "REQUEST_NOT_PENDING"

    # A rejected requester may ask again; the new request has its own, writable chat.
    second = mert.request_to_join(post["id"], "Second try")
    assert second.status_code == 201
    second = second.json()
    assert second["chat_id"] != first["chat_id"]
    assert mert.chat_status(second["chat_id"]).json()["can_write"] is True
    assert [r["status"] for r in mert.sent_requests()] == ["PENDING", "REJECTED"]  # newest first

    # Withdrawal (FR-26): the request and its chat are gone, the owner's inbox is empty of it.
    assert mert.delete(f"/requests/{second['id']}").status_code == 204
    assert mert.chat_status(second["chat_id"]).status_code == 404
    assert [r["id"] for r in zeynep.incoming(post["id"])] == [first["id"]]
    assert error_code(mert.delete(f"/requests/{first['id']}")) == "REQUEST_NOT_PENDING"  # only pending
    assert mert.request_to_join(post["id"], "Third try").status_code == 201  # and again


# E2E-03
def test_cancelled_match_reopens_the_post_and_makes_the_chat_read_only(
    api, db, signup, venues, pushes, clock
):
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    for member in (zeynep, mert, ali):
        member.register_device()
    post = zeynep.create_post("Library", venues.library, start="16:00", end="18:00")
    declined = ali.request_to_join(post["id"], "Me too").json()
    matched = mert.request_to_join(post["id"], "Count me in").json()
    zeynep.post(f"/requests/{matched['id']}/accept")
    assert post["id"] not in ali.feed_ids()
    pushes.sent.clear()

    # FR-27: before the time window starts either member can cancel.
    match_id = next(r["match_id"] for r in mert.sent_requests() if r["id"] == matched["id"])
    assert error_code(ali.post(f"/matches/{match_id}/cancel")) == "MATCH_FORBIDDEN"
    assert mert.post(f"/matches/{match_id}/cancel").status_code == 204
    assert pushes.statuses(zeynep) == ["CANCELLED"]  # the other member is notified
    assert post["id"] in ali.feed_ids()  # open again, back in the feed
    assert zeynep.get("/activities/mine").json()[0]["status"] == "OPEN"
    states = {r["requester_id"]: r["status"] for r in zeynep.incoming(post["id"])}
    assert states == {mert.id: "CANCELLED", ali.id: "REJECTED"}  # earlier declines stay declined
    for member in (zeynep, mert):
        assert member.chat_status(matched["chat_id"]).json()["can_write"] is False  # read-only
        assert "Count me in" in member.history(matched["chat_id"])
    assert count(db, Match) == 0

    # The owner can now take another request, and that match can no longer be cancelled
    # once the time window has started (the members are expected at the venue).
    ali_again = ali.request_to_join(post["id"], "Still free?").json()
    assert zeynep.post(f"/requests/{ali_again['id']}/accept").status_code == 200
    clock.set(TODAY, 16, 0)
    new_match = next(r["match_id"] for r in ali.sent_requests() if r["id"] == ali_again["id"])
    refused = zeynep.post(f"/matches/{new_match}/cancel")
    assert refused.status_code == 409 and error_code(refused) == "ACTIVITY_STARTED"
    assert declined["id"] != ali_again["id"]


# E2E-04
def test_deleting_posts_removes_their_requests_and_chats(api, db, signup, venues, pushes):
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    for member in (zeynep, mert, ali):
        member.register_device()

    # FR-08: deleting an open post deletes its pending requests and their chats.
    open_post = zeynep.create_post("Cafeteria", venues.cafeteria, day=TOMORROW, start="12:00", end="13:00")
    pending = mert.request_to_join(open_post["id"], "Lunch?").json()
    assert zeynep.delete(f"/activities/{open_post['id']}").status_code == 204
    assert mert.chat_status(pending["chat_id"]).status_code == 404
    assert mert.sent_requests() == []

    # FR-28: deleting a closed post cancels the match first (the requester is told),
    # then removes the post, its requests, and its chats.
    closed = zeynep.create_post("Library", venues.library, day=TOMORROW, start="10:00", end="11:00")
    request = mert.request_to_join(closed["id"], "Study together?").json()
    other = ali.request_to_join(closed["id"], "Me too?").json()
    zeynep.post(f"/requests/{request['id']}/accept")
    pushes.sent.clear()
    assert zeynep.delete(f"/activities/{closed['id']}").status_code == 204
    assert pushes.statuses(mert) == ["CANCELLED"]
    assert count(db, ActivityPost) == 0
    for model in (JoinRequest, Match, Chat, Message):
        assert count(db, model) == 0, model.__name__
    assert ali.chat_status(other["chat_id"]).status_code == 404
    assert rows(db, ActivityPost) == []
