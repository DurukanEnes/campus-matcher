"""E2E-12: requirements that the code on `main` does not meet yet.

Each test states the required behaviour from the Requirements Specification and is
marked `xfail(strict=True, raises=AssertionError)`:

* it is a *confirmed* gap (reproduced on 2026-12-15, see tests/e2e/README.md);
* `strict` turns it into a failure the day the behaviour is fixed, so the marker
  must then be removed and the journey becomes a normal regression test;
* `raises=AssertionError` means any other error (a crash, a missing fixture) still
  fails the run and stays visible.

None of these tests fixes anything. Owners and ids are in the README.
"""

import importlib.util

import pytest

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


@gap
# E2E-12 / E2E-D2
def test_e2e_d2_a_join_request_for_a_post_whose_time_window_has_ended_is_refused(
    api, db, signup, venues, clock
):
    """FR-10 note: an ended post 'can no longer be joined'. On main only the feed hides it;
    the request endpoint accepts a request until the post is deleted at 23:59."""
    zeynep, mert = signup(ZEYNEP), signup(MERT)
    post = zeynep.create_post("Library", venues.library, start="16:00", end="18:00")
    clock.set(TODAY, 19, 0)
    assert post["id"] not in mert.feed_ids()  # the feed already hides it
    response = mert.request_to_join(post["id"])
    assert response.status_code in (403, 409, 422), (response.status_code, response.text)


@gap
# E2E-12 / E2E-D3
def test_e2e_d3_the_sixth_failed_login_locks_the_account_for_15_minutes(api, signup, clock):
    """NFR-15 / WBS-2.4 (branch feature/wbs-2-4-account-security, not merged)."""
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
    """NFR-15 / WBS-2.4 (not merged): a member sending over 100 requests a minute gets 429."""
    zeynep = signup(ZEYNEP)
    statuses = [zeynep.get("/auth/me").status_code for _ in range(105)]
    assert 429 in statuses, "no request was limited"


@gap
# E2E-12 / E2E-D5
def test_e2e_d5_a_member_can_reset_a_forgotten_password(api, signup, outbox):
    """FR-24 / WBS-2.4 (not merged). Endpoint names follow the Design Specification
    (docs/design-spec branch, section 3.3.1)."""
    zeynep = signup(ZEYNEP)
    old_refresh = zeynep.refresh_token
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


@gap
# E2E-12 / E2E-D6
def test_e2e_d6_the_first_administrator_can_be_created_with_a_server_command():
    """FR-31 / WBS-8.3: `python -m app.admin promote <email>` (Design Specification 3.4.2)."""
    assert importlib.util.find_spec("app.admin") is not None, "no app.admin module"
