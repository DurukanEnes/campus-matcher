"""WBS-10.2b: the staging suite is inert unless explicitly approved, and cannot be pointed at
an unlisted host or over plain HTTP. No network and no database is used here."""

import os
import socket
from pathlib import Path

import pytest
from staging import support
from staging.support import StagingApi, StagingNotApproved, load_config

ROOT = Path(__file__).resolve().parents[2]
HOST = "campusmatcher-api-staging.onrender.com"
APPROVED = {"STAGING_BASE_URL": f"https://{HOST}", "STAGING_APPROVED": "yes"}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("the staging support code opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def test_nothing_runs_without_a_base_url():
    with pytest.raises(StagingNotApproved, match="STAGING_BASE_URL"):
        load_config({"STAGING_APPROVED": "yes"})


@pytest.mark.parametrize("value", [None, "", "true", "1", "YES", "no"])
def test_nothing_runs_without_the_explicit_approval(value):
    env = {"STAGING_BASE_URL": f"https://{HOST}"}
    if value is not None:
        env["STAGING_APPROVED"] = value
    with pytest.raises(StagingNotApproved, match="approval"):
        load_config(env)


def test_the_listed_host_is_accepted_and_paced():
    config = load_config(APPROVED)
    assert config.base_url == f"https://{HOST}"
    assert config.websocket_base == f"wss://{HOST}"
    assert config.min_interval >= 0.6  # stays below the 100 requests a minute limit


@pytest.mark.parametrize(
    "url",
    [
        "https://campusmatcher-api.onrender.com",  # e.g. a production-looking service
        "https://example.com",
        f"https://{HOST}.evil.example",
        f"https://user:pw@{HOST}",
        f"https://{HOST}/path",
        f"https://{HOST}?host=elsewhere",
        f"http://{HOST}",  # plain HTTP is only for loopback
        "http://127.0.0.1:8001",  # loopback is not listed by default either
    ],
)
def test_other_targets_are_refused(url):
    with pytest.raises(StagingNotApproved):
        load_config({**APPROVED, "STAGING_BASE_URL": url})


def test_a_loopback_rehearsal_needs_the_host_to_be_listed_and_may_use_http():
    config = load_config(
        {**APPROVED, "STAGING_BASE_URL": "http://127.0.0.1:8001", "STAGING_ALLOWED_HOSTS": "127.0.0.1"}
    )
    assert config.websocket_base == "ws://127.0.0.1:8001"
    with pytest.raises(StagingNotApproved):  # a listed non-loopback host still needs HTTPS
        load_config({**APPROVED, "STAGING_BASE_URL": "http://example.com", "STAGING_ALLOWED_HOSTS": "example.com"})


def test_accounts_come_only_from_complete_pairs_in_the_environment():
    config = load_config(
        {
            **APPROVED,
            "STAGING_OWNER_EMAIL": "a@itu.edu.tr",
            "STAGING_OWNER_PASSWORD": "x",
            "STAGING_REQUESTER_EMAIL": "b@itu.edu.tr",  # no password: ignored
        }
    )
    assert config.accounts == {"OWNER": ("a@itu.edu.tr", "x")}


def test_creating_the_client_makes_no_request(monkeypatch):
    client = StagingApi(load_config(APPROVED))
    assert str(client.base_url).startswith("https://")
    client.close()


def test_requests_are_paced(monkeypatch):
    sleeps = []
    monkeypatch.setattr(support.time, "sleep", sleeps.append)
    monkeypatch.setattr(support.httpx.Client, "request", lambda self, method, url, **kw: "answer")
    client = StagingApi(load_config({**APPROVED, "STAGING_MIN_INTERVAL": "5"}))
    assert [client.get("/a"), client.get("/b")] == ["answer", "answer"]
    assert sleeps and 0 < sleeps[0] <= 5  # the second call waited for the interval
    client.close()


# --- WBS-10.2b corrections: flag, pacing off for races, feed pages, redaction ----------------

import subprocess
import sys
from types import SimpleNamespace

from staging import conftest as staging_conftest
from staging.redaction import MASK, register_secret, scrub, secrets_of
from staging.support import describe, feed_items, in_feed


def _staging_run(*flags, **env):
    """A real pytest run of tests/staging in a subprocess aimed at a closed LOCAL port (never the
    staging server), to see which tests are skipped and whether anything is attempted."""
    environment = {
        "STAGING_BASE_URL": "http://127.0.0.1:9",
        "STAGING_ALLOWED_HOSTS": "127.0.0.1",
        "STAGING_APPROVED": "yes",
        "STAGING_OWNER_EMAIL": "a@itu.edu.tr",
        "STAGING_OWNER_PASSWORD": "x",
        **env,
    }
    return subprocess.run(
        [sys.executable, "-m", "pytest", "tests/staging", "-q", "-rs", "-p", "no:cacheprovider", *flags],
        cwd=ROOT,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_without_the_flag_nothing_runs_even_when_every_variable_is_set():
    done = _staging_run()
    assert done.returncode == 0, done.stdout[-500:]
    assert "failed" not in done.stdout and "error" not in done.stdout.lower().replace("errors=", "")
    assert "--run-staging flag" in done.stdout
    assert "passed" not in done.stdout  # nothing ran


def test_the_flag_alone_is_not_enough_without_the_approval_variable():
    done = _staging_run("--run-staging", STAGING_APPROVED="")
    assert done.returncode == 0, done.stdout[-500:]
    assert "STAGING_APPROVED=yes is required" in done.stdout
    assert "passed" not in done.stdout


def test_the_flag_is_a_known_option_of_the_suite():
    assert "--run-staging" in subprocess.run(
        [sys.executable, "-m", "pytest", "--help", "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    ).stdout


def test_unpaced_requests_do_not_wait_and_pacing_resumes(monkeypatch):
    sleeps = []
    monkeypatch.setattr(support.time, "sleep", sleeps.append)
    monkeypatch.setattr(support.httpx.Client, "request", lambda self, method, url, **kw: "answer")
    client = StagingApi(load_config({**APPROVED, "STAGING_MIN_INTERVAL": "5"}))
    client.get("/first")
    with client.unpaced():
        client.get("/a")
        client.get("/b")
    assert sleeps == []  # the first call had nothing to wait for, the unpaced ones did not wait
    client.get("/after")
    assert sleeps and sleeps[0] > 0  # pacing is back
    client.close()


def test_the_client_ignores_proxy_variables_of_the_shell(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    client = StagingApi(load_config(APPROVED))
    assert client._trust_env is False
    client.close()


class _Response:
    def __init__(self, body, status=200):
        self._body, self.status_code = body, status

    def json(self):
        return self._body


class _PagedMember:
    """A member whose feed has three pages of two items."""

    def __init__(self):
        self.calls = []

    def get(self, path, params=None):
        self.calls.append(dict(params))
        pages = {None: ([1, 2], "c2"), "c2": ([3, 4], "c3"), "c3": ([5, 6], None)}
        items, nxt = pages[params.get("cursor")]
        return _Response({"items": [{"id": i} for i in items], "next_cursor": nxt, "has_more": nxt is not None})


def test_the_feed_is_read_page_by_page_until_the_post_is_found():
    member = _PagedMember()
    assert [i["id"] for i in feed_items(member, category="Library")] == [1, 2, 3, 4, 5, 6]
    assert all(call["category"] == "Library" for call in member.calls)
    assert in_feed(_PagedMember(), 6)  # on the last page
    assert not in_feed(_PagedMember(), 99)


def test_describe_never_includes_the_body():
    body = {"detail": {"code": "OVERLAPPING_POST", "message": "owner@itu.edu.tr token eyJabcdef.abcdef.abcdef"}}
    text = describe(_Response(body, 409))
    assert text == "HTTP 409 OVERLAPPING_POST"
    assert "@" not in text and "eyJ" not in text


def test_scrub_removes_tokens_passwords_codes_and_addresses():
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjMifQ.c2lnbmF0dXJl"
    text = (
        f"assert 'x' == {jwt!r}\nAuthorization: Bearer abcdef1234567890\n"
        '{"password": "hunter2-secret", "code": "123456", "refresh_token": "r-token-1"}\n'
        "send to mert@itu.edu.tr and zeynep@example.org; code=654321; owner pw is s3cretPass"
    )
    cleaned = scrub(text, secrets={"s3cretPass"})
    for leaked in (jwt, "abcdef1234567890", "hunter2-secret", "123456", "r-token-1", "mert@itu.edu.tr", "zeynep@example.org", "654321", "s3cretPass"):
        assert leaked not in cleaned, leaked
    assert MASK in cleaned


def test_values_registered_at_run_time_are_scrubbed_too():
    register_secret("typed-code-0042")
    assert "typed-code-0042" not in scrub("the code typed-code-0042 was wrong")


def test_secrets_of_collects_tokens_passwords_and_accounts():
    member = SimpleNamespace(access="acc-tok", refresh_token="ref-tok", password="pw-1234", email="m@itu.edu.tr", device_token=None)
    config = SimpleNamespace(accounts={"OWNER": ("o@itu.edu.tr", "owner-pw")}, lock_account=("l@itu.edu.tr", "lock-pw"), interactive_email="i@itu.edu.tr")
    found = secrets_of([member, config, object()])
    assert {"acc-tok", "ref-tok", "pw-1234", "m@itu.edu.tr", "o@itu.edu.tr", "owner-pw", "l@itu.edu.tr", "lock-pw", "i@itu.edu.tr"} <= found


def test_the_report_hook_scrubs_failure_text_and_captured_output_but_not_skip_reasons():
    item = SimpleNamespace(funcargs={"member": SimpleNamespace(password="pw-from-fixture")})

    def run(report):
        hook = staging_conftest.pytest_runtest_makereport.__wrapped__ if hasattr(
            staging_conftest.pytest_runtest_makereport, "__wrapped__"
        ) else staging_conftest.pytest_runtest_makereport
        generator = hook(item, None)
        next(generator)
        try:
            generator.send(SimpleNamespace(get_result=lambda: report))
        except StopIteration:
            pass
        return report

    failed = run(SimpleNamespace(longrepr="assert 'pw-from-fixture' == 'x' for mert@itu.edu.tr", sections=[("Captured stdout call", "code=123456")]))
    assert "pw-from-fixture" not in failed.longrepr and "mert@itu.edu.tr" not in failed.longrepr
    assert "123456" not in failed.sections[0][1]
    skipped = run(SimpleNamespace(longrepr=("f.py", 3, "Skipped: no account"), sections=[]))
    assert skipped.longrepr == ("f.py", 3, "Skipped: no account")


def test_the_report_hook_scrubs_passwords_even_when_a_fixture_failed_before_any_helper_existed(monkeypatch):
    """Found by a real run with -l: a failure during fixture setup has no finished objects, so the
    secrets must also come from the STAGING_* variables."""
    monkeypatch.setenv("STAGING_OWNER_PASSWORD", "wrongpw-123456")
    monkeypatch.setenv("STAGING_OWNER_EMAIL", "owner@itu.edu.tr")
    monkeypatch.setenv("STAGING_BASE_URL", "http://127.0.0.1:8001")  # not a secret: stays readable
    report = SimpleNamespace(
        longrepr="config = Config(accounts={'OWNER': ('owner@itu.edu.tr', 'wrongpw-123456')}, base_url='http://127.0.0.1:8001')",
        sections=[],
    )
    hook = staging_conftest.pytest_runtest_makereport
    generator = (getattr(hook, "__wrapped__", hook))(SimpleNamespace(funcargs={}), None)
    next(generator)
    try:
        generator.send(SimpleNamespace(get_result=lambda: report))
    except StopIteration:
        pass
    assert "wrongpw-123456" not in report.longrepr and "owner@itu.edu.tr" not in report.longrepr
    assert "http://127.0.0.1:8001" in report.longrepr
