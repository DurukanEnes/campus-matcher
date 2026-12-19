"""Live chat connections (WBS-6.1)."""

import asyncio

from app.chat.manager import ConnectionManager
from app.chat.schemas import CLOSE_ACTIVITY_ENDED


async def session_ok(session_id, user_id):
    return None


class FakeSocket:
    def __init__(self, broken=False):
        self.sent = []
        self.closed_with = None
        self.broken = broken

    async def send_json(self, frame):
        if self.broken:
            raise RuntimeError("connection lost")
        self.sent.append(frame)

    async def close(self, code=1000):
        self.closed_with = code


def test_frames_go_to_the_other_connections_of_the_same_chat_only():
    async def scenario():
        manager = ConnectionManager()
        sender, partner, outsider = FakeSocket(), FakeSocket(), FakeSocket()
        manager.connect(1, 10, sender, session_id=1)
        manager.connect(1, 20, partner, session_id=1)
        manager.connect(2, 30, outsider, session_id=1)

        await manager.send_to_others(1, sender, {"type": "message"}, session_ok)

        assert partner.sent == [{"type": "message"}]
        assert sender.sent == []
        assert outsider.sent == []

    asyncio.run(scenario())


def test_is_online_follows_connect_and_disconnect():
    async def scenario():
        manager = ConnectionManager()
        socket = FakeSocket()

        assert manager.is_online(1, 20) is False
        manager.connect(1, 20, socket, session_id=1)
        assert manager.is_online(1, 20) is True
        assert manager.is_online(1, 10) is False
        manager.disconnect(1, socket)
        assert manager.is_online(1, 20) is False
        manager.disconnect(1, socket)  # a second disconnect is harmless

    asyncio.run(scenario())


def test_a_broken_connection_is_dropped_and_the_others_still_get_the_frame():
    async def scenario():
        manager = ConnectionManager()
        sender, broken, healthy = FakeSocket(), FakeSocket(broken=True), FakeSocket()
        manager.connect(1, 10, sender, session_id=1)
        manager.connect(1, 20, broken, session_id=1)
        manager.connect(1, 20, healthy, session_id=1)

        await manager.send_to_others(1, sender, {"type": "message"}, session_ok)

        assert healthy.sent == [{"type": "message"}]
        assert manager.is_online(1, 20) is True  # the healthy device remains
        await manager.send_to_others(1, sender, {"type": "message"}, session_ok)
        assert len(healthy.sent) == 2

    asyncio.run(scenario())


def test_activity_ended_is_sent_and_closes_the_chat():
    async def scenario():
        manager = ConnectionManager()
        first, second, other_chat = FakeSocket(), FakeSocket(), FakeSocket()
        manager.connect(1, 10, first, session_id=1)
        manager.connect(1, 20, second, session_id=1)
        manager.connect(2, 30, other_chat, session_id=1)

        await manager.notify_activity_ended([1])

        for socket in (first, second):
            assert socket.sent == [{"type": "activity_ended"}]
            assert socket.closed_with == CLOSE_ACTIVITY_ENDED
        assert other_chat.sent == []
        assert manager.is_online(1, 10) is False
        assert manager.is_online(2, 30) is True

    asyncio.run(scenario())


def test_threadsafe_notification_without_a_running_loop_is_a_no_op():
    manager = ConnectionManager()

    manager.notify_activity_ended_threadsafe([1, 2])  # nobody ever connected
    manager.notify_activity_ended_threadsafe([])


def test_a_connection_that_fails_the_session_check_is_closed_without_the_frame():
    class AlreadyClosed(FakeSocket):
        async def close(self, code=1000):
            raise RuntimeError("already closed")

    async def check(session_id, user_id):
        return None if session_id == 1 else 4401

    async def scenario():
        manager = ConnectionManager()
        sender, ended, closed, healthy = FakeSocket(), FakeSocket(), AlreadyClosed(), FakeSocket()
        manager.connect(1, 10, sender, session_id=1)
        manager.connect(1, 20, ended, session_id=2)
        manager.connect(1, 20, closed, session_id=3)
        manager.connect(1, 30, healthy, session_id=1)

        delivered = await manager.send_to_others(1, sender, {"type": "message"}, check)

        assert delivered == {30}
        assert healthy.sent == [{"type": "message"}]
        assert ended.sent == closed.sent == []
        assert ended.closed_with == 4401
        assert manager.is_online(1, 20) is False

    asyncio.run(scenario())
