"""E2E-12: confirmed gaps, an open question, and a blocked item (see tests/e2e/README.md).

* D1, D3, D4, D5 are *confirmed* gaps against the Requirements Specification, each marked
  `xfail(strict=True, raises=AssertionError)`: `strict` turns the day the behaviour is fixed into
  a failure, so the marker must then be removed; `raises=AssertionError` means any other error
  (a crash, a missing fixture) still fails the run and stays visible.
* Q1 (formerly D2) is NOT enforced: the requirement is unclear, so the test only records what
  the application does today.
* D6 is blocked: the command contract is not final, so there is nothing meaningful to assert.

D3, D4 and D5 also depend on the WBS-2.4 merge (branch feature/wbs-2-4-account-security).
None of these tests fixes anything.
"""

import pytest

from app.auth import mailer
from app.database.models import Report, User
from e2e.e2e_support import MERT, TODAY, ZEYNEP, count, error_code

gap = pytest.mark.xfail(strict=True, raises=AssertionError)


@gap
# E2E-12 / E2E-D1
def test_e2e_d1_deleting_an_account_with_an_open_report_keeps_the_report(api, db, signup, admin):
    """FR-25: the account is deleted and the report snapshot is kept until the report is
    handled (FR-29). On main the deletion is refused with 409 (reports cascade)."""
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    zeynep.report(mert)
    response = mert.call("DELETE", "/users/me", json={"password": mert.password})
    assert response.status_code == 204, (response.status_code, response.text)
    assert count(db, User, User.email == mert.email) == 0
    assert count(db, Report) == 1


# E2E-12 / E2E-Q1
def test_e2e_q1_current_behaviour_for_a_join_request_after_the_window_ended(
    api, db, signup, venues, clock
):
    """OPEN QUESTION Q1 (not a confirmed defect, not enforced).

    The Requirements Specification does not say what happens when a member sends a join request
    for a post whose time window has ended but which is still stored until 23:59: FR-10 only
    hides it from the feed ("nobody can join it any more", note under FR-10), and UC-07 A2 only
    covers posts that were "closed or deleted". This test records what main does today so the
    behaviour is visible; when the team decides, replace the last assertion with the agreed
    outcome (refusal or acceptance). It deliberately asserts no requirement."""
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    post = zeynep.create_post("Library", venues.library, start="16:00", end="18:00")
    clock.set(TODAY, 19, 0)
    assert post["id"] not in mert.feed_ids()  # observed: the feed hides the ended post
    response = mert.request_to_join(post["id"])
    assert response.status_code == 201  # observed today: the request is accepted


@gap
# E2E-12 / E2E-D3
def test_e2e_d3_the_sixth_failed_login_locks_the_account_for_15_minutes(api, signup, clock):
    """NFR-15: 5 failed logins in 15 minutes lock the login for 15 minutes.

    Depends on the WBS-2.4 merge (branch feature/wbs-2-4-account-security, Ali). The status
    `429` is the code of that branch and the Design Specification; the Requirements Specification
    only requires the lock. Verified to pass against that branch in an isolated copy."""
    zeynep = signup(ZEYNEP)
    for _ in range(5):
        assert zeynep.login(password="wrong-pass1").status_code == 401
    locked = zeynep.login()  # even the right password is refused while locked
    assert locked.status_code == 429, (locked.status_code, locked.text)
    clock.advance(minutes=16)
    assert zeynep.login().status_code == 200


@gap
# E2E-12 / E2E-D4
def test_e2e_d4_more_than_100_requests_a_minute_get_429(api, signup):
    """NFR-15: a user sending more than 100 requests a minute gets `429 Too Many Requests`.

    Depends on the WBS-2.4 merge (same branch). Once merged, the branch's autouse limiter reset in
    tests/conftest.py keeps this test from limiting other tests (the counter is process-wide)."""
    zeynep = signup(ZEYNEP)
    statuses = [zeynep.get("/auth/me").status_code for _ in range(105)]
    assert 429 in statuses, "no request was limited"


@gap
# E2E-12 / E2E-D5
def test_e2e_d5_a_member_can_reset_a_forgotten_password(api, signup, outbox, clock, monkeypatch):
    """FR-24: reset code by e-mail, new password, all sessions ended.

    Depends on the WBS-2.4 merge. Endpoint names follow that branch and the Design Specification.
    Two things the first version of this test got wrong, now handled:
    * FR-24 gives the reset code the limits of FR-02 (one code a minute), and signing up sent a
      code a moment ago, so the clock moves past that minute first;
    * the branch sends the reset code with `mailer.send_password_reset_code`, a function the shared
      `outbox` fixture does not replace. It is captured here too (`raising=False`: the function
      does not exist on main, and a missing attribute must not hide the real failure, which is
      the missing endpoint)."""
    monkeypatch.setattr(
        mailer,
        "send_password_reset_code",
        lambda to, code, minutes_valid: outbox.append((to, code)),
        raising=False,
    )
    zeynep = signup(ZEYNEP)
    old_refresh = zeynep.refresh_token
    clock.advance(minutes=2)
    asked = api.post("/auth/password-reset/request", json={"email": ZEYNEP[0]})
    assert asked.status_code == 204, (asked.status_code, asked.text)
    code = [c for to, c in outbox if to == ZEYNEP[0]][-1]
    done = api.post(
        "/auth/password-reset/confirm",
        json={"email": ZEYNEP[0], "code": code, "new_password": "newpass456"},
    )
    assert done.status_code == 204, (done.status_code, done.text)
    assert zeynep.login(password="newpass456").status_code == 200
    assert api.post("/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    assert error_code(zeynep.login(password="campus123")) == "INVALID_CREDENTIALS"


# E2E-12 / E2E-D6
@pytest.mark.skip(reason="BLOCKED (E2E-D6): FR-31 server command not implemented (WBS-8.3, Ali) and "
                  "its contract (name, arguments, output, exit codes) is not final: it appears only "
                  "in the unmerged Design Specification, not in the Requirements Specification.")
def test_e2e_d6_the_first_administrator_can_be_created_with_a_server_command():
    """FR-31: "The first administrator shall be created at deployment with a server command that
    gives the administrator role to an existing verified account."

    Checking that a module exists would not show compliance, so no assertion is written yet. Once
    the contract is final the test should: create a verified account, run the command against the
    test database, then log in and open an administrator endpoint (200, where a member gets 403);
    and check that unknown, unverified, and suspended accounts are refused. Meanwhile the journeys
    set the role in the database (see the `admin` fixture in conftest.py)."""
