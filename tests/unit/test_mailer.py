"""E-mail sender (WBS-2.1). No real request is sent."""

import httpx
import pytest

from app.auth import mailer


class FakeResponse:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


@pytest.fixture
def brevo(monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "brevo")
    monkeypatch.setenv("BREVO_API_KEY", "test-key")
    monkeypatch.setenv("EMAIL_SENDER", "sender@example.com")
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse(201)

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def test_console_backend_sends_nothing(monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "console")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: pytest.fail("no request expected"))
    mailer.send_verification_code("a@itu.edu.tr", "123456", 10)


def test_brevo_request(brevo):
    mailer.send_verification_code("a@itu.edu.tr", "123456", 10)
    [(url, kwargs)] = brevo
    assert url == mailer.BREVO_URL
    assert kwargs["headers"]["api-key"] == "test-key"
    assert kwargs["json"]["to"] == [{"email": "a@itu.edu.tr"}]
    assert kwargs["json"]["sender"]["email"] == "sender@example.com"
    assert "123456" in kwargs["json"]["subject"]
    assert "10 minutes" in kwargs["json"]["textContent"]
    assert kwargs["timeout"] == mailer.TIMEOUT_SECONDS


@pytest.mark.parametrize("missing", ["BREVO_API_KEY", "EMAIL_SENDER"])
def test_brevo_without_settings_fails(brevo, monkeypatch, missing):
    monkeypatch.delenv(missing)
    with pytest.raises(mailer.EmailDeliveryError):
        mailer.send_verification_code("a@itu.edu.tr", "123456", 10)
    assert brevo == []


def test_brevo_refusal_fails(brevo, monkeypatch):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FakeResponse(400, "sender not valid"))
    with pytest.raises(mailer.EmailDeliveryError):
        mailer.send_verification_code("a@itu.edu.tr", "123456", 10)


def test_brevo_unreachable_fails(brevo, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ConnectTimeout("timeout")

    monkeypatch.setattr(httpx, "post", timeout)
    with pytest.raises(mailer.EmailDeliveryError):
        mailer.send_verification_code("a@itu.edu.tr", "123456", 10)


def test_unknown_backend_fails(monkeypatch):
    monkeypatch.setenv("EMAIL_BACKEND", "smtp")
    with pytest.raises(mailer.EmailDeliveryError):
        mailer.send_verification_code("a@itu.edu.tr", "123456", 10)
