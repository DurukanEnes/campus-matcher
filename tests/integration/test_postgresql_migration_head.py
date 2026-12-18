"""WBS-10.2b: the whole Alembic chain on a disposable PostgreSQL database, through the
current head (the older test, test_postgresql_migration.py, stops before the merge
revision and the head).

Needs MIGRATION_TEST_DATABASE_URL: a LOCAL database named cm_mig_* that carries the
disposable marker (created by tests/pg_run.ps1 or tests/pg_run.sh). The URL is checked
by tests/pg_support.py (see there) and the database is emptied before every test.
This database is separate from the one used by TEST_DATABASE_URL.

Only the single-head test runs without a database.
"""

import os
import subprocess
import sys

import pg_support
import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.database.base import Base

PREFIX = pg_support.MIGRATION_PREFIX
HEAD_PARENT = "e1302a7d9c41"  # request chats: its downgrade is refused on purpose
BEFORE_REQUEST_CHATS = "e8b4a7c93d51"


def _script() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(pg_support.ROOT / "alembic.ini")))


def _linear_revisions() -> list[str]:
    return [revision.revision for revision in reversed(list(_script().walk_revisions()))]


@pytest.fixture
def url():
    value = pg_support.guarded_url("MIGRATION_TEST_DATABASE_URL", PREFIX)
    if not value:
        pytest.skip("Set MIGRATION_TEST_DATABASE_URL to a disposable cm_mig_* database (tests/pg_run.ps1)")
    pg_support.reset_schema(value, PREFIX)
    return value


def _alembic(url, *args, expect=0):
    result = pg_support.alembic(url, PREFIX, *args)
    assert result.returncode == expect, f"alembic {' '.join(args)} -> {result.returncode}\n{result.stderr[-1500:]}"
    return result


def _current(url) -> set[str]:
    """The revisions recorded in alembic_version (two while two branches are not merged yet)."""
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return set(connection.execute(text("SELECT version_num FROM alembic_version")).scalars())
    finally:
        engine.dispose()


def _tables(url) -> set[str]:
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_the_history_has_exactly_one_head_and_no_gap():
    script = _script()
    heads = script.get_heads()
    assert len(heads) == 1, heads
    assert script.get_current_head() == heads[0]
    revisions = _linear_revisions()
    assert revisions[-1] == heads[0]
    assert len(revisions) == len(set(revisions))


def test_upgrade_to_head_on_an_empty_database_builds_the_schema_of_the_models(url):
    _alembic(url, "upgrade", "head")
    assert _current(url) == {_script().get_current_head()}
    assert _tables(url) == set(Base.metadata.tables) | {"alembic_version"}


def test_the_migrations_and_the_models_do_not_drift_apart(url):
    _alembic(url, "upgrade", "head")
    result = _alembic(url, "check")
    assert "No new upgrade operations detected" in result.stdout + result.stderr


def test_every_revision_can_be_applied_one_at_a_time(url):
    """The history has two parallel branches (d3a9f61b2e47 and d52b8e14f6a3) that are merged
    by 75287000ae49, so both are current until the merge."""
    for revision in _linear_revisions():
        _alembic(url, "upgrade", revision)
        assert revision in _current(url)
    assert _current(url) == {_script().get_current_head()}


def test_the_head_downgrades_to_the_request_chat_revision_and_back(url):
    _alembic(url, "upgrade", "head")
    assert "login_failures" in _tables(url)
    _alembic(url, "downgrade", HEAD_PARENT)
    assert _current(url) == {HEAD_PARENT}
    assert "login_failures" not in _tables(url)
    _alembic(url, "upgrade", "head")
    assert "login_failures" in _tables(url)


def test_the_request_chat_migration_refuses_to_be_undone_and_changes_nothing(url):
    """By design (Design Specification 4.5): the downgrade would lose request chats."""
    _alembic(url, "upgrade", HEAD_PARENT)
    result = pg_support.alembic(url, PREFIX, "downgrade", BEFORE_REQUEST_CHATS)
    assert result.returncode != 0
    assert "restore a backup" in result.stderr
    assert _current(url) == {HEAD_PARENT}


def test_the_older_migrations_can_be_undone_completely(url):
    _alembic(url, "upgrade", BEFORE_REQUEST_CHATS)
    _alembic(url, "downgrade", "base")
    assert _tables(url) == {"alembic_version"}
    _alembic(url, "upgrade", "head")
    assert _current(url) == {_script().get_current_head()}


def test_the_head_schema_has_the_login_failure_table_with_its_server_default_and_index(url):
    _alembic(url, "upgrade", "head")
    engine = create_engine(url)
    try:
        assert {i["name"] for i in inspect(engine).get_indexes("login_failures")} == {
            "ix_login_failures_email_created_at"
        }
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO login_failures (email) VALUES ('a@itu.edu.tr')"))
            created = connection.execute(text("SELECT created_at FROM login_failures")).scalar_one()
            assert created.tzinfo is not None  # timestamptz set by the server
    finally:
        engine.dispose()


def _row_counts(url) -> tuple[int, int]:
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return tuple(connection.execute(text(f"SELECT count(*) FROM {t}")).scalar_one() for t in ("categories", "venues"))
    finally:
        engine.dispose()


def test_the_venue_catalog_seed_is_idempotent(url):
    _alembic(url, "upgrade", "head")
    counts = []
    for _ in range(2):
        pg_support.check_url(url, PREFIX)
        subprocess.run(
            [sys.executable, "-m", "app.database.seed.catalog"],
            check=True,
            cwd=pg_support.ROOT,
            env={**os.environ, "DATABASE_URL": url},
            capture_output=True,
            text=True,
            timeout=120,
        )
        counts.append(_row_counts(url))
    assert counts[0] == counts[1]
    assert all(n > 0 for n in counts[0])


def test_the_whole_chain_renders_as_sql_without_a_connection_to_apply_it(url):
    result = _alembic(url, "upgrade", "base:head", "--sql")
    assert "CREATE TABLE login_failures" in result.stdout
