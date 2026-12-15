# End-to-end scenarios (WBS-10.2a)

API-level end-to-end journeys: the real routers, services, WebSocket chat service, notification
service, and the 23:59 job, driven only through HTTP and WebSocket like the mobile app.
They are **not** mobile or staging end-to-end tests (those are WBS-10.2b, see the end of this file).

```bash
python -m pytest tests/e2e -q -rx      # 13 passed, 6 xfailed (known gaps)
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
| E2E-12 | `test_e2e_known_gaps.py` | Six confirmed gaps (below), each a strict xfail. |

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
| FR-10 feed | E2E-01 ●, E2E-03 ●, E2E-05 ● |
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
| FR-25 account deletion | E2E-07 ● (open report: E2E-D1) |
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
| FR-24, FR-31, FR-32, NFR-15 | Not implemented on `main`: see E2E-D3 to E2E-D6; FR-32 has no endpoint to test (priority Could). |
| NFR-01, NFR-02, NFR-03 | Security checks belong to WBS-10.3 (not started by decision). |
| NFR-05, NFR-06, NFR-07, NFR-08 | Performance and usability: WBS-10.3 / manual. NFR-07 already has a timing assertion in `test_chat_ws.py`. |
| NFR-14 coverage threshold | CI reporting is not changed in this task. |

## Confirmed defects and missing features (documented, not fixed)

Reproduced on `main` at `d0b29e5` (2026-12-15) with `pytest --runxfail`; each is a strict xfail that
fails the run when the behaviour is fixed, so the marker must then be removed.

| ID | Requirement | Observed on main | Owner / dependency |
|---|---|---|---|
| E2E-D1 | FR-25, FR-29 | `DELETE /users/me` answers `409 ACCOUNT_DELETION_UNAVAILABLE` for a member in an open report (reports cascade with the user). Spec: account deleted, report snapshot kept. Design Specification item X6. | Mohammed (account deletion) with the report schema owner; migration needed. |
| E2E-D2 | FR-10 (note) | A join request for a post whose time window already ended returns `201`; only the feed hides such posts. | Mohammed (join request API). |
| E2E-D3 | NFR-15 | Six failed logins do not lock the account (`200` on the sixth attempt with the right password). | Ali: WBS-2.4, branch `feature/wbs-2-4-account-security`, not merged. |
| E2E-D4 | NFR-15 | 105 requests in one minute: no `429`. | Ali: WBS-2.4, same branch. |
| E2E-D5 | FR-24 | No password-reset endpoints (`404`). | Ali: WBS-2.4, same branch. |
| E2E-D6 | FR-31 | No `app.admin` module; the first administrator cannot be created by command. The journeys set the role in the database. | Ali: WBS-8.3. |

### Other observations

* **Test harness:** the chat server pushes to an offline member *after* it has acknowledged the message. Starlette's `TestClient` abandons the server task when the socket closes, so a test that closes the socket right after the ack can miss the push (it failed 17 of 40 runs before the fix; 0 of 40 after). Not shown to be a product defect, but not verified on a real uvicorn server either.
* **Documentation (not edited by this task):** `RequirementsAnalysis.md` still describes the old chat behaviour (lines 42, 70, 93, 449, 491) and the evidence in `reports.details` (line 512); the Design Specification exists only on `origin/docs/design-spec`.

## What these results do and do not show

* Verified locally: behaviour of the application code on SQLite with a frozen clock.
* Not verified: PostgreSQL locking and concurrency, real e-mail, real FCM delivery, HTTPS/WSS on Render,
  a real server restart over 23:59, real devices. These are the subject of WBS-10.2b.
