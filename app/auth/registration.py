"""Registration and e-mail verification (WBS-2.1, FR-01, FR-02, FR-31).

FastAPI-free like service.py. Rules:
- only `@itu.edu.tr` addresses; a password has at least 8 characters with a
  letter and a digit; nobody can register as an administrator (FR-31);
- a 6-digit code is valid for 10 minutes and for 5 wrong attempts; only the
  latest code of an address counts, so a new code makes the old one invalid;
- a new code can be requested once a minute and 5 times an hour;
- a code activates an account only together with the password of the latest
  registration. Anyone can register an address again while it is unverified, so
  the code alone would activate the account with a stranger's password.

The code functions are shared with password reset (password_reset.py).
"""

import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import config, mailer, passwords
from app.auth.service import (
    PENDING,
    AuthError,
    IssuedTokens,
    normalize_email,
    start_session,
)
from app.database.models import EmailVerification, User, UserProfile

CODE_TTL = timedelta(minutes=10)
MAX_WRONG_ATTEMPTS = 5
RESEND_INTERVAL = timedelta(minutes=1)
MAX_CODES_PER_HOUR = 5

MIN_PASSWORD_LENGTH = 8
PASSWORD_RULE = f"Use at least {MIN_PASSWORD_LENGTH} characters with a letter and a digit."
DEFAULT_ACCOUNT_TYPE = "STUDENT"

_ITU_EMAIL = re.compile(r"[^\s@]+@itu\.edu\.tr")
_DIGIT = re.compile(r"[0-9]")

INVALID_EMAIL_DOMAIN = (400, "INVALID_EMAIL_DOMAIN", "Only @itu.edu.tr addresses can register.")
WEAK_PASSWORD = (400, "WEAK_PASSWORD", PASSWORD_RULE)
EMAIL_TAKEN = (409, "EMAIL_TAKEN", "An account with this e-mail already exists. Log in instead.")
INVALID_CODE = (400, "INVALID_CODE", "The code is wrong. Use the latest code or request a new one.")
CODE_EXPIRED = (400, "CODE_EXPIRED", "This code has expired. Request a new code.")
TOO_MANY_ATTEMPTS = (400, "TOO_MANY_ATTEMPTS", "Too many wrong codes. Request a new code.")
CODE_RATE_LIMITED = (429, "CODE_RATE_LIMITED", "Wait before requesting another code.")
REGISTRATION_CHANGED = (
    409,
    "REGISTRATION_CHANGED",
    "This address was registered again with another password. Register once more to continue.",
)
EMAIL_UNAVAILABLE = (
    503,
    "EMAIL_UNAVAILABLE",
    "The code could not be sent. Try again later.",
)


class CodeRateLimited(AuthError):
    def __init__(self, retry_after: timedelta):
        super().__init__(*CODE_RATE_LIMITED)
        self.retry_after_seconds = max(1, int(retry_after.total_seconds() + 0.999))


# --- Rules -------------------------------------------------------------------


def check_email(email: str) -> str:
    normalized = normalize_email(email)
    if not _ITU_EMAIL.fullmatch(normalized):
        raise AuthError(*INVALID_EMAIL_DOMAIN)
    return normalized


def check_password(password: str) -> None:
    """FR-01; also used by password reset (WBS-2.4)."""
    if (
        len(password) < MIN_PASSWORD_LENGTH
        or not any(ch.isalpha() for ch in password)
        or not _DIGIT.search(password)
    ):
        raise AuthError(*WEAK_PASSWORD)
    if len(password.encode("utf-8")) > passwords.MAX_PASSWORD_BYTES:
        raise AuthError(400, "WEAK_PASSWORD", "Use a password of at most 72 bytes.")


# --- Codes -------------------------------------------------------------------


def _hash_code(email: str, code: str) -> str:
    # Keyed with the server secret: a 6-digit code would be easy to find from
    # a plain hash if the database leaked.
    message = f"{email}:{code}".encode()
    return hmac.new(config.jwt_secret().encode(), message, hashlib.sha256).hexdigest()


def _new_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def _aware(value: datetime) -> datetime:
    # SQLite (tests) returns naive datetimes; PostgreSQL returns aware ones.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _latest_code(db: Session, email: str) -> EmailVerification | None:
    return db.scalars(
        select(EmailVerification)
        .where(EmailVerification.email == email)
        .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
        .limit(1)
    ).one_or_none()


def check_code_limit(db: Session, email: str, now: datetime) -> None:
    recent = db.scalars(
        select(EmailVerification.created_at)
        .where(
            EmailVerification.email == email,
            EmailVerification.created_at > now - timedelta(hours=1),
        )
        .order_by(EmailVerification.created_at)
    ).all()
    recent = [_aware(created) for created in recent]
    if recent and recent[-1] > now - RESEND_INTERVAL:
        raise CodeRateLimited(recent[-1] + RESEND_INTERVAL - now)
    if len(recent) >= MAX_CODES_PER_HOUR:
        raise CodeRateLimited(recent[-MAX_CODES_PER_HOUR] + timedelta(hours=1) - now)


def _has_usable_code(db: Session, email: str, now: datetime) -> bool:
    latest = _latest_code(db, email)
    return (
        latest is not None
        and latest.verified_at is None
        and latest.attempts_count < MAX_WRONG_ATTEMPTS
        and now < _aware(latest.expires_at)
    )


def send_code(db: Session, email: str, now: datetime, send=None) -> None:
    """Stores a new code and e-mails it with `send` (the verification e-mail by
    default). The code is saved only if the e-mail was accepted, so a failed
    send does not count against the limits."""
    send = send or mailer.send_verification_code
    code = _new_code()
    db.add(
        EmailVerification(
            email=email,
            otp_hash=_hash_code(email, code),
            expires_at=now + CODE_TTL,
            created_at=now,
        )
    )
    db.flush()
    try:
        send(email, code, int(CODE_TTL.total_seconds() // 60))
    except mailer.EmailDeliveryError as exc:
        db.rollback()
        raise AuthError(*EMAIL_UNAVAILABLE) from exc
    db.commit()


# --- Use cases -----------------------------------------------------------------


def find_user(db: Session, email: str) -> User | None:
    return db.scalars(select(User).where(func.lower(User.email) == email)).one_or_none()


def _lock_pending(db: Session, user_id: int) -> User | None:
    """Locks an account that is still unverified and reads it again, so a
    registration and a verification at the same moment cannot mix."""
    return db.scalars(
        select(User)
        .where(User.id == user_id, User.status == PENDING)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()


def register(
    db: Session,
    email: str,
    password: str,
    display_name: str,
    now: datetime | None = None,
) -> str:
    """UC-01 steps 4-5. Creates an unverified USER account and sends a code;
    returns the normalized address.

    A second registration for an address that was never verified replaces the
    password and name, and sends a new code unless the limits forbid it and the
    last code still works; without a working code it raises CodeRateLimited. Only
    whoever knows that password can verify the address.
    """
    now = now or datetime.now(UTC)
    email = check_email(email)
    check_password(password)

    user = find_user(db, email)
    if user is not None and user.status != PENDING:
        raise AuthError(*EMAIL_TAKEN)

    password_hash = passwords.hash_password(password)
    if user is not None:
        user = _lock_pending(db, user.id)
        if user is None:  # verified while the password was hashed
            db.rollback()
            raise AuthError(*EMAIL_TAKEN)
    if user is None:
        user = User(
            email=email,
            password_hash=password_hash,
            account_type=DEFAULT_ACCOUNT_TYPE,
            role="USER",
            status=PENDING,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError as exc:  # registered at the same moment
            db.rollback()
            raise AuthError(*EMAIL_TAKEN) from exc
        db.add(UserProfile(user_id=user.id, full_name=display_name, interests=[], activity_preferences={}))
    else:
        user.password_hash = password_hash
        profile = db.get(UserProfile, user.id)
        if profile is None:
            db.add(UserProfile(user_id=user.id, full_name=display_name, interests=[], activity_preferences={}))
        else:
            profile.full_name = display_name
    # UC-01 E1: the account is kept even if the e-mail cannot be sent.
    db.commit()

    try:
        check_code_limit(db, email, now)
    except CodeRateLimited:
        if _has_usable_code(db, email, now):
            return email  # the code that was already sent still works
        raise
    send_code(db, email, now)
    return email


def resend_code(db: Session, email: str, now: datetime | None = None) -> None:
    """Sends a new code to an unverified account. Does nothing for unknown or
    already verified addresses, so the answer does not reveal accounts."""
    now = now or datetime.now(UTC)
    email = normalize_email(email)
    user = find_user(db, email)
    if user is None or user.status != PENDING:
        return
    check_code_limit(db, email, now)
    send_code(db, email, now)


def verify_email(
    db: Session, email: str, code: str, password: str, now: datetime | None = None
) -> IssuedTokens:
    """UC-01 steps 6-7: activates the account and signs the member in. The code
    proves the mailbox and the password proves the registration; with another
    password the account stays unverified and the code stays valid."""
    now = now or datetime.now(UTC)
    email = normalize_email(email)
    code = code.strip()
    user = find_user(db, email)
    if user is None or user.status != PENDING:
        raise AuthError(*INVALID_CODE)
    latest = use_latest_code(db, email, code, now)
    user = _lock_pending(db, user.id)
    if user is None:  # verified by another request at the same moment
        db.rollback()
        raise AuthError(*INVALID_CODE)
    if not passwords.verify_password(password, user.password_hash):
        db.rollback()
        raise AuthError(*REGISTRATION_CHANGED)
    latest.verified_at = now
    user.status = "ACTIVE"
    db.commit()
    return start_session(db, user, now)


def use_latest_code(db: Session, email: str, code: str, now: datetime) -> EmailVerification:
    """Checks `code` against the latest code of the address and returns it; the
    caller marks it used. Raises INVALID_CODE, CODE_EXPIRED, or
    TOO_MANY_ATTEMPTS. Shared by e-mail verification and password reset."""
    latest = _latest_code(db, email)
    if latest is None or latest.verified_at is not None:
        raise AuthError(*INVALID_CODE)
    if latest.attempts_count >= MAX_WRONG_ATTEMPTS:
        raise AuthError(*TOO_MANY_ATTEMPTS)
    if now >= _aware(latest.expires_at):
        raise AuthError(*CODE_EXPIRED)

    # Count the attempt before comparing, in one statement, so parallel
    # requests cannot try more than 5 codes.
    counted = db.execute(
        update(EmailVerification)
        .where(
            EmailVerification.id == latest.id,
            EmailVerification.attempts_count < MAX_WRONG_ATTEMPTS,
        )
        .values(attempts_count=EmailVerification.attempts_count + 1)
    ).rowcount
    db.commit()
    if counted == 0:
        raise AuthError(*TOO_MANY_ATTEMPTS)
    if not hmac.compare_digest(latest.otp_hash, _hash_code(email, code)):
        raise AuthError(*INVALID_CODE)
    return latest
