"""Integration tests for WBS-5.2 join requests and matching.

These tests use SQLite for request/response behavior. SQLite intentionally
ignores ``FOR UPDATE``; PostgreSQL supplies the row-locking guarantees used by
the router in production.
"""

from datetime import datetime, time, timedelta

import pg_support
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.activities.service import ISTANBUL, now_local
from app.auth import service as auth_service
from app.auth.passwords import hash_password
from app.database.base import Base
from app.database.dependencies import get_db
from app.database.models import (
    ActivityPost,
    AuthSession,
    Block,
    Category,
    Chat,
    JoinRequest,
    Match,
    Message,
    User,
    Venue,
)
from app.main import app
from app.routers import join_requests

TEST_TABLES = [
    User.__table__,
    AuthSession.__table__,
    Category.__table__,
    Venue.__table__,
    ActivityPost.__table__,
    Block.__table__,
    JoinRequest.__table__,
    Match.__table__,
    Chat.__table__,
    Message.__table__,
]


@pytest.fixture
def db():
    if pg_support.enabled():  # opt-in PostgreSQL (WBS-10.2b): the real schema, real FOR UPDATE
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
    Base.metadata.create_all(engine, tables=TEST_TABLES)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE user_profiles (
                user_id INTEGER PRIMARY KEY,
                full_name VARCHAR(150) NOT NULL,
                faculty VARCHAR(150),
                department VARCHAR(150),
                interests JSON NOT NULL DEFAULT '[]',
                activity_preferences JSON NOT NULL DEFAULT '{}',
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE user_profiles")
    Base.metadata.drop_all(engine, tables=TEST_TABLES)
    engine.dispose()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):
    def _make(email: str, *, status: str = "ACTIVE") -> User:
        user = User(
            email=email,
            password_hash=hash_password("campus123"),
            account_type="STUDENT",
            status=status,
        )
        db.add(user)
        db.commit()
        return user

    return _make


@pytest.fixture
def auth_headers(db):
    def _headers(user: User) -> dict[str, str]:
        issued = auth_service.start_session(db, user)
        return {"Authorization": f"Bearer {issued.access_token}"}

    return _headers


@pytest.fixture
def notification_calls(monkeypatch):
    calls = []

    def record(_db, user_id, payload):
        calls.append((user_id, payload))
        return 1

    monkeypatch.setattr(join_requests, "send_to_user", record)
    return calls


def create_activity(db, owner: User, *, status: str = "OPEN") -> ActivityPost:
    category = Category(name="Library")
    db.add(category)
    db.flush()
    venue = Venue(name="Mustafa İnan Library", category_id=category.id)
    db.add(venue)
    db.flush()
    activity = ActivityPost(
        owner_id=owner.id,
        category_id=category.id,
        venue_id=venue.id,
        planned_date=now_local().date() + timedelta(days=1),
        start_time=time(14, 0),
        end_time=time(16, 0),
        status=status,
    )
    db.add(activity)
    db.commit()
    return activity


def create_request(db, activity: ActivityPost, requester: User, message="Can I join?"):
    request = JoinRequest(
        activity_id=activity.id,
        requester_id=requester.id,
        request_message=message,
        status="PENDING",
    )
    db.add(request)
    db.flush()
    chat = Chat(join_request_id=request.id)
    db.add(chat)
    db.flush()
    db.add(Message(chat_id=chat.id, sender_id=requester.id, content=message))
    db.commit()
    return request


def error_code(response) -> str:
    return response.json()["detail"]["code"]


@pytest.mark.parametrize("minutes_after_end, expected", [(-1, 201), (0, 409)], ids=["running", "ended"])
def test_a_post_cannot_be_joined_after_its_window_ended(
    client, db, make_user, auth_headers, monkeypatch, notification_calls, minutes_after_end, expected
):
    """FR-10: nobody can join a post once its window has ended, also before the 23:59 deletion."""
    activity = create_activity(db, make_user("owner@itu.edu.tr"))
    end = datetime.combine(activity.planned_date, activity.end_time, tzinfo=ISTANBUL)
    monkeypatch.setattr(join_requests, "_now", lambda: end + timedelta(minutes=minutes_after_end))

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(make_user("requester@itu.edu.tr")),
    )

    assert response.status_code == expected
    if expected == 409:
        assert response.json()["detail"]["code"] == "ACTIVITY_NOT_OPEN"
        assert notification_calls == []


def test_create_request_succeeds_and_notifies_owner(
    client, db, make_user, auth_headers, notification_calls
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "  Can I join?  "},
        headers=auth_headers(requester),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["activity_id"] == activity.id
    assert body["requester_id"] == requester.id
    assert body["request_message"] == "Can I join?"
    assert body["status"] == "PENDING"
    assert db.query(JoinRequest).count() == 1
    assert notification_calls[0][0] == owner.id
    assert notification_calls[0][1].type == "JOIN_REQUEST"


@pytest.mark.parametrize(
    ("activity_status", "path_activity_id", "expected_status", "expected_code"),
    [
        ("OPEN", 999, 404, "ACTIVITY_NOT_FOUND"),
        ("MATCHED", None, 409, "ACTIVITY_NOT_OPEN"),
    ],
)
def test_create_request_rejects_missing_or_not_open_activity(
    client,
    db,
    make_user,
    auth_headers,
    notification_calls,
    activity_status,
    path_activity_id,
    expected_status,
    expected_code,
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner, status=activity_status)

    response = client.post(
        f"/activities/{path_activity_id or activity.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(requester),
    )

    assert response.status_code == expected_status
    assert error_code(response) == expected_code
    assert notification_calls == []


def test_create_request_rejects_own_activity(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    activity = create_activity(db, owner)

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(owner),
    )

    assert response.status_code == 403
    assert error_code(response) == "CANNOT_REQUEST_OWN_ACTIVITY"


@pytest.mark.parametrize("message", ["   ", "x" * 1001])
def test_create_request_validates_message(client, db, make_user, auth_headers, message):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": message},
        headers=auth_headers(requester),
    )

    assert response.status_code == 422
    assert db.query(JoinRequest).count() == 0


def test_create_request_rejects_duplicate(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    create_request(db, activity, requester)

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Another request"},
        headers=auth_headers(requester),
    )

    assert response.status_code == 409
    assert error_code(response) == "REQUEST_ALREADY_EXISTS"


@pytest.mark.parametrize("block_owner", [True, False])
def test_create_request_rejects_blocks_in_either_direction(
    client, db, make_user, auth_headers, block_owner
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    db.add(
        Block(
            blocker_id=owner.id if block_owner else requester.id,
            blocked_id=requester.id if block_owner else owner.id,
        )
    )
    db.commit()

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(requester),
    )

    assert response.status_code == 403
    assert error_code(response) == "JOIN_REQUEST_NOT_ALLOWED"


def test_create_request_requires_authentication(client, db, make_user):
    owner = make_user("owner@itu.edu.tr")
    activity = create_activity(db, owner)

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Can I join?"},
    )

    assert response.status_code == 401


def test_notification_failure_does_not_undo_created_request(
    client, db, make_user, auth_headers, monkeypatch
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    monkeypatch.setattr(
        join_requests,
        "send_to_user",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("FCM unavailable")),
    )

    response = client.post(
        f"/activities/{activity.id}/requests",
        json={"request_message": "Can I join?"},
        headers=auth_headers(requester),
    )

    assert response.status_code == 201
    assert db.query(JoinRequest).one().status == "PENDING"


def test_owner_can_get_incoming_requests_with_requester_profile(
    client, db, make_user, auth_headers
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    request = create_request(db, activity, requester, "I am studying for an exam.")
    db.execute(
        text(
            """
            INSERT INTO user_profiles
                (user_id, full_name, faculty, department, interests, activity_preferences)
            VALUES
                (:user_id, :full_name, :faculty, :department, :interests, :preferences)
            """
        ),
        {
            "user_id": requester.id,
            "full_name": "Mert Demir",
            "faculty": "Electrical and Electronics",
            "department": "Computer Engineering",
            "interests": "[]",
            "preferences": "{}",
        },
    )
    db.commit()

    response = client.get(
        f"/activities/{activity.id}/requests", headers=auth_headers(owner)
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": request.id,
            "activity_id": activity.id,
            "requester_id": requester.id,
            "request_message": "I am studying for an exam.",
            "status": "PENDING",
            "created_at": response.json()[0]["created_at"],
            "responded_at": None,
            "chat_id": db.query(Chat).filter_by(join_request_id=request.id).one().id,
            "match_id": None,
            "activity": {
                "id": activity.id,
                "owner_id": owner.id,
                "owner_name": None,
                "category": "Library",
                "venue": "Mustafa İnan Library",
                "planned_date": activity.planned_date.isoformat(),
                "start_time": "14:00:00",
                "end_time": "16:00:00",
            },
            "requester_profile": {
                "full_name": "Mert Demir",
                "faculty": "Electrical and Electronics",
                "department": "Computer Engineering",
            },
        }
    ]


def test_non_owner_cannot_get_incoming_requests(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    other_user = make_user("other@itu.edu.tr")
    activity = create_activity(db, owner)

    response = client.get(
        f"/activities/{activity.id}/requests", headers=auth_headers(other_user)
    )

    assert response.status_code == 403
    assert error_code(response) == "NOT_ACTIVITY_OWNER"


def test_get_incoming_requests_rejects_missing_activity(client, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")

    response = client.get("/activities/999/requests", headers=auth_headers(owner))

    assert response.status_code == 404
    assert error_code(response) == "ACTIVITY_NOT_FOUND"


def test_accept_request_creates_match_chat_and_initial_message(
    client, db, make_user, auth_headers, notification_calls
):
    owner = make_user("owner@itu.edu.tr")
    accepted_requester = make_user("accepted@itu.edu.tr")
    rejected_requester = make_user("rejected@itu.edu.tr")
    activity = create_activity(db, owner)
    accepted_request = create_request(db, activity, accepted_requester, "Study together?")
    rejected_request = create_request(db, activity, rejected_requester, "May I join too?")

    response = client.post(
        f"/requests/{accepted_request.id}/accept", headers=auth_headers(owner)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "REQUEST_ACCEPTED"
    db.refresh(activity)
    db.refresh(accepted_request)
    db.refresh(rejected_request)
    assert activity.status == "MATCHED"
    assert accepted_request.status == "ACCEPTED"
    assert rejected_request.status == "REJECTED"
    assert accepted_request.responded_at is not None
    assert rejected_request.responded_at is not None
    match = db.query(Match).one()
    chat = db.query(Chat).filter_by(join_request_id=accepted_request.id).one()
    message = db.query(Message).filter_by(chat_id=chat.id).one()
    assert (match.activity_id, match.join_request_id) == (activity.id, accepted_request.id)
    assert chat.join_request_id == accepted_request.id
    assert match.id == body["match_id"]
    assert message.chat_id == chat.id == body["chat_id"]
    assert (message.sender_id, message.content) == (accepted_requester.id, "Study together?")
    assert {(user_id, payload.data["status"]) for user_id, payload in notification_calls} == {
        (accepted_requester.id, "ACCEPTED"),
        (rejected_requester.id, "REJECTED"),
    }


def test_accept_notification_failure_does_not_undo_match(
    client, db, make_user, auth_headers, monkeypatch
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    request = create_request(db, activity, requester, "Study together?")
    monkeypatch.setattr(
        join_requests,
        "send_to_user",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("FCM unavailable")),
    )

    response = client.post(f"/requests/{request.id}/accept", headers=auth_headers(owner))

    assert response.status_code == 200
    db.refresh(activity)
    db.refresh(request)
    assert activity.status == "MATCHED"
    assert request.status == "ACCEPTED"
    match = db.query(Match).one()
    chat = db.query(Chat).one()
    message = db.query(Message).one()
    assert (match.activity_id, match.join_request_id) == (activity.id, request.id)
    assert chat.join_request_id == request.id
    assert (message.chat_id, message.sender_id, message.content) == (
        chat.id,
        requester.id,
        "Study together?",
    )


def test_non_owner_cannot_accept_request(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    other_user = make_user("other@itu.edu.tr")
    request = create_request(db, create_activity(db, owner), requester)

    response = client.post(f"/requests/{request.id}/accept", headers=auth_headers(other_user))

    assert response.status_code == 403
    assert error_code(response) == "NOT_ACTIVITY_OWNER"


@pytest.mark.parametrize("outcome", ["accept", "reject"])
def test_processed_request_cannot_be_decided_again(
    client, db, make_user, auth_headers, outcome
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    request = create_request(db, create_activity(db, owner), requester)
    headers = auth_headers(owner)

    first = client.post(f"/requests/{request.id}/{outcome}", headers=headers)
    second = client.post(f"/requests/{request.id}/{outcome}", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 409
    assert error_code(second) == "REQUEST_NOT_PENDING"


@pytest.mark.parametrize("requester_status", ["SUSPENDED"])
def test_blocked_or_inactive_requester_cannot_be_accepted(
    client, db, make_user, auth_headers, requester_status
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr", status=requester_status)
    request = create_request(db, create_activity(db, owner), requester)

    response = client.post(f"/requests/{request.id}/accept", headers=auth_headers(owner))

    assert response.status_code == 409
    assert error_code(response) == "REQUESTER_NOT_ACTIVE"
    assert db.query(Match).count() == 0
    assert db.query(Chat).count() == 1


def test_blocked_requester_cannot_be_accepted(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    request = create_request(db, activity, requester)
    db.add(Block(blocker_id=owner.id, blocked_id=requester.id))
    db.commit()

    response = client.post(f"/requests/{request.id}/accept", headers=auth_headers(owner))

    assert response.status_code == 403
    assert error_code(response) == "JOIN_REQUEST_NOT_ALLOWED"
    assert db.query(Match).count() == 0
    assert db.query(Chat).count() == 1


def test_conflicting_acceptance_does_not_create_duplicate_match(
    client, db, make_user, auth_headers
):
    owner = make_user("owner@itu.edu.tr")
    first_requester = make_user("first@itu.edu.tr")
    second_requester = make_user("second@itu.edu.tr")
    activity = create_activity(db, owner)
    first_request = create_request(db, activity, first_requester)
    second_request = create_request(db, activity, second_requester)
    headers = auth_headers(owner)

    assert client.post(f"/requests/{first_request.id}/accept", headers=headers).status_code == 200
    second = client.post(f"/requests/{second_request.id}/accept", headers=headers)

    assert second.status_code == 409
    assert error_code(second) == "REQUEST_NOT_PENDING"
    assert db.query(Match).count() == 1
    assert db.query(Chat).count() == 2


def test_reject_request_keeps_activity_open_without_match_or_chat(
    client, db, make_user, auth_headers, notification_calls
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    request = create_request(db, activity, requester)

    response = client.post(f"/requests/{request.id}/reject", headers=auth_headers(owner))

    assert response.status_code == 200
    assert response.json() == {"message": "REQUEST_REJECTED", "request_id": request.id}
    db.refresh(activity)
    db.refresh(request)
    assert activity.status == "OPEN"
    assert request.status == "REJECTED"
    assert request.responded_at is not None
    assert db.query(Match).count() == 0
    assert db.query(Chat).count() == 1
    assert notification_calls[0][0] == requester.id
    assert notification_calls[0][1].data["status"] == "REJECTED"


def test_reject_notification_failure_does_not_undo_rejection(
    client, db, make_user, auth_headers, monkeypatch
):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    activity = create_activity(db, owner)
    request = create_request(db, activity, requester)
    monkeypatch.setattr(
        join_requests,
        "send_to_user",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("FCM unavailable")),
    )

    response = client.post(f"/requests/{request.id}/reject", headers=auth_headers(owner))

    assert response.status_code == 200
    db.refresh(activity)
    db.refresh(request)
    assert activity.status == "OPEN"
    assert request.status == "REJECTED"
    assert db.query(Match).count() == 0
    assert db.query(Chat).count() == 1


def test_non_owner_cannot_reject_request(client, db, make_user, auth_headers):
    owner = make_user("owner@itu.edu.tr")
    requester = make_user("requester@itu.edu.tr")
    other_user = make_user("other@itu.edu.tr")
    request = create_request(db, create_activity(db, owner), requester)

    response = client.post(f"/requests/{request.id}/reject", headers=auth_headers(other_user))

    assert response.status_code == 403
    assert error_code(response) == "NOT_ACTIVITY_OWNER"
