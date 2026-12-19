"""Fixtures for the end-to-end journeys (WBS-10.2a).

Reused from tests/conftest.py (not copied): make_user, make_venue, outbox,
auth_headers. This file only adds what a multi-member journey needs:

* db       a file-backed SQLite database, so the HTTP client and the WebSocket
           connections each get their own session (same approach as test_chat_ws.py);
* clock    one frozen clock for the whole application (autouse), so no journey
           depends on the real date or time of day;
* api      the real application (routers, services, WebSocket manager) behind a
           TestClient, without the 23:59 scheduler unless a test asks for it;
* pushes   notifications captured at the FCM boundary.
"""

import asyncio
import sys
import types
from contextlib import contextmanager
from datetime import datetime, timedelta

import pg_support
import pytest
from conftest import _sqlite_metadata  # tests/conftest.py: the shared SQLite metadata
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app import main
from app.database.dependencies import get_db
from app.notifications import fcm
from e2e.e2e_support import ISTANBUL, START, Member, Pushes, register_member

_REAL_DATETIME = datetime
_REAL_SCHEDULER = main.cleanup.run_forever


class FrozenClock:
    """The one clock of a journey. It only moves when the test moves it."""

    def __init__(self, start):
        self.current = start

    def now(self, tz=None):
        return self.current.astimezone(tz) if tz else self.current.replace(tzinfo=None)

    def set(self, day, hour, minute=0):
        self.current = _REAL_DATETIME(day.year, day.month, day.day, hour, minute, tzinfo=ISTANBUL)

    def advance(self, **delta):
        self.current += timedelta(**delta)

    @property
    def today(self):
        return self.current.astimezone(ISTANBUL).date()


def _frozen_datetime_class(clock):
    class _Meta(type(_REAL_DATETIME)):
        def __instancecheck__(cls, obj):
            return isinstance(obj, _REAL_DATETIME)

    class FrozenDatetime(_REAL_DATETIME, metaclass=_Meta):
        @classmethod
        def now(cls, tz=None):
            return clock.now(tz)

    return FrozenDatetime


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Freezes `datetime.now()` in every application module (and in PyJWT, which
    validates token expiry), so business dates, 23:59 runs, suspensions, evidence
    retention, and token lifetimes all follow the same controlled time."""
    frozen = FrozenClock(START)
    cls = _frozen_datetime_class(frozen)
    targets = [
        module
        for name, module in list(sys.modules.items())
        if module is not None
        and (name.startswith("app.") or name == "jwt.api_jwt")
        and not name.endswith("schemas")
        and not name.startswith("app.database.models")
        and getattr(module, "datetime", None) is _REAL_DATETIME
    ]
    for module in targets:
        monkeypatch.setattr(module, "datetime", cls)
    return frozen


@pytest.fixture
def db(tmp_path):
    if pg_support.enabled():  # opt-in PostgreSQL (WBS-10.2b); SQLite stays the default
        session = pg_support.open_session()
        try:
            yield session
        finally:
            session.close()
        return
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'e2e.sqlite').as_posix()}",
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
def pushes(monkeypatch):
    captured = Pushes()
    monkeypatch.setattr(
        fcm, "send_message", lambda token, payload: captured.sent.append((token, payload))
    )
    return captured


@pytest.fixture
def start_app(db, monkeypatch, pushes):
    """Returns a context manager that starts the application. With
    scheduler=True the real 23:59 scheduler runs (including its catch-up at start)
    against the test database; otherwise it is replaced by an idle task."""

    sessions = sessionmaker(bind=db.get_bind(), autoflush=False)

    def get_test_db():
        session = sessions()
        try:
            yield session
        finally:
            session.close()

    @contextmanager
    def _start(scheduler=False):
        if scheduler:
            session_module = types.ModuleType("app.database.session")
            session_module.SessionLocal = sessions
            monkeypatch.setitem(sys.modules, "app.database.session", session_module)
            monkeypatch.setattr(main.cleanup, "run_forever", _REAL_SCHEDULER)
        else:

            async def idle():
                await asyncio.sleep(3600)

            monkeypatch.setattr(main.cleanup, "run_forever", idle)
        main.app.dependency_overrides[get_db] = get_test_db
        try:
            with TestClient(main.app) as client:
                yield client
        finally:
            main.app.dependency_overrides.clear()

    return _start


@pytest.fixture
def api(start_app):
    with start_app() as client:
        yield client


@pytest.fixture
def sessions(db):
    """New database sessions, like the ones a scheduled job opens."""
    return sessionmaker(bind=db.get_bind(), autoflush=False)


@pytest.fixture
def venues(make_venue):
    from e2e.e2e_support import CAFETERIA, GYM, LIBRARY

    return types.SimpleNamespace(
        library=make_venue(*LIBRARY), gym=make_venue(*GYM), cafeteria=make_venue(*CAFETERIA)
    )


@pytest.fixture
def signup(api, outbox):
    """Registers and verifies a member through the API."""
    return lambda who: register_member(api, outbox, *who)


@pytest.fixture
def sign_in_existing(api):
    """Logs in an account created directly in the database (for example an administrator)."""

    def _login(user, display_name):
        member = Member(api, user.email, display_name)
        response = member.login(password="campus123")
        assert response.status_code == 200, response.text
        return member

    return _login


@pytest.fixture
def admin(make_user, sign_in_existing):
    """An administrator. The server command that creates the first one (FR-31) does
    not exist yet (documented blocker E2E-B2), so the role is set in the database."""
    user = make_user(email="admin@itu.edu.tr", role="ADMIN", display_name="Admin")
    return sign_in_existing(user, "Admin")
