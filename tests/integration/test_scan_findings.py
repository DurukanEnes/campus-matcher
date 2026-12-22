"""Regression tests for the defects found in the scan of 22 December 2026."""

from datetime import UTC, datetime, time, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DataError

from app.activities.service import now_local
from app.auth import registration
from app.database.models import ActivityPost, Chat, JoinRequest, Match, User, Venue
from app.errors import data_error_handler
from app.moderation import service as moderation

TOMORROW = timedelta(days=1)


def error_code(response):
    return response.json()["detail"]["code"]


@pytest.fixture
def make_request(db, make_user, make_venue):
    """A pending request with its chat for an open post of 10:00-11:00."""

    def _make(planned_date, owner=None, requester=None):
        owner = owner or make_user(email="owner@itu.edu.tr", display_name="Owner")
        requester = requester or make_user(email="requester@itu.edu.tr", display_name="Requester")
        venue = db.query(Venue).first() or make_venue()
        post = ActivityPost(
            owner_id=owner.id, category_id=venue.category_id, venue_id=venue.id,
            planned_date=planned_date, start_time=time(10, 0), end_time=time(11, 0), status="OPEN",
        )
        db.add(post)
        db.flush()
        request = JoinRequest(activity_id=post.id, requester_id=requester.id, request_message="Hi", status="PENDING")
        db.add(request)
        db.flush()
        db.add(Chat(join_request_id=request.id))
        db.commit()
        return owner, requester, post, request

    return _make


# --- Chat: read-only while the client was offline (FR-16) ----------------------------


def test_connecting_to_a_read_only_chat_says_so_at_once(client, make_chat, auth_headers):
    ctx = make_chat(planned_date=now_local().date() + TOMORROW)
    assert client.post(f"/matches/{ctx.match.id}/cancel", headers=auth_headers(ctx.owner)).status_code == 204
    token = auth_headers(ctx.requester)["Authorization"].removeprefix("Bearer ")
    with client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json() == {"type": "auth_ok"}
        assert ws.receive_json() == {"type": "chat_read_only"}


def test_a_message_with_a_nul_character_is_refused(client, make_chat, auth_headers):
    ctx = make_chat()
    token = auth_headers(ctx.requester)["Authorization"].removeprefix("Bearer ")
    with client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json() == {"type": "auth_ok"}
        ws.send_json({"type": "message", "client_message_id": "c-1", "content": "a\x00b"})
        assert ws.receive_json()["code"] == "INVALID_MESSAGE"


# --- Suspension (FR-22, FR-23) -------------------------------------------------------


@pytest.mark.parametrize(
    ("first", "second", "days"),
    [("PERMANENT", "1_DAY", None), ("7_DAYS", "1_DAY", 7), ("1_DAY", "7_DAYS", 7), ("1_DAY", "PERMANENT", None)],
)
def test_a_second_suspension_never_shortens_the_first(db, make_user, first, second, days):
    admin, member = make_user(email="admin@itu.edu.tr", role="ADMIN"), make_user()
    now = datetime.now(UTC)
    moderation.suspend_user(db, admin, member.id, first, now=now)
    until = moderation.suspend_user(db, admin, member.id, second, now=now).suspended_until
    assert (until and until.replace(tzinfo=UTC)) == (now + timedelta(days=days) if days else None)


def test_a_new_suspension_after_an_ended_one_has_its_own_length(db, make_user):
    admin, member = make_user(email="admin@itu.edu.tr", role="ADMIN"), make_user()
    now = datetime.now(UTC)
    moderation.suspend_user(db, admin, member.id, "7_DAYS", now=now - timedelta(days=8))
    out = moderation.suspend_user(db, admin, member.id, "1_DAY", now=now)
    assert out.suspended_until.replace(tzinfo=UTC) == now + TOMORROW


def test_an_ended_suspension_is_not_shown_to_the_administrator(client, db, make_user, auth_headers):
    admin, member = make_user(email="admin@itu.edu.tr", role="ADMIN"), make_user()
    reporter = make_user(email="reporter@itu.edu.tr")
    body = {"reported_user_id": member.id, "reason": "SPAM"}
    assert client.post("/reports", json=body, headers=auth_headers(reporter)).status_code == 201
    moderation.suspend_user(db, admin, member.id, "1_DAY", now=datetime.now(UTC) - timedelta(days=2))
    shown = client.get("/admin/reports", headers=auth_headers(admin)).json()[0]["reported_member"]
    assert (shown["status"], shown["suspended_until"]) == ("ACTIVE", None)


# --- Registration (FR-02) ------------------------------------------------------------


def test_register_does_not_promise_a_code_it_cannot_send(db, outbox):
    start = datetime.now(UTC)
    for sent in range(5):
        registration.register(db, "z@itu.edu.tr", "campus123", "Z", now=start + timedelta(minutes=11 * sent))
    # The hourly limit is reached, but the fifth code (minute 44) still works at minute 50.
    assert registration.register(db, "z@itu.edu.tr", "campus123", "Z", now=start + timedelta(minutes=50))
    with pytest.raises(registration.CodeRateLimited) as exc:
        registration.register(db, "z@itu.edu.tr", "campus123", "Z", now=start + timedelta(minutes=57))
    assert exc.value.retry_after_seconds == 180
    assert len(outbox) == 5


# --- Requests and matches ------------------------------------------------------------


def test_a_request_for_an_ended_activity_can_only_be_declined(client, db, make_request, auth_headers):
    owner, _, _post, request = make_request(now_local().date() - TOMORROW)
    headers = auth_headers(owner)
    accepted = client.post(f"/requests/{request.id}/accept", headers=headers)
    assert (accepted.status_code, error_code(accepted)) == (409, "ACTIVITY_NOT_OPEN")
    assert db.query(Match).count() == 0
    assert client.post(f"/requests/{request.id}/reject", headers=headers).status_code == 200


def test_the_inbox_holds_the_requests_of_every_own_post(client, make_request, make_user, auth_headers):
    day = now_local().date()
    owner, requester, later, second = make_request(day + 2 * TOMORROW)
    _, _, sooner, first = make_request(day + TOMORROW, owner=owner, requester=requester)
    make_request(day + TOMORROW, owner=make_user(email="other@itu.edu.tr"), requester=requester)

    inbox = client.get("/requests/incoming", headers=auth_headers(owner)).json()
    assert [item["id"] for item in inbox] == [first.id, second.id]
    single = [
        item
        for post in (sooner, later)
        for item in client.get(f"/activities/{post.id}/requests", headers=auth_headers(owner)).json()
    ]
    assert inbox == single
    assert client.get("/requests/incoming", headers=auth_headers(requester)).json() == []
    assert client.get("/requests/incoming").status_code == 401


@pytest.mark.parametrize("action", ["delete_post", "delete_account", "suspend"])
def test_a_match_without_an_accepted_request_does_not_stop_a_deletion(
    client, db, make_chat, make_user, auth_headers, action
):
    ctx = make_chat(planned_date=now_local().date() + TOMORROW)
    db.get(JoinRequest, ctx.match.join_request_id).status = "REJECTED"
    db.commit()
    post_id, owner_id, headers = ctx.post.id, ctx.owner.id, auth_headers(ctx.owner)
    if action == "delete_post":
        response = client.delete(f"/activities/{post_id}", headers=headers)
    elif action == "delete_account":
        response = client.request("DELETE", "/users/me", json={"password": "campus123"}, headers=headers)
    else:
        admin = make_user(email="admin@itu.edu.tr", role="ADMIN")
        response = client.post(
            f"/admin/users/{owner_id}/suspend", json={"duration": "1_DAY"}, headers=auth_headers(admin)
        )
    assert response.status_code in (200, 204)
    db.expire_all()
    assert db.get(ActivityPost, post_id) is None
    assert db.query(Match).count() == 0
    assert (db.get(User, owner_id) is None) == (action == "delete_account")


# --- Values the API cannot use -------------------------------------------------------


@pytest.mark.parametrize("field", ["start_time", "end_time"])
def test_a_time_with_a_utc_offset_is_refused(client, make_user, make_venue, auth_headers, field):
    body = {
        "category": "Library", "venue_id": make_venue().id, "start_time": "10:00", "end_time": "11:00",
        "planned_date": str(now_local().date() + TOMORROW),
    }
    headers = auth_headers(make_user())
    created = client.post("/activities", json=body, headers=headers)
    assert created.status_code == 201
    refused = client.post("/activities", json={**body, field: "10:30:00Z"}, headers=headers)
    assert (refused.status_code, error_code(refused)) == (422, "VALIDATION_ERROR")
    edited = client.patch(f"/activities/{created.json()['id']}", json={field: "10:30:00Z"}, headers=headers)
    assert (edited.status_code, error_code(edited)) == (422, "VALIDATION_ERROR")


def test_a_value_the_database_refuses_is_a_422():
    app = FastAPI()
    app.add_exception_handler(DataError, data_error_handler)

    @app.get("/")
    def fail():
        raise DataError("INSERT", {}, ValueError("NUL"))

    response = TestClient(app).get("/")
    assert (response.status_code, error_code(response)) == (422, "VALIDATION_ERROR")
