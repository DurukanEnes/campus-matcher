"""Sends the one-time codes by e-mail (WBS-2.1, FR-02; reused by WBS-2.4).

EMAIL_BACKEND selects the sender:
  console  (default) writes the code to the log; for local development only.
  brevo    sends through the Brevo HTTP API. Render's free tier blocks SMTP,
           so an HTTP API is used. Needs BREVO_API_KEY and EMAIL_SENDER
           (a sender address verified in Brevo).
"""

import logging
import os

import httpx

logger = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
SENDER_NAME = "CampusMatcher"
TIMEOUT_SECONDS = 10


class EmailDeliveryError(Exception):
    """The e-mail service is not configured or did not accept the e-mail."""


def send_verification_code(to: str, code: str, minutes_valid: int) -> None:
    subject = f"Your CampusMatcher code: {code}"
    text = (
        f"Your CampusMatcher verification code is {code}.\n\n"
        f"It is valid for {minutes_valid} minutes. If you did not sign up, "
        "you can ignore this e-mail."
    )
    send_email(to, subject, text)


def send_password_reset_code(to: str, code: str, minutes_valid: int) -> None:
    """FR-24 (WBS-2.4)."""
    subject = f"Your CampusMatcher password reset code: {code}"
    text = (
        f"Your CampusMatcher password reset code is {code}.\n\n"
        f"It is valid for {minutes_valid} minutes. If you did not ask to reset "
        "your password, you can ignore this e-mail; your password stays the same."
    )
    send_email(to, subject, text)


def send_email(to: str, subject: str, text: str) -> None:
    backend = os.getenv("EMAIL_BACKEND", "console").strip().lower()
    if backend == "console":
        logger.warning("EMAIL_BACKEND=console; e-mail to %s: %s\n%s", to, subject, text)
        return
    if backend == "brevo":
        _send_with_brevo(to, subject, text)
        return
    raise EmailDeliveryError(f"Unknown EMAIL_BACKEND: {backend}")


def _send_with_brevo(to: str, subject: str, text: str) -> None:
    api_key = os.getenv("BREVO_API_KEY")
    sender = os.getenv("EMAIL_SENDER")
    if not api_key or not sender:
        raise EmailDeliveryError("BREVO_API_KEY and EMAIL_SENDER must be set")
    try:
        response = httpx.post(
            BREVO_URL,
            headers={"api-key": api_key, "accept": "application/json"},
            json={
                "sender": {"name": SENDER_NAME, "email": sender},
                "to": [{"email": to}],
                "subject": subject,
                "textContent": text,
            },
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        logger.error("Brevo request failed: %s", exc.__class__.__name__)
        raise EmailDeliveryError("E-mail service unreachable") from exc
    if response.status_code >= 300:
        # The body explains the reason (e.g. unverified sender); it holds no secret.
        logger.error("Brevo refused the e-mail: %s %s", response.status_code, response.text[:500])
        raise EmailDeliveryError(f"E-mail service answered {response.status_code}")
