# Software Engineering — Test Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Test Specification |
| **Project title** | CampusMatcher |
| **Group name / number** | Group B.B.F |
| **Group members** | Enes Durukan — 150230100, Erinç Özarı — 150190060, Mohammed Alashi — 150240935, Ali Çetin — 150190741, İbrahim Meral — 150220101 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-12-23 |
| **Document version** | 1.1 |

---

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|---|---|---|---|---|
| 1.0 | 2026-12-23 | Enes Durukan | All | Added | First version: test plan and the results for `main` at `fa2d741` (WBS-12.4). |
| 1.1 | 2026-12-24 | İbrahim Meral | 4.1–4.3, Appendix C | Updated | Staging smoke test results (RUN-10 and manual tests). |

---

## 1. Introduction

CampusMatcher is a mobile app with which İTÜ members find companions for campus activities. This document explains how the team tests it and reports what was observed. It covers the FastAPI backend, the React Native app, and their connection through the REST API and the chat WebSocket.

**References.** Requirements Specification v1.1 (FR, NFR, and UC IDs), Design Specification v1.3 (CMP IDs), Project Plan v1.4 (WBS IDs), and [TestStrategy.md](TestStrategy.md). The chat follows the Requirements Specification: it starts with the join request and becomes read-only after a decline or a cancelled match.

**Test IDs.** Every ID has one meaning from planning to results.

| Prefix | Meaning | Full list |
|---|---|---|
| UNIT | One automated unit test case | Appendix A |
| IT | One automated integration or API end-to-end case | Appendix B |
| BB | One black box case, derived from a use case flow or an input class | Section 2.3.2, Appendix D |
| SEC, STG | Security cases and staging smoke cases | Section 3, Appendix C |
| PERF, LOAD, UAT | Performance, load, and acceptance cases | Section 3 |
| RUN | One test execution | Section 4.2 |

The appendices are in [TestSpecAppendices.md](TestSpecAppendices.md). A test that was not executed is reported as **Not run**; no result is assumed.

---

## 2. Test Plan

### 2.1 Testing Strategy

**Selected strategy:** bottom-up incremental integration with continuous regression testing. Tests are written first where practical (red, green, refactor).

**Rationale:** The backend has clear layers: rules and data access at the bottom, then services, then routers, then the app. Testing the lower layers first makes a failure easy to locate, and few stubs are needed because the real lower layers are already tested. The app was built in parallel, so its screens are tested against fake services that follow the API contract. A big-bang integration was rejected: five members work on separate branches, and faults would appear late and together.

| Stage | Components or behaviors under test | Environment and test data | Entry condition | Completion criterion |
|---|---|---|---|---|
| Unit | Rules, services, scheduler, and chat manager of the backend; screens, services, and rules of the app | Pytest with in-memory SQLite; Jest with fake services and a fixed date | Code compiles; lint and type check pass | All unit tests pass |
| Integration | REST and WebSocket API with services and database; migrations; complete API journeys | FastAPI test client; SQLite for every change, disposable PostgreSQL 16 for locks and migrations; e-mail and FCM faked | Unit tests pass | All cases pass on both databases; backend line coverage is at least 70% (NFR-14) |
| System | The complete product on staging and phones: black box flows, security, performance, load, acceptance | Docker image, Neon PostgreSQL, Expo Go on Android and iOS, test accounts | Integration tests pass; staging runs the same build | No open Critical or High defect; the criteria of Section 3 are met |

The table shows the three stages in the order they are executed. A stage starts only when its entry condition holds.

**Execution order.** For each pull request, GitHub Actions runs the lint and type checks, the backend tests, the mobile tests, and a Docker smoke test. The PostgreSQL suites run before a release, followed by staging and manual tests.

**Data reset.** Each backend test gets a new schema, so tests do not depend on each other. Fixtures create members, venues, posts, and chats. The PostgreSQL container keeps its data in memory and is removed after the run. The staging tests delete the posts they create. End-to-end tests use a frozen clock, so they do not depend on the date.

**Regression.** Every defect is first reproduced by a failing test, then fixed, and retested by someone other than the author. The complete automated suite runs again after every change; the PostgreSQL suites are repeated after changes to locks, models, or migrations.

### 2.2 Test Subjects

| Component | Subject under test | Requirements | Main risk |
|---|---|---|---|
| CMP-01 | Mobile app | FR-01–FR-31, FR-34, FR-35, NFR-08, NFR-09, NFR-13 | Screens that differ from the API or the use cases |
| CMP-02 | Authentication | FR-01–FR-04, FR-24, FR-31, NFR-01, NFR-03, NFR-15 | Unauthorized access |
| CMP-03 | Profile | FR-05, FR-25, FR-34 | Data left after an account deletion |
| CMP-04 | Activity posts, venues | FR-06–FR-08, FR-28, FR-35 | Invalid or overlapping windows |
| CMP-05 | Feed | FR-10–FR-12, NFR-06 | Hidden posts shown, slow filters |
| CMP-06 | Join requests, matches | FR-13–FR-15, FR-26, FR-27 | Two matches for one post |
| CMP-07 | Chat | FR-16, FR-17, NFR-04, NFR-07, NFR-10 | Lost messages, outsiders reading a chat |
| CMP-08 | Notifications | FR-18, FR-19 | A push failure that breaks the main action |
| CMP-09 | Moderation | FR-20–FR-23, FR-29, FR-30 | Lost evidence, sessions of suspended members |
| CMP-10 | End-of-day job | FR-09, NFR-11, NFR-12 | Wrong day deleted, missed run |
| CMP-11 | Database, migrations | All stored data | Models and schema that differ |

The table lists all components of the Design Specification with the risk that decides the depth of testing. NFR-02 and NFR-05 concern the deployed system and are tested in Section 3; NFR-14 is checked by code review, lint, and coverage.

**Not tested:** the internals of Expo, FCM, Brevo, and Neon, which are third-party services, and FR-32 and FR-33 (priority Could), which are not implemented.

### 2.3 Black Box Testing

#### 2.3.1 Equivalence Partitioning

The classes come from the rules of the Requirements Specification and the documented API limits. Each invalid class breaks exactly one rule, so a refusal has one cause.

| Input | Valid classes | Invalid classes | Boundary values | Test cases |
|---|---|---|---|---|
| E-mail (FR-01) | `name@itu.edu.tr`, any letter case | Other domain; look-alike domain or subdomain; no name part; contains a space; already registered | — | BB-001, BB-002, BB-003 |
| Password (FR-01) | 8 characters to 72 bytes with a letter and a digit | Too short; no digit; no letter; over 72 bytes | 7 / 8 characters; 72 / 73 bytes | BB-002, BB-087 |
| Display name | 1–150 characters | Empty; over 150 | 1; 150 / 151 | BB-017, BB-088 |
| Role at registration (FR-31) | Not sent | Any role sent | — | BB-089 |
| Code (FR-02, FR-24) | Latest code, under 10 minutes, fewer than 5 wrong attempts | Wrong; expired; blocked after 5 attempts; replaced by a newer code | 4 / 5 attempts; 1 second before / at 10 minutes | BB-004, BB-005, BB-075, BB-090 |
| New code request | At least 1 minute after the last; at most 5 an hour | Too early; sixth in an hour | 1 minute; 5 / 6 codes | BB-006 |
| Login (FR-03, NFR-15) | Verified account with the right password | Wrong password; unknown address; unverified; suspended; locked | 4 / 5 failures in 15 minutes | BB-008, BB-009, BB-010, BB-011, BB-013, BB-091 |
| Interests (FR-34) | 0–10 items of 1–30 characters | Over 10 items; item over 30; empty item | 10 / 11; 30 / 31 | BB-016, BB-092 |
| Category and venue (FR-06) | Library, gym, or cafeteria with a venue of that category | Unknown category; unknown venue; venue of another category | — | BB-021, BB-093 |
| Time window (FR-07) | Starts now or later and ends later on the same day | Already passed; already started; end equal to or before start; crosses midnight | 0 / 1 minute; 23:59 / 24:00 | BB-022, BB-094 |
| Overlap (FR-35) | Separate or touching windows | Overlap with an own open post | End equals the next start | BB-023, BB-095 |
| Note | 0–300 characters | Over 300 | 300 / 301 | BB-096 |
| Hour filter (FR-11) | `from` 0–23, `to` 1–24, `from` before `to` | `from` or `to` out of range; `from` equal to or after `to` | 0–1; 23–24; 18–18 | BB-031, BB-097 |
| Feed size (FR-10) | 0 posts; one page; several pages | — | 20 / 21 posts | BB-031, BB-032, BB-098 |
| Join request (FR-13) | First request to another member's open post | Own post; duplicate; post closed or deleted; blocked member | — | BB-035, BB-036, BB-037 |
| Request and chat message | 1–1,000 characters | Empty or only spaces; over 1,000; malformed frame | 0 / 1; 1,000 / 1,001 | BB-099, BB-100 |
| Cancel time (FR-27) | Before the start | At or after the start | 1 minute before / at the start | BB-083, BB-085, BB-103 |
| Report (FR-21) | Listed reason, details up to 1,000 characters | No reason; unknown reason; no target; own account; details over 1,000 | 1,000 / 1,001 | BB-060, BB-061, BB-101 |
| Suspension (FR-22) | 1 day, 7 days, permanent | Other duration; administrator as the target | — | BB-064, BB-067, BB-102 |
| Role of the user (FR-04) | Administrator | Member; no token | — | BB-064, BB-069 |
| Requests a minute (NFR-15) | 1–100 | Over 100 | 100 / 101 | BB-104 |

A slash separates the two sides of a boundary. The classes of one rule do not overlap: a password of 7 characters belongs only to "too short", and one of 8 is accepted if it also has a letter and a digit. Together they cover every value; for example, a window is in the past, already started, reversed, across midnight, or valid. Some classes that need no separate BB case, such as an own post or an administrator as the target, are tested by IT-192, IT-240, and IT-274.

#### 2.3.2 Black Box Test Cases

86 cases cover **every** main, alternative (A), and exception (E) flow of the 17 use cases in Requirements Specification Section 3.4, one case per flow. 18 further cases test the boundaries of Section 2.3.1. All other inputs are kept valid.

| ID | Use case, flow | Action or input | Expected result |
|---|---|---|---|
| BB-001 | UC-01, main | Register with a new `@itu.edu.tr` address, then enter the code | Account active; member logged in |
| BB-002 | UC-01, A1 | Register with another domain, then with a weak password | Refused; the broken rule is named |
| BB-003 | UC-01, A2 | Register with a verified address | `409 EMAIL_TAKEN`; told to log in |
| BB-004 | UC-01, A3 | Enter a wrong code five times, then the right one | Each is refused; new code required |
| BB-005 | UC-01, A4 | Enter a code older than 10 minutes | `CODE_EXPIRED`; new code offered |
| BB-006 | UC-01, A5 | Ask for a second code within a minute, or a sixth within an hour | Refused with the waiting time |
| BB-007 | UC-01, E1 | Register while the e-mail service is down | Account kept; member told to retry |
| BB-008 | UC-02, main | Log in with valid credentials; reopen the app | Home opens; session is kept |
| BB-009 | UC-02, A1 | Log in with a wrong password or unknown address | The same error for both |
| BB-010 | UC-02, A2 | Log in with an unverified account | Refused; code screen opens |
| BB-011 | UC-02, A3 | Log in with a suspended account | Refused; told until when |
| BB-012 | UC-02, A4 | Log out | This session ends; Welcome opens |
| BB-013 | UC-02, A5 | Fail five logins, then use the right password | Locked for 15 minutes; waiting time shown |
| BB-014 | UC-02, A6 | Tap Forgot password | Password reset opens |
| BB-015 | UC-02, E1 | Log in without a connection | Told to check it; address kept |
| BB-016 | UC-03, main | Change profile fields and save | New values shown, also after reopening |
| BB-017 | UC-03, A1 | Save with an empty name | Field marked; nothing saved |
| BB-018 | UC-03, A2 | Change a field, then go back | Change discarded |
| BB-019 | UC-03, A3 | Tap Delete account | UC-16 starts |
| BB-020 | UC-03, E1 | Save without a connection | Error shown; entered values kept |
| BB-021 | UC-04, main | Publish a post with a category, venue, date, and window | Open post in the own list and in others' feed |
| BB-022 | UC-04, A1 | Publish a past, reversed, or midnight-crossing window | Refused with the reason at the time fields |
| BB-023 | UC-04, A2 | Publish a window that overlaps an own open post | Refused; the overlapping post is shown |
| BB-024 | UC-04, A3 | Leave a half-filled form | Confirmation asked |
| BB-025 | UC-04, E1 | Publish without a connection | Entered details kept; can retry |
| BB-026 | UC-05, main | Edit an own open post | New details saved and shown |
| BB-027 | UC-05, A1 | Delete an own open post and confirm | Post, requests, and chats deleted |
| BB-028 | UC-05, A2 | Open a matched post, then delete it | No edit; requester notified; all deleted |
| BB-029 | UC-05, A3 | Edit to an invalid window | Refused with the reason |
| BB-030 | UC-05, E1 | Save an edit without a connection | Old version kept; owner told |
| BB-031 | UC-06, main | Filter by category, hours, and venue; load the next page | Only matching posts, newest first, no duplicates |
| BB-032 | UC-06, A1 | Choose filters that match nothing | Empty state with a suggestion |
| BB-033 | UC-06, A2 | Clear the filters | Full feed returns |
| BB-034 | UC-06, E1 | Open the feed while loading fails | Error with a retry |
| BB-035 | UC-07, main | Send a request with a message | Pending request and chat created; owner notified |
| BB-036 | UC-07, A1 | Send a second request to the same post | No duplicate; existing request shown |
| BB-037 | UC-07, A2 | Send a request to a closed or deleted post | Told that it is no longer available |
| BB-038 | UC-07, A3 | Withdraw the pending request | UC-17 A1 follows |
| BB-039 | UC-07, E1 | Send a request while push fails | Request stays valid |
| BB-040 | UC-08, main | Accept one of two requests | Match created; post closed; other declined; both notified |
| BB-041 | UC-08, A1 | Decline a request | Chat read-only; post stays open |
| BB-042 | UC-08, A2 | Open the chat before deciding | Pending chat is writable |
| BB-043 | UC-08, E1 | Accept a suspended or blocked requester | Refused with the reason; inbox reloads |
| BB-044 | UC-09, main | Exchange messages; one member is offline | Live delivery online, push offline |
| BB-045 | UC-09, A1 | Open the chat of a declined request or cancelled match | Read-only, no message field |
| BB-046 | UC-09, A2 | Block or report from the chat | UC-11 or UC-12 starts |
| BB-047 | UC-09, A3 | Cancel the match from the chat | UC-17 starts |
| BB-048 | UC-09, A4 | Keep a chat open at 23:29 | Warning shown |
| BB-049 | UC-09, A5 | Keep a chat open at 23:59 | "This activity has ended" |
| BB-050 | UC-09, E1 | Lose the connection, write, reconnect | Automatic reconnect; message sent once |
| BB-051 | UC-10, main | Tap each notification type | Inbox, request result, or chat opens |
| BB-052 | UC-10, A1 | Tap a notification while signed out | Login, then the related screen |
| BB-053 | UC-10, A2 | Tap a notification of a deleted activity | Told that it ended; Home opens |
| BB-054 | UC-10, E1 | Refuse the notification permission | No push; the app still works |
| BB-055 | UC-11, main | Block a member after a confirmation that names the effects | Posts hidden; requests, chats, and match ended |
| BB-056 | UC-11, A1 | Choose Report and block | Report saved, then block |
| BB-057 | UC-11, A2 | Cancel the confirmation | Nothing changes |
| BB-058 | UC-11, A3 | Unblock from the block list | Posts visible again; chats not restored |
| BB-059 | UC-11, E1 | Block without a connection | Told to retry; not blocked |
| BB-060 | UC-12, main | Report a member or post with a reason | Open report with its snapshot |
| BB-061 | UC-12, A1 | Send a report without a reason | Asked to choose one |
| BB-062 | UC-12, A2 | Block the member after the report | Both saved; snapshot unchanged |
| BB-063 | UC-12, E1 | Send a report without a connection | Form stays open for a retry |
| BB-064 | UC-13, main | Suspend a reported member for 7 days | Signed out; posts, requests, matches ended; snapshot deleted |
| BB-065 | UC-13, A1 | Dismiss a report | Account unchanged; snapshot deleted |
| BB-066 | UC-13, A2 | Lift a suspension | Member can log in |
| BB-067 | UC-13, A3 | Let a 1-day suspension end | Member can log in |
| BB-068 | UC-13, A4 | Give a member the administrator role in the app | Member gets the role |
| BB-069 | UC-13, E1 | Open reports as a member | `403`; screen refused |
| BB-070 | UC-14, main | Run the 23:59 job | The day's data deleted; later days and new snapshots kept |
| BB-071 | UC-14, A1 | Run the job on a day without posts | Nothing deleted |
| BB-072 | UC-14, E1 | Start the server after a missed 23:59 | Missed days deleted at start |
| BB-073 | UC-14, E2 | Let the deletion of one post fail | That post stays whole; others deleted |
| BB-074 | UC-15, main | Reset the password with a valid code | Password changed; other sessions ended; member logged in |
| BB-075 | UC-15, A1 | Use a wrong or expired reset code | Refused; blocked after five attempts |
| BB-076 | UC-15, A2 | Choose a weak new password | Rule explained; code still usable |
| BB-077 | UC-15, A3 | Ask for a code for an unknown address | Same answer; no e-mail sent |
| BB-078 | UC-15, E1 | Ask for a code while the e-mail service is down | `503 EMAIL_UNAVAILABLE` |
| BB-079 | UC-16, main | Delete the account with the password | Match cancelled; data deleted; signed out |
| BB-080 | UC-16, A1 | Delete with a wrong password | Refused; account kept |
| BB-081 | UC-16, A2 | Choose Keep my account | Nothing changes |
| BB-082 | UC-16, E1 | Let the deletion fail, then retry | No partial deletion; retry completes |
| BB-083 | UC-17, main | Cancel a match before its start | Post open again; chat read-only; other member told |
| BB-084 | UC-17, A1 | Withdraw a pending request | Request and chat deleted |
| BB-085 | UC-17, A2 | Cancel after the start | Refused with the reason |
| BB-086 | UC-17, E1 | Cancel while push fails | Cancellation stays valid |
| BB-087 | UC-01 | Passwords of 7 and 8 characters, 72 and 73 bytes | Refused, accepted, accepted, refused |
| BB-088 | UC-01 | Display names of 1, 150, and 151 characters | Accepted, accepted, refused |
| BB-089 | UC-01 | Registration with a role field | `422`; no account |
| BB-090 | UC-01 | Code after 4 wrong attempts; code one second before 10 minutes | Both accepted |
| BB-091 | UC-02 | Four failed logins, then the right password | Accepted |
| BB-092 | UC-03 | 10 and 11 interests; lengths 30 and 31 | Accepted, refused; accepted, refused |
| BB-093 | UC-04 | Unknown category; unknown venue; venue of another category | `422` for each |
| BB-094 | UC-04 | Windows of 0 and 1 minute; ends of 23:59 and 24:00 | Refused, accepted; accepted, refused |
| BB-095 | UC-04 | Window that starts when another ends | Accepted |
| BB-096 | UC-04 | Notes of 300 and 301 characters | Accepted, refused |
| BB-097 | UC-06 | Hours 0–1, 23–24, 18–18, from 24, to 0, to 25 | First two accepted, others refused |
| BB-098 | UC-06 | Feeds of 20 and 21 posts | 20 items without, then with, a next page |
| BB-099 | UC-07 | Request messages of 0, 1, 1,000, and 1,001 characters | Refused, accepted, accepted, refused |
| BB-100 | UC-09 | Chat frames that are empty, too long, or malformed | Error frame; nothing stored |
| BB-101 | UC-12 | Report details of 1,000 and 1,001 characters | Accepted, refused |
| BB-102 | UC-13 | Unknown suspension durations | `422` |
| BB-103 | UC-17 | Cancel one minute before, and exactly at, the start | Accepted, refused |
| BB-104 | All | 100th and 101st request in a minute | Accepted; `429` with `Retry-After` |

The cases are executed through the public API or the screens, without using knowledge of the code. Most are automated; the evidence for each case is in Appendix D.

### 2.4 White Box Testing

#### 2.4.1 Source Code Structure

| Component | Source | Logic that needs verification |
|---|---|---|
| CMP-01 | [mobile/src](../mobile/src): `screens`, `navigation`, `auth`, `profile`, `activities`, `joinActivity`, `chat`, `moderation`, `notifications`, `api` | `validatePost`, `filterFeed`, token renewal, chat reconnect and resend, `routeForNotification`, error mapping |
| CMP-02 | [app/auth](../app/auth): `service`, `registration`, `password_reset`, `tokens`, `passwords`, `rate_limit`, `dependencies`, `mailer`; [app/admin.py](../app/admin.py) | `check_email`, `check_password`, `check_code_limit`, `login` lock, token expiry, `RateLimiter`, `require_role`, `promote` |
| CMP-03 | [app/profiles](../app/profiles): `service`, `deletion` | Partial updates, `delete_account` with matches and open reports |
| CMP-04 | [app/activities](../app/activities): `service`, `schemas`; [venues.py](../app/routers/venues.py) | `validate_window`, `windows_overlap`, state checks |
| CMP-05 | [activities.py](../app/routers/activities.py) | Filters, block rule, cursor pages in `get_activity_feed` |
| CMP-06 | [join_requests.py](../app/routers/join_requests.py), [matches.py](../app/activities/matches.py) | State changes and row locks in accept, reject, withdraw, `cancel_locked` |
| CMP-07 | [app/chat](../app/chat): `access`, `manager`, `live`, `router`, `service` | `resolve_chat_access`, duplicate check in `save_message`, delivery and socket closing |
| CMP-08 | [app/notifications](../app/notifications): `service`, `fcm` | `send_to_user`: several devices, invalid tokens, failures |
| CMP-09 | [app/moderation](../app/moderation): `service` | Side effects of `block` and `suspend_user`, evidence life cycle |
| CMP-10 | [cleanup.py](../app/activities/cleanup.py) | `delete_expired_posts`, `next_run_at`, catch-up in `run_forever` |
| CMP-11 | [app/database](../app/database), [alembic](../alembic) | Constraints, migration chain |

The table maps the packages of the tested build to the design components and names the functions with branches, state changes, or time limits. These need white box tests; simple data classes are covered indirectly. `app/main.py` and `app/errors.py` start the application and format its errors.

#### 2.4.2 Unit Tests and Required Mocks

There are 618 unit test cases: 191 for the backend and 427 for the app. Each row below is one test file with its ID range; [Appendix A](TestSpecAppendices.md#appendix-a--unit-tests) lists **every single case** by name with its result.

**Backend** (`tests/unit`)

| Test file | IDs | Source under test | Mocks and stubs |
|---|---|---|---|
| [test_auth_security.py](../tests/unit/test_auth_security.py) | 001–016 | `passwords`, `tokens`, `config` | None |
| [test_chat_access.py](../tests/unit/test_chat_access.py) | 017–026 | `chat/access` | DB |
| [test_chat_manager.py](../tests/unit/test_chat_manager.py) | 027–032 | `chat/manager` | Fake socket |
| [test_chat_service.py](../tests/unit/test_chat_service.py) | 033–045 | `chat/service` | DB |
| [test_end_of_day_cleanup.py](../tests/unit/test_end_of_day_cleanup.py) | 046–060 | `cleanup` | DB; clock, job, and thread pool |
| [test_mailer.py](../tests/unit/test_mailer.py) | 061–067 | `auth/mailer` | HTTP call to Brevo |
| [test_notification_service.py](../tests/unit/test_notification_service.py) | 068–074 | `notifications/service` | DB; FCM sender |
| [test_pg_guard.py](../tests/unit/test_pg_guard.py) | 075–126 | `tests/pg_support` | Fake engine and process |
| [test_post_rules.py](../tests/unit/test_post_rules.py) | 127–144 | `validate_window`, `windows_overlap` | None |
| [test_rate_limit.py](../tests/unit/test_rate_limit.py) | 145–159 | `auth/rate_limit` | Fake clock |
| [test_staging_support.py](../tests/unit/test_staging_support.py) | 160–191 | `tests/staging` helpers | HTTP, sleep, and socket |

**Mobile** (`tests/unit/mobile`; sources in `mobile/src`)

| Test file | IDs | Source under test | Mocks and stubs |
|---|---|---|---|
| [AccountScreens](../tests/unit/mobile/AccountScreens.test.tsx) | 192–218 | `AccountScreens`, `AuthScreens`, `apiAuthService` | Nav; HTTP client; demo service |
| [ActivityDetailScreen](../tests/unit/mobile/ActivityDetailScreen.test.tsx) | 219–223 | `ActivityDetailScreen` | Nav |
| [ActivityFeedScreen](../tests/unit/mobile/ActivityFeedScreen.test.tsx) | 224–230 | `ActivityFeedScreen` | Nav |
| [activityService](../tests/unit/mobile/activityService.test.ts) | 231–241 | `activityService` | HTTP client |
| [apiAuthService](../tests/unit/mobile/apiAuthService.test.ts) | 242–265 | `apiAuthService` | HTTP client |
| [ApiClient](../tests/unit/mobile/ApiClient.test.ts) | 266–276 | `api/client` | HTTP adapter |
| [AppNavigator](../tests/unit/mobile/AppNavigator.test.tsx) | 277–279 | `AppNavigator` | Nav, native stack, Home, push |
| [AuthScreens](../tests/unit/mobile/AuthScreens.test.tsx) | 280–302 | `AuthScreens` | Nav; demo service |
| [AuthSession](../tests/unit/mobile/AuthSession.test.tsx) | 303–316 | `AuthContext` | Fake service; memory store |
| [authValidation](../tests/unit/mobile/authValidation.test.ts) | 317–329 | `auth/validation` | None |
| [BugFixes](../tests/unit/mobile/BugFixes.test.tsx) | 330–352 | Profile, feed, requests, search | Nav; fake services |
| [ChatApi](../tests/unit/mobile/ChatApi.test.tsx) | 353–382 | `chatService`, `ChatScreen` | Nav; fake socket and services |
| [ChatScreen](../tests/unit/mobile/ChatScreen.test.tsx) | 383–391 | `ChatScreen`, `chatRules` | Nav |
| [CreateActivityScreen](../tests/unit/mobile/CreateActivityScreen.test.tsx) | 392–400 | `CreateActivityScreen` | Nav; fixed date |
| [HomeScreen](../tests/unit/mobile/HomeScreen.test.tsx) | 401–404 | `HomeScreen` | Nav; fixed date |
| [JoinActivityApi](../tests/unit/mobile/JoinActivityApi.test.tsx) | 405–451 | `joinActivity`, feed, requests | Nav; fake backend; alerts |
| [mockAuthService](../tests/unit/mobile/mockAuthService.test.ts) | 452–463 | `mockAuthService` | Fixed codes and time |
| [ModerationApi](../tests/unit/mobile/ModerationApi.test.tsx) | 464–501 | `moderationService`, `ModerationScreens` | Nav; fake backend; alerts |
| [ModerationScreens](../tests/unit/mobile/ModerationScreens.test.tsx) | 502–515 | `ModerationScreens`, `ReportScreen` | Nav; alerts |
| [notifications](../tests/unit/mobile/notifications.test.tsx) | 516–534 | `routing`, `registration`, `hooks` | Fake Expo and sender |
| [openTab](../tests/unit/mobile/openTab.test.ts) | 535–536 | `openTab` | None (real router) |
| [OwnPostsApi](../tests/unit/mobile/OwnPostsApi.test.tsx) | 537–555 | `HomeScreen`, `CreateActivityScreen` | Nav; fake services |
| [Page](../tests/unit/mobile/Page.test.tsx) | 556–557 | `DesignSystem` | None |
| [postRules](../tests/unit/mobile/postRules.test.ts) | 558–573 | `postRules` | None |
| [ProfileScreens](../tests/unit/mobile/ProfileScreens.test.tsx) | 574–590 | `ProfileScreens`, `profileService` | Nav; HTTP client |
| [PrototypeData](../tests/unit/mobile/PrototypeData.test.tsx) | 591–592 | `PrototypeData` | None |
| [PushNotifications](../tests/unit/mobile/PushNotifications.test.tsx) | 593–594 | `PushNotifications` | Session, Expo source |
| [RequestsScreen](../tests/unit/mobile/RequestsScreen.test.tsx) | 595–602 | `RequestsScreen` | Nav |
| [ScanFindings](../tests/unit/mobile/ScanFindings.test.tsx) | 603–612 | Chat, requests, limits, push | Nav; Expo; fake services |
| [sessionStore](../tests/unit/mobile/sessionStore.test.ts) | 613–618 | `sessionStore` | Fake secure storage |

**Why these dependencies are replaced.** "DB" means a new in-memory SQLite database: it is real SQL, needs no server, and is empty for each test. "Nav" means a mock of `@react-navigation/native`: the test checks which screen is requested without running native navigation. E-mail, FCM, and Expo notifications are replaced because they are external, cost quota, and cannot fail on demand. Fake API services and HTTP clients return fixed answers and errors, so a screen or service test fails only because of its own code. A fake clock makes the time limits of minutes and days testable at once. The fake socket lets a test cut the connection at an exact moment.

**No mocks needed.** Pure functions such as `validate_window`, `validatePost`, `hash_password`, and `isItuEmail` depend only on their arguments. Functions that need the current time receive it as a parameter.

**Test infrastructure.** UNIT-075–126 and UNIT-160–191 test the helpers that protect real databases and the staging server from the test suites. They are not product code, but a fault in them could delete data.

**Integration tests.** The 422 cases use the real routers, services, and database; only e-mail and FCM are replaced. Appendix B lists every case.

| Component | Test files (`tests/integration`, `tests/e2e`) | IDs |
|---|---|---|
| CMP-02 | Admin command, authentication, login lock, password reset, registration | IT-065–077, IT-079–109, IT-214–223, IT-279–294, IT-339–379 |
| CMP-03 | Account deletion, profile | IT-001–007, IT-308–338 |
| CMP-04, CMP-05 | Posts, feed | IT-008–064 |
| CMP-06 | Join requests, match cancellation, request and chat life cycle | IT-187–213, IT-224–227, IT-380–381 |
| CMP-07 | Chat history, WebSocket chat | IT-110–173 |
| CMP-08 | Device tokens | IT-174–180 |
| CMP-09 | Moderation | IT-228–278 |
| CMP-10, CMP-11 | Application start, PostgreSQL support, migrations | IT-078, IT-295–307 |
| Several | Error format, scan findings | IT-181–186, IT-382–398 |
| All backend | End-to-end journeys on the API | IT-399–422 |

#### 2.4.3 Testing Tools

| Tool | Version | Purpose |
|---|---|---|
| Pytest, pytest-cov | 9.2.0, 7.1.0 | Backend tests, line coverage |
| FastAPI test client, HTTPX | 0.162.0, 0.28.1 | REST and WebSocket calls without a server |
| Jest, jest-expo | 30.5, 58.0 | Mobile tests, coverage |
| React Native Testing Library | 14.1 | Screen rendering and interaction |
| Ruff, TypeScript compiler | 0.17.8, 6.0 | Lint and type check |
| Docker, PostgreSQL | 28.4.0, 16.16 | Disposable database, image smoke test |
| GitHub Actions | Ubuntu runner | Automatic runs for every change |
| Locust (planned) | — | Load and performance tests |

---

## 3. Additional Tests (Plan)

These tests check the non-functional requirements. The manual procedures are in Appendix F.

### 3.1 Security Testing

| ID | Case | Tool and setup | Pass criterion |
|---|---|---|---|
| SEC-01 | Withdraw a request of another member | Pytest, two accounts | Refused; data unchanged (NFR-04) |
| SEC-02–04 | Send server-owned fields, SQL text, and an oversized chat frame | Pytest | Refused or harmless; nothing extra stored |
| SEC-05–73 | Call all 34 protected routes without a token and with a forged token | Pytest, routes read from the application | `401` for every call (NFR-03) |
| SEC-74–75 | Check the password hashing cost and the logs | Pytest | bcrypt cost 12; no password or token in the logs (NFR-01) |
| SEC-76 | Check encryption on staging | `curl`, WebSocket client | HTTP is refused or redirected; chat uses WSS (NFR-02) |
| SEC-77 | Retest the open findings of the security review of 19 December | Private procedure of the QA Lead | No Critical or High finding is open |

Expired tokens and wrong roles are tested by IT-091, IT-106, and IT-258–263.

### 3.2 Performance Testing

| ID | Case | Tool and setup | Pass criterion |
|---|---|---|---|
| PERF-01 | Load the feed with 500 open posts, without filters and with category and hour filters | Locust on staging, seeded posts, 1 user, 100 calls each | Every call takes under 1 second (NFR-06) |
| PERF-02 | Send 50 chat messages between two online members | Script with two WebSocket clients on staging | Each arrives within 2 seconds (NFR-07) |

### 3.3 Load/Stress Testing

| ID | Case | Tool and setup | Pass criterion |
|---|---|---|---|
| LOAD-01 | 100 concurrent users browse, open posts, and send requests for 10 minutes | Locust on staging; one account per user, so that the limit of 100 requests a minute is not reached | 95% of requests take at most 500 ms; under 1% errors (NFR-05) |
| LOAD-02 | Increase the users by 50 every 2 minutes, up to 300 | Same setup | The breaking point is recorded; no data is damaged, and the server recovers within 1 minute |

The error, recovery, and duration limits are team targets; the 500 ms limit comes from NFR-05. Staging uses free hosting tiers, so the run is announced to the team and stopped if the service becomes unavailable.

### 3.4 User Acceptance Testing

| ID | Case | Participants and setup | Pass criterion |
|---|---|---|---|
| UAT-01 | Publish a post, then find a suitable post | At least five İTÜ members outside the team; final app | Publishing in under 30 seconds and at most two screens; at most two filter selections (NFR-08) |
| UAT-02 | Go through all main screens | One Android and one iOS phone, Expo Go | No crash or unusable screen (NFR-13) |
| UAT-03 | Main journey: post, request, chat, accept, cancel | Two phones, staging | Both members see the same state after each step |
| UAT-04 | Trigger the four notification events | Android development build with Firebase | Each notification arrives and opens its screen (FR-18, FR-19) |
| UAT-05 | Switch the network off, write two messages, switch it on | Two phones, staging | Both messages arrive once, without user action (NFR-10) |
| UAT-06 | Compare the screens with the style guide | Team review, contrast checker | Text contrast of at least 4.5:1; every error explains what to do (NFR-09) |

The staging smoke tests STG-01–14 prepare the acceptance tests: they check health, login, the main flow, concurrent accepts, blocking, reports, registration with a real e-mail, and device tokens. They need `--run-staging` and test accounts.

---

## 4. Test Results

### 4.1 Implementation Summary and Test Coverage

**Build:** `main` at commit `fa2d741` (2026-12-23)  
**Test environment:** Windows 11, Python 3.13.14, Node.js 24.15.0, SQLite in memory, and PostgreSQL 16.16 in Docker (schema `b7d41c9e5a20`); CI on Ubuntu with Python 3.13 and Node.js 24. Data comes only from fixtures; no real member data was used.  
**Execution period and tester(s):** 2026-12-23; Enes Durukan (local runs) and GitHub Actions (CI)

| Test group | Planned | Implemented | Passed | Failed | Blocked | Not run |
|---|---:|---:|---:|---:|---:|---:|
| Integration | 422 | 422 | 422 | 0 | 0 | 0 |
| Black box | 104 | 98 | 93 | 5 | 6 | 0 |
| Unit | 618 | 618 | 618 | 0 | 0 | 0 |
| Additional tests | 101 | 96 | 89 | 0 | 0 | 12 |
| **Total** | **1,245** | **1,234** | **1,222** | **5** | **6** | **12** |

Each ID is counted once with its latest status. "Additional tests" are the 77 SEC, 14 STG, 2 PERF, 2 LOAD, and 6 UAT cases. "Blocked" means that the case is planned, but the app does not contain the function; these cases are not counted as implemented. Five additional tests are not implemented yet: SEC-77, PERF-01, PERF-02, LOAD-01, and LOAD-02. A BB case is a statement about a use case and can use a UNIT or IT case as its evidence. The groups therefore overlap in evidence, but no ID is counted twice.

**Coverage method:** line coverage with test tools.

**Tools and commands:** pytest-cov 7.1.0 with coverage.py 7.18.0, and the coverage report of Jest 30.5:

```bash
python -m pytest --cov=app --cov-report=term
cd mobile && npm test -- --coverage --watch=false
```

**Metric and scope:** line coverage of all product code in `app/` and `mobile/src/`, including files without tests. Tests, migrations, and configuration files are excluded because they are not product logic. The backend value comes from the SQLite run of the unit, integration, end-to-end, and security tests.

| Package | Covered lines | Total lines | Coverage |
|---|---:|---:|---:|
| `app/activities` | 340 | 351 | 96.9% |
| `app/auth` | 652 | 666 | 97.9% |
| `app/chat` | 379 | 404 | 93.8% |
| `app/database` | 190 | 242 | 78.5% |
| `app/moderation` | 405 | 417 | 97.1% |
| `app/notifications` | 79 | 91 | 86.8% |
| `app/profiles` | 177 | 177 | 100.0% |
| `app/routers` | 319 | 333 | 95.8% |
| `app` (top level) | 106 | 109 | 97.2% |
| **Backend total** | 2,647 | 2,790 | 94.9% |
| `mobile/src/screens` | 894 | 970 | 92.2% |
| `mobile/src/auth` | 259 | 268 | 96.6% |
| `mobile/src/joinActivity` | 264 | 269 | 98.1% |
| `mobile/src/chat` | 204 | 210 | 97.1% |
| `mobile/src/profile` | 118 | 125 | 94.4% |
| `mobile/src/notifications` | 75 | 89 | 84.3% |
| `mobile/src`, seven smaller folders | 307 | 319 | 96.2% |
| **Mobile total** | 2,121 | 2,250 | 94.3% |
| **Overall** | 4,768 | 5,040 | 94.6% |

**Code coverage = 4,768 ÷ 5,040 × 100 = 94.6%.** Both parts are above the 70% that NFR-14 requires for the backend. The lowest packages are `app/database` and `mobile/src/notifications`. The first contains the venue seed script, which runs only during deployment and in the PostgreSQL tests. The second, like `app/notifications/fcm.py`, contains calls to real push services, which are replaced in tests. The number shows which lines were executed, not that they are correct.

### 4.2 Test Execution Results

| Run ID | Test ID | Expected result | Actual result | Status | Evidence / defect ID |
|---|---|---|---|---|---|
| RUN-01 | UNIT-001–191 | All assertions hold | 191 passed | Passed | Appendix A |
| RUN-02 | UNIT-192–618 | All assertions hold | 427 passed in 30 suites | Passed | Appendix A |
| RUN-03 | IT-001–422, on SQLite | API, state, and data as specified | 404 passed; 18 need PostgreSQL and were skipped | Passed | Appendix B |
| RUN-04 | IT-001–422 without the migrations, on PostgreSQL | Same results; locks prevent double matches | 412 passed; 10 migration cases left to RUN-05 | Passed | Appendix B |
| RUN-05 | IT-297–307, migrations | Models and schema agree; all steps apply | 11 passed | Passed | Appendix B |
| RUN-06 | SEC-01–75 | Unauthorized calls are refused | 75 passed | Passed | Appendix C |
| RUN-07 | Boundary values for BB cases | Values inside the limits accepted, outside refused | 11 checks, all limits as specified | Passed | Appendix E |
| RUN-08 | Flows without a repository test, for BB cases | Input kept or data unchanged after a failure | 10 checks passed | Passed | Appendix E |
| RUN-09 | UNIT, IT, SEC, Docker smoke test, in CI | Same results as the local runs | 670 backend and 427 mobile tests passed; the image starts | Passed | [CI run](https://github.com/DurukanEnes/campus-matcher/actions/runs/51362541026) |

The table shows one row per execution. RUN-09 repeats RUN-01, 02, 03, and 06 on another platform. In CI and locally, 32 cases are skipped on SQLite: 18 were then executed in RUN-04 and RUN-05, and the other 14 are the staging tests. The next table gives the outcome of the black box cases by use case.

| Use case | BB cases | Passed | Failed | Blocked | Deviations |
|---|---|---:|---:|---:|---|
| UC-01 | BB-001–007, 087–090 | 11 | 0 | 0 | — |
| UC-02 | BB-008–015, 091 | 8 | 1 | 0 | DEF-03 |
| UC-03 | BB-016–020, 092 | 6 | 0 | 0 | — |
| UC-04 | BB-021–025, 093–096 | 7 | 1 | 1 | DEF-04, DEF-06 |
| UC-05 | BB-026–030 | 5 | 0 | 0 | — |
| UC-06 | BB-031–034, 097–098 | 6 | 0 | 0 | — |
| UC-07 | BB-035–039, 099 | 6 | 0 | 0 | — |
| UC-08 | BB-040–043 | 4 | 0 | 0 | — |
| UC-09 | BB-044–050, 100 | 5 | 0 | 3 | DEF-06, DEF-07 |
| UC-10 | BB-051–054 | 3 | 1 | 0 | DEF-02 |
| UC-11 | BB-055–059 | 3 | 1 | 1 | DEF-05, DEF-06 |
| UC-12 | BB-060–063, 101 | 5 | 0 | 0 | — |
| UC-13 | BB-064–069, 102 | 6 | 0 | 1 | DEF-07 |
| UC-14 | BB-070–073 | 4 | 0 | 0 | — |
| UC-15 | BB-074–078 | 4 | 1 | 0 | DEF-01 |
| UC-16 | BB-079–082 | 4 | 0 | 0 | — |
| UC-17 | BB-083–086, 103 | 5 | 0 | 0 | — |
| All | BB-104 | 1 | 0 | 0 | — |
| **Total** | 104 cases | 93 | 5 | 6 | |

A case is **Failed** when a result or information promised by the flow is missing. Small differences that leave the result unchanged, such as a different next screen, are Passed and noted in Appendix D (BB-053, BB-072, BB-079, BB-082).

**Failures, blockers, and retests:**

| Defect / issue ID | Affected test ID(s) | Observed problem and impact | Corrective action | Retest build / run | Current status |
|---|---|---|---|---|---|
| DEF-01 | BB-074 | After a password reset, the app returns to the login instead of signing the member in. One extra step. | Fixed: the app signs in after the reset, in [PR 72](https://github.com/DurukanEnes/campus-matcher/pull/72) | — | Pending retest |
| DEF-02 | BB-052 | A notification tapped while signed out is dropped. The member must find the screen. | Fixed: the tap opens the login and then its screen, in [PR 72](https://github.com/DurukanEnes/campus-matcher/pull/72) | — | Pending retest |
| DEF-03 | BB-011 | A suspended member is not told when the suspension ends. | Fixed: the API returns the end date and the app shows it, in [PR 72](https://github.com/DurukanEnes/campus-matcher/pull/72) | — | Pending retest |
| DEF-04 | BB-023 | The app does not show which post overlaps, although the API names it (FR-35). | Fixed: the app shows the venue and time of the other post, in [PR 72](https://github.com/DurukanEnes/campus-matcher/pull/72) | — | Pending retest |
| DEF-05 | BB-055 | The block confirmation does not say that requests and a match will end. The member can lose a match unexpectedly. | Fixed: the text names requests, match, and chats, in [PR 72](https://github.com/DurukanEnes/campus-matcher/pull/72) | — | Pending retest |
| DEF-06 | BB-024, BB-046, BB-047, BB-056 | Leave confirmation, chat actions, and "Report and block" do not exist. Other screens offer the last three separately. | Implement, or change the use cases with the customer | — | Open (blocked) |
| DEF-07 | BB-048, BB-068 | FR-33 and FR-32 are not implemented. Both have priority Could. | Accept as out of scope for v1.0.0 | — | Open (blocked) |
| E2E-D1 | IT-004, IT-401 | An account with an open report could not be deleted. | Fixed in [PR 65](https://github.com/DurukanEnes/campus-matcher/pull/65) | `fa2d741`, RUN-03, RUN-04 | Resolved |
| E2E-Q1 | IT-188 | A post could be joined after its window had ended. | Fixed in PR 65 | `fa2d741`, RUN-03, RUN-04 | Resolved |
| E2E-PG1 | IT-420 | On PostgreSQL, the push notifications after a block came in a different order. | Fixed in PR 65 | `fa2d741`, RUN-04 | Resolved |
| LOCK-1 | IT-411, IT-412 | Parallel logins could try more passwords than the lock allows. | Fixed in [PR 67](https://github.com/DurukanEnes/campus-matcher/pull/67) | `fa2d741`, RUN-04 | Resolved |

**Summary.** All 1,040 unit and integration cases pass, and the four earlier defects are closed on the tested build. 93 of 104 black box cases pass. The five failures concern guidance in the app; none loses data or opens access. Their fixes are written but not part of the tested build, so the cases stay Failed until the retest. All six blocked cases are missing functions, two of them optional.

**Limits of the conclusions.** The unit and integration tests ran on development machines and in CI; on staging only the smoke flows STG-01–14 were run. Real push delivery, network delay, and behavior under load are not proven. The mobile tests render the screens without a device, so layout and native behavior need UAT-02.

### 4.3 Additional Test Results

| Run ID | Test ID | Criterion | Observed | Status |
|---|---|---|---|---|
| RUN-06 | SEC-01–04 | Refused or harmless input | 4 passed | Passed |
| RUN-06 | SEC-05–73 | `401` on every protected route | 69 passed: 34 routes, twice each, and the check of the route list | Passed |
| RUN-06 | SEC-74–75 | bcrypt cost 12; clean logs | 2 passed | Passed |
| — | SEC-76 | HTTPS and WSS only | No recorded execution | Not run |
| — | SEC-77 | No open Critical or High finding | Retest pending after the latest fixes | Not run |
| RUN-10 | STG-01–08, STG-12–14 | Smoke flows pass on staging | 11 passed (2026-12-24, İbrahim Meral; test code at `1c1e4f8`, deployed commit not checked) | Passed |
| Manual | STG-09–11 | Report review, registration with a real e-mail code, login lock | Skipped in RUN-10; tested manually on staging by the team | Passed |
| — | PERF-01, PERF-02 | Under 1 second; within 2 seconds | Staging scripts not written yet | Not run |
| — | LOAD-01, LOAD-02 | 95% within 500 ms; recovery | Locust script not written yet | Not run |
| — | UAT-01–06 | Section 3.4 | No recorded session yet | Not run |

**Local indications.** Two local results support PERF-01 and PERF-02, but do not replace them, because they include no network and no load. The feed with 500 posts on SQLite took at most 39.4 ms without filters (95th percentile 26.6 ms) and 33.9 ms with filters (28.6 ms) in 60 calls each. IT-117 asserts that a chat message arrives in under 2 seconds, and it passed.

**Security review.** The [review of 19 December](../tests/security/SECURITY_REPORT.md) of an earlier build reported 0 Critical, 2 High, 2 Medium, and 4 Low findings, one of the High ones fixed locally at that time. Later pull requests changed the affected areas, but the report has not been updated. The findings therefore count as open until SEC-77 is done. Details are kept private because the repository is public.

**Interpretation and next steps:** The functions of the backend are well tested, and authorization works on every protected route. The build is **not yet ready for release**, because the system stage is incomplete. The team will, in this order:

1. Retest the security findings (SEC-77) and check encryption (SEC-76): İbrahim Meral and Ali Çetin.
2. Write and run the Locust tests (PERF, LOAD): Ali Çetin; test chat delivery: Mohammed Alashi.
3. Test on Android and iOS and hold the usability sessions: Enes Durukan; test push, reconnect, and style: Erinç Özarı.
4. Repeat the BB cases affected by DEF-01–05 on a build that contains PR 72; agree on DEF-06 with the customer.

These steps are planned before the code freeze on 25 December. The results will be added to Sections 4.1–4.3 in the next version, with new run IDs.
