import os
from datetime import time
from types import SimpleNamespace

# Test settings; set before any app module reads them.
os.environ.setdefault("JWT_SECRET", "test-secret-" + "x" * 32)
os.environ.setdefault("BCRYPT_ROUNDS", "4")
os.environ["EMAIL_BACKEND"] = "console"  # tests never send real e-mail

import pg_support
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.activities.service import now_local
from app.auth import mailer, rate_limit
from app.auth import service as auth_service
from app.auth.passwords import hash_password
from app.database.dependencies import get_db
from app.database.models import (
    ActivityPost,
    AuthSession,
    Block,
    Category,
    Chat,
    EmailVerification,
    JoinRequest,
    LoginFailure,
    Match,
    Message,
    PushToken,
    Report,
    User,
    UserProfile,
    Venue,
)
from app.main import app

TEST_TABLES = [
    User,
    UserProfile,
    PushToken,
    AuthSession,
    EmailVerification,
    LoginFailure,
    Category,
    Venue,
    ActivityPost,
    Block,
    JoinRequest,
    Match,
    Chat,
    Message,
    Report,
]


@compiles(JSONB, "sqlite")
def _jsonb_on_sqlite(type_, compiler, **kw):
    return "JSON"


def _sqlite_metadata() -> MetaData:
    """A copy of the test tables without PostgreSQL-only defaults such as
    '[]'::jsonb; the app always sends those values itself."""
    metadata = MetaData()
    for model in TEST_TABLES:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if column.server_default is not None and "::" in str(column.server_default.arg):
                column.server_default = None
    return metadata

DEFAULT_PASSWORD = "campus123"


def pytest_addoption(parser):
    parser.addoption(
        "--run-staging",
        action="store_true",
        default=False,
        help="WBS-10.2b: allow tests/staging to contact the staging server (also needs STAGING_* variables).",
    )


@pytest.fixture(scope="session", autouse=True)
def _migration_database_is_disposable():
    """WBS-10.2b: tests/integration/test_postgresql_migration.py rewrites a PostgreSQL schema,
    so its URL gets the same safety checks as TEST_DATABASE_URL (local, not port 5432, name
    prefix cm_mig_, disposable marker) before any test runs. That test file is unchanged."""
    pg_support.guarded_url("MIGRATION_TEST_DATABASE_URL", pg_support.MIGRATION_PREFIX)


@pytest.fixture(autouse=True)
def _reset_rate_limit():
    """The request limit counts in memory per process; every test starts at zero."""
    rate_limit.limiter.reset()
    yield
    rate_limit.limiter.reset()


@pytest.fixture
def db():
    if pg_support.enabled():  # opt-in PostgreSQL (WBS-10.2b); SQLite stays the default
        session = pg_support.open_session()
        try:
            yield session
        finally:
            session.close()
        return
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # SQLite ignores foreign keys by default; the cascades (post -> request ->
    # match -> chat -> message) must work as they do on PostgreSQL.
    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    # Only the tables these tests need (other models use PostgreSQL types).
    _sqlite_metadata().create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):
    def _make(
        email="user@itu.edu.tr",
        password=DEFAULT_PASSWORD,
        role="USER",
        status="ACTIVE",
        display_name="Test User",
    ):
        user = User(
            email=email,
            password_hash=hash_password(password),
            account_type="STUDENT",
            role=role,
            status=status,
        )
        db.add(user)
        db.flush()
        db.add(
            UserProfile(
                user_id=user.id,
                full_name=display_name,
                interests=[],
                activity_preferences={},
            )
        )
        db.commit()
        return user

    return _make


@pytest.fixture
def outbox(monkeypatch):
    """Collects the codes that would be e-mailed: a list of (address, code)."""
    sent = []
    monkeypatch.setattr(
        mailer,
        "send_verification_code",
        lambda to, code, minutes_valid: sent.append((to, code)),
    )
    return sent


@pytest.fixture
def auth_headers(db):
    """Signs the user in on a new session and returns the request headers."""

    def _headers(user):
        issued = auth_service.start_session(db, user)
        return {"Authorization": f"Bearer {issued.access_token}"}

    return _headers


@pytest.fixture
def make_venue(db):
    """Creates a category (reused by name) and a venue in it."""

    def _make(category="Library", name="Mustafa İnan Library"):
        category_row = db.query(Category).filter_by(name=category).one_or_none()
        if category_row is None:
            category_row = Category(name=category)
            db.add(category_row)
            db.flush()
        venue = Venue(name=name, category_id=category_row.id)
        db.add(venue)
        db.commit()
        return venue

    return _make


@pytest.fixture
def make_chat(db, make_user, make_venue):
    """An accepted match with its chat, as the accept endpoint of WBS-5.2 leaves it:
    the first message is the join request message of the requester."""

    def _make(
        owner_email="owner@itu.edu.tr",
        requester_email="requester@itu.edu.tr",
        planned_date=None,
        request_message="Can I join you?",
    ):
        owner = make_user(email=owner_email, display_name="Owner")
        requester = make_user(email=requester_email, display_name="Requester")
        venue = db.query(Venue).first() or make_venue()
        post = ActivityPost(
            owner_id=owner.id,
            category_id=venue.category_id,
            venue_id=venue.id,
            planned_date=planned_date or now_local().date(),
            start_time=time(10, 0),
            end_time=time(11, 0),
            status="MATCHED",
        )
        db.add(post)
        db.flush()
        request = JoinRequest(
            activity_id=post.id,
            requester_id=requester.id,
            request_message=request_message,
            status="ACCEPTED",
        )
        db.add(request)
        db.flush()
        match = Match(activity_id=post.id, join_request_id=request.id)
        db.add(match)
        db.flush()
        chat = Chat(join_request_id=request.id)
        db.add(chat)
        db.flush()
        db.add(Message(chat_id=chat.id, sender_id=requester.id, content=request_message))
        db.commit()
        return SimpleNamespace(
            owner=owner, requester=requester, post=post, match=match, chat=chat
        )

    return _make
