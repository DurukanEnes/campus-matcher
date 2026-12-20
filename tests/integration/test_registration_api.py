"""Registration and e-mail verification (WBS-2.1).

Done criterion: unverified or non-İTÜ accounts are rejected (FR-01, FR-02).
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.auth import mailer, registration, service
from app.database.models import EmailVerification, User, UserProfile

EMAIL = "zeynep@itu.edu.tr"
PASSWORD = "campus123"


def register(client, email=EMAIL, password=PASSWORD, display_name="Zeynep", **extra):
    body = {"email": email, "password": password, "display_name": display_name, **extra}
    return client.post("/auth/register", json=body)


def verify(client, code, email=EMAIL, password=PASSWORD):
    return client.post("/auth/verify-email", json={"email": email, "code": code, "password": password})


def resend(client, email=EMAIL):
    return client.post("/auth/resend-code", json={"email": email})


def error_code(response):
    return response.json()["detail"]["code"]


def wrong(code):
    return f"{(int(code) + 1) % 10**6:06d}"


# --- Register (FR-01) -------------------------------------------------------------


def test_register_creates_an_unverified_member_and_sends_a_code(client, db, outbox):
    response = register(client, email="  Zeynep@ITU.edu.tr ", display_name="  Zeynep  ")
    assert response.status_code == 201
    assert response.json() == {"email": EMAIL}

    user = db.query(User).one()
    assert (user.email, user.status, user.role, user.account_type) == (
        EMAIL,
        "PENDING",
        "USER",
        "STUDENT",
    )
    assert user.password_hash.startswith("$2b$")
    assert db.get(UserProfile, user.id).full_name == "Zeynep"

    assert len(outbox) == 1
    to, code = outbox[0]
    assert to == EMAIL
    assert len(code) == 6 and code.isdigit()


@pytest.mark.parametrize(
    "email",
    [
        "zeynep@gmail.com",
        "zeynep@itu.edu.tr.evil.com",
        "zeynep@ogr.itu.edu.tr",
        "zeynep@ituedu.tr",
        "@itu.edu.tr",
        "zey nep@itu.edu.tr",
        "zeynep",
    ],
)
def test_non_itu_address_is_rejected(client, db, outbox, email):
    response = register(client, email=email)
    assert response.status_code == 400
    assert error_code(response) == "INVALID_EMAIL_DOMAIN"
    assert "@itu.edu.tr" in response.json()["detail"]["message"]
    assert db.query(User).count() == 0
    assert outbox == []


@pytest.mark.parametrize(
    "password",
    ["abc12", "abcdefgh", "12345678", "        1", "a1" * 37],
    ids=["short", "no-digit", "no-letter", "spaces-and-digit", "over-72-bytes"],
)
def test_weak_password_is_rejected(client, db, outbox, password):
    response = register(client, password=password)
    assert response.status_code == 400
    assert error_code(response) == "WEAK_PASSWORD"
    assert db.query(User).count() == 0
    assert outbox == []


def test_password_rule_accepts_non_ascii_letters(client):
    assert register(client, password="şifre1234").status_code == 201


def test_nobody_can_register_as_administrator(client, db):
    """FR-31: the registration API accepts no role."""
    response = register(client, role="ADMIN")
    assert response.status_code == 422
    assert db.query(User).count() == 0


def test_display_name_is_required(client):
    assert register(client, display_name="   ").status_code == 422


def test_registered_address_cannot_register_again(client, make_user, outbox):
    make_user(EMAIL)
    response = register(client)
    assert response.status_code == 409
    assert error_code(response) == "EMAIL_TAKEN"
    assert outbox == []


def test_unverified_account_cannot_log_in(client, outbox):
    register(client)
    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 403
    assert error_code(response) == "EMAIL_NOT_VERIFIED"


def test_registering_an_unverified_address_again_replaces_the_password(db, outbox):
    start = datetime.now(UTC)
    registration.register(db, EMAIL, "first-pass1", "First", now=start)
    registration.register(db, EMAIL, "second-pass2", "Second", now=start + timedelta(seconds=10))
    assert len(outbox) == 1  # the first code is still valid and was sent < 1 minute ago

    registration.verify_email(db, EMAIL, outbox[0][1], "second-pass2", now=start + timedelta(seconds=20))
    user = db.query(User).one()
    assert user.display_name == "Second"
    assert service.login(db, EMAIL, "second-pass2").user.id == user.id
    with pytest.raises(service.AuthError):
        service.login(db, EMAIL, "first-pass1")


@pytest.mark.parametrize("seconds_later", [10, 120], ids=["same-code", "new-code"])
def test_a_stranger_cannot_take_over_an_unverified_address(db, outbox, seconds_later):
    """Anyone can register an unverified address again, which replaces the password. The owner of
    the mailbox must not activate the account with that password by entering the code."""
    start = datetime.now(UTC)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=start)
    later = start + timedelta(seconds=seconds_later)
    registration.register(db, EMAIL, "stranger-pass1", "Stranger", now=later)
    assert len(outbox) == (1 if seconds_later < 60 else 2)

    with pytest.raises(service.AuthError) as exc:
        registration.verify_email(db, EMAIL, outbox[-1][1], PASSWORD, now=later + timedelta(seconds=5))
    assert (exc.value.status_code, exc.value.code) == (409, "REGISTRATION_CHANGED")
    assert db.query(User).one().status == "PENDING"

    # The owner registers once more; the code they already have works with their own password.
    again = later + timedelta(seconds=10)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=again)
    issued = registration.verify_email(db, EMAIL, outbox[-1][1], PASSWORD, now=again)
    assert issued.user.display_name == "Zeynep"
    assert service.login(db, EMAIL, PASSWORD).user.id == issued.user.id
    with pytest.raises(service.AuthError):
        service.login(db, EMAIL, "stranger-pass1")


def test_a_registration_that_meets_a_verification_does_not_change_the_password(db, outbox, monkeypatch):
    """The account is verified while the second registration is still hashing its password."""
    registration.register(db, EMAIL, PASSWORD, "Zeynep")
    hash_password = registration.passwords.hash_password

    def verify_meanwhile(password):
        monkeypatch.setattr(registration.passwords, "hash_password", hash_password)
        registration.verify_email(db, EMAIL, outbox[0][1], PASSWORD)
        return hash_password(password)

    monkeypatch.setattr(registration.passwords, "hash_password", verify_meanwhile)
    with pytest.raises(service.AuthError) as exc:
        registration.register(db, EMAIL, "stranger-pass1", "Stranger")
    assert exc.value.code == "EMAIL_TAKEN"
    assert service.login(db, EMAIL, PASSWORD).user.display_name == "Zeynep"


def test_verification_needs_the_password(client, outbox):
    register(client)
    response = client.post("/auth/verify-email", json={"email": EMAIL, "code": outbox[0][1]})
    assert response.status_code == 422


# --- Verify (FR-02) ---------------------------------------------------------------


def test_correct_code_activates_the_account_and_signs_in(client, db, outbox):
    register(client)
    response = verify(client, outbox[0][1])
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == EMAIL
    assert body["user"]["display_name"] == "Zeynep"
    assert body["refresh_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["display_name"] == "Zeynep"
    assert db.query(User).one().status == "ACTIVE"
    assert client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 200


def test_code_works_with_spaces_and_any_email_case(client, outbox):
    register(client)
    assert verify(client, f" {outbox[0][1]} ", email="ZEYNEP@itu.edu.tr").status_code == 200


def test_code_cannot_be_used_twice(client, outbox):
    register(client)
    assert verify(client, outbox[0][1]).status_code == 200
    again = verify(client, outbox[0][1])
    assert again.status_code == 400
    assert error_code(again) == "INVALID_CODE"


def test_wrong_code_is_rejected(client, db, outbox):
    register(client)
    response = verify(client, wrong(outbox[0][1]))
    assert response.status_code == 400
    assert error_code(response) == "INVALID_CODE"
    assert db.query(User).one().status == "PENDING"


@pytest.mark.parametrize("email", [EMAIL, "nobody@itu.edu.tr"])
def test_code_for_an_address_without_a_code_is_rejected(client, make_user, email):
    make_user(EMAIL)  # verified, so it has no pending code
    response = verify(client, "123456", email=email)
    assert response.status_code == 400
    assert error_code(response) == "INVALID_CODE"


def test_code_is_rejected_after_5_wrong_attempts(client, outbox):
    register(client)
    code = outbox[0][1]
    for _ in range(registration.MAX_WRONG_ATTEMPTS):
        assert error_code(verify(client, wrong(code))) == "INVALID_CODE"
    response = verify(client, code)
    assert response.status_code == 400
    assert error_code(response) == "TOO_MANY_ATTEMPTS"


def test_code_still_works_after_4_wrong_attempts(client, outbox):
    register(client)
    code = outbox[0][1]
    for _ in range(registration.MAX_WRONG_ATTEMPTS - 1):
        verify(client, wrong(code))
    assert verify(client, code).status_code == 200


def test_code_older_than_10_minutes_is_rejected(client, db, outbox):
    sent_at = datetime.now(UTC) - timedelta(minutes=11)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=sent_at)
    response = verify(client, outbox[0][1])
    assert response.status_code == 400
    assert error_code(response) == "CODE_EXPIRED"


def test_code_expires_exactly_after_10_minutes(db, outbox):
    sent_at = datetime.now(UTC)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=sent_at)
    with pytest.raises(service.AuthError) as exc:
        registration.verify_email(db, EMAIL, outbox[0][1], PASSWORD, now=sent_at + registration.CODE_TTL)
    assert exc.value.code == "CODE_EXPIRED"
    issued = registration.verify_email(
        db, EMAIL, outbox[0][1], PASSWORD, now=sent_at + registration.CODE_TTL - timedelta(seconds=1)
    )
    assert issued.user.status == "ACTIVE"


def test_new_code_makes_the_old_one_invalid(db, outbox):
    start = datetime.now(UTC)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=start)
    registration.resend_code(db, EMAIL, now=start + timedelta(minutes=2))
    old_code, new_code = outbox[0][1], outbox[1][1]
    if old_code == new_code:
        pytest.skip("both random codes are equal (1 in a million)")
    later = start + timedelta(minutes=3)
    with pytest.raises(service.AuthError) as exc:
        registration.verify_email(db, EMAIL, old_code, PASSWORD, now=later)
    assert exc.value.code == "INVALID_CODE"
    assert registration.verify_email(db, EMAIL, new_code, PASSWORD, now=later).user.status == "ACTIVE"


def test_code_is_not_stored_in_plain_text(client, db, outbox):
    register(client)
    stored = db.query(EmailVerification).one().otp_hash
    assert outbox[0][1] not in stored
    assert len(stored) == 64


# --- Resend (FR-02) ----------------------------------------------------------------


def test_second_code_within_a_minute_is_refused(client, outbox):
    register(client)
    response = resend(client)
    assert response.status_code == 429
    assert error_code(response) == "CODE_RATE_LIMITED"
    assert 1 <= int(response.headers["Retry-After"]) <= 60
    assert len(outbox) == 1


def test_new_code_after_a_minute_is_sent(db, outbox):
    start = datetime.now(UTC)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=start)
    registration.resend_code(db, EMAIL, now=start + registration.RESEND_INTERVAL + timedelta(seconds=1))
    assert len(outbox) == 2


def test_at_most_5_codes_an_hour(db, outbox):
    start = datetime.now(UTC) - timedelta(minutes=30)
    registration.register(db, EMAIL, PASSWORD, "Zeynep", now=start)
    for minute in range(2, 10, 2):
        registration.resend_code(db, EMAIL, now=start + timedelta(minutes=minute))
    assert len(outbox) == registration.MAX_CODES_PER_HOUR

    with pytest.raises(registration.CodeRateLimited) as exc:
        registration.resend_code(db, EMAIL, now=start + timedelta(minutes=20))
    # The first code leaves the one-hour window 40 minutes later.
    assert exc.value.retry_after_seconds == 40 * 60

    registration.resend_code(db, EMAIL, now=start + timedelta(minutes=61))
    assert len(outbox) == registration.MAX_CODES_PER_HOUR + 1


@pytest.mark.parametrize("verified", [False, True], ids=["unknown", "verified"])
def test_resend_reveals_nothing_about_other_addresses(client, make_user, outbox, verified):
    if verified:
        make_user(EMAIL)
    assert resend(client).status_code == 204
    assert outbox == []


# --- E-mail service down (UC-01 E1) -----------------------------------------------


def test_account_is_kept_when_the_email_cannot_be_sent(client, db, monkeypatch):
    def fail(to, code, minutes_valid):
        raise mailer.EmailDeliveryError("down")

    monkeypatch.setattr(mailer, "send_verification_code", fail)
    response = register(client)
    assert response.status_code == 503
    assert error_code(response) == "EMAIL_UNAVAILABLE"
    assert db.query(User).one().status == "PENDING"
    assert db.query(EmailVerification).count() == 0  # a failed send uses no limit

    sent = []
    monkeypatch.setattr(mailer, "send_verification_code", lambda to, code, m: sent.append(code))
    assert resend(client).status_code == 204
    assert verify(client, sent[0]).status_code == 200
