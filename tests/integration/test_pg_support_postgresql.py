"""WBS-10.2b: the lock and statement timeouts of the PostgreSQL test setup, on the disposable
local database only (TEST_DATABASE_URL). A lock that is never released must fail a test within
seconds, not hang the run."""

import time

import pg_support
import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

pytestmark = pytest.mark.skipif(
    not pg_support.enabled(), reason="needs the disposable PostgreSQL: set TEST_DATABASE_URL (tests/pg_run.ps1)"
)


def test_every_connection_of_the_test_engine_has_the_timeouts():
    pg_support.open_session().close()
    with pg_support._state["engine"].connect() as connection:
        assert connection.execute(text("SHOW lock_timeout")).scalar_one() == "15s"
        assert connection.execute(text("SHOW statement_timeout")).scalar_one() == "3min"


def test_a_truncate_blocked_by_another_connection_fails_fast_instead_of_hanging():
    pg_support.open_session().close()
    engine = pg_support._state["engine"]
    holder = engine.connect()
    transaction = holder.begin()
    try:
        holder.execute(text("SELECT count(*) FROM users"))  # an open transaction keeps a lock on users
        started = time.monotonic()
        with pytest.raises(OperationalError, match="lock timeout"):
            pg_support.truncate_all(lock_timeout_ms=300)
        assert time.monotonic() - started < 10
    finally:
        transaction.rollback()
        holder.close()
    pg_support.truncate_all()  # works again once the lock is gone
