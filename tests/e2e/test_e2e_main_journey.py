"""E2E-01: the official main flow of WBS-10.2a, in one journey:

register -> create post -> join request -> match -> chat -> report -> end-of-day deletion.

FR-16 (updated behaviour): the chat is created with the join request, stays
writable while the request is pending or matched, and is read-only after a rejection.
Field-level validation is not repeated here; the per-feature suites own it.
"""

from datetime import date

from app.activities import cleanup
from app.database.models import ActivityPost, Chat, JoinRequest, Match, Message, Report
from e2e.e2e_support import (
    ALI,
    MERT,
    TODAY,
    ZEYNEP,
    count,
    error_code,
    eventually,
    rows,
)


# E2E-01
def test_register_post_request_match_chat_report_end_of_day(
    api, db, sessions, signup, venues, admin, pushes, clock
):
    # --- FR-01, FR-02, FR-03: sign up, verify, stay signed in ---------------------------
    zeynep, mert, ali = signup(ZEYNEP), signup(MERT), signup(ALI)
    assert zeynep.get("/auth/me").json()["email"] == ZEYNEP[0]
    zeynep.renew()  # the app refreshes its session between launches
    assert zeynep.get("/auth/me").status_code == 200
    for member in (zeynep, mert, ali):
        member.register_device()

    # --- FR-05, FR-34: profile --------------------------------------------------------
    updated = zeynep.patch(
        "/users/me/profile",
        json={"faculty": "Computer and Informatics", "interests": ["Studying"]},
    )
    assert updated.status_code == 200
    assert mert.get(f"/users/{zeynep.id}/profile").json()["faculty"] == "Computer and Informatics"

    # --- FR-06, FR-10, FR-11, FR-12: publish a post and find it in the feed --------------
    listed = zeynep.get("/venues/", params={"category": "Library"}).json()
    assert [v["id"] for v in listed] == [venues.library.id]
    post = zeynep.create_post("Library", venues.library, note="Studying for finals")
    assert post["status"] == "OPEN"
    assert [p["id"] for p in zeynep.get("/activities/mine").json()] == [post["id"]]
    assert post["id"] not in zeynep.feed_ids()  # never one's own post
    item = next(i for i in mert.feed() if i["id"] == post["id"])
    assert item["owner_name"] == "Zeynep"
    assert post["id"] in mert.feed_ids(category="Library", venue=venues.library.name, **{"from": 16, "to": 18})
    assert post["id"] not in mert.feed_ids(category="Gym")

    # --- FR-13: join requests; the chat exists as soon as the request is sent -----------
    ali_request = ali.request_to_join(post["id"], "Me too?")
    assert ali_request.status_code == 201
    mert_request = mert.request_to_join(post["id"], "Can I join you?")
    assert mert_request.status_code == 201
    mert_request, ali_request = mert_request.json(), ali_request.json()
    assert mert_request["status"] == "PENDING" and mert_request["chat_id"]
    assert error_code(mert.request_to_join(post["id"])) == "REQUEST_ALREADY_EXISTS"
    assert pushes.types(zeynep) == ["JOIN_REQUEST", "JOIN_REQUEST"]  # FR-18

    # --- FR-14: the owner sees every request with message and profile ---------------------
    inbox = {r["requester_id"]: r for r in zeynep.incoming(post["id"])}
    assert inbox[mert.id]["request_message"] == "Can I join you?"
    assert inbox[mert.id]["chat_id"] == mert_request["chat_id"]
    assert inbox[mert.id]["requester_profile"]["full_name"] == "Mert"

    # --- FR-16, FR-17: both can write while the request is pending ----------------------
    chat_id = mert_request["chat_id"]
    assert mert.chat_status(chat_id).json()["can_write"] is True
    with zeynep.chat(chat_id) as owner_ws, mert.chat(chat_id) as requester_ws:
        assert owner_ws.say("z-1", "Hi Mert, second floor?")["type"] == "ack"
        assert requester_ws.receive()["message"]["content"] == "Hi Mert, second floor?"
        assert requester_ws.say("m-1", "Sounds good")["type"] == "ack"
        assert owner_ws.receive()["message"]["content"] == "Sounds good"
    assert mert.history(chat_id) == ["Can I join you?", "Hi Mert, second floor?", "Sounds good"]
    pushes.sent.clear()

    # --- FR-15: accepting creates the match, closes the post, declines the others -----------
    accepted = zeynep.post(f"/requests/{mert_request['id']}/accept")
    assert accepted.status_code == 200
    assert accepted.json()["chat_id"] == chat_id  # the same chat continues
    assert post["id"] not in ali.feed_ids()  # a closed post leaves the feed
    assert zeynep.get("/activities/mine").json()[0]["status"] == "MATCHED"
    by_requester = {r["requester_id"]: r["status"] for r in zeynep.incoming(post["id"])}
    assert by_requester == {mert.id: "ACCEPTED", ali.id: "REJECTED"}
    assert pushes.statuses(mert) == ["ACCEPTED"]  # FR-18
    assert pushes.statuses(ali) == ["REJECTED"]

    # --- FR-16: a declined request's chat is read-only, a matched chat stays writable ----
    ali_chat = ali_request["chat_id"]
    assert ali.chat_status(ali_chat).json()["can_write"] is False
    assert ali.history(ali_chat) == ["Me too?"]
    with ali.chat(ali_chat) as declined_ws:
        assert declined_ws.receive() == {"type": "chat_read_only"}
        assert declined_ws.say("a-1", "Hello?")["code"] == "CHAT_READ_ONLY"
    assert mert.chat_status(chat_id).json()["can_write"] is True

    # --- FR-17, FR-18: an offline member is pushed, and catches up from history -------------
    pushes.sent.clear()
    with mert.chat(chat_id) as requester_ws:
        assert requester_ws.say("m-2", "I am at the entrance")["type"] == "ack"
        # The server pushes after it has acknowledged the message. Keep the socket open until
        # the push is seen: the TestClient abandons the server task as soon as the socket closes.
        assert eventually(lambda: pushes.types(zeynep)) == ["MESSAGE"]
    assert all("entrance" not in str(p.model_dump()) for p in pushes.to(zeynep))  # no text in pushes
    assert zeynep.history(chat_id, after_id=3)[-1] == "I am at the entrance"

    # --- FR-21, FR-22: Mert reports the post; the administrator sees it with its evidence ----
    created = mert.report(post_id=post["id"], reason="SPAM", details="Not a real plan")
    assert created.status_code == 201
    listed = admin.get("/admin/reports").json()
    assert [r["id"] for r in listed] == [created.json()["id"]]
    detail = admin.get(f"/admin/reports/{created.json()['id']}").json()
    assert detail["evidence"]["post"]["id"] == post["id"]
    assert "I am at the entrance" in [m["content"] for m in detail["evidence"]["messages"]]

    # --- FR-09, FR-16: 23:59 deletes the day's activity and tells the open chats ------------
    clock.set(TODAY, 23, 59)
    with zeynep.chat(chat_id) as owner_ws:
        session = sessions()
        try:
            assert cleanup.delete_expired_posts(session, TODAY) == 1
        finally:
            session.close()
        assert owner_ws.receive() == {"type": "activity_ended"}
    assert count(db, ActivityPost) == 0
    for model in (JoinRequest, Match, Chat, Message):
        assert count(db, model) == 0, model.__name__
    assert zeynep.chat_status(chat_id).status_code == 404

    # --- FR-29: ... but the open report keeps its evidence (details: test_e2e_report_evidence) --
    assert admin.get(f"/admin/reports/{created.json()['id']}").json()["evidence"] is not None
    assert [r.status for r in rows(db, Report)] == ["PENDING"]
    assert date(2026, 12, 16) == TODAY  # the journey ran on the fixed test day
