"""Staging suite (WBS-10.2b). EVERY test here is skipped unless ALL of these hold:

  1. the command line has --run-staging (a plain `pytest` never contacts staging);
  2. STAGING_BASE_URL is set, on an allowed host over HTTPS (see support.load_config);
  3. STAGING_APPROVED=yes.

The suite never reads DATABASE_URL and never opens a database connection. Output of failing tests
is scrubbed of passwords, tokens, codes, and e-mail addresses (see redaction.py).

Accounts come from the environment, never from the repository:
  STAGING_OWNER_EMAIL / _PASSWORD       the member who posts activities
  STAGING_REQUESTER_EMAIL / _PASSWORD   a second verified member
  STAGING_THIRD_EMAIL / _PASSWORD       a third verified member (concurrency, block)
  STAGING_ADMIN_EMAIL / _PASSWORD       an administrator (only if one exists on staging)
  STAGING_REGISTER_EMAIL / _PASSWORD    own mailbox for the interactive registration test
  STAGING_LOCK_EMAIL / _PASSWORD        a throwaway account for the login-lock test

    python -m pytest tests/staging --run-staging -q -rs -p no:cacheprovider
"""

import os
from datetime import datetime, timedelta

import pytest
from e2e.e2e_support import ISTANBUL, Member

from staging.redaction import (
    register_secret,
    scrub,
    secrets_from_environment,
    secrets_of,
)
from staging.support import (
    Config,
    StagingApi,
    StagingNotApproved,
    describe,
    load_config,
)


@pytest.fixture(scope="session")
def config(request) -> Config:
    if not request.config.getoption("--run-staging"):
        pytest.skip("staging suite not enabled: it needs the --run-staging flag")
    try:
        loaded = load_config(os.environ)
    except StagingNotApproved as exc:
        pytest.skip(f"staging suite not enabled: {exc}")
    for email, password in loaded.accounts.values():
        register_secret(email)
        register_secret(password)
    reporter = request.config.pluginmanager.get_plugin("terminalreporter")
    if reporter:
        reporter.write_line(f"STAGING RUN: requests go to {loaded.base_url} ({len(loaded.accounts)} test accounts)")
    return loaded


@pytest.fixture(scope="session")
def api(config):
    client = StagingApi(config)
    try:
        client.wait_until_awake()
        yield client
    finally:
        client.close()


@pytest.fixture(scope="session")
def run_id():
    return datetime.now(ISTANBUL).strftime("%m%d-%H%M%S")


@pytest.fixture(scope="session")
def tomorrow():
    return (datetime.now(ISTANBUL) + timedelta(days=1)).date()


def _member(api, config, role):
    if role not in config.accounts:
        pytest.skip(f"no STAGING_{role}_EMAIL / STAGING_{role}_PASSWORD")
    email, password = config.accounts[role]
    member = Member(api, email, role.title(), password)
    response = member.login()
    assert response.status_code == 200, f"{role} login: {describe(response)}"
    return member


@pytest.fixture(scope="session")
def owner(api, config):
    return _member(api, config, "OWNER")


@pytest.fixture(scope="session")
def requester(api, config):
    return _member(api, config, "REQUESTER")


@pytest.fixture(scope="session")
def third(api, config):
    return _member(api, config, "THIRD")


@pytest.fixture(scope="session")
def administrator(api, config):
    return _member(api, config, "ADMIN")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Scrubs the report of every staging test before the terminal, the logs, or the JUnit XML
    see it: failure text (including locals with -l) and captured output."""
    outcome = yield
    report = outcome.get_result()
    secrets = secrets_of(getattr(item, "funcargs", {}).values()) | secrets_from_environment(os.environ)
    if report.longrepr is not None and not isinstance(report.longrepr, tuple):  # tuples are skip reasons
        report.longrepr = scrub(str(report.longrepr), secrets)
    report.sections = [(name, scrub(content, secrets)) for name, content in report.sections]
