"""Security tests (WBS-10.3): password hashing cost and secrets in logs (NFR-01)."""

import logging

from app.auth import mailer, passwords

PASSWORD = "Synthetic-pass-1"
NEW_PASSWORD = "Synthetic-pass-2"


def test_the_default_password_hash_cost_is_12(monkeypatch):
    monkeypatch.delenv("BCRYPT_ROUNDS", raising=False)
    assert passwords.hash_password(PASSWORD).startswith("$2b$12$")


def test_passwords_and_tokens_are_not_logged(client, outbox, make_user, monkeypatch, caplog):
    reset_codes = []
    monkeypatch.setattr(
        mailer, "send_password_reset_code", lambda to, code, minutes: reset_codes.append(code)
    )
    caplog.set_level(logging.DEBUG)
    email = "logs@itu.edu.tr"

    client.post(
        "/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": "Synthetic"},
    )
    verified = client.post(
        "/auth/verify-email", json={"email": email, "code": outbox[-1][1], "password": PASSWORD}
    )
    client.post("/auth/login", json={"email": email, "password": "Wrong-pass-9"})
    signed_in = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    refreshed = client.post("/auth/refresh", json={"refresh_token": signed_in.json()["refresh_token"]})
    assert verified.status_code == signed_in.status_code == refreshed.status_code == 200
    # A second account: the first one was sent a code less than a minute ago.
    make_user(email="reset@itu.edu.tr", password=PASSWORD)
    asked = client.post("/auth/password-reset/request", json={"email": "reset@itu.edu.tr"})
    done = client.post(
        "/auth/password-reset/confirm",
        json={"email": "reset@itu.edu.tr", "code": reset_codes[-1], "new_password": NEW_PASSWORD},
    )
    assert asked.status_code == done.status_code == 204

    secrets = {PASSWORD, NEW_PASSWORD, "Wrong-pass-9"}
    for response in (verified, signed_in, refreshed):
        secrets |= {response.json()["access_token"], response.json()["refresh_token"]}
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert not any(secret in logged for secret in secrets), "a secret appears in the log"
