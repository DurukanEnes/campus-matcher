"""Login lock after 5 failed logins in 15 minutes (WBS-2.4, NFR-15)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.auth import service
from app.database.models import LoginFailure

DEFAULT_PASSWORD = "campus123"  # same as make_user in conftest.py

EMAIL = "user@itu.edu.tr"


def login(client, password=DEFAULT_PASSWORD, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password})


def fail(client, times, email=EMAIL):
    for _ in range(times):
        assert login(client, "wrong-pass1", email=email).status_code == 401


def test_sixth_attempt_is_locked_even_with_the_right_password(client, make_user):
    make_user(EMAIL)
    fail(client, service.MAX_FAILED_LOGINS)
    response = login(client)
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "LOGIN_LOCKED"
    assert 890 <= int(response.headers["Retry-After"]) <= 900


def test_four_failures_do_not_lock(client, make_user):
    make_user(EMAIL)
    fail(client, service.MAX_FAILED_LOGINS - 1)
    assert login(client).status_code == 200


def test_successful_login_clears_the_failures(client, db, make_user):
    make_user(EMAIL)
    fail(client, service.MAX_FAILED_LOGINS - 1)
    assert login(client).status_code == 200
    assert db.query(LoginFailure).count() == 0
    fail(client, service.MAX_FAILED_LOGINS - 1)
    assert login(client).status_code == 200


def test_lock_ends_15_minutes_after_the_first_counted_failure(db, make_user):
    make_user(EMAIL)
    start = datetime.now(UTC)
    for minute in range(service.MAX_FAILED_LOGINS):
        with pytest.raises(service.AuthError):
            service.login(db, EMAIL, "wrong-pass1", now=start + timedelta(minutes=minute))

    with pytest.raises(service.LoginLocked) as exc:
        service.login(db, EMAIL, DEFAULT_PASSWORD, now=start + timedelta(minutes=5))
    assert exc.value.retry_after_seconds == 10 * 60

    assert service.login(db, EMAIL, DEFAULT_PASSWORD, now=start + timedelta(minutes=15, seconds=1))


def test_failures_older_than_15_minutes_do_not_count(db, make_user):
    make_user(EMAIL)
    old = datetime.now(UTC) - timedelta(minutes=16)
    db.add_all(LoginFailure(email=EMAIL, created_at=old) for _ in range(service.MAX_FAILED_LOGINS))
    db.commit()
    assert service.login(db, EMAIL, DEFAULT_PASSWORD)


def test_unknown_address_is_locked_the_same_way(client):
    fail(client, service.MAX_FAILED_LOGINS, email="nobody@itu.edu.tr")
    response = login(client, email="nobody@itu.edu.tr")
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "LOGIN_LOCKED"


def test_lock_ignores_email_case(client, make_user):
    make_user(EMAIL)
    fail(client, service.MAX_FAILED_LOGINS, email=" USER@itu.edu.tr")
    assert login(client).status_code == 429


def test_lock_is_per_address(client, make_user):
    make_user(EMAIL)
    make_user("other@itu.edu.tr")
    fail(client, service.MAX_FAILED_LOGINS)
    assert login(client, email="other@itu.edu.tr").status_code == 200


def test_locked_login_records_no_further_failures(client, db, make_user):
    make_user(EMAIL)
    fail(client, service.MAX_FAILED_LOGINS)
    for _ in range(3):
        login(client, "wrong-pass1")
    assert db.query(LoginFailure).count() == service.MAX_FAILED_LOGINS


def test_old_security_records_are_deleted_by_the_nightly_run(db, make_user):
    from app.database.models import AuthSession, EmailVerification

    user = make_user(EMAIL)
    now = datetime.now(UTC)
    old, fresh = now - timedelta(days=2), now - timedelta(hours=1)
    db.add_all(
        [
            LoginFailure(email=EMAIL, created_at=old),
            LoginFailure(email=EMAIL, created_at=fresh),
            EmailVerification(email=EMAIL, otp_hash="x" * 64, expires_at=old, created_at=old),
            EmailVerification(email=EMAIL, otp_hash="y" * 64, expires_at=now, created_at=fresh),
            AuthSession(user_id=user.id, refresh_token_hash="a" * 64, expires_at=old),
            AuthSession(user_id=user.id, refresh_token_hash="b" * 64, expires_at=now, revoked_at=old),
            AuthSession(user_id=user.id, refresh_token_hash="c" * 64, expires_at=now + timedelta(days=9)),
        ]
    )
    db.commit()

    assert service.delete_old_security_records(db, now) == 4
    assert db.query(LoginFailure).one().created_at is not None
    assert db.query(EmailVerification).one().otp_hash == "y" * 64
    assert db.query(AuthSession).one().refresh_token_hash == "c" * 64
