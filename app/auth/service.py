"""Login, session, and token logic (WBS-2.2). FastAPI-free, so other
services (WBS-2.4 password reset, WBS-8.1 suspension) can call it directly.

Login lock (WBS-2.4, NFR-15): after 5 failed logins for an address within 15
minutes, login answers 429 LOGIN_LOCKED until the oldest of those failures is
15 minutes old, even with the right password. A successful login clears them.

One login per address at a time: the lock is read before the password check
and a failure is written after it, so logins sent at the same moment would all
pass the check and try more than 5 passwords. On PostgreSQL a login therefore
holds a lock on its address until it commits; a second login for the same
address meanwhile answers 429 RATE_LIMITED at once instead of waiting.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.auth import config, passwords, tokens
from app.database.models import (
    AuthSession,
    EmailVerification,
    LoginFailure,
    PushToken,
    User,
)

ACTIVE = "ACTIVE"
PENDING = "PENDING"
SUSPENDED = "SUSPENDED"


class AuthError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message


INVALID_CREDENTIALS = (401, "INVALID_CREDENTIALS", "E-mail or password is wrong.")
EMAIL_NOT_VERIFIED = (403, "EMAIL_NOT_VERIFIED", "Verify your e-mail address first.")
ACCOUNT_SUSPENDED = (403, "ACCOUNT_SUSPENDED", "This account is suspended.")
INVALID_REFRESH_TOKEN = (401, "INVALID_REFRESH_TOKEN", "Sign in again.")
SESSION_REVOKED = (401, "SESSION_REVOKED", "This session has ended. Sign in again.")
LOGIN_LOCKED = (
    429,
    "LOGIN_LOCKED",
    "Too many failed logins. Wait 15 minutes or reset your password.",
)

LOGIN_IN_PROGRESS = (
    429,
    "RATE_LIMITED",  # the code of the request limit, which the app already knows
    "Too many requests. Wait a moment and try again.",
)

MAX_FAILED_LOGINS = 5
LOGIN_LOCK_WINDOW = timedelta(minutes=15)
# First key of the PostgreSQL advisory locks taken here; no other code takes advisory locks.
LOGIN_ADVISORY_LOCK = 2411


class LoginLocked(AuthError):
    def __init__(self, retry_after: timedelta):
        super().__init__(*LOGIN_LOCKED)
        self.retry_after_seconds = max(1, int(retry_after.total_seconds() + 0.999))


class AccountSuspended(AuthError):
    """Carries the end of the suspension (UC-02 A3); None for a permanent one."""

    def __init__(self, suspended_until: datetime | None):
        super().__init__(*ACCOUNT_SUSPENDED)
        self.suspended_until = suspended_until


class LoginInProgress(AuthError):
    def __init__(self):
        super().__init__(*LOGIN_IN_PROGRESS)
        self.retry_after_seconds = 1


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    user: User


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    # SQLite (tests) returns naive datetimes; PostgreSQL returns aware ones.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def lift_expired_suspension(user: User, now: datetime | None = None) -> bool:
    """Ends a 1-day or 7-day suspension whose time is over (FR-23). The
    caller commits. Returns True if the account became active again."""
    if (
        user.status == SUSPENDED
        and user.suspended_until is not None
        and _aware(user.suspended_until) <= _now(now)
    ):
        user.status = ACTIVE
        user.suspended_until = None
        return True
    return False


def counts_as_active(user: User | None, now: datetime | None = None) -> bool:
    """ACTIVE, or SUSPENDED with an end time that has passed: the suspension is over even
    before the member logs in again and lift_expired_suspension writes it. Changes nothing."""
    if user is None:
        return False
    if user.status == ACTIVE:
        return True
    ends = user.suspended_until
    return user.status == SUSPENDED and ends is not None and _aware(ends) <= _now(now)


def _check_status(user: User, now: datetime | None = None) -> None:
    lift_expired_suspension(user, now)
    if user.status == PENDING:
        raise AuthError(*EMAIL_NOT_VERIFIED)
    if user.status != ACTIVE:
        raise AccountSuspended(user.suspended_until and _aware(user.suspended_until))


def _issue(db: Session, auth_session: AuthSession, user: User, now: datetime) -> IssuedTokens:
    refresh_token = tokens.new_refresh_token()
    auth_session.refresh_token_hash = tokens.hash_refresh_token(refresh_token)
    auth_session.last_used_at = now
    db.commit()
    access_token = tokens.create_access_token(user.id, auth_session.id, user.role, now=now)
    return IssuedTokens(access_token=access_token, refresh_token=refresh_token, user=user)


def _address_key(email: str) -> int:
    """A 32-bit key for the address (the second key of the advisory lock)."""
    return int.from_bytes(hashlib.sha256(email.encode()).digest()[:4], "big", signed=True)


def _claim_address(db: Session, email: str) -> None:
    """Locks the address until the transaction ends, or raises LoginInProgress if
    another login holds it. SQLite (tests) has no such lock and runs one at a time."""
    if db.get_bind().dialect.name != "postgresql":
        return
    claimed = db.scalar(
        select(func.pg_try_advisory_xact_lock(LOGIN_ADVISORY_LOCK, _address_key(email)))
    )
    if not claimed:
        db.rollback()
        raise LoginInProgress()


def _check_login_lock(db: Session, email: str, now: datetime) -> None:
    recent = db.scalars(
        select(LoginFailure.created_at)
        .where(LoginFailure.email == email, LoginFailure.created_at > now - LOGIN_LOCK_WINDOW)
        .order_by(LoginFailure.created_at.desc())
        .limit(MAX_FAILED_LOGINS)
    ).all()
    if len(recent) >= MAX_FAILED_LOGINS:
        db.rollback()  # ends the transaction, and with it the claim on the address
        raise LoginLocked(_aware(recent[-1]) + LOGIN_LOCK_WINDOW - now)


def _record_failed_login(db: Session, email: str, now: datetime) -> None:
    db.add(LoginFailure(email=email, created_at=now))
    db.commit()


def clear_failed_logins(db: Session, email: str) -> None:
    """Ends a login lock (successful login, password reset). The caller commits."""
    db.execute(delete(LoginFailure).where(LoginFailure.email == normalize_email(email)))


def login(db: Session, email: str, password: str, now: datetime | None = None) -> IssuedTokens:
    now = _now(now)
    email = normalize_email(email)
    # Held until the failure is written or cleared (both commit), see the module docstring.
    _claim_address(db, email)
    _check_login_lock(db, email, now)
    user = db.scalars(select(User).where(func.lower(User.email) == email)).one_or_none()

    if user is None:
        passwords.burn_password_check(password)
        _record_failed_login(db, email, now)
        raise AuthError(*INVALID_CREDENTIALS)
    if not passwords.verify_password(password, user.password_hash):
        _record_failed_login(db, email, now)
        raise AuthError(*INVALID_CREDENTIALS)
    clear_failed_logins(db, email)
    db.commit()
    # The status is checked (in start_session) only after the password, so a
    # wrong password reveals nothing about the account.
    return start_session(db, user, now)


def start_session(db: Session, user: User, now: datetime | None = None) -> IssuedTokens:
    """Signs an active user in on a new device. Also used after e-mail
    verification (WBS-2.1), which logs the member in directly."""
    now = _now(now)
    _check_status(user, now)
    auth_session = AuthSession(
        user_id=user.id,
        refresh_token_hash="",
        created_at=now,
        expires_at=now + config.REFRESH_TOKEN_TTL,
    )
    db.add(auth_session)
    db.flush()
    return _issue(db, auth_session, user, now)


def _find_active_session(db: Session, refresh_token: str, now: datetime) -> AuthSession | None:
    return db.scalars(
        select(AuthSession).where(
            AuthSession.refresh_token_hash == tokens.hash_refresh_token(refresh_token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    ).one_or_none()


def refresh(db: Session, refresh_token: str, now: datetime | None = None) -> IssuedTokens:
    now = _now(now)
    auth_session = _find_active_session(db, refresh_token, now)
    if auth_session is None:
        raise AuthError(*INVALID_REFRESH_TOKEN)
    user = auth_session.user
    try:
        _check_status(user, now)
    except AuthError:
        auth_session.revoked_at = now
        db.commit()
        raise
    # Rotation: the old refresh token stops working.
    return _issue(db, auth_session, user, now)


def logout(db: Session, refresh_token: str, now: datetime | None = None) -> None:
    now = _now(now)
    auth_session = _find_active_session(db, refresh_token, now)
    if auth_session is not None:
        auth_session.revoked_at = now
        db.commit()


# Old rows are kept for a day: longer than every window that reads them
# (code limits: 1 hour, login lock: 15 minutes).
SECURITY_RECORD_RETENTION = timedelta(days=1)


def delete_old_security_records(db: Session, now: datetime | None = None) -> int:
    """Run by the end-of-day job: deletes login failures and codes older than a
    day, and sessions that expired or were revoked more than a day ago.
    Commits; returns the number of rows deleted."""
    cutoff = _now(now) - SECURITY_RECORD_RETENTION
    deleted = 0
    for statement in (
        delete(LoginFailure).where(LoginFailure.created_at < cutoff),
        delete(EmailVerification).where(EmailVerification.created_at < cutoff),
        delete(AuthSession).where(
            (AuthSession.expires_at < cutoff) | (AuthSession.revoked_at < cutoff)
        ),
    ):
        deleted += db.execute(statement).rowcount
    db.commit()
    return deleted


def revoke_all_sessions(db: Session, user_id: int, now: datetime | None = None) -> int:
    """Signs the user out on every device (password reset FR-24, suspension FR-23).
    The devices' push tokens go too, so a signed-out device gets no more notifications
    of the account; the app registers its token again at the next sign-in.
    Commits; returns the number of sessions ended."""
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=_now(now))
    )
    db.execute(delete(PushToken).where(PushToken.user_id == user_id))
    db.commit()
    return result.rowcount


def is_session_active(
    db: Session, session_id: int, user_id: int, now: datetime | None = None
) -> bool:
    """For long-lived connections, which outlive the check of their access token.
    A revoked session and one past its end (REFRESH_TOKEN_TTL) have ended.
    Reads the database on every call, not the objects already loaded."""
    found = db.scalar(
        select(AuthSession.id).where(
            AuthSession.id == session_id,
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > _now(now),
        )
    )
    return found is not None


def user_for_access_token(db: Session, access_token: str) -> User:
    """Raises tokens.TokenError or AuthError; used by the get_current_user dependency."""
    claims = tokens.decode_access_token(access_token)
    auth_session = db.get(AuthSession, claims.session_id)
    if (
        auth_session is None
        or auth_session.user_id != claims.user_id
        or auth_session.revoked_at is not None
    ):
        raise AuthError(*SESSION_REVOKED)
    user = auth_session.user
    _check_status(user)
    return user
