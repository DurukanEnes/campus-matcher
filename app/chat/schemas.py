"""Chat frames and message schemas (WBS-6.1, FR-16, FR-17, NFR-10).

This is the contract for the chat client (WBS-6.2b). All frames are JSON text
frames over `WS /ws/chats/{chat_id}` (WSS in staging and production, NFR-02).

Connection flow:
    1. The client connects. The URL carries no token.
    2. Within AUTH_TIMEOUT_SECONDS the client sends {"type": "auth", "token": "<access JWT>"}.
    3. The server answers {"type": "auth_ok"}, or closes the socket with a code below.
       In a read-only chat {"type": "chat_read_only"} follows at once.
    4. The client sends {"type": "message", "client_message_id": "<unique per message>",
       "content": "..."}. The client keeps every message until it gets the `ack`,
       and after a reconnect it resends the unacknowledged ones with the same
       client_message_id; the server stores each (chat, sender, client_message_id) once.
    5. The server answers {"type": "ack", "message": {...}, "duplicate": false} to the
       sender and pushes {"type": "message", "message": {...}} to the other member.
    6. Messages that were missed while offline are read with
       GET /chats/{chat_id}/messages?after_id=<last seen id>.
    7. When the activity is deleted at 23:59 the server sends {"type": "activity_ended"}
       and closes the socket with CLOSE_ACTIVITY_ENDED.
    8. When something outside the chat changes it (a cancelled match, a declined or
       withdrawn request, a deleted post or account, a block, a suspension), the server
       tells the open sockets at once (app/chat/live.py): {"type": "chat_read_only"} when
       the member can still read it, a close with CLOSE_FORBIDDEN when they can no longer
       read it, and a close with CLOSE_CHAT_NOT_FOUND when the chat is gone.

Before connecting, GET /chats/{chat_id} tells whether the member can write.

The server closes with CLOSE_UNAUTHENTICATED also when the login session has
ended since step 2, and with 1011 when it cannot check the session.

Invalid frames get {"type": "error", "code": ..., "message": ...} and the socket stays open.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

MAX_MESSAGE_LENGTH = 1000  # same limit as the app (mobile chatRules.ts)
MAX_FRAME_CHARS = 8192

# WebSocket close codes (4000-4999 are free for applications).
CLOSE_UNAUTHENTICATED = 4401
CLOSE_FORBIDDEN = 4403
CLOSE_CHAT_NOT_FOUND = 4404
CLOSE_ACTIVITY_ENDED = 4410


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chat_id: int
    sender_id: int
    content: str
    client_message_id: str | None
    created_at: datetime


class ChatStatusOut(BaseModel):
    """What the member may do in the chat; read-only chats keep their history.

    reason_code is None when the member can write, and READ_ONLY otherwise (the
    cause, such as a block or a suspension, is not shown to the member).
    """

    chat_id: int
    can_write: bool
    reason_code: Literal["READ_ONLY"] | None


class AuthFrame(BaseModel):
    type: Literal["auth"]
    token: str = Field(min_length=1)


class SendMessageFrame(BaseModel):
    type: Literal["message"]
    client_message_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be empty.")
        return value

    @field_validator("client_message_id", "content")
    @classmethod
    def no_nul_character(cls, value: str) -> str:
        if "\x00" in value:  # PostgreSQL cannot store it
            raise ValueError("Text must not contain NUL characters.")
        return value


def parse_frame_type(frame: object) -> str | None:
    return frame.get("type") if isinstance(frame, dict) and isinstance(frame.get("type"), str) else None


def validation_message(exc: ValidationError) -> str:
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"])
    return f"{field}: {first['msg']}" if field else first["msg"]


def auth_ok_frame() -> dict:
    return {"type": "auth_ok"}


def error_frame(code: str, message: str) -> dict:
    return {"type": "error", "code": code, "message": message}


def ack_frame(message: MessageOut, duplicate: bool) -> dict:
    return {
        "type": "ack",
        "duplicate": duplicate,
        "message": message.model_dump(mode="json"),
    }


def message_frame(message: MessageOut) -> dict:
    return {"type": "message", "message": message.model_dump(mode="json")}


def chat_read_only_frame() -> dict:
    return {"type": "chat_read_only"}


def activity_ended_frame() -> dict:
    return {"type": "activity_ended"}
