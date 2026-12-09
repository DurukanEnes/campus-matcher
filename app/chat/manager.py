"""Live chat connections (WBS-6.1, FR-17, FR-16).

The connections live in memory, so one server process serves all chats (enough
for the single staging instance; several instances would need a shared channel).
"""

import asyncio
import logging
from collections.abc import Iterable

from fastapi import WebSocket

from app.chat.schemas import CLOSE_ACTIVITY_ENDED, activity_ended_frame

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[int, dict[WebSocket, int]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def connect(self, chat_id: int, user_id: int, websocket: WebSocket) -> None:
        self._loop = asyncio.get_running_loop()
        self._rooms.setdefault(chat_id, {})[websocket] = user_id

    def disconnect(self, chat_id: int, websocket: WebSocket) -> None:
        room = self._rooms.get(chat_id)
        if room is None:
            return
        room.pop(websocket, None)
        if not room:
            del self._rooms[chat_id]

    def is_online(self, chat_id: int, user_id: int) -> bool:
        return user_id in self._rooms.get(chat_id, {}).values()

    async def send_to_others(self, chat_id: int, sender: WebSocket, frame: dict) -> set[int]:
        """Sends the frame to every other connection of the chat (the partner's
        devices and the sender's other devices); a broken connection is dropped.
        Returns the ids of the members it was delivered to."""
        delivered: set[int] = set()
        for websocket, user_id in [
            (ws, uid) for ws, uid in self._rooms.get(chat_id, {}).items() if ws is not sender
        ]:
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
