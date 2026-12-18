"""Server command that gives the administrator role to a verified account (WBS-8.3, FR-31).

Nobody can register as an administrator, so the first one is created at deployment:

    python -m app.admin promote <email>

It is run with the environment's DATABASE_URL. Unknown, unverified, and suspended
accounts are refused. The role is read from the database on every request, so the
account can open the administrator functions at once.

Exit codes: 0 the account is an administrator (now or already), 1 refused, 2 bad usage.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import service as auth_service
from app.database.models import User

ADMIN = "ADMIN"


class PromotionRefused(Exception):
    """The account cannot be given the administrator role."""


def promote(db: Session, email: str, now: datetime | None = None) -> str:
    """Gives the administrator role to the verified account with this e-mail address.
    Returns the message to print; raises PromotionRefused without changing anything."""
    address = auth_service.normalize_email(email)
    user = db.scalar(select(User).where(User.email == address))
    if user is None:
        raise PromotionRefused(f"No account with the e-mail address {address}.")
    if user.role == ADMIN:
        return f"{address} is already an administrator."
    # A 1-day or 7-day suspension whose time is over no longer counts (FR-23).
    auth_service.lift_expired_suspension(user, now)
    if user.status == auth_service.PENDING:
        db.rollback()
        raise PromotionRefused(f"{address} has not verified its e-mail address.")
    if user.status != auth_service.ACTIVE:
        db.rollback()
        raise PromotionRefused(f"{address} is suspended.")
    user.role = ADMIN
    db.commit()
    return f"{address} is now an administrator."


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.admin", description="CampusMatcher administration.")
    commands = parser.add_subparsers(dest="command", required=True)
    promote_cmd = commands.add_parser("promote", help="give the administrator role to a verified account")
    promote_cmd.add_argument("email", help="e-mail address of the account")
    return parser


def main(argv: Sequence[str] | None = None, session_factory: Callable[[], Session] | None = None) -> int:
    args = _parser().parse_args(argv)
    if session_factory is None:
        # Imported here: the session module needs DATABASE_URL, and --help should work without it.
        from app.database.session import SessionLocal

        session_factory = SessionLocal
    db = session_factory()
    try:
        print(promote(db, args.email))
        return 0
    except PromotionRefused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
