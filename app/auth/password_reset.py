"""Password reset with an e-mailed code (WBS-2.4, FR-24, UC-15).

FastAPI-free like service.py. Rules:
- the code uses the table, limits, and checks of e-mail verification (FR-02):
  valid for 10 minutes and 5 wrong attempts, one a minute and 5 an hour; the
  account status tells the two apart (PENDING: verification, ACTIVE: reset);
- only active accounts get a code; the answer is the same for every address,
  so it does not reveal accounts;
- the new password follows the rule of FR-01; a reset ends every session and
  the login lock of the address.
"""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.auth import mailer, passwords, registration
from app.auth.service import (
    ACTIVE,
    AuthError,
    clear_failed_logins,
    lift_expired_suspension,
    normalize_email,
    revoke_all_sessions,
)


def _send_reset_code(to: str, code: str, minutes_valid: int) -> None:
    # Looked up at call time, so tests can replace the mailer function.
    mailer.send_password_reset_code(to, code, minutes_valid)


def request_reset(db: Session, email: str, now: datetime | None = None) -> None:
    """Sends a reset code to an active account. Does nothing for unknown,
    unverified, or suspended addresses. Raises CODE_RATE_LIMITED (429) or
    EMAIL_UNAVAILABLE (503)."""
    now = now or datetime.now(UTC)
    email = normalize_email(email)
    user = registration.find_user(db, email)
    if user is None:
        return
    if lift_expired_suspension(user, now):
        db.commit()
    if user.status != ACTIVE:
        return
    registration.check_code_limit(db, email, now)
    registration.send_code(db, email, now, send=_send_reset_code)


def confirm_reset(
    db: Session,
    email: str,
    code: str,
    new_password: str,
    now: datetime | None = None,
) -> None:
    """Sets the new password and signs the member out on every device.
    Raises WEAK_PASSWORD before the code is tried, so a weak password does not
    use up an attempt; then INVALID_CODE, CODE_EXPIRED, or TOO_MANY_ATTEMPTS."""
    now = now or datetime.now(UTC)
    email = normalize_email(email)
    registration.check_password(new_password)
    user = registration.find_user(db, email)
    if user is None or user.status != ACTIVE:
        raise AuthError(*registration.INVALID_CODE)
    latest = registration.use_latest_code(db, email, code.strip(), now)
    latest.verified_at = now
    user.password_hash = passwords.hash_password(new_password)
    clear_failed_logins(db, email)
    db.commit()
    revoke_all_sessions(db, user.id, now)
