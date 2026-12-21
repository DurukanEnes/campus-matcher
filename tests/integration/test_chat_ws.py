"""WebSocket chat (WBS-6.1): real-time delivery, first-frame authentication,
persistence, de-duplication, push for an offline member, and the end of the day."""

import asyncio
import time as clock
from datetime import date, timedelta
from datetime import time as clock_time

import pg_support
import pytest
from conftest import DEFAULT_PASSWORD, _sqlite_metadata
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from starlette.websockets import WebSocketDisconnect

from app import main
from app.activities import cleanup
from app.activities.service import now_local
from app.auth import mailer
from app.auth import service as auth_service
from app.chat import access, router
from app.chat.schemas import (
    CLOSE_ACTIVITY_ENDED,
    CLOSE_CHAT_NOT_FOUND,
    CLOSE_FORBIDDEN,
    CLOSE_UNAUTHENTICATED,
)
from app.database.dependencies import get_db
from app.database.models import ActivityPost, Block, Chat, JoinRequest, Message


@pytest.fixture
def db(tmp_path):
    """Use separate SQLite connections so concurrent sessions do not share a transaction."""
    if pg_support.enabled():  # opt-in PostgreSQL (WBS-10.2b); SQLite stays the default
        session = pg_support.open_session()
        try:
            yield session
        finally:
            session.close()
        return
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'websocket.sqlite').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
    _sqlite_metadata().create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def ws_client(db, monkeypatch):
    """One event loop, but an independent database session for every connection."""

    async def idle():
        await asyncio.sleep(3600)

    monkeypatch.setattr(main.cleanup, "run_forever", idle)
    new_session = sessionmaker(bind=db.get_bind(), autoflush=False)

    def get_test_db():
        session = new_session()
        try:
            yield session
        finally:
            session.close()

    main.app.dependency_overrides[get_db] = get_test_db
    with TestClient(main.app) as client:
        yield client
    main.app.dependency_overrides.clear()


@pytest.fixture
def token_for(db, auth_headers):
    return lambda user: auth_headers(user)["Authorization"].split()[1]


@pytest.fixture
def pushes(monkeypatch):
    sent = []
    monkeypatch.setattr(
        router, "send_to_user", lambda db, user_id, payload: sent.append((user_id, payload))
    )
    return sent


def authenticate(ws, token):
    ws.send_json({"type": "auth", "token": token})
    assert ws.receive_json() == {"type": "auth_ok"}


def send_message(ws, client_message_id, content):
    ws.send_json({"type": "message", "client_message_id": client_message_id, "content": content})


def expect_close(ws):
    with pytest.raises(WebSocketDisconnect) as closed:
        ws.receive_json()
    return closed.value.code


# --- real-time delivery ------------------------------------------------------


def test_a_message_reaches_the_other_member_in_real_time(
    ws_client, make_chat, token_for, db, pushes
):
    ctx = make_chat()
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        started = clock.perf_counter()
        send_message(owner_ws, "c-1", "  See you at the second floor  ")
        pushed = requester_ws.receive_json()
        elapsed = clock.perf_counter() - started
        ack = owner_ws.receive_json()

    assert elapsed < 2  # NFR-07
    assert pushed["type"] == "message"
    assert pushed["message"]["content"] == "See you at the second floor"
    assert pushed["message"]["sender_id"] == ctx.owner.id
    assert ack["type"] == "ack"
    assert ack["duplicate"] is False
    assert ack["message"]["id"] == pushed["message"]["id"]
    assert ack["message"]["client_message_id"] == "c-1"
    stored = db.query(Message).filter_by(client_message_id="c-1").one()
    assert stored.content == "See you at the second floor"
    assert pushes == []  # the partner was online


def test_both_members_can_talk_back_and_forth(ws_client, make_chat, token_for):
    ctx = make_chat()
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        send_message(requester_ws, "r-1", "Library, second floor?")
        assert owner_ws.receive_json()["message"]["content"] == "Library, second floor?"
        assert requester_ws.receive_json()["type"] == "ack"
        send_message(owner_ws, "o-1", "Yes, near the entrance")
        assert requester_ws.receive_json()["message"]["content"] == "Yes, near the entrance"
        assert owner_ws.receive_json()["type"] == "ack"


def test_messages_of_another_chat_are_not_delivered(ws_client, make_chat, token_for, db):
    first = make_chat()
    second = make_chat(owner_email="o2@itu.edu.tr", requester_email="r2@itu.edu.tr")
    with (
        ws_client.websocket_connect(f"/ws/chats/{first.chat.id}") as first_ws,
        ws_client.websocket_connect(f"/ws/chats/{second.chat.id}") as second_ws,
    ):
        authenticate(first_ws, token_for(first.owner))
        authenticate(second_ws, token_for(second.owner))

        send_message(first_ws, "c-1", "Only for the first chat")
        send_message(second_ws, "c-2", "Only for the second chat")
        assert first_ws.receive_json()["type"] == "ack"
        assert second_ws.receive_json()["type"] == "ack"

    first_messages = db.query(Message).filter_by(chat_id=first.chat.id).order_by(Message.id).all()
    second_messages = db.query(Message).filter_by(chat_id=second.chat.id).order_by(Message.id).all()
    assert [message.content for message in first_messages] == ["Can I join you?", "Only for the first chat"]
    assert [message.content for message in second_messages] == ["Can I join you?", "Only for the second chat"]


# --- first-frame authentication ---------------------------------------------


def test_no_first_frame_within_the_timeout_closes_the_socket(
    ws_client, make_chat, monkeypatch
):
    ctx = make_chat()
    monkeypatch.setattr(router, "AUTH_TIMEOUT_SECONDS", 0.2)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "message", "client_message_id": "c-1", "content": "before auth"},
        {"type": "auth"},
        {"type": "auth", "token": ""},
        {"type": "auth", "token": "not-a-jwt"},
        ["auth"],
    ],
)
def test_a_wrong_first_frame_or_token_closes_the_socket(ws_client, make_chat, db, frame):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json(frame)
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED
    assert db.query(Message).filter_by(chat_id=ctx.chat.id).count() == 1  # only the first message


def test_a_first_frame_that_is_not_json_closes_the_socket(ws_client, make_chat):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_text("hello")
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED


def test_a_suspended_member_cannot_authenticate(ws_client, make_chat, token_for, db):
    ctx = make_chat()
    token = token_for(ctx.owner)
    ctx.owner.status = "SUSPENDED"
    db.commit()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED


def test_the_token_is_not_accepted_in_the_url(ws_client, make_chat, token_for):
    ctx = make_chat()
    token = token_for(ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}?token={token}") as ws:
        ws.send_json({"type": "message", "client_message_id": "c-1", "content": "hi"})
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED


# --- who may join (NFR-04) ---------------------------------------------------


def test_a_third_member_is_refused(ws_client, make_chat, make_user, token_for):
    ctx = make_chat()
    stranger = make_user(email="stranger@itu.edu.tr")
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json({"type": "auth", "token": token_for(stranger)})
        assert expect_close(ws) == CLOSE_FORBIDDEN


def test_an_unknown_chat_is_refused(ws_client, make_user, token_for):
    user = make_user()
    with ws_client.websocket_connect("/ws/chats/9999") as ws:
        ws.send_json({"type": "auth", "token": token_for(user)})
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


def test_access_is_asked_again_before_every_message(
    ws_client, make_chat, token_for, monkeypatch, db
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))

        monkeypatch.setattr(
            router,
            "resolve_chat_access",
            lambda db, chat_id, user_id: access.ChatAccess(True, False, "READ_ONLY"),
        )
        send_message(ws, "c-1", "Can you read this?")
        error = ws.receive_json()
        assert (error["type"], error["code"]) == ("error", "CHAT_READ_ONLY")

        monkeypatch.setattr(
            router,
            "resolve_chat_access",
            lambda db, chat_id, user_id: access.ChatAccess(False, False, "NOT_A_PARTICIPANT"),
        )
        send_message(ws, "c-2", "Still here?")
        assert expect_close(ws) == CLOSE_FORBIDDEN

    assert db.query(Message).filter(Message.client_message_id.isnot(None)).count() == 0


def test_a_chat_deleted_while_connected_closes_the_socket(
    ws_client, make_chat, token_for, monkeypatch
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        monkeypatch.setattr(router, "resolve_chat_access", lambda db, chat_id, user_id: None)
        send_message(ws, "c-1", "Anyone?")
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


# --- invalid frames ----------------------------------------------------------


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "message", "client_message_id": "c-1", "content": ""},
        {"type": "message", "client_message_id": "c-1", "content": "   "},
        {"type": "message", "client_message_id": "c-1", "content": "x" * 1001},
        {"type": "message", "content": "no client id"},
        {"type": "message", "client_message_id": "", "content": "empty client id"},
        {"type": "message", "client_message_id": "x" * 65, "content": "long client id"},
        {"type": "unknown"},
        {"no": "type"},
    ],
)
def test_an_invalid_frame_gets_an_error_and_the_socket_stays_open(
    ws_client, make_chat, token_for, db, frame
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))

        ws.send_json(frame)
        assert ws.receive_json()["type"] == "error"

        send_message(ws, "c-ok", "Still works")
        assert ws.receive_json()["type"] == "ack"
    assert db.query(Message).filter(Message.client_message_id.isnot(None)).count() == 1


def test_a_frame_that_is_not_json_gets_an_error(ws_client, make_chat, token_for):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))

        ws.send_text("not json")

        assert ws.receive_json()["code"] == "INVALID_FRAME"


# --- de-duplication (NFR-10) -------------------------------------------------


def test_a_resent_message_is_stored_once_and_not_delivered_twice(
    ws_client, make_chat, token_for, db
):
    ctx = make_chat()
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        send_message(owner_ws, "c-1", "Hello")
        first_ack = owner_ws.receive_json()
        assert requester_ws.receive_json()["type"] == "message"

        send_message(owner_ws, "c-1", "Hello")  # the client never saw the first ack
        second_ack = owner_ws.receive_json()

        send_message(owner_ws, "c-2", "Next")  # proves nothing else was queued for the partner
        owner_ws.receive_json()
        assert requester_ws.receive_json()["message"]["content"] == "Next"

    assert second_ack["duplicate"] is True
    assert second_ack["message"]["id"] == first_ack["message"]["id"]
    assert db.query(Message).filter_by(client_message_id="c-1").count() == 1


def test_a_resend_after_a_reconnect_is_stored_once(ws_client, make_chat, token_for, db):
    ctx = make_chat()
    token = token_for(ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token)
        send_message(ws, "c-1", "Hello")
        first_ack = ws.receive_json()

    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token)
        send_message(ws, "c-1", "Hello")
        second_ack = ws.receive_json()

    assert (first_ack["duplicate"], second_ack["duplicate"]) == (False, True)
    assert db.query(Message).filter_by(client_message_id="c-1").count() == 1


# --- offline member ----------------------------------------------------------


def test_an_offline_partner_gets_a_push_without_the_text_and_reads_the_history(
    ws_client, make_chat, token_for, pushes
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        send_message(ws, "c-1", "Secret meeting point")
        ws.receive_json()  # ack
        ws.send_json({"type": "unknown"})  # answered after the message was fully handled
        assert ws.receive_json()["type"] == "error"

    assert len(pushes) == 1
    user_id, payload = pushes[0]
    assert user_id == ctx.requester.id
    assert payload.type == "MESSAGE"
    assert payload.data == {"chat_id": str(ctx.chat.id), "request_id": str(ctx.match.join_request_id)}
    assert "Secret meeting point" not in payload.title + payload.body

    history = ws_client.get(
        f"/chats/{ctx.chat.id}/messages",
        headers={"Authorization": f"Bearer {token_for(ctx.requester)}"},
    ).json()
    assert [m["content"] for m in history] == ["Can I join you?", "Secret meeting point"]


def test_a_failing_push_does_not_break_the_chat(ws_client, make_chat, token_for, monkeypatch):
    ctx = make_chat()

    def broken(db, user_id, payload):
        raise RuntimeError("FCM is down")

    monkeypatch.setattr(router, "send_to_user", broken)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        send_message(ws, "c-1", "Hello")
        assert ws.receive_json()["type"] == "ack"
        send_message(ws, "c-2", "Hello again")
        assert ws.receive_json()["type"] == "ack"


# --- end of the day (FR-16) --------------------------------------------------


def test_open_chats_are_told_that_the_activity_ended(ws_client, make_chat, token_for, db):
    ctx = make_chat(planned_date=date(2026, 12, 7))
    chat_id = ctx.chat.id
    with (
        ws_client.websocket_connect(f"/ws/chats/{chat_id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{chat_id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        assert cleanup.delete_expired_posts(db, date(2026, 12, 7)) == 1

        for ws in (owner_ws, requester_ws):
            assert ws.receive_json() == {"type": "activity_ended"}
            assert expect_close(ws) == CLOSE_ACTIVITY_ENDED

    assert db.query(Message).filter_by(chat_id=chat_id).count() == 0


def test_a_deleted_chat_cannot_be_opened_again(ws_client, make_chat, token_for, db):
    ctx = make_chat(planned_date=date(2026, 12, 7))
    token = token_for(ctx.owner)
    chat_id = ctx.chat.id
    cleanup.delete_expired_posts(db, date(2026, 12, 7))

    with ws_client.websocket_connect(f"/ws/chats/{chat_id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


# --- chat access rules (WBS-6.1: join requests and matches) ----------------------


def _open_post(db, make_user, make_venue):
    owner = make_user(email="owner2@itu.edu.tr", display_name="Owner2")
    venue = make_venue(name="Gym")
    post = ActivityPost(
        owner_id=owner.id,
        category_id=venue.category_id,
        venue_id=venue.id,
        planned_date=now_local().date() + timedelta(days=1),  # a post that has ended cannot be joined
        start_time=clock_time(10, 0),
        end_time=clock_time(11, 0),
        status="OPEN",
    )
    db.add(post)
    db.commit()
    return owner, post


def test_a_chat_exists_before_and_after_the_owner_accepts_a_request(
    ws_client, db, make_user, make_venue, auth_headers, token_for, pushes
):
    owner, post = _open_post(db, make_user, make_venue)
    chosen = make_user(email="chosen@itu.edu.tr", display_name="Chosen")
    other = make_user(email="other@itu.edu.tr", display_name="Other")
    for member, text in ((chosen, "Count me in"), (other, "Me too")):
        response = ws_client.post(
            f"/activities/{post.id}/requests",
            json={"request_message": text},
            headers=auth_headers(member),
        )
        assert response.status_code == 201

    assert db.query(Chat).count() == 2
    chosen_request = db.query(JoinRequest).filter_by(requester_id=chosen.id).one()

    accepted = ws_client.post(
        f"/requests/{chosen_request.id}/accept", headers=auth_headers(owner)
    )
    assert accepted.status_code == 200
    chat_id = accepted.json()["chat_id"]

    history = ws_client.get(f"/chats/{chat_id}/messages", headers=auth_headers(owner))
    assert [m["content"] for m in history.json()] == ["Count me in"]
    # the declined requester has no part in the chat
    assert ws_client.get(f"/chats/{chat_id}", headers=auth_headers(other)).status_code == 403
    with ws_client.websocket_connect(f"/ws/chats/{chat_id}") as ws:
        ws.send_json({"type": "auth", "token": token_for(other)})
        assert expect_close(ws) == CLOSE_FORBIDDEN
    with (
        ws_client.websocket_connect(f"/ws/chats/{chat_id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{chat_id}") as chosen_ws,
    ):
        authenticate(owner_ws, token_for(owner))
        authenticate(chosen_ws, token_for(chosen))
        send_message(owner_ws, "c-1", "Second floor?")
        assert chosen_ws.receive_json()["message"]["content"] == "Second floor?"


def test_a_pending_request_has_a_writable_chat(ws_client, db, make_user, make_venue, auth_headers, token_for):
    owner, post = _open_post(db, make_user, make_venue)
    requester = make_user(email="asker@itu.edu.tr")
    ws_client.post(
        f"/activities/{post.id}/requests",
        json={"request_message": "Hi"},
        headers=auth_headers(requester),
    )

    response = ws_client.get("/chats/1", headers=auth_headers(owner))
    assert response.status_code == 200
    assert response.json()["can_write"] is True
    with (
        ws_client.websocket_connect("/ws/chats/1") as owner_ws,
        ws_client.websocket_connect("/ws/chats/1") as requester_ws,
    ):
        authenticate(owner_ws, token_for(owner))
        authenticate(requester_ws, token_for(requester))
        send_message(owner_ws, "pending-1", "Hello there")
        assert requester_ws.receive_json()["message"]["content"] == "Hello there"


def test_a_member_who_loses_access_while_connected_cannot_send_or_receive(
    ws_client, make_chat, token_for, db
):
    ctx = make_chat()
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        db.add(Block(blocker_id=ctx.owner.id, blocked_id=ctx.requester.id))
        db.commit()

        send_message(requester_ws, "c-1", "Hello?")
        assert expect_close(requester_ws) == CLOSE_FORBIDDEN
        send_message(owner_ws, "c-2", "Hello?")
        assert expect_close(owner_ws) == CLOSE_FORBIDDEN

    assert db.query(Message).filter(Message.client_message_id.isnot(None)).count() == 0


def test_a_cancelled_match_is_read_only_over_the_socket_and_the_api(
    ws_client, make_chat, token_for, auth_headers, db
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        db.get(JoinRequest, ctx.match.join_request_id).status = "CANCELLED"
        ctx.post.status = "OPEN"
        db.commit()

        send_message(ws, "c-1", "Still there?")
        error = ws.receive_json()
        assert (error["type"], error["code"]) == ("error", "CHAT_READ_ONLY")

    headers = auth_headers(ctx.owner)
    status = ws_client.get(f"/chats/{ctx.chat.id}", headers=headers)
    assert status.json() == {"chat_id": ctx.chat.id, "can_write": False, "reason_code": "READ_ONLY"}
    history = ws_client.get(f"/chats/{ctx.chat.id}/messages", headers=headers)
    assert [m["content"] for m in history.json()] == ["Can I join you?"]
    assert db.query(Message).filter(Message.client_message_id.isnot(None)).count() == 0


def test_a_suspended_partner_stops_the_other_member_from_writing(
    ws_client, make_chat, token_for, db
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        ctx.requester.status = "SUSPENDED"
        db.commit()

        send_message(ws, "c-1", "Are you there?")
        assert ws.receive_json()["code"] == "CHAT_READ_ONLY"


def test_chat_status_for_a_live_match_and_for_outsiders(
    ws_client, make_chat, make_user, auth_headers
):
    ctx = make_chat()
    stranger = make_user(email="stranger@itu.edu.tr")

    live = ws_client.get(f"/chats/{ctx.chat.id}", headers=auth_headers(ctx.requester))

    assert live.json() == {"chat_id": ctx.chat.id, "can_write": True, "reason_code": None}
    assert ws_client.get(f"/chats/{ctx.chat.id}", headers=auth_headers(stranger)).status_code == 403
    assert ws_client.get("/chats/9999", headers=auth_headers(stranger)).status_code == 404
    assert ws_client.get(f"/chats/{ctx.chat.id}").status_code == 401


def test_a_block_does_not_reveal_itself_in_the_status_answer(
    ws_client, make_chat, auth_headers, db
):
    ctx = make_chat()
    db.add(Block(blocker_id=ctx.owner.id, blocked_id=ctx.requester.id))
    db.commit()

    response = ws_client.get(f"/chats/{ctx.chat.id}", headers=auth_headers(ctx.requester))

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "CHAT_FORBIDDEN"


# --- the login session of an open socket (FR-03, FR-24) ----------------------


def bearer(issued):
    return {"Authorization": f"Bearer {issued.access_token}"}


def log_out(client, issued):
    response = client.post("/auth/logout", json={"refresh_token": issued.refresh_token})
    assert response.status_code == 204, response.text


def reset_password(client, monkeypatch, email):
    codes = []
    monkeypatch.setattr(
        mailer, "send_password_reset_code", lambda to, code, minutes: codes.append(code)
    )
    asked = client.post("/auth/password-reset/request", json={"email": email})
    assert asked.status_code == 204, asked.text
    done = client.post(
        "/auth/password-reset/confirm",
        json={"email": email, "code": codes[-1], "new_password": DEFAULT_PASSWORD + "9"},
    )
    assert done.status_code == 204, done.text


def stored_from_socket(db):
    db.rollback()
    return [m.client_message_id for m in db.query(Message).filter(Message.client_message_id.isnot(None))]


def assert_still_open(ws):
    ws.send_json({"type": "unknown"})
    assert ws.receive_json()["code"] == "INVALID_FRAME"


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "message", "client_message_id": "after", "content": "after logout"},
        {"type": "unknown"},
    ],
)
def test_after_logout_any_frame_closes_the_socket(ws_client, make_chat, db, frame):
    ctx = make_chat()
    issued = auth_service.start_session(db, ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, issued.access_token)
        log_out(ws_client, issued)

        ws.send_json(frame)

        assert expect_close(ws) == CLOSE_UNAUTHENTICATED
    assert stored_from_socket(db) == []


def test_after_logout_a_new_message_is_not_delivered_and_the_socket_is_closed(
    ws_client, make_chat, token_for, db, pushes
):
    ctx = make_chat()
    issued = auth_service.start_session(db, ctx.requester)
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, issued.access_token)
        log_out(ws_client, issued)

        send_message(owner_ws, "c-1", "Hello")

        assert expect_close(requester_ws) == CLOSE_UNAUTHENTICATED  # no frame before it
        assert owner_ws.receive_json()["type"] == "ack"
        assert_still_open(owner_ws)
    assert stored_from_socket(db) == ["c-1"]
    assert [user_id for user_id, _ in pushes] == [ctx.requester.id]  # counts as offline


def test_logout_on_one_device_leaves_the_other_device_connected(
    ws_client, make_chat, token_for, db, pushes
):
    ctx = make_chat()
    phone = auth_service.start_session(db, ctx.requester)
    tablet = auth_service.start_session(db, ctx.requester)
    url = f"/ws/chats/{ctx.chat.id}"
    with (
        ws_client.websocket_connect(url) as owner_ws,
        ws_client.websocket_connect(url) as phone_ws,
        ws_client.websocket_connect(url) as tablet_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(phone_ws, phone.access_token)
        authenticate(tablet_ws, tablet.access_token)
        log_out(ws_client, phone)

        send_message(owner_ws, "o-1", "Hello")
        assert tablet_ws.receive_json()["message"]["content"] == "Hello"
        assert expect_close(phone_ws) == CLOSE_UNAUTHENTICATED
        assert owner_ws.receive_json()["type"] == "ack"
        send_message(tablet_ws, "t-1", "Hi")
        assert owner_ws.receive_json()["message"]["content"] == "Hi"
        assert tablet_ws.receive_json()["type"] == "ack"
        assert_still_open(owner_ws)
    assert pushes == []  # the tablet was online


def test_a_password_reset_closes_the_sockets_of_every_device(
    ws_client, make_chat, token_for, db, monkeypatch, pushes
):
    ctx = make_chat()
    phone = auth_service.start_session(db, ctx.requester)
    tablet = auth_service.start_session(db, ctx.requester)
    url = f"/ws/chats/{ctx.chat.id}"
    with (
        ws_client.websocket_connect(url) as owner_ws,
        ws_client.websocket_connect(url) as phone_ws,
        ws_client.websocket_connect(url) as tablet_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(phone_ws, phone.access_token)
        authenticate(tablet_ws, tablet.access_token)
        reset_password(ws_client, monkeypatch, ctx.requester.email)

        send_message(phone_ws, "p-1", "Hello")
        assert expect_close(phone_ws) == CLOSE_UNAUTHENTICATED
        send_message(owner_ws, "o-1", "Hello")
        assert expect_close(tablet_ws) == CLOSE_UNAUTHENTICATED
        assert owner_ws.receive_json()["type"] == "ack"
        assert_still_open(owner_ws)
    assert stored_from_socket(db) == ["o-1"]


def test_a_token_refresh_keeps_the_socket_working(ws_client, make_chat, db, pushes):
    ctx = make_chat()
    issued = auth_service.start_session(db, ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, issued.access_token)
        response = ws_client.post("/auth/refresh", json={"refresh_token": issued.refresh_token})
        assert response.status_code == 200, response.text

        send_message(ws, "c-1", "Hello")

        assert ws.receive_json()["type"] == "ack"


def test_a_resend_after_logout_does_not_return_the_stored_message(ws_client, make_chat, db, pushes):
    ctx = make_chat()
    issued = auth_service.start_session(db, ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, issued.access_token)
        send_message(ws, "c-1", "Hello")
        assert ws.receive_json()["type"] == "ack"
        log_out(ws_client, issued)

        send_message(ws, "c-1", "Hello")

        assert expect_close(ws) == CLOSE_UNAUTHENTICATED


def test_a_session_that_ends_while_a_message_is_saved_gets_no_ack(
    ws_client, make_chat, token_for, db, monkeypatch, pushes
):
    ctx = make_chat()
    save = router.service.save_message

    def save_then_end_the_session(session, chat_id, sender_id, *args):
        saved = save(session, chat_id, sender_id, *args)
        auth_service.revoke_all_sessions(session, sender_id)
        return saved

    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))
        monkeypatch.setattr(router.service, "save_message", save_then_end_the_session)

        send_message(owner_ws, "c-1", "Hello")

        assert expect_close(owner_ws) == CLOSE_UNAUTHENTICATED
        assert requester_ws.receive_json()["message"]["content"] == "Hello"  # it was stored
    assert stored_from_socket(db) == ["c-1"]


def fail_session_check_of(monkeypatch, failing_user_id):
    check = auth_service.is_session_active

    def broken(session, session_id, user_id):
        if user_id == failing_user_id:
            raise OperationalError("SELECT", {}, Exception("database is unavailable"))
        return check(session, session_id, user_id)

    monkeypatch.setattr(auth_service, "is_session_active", broken)


def test_nothing_is_stored_when_the_sender_cannot_be_checked(
    ws_client, make_chat, token_for, db, monkeypatch
):
    ctx = make_chat()
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        fail_session_check_of(monkeypatch, ctx.owner.id)

        send_message(ws, "c-1", "Hello")

        assert expect_close(ws) == router.CLOSE_INTERNAL_ERROR
    assert stored_from_socket(db) == []


def test_nothing_is_delivered_when_the_receiver_cannot_be_checked(
    ws_client, make_chat, token_for, monkeypatch, pushes
):
    ctx = make_chat()
    with (
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as owner_ws,
        ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as requester_ws,
    ):
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))
        fail_session_check_of(monkeypatch, ctx.requester.id)

        send_message(owner_ws, "c-1", "Hello")

        assert expect_close(requester_ws) == router.CLOSE_INTERNAL_ERROR
        assert owner_ws.receive_json()["type"] == "ack"
        assert_still_open(owner_ws)
    assert [user_id for user_id, _ in pushes] == [ctx.requester.id]


# --- changes made outside the chat reach the open sockets (app/chat/live.py) ------


def _tomorrow_chat(make_chat):
    """A match that can still be cancelled (it has not started)."""
    return make_chat(planned_date=now_local().date() + timedelta(days=1))


def _connect_both(ws_client, ctx, token_for):
    owner_ws = ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}")
    requester_ws = ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}")
    return owner_ws, requester_ws


def test_a_cancelled_match_makes_the_open_chat_read_only_at_once(
    ws_client, make_chat, token_for, auth_headers
):
    ctx = _tomorrow_chat(make_chat)
    owner_ws, requester_ws = _connect_both(ws_client, ctx, token_for)
    with owner_ws, requester_ws:
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))

        cancelled = ws_client.post(
            f"/matches/{ctx.match.id}/cancel", headers=auth_headers(ctx.owner)
        )
        assert cancelled.status_code == 204

        for ws in (owner_ws, requester_ws):
            assert ws.receive_json() == {"type": "chat_read_only"}
            assert_still_open(ws)  # the history can still be read


def test_a_declined_request_makes_its_open_chat_read_only(
    ws_client, db, make_user, make_venue, auth_headers, token_for
):
    owner, post = _open_post(db, make_user, make_venue)
    requester = make_user(email="asker@itu.edu.tr", display_name="Asker")
    created = ws_client.post(
        f"/activities/{post.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(requester),
    )
    assert created.status_code == 201
    request_id, chat_id = created.json()["id"], created.json()["chat_id"]

    with ws_client.websocket_connect(f"/ws/chats/{chat_id}") as ws:
        authenticate(ws, token_for(requester))
        declined = ws_client.post(f"/requests/{request_id}/reject", headers=auth_headers(owner))
        assert declined.status_code == 200
        assert ws.receive_json() == {"type": "chat_read_only"}


def test_accepting_one_request_tells_only_the_declined_chats(
    ws_client, db, make_user, make_venue, auth_headers, token_for
):
    owner, post = _open_post(db, make_user, make_venue)
    chosen = make_user(email="chosen2@itu.edu.tr", display_name="Chosen")
    other = make_user(email="other2@itu.edu.tr", display_name="Other")
    created = {}
    for member in (chosen, other):
        response = ws_client.post(
            f"/activities/{post.id}/requests",
            json={"request_message": "Me"},
            headers=auth_headers(member),
        )
        created[member.id] = response.json()

    with (
        ws_client.websocket_connect(f"/ws/chats/{created[chosen.id]['chat_id']}") as chosen_ws,
        ws_client.websocket_connect(f"/ws/chats/{created[other.id]['chat_id']}") as other_ws,
    ):
        authenticate(chosen_ws, token_for(chosen))
        authenticate(other_ws, token_for(other))
        accepted = ws_client.post(
            f"/requests/{created[chosen.id]['id']}/accept", headers=auth_headers(owner)
        )
        assert accepted.status_code == 200

        assert other_ws.receive_json() == {"type": "chat_read_only"}
        assert_still_open(chosen_ws)  # the match's chat stays writable, nothing is sent


def test_a_withdrawn_request_closes_the_owners_open_chat(
    ws_client, db, make_user, make_venue, auth_headers, token_for
):
    owner, post = _open_post(db, make_user, make_venue)
    requester = make_user(email="asker@itu.edu.tr", display_name="Asker")
    created = ws_client.post(
        f"/activities/{post.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(requester),
    ).json()

    with ws_client.websocket_connect(f"/ws/chats/{created['chat_id']}") as ws:
        authenticate(ws, token_for(owner))
        withdrawn = ws_client.delete(f"/requests/{created['id']}", headers=auth_headers(requester))
        assert withdrawn.status_code == 204
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


def test_a_deleted_post_closes_the_partners_open_chat(
    ws_client, make_chat, token_for, auth_headers
):
    ctx = _tomorrow_chat(make_chat)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.requester))
        deleted = ws_client.delete(f"/activities/{ctx.post.id}", headers=auth_headers(ctx.owner))
        assert deleted.status_code == 204
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


def test_a_deleted_account_closes_the_partners_open_chat(
    ws_client, make_chat, token_for, auth_headers
):
    ctx = _tomorrow_chat(make_chat)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token_for(ctx.owner))
        deleted = ws_client.request(
            "DELETE",
            "/users/me",
            json={"password": DEFAULT_PASSWORD},
            headers=auth_headers(ctx.requester),
        )
        assert deleted.status_code == 204
        assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


def test_a_block_closes_the_open_chat_of_both_members(
    ws_client, make_chat, token_for, auth_headers
):
    ctx = _tomorrow_chat(make_chat)
    owner_ws, requester_ws = _connect_both(ws_client, ctx, token_for)
    with owner_ws, requester_ws:
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))
        blocked = ws_client.post(
            "/blocks", json={"user_id": ctx.requester.id}, headers=auth_headers(ctx.owner)
        )
        assert blocked.status_code == 201
        # The chat is deleted, as at a cancel by block; the block itself is not revealed.
        for ws in (owner_ws, requester_ws):
            assert expect_close(ws) == CLOSE_CHAT_NOT_FOUND


def test_a_suspension_closes_the_suspended_members_chat_and_tells_the_partner(
    ws_client, make_chat, make_user, token_for, auth_headers
):
    ctx = _tomorrow_chat(make_chat)
    admin = make_user(email="admin@itu.edu.tr", role="ADMIN", display_name="Admin")
    owner_ws, requester_ws = _connect_both(ws_client, ctx, token_for)
    with owner_ws, requester_ws:
        authenticate(owner_ws, token_for(ctx.owner))
        authenticate(requester_ws, token_for(ctx.requester))
        suspended = ws_client.post(
            f"/admin/users/{ctx.requester.id}/suspend",
            json={"duration": "1_DAY"},
            headers=auth_headers(admin),
        )
        assert suspended.status_code == 200

        assert expect_close(requester_ws) == CLOSE_FORBIDDEN
        # The owner's post is open again and the cancelled match's chat can only be read.
        assert owner_ws.receive_json() == {"type": "chat_read_only"}


def test_a_session_past_its_end_closes_the_socket(ws_client, make_chat, token_for, db):
    ctx = make_chat()
    token = token_for(ctx.owner)
    with ws_client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        authenticate(ws, token)
        session_id = auth_service.tokens.decode_access_token(token).session_id
        db.query(auth_service.AuthSession).filter_by(id=session_id).update(
            {"expires_at": auth_service.datetime.now(auth_service.UTC) - timedelta(minutes=1)}
        )
        db.commit()

        send_message(ws, "c-1", "Hello")
        assert expect_close(ws) == CLOSE_UNAUTHENTICATED
    assert stored_from_socket(db) == []
