# End-to-end scenarios (WBS-10.2a)

API-level end-to-end journeys: the real routers, services, WebSocket chat service, notification
service, and the 23:59 job, driven only through HTTP and WebSocket like the mobile app.
They are **not** mobile or staging end-to-end tests (those are WBS-10.2b, see the end of this file).

```bash
python -m pytest tests/e2e -q -rxs     # 17 passed, 3 skipped (PostgreSQL-only tests: D6 process test, 2 lock-contention tests), 1 xfailed (D1)
# on PostgreSQL: see tests/WBS-10.2b-RESULTS.md and tests/pg_run.ps1
```

## How the journeys are built

| Topic | Decision |
|---|---|
| Database | File-backed SQLite from the shared models (`tests/conftest.py` metadata), so HTTP and WebSocket sessions are independent. Row locks are **not** exercised (PostgreSQL run: WBS-10.2b). |
| Reused fixtures | `make_user`, `make_venue`, `outbox` from `tests/conftest.py` (accounts for administrators, venues, verification codes). New fixtures are only what a multi-member journey needs (`tests/e2e/conftest.py`). |
| Clock | One frozen clock for the whole application (`clock`, autouse): every `datetime.now()` in `app.*` and PyJWT. Start: Wednesday 2026-12-16 10:00 Istanbul. Tests move it explicitly (`clock.set`, `clock.advance`). Nothing depends on the real date or time of day. |
| Test data | Fixed members, venues, and times in `e2e_support.py`: Zeynep (owner), Mert and Ali (requesters), Selin, an administrator; Library, Gym, Cafeteria venues; password `campus123`. No random values. |
| Boundaries faked | Only e-mail (`outbox`) and FCM (`fcm.send_message`, captured per device token). Registration, verification, login, tokens, device-token storage, and every notification sender are real. |
| Members | `Member` renews an expired access token like the app does; `Member.chat()` opens an authenticated WebSocket. |

## Scenarios

| ID | Test | Journey |
|---|---|---|
| E2E-01 | `test_e2e_main_journey.py` | Official flow: register + verify, sign in, profile, post, feed and filters, two join requests, owner inbox, chat while pending, accept (other request declined, post leaves feed), read-only declined chat, matched chat, offline push and history catch-up, report, administrator sees evidence, 23:59 deletion with `activity_ended`, open report keeps evidence. |
| E2E-02 | `test_e2e_request_lifecycle.py::test_pending_chat_rejection_new_request_and_withdrawal` | Chat writable while pending; rejection makes it read-only for both (history kept); new request after rejection gets a new chat; withdrawal deletes request and chat. |
| E2E-03 | `test_e2e_request_lifecycle.py::test_cancelled_match_reopens_the_post_and_makes_the_chat_read_only` | Cancel by a participant (third member refused), post open again and back in the feed, chat read-only, other member notified, earlier declines stay declined, new match, cancellation refused after the window starts. |
| E2E-04 | `test_e2e_request_lifecycle.py::test_deleting_posts_removes_their_requests_and_chats` | Delete an open post with a pending request; delete a closed post (requester notified, everything gone). |
| E2E-05 | `test_e2e_safety.py::test_blocking_mid_conversation_...` | Block cancels the match, declines pending requests, deletes chats, hides posts both ways, blocks requests and profile view, blocked member is not told, block list, unblock restores visibility only. |
| E2E-06 | `test_e2e_safety.py::test_report_to_suspension_...` | Report, administrator suspends: sessions end, login refused, open posts and pending requests deleted, running match cancelled, early lift, 1-day expiry, permanent suspension. |
| E2E-07 | `test_e2e_safety.py::test_account_deletion_removes_the_member_...` | Deletion with password check cancels the match and removes the member; a *handled* report does not block deletion. |
| E2E-08 | `test_e2e_report_evidence.py` (2 tests) | **Open report:** evidence survives post/chat deletion and 23:59, only administrators read it, still present on day 6, hidden on day 7 before the job and purged by the job; later changes and a block do not change the snapshot. |
| E2E-09 | `test_e2e_report_evidence.py::test_handled_report_deletes_its_evidence_at_once` (dismiss, suspend) | **Handled report:** evidence deleted at once from the API and the database, cannot be handled twice, does not come back after the daily run. |
| E2E-10 | `test_e2e_end_of_day.py::test_2359_deletes_...` | The 23:59 run deletes all of the day's posts, requests, matches, chats, messages; later days and open-report evidence stay; idempotent. |
| E2E-11 | `test_e2e_end_of_day.py::test_a_missed_2359_run_is_made_up_...` | The real application starts after midnight with the real scheduler and catches up (NFR-11). |
| E2E-12 | `test_e2e_known_gaps.py` | D1: strict xfail (open gap). D3, D4, D5: login lock, request limit, password reset, regression tests since WBS-2.4 (PR #54). Q1: open question, recorded in this README only (no test). D6: closed by WBS-8.3 (regression test, plus a PostgreSQL-only test that runs the command as a process). Details below. |

Not repeated here (owned by the per-feature suites): field validation, password and window rules, pagination
cursors, error-code catalogues, access-rule matrices of the chat service.

## Requirements-to-scenario traceability

`●` asserted in the journey, `○` touched only incidentally. Requirements not listed are in the
"not covered" table below.

| Requirement | Scenario(s) |
|---|---|
| FR-01 registration, FR-02 verification | E2E-01 ● (rules and limits: `test_registration_api`) |
| FR-03 login, refresh, stay signed in | E2E-01 ●, E2E-06 ● |
| FR-04 roles | E2E-06 ○, E2E-08 ● (member gets 403 on administrator endpoints) |
| FR-05, FR-34 profile | E2E-01 ● |
| FR-06 create post | E2E-01 ●, all journeys |
| FR-08 edit/delete own open post | E2E-04 ● (edit: `test_activities_api`) |
| FR-09 23:59 deletion | E2E-01 ●, E2E-10 ●, E2E-11 ● |
| FR-10 feed | E2E-01 ●, E2E-03 ●, E2E-05 ● (join request after the window ended: open question Q1, not tested) |
| FR-11, FR-12 filters | E2E-01 ● |
| FR-13 join request | E2E-01 ●, E2E-02 ● |
| FR-14 owner inbox | E2E-01 ●, E2E-02 ● |
| FR-15 accept, match | E2E-01 ●, E2E-03 ● |
| FR-16 chat lifecycle (updated) | E2E-01 ●, E2E-02 ●, E2E-03 ●, E2E-10 ● |
| FR-17 real-time delivery | E2E-01 ●, E2E-02 ● |
| FR-18 notifications (4 events) | request E2E-01, response E2E-01/02, cancellation E2E-03/05/06/07, message E2E-01 |
| FR-20 block | E2E-05 ● |
| FR-21 report | E2E-01 ●, E2E-06 ●, E2E-08 ● |
| FR-22 administrator review, suspend, dismiss, lift | E2E-06 ●, E2E-09 ● |
| FR-23 suspension effects | E2E-06 ● |
| FR-24 password reset | E2E-D5 ● (since WBS-2.4) |
| NFR-15 login lock, request limit | E2E-D3 ●, E2E-D4 ● (since WBS-2.4) |
| FR-25 account deletion | E2E-07 ● (without an open report); with an open report: E2E-D1 (xfail) |
| FR-26 withdraw | E2E-02 ● |
| FR-27 cancel match | E2E-03 ●, E2E-05/06/07 (system cancellation) ● |
| FR-28 delete closed post | E2E-04 ● |
| FR-29 report evidence | E2E-08 ● (open), E2E-09 ● (handled), E2E-10 ● |
| FR-30 block list, unblock | E2E-05 ● |
| NFR-04 chat and report privacy | E2E-08 ●, E2E-03 ○ (third member) |
| NFR-11 run after restart | E2E-11 ● |
| NFR-12 no history after the day, evidence at most 7 days | E2E-08 ●, E2E-10 ● |

### Not covered by these scenarios

| Requirement | Reason |
|---|---|
| FR-07, FR-35 post validation | Per-feature suites (`test_post_rules`, `test_activities_api`); no journey value. |
| FR-19 notification tap, FR-33 chat warning, NFR-09, NFR-10 reconnect, NFR-13 | Mobile behaviour: Jest tests only; genuine verification needs a real device (WBS-10.2b checklist). |
| FR-31 | Blocked: no command and no final contract (E2E-D6, skipped, no assertion). FR-32 has no endpoint to test (priority Could). |
| NFR-01, NFR-02, NFR-03 | Security checks belong to WBS-10.3 (not started by decision). |
| NFR-05, NFR-06, NFR-07, NFR-08 | Performance and usability: WBS-10.3 / manual. NFR-07 already has a timing assertion in `test_chat_ws.py`. |
| NFR-14 coverage threshold | CI reporting is not changed in this task. |

## Defect register (documented, nothing fixed here)

Reproduced on `main` at `d0b29e5` (2026-12-15) with `pytest --runxfail`; root causes in the analysis of
2026-12-15. WBS-2.4 (PR #54) and the first E2E suite (PR #56) are merged; Alembic head is `9e0f96d3d2f9`.
Test status: **xfail** = strict xfail (fails the run once fixed, so the marker must then be removed);
**passes** = regression test; **recorded** = passes today, asserts no requirement; **skipped** = blocked.

| ID | Requirement | Finding | Category | Owner / dependency | Status | Test |
|---|---|---|---|---|---|---|
| E2E-D1 | FR-25, FR-29 | `DELETE /users/me` answers `409 ACCOUNT_DELETION_UNAVAILABLE` for a member in an open report. `reports.reporter_id/reported_user_id` cascade with the user (`app/database/models/moderation.py:72,77`), so `app/profiles/deletion.py:24-31` refuses instead. Spec: account deleted, snapshot kept. Also any member can make another undeletable by reporting. Design Specification item X6. | Integration issue: deliberate interim guard + missing implementation; the test expectation is valid (FR-25 is *Should*) | Mohammed (WBS-5.4 guard, WBS-1.2 FKs); report row shared with WBS-8.1 (Ali) and WBS-4.4 (evidence). Needs a migration with a parent of `9e0f96d3d2f9` (the current head). | **Open** | xfail |
| E2E-Q1 | FR-10 note, FR-13, UC-07 | A join request for a post whose window has ended returned `201` (chat and push created) when observed on 2026-12-15 (post 16:00-18:00, request sent at 19:00 with a frozen clock; the test that showed it was removed); only the feed hides such posts. **The Specification does not say whether this must be refused:** the FR-10 note says "nobody can join it any more", UC-07 A2 covers only closed or deleted posts. | **Open question, needs a team decision**; not asserted as a defect; no automated test | Mohammed (WBS-5.2) once decided. If it is enforced, ~6 hard-coded `2026-12-07`/`12-04` test dates in 5 existing test files must change first. | **Open question** | no test (recorded here only; add one once the team decides) |
| E2E-D3 | NFR-15 | Login lock after 5 failed logins (was missing). | Was unmerged functionality | Ali, WBS-2.4, PR #54 | **Closed** | passes |
| E2E-D4 | NFR-15 | `429` over 100 requests a minute (was missing). | Was unmerged functionality | Ali, WBS-2.4, PR #54 | **Closed** | passes |
| E2E-D5 | FR-24 | Password reset (was missing). The test itself had been wrong (no clock advance, second mail function not captured) and was corrected first. | Was unmerged functionality | Ali, WBS-2.4, PR #54 | **Closed** | passes |
| E2E-D6 | FR-31 | Server command missing (was). `python -m app.admin promote <email>` exists since WBS-8.3 (PR #61). | Was a missing implementation | Ali, WBS-8.3 | **Closed**. **Staging administrator provisioning is still a prerequisite for the administrator steps of WBS-10.2b**: someone must run the command against the staging database (needs explicit approval and access, not done) | passes (`test_e2e_d6_…`; process test on PostgreSQL only) |

| E2E-PG1 | FR-18, FR-20 | On PostgreSQL the push notifications after a block arrive as `REJECTED`, `CANCELLED`; `test_blocking_mid_conversation_…` expects `CANCELLED`, `REJECTED` (fails in every PostgreSQL run; passes on SQLite). `_requests_between` in `app/moderation/service.py` has no `ORDER BY`; no requirement names an order. | Unordered query in the application and a test that asserts an incidental order; decision needed | Ali (WBS-8.1) | **Open, low** (found by WBS-10.2b, nothing changed) | fails only on PostgreSQL |

### Other observations

* **Test lesson (D5):** a strict xfail with `raises=AssertionError` can hide a finished feature if the test itself is wrong (wrong timing, a mail function the shared fixture does not capture). The gap tests were therefore run against the branch that should fix them before it merged; D3, D4, D5 then became regression tests without any change to their assertions.
* **Test harness:** the chat server pushes to an offline member *after* it has acknowledged the message. Starlette's `TestClient` abandons the server task when the socket closes, so a test that closes the socket right after the ack can miss the push (it failed 17 of 40 runs before the fix; 0 of 40 after). Not shown to be a product defect, but not verified on a real uvicorn server either.
* **Documentation (not edited by this task):** `RequirementsAnalysis.md` still describes the old chat behaviour (lines 42, 70, 93, 449, 491) and the evidence in `reports.details` (line 512); the Design Specification exists only on `origin/docs/design-spec`.

## What these results do and do not show

* Verified locally: behaviour of the application code on SQLite with a frozen clock.
* PostgreSQL (disposable local database, WBS-10.2b): migrations through head, the integration and end-to-end tests, and row locks under contention (`test_e2e_pg_concurrency.py`: a held lock, two simultaneous requests, PostgreSQL reporting two waiting backends). Results and reproduction: `tests/WBS-10.2b-RESULTS.md`, `tests/pg_run.ps1`.
* Prerequisite, not done: an administrator account on staging (see E2E-D6). Administrator steps there cannot be run until it exists.
* Not verified: PostgreSQL locking and concurrency, real e-mail, real FCM delivery, HTTPS/WSS on Render,
  a real server restart over 23:59, real devices. The staging suite (`tests/staging/`) is prepared but has NOT been run against staging; WBS-10.2b is not complete until it passes there.
