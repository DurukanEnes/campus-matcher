"""Exercise the request-chat migration in a rolled-back PostgreSQL schema.

Set MIGRATION_TEST_DATABASE_URL explicitly to a disposable PostgreSQL database.
The test never uses DATABASE_URL implicitly and rolls back its entire schema.
"""

import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.activities import matches
from app.auth.passwords import hash_password
from app.auth.service import AuthError
from app.database.models import ActivityPost, Chat, Match, User
from app.profiles.deletion import delete_account

VERSIONS = Path(__file__).resolve().parents[2] / "alembic" / "versions"


def _upgrade(connection, filename):
    spec = importlib.util.spec_from_file_location("migration_under_test", VERSIONS / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with Operations.context(MigrationContext.configure(connection)):
        module.upgrade()


def test_request_chat_migration_on_postgresql(monkeypatch):
    url = os.getenv("MIGRATION_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set MIGRATION_TEST_DATABASE_URL to an isolated PostgreSQL database")
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url)
    schema = "migration_test_" + uuid4().hex
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
                for filename in (
                    "a7f1c252278a_create_initial_database_schema.py",
                    "c06ba3508c86_add_category_relationship_to_venues.py",
                    "c41e9b2d7a10_add_auth_sessions.py",
                    "d3a9f61b2e47_add_suspension_end_and_reported_post.py",
                    "d52b8e14f6a3_add_message_client_id.py",
                    "e8b4a7c93d51_add_report_evidence.py",
                ):
                    _upgrade(connection, filename)
                connection.execute(text("INSERT INTO users (id,email,password_hash,account_type,status) VALUES (1,'a@itu.edu.tr','x','STUDENT','ACTIVE'),(2,'b@itu.edu.tr','x','STUDENT','ACTIVE')"))
                connection.execute(text("INSERT INTO categories (id,name) VALUES (1,'Library')"))
                connection.execute(text("INSERT INTO venues (id,name,category_id) VALUES (1,'Library',1)"))
                connection.execute(text("INSERT INTO activity_posts (id,owner_id,category_id,venue_id,planned_date,start_time,end_time,status) VALUES (1,1,1,1,'2030-01-01','10:00','11:00','MATCHED'),(2,1,1,1,'2030-01-02','10:00','11:00','OPEN')"))
                connection.execute(text("INSERT INTO join_requests (id,activity_id,requester_id,request_message,status) VALUES (1,1,2,'original','ACCEPTED'),(2,2,2,'pending','PENDING')"))
                connection.execute(text("INSERT INTO matches (id,activity_id,join_request_id) VALUES (1,1,1)"))
                connection.execute(text("INSERT INTO chats (id,match_id) VALUES (10,1)"))
                connection.execute(text("INSERT INTO messages (id,chat_id,sender_id,content) VALUES (20,10,2,'existing message')"))
                connection.execute(
                    text("INSERT INTO reports (id,reporter_id,reported_user_id,reason,status,evidence) VALUES (50,1,2,'SPAM','PENDING',CAST(:evidence AS JSONB))"),
                    {"evidence": '{"messages": [{"content": "saved evidence"}]}'},
                )

                _upgrade(connection, "e1302a7d9c41_request_chats.py")

                assert connection.execute(text("SELECT join_request_id FROM chats WHERE id=10")).scalar_one() == 1
                assert connection.execute(text("SELECT content FROM messages WHERE id=20")).scalar_one() == "existing message"
                assert connection.execute(text("SELECT evidence FROM reports WHERE id=50")).scalar_one()["messages"][0]["content"] == "saved evidence"
                assert connection.execute(text("SELECT m.content FROM chats c JOIN messages m ON m.chat_id=c.id WHERE c.join_request_id=2")).scalar_one() == "pending"
                with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                    post, match = session.get(ActivityPost, 1), session.get(Match, 1)
                    recipient, data = matches.cancel_locked(session, post, match, 2)
                    session.flush()
                    assert recipient == 1 and data["status"] == "CANCELLED"
                    assert session.get(Chat, 10) is not None
                    assert session.get(Match, 1) is None
                    assert post.status == "OPEN"
                    session.rollback()
                connection.execute(text("UPDATE join_requests SET status='REJECTED' WHERE id=2"))
                connection.execute(text("INSERT INTO join_requests (id,activity_id,requester_id,request_message,status) VALUES (3,2,2,'retry','PENDING')"))
                with pytest.raises(IntegrityError), connection.begin_nested():
                    connection.execute(text("INSERT INTO join_requests (id,activity_id,requester_id,request_message,status) VALUES (4,2,2,'duplicate','PENDING')"))
                connection.execute(text("DELETE FROM join_requests WHERE id=2"))
                assert connection.execute(text("SELECT count(*) FROM chats WHERE join_request_id=2")).scalar_one() == 0
                connection.execute(text("UPDATE users SET password_hash=:password WHERE id=2"), {"password": hash_password("campus123")})
                connection.execute(text("INSERT INTO reports (reporter_id,reported_user_id,reason,status) VALUES (1,2,'SPAM','PENDING')"))
                monkeypatch.setattr(matches, "notify_cancelled", lambda *_: None)
                with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                    user = session.get(User, 2)
                    with pytest.raises(AuthError, match="ACCOUNT_DELETION_UNAVAILABLE"):
                        delete_account(session, user, "campus123")
                    session.rollback()
                connection.execute(text("DELETE FROM reports"))
                with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
                    delete_account(session, session.get(User, 2), "campus123")
                    assert session.get(User, 2) is None
                    assert session.get(ActivityPost, 1).status == "OPEN"
                    assert session.get(Chat, 10) is None
            finally:
                transaction.rollback()
    finally:
        engine.dispose()
