"""Live chat connections (WBS-6.1, FR-17, FR-16).

The connections live in memory, so one server process serves all chats (enough
for the single staging instance; several instances would need a shared channel).

Each connection keeps the login session it was opened with. That session is asked
about again before a message is sent to the connection.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterable

from fastapi import WebSocket

from app.chat.schemas import (
    CLOSE_ACTIVITY_ENDED,
    activity_ended_frame,
    chat_read_only_frame,
)

logger = logging.getLogger(__name__)

# (session_id, user_id) -> None to go on, or the code to close the connection with.
SessionCheck = Callable[[int, int], Awaitable[int | None]]
# (chat id, connection, close code): None tells the connection that the chat is read-only.
AccessChange = tuple[int, WebSocket, int | None]


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[int, dict[WebSocket, tuple[int, int]]] = {}  # (user, session)
        self._loop: asyncio.AbstractEventLoop | None = None

    def connect(self, chat_id: int, user_id: int, websocket: WebSocket, session_id: int) -> None:
        self._loop = asyncio.get_running_loop()
        self._rooms.setdefault(chat_id, {})[websocket] = (user_id, session_id)

    def disconnect(self, chat_id: int, websocket: WebSocket) -> None:
        room = self._rooms.get(chat_id)
        if room is None:
            return
        room.pop(websocket, None)
        if not room:
            del self._rooms[chat_id]

    def has_room(self, chat_id: int) -> bool:
        return chat_id in self._rooms

    def members(self, chat_id: int) -> list[tuple[WebSocket, int]]:
        """(connection, user id) of the chat's open connections."""
        return [(ws, user_id) for ws, (user_id, _) in list(self._rooms.get(chat_id, {}).items())]

    def is_online(self, chat_id: int, user_id: int) -> bool:
        return any(uid == user_id for uid, _ in self._rooms.get(chat_id, {}).values())

    async def close(self, chat_id: int, websocket: WebSocket, code: int) -> None:
        """Removes and closes a connection; safe if it is already closed."""
        self.disconnect(chat_id, websocket)
        try:
            await websocket.close(code=code)
        except Exception:  # noqa: BLE001 - closed meanwhile, or the client is gone
            logger.info("Chat connection of chat %s was already closed", chat_id)

    async def send_to_others(
        self, chat_id: int, sender: WebSocket, frame: dict, check_session: SessionCheck
    ) -> set[int]:
        """Sends the frame to every other connection of the chat (the partner's
        devices and the sender's other devices); a broken connection is dropped,
        and one that fails the session check is closed without the frame.
        Returns the ids of the members it was delivered to."""
        delivered: set[int] = set()
        for websocket, (user_id, session_id) in [
            item for item in self._rooms.get(chat_id, {}).items() if item[0] is not sender
        ]:
            close_code = await check_session(session_id, user_id)
            if close_code is not None:
                await self.close(chat_id, websocket, close_code)
                continue
            try:
                await websocket.send_json(frame)
                delivered.add(user_id)
            except Exception:  # noqa: BLE001 - any send failure means a dead connection
                logger.info("Dropping a broken chat connection of chat %s", chat_id)
                self.disconnect(chat_id, websocket)
        return delivered

    async def notify_activity_ended(self, chat_ids: Iterable[int]) -> None:
        """Tells the open chat screens that the activity ended, then closes them."""
        for chat_id in chat_ids:
            for websocket in list(self._rooms.pop(chat_id, {})):
                try:
                    await websocket.send_json(activity_ended_frame())
                    await websocket.close(code=CLOSE_ACTIVITY_ENDED)
                except Exception:  # noqa: BLE001 - the client may already be gone
                    logger.info("Chat connection of chat %s was already closed", chat_id)

    async def apply_access_changes(self, changes: Iterable[AccessChange]) -> None:
        for chat_id, websocket, close_code in changes:
            if close_code is not None:
                await self.close(chat_id, websocket, close_code)
                continue
            try:
                await websocket.send_json(chat_read_only_frame())
            except Exception:  # noqa: BLE001 - any send failure means a dead connection
                logger.info("Dropping a broken chat connection of chat %s", chat_id)
                self.disconnect(chat_id, websocket)

    def apply_access_changes_threadsafe(self, changes: list[AccessChange]) -> None:
        """For request handlers, which run in worker threads."""
        loop = self._loop
        if not changes or loop is None or loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.apply_access_changes(changes), loop)
        except Exception:
            logger.exception("Could not tell the open chats about an access change")

    def notify_activity_ended_threadsafe(self, chat_ids: Iterable[int]) -> None:
        """For the end-of-day job, which runs in a worker thread."""
        chat_ids = list(chat_ids)
        loop = self._loop
        if not chat_ids or loop is None or loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.notify_activity_ended(chat_ids), loop)
        except Exception:
            logger.exception("Could not notify the open chats %s", chat_ids)


chat_manager = ConnectionManager()
