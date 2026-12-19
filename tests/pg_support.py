"""Opt-in PostgreSQL for the integration and end-to-end tests (WBS-10.2b).

By default every test uses SQLite, exactly as before. Setting TEST_DATABASE_URL makes the
shared `db` fixtures use PostgreSQL instead, so row locks (FOR UPDATE), JSONB, CHECK and
unique constraints are exercised for real. Setting MIGRATION_TEST_DATABASE_URL does the
same for the migration tests.

These tests DELETE ALL DATA (TRUNCATE, DROP SCHEMA public) in the database they are given,
so nothing may reach a staging, production, or development database. Every URL passes
`check_url` (pure, unit-tested) and `check_marker` (asks the server) before anything is
changed. A database is accepted only if ALL of these hold:

* the host is exactly one name from this machine (localhost, 127.0.0.1, ::1), and the URL has
  no `?` and no `#` at all: libpq lets `?host=`, `?hostaddr=`, `?port=`, `?dbname=`, `?service=`
  and `?options=` override the destination written before it, so none is allowed;
* the port is not 5432 (the docker-compose development database) and the database name
  starts with the prefix of its purpose: `cm_it_` (integration/e2e), `cm_mig_` (migrations);
* it is not the database named by DATABASE_URL (the three loopback spellings count as one host);
* the database carries the comment MARKER, which only `tests/pg_run.ps1` / `tests/pg_run.sh`
  set on the databases they create in a throwaway container.

The marker is checked again on the SAME connection, in the SAME transaction, right before
each destructive statement (DROP SCHEMA, TRUNCATE).
Any violation stops the whole test session (`pytest.exit`) before a single write. Every
connection has a lock timeout and a statement timeout, so a lock that is never released fails
the test within seconds instead of hanging the run.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
MARKER = "campusmatcher-disposable-test-database"
INTEGRATION_PREFIX = "cm_it_"
MIGRATION_PREFIX = "cm_mig_"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
DEVELOPMENT_PORT = 5432
# A lock that is never released must fail the test, not hang the whole run: every connection of
# the test engine, the guard, and the reset gets these limits (milliseconds).
LOCK_TIMEOUT_MS = 15_000
STATEMENT_TIMEOUT_MS = 180_000
CONNECT_TIMEOUT_S = 10


class UnsafeTestDatabase(RuntimeError):
    """The database is not a marked, local, disposable test database."""


def _parsed(url: str) -> URL:
    try:
        parsed = make_url(url)
    except Exception as exc:
        raise UnsafeTestDatabase("The test database URL cannot be parsed.") from exc
    return parsed


def driver_url(url: str) -> str:
    """The URL with the psycopg 3 driver, like the application and alembic/env.py."""
    return url.replace("postgresql://", "postgresql+psycopg://", 1) if url.startswith("postgresql://") else url


def _canonical_host(host: str | None) -> str | None:
    return "loopback" if host in LOCAL_HOSTS else host


def check_url(url: str, prefix: str, development_url: str | None = None) -> URL:
    """Refuses every URL that could point at a database that is not disposable.
    Needs no connection. `development_url` defaults to the DATABASE_URL variable."""
    parsed = _parsed(url)
    if not parsed.drivername.startswith("postgresql"):
        raise UnsafeTestDatabase(f"Only PostgreSQL URLs are accepted, not {parsed.drivername!r}.")
    if "?" in url or "#" in url or parsed.query:
        raise UnsafeTestDatabase("A query string or fragment is not allowed: it can override the destination.")
    if "," in url.split("://", 1)[-1].split("/", 1)[0]:
        raise UnsafeTestDatabase("Several hosts in one URL are not allowed.")
    if parsed.host not in LOCAL_HOSTS:
        raise UnsafeTestDatabase(f"Host {parsed.host!r} is not this machine; refusing to run.")
    if (parsed.port or DEVELOPMENT_PORT) == DEVELOPMENT_PORT:
        raise UnsafeTestDatabase(f"Port {DEVELOPMENT_PORT} is the development database; use the throwaway container port.")
    if not (parsed.database or "").startswith(prefix):
        raise UnsafeTestDatabase(f"Database name {parsed.database!r} must start with {prefix!r}.")
    configured = development_url if development_url is not None else os.getenv("DATABASE_URL")
    if configured:
        other = _parsed(configured)
        if (_canonical_host(other.host), other.port or DEVELOPMENT_PORT, other.database) == (
            _canonical_host(parsed.host),
            parsed.port or DEVELOPMENT_PORT,
            parsed.database,
        ):
            raise UnsafeTestDatabase("The test database is the one DATABASE_URL points at; refusing to run.")
    return parsed


def check_marker(connection, expected_database: str) -> None:
    """Asks the server: right database, and the disposable-database comment is set."""
    name, comment = connection.execute(
        text(
            "SELECT current_database(), "
            "(SELECT description FROM pg_shdescription d JOIN pg_database b ON d.objoid = b.oid "
            "AND d.classoid = 'pg_database'::regclass WHERE b.datname = current_database())"
        )
    ).one()
    if name != expected_database:
        raise UnsafeTestDatabase(f"Connected to {name!r}, expected {expected_database!r}.")
    if comment != MARKER:
        raise UnsafeTestDatabase(
            f"Database {name!r} is not marked as disposable (COMMENT ON DATABASE). "
            "Create it with tests/pg_run.ps1 or tests/pg_run.sh."
        )


def _connect_args() -> dict:
    return {
        "connect_timeout": CONNECT_TIMEOUT_S,
        "options": f"-c lock_timeout={LOCK_TIMEOUT_MS} -c statement_timeout={STATEMENT_TIMEOUT_MS}",
    }


def guarded_url(variable: str, prefix: str) -> str | None:
    """The validated URL in the environment variable, None when it is not set. Stops the
    whole session when the database is unsafe."""
    url = os.getenv(variable)
    if not url:
        return None
    try:
        parsed = check_url(url, prefix)
        engine = create_engine(driver_url(url), connect_args=_connect_args())
        try:
            with engine.connect() as connection:
                check_marker(connection, parsed.database)
        finally:
            engine.dispose()
    except UnsafeTestDatabase as exc:
        pytest.exit(f"UNSAFE TEST DATABASE ({variable}): {exc}", returncode=4)
    except Exception as exc:  # noqa: BLE001 - no connection: report, never continue
        pytest.exit(f"Cannot reach the test database ({variable}): {type(exc).__name__}", returncode=4)
    return driver_url(url)


def enabled() -> bool:
    return bool(os.getenv("TEST_DATABASE_URL"))


def alembic(url: str, prefix: str, *args: str) -> subprocess.CompletedProcess:
    """Runs alembic in its own process with DATABASE_URL set to `url` only for that process."""
    check_url(url, prefix)
    environment = {**os.environ, "DATABASE_URL": url}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        check=False,
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=300,
    )


def reset_schema(url: str, prefix: str, lock_timeout_ms: int | None = None) -> None:
    """Empties the database completely. The URL is validated again here, and the marker is
    checked on the same connection and transaction that then drops the schema."""
    parsed = check_url(url, prefix)
    engine = create_engine(url, connect_args=_connect_args())
    try:
        with engine.begin() as connection:
            check_marker(connection, parsed.database)
            connection.execute(text(f"SET LOCAL lock_timeout = {int(lock_timeout_ms or LOCK_TIMEOUT_MS)}"))
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()


_state: dict = {}


def _engine():
    """One engine per test session: validated once, schema built once by `alembic upgrade head`."""
    if "engine" not in _state:
        url = guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX)
        reset_schema(url, INTEGRATION_PREFIX)
        result = alembic(url, INTEGRATION_PREFIX, "upgrade", "head")
        if result.returncode != 0:
            pytest.exit(f"alembic upgrade head failed on the test database:\n{result.stderr[-2000:]}", returncode=4)
        _state["engine"] = create_engine(url, pool_pre_ping=True, connect_args=_connect_args())
        _state["sessions"] = sessionmaker(bind=_state["engine"], autoflush=False)
    return _state["engine"]


def truncate_all(lock_timeout_ms: int | None = None) -> None:
    """Empties every table (except alembic_version) and restarts the id counters. Fails after
    the lock timeout when another connection holds a lock, instead of waiting forever."""
    engine = _engine()
    tables = [t for t in inspect(engine).get_table_names() if t != "alembic_version"]
    with engine.begin() as connection:
        check_marker(connection, engine.url.database)  # again, right before the destructive statement
        connection.execute(text(f"SET LOCAL lock_timeout = {int(lock_timeout_ms or LOCK_TIMEOUT_MS)}"))
        if tables:
            joined = ", ".join(f'"{name}"' for name in tables)
            connection.execute(text(f"TRUNCATE TABLE {joined} RESTART IDENTITY CASCADE"))


def open_session() -> Session:
    """A session on the empty, migrated test database (all tables truncated first)."""
    _engine()
    truncate_all()
    return _state["sessions"]()


def database_url() -> str:
    """The validated TEST_DATABASE_URL (psycopg 3 driver)."""
    _engine()
    return _state["engine"].url.render_as_string(hide_password=False)
