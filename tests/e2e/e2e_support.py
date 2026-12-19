"""Helpers and deterministic test data for the end-to-end journeys (WBS-10.2a).

Everything here talks to the application only through its public interface
(HTTP and WebSocket); the tests read the database only to check what was
stored or deleted.
"""

import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

ISTANBUL = timezone(timedelta(hours=3))

# --- Deterministic test data ---------------------------------------------------------
# The whole suite runs on this day. The clock is frozen (see conftest.clock), so no
# journey depends on the real date or the time of day.
START = datetime(2026, 12, 16, 10, 0, tzinfo=ISTANBUL)  # a Wednesday, 10:00 Istanbul
TODAY = START.date()
TOMORROW = TODAY + timedelta(days=1)

PASSWORD = "campus123"

ZEYNEP = ("zeynep@itu.edu.tr", "Zeynep")  # post owner
MERT = ("mert@itu.edu.tr", "Mert")  # requester
ALI = ("ali@itu.edu.tr", "Ali")  # second requester / third member
SELIN = ("selin@itu.edu.tr", "Selin")  # fourth member
ADMIN = ("admin@itu.edu.tr", "Admin")

LIBRARY = ("Library", "Mustafa İnan Library")
GYM = ("Gym", "Ayazağa Campus Gym")
CAFETERIA = ("Cafeteria", "Maslak Cafeteria")


def error_code(response):
    return response.json()["detail"]["code"]


def eventually(check, timeout=5.0):
    """Polls until `check()` is truthy and returns its value. For effects the server
    produces after it has answered (a push for an offline member); a bounded wait
    keeps the test deterministic without a fixed sleep."""
    deadline = time.monotonic() + timeout
    while True:
        value = check()
        if value or time.monotonic() >= deadline:
            return value
        time.sleep(0.02)


def fresh(db):
    """Ends the open read transaction so the next query sees what the API wrote."""
    db.rollback()
    return db


def rows(db, model, *conditions):
    return list(fresh(db).scalars(select(model).where(*conditions)))


def count(db, model, *conditions):
    return len(rows(db, model, *conditions))


class Pushes:
    """Notifications sent to devices, captured at the FCM boundary (so the real
    notification service, device-token storage, and every sender are exercised)."""

    def __init__(self):
        self.sent: list[tuple[str, object]] = []

    def to(self, member) -> list:
        return [payload for token, payload in self.sent if token == member.device_token]

    def types(self, member) -> list[str]:
        return [payload.type for payload in self.to(member)]

    def statuses(self, member) -> list[str | None]:
        return [payload.data.get("status") for payload in self.to(member)]


class Socket:
    """One authenticated chat WebSocket."""

    def __init__(self, ws):
        self.ws = ws

    def send(self, client_id, content):
        self.ws.send_json({"type": "message", "client_message_id": client_id, "content": content})

    def receive(self):
        return self.ws.receive_json()

    def say(self, client_id, content):
        """Sends a message and returns the answer the sender gets (ack or error)."""
        self.send(client_id, content)
        return self.receive()


class Member:
    """A signed-in app user: keeps the tokens and renews an expired access token
    like the mobile app does."""

    def __init__(self, api, email, display_name, password=PASSWORD):
        self.api, self.email, self.display_name, self.password = api, email, display_name, password
        self.id = None
        self.access = self.refresh_token = None
        self.device_token = None

    def adopt(self, tokens):
        self.access, self.refresh_token = tokens["access_token"], tokens["refresh_token"]
        self.id = tokens["user"]["id"]

    def login(self, password=None):
        response = self.api.post(
            "/auth/login", json={"email": self.email, "password": password or self.password}
        )
        if response.status_code == 200:
            self.adopt(response.json())
        return response

    def renew(self):
        response = self.api.post("/auth/refresh", json={"refresh_token": self.refresh_token})
        assert response.status_code == 200, response.text
        self.adopt(response.json())

    def call(self, method, path, **kwargs):
        def send():
            headers = {"Authorization": f"Bearer {self.access}"} if self.access else {}
            return self.api.request(method, path, headers=headers, **kwargs)

        response = send()
        if response.status_code == 401 and error_code(response) == "TOKEN_EXPIRED":
            self.renew()
            response = send()
        return response

    def get(self, path, **kwargs):
        return self.call("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.call("POST", path, **kwargs)

    def patch(self, path, **kwargs):
        return self.call("PATCH", path, **kwargs)

    def delete(self, path, **kwargs):
        return self.call("DELETE", path, **kwargs)

    def register_device(self):
        self.device_token = f"device-{self.email}"
        response = self.post(
            "/notifications/device-tokens", json={"token": self.device_token, "platform": "ANDROID"}
        )
        assert response.status_code == 204, response.text
        return self

    # --- things members do ----------------------------------------------------------

    def create_post(self, category, venue, day=TODAY, start="16:00", end="18:00", note=None):
        body = {
            "category": category,
            "venue_id": venue.id,
            "planned_date": day.isoformat(),
            "start_time": start,
            "end_time": end,
        }
        if note:
            body["note"] = note
        response = self.post("/activities", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def feed(self, **params):
        response = self.get("/activities", params=params)
        assert response.status_code == 200, response.text
        return response.json()["items"]

    def feed_ids(self, **params):
        return [item["id"] for item in self.feed(**params)]

    def request_to_join(self, post_id, message="Can I join you?"):
        return self.post(f"/activities/{post_id}/requests", json={"request_message": message})

    def incoming(self, post_id):
        response = self.get(f"/activities/{post_id}/requests")
        assert response.status_code == 200, response.text
        return response.json()

    def sent_requests(self):
        response = self.get("/requests/sent")
        assert response.status_code == 200, response.text
        return response.json()

    def chat_status(self, chat_id):
        return self.get(f"/chats/{chat_id}")

    def history(self, chat_id, after_id=0):
        response = self.get(f"/chats/{chat_id}/messages", params={"after_id": after_id})
        assert response.status_code == 200, response.text
        return [message["content"] for message in response.json()]

    def block(self, other):
        return self.post("/blocks", json={"user_id": other.id})

    def report(self, other=None, post_id=None, reason="HARASSMENT", details=None):
        body = {"reason": reason}
        if other is not None:
            body["reported_user_id"] = other.id
        if post_id is not None:
            body["post_id"] = post_id
        if details:
            body["details"] = details
        return self.post("/reports", json=body)

    @contextmanager
    def chat(self, chat_id):
        """Opens the chat WebSocket and authenticates with the first frame. Like the
        app, it renews an expired access token first."""
        self.get("/auth/me")
        with self.api.websocket_connect(f"/ws/chats/{chat_id}") as ws:
            ws.send_json({"type": "auth", "token": self.access})
            assert ws.receive_json() == {"type": "auth_ok"}
            yield Socket(ws)


def register_member(api, outbox, email, display_name, password=PASSWORD) -> Member:
    """Registers and verifies an account through the API, as a new user does (FR-01, FR-02)."""
    member = Member(api, email, display_name, password)
    response = api.post(
        "/auth/register", json={"email": email, "password": password, "display_name": display_name}
    )
    assert response.status_code == 201, response.text
    code = [sent_code for to, sent_code in outbox if to == email][-1]
    response = api.post("/auth/verify-email", json={"email": email, "code": code, "password": password})
    assert response.status_code == 200, response.text
    member.adopt(response.json())
    return member


def day_end(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 23, 59, tzinfo=ISTANBUL)
