"""Chat endpoints (WBS-6.1): the WebSocket service and the message history.

The frame contract is described in app/chat/schemas.py.
"""

import asyncio
import json
import logging
from functools import partial
from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.websockets import WebSocketState

from app.auth import service as auth_service
from app.auth.dependencies import CurrentUser, auth_exception
from app.auth.tokens import TokenError, decode_access_token
from app.chat import service
from app.chat.access import get_chat_participants, resolve_chat_access
from app.chat.manager import chat_manager
from app.chat.schemas import (
    CLOSE_CHAT_NOT_FOUND,
    CLOSE_FORBIDDEN,
    CLOSE_UNAUTHENTICATED,
    MAX_FRAME_CHARS,
    AuthFrame,
    ChatStatusOut,
    MessageOut,
    SendMessageFrame,
    ack_frame,
    auth_ok_frame,
    chat_read_only_frame,
    error_frame,
    message_frame,
    parse_frame_type,
    validation_message,
)
from app.database.dependencies import DbSession
from app.database.models import Chat
from app.notifications.schemas import NotificationPayload
from app.notifications.service import send_to_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["chat"])

# The client must authenticate with its first frame within this time.
AUTH_TIMEOUT_SECONDS = 10.0
# Standard close code: the server could not do the check. The client reconnects.
CLOSE_INTERNAL_ERROR = 1011


def _decode(raw: str) -> dict | None:
    if len(raw) > MAX_FRAME_CHARS:
        return None
    try:
        frame = json.loads(raw)
    except ValueError:
        return None
    return frame if isinstance(frame, dict) else None


async def _session_close_code(db, session_id: int, user_id: int) -> int | None:
    """None while the login session is valid; otherwise the code to close with.
    A check that cannot be done counts as failed."""
    try:
        try:
            active = await run_in_threadpool(
                auth_service.is_session_active, db, session_id, user_id
            )
        finally:
            await run_in_threadpool(db.rollback)
    except Exception:
        logger.exception("Could not check the session of user %s", user_id)
        return CLOSE_INTERNAL_ERROR
    return None if active else CLOSE_UNAUTHENTICATED


async def _send(websocket: WebSocket, frame: dict) -> None:
    """Skips a connection that another task closed in the meantime."""
    if websocket.application_state == WebSocketState.CONNECTED:
        await websocket.send_json(frame)


async def _authenticate(websocket: WebSocket, db) -> tuple[int, int] | None:
    """First-frame authentication; returns (user id, session id), or closes the socket."""
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), AUTH_TIMEOUT_SECONDS)
    except TimeoutError:
        await websocket.close(code=CLOSE_UNAUTHENTICATED)
        return None
    except WebSocketDisconnect:
        return None

    frame = _decode(raw)
    try:
        auth = AuthFrame.model_validate(frame)
    except ValidationError:
        await websocket.close(code=CLOSE_UNAUTHENTICATED)
        return None
    try:
        user = await run_in_threadpool(auth_service.user_for_access_token, db, auth.token)
        user_id = user.id
        session_id = decode_access_token(auth.token).session_id
    except (TokenError, auth_service.AuthError):
        await websocket.close(code=CLOSE_UNAUTHENTICATED)
        return None
    except Exception:
        logger.exception("Could not authenticate a chat connection")
        await websocket.close(code=CLOSE_INTERNAL_ERROR)
        return None
    finally:
        await run_in_threadpool(db.rollback)  # do not keep a connection while idle
    return user_id, session_id


def _notify_partner(db, partner_id: int, chat_id: int) -> None:
    """Push for a partner who is not connected (FR-18); IDs only, no message text."""
    try:
        request_id = db.scalar(select(Chat.join_request_id).where(Chat.id == chat_id))
        send_to_user(
            db,
            partner_id,
            NotificationPayload(
                type="MESSAGE",
                title="New message",
                body="You have a new message.",
                data={"chat_id": str(chat_id), **({"request_id": str(request_id)} if request_id else {})},
            ),
        )
    except Exception:
        logger.exception("Message notification failed for user %s", partner_id)


async def _handle_message(
    websocket: WebSocket, db, chat_id: int, user_id: int, session_id: int, frame: dict
) -> bool:
    """Returns False when the socket was closed."""
    try:
        data = SendMessageFrame.model_validate(frame)
    except ValidationError as exc:
        await _send(websocket, error_frame("INVALID_MESSAGE", validation_message(exc)))
        return True

    # The rules can change while the socket is open: ask again before every message.
    access = await run_in_threadpool(resolve_chat_access, db, chat_id, user_id)
    await run_in_threadpool(db.rollback)
    if access is None:
        await chat_manager.close(chat_id, websocket, CLOSE_CHAT_NOT_FOUND)
        return False
    if not access.can_read:
        await chat_manager.close(chat_id, websocket, CLOSE_FORBIDDEN)
        return False
    if not access.can_write:
        await _send(
            websocket,
            error_frame("CHAT_READ_ONLY", "This chat is read-only; you cannot send messages.")
        )
        return True

    try:
        message, duplicate = await run_in_threadpool(
            service.save_message, db, chat_id, user_id, data.client_message_id, data.content
        )
    except IntegrityError:
        await run_in_threadpool(db.rollback)
        await chat_manager.close(chat_id, websocket, CLOSE_CHAT_NOT_FOUND)  # just deleted
        return False

    out = MessageOut.model_validate(message)
    # The ack carries the stored message, so the session is asked about once more.
    # A stored message still reaches the others if this connection gets no ack.
    close_code = await _session_close_code(db, session_id, user_id)
    if close_code is not None:
        await chat_manager.close(chat_id, websocket, close_code)
    await _send(websocket, ack_frame(out, duplicate))
    if duplicate:
        return close_code is None

    delivered = await chat_manager.send_to_others(
        chat_id, websocket, message_frame(out), partial(_session_close_code, db)
    )
    participants = await run_in_threadpool(get_chat_participants, db, chat_id)
    if participants is not None:
        partner_id = participants[1] if participants[0] == user_id else participants[0]
        # Push only if the message did not reach the partner live; whether they
        # are still connected a moment later does not matter.
        if partner_id not in delivered:
            await run_in_threadpool(_notify_partner, db, partner_id, chat_id)
    await run_in_threadpool(db.rollback)
    return close_code is None


@router.websocket("/ws/chats/{chat_id}")
async def chat_socket(websocket: WebSocket, chat_id: int, db: DbSession) -> None:
    await websocket.accept()

    authenticated = await _authenticate(websocket, db)
    if authenticated is None:
        return
    user_id, session_id = authenticated

    access = await run_in_threadpool(resolve_chat_access, db, chat_id, user_id)
    await run_in_threadpool(db.rollback)
    if access is None:
        await websocket.close(code=CLOSE_CHAT_NOT_FOUND)
        return
    if not access.can_read:
        await websocket.close(code=CLOSE_FORBIDDEN)
        return

    # Register before answering: once the client has auth_ok, the member counts as online.
    chat_manager.connect(chat_id, user_id, websocket, session_id)
    try:
        # Read again now that live changes reach this connection (app/chat/live.py): the chat
        # may have become read-only while the client was offline, or since the check above.
        access = await run_in_threadpool(resolve_chat_access, db, chat_id, user_id)
        await run_in_threadpool(db.rollback)
        if access is None or not access.can_read:
            code = CLOSE_CHAT_NOT_FOUND if access is None else CLOSE_FORBIDDEN
            await chat_manager.close(chat_id, websocket, code)
            return
        await websocket.send_json(auth_ok_frame())
        if not access.can_write:
            await _send(websocket, chat_read_only_frame())
        while websocket.application_state == WebSocketState.CONNECTED:
            frame = _decode(await websocket.receive_text())
            # The session can end while the socket is open: ask before every frame.
            close_code = await _session_close_code(db, session_id, user_id)
            if close_code is not None:
                await chat_manager.close(chat_id, websocket, close_code)
                return
            frame_type = parse_frame_type(frame)
            if frame_type == "message":
                if not await _handle_message(
                    websocket, db, chat_id, user_id, session_id, frame
                ):
                    return
            else:
                await _send(
                    websocket, error_frame("INVALID_FRAME", "Send a JSON message frame.")
                )
    except WebSocketDisconnect:
        pass
    finally:
        chat_manager.disconnect(chat_id, websocket)


def _readable_access(db, chat_id: int, user_id: int):
    access = resolve_chat_access(db, chat_id, user_id)
    if access is None:
        raise auth_exception(404, "CHAT_NOT_FOUND", "This chat does not exist.")
    if not access.can_read:
        raise auth_exception(403, "CHAT_FORBIDDEN", "You are not a member of this chat.")
    return access


@router.get("/chats/{chat_id}", response_model=ChatStatusOut)
def get_chat_status(chat_id: int, user: CurrentUser, db: DbSession):
    """Whether the member can write, so the app can show a read-only chat on open."""
    access = _readable_access(db, chat_id, user.id)
    return ChatStatusOut(
        chat_id=chat_id,
        can_write=access.can_write,
        reason_code=None if access.can_write else "READ_ONLY",
    )


@router.get("/chats/{chat_id}/messages", response_model=list[MessageOut])
def get_messages(
    chat_id: int,
    user: CurrentUser,
    db: DbSession,
    after_id: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
):
    """Messages after `after_id`: the first load and the catch-up after a reconnect."""
    _readable_access(db, chat_id, user.id)
    return service.list_messages(db, chat_id, after_id, limit)
