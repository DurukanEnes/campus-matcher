"""WBS-8.3, FR-31: the server command that creates the first administrator."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import admin
from app.database.models import User

ADMIN_ENDPOINT = "/admin/reports"


def _role(db, email):
    db.expire_all()
    return db.scalar(select(User.role).where(User.email == email))


def _run(db, *argv):
    """Runs the command as from the shell, on its own session of the test database."""
    return admin.main(list(argv), session_factory=sessionmaker(bind=db.get_bind()))


def test_promoted_member_can_open_the_administrator_functions(client, db, make_user, auth_headers):
    user = make_user(email="first.admin@itu.edu.tr")
    headers = auth_headers(user)
    assert client.get(ADMIN_ENDPOINT, headers=headers).status_code == 403

    assert _run(db, "promote", "first.admin@itu.edu.tr") == 0

    assert _role(db, "first.admin@itu.edu.tr") == "ADMIN"
    # The role is read from the database, so the open session gets access at once.
    assert client.get(ADMIN_ENDPOINT, headers=headers).status_code == 200


def test_command_prints_the_result(db, make_user, capsys):
    make_user(email="first.admin@itu.edu.tr")
    assert _run(db, "promote", "first.admin@itu.edu.tr") == 0
    assert capsys.readouterr().out.strip() == "first.admin@itu.edu.tr is now an administrator."


def test_email_is_matched_like_at_login(db, make_user):
    make_user(email="first.admin@itu.edu.tr")
    assert _run(db, "promote", "  First.Admin@ITU.edu.tr ") == 0
    assert _role(db, "first.admin@itu.edu.tr") == "ADMIN"


def test_an_administrator_stays_one(db, make_user, capsys):
    make_user(email="admin@itu.edu.tr", role="ADMIN")
    assert _run(db, "promote", "admin@itu.edu.tr") == 0
    assert "already an administrator" in capsys.readouterr().out
    assert _role(db, "admin@itu.edu.tr") == "ADMIN"


def test_unknown_account_is_refused(db, capsys):
    assert _run(db, "promote", "nobody@itu.edu.tr") == 1
    assert "No account" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("status", "suspended_until", "reason"),
    [
        ("PENDING", None, "not verified"),
        ("SUSPENDED", None, "suspended"),  # permanent
        ("SUSPENDED", datetime.now(UTC) + timedelta(days=1), "suspended"),
    ],
)
def test_unverified_or_suspended_account_is_refused(db, make_user, capsys, status, suspended_until, reason):
    user = make_user(email="member@itu.edu.tr", status=status)
    user.suspended_until = suspended_until
    db.commit()

    assert _run(db, "promote", "member@itu.edu.tr") == 1

    assert reason in capsys.readouterr().err
    assert _role(db, "member@itu.edu.tr") == "USER"


def test_member_whose_suspension_ended_can_be_promoted(db, make_user):
    user = make_user(email="member@itu.edu.tr", status="SUSPENDED")
    user.suspended_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()

    message = admin.promote(db, "member@itu.edu.tr")

    assert message == "member@itu.edu.tr is now an administrator."
    db.expire_all()
    promoted = db.scalar(select(User).where(User.email == "member@itu.edu.tr"))
    assert (promoted.role, promoted.status, promoted.suspended_until) == ("ADMIN", "ACTIVE", None)


def test_promote_raises_without_changing_anything(db, make_user):
    make_user(email="member@itu.edu.tr", status="PENDING")
    with pytest.raises(admin.PromotionRefused):
        admin.promote(db, "member@itu.edu.tr")
    assert _role(db, "member@itu.edu.tr") == "USER"


@pytest.mark.parametrize("argv", [[], ["promote"], ["demote", "member@itu.edu.tr"]])
def test_bad_usage_exits_with_2(argv):
    with pytest.raises(SystemExit) as exited:
        admin.main(argv, session_factory=lambda: pytest.fail("no database for bad usage"))
    assert exited.value.code == 2
