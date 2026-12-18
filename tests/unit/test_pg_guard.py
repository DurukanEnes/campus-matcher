"""Safety guards of the opt-in PostgreSQL tests (WBS-10.2b). No database is needed:
the URL checks are pure, and the marker and reset checks run on a fake connection.
The point of every case: a destructive test run must never reach a staging, production,
or development database."""

import pg_support
import pytest
from pg_support import (
    INTEGRATION_PREFIX,
    MARKER,
    MIGRATION_PREFIX,
    UnsafeTestDatabase,
    check_marker,
    check_url,
    driver_url,
    reset_schema,
)

GOOD = "postgresql://cm_it:cm_it@localhost:55432/cm_it_run"
NO_DEV = ""  # no DATABASE_URL configured


def test_a_local_marked_style_url_is_accepted():
    parsed = check_url(GOOD, INTEGRATION_PREFIX, NO_DEV)
    assert (parsed.host, parsed.port, parsed.database) == ("localhost", 55432, "cm_it_run")
    assert check_url("postgresql+psycopg://u:p@127.0.0.1:55432/cm_mig_run", MIGRATION_PREFIX, NO_DEV)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@ep-cool-123.eu-central-1.aws.neon.tech/cm_it_run",  # Neon (staging)
        "postgresql://u:p@dpg-abc.frankfurt-postgres.render.com:55432/cm_it_run",  # Render
        "postgresql://u:p@db:55432/cm_it_run",  # a compose service name
        "postgresql://u:p@10.0.0.5:55432/cm_it_run",  # another machine
        "postgresql://u:p@/cm_it_run",  # no host: libpq would fall back to PGHOST or a socket
    ],
)
def test_hosts_that_are_not_this_machine_are_refused(url):
    with pytest.raises(UnsafeTestDatabase):
        check_url(url, INTEGRATION_PREFIX, NO_DEV)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@localhost/cm_it_run",  # default port 5432
        "postgresql://u:p@localhost:5432/cm_it_run",  # the docker-compose development database
    ],
)
def test_the_development_port_is_refused(url):
    with pytest.raises(UnsafeTestDatabase, match="5432"):
        check_url(url, INTEGRATION_PREFIX, NO_DEV)


@pytest.mark.parametrize("name", ["campusmatcher", "postgres", "cm_it", "cm_mig_run", "staging_cm_it_x"])
def test_database_names_without_the_purpose_prefix_are_refused(name):
    with pytest.raises(UnsafeTestDatabase, match="must start with"):
        check_url(f"postgresql://u:p@localhost:55432/{name}", INTEGRATION_PREFIX, NO_DEV)


def test_a_migration_database_is_not_accepted_for_the_integration_tests_and_back():
    with pytest.raises(UnsafeTestDatabase):
        check_url("postgresql://u:p@localhost:55432/cm_mig_run", INTEGRATION_PREFIX, NO_DEV)
    with pytest.raises(UnsafeTestDatabase):
        check_url(GOOD, MIGRATION_PREFIX, NO_DEV)


@pytest.mark.parametrize(
    "query",
    [
        "host=ep-cool-123.neon.tech",
        "hostaddr=203.0.113.9",
        "port=5432",
        "dbname=campusmatcher",
        "service=staging",
        "options=-c%20search_path%3Dpublic",
        "sslmode=require",  # any query string is refused, not only known destination keys
    ],
)
def test_query_parameters_that_could_change_the_destination_are_refused(query):
    with pytest.raises(UnsafeTestDatabase, match="query string"):
        check_url(f"{GOOD}?{query}", INTEGRATION_PREFIX, NO_DEV)


def test_several_hosts_in_one_url_are_refused():
    with pytest.raises(UnsafeTestDatabase):
        check_url("postgresql://u:p@localhost:55432,db.neon.tech:5432/cm_it_run", INTEGRATION_PREFIX, NO_DEV)


def test_non_postgresql_and_unparseable_urls_are_refused():
    for url in ("sqlite:///cm_it_run.db", "mysql://u:p@localhost:55432/cm_it_run", "not a url", ""):
        with pytest.raises(UnsafeTestDatabase):
            check_url(url, INTEGRATION_PREFIX, NO_DEV)


def test_the_database_named_by_database_url_is_refused():
    same = "postgresql://campusmatcher:x@localhost:55432/cm_it_run"
    with pytest.raises(UnsafeTestDatabase, match="DATABASE_URL"):
        check_url(GOOD, INTEGRATION_PREFIX, same)
    # also when only the driver or the credentials differ
    with pytest.raises(UnsafeTestDatabase, match="DATABASE_URL"):
        check_url(GOOD, INTEGRATION_PREFIX, "postgresql+psycopg://other:y@localhost:55432/cm_it_run")
    # a different database of the same server is not "the same"
    assert check_url(GOOD, INTEGRATION_PREFIX, "postgresql://u:p@localhost:55432/cm_it_other")


def test_driver_is_rewritten_like_the_application_does():
    assert driver_url(GOOD).startswith("postgresql+psycopg://")
    assert driver_url("postgresql+psycopg://x") == "postgresql+psycopg://x"


# --- the server-side marker, on a fake connection -------------------------------------


class _Row:
    def __init__(self, row):
        self.row = row

    def one(self):
        return self.row


class FakeConnection:
    """Records every statement in order and answers the marker query."""

    def __init__(self, name="cm_it_run", comment=MARKER):
        self.row = (name, comment)
        self.statements: list[str] = []

    def execute(self, statement, *_args, **_kwargs):
        sql = str(statement)
        self.statements.append(sql)
        return _Row(self.row)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def test_the_marker_is_required():
    check_marker(FakeConnection(), "cm_it_run")
    with pytest.raises(UnsafeTestDatabase, match="not marked"):
        check_marker(FakeConnection(comment=None), "cm_it_run")
    with pytest.raises(UnsafeTestDatabase, match="not marked"):
        check_marker(FakeConnection(comment="my development database"), "cm_it_run")


def test_the_connected_database_must_be_the_expected_one():
    with pytest.raises(UnsafeTestDatabase, match="expected"):
        check_marker(FakeConnection(name="campusmatcher"), "cm_it_run")


def test_the_marker_is_checked_on_the_same_connection_right_before_drop_schema(monkeypatch):
    connection = FakeConnection()

    class FakeEngine:
        def begin(self):
            return connection

        def dispose(self):
            pass

    monkeypatch.setattr("pg_support.create_engine", lambda *_a, **_k: FakeEngine())
    reset_schema(GOOD, INTEGRATION_PREFIX)
    kinds = ["marker" if "current_database" in sql else sql.split()[0] for sql in connection.statements]
    assert kinds[0] == "marker"
    assert kinds.index("marker") < next(i for i, sql in enumerate(connection.statements) if "DROP SCHEMA" in sql)


def test_nothing_is_dropped_when_the_marker_is_missing(monkeypatch):
    connection = FakeConnection(comment=None)

    class FakeEngine:
        def begin(self):
            return connection

        def dispose(self):
            pass

    monkeypatch.setattr("pg_support.create_engine", lambda *_a, **_k: FakeEngine())
    with pytest.raises(UnsafeTestDatabase):
        reset_schema(GOOD, INTEGRATION_PREFIX)
    assert not any("DROP" in sql for sql in connection.statements)


def test_reset_refuses_an_unsafe_url_before_connecting(monkeypatch):
    def no_connection(*_a, **_k):
        raise AssertionError("must not connect")

    monkeypatch.setattr("pg_support.create_engine", no_connection)
    with pytest.raises(UnsafeTestDatabase):
        reset_schema("postgresql://u:p@localhost:5432/campusmatcher", INTEGRATION_PREFIX)


# --- more guards, all with mocks: no connection is ever opened ----------------------------


@pytest.mark.parametrize("suffix", ["?", "#frag", "?a=b#c"])
def test_an_empty_query_or_a_fragment_is_refused_too(suffix):
    with pytest.raises(UnsafeTestDatabase, match="query string or fragment"):
        check_url(GOOD + suffix, INTEGRATION_PREFIX, NO_DEV)


@pytest.mark.parametrize(
    "database_url",
    [
        "postgresql://x:y@localhost:55432/cm_it_run",
        "postgresql://x:y@127.0.0.1:55432/cm_it_run",  # another spelling of the same machine
        "postgresql+psycopg://x:y@[::1]:55432/cm_it_run",
    ],
)
def test_the_three_loopback_spellings_count_as_the_same_database_url(database_url):
    with pytest.raises(UnsafeTestDatabase, match="DATABASE_URL"):
        check_url("postgresql://u:p@127.0.0.1:55432/cm_it_run", INTEGRATION_PREFIX, database_url)


class FakeEngine:
    """Stands in for a SQLAlchemy engine: records what was asked and never connects."""

    def __init__(self, connection, database="cm_it_run"):
        self.connection = connection
        self.disposed = False
        self.url = type("U", (), {"database": database})()

    def connect(self):
        return self.connection

    def begin(self):
        return self.connection

    def dispose(self):
        self.disposed = True


@pytest.fixture
def fake_engines(monkeypatch):
    """Replaces create_engine; a test says which connection the next engine hands out."""
    created = []
    box = {"connection": FakeConnection(), "error": None}

    def create_engine(url, **kwargs):
        if box["error"]:
            raise box["error"]
        engine = FakeEngine(box["connection"])
        created.append((url, kwargs, engine))
        return engine

    monkeypatch.setattr(pg_support, "create_engine", create_engine)
    monkeypatch.setattr(pg_support, "_state", {})
    return type("Fakes", (), {"created": created, "box": box})


def test_guarded_url_returns_none_when_the_variable_is_not_set(monkeypatch, fake_engines):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    assert pg_support.guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX) is None
    assert fake_engines.created == []


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@ep-example.neon.tech/cm_it_run",
        "postgresql://u:p@localhost:5432/campusmatcher",
        "postgresql://u:p@localhost:55432/cm_it_run?host=elsewhere",
        "postgresql://u:p@localhost:55432/not_a_test_database",
    ],
)
def test_an_unsafe_url_stops_the_session_before_any_engine_is_created(monkeypatch, fake_engines, url):
    monkeypatch.setenv("TEST_DATABASE_URL", url)
    with pytest.raises(pytest.exit.Exception) as stopped:
        pg_support.guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX)
    assert stopped.value.returncode == 4
    assert "UNSAFE TEST DATABASE" in str(stopped.value)
    assert fake_engines.created == []  # nothing was opened
    assert "u:p" not in str(stopped.value)  # no credentials in the message


def test_a_database_without_the_marker_stops_the_session_and_closes_the_engine(monkeypatch, fake_engines):
    monkeypatch.setenv("TEST_DATABASE_URL", GOOD)
    fake_engines.box["connection"] = FakeConnection(comment=None)
    with pytest.raises(pytest.exit.Exception, match="not marked as disposable"):
        pg_support.guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX)
    assert fake_engines.created[0][2].disposed


def test_an_unreachable_database_stops_the_session_without_leaking_the_url(monkeypatch, fake_engines):
    monkeypatch.setenv("TEST_DATABASE_URL", GOOD)
    fake_engines.box["error"] = ConnectionRefusedError("postgresql://cm_it:cm_it@localhost:55432/cm_it_run")
    with pytest.raises(pytest.exit.Exception) as stopped:
        pg_support.guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX)
    assert stopped.value.returncode == 4
    assert "ConnectionRefusedError" in str(stopped.value)
    assert "cm_it:cm_it" not in str(stopped.value)


def test_a_marked_database_is_accepted_and_every_connection_has_timeouts(monkeypatch, fake_engines):
    monkeypatch.setenv("TEST_DATABASE_URL", GOOD)
    url = pg_support.guarded_url("TEST_DATABASE_URL", INTEGRATION_PREFIX)
    assert url.startswith("postgresql+psycopg://")
    connect_args = fake_engines.created[0][1]["connect_args"]
    assert f"lock_timeout={pg_support.LOCK_TIMEOUT_MS}" in connect_args["options"]
    assert f"statement_timeout={pg_support.STATEMENT_TIMEOUT_MS}" in connect_args["options"]
    assert connect_args["connect_timeout"] == pg_support.CONNECT_TIMEOUT_S


def test_alembic_refuses_an_unsafe_url_before_starting_a_process(monkeypatch):
    def no_process(*_a, **_k):
        raise AssertionError("alembic must not start")

    monkeypatch.setattr(pg_support.subprocess, "run", no_process)
    with pytest.raises(UnsafeTestDatabase):
        pg_support.alembic("postgresql://u:p@ep-example.neon.tech/cm_it_run", INTEGRATION_PREFIX, "upgrade", "head")
    with pytest.raises(UnsafeTestDatabase):
        pg_support.alembic("postgresql://u:p@localhost:5432/cm_it_run", INTEGRATION_PREFIX, "upgrade", "head")


def test_alembic_gets_the_url_only_in_its_own_process_and_a_timeout(monkeypatch):
    seen = {}

    def run(command, **kwargs):
        seen.update(command=command, **kwargs)
        return "done"

    monkeypatch.setattr(pg_support.subprocess, "run", run)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert pg_support.alembic(GOOD, INTEGRATION_PREFIX, "upgrade", "head") == "done"
    assert seen["env"]["DATABASE_URL"] == GOOD
    assert seen["timeout"] > 0 and seen["check"] is False
    assert "DATABASE_URL" not in pg_support.os.environ  # the parent process is not changed


def test_truncate_checks_the_marker_then_sets_the_lock_timeout_then_truncates(monkeypatch, fake_engines):
    connection = FakeConnection()
    monkeypatch.setitem(pg_support._state, "engine", FakeEngine(connection))
    monkeypatch.setattr(pg_support, "inspect", lambda _engine: type("I", (), {"get_table_names": lambda self: ["users", "alembic_version"]})())
    pg_support.truncate_all(lock_timeout_ms=250)
    kinds = ["marker" if "current_database" in sql else sql.split()[0] + " " + sql.split()[1] for sql in connection.statements]
    assert kinds == ["marker", "SET LOCAL", "TRUNCATE TABLE"]
    assert "lock_timeout = 250" in connection.statements[1]
    assert "alembic_version" not in connection.statements[2]  # the version table is never emptied


def test_truncate_does_nothing_when_the_marker_is_gone(monkeypatch, fake_engines):
    connection = FakeConnection(comment="something else")
    monkeypatch.setitem(pg_support._state, "engine", FakeEngine(connection))
    monkeypatch.setattr(pg_support, "inspect", lambda _engine: type("I", (), {"get_table_names": lambda self: ["users"]})())
    with pytest.raises(UnsafeTestDatabase):
        pg_support.truncate_all()
    assert not any("TRUNCATE" in sql for sql in connection.statements)


def test_reset_sets_the_lock_timeout_between_the_marker_check_and_the_drop(monkeypatch, fake_engines):
    pg_support.reset_schema(GOOD, INTEGRATION_PREFIX, lock_timeout_ms=100)
    statements = fake_engines.box["connection"].statements
    assert [("marker" if "current_database" in q else q.split()[0]) for q in statements] == ["marker", "SET", "DROP", "CREATE"]
    assert "lock_timeout = 100" in statements[1]


def test_the_session_engine_is_built_only_after_the_guard_and_the_reset(monkeypatch, fake_engines):
    order = []
    monkeypatch.setenv("TEST_DATABASE_URL", GOOD)
    monkeypatch.setattr(pg_support, "guarded_url", lambda *_a: order.append("guard") or "postgresql+psycopg://u:p@127.0.0.1:55432/cm_it_run")
    monkeypatch.setattr(pg_support, "reset_schema", lambda *_a, **_k: order.append("reset"))
    monkeypatch.setattr(
        pg_support,
        "alembic",
        lambda *_a: order.append("alembic") or type("R", (), {"returncode": 0, "stderr": ""})(),
    )
    pg_support._engine()
    assert order == ["guard", "reset", "alembic"]


def test_a_failed_migration_stops_the_session(monkeypatch, fake_engines):
    monkeypatch.setattr(pg_support, "guarded_url", lambda *_a: GOOD)
    monkeypatch.setattr(pg_support, "reset_schema", lambda *_a, **_k: None)
    monkeypatch.setattr(pg_support, "alembic", lambda *_a: type("R", (), {"returncode": 1, "stderr": "boom"})())
    with pytest.raises(pytest.exit.Exception, match="alembic upgrade head failed"):
        pg_support._engine()
    assert "engine" not in pg_support._state


def test_the_fixture_switch_is_off_without_the_variable(monkeypatch):
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    assert pg_support.enabled() is False
    monkeypatch.setenv("TEST_DATABASE_URL", "x")
    assert pg_support.enabled() is True
