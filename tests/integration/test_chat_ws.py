"""WebSocket chat (WBS-6.1): real-time delivery, first-frame authentication,
persistence, de-duplication, push for an offline member, and the end of the day."""

import asyncio
import time as clock
from datetime import date

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.activities import cleanup
from app.chat import access, router
from app.chat.schemas import (
    CLOSE_ACTIVITY_ENDED,
    CLOSE_CHAT_NOT_FOUND,
    CLOSE_FORBIDDEN,
    CLOSE_UNAUTHENTICATED,
)
from app.database.dependencies import get_db
from app.database.models import Message


@pytest.fixture
def ws_client(db, monkeypatch):
    """One TestClient session, so every socket runs in the same event loop."""

    async def idle():
        await asyncio.sleep(3600)

    monkeypatch.setattr(main.cleanup, "run_forever", idle)
    main.app.dependency_overrides[get_db] = lambda: db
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


def test_messages_of_another_chat_are_not_delivered(ws_client, make_chat, token_for):
    first = make_chat()
    second = make_chat(owner_email="o2@itu.edu.tr", requester_email="r2@itu.edu.tr")
    with (
        ws_client.websocket_connect(f"/ws/chats/{first.chat.id}") as first_ws,
        ws_client.websocket_connect(f"/ws/chats/{second.chat.id}") as second_ws,
    ):
        authenticate(first_ws, token_for(first.owner))
        authenticate(second_ws, token_for(second.owner))

        send_message(first_ws, "c-1", "Only for the first chat")
        assert first_ws.receive_json()["type"] == "ack"
        send_message(second_ws, "c-2", "Only for the second chat")
        assert second_ws.receive_json()["type"] == "ack"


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
    assert payload.data == {"chat_id": str(ctx.chat.id)}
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
