"""WBS-10.2b: the end-to-end flow on the staging server, through HTTP and WSS only.

Nothing runs without --run-staging, STAGING_APPROVED=yes, and an allowed host (see conftest.py).
The tests use real time, real e-mail, a real PostgreSQL, and wss, and see only what the mobile app
sees. They create test posts and requests with test accounts and delete the posts they created
before they finish; they never delete accounts, never touch the database, and never restart
anything. Failure messages carry only status codes and error codes, never response bodies.

Not covered here (manual checklist in tests/WBS-10.2b-RESULTS.md): real push delivery to a device,
the 23:59 deletion over a night, a server restart, load, and the 429 request limit (WBS-10.3).

Run (PowerShell), after the owner of WBS-10.2b has approved the run:
    $env:STAGING_APPROVED = 'yes'; $env:STAGING_BASE_URL = '<staging URL>'
    $env:STAGING_OWNER_EMAIL = '...'  (see conftest.py for the others)
    python -m pytest tests/staging --run-staging -q -rs -p no:cacheprovider
"""

import os
import threading
import time
from types import SimpleNamespace

import pytest
from e2e.e2e_support import error_code

from staging.redaction import register_secret
from staging.support import describe, in_feed

CATEGORY = "Library"


@pytest.fixture(scope="session")
def venue(api):
    response = api.get("/venues/", params={"category": CATEGORY})
    assert response.status_code == 200, describe(response)
    venues = response.json()
    assert venues, "the staging venue catalog is empty (seed script not run?)"
    return SimpleNamespace(**venues[0])


@pytest.fixture
def posts(venue, tomorrow, run_id):
    """Creates posts in a free time slot of tomorrow and deletes every one this test created."""
    created = []

    def create(member, note="flow"):
        for hour in range(6, 23):
            body = {
                "category": CATEGORY,
                "venue_id": venue.id,
                "planned_date": tomorrow.isoformat(),
                "start_time": f"{hour:02d}:00",
                "end_time": f"{hour:02d}:50",
                "note": f"[wbs-10.2b {run_id}] {note}",
            }
            response = member.post("/activities", json=body)
            if response.status_code == 201:
                created.append((member, response.json()["id"]))
                return response.json()
            assert response.status_code == 409 and error_code(response) == "OVERLAPPING_POST", describe(response)
        pytest.fail("no free slot tomorrow for the test post")

    yield create
    for member, post_id in reversed(created):
        member.delete(f"/activities/{post_id}")  # 404 when the scenario already deleted it


def simultaneously(api, *calls):
    """Sends the calls at the same moment: every thread waits at a barrier, pacing is off for the
    block, and each call records when it started and finished. Returns (results, overlap), where
    overlap is the number of seconds during which ALL calls were in flight (at least 0: none).
    A race test whose calls did not overlap proves nothing, so callers treat 0 as inconclusive."""
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)
    spans = [None] * len(calls)

    def run(index, call):
        barrier.wait(timeout=30)
        started = time.monotonic()
        results[index] = call()
        spans[index] = (started, time.monotonic())

    with api.unpaced():
        threads = [threading.Thread(target=run, args=(i, c)) for i, c in enumerate(calls)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=120)
    assert all(span is not None for span in spans), "a request did not finish"
    overlap = min(end for _, end in spans) - max(start for start, _ in spans)
    return results, max(0.0, overlap)


def require_overlap(overlap, record_property):
    record_property("overlap_ms", round(overlap * 1000, 1))
    if overlap <= 0:
        pytest.skip("inconclusive: the requests did not overlap in time (a sequential pass proves no lock)")


# STG-01
def test_stg_01_the_server_answers_health_and_root(api):
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/").status_code == 200
    assert api.base_url.scheme == "https" or api.base_url.host in {"127.0.0.1", "localhost"}


# STG-02 (NFR-03, light check only; the security run is WBS-10.3)
def test_stg_02_protected_endpoints_refuse_anonymous_callers(api):
    for path in ("/auth/me", "/activities", "/activities/mine", "/requests/sent", "/users/me/profile"):
        assert api.get(path).status_code == 401, path


# STG-03 FR-03
def test_stg_03_login_me_and_refresh(owner):
    me = owner.get("/auth/me")
    assert me.status_code == 200 and me.json()["id"] == owner.id
    old = owner.refresh_token
    owner.renew()
    assert owner.refresh_token != old
    assert owner.get("/auth/me").status_code == 200


# STG-04 seed data (D-03)
def test_stg_04_the_venue_catalog_is_seeded_for_the_three_categories(api):
    for category in ("Library", "Gym", "Cafeteria"):
        response = api.get("/venues/", params={"category": category})
        assert response.status_code == 200 and response.json(), category


# STG-05 E2E-01..03: post, feed, request, chat over wss, accept, cancel, delete
def test_stg_05_main_flow_post_request_chat_accept_cancel_delete(owner, requester, posts):
    post = posts(owner, "main flow")
    assert in_feed(requester, post["id"], category=CATEGORY)  # every feed page is searched
    assert not in_feed(owner, post["id"])  # never one's own post

    request = requester.request_to_join(post["id"], "Hi from the staging run").json()
    assert request["status"] == "PENDING" and request["chat_id"]
    assert [r["requester_id"] for r in owner.incoming(post["id"])] == [requester.id]

    chat_id = request["chat_id"]
    assert requester.chat_status(chat_id).json()["can_write"] is True
    with owner.chat(chat_id) as owner_ws, requester.chat(chat_id) as requester_ws:  # real wss
        assert owner_ws.say("o-1", "Hello from the owner")["type"] == "ack"
        assert requester_ws.receive()["message"]["content"] == "Hello from the owner"  # real-time delivery
        assert requester_ws.say("r-1", "Hello from the requester")["type"] == "ack"
        assert owner_ws.receive()["message"]["content"] == "Hello from the requester"
    assert requester.history(chat_id) == [
        "Hi from the staging run",
        "Hello from the owner",
        "Hello from the requester",
    ]

    accepted = owner.post(f"/requests/{request['id']}/accept")
    assert accepted.status_code == 200, describe(accepted)
    assert accepted.json()["chat_id"] == chat_id
    assert not in_feed(requester, post["id"], category=CATEGORY)  # a closed post leaves the feed

    assert requester.post(f"/matches/{accepted.json()['match_id']}/cancel").status_code == 204  # FR-27
    assert in_feed(requester, post["id"], category=CATEGORY)  # open again
    assert requester.chat_status(chat_id).json()["can_write"] is False  # read-only after cancellation

    assert owner.delete(f"/activities/{post['id']}").status_code == 204  # FR-08
    assert requester.chat_status(chat_id).status_code == 404  # the chat went with the post


# STG-06 row locks on PostgreSQL: two accepts sent at the same moment (DesignSpec 4.6)
def test_stg_06_two_simultaneous_accepts_make_exactly_one_match(api, owner, requester, third, posts, record_property):
    post = posts(owner, "accept race")
    first = requester.request_to_join(post["id"], "first").json()
    second = third.request_to_join(post["id"], "second").json()

    results, overlap = simultaneously(
        api,
        lambda: owner.post(f"/requests/{first['id']}/accept"),
        lambda: owner.post(f"/requests/{second['id']}/accept"),
    )
    codes = sorted(r.status_code for r in results)
    assert codes == [200, 409], [describe(r) for r in results]
    statuses = sorted(r["status"] for r in owner.incoming(post["id"]))
    assert statuses == ["ACCEPTED", "REJECTED"], statuses  # exactly one match, the other declined
    require_overlap(overlap, record_property)


# STG-07 the same member sending two requests at the same moment
def test_stg_07_two_simultaneous_requests_from_one_member_make_one_request(
    api, owner, requester, posts, record_property
):
    post = posts(owner, "request race")
    results, overlap = simultaneously(
        api,
        lambda: requester.request_to_join(post["id"], "once"),
        lambda: requester.request_to_join(post["id"], "twice"),
    )
    assert sorted(r.status_code for r in results) == [201, 409], [describe(r) for r in results]
    assert [r["requester_id"] for r in owner.incoming(post["id"])] == [requester.id]
    require_overlap(overlap, record_property)


# STG-08 FR-20, FR-30: block, hidden posts, declined request, unblock (no residue)
def test_stg_08_block_hides_posts_declines_requests_and_unblock_restores_visibility(owner, third, posts):
    post = posts(owner, "block")
    request = third.request_to_join(post["id"], "before the block").json()
    assert in_feed(third, post["id"], category=CATEGORY)
    try:
        assert owner.post("/blocks", json={"user_id": third.id}).status_code == 201
        assert not in_feed(third, post["id"], category=CATEGORY)
        assert {r["id"]: r["status"] for r in third.sent_requests()}[request["id"]] == "REJECTED"
        assert third.request_to_join(post["id"]).status_code in (403, 404)  # no new request while blocked
    finally:
        owner.delete(f"/blocks/{third.id}")
    assert in_feed(third, post["id"], category=CATEGORY)


# STG-09 FR-21, FR-22, FR-29: needs an administrator AND permission for report rows
@pytest.mark.skipif(
    os.getenv("STAGING_ALLOW_REPORT_DATA") != "yes",
    reason="reports leave rows on staging (an open report blocks account deletion, E2E-D1): set STAGING_ALLOW_REPORT_DATA=yes",
)
def test_stg_09_report_review_and_dismissal_delete_the_evidence(owner, third, administrator, posts):
    post = posts(owner, "report")
    created = third.report(post_id=post["id"], reason="SPAM", details="staging run")
    assert created.status_code == 201, describe(created)
    report_id = created.json()["id"]
    try:
        assert report_id in [r["id"] for r in administrator.get("/admin/reports").json()]
        assert third.get("/admin/reports").status_code == 403  # a member cannot read reports
        assert administrator.get(f"/admin/reports/{report_id}").json()["evidence"]["post"]["id"] == post["id"]
    finally:
        handled = administrator.post(f"/admin/reports/{report_id}/dismiss")  # leaves no open report
    assert handled.status_code == 200 and handled.json()["evidence"] is None


# STG-10 FR-01, FR-02, real e-mail: needs the owner's own mailbox and `-s` (the code is typed in)
@pytest.mark.skipif(
    os.getenv("STAGING_INTERACTIVE") != "yes" or not os.getenv("STAGING_REGISTER_EMAIL"),
    reason="interactive: set STAGING_INTERACTIVE=yes and STAGING_REGISTER_EMAIL (run with -s)",
)
def test_stg_10_registration_with_a_real_e_mail_code(api, config):
    email = config.interactive_email
    password = os.environ.get("STAGING_REGISTER_PASSWORD", "")
    register_secret(password)
    if len(password) < 8:
        pytest.fail("STAGING_REGISTER_PASSWORD must have at least 8 characters")
    registered = api.post("/auth/register", json={"email": email, "password": password, "display_name": "Stg Run"})
    assert registered.status_code == 201, describe(registered)
    code = input("\nVerification code from your mailbox: ").strip()
    register_secret(code)
    verified = api.post("/auth/verify-email", json={"email": email, "code": code})
    assert verified.status_code == 200, describe(verified)
    login = api.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, describe(login)


# STG-11 NFR-15: the lock needs a throwaway account (it is locked for 15 minutes afterwards)
@pytest.mark.skipif(not os.getenv("STAGING_LOCK_EMAIL"), reason="set STAGING_LOCK_EMAIL / STAGING_LOCK_PASSWORD (throwaway)")
def test_stg_11_the_sixth_failed_login_locks_the_account(api, config):
    email, password = config.lock_account
    for _ in range(5):
        assert api.post("/auth/login", json={"email": email, "password": "wrong-pass1"}).status_code == 401
    assert api.post("/auth/login", json={"email": email, "password": password}).status_code == 429


# STG-12 FR-05, FR-34, FR-14: own profile, change and restore, another member's public profile
def test_stg_12_profile_can_be_read_changed_restored_and_a_member_profile_has_no_address(owner, requester, run_id):
    own = owner.get("/users/me/profile")
    assert own.status_code == 200, describe(own)
    before = own.json()
    marker = f"wbs-10.2b {run_id}"
    try:
        changed = owner.patch("/users/me/profile", json={"faculty": marker})
        assert changed.status_code == 200 and changed.json()["faculty"] == marker
        assert owner.get("/users/me/profile").json()["faculty"] == marker  # stored, not only echoed
    finally:
        owner.patch("/users/me/profile", json={"faculty": before.get("faculty") or ""})
    assert owner.get("/users/me/profile").json()["faculty"] == before.get("faculty")
    other = owner.get(f"/users/{requester.id}/profile")
    assert other.status_code == 200, describe(other)
    assert "email" not in other.json()  # privacy: no e-mail address of another member (FR-14)


# STG-13 FR-03: logout ends only that device's session
def test_stg_13_logout_ends_the_session_of_that_device_only(api, config, owner):
    from e2e.e2e_support import Member

    email, password = config.accounts["OWNER"]
    other_device = Member(api, email, "Owner", password)
    assert other_device.login().status_code == 200
    token = other_device.refresh_token
    assert api.post("/auth/logout", json={"refresh_token": token}).status_code == 204
    assert api.post("/auth/refresh", json={"refresh_token": token}).status_code == 401  # that session is over
    assert owner.get("/auth/me").status_code == 200  # the first device is not affected


# STG-14 FR-18: a device token can be registered and removed (no push is sent: nothing else runs)
def test_stg_14_a_device_token_can_be_registered_and_removed(owner, run_id):
    token = f"wbs-10-2b-{run_id}"
    registered = owner.post("/notifications/device-tokens", json={"token": token, "platform": "ANDROID"})
    assert registered.status_code == 204, describe(registered)
    try:
        assert owner.post("/notifications/device-tokens", json={"token": token, "platform": "ANDROID"}).status_code == 204
    finally:
        removed = owner.delete(f"/notifications/device-tokens/{token}")
    assert removed.status_code == 204, describe(removed)
    assert owner.delete(f"/notifications/device-tokens/{token}").status_code == 404  # gone
