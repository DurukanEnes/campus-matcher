"""Password reset with an e-mailed code (WBS-2.4, FR-24, UC-15)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.auth import mailer, password_reset, registration, service
from app.database.models import AuthSession, LoginFailure

DEFAULT_PASSWORD = "campus123"  # same as make_user in conftest.py

EMAIL = "zeynep@itu.edu.tr"
NEW_PASSWORD = "newpass456"


@pytest.fixture
def reset_outbox(monkeypatch):
    """The reset codes that would be e-mailed: a list of (address, code)."""
    sent = []
    monkeypatch.setattr(
        mailer,
        "send_password_reset_code",
        lambda to, code, minutes_valid: sent.append((to, code)),
    )
    return sent


def request_reset(client, email=EMAIL):
    return client.post("/auth/password-reset/request", json={"email": email})


def confirm(client, code, password=NEW_PASSWORD, email=EMAIL):
    body = {"email": email, "code": code, "new_password": password}
    return client.post("/auth/password-reset/confirm", json=body)


def login(client, password, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password})


def error_code(response):
    return response.json()["detail"]["code"]


def wrong(code):
    return f"{(int(code) + 1) % 10**6:06d}"


def test_reset_sets_the_new_password(client, make_user, reset_outbox):
    make_user(EMAIL)
    assert request_reset(client, email=" Zeynep@ITU.edu.tr ").status_code == 204
    [(to, code)] = reset_outbox
    assert to == EMAIL

    assert confirm(client, code).status_code == 204
    assert login(client, NEW_PASSWORD).status_code == 200
    assert error_code(login(client, DEFAULT_PASSWORD)) == "INVALID_CREDENTIALS"


def test_reset_signs_out_every_device(client, db, make_user, reset_outbox):
    make_user(EMAIL)
    first = login(client, DEFAULT_PASSWORD).json()
    second = login(client, DEFAULT_PASSWORD).json()
    request_reset(client)
    confirm(client, reset_outbox[0][1])

    for session in (first, second):
        refreshed = client.post("/auth/refresh", json={"refresh_token": session["refresh_token"]})
        assert refreshed.status_code == 401
        me = client.get("/auth/me", headers={"Authorization": f"Bearer {session['access_token']}"})
        assert me.status_code == 401
    assert db.query(AuthSession).filter(AuthSession.revoked_at.is_(None)).count() == 0


def test_reset_lifts_the_login_lock(client, db, make_user, reset_outbox):
    make_user(EMAIL)
    for _ in range(service.MAX_FAILED_LOGINS):
        login(client, "wrong-pass1")
    assert error_code(login(client, DEFAULT_PASSWORD)) == "LOGIN_LOCKED"

    request_reset(client)
    confirm(client, reset_outbox[0][1])
    assert db.query(LoginFailure).count() == 0
    assert login(client, NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize("status", [None, "PENDING", "SUSPENDED"], ids=["unknown", "unverified", "suspended"])
def test_request_reveals_nothing_and_sends_nothing(client, make_user, reset_outbox, outbox, status):
    if status is not None:
        make_user(EMAIL, status=status)
    assert request_reset(client).status_code == 204
    assert reset_outbox == []
    assert outbox == []


def test_member_whose_suspension_ended_can_reset(client, db, make_user, reset_outbox):
    user = make_user(EMAIL, status="SUSPENDED")
    user.suspended_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert request_reset(client).status_code == 204
    assert len(reset_outbox) == 1


def test_weak_new_password_is_refused_without_using_an_attempt(client, make_user, reset_outbox):
    make_user(EMAIL)
    request_reset(client)
    code = reset_outbox[0][1]
    for _ in range(registration.MAX_WRONG_ATTEMPTS):
        response = confirm(client, code, password="abcdefgh")
        assert response.status_code == 400
        assert error_code(response) == "WEAK_PASSWORD"
    assert confirm(client, code).status_code == 204


def test_wrong_code_is_rejected_and_the_password_stays(client, make_user, reset_outbox):
    make_user(EMAIL)
    request_reset(client)
    response = confirm(client, wrong(reset_outbox[0][1]))
    assert response.status_code == 400
    assert error_code(response) == "INVALID_CODE"
    assert login(client, DEFAULT_PASSWORD).status_code == 200


def test_code_is_rejected_after_5_wrong_attempts(client, make_user, reset_outbox):
    make_user(EMAIL)
    request_reset(client)
    code = reset_outbox[0][1]
    for _ in range(registration.MAX_WRONG_ATTEMPTS):
        confirm(client, wrong(code))
    assert error_code(confirm(client, code)) == "TOO_MANY_ATTEMPTS"


def test_code_cannot_be_used_twice(client, make_user, reset_outbox):
    make_user(EMAIL)
    request_reset(client)
    code = reset_outbox[0][1]
    assert confirm(client, code).status_code == 204
    assert error_code(confirm(client, code, password="third-pass7")) == "INVALID_CODE"


def test_code_expires_after_10_minutes(db, make_user, reset_outbox):
    make_user(EMAIL)
    sent_at = datetime.now(UTC)
    password_reset.request_reset(db, EMAIL, now=sent_at)
    with pytest.raises(service.AuthError) as exc:
        password_reset.confirm_reset(db, EMAIL, reset_outbox[0][1], NEW_PASSWORD, now=sent_at + registration.CODE_TTL)
    assert exc.value.code == "CODE_EXPIRED"


def test_code_limits_of_verification_apply(client, make_user, reset_outbox):
    make_user(EMAIL)
    assert request_reset(client).status_code == 204
    response = request_reset(client)
    assert response.status_code == 429
    assert error_code(response) == "CODE_RATE_LIMITED"
    assert 1 <= int(response.headers["Retry-After"]) <= 60
    assert len(reset_outbox) == 1


def test_verification_code_of_an_unverified_account_cannot_reset(client, make_user, outbox):
    client.post(
        "/auth/register",
        json={"email": EMAIL, "password": DEFAULT_PASSWORD, "display_name": "Zeynep"},
    )
    response = confirm(client, outbox[0][1])
    assert response.status_code == 400
    assert error_code(response) == "INVALID_CODE"


def test_email_service_down_answers_503(client, make_user, monkeypatch):
    make_user(EMAIL)

    def fail(to, code, minutes_valid):
        raise mailer.EmailDeliveryError("down")

    monkeypatch.setattr(mailer, "send_password_reset_code", fail)
    response = request_reset(client)
    assert response.status_code == 503
    assert error_code(response) == "EMAIL_UNAVAILABLE"


def test_reset_email_names_the_purpose(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, text: sent.append((subject, text)))
    mailer.send_password_reset_code(EMAIL, "123456", 10)
    [(subject, text)] = sent
    assert "password reset" in subject and "123456" in subject
    assert "10 minutes" in text
