# CampusMatcher — Design Specification: Supporting Appendices

This document supports the Design Specification (`docs/DesignSpec.md`, v1.3). It holds the API contract, the database and deployment design, and the traceability that were Appendices A–D of v1.1. Design decisions are numbered AD-01–AD-12 as in Section 2.1 of the Design Specification; v1.3 adds the production environment of WBS-11.3 (Appendices A.1, C). Section references such as "Section 3.2.10" point to the Design Specification.

---

## Appendix A — API Design

### A.1 Conventions

| Topic | Rule |
|---|---|
| Base URLs | Production: `https://campusmatcher-api.onrender.com` (planned, WBS-11.3). Staging: `https://campusmatcher-api-staging.onrender.com`. Local: `http://localhost:8000`. No version prefix; the API has one client, released together with it. |
| Format | JSON, UTF-8, `snake_case` field names. Dates `YYYY-MM-DD`, times `HH:MM[:SS]` (Istanbul), timestamps ISO 8601 with time zone. |
| Authentication | `Authorization: Bearer <access_token>` on every endpoint except `/auth/register`, `/auth/verify-email`, `/auth/resend-code`, `/auth/login`, `/auth/refresh`, `/auth/password-reset/*`, `/`, and `/health`. |
| Errors | `{"detail": {"code": "UPPER_SNAKE_CASE", "message": "Readable text."}}`. A `429` also carries `Retry-After` in seconds. |
| Status codes | `200` OK, `201` created, `204` done without body, `400` rule violated, `401` not signed in or session ended, `403` signed in but not allowed, `404` not found or not visible, `409` state conflict, `422` invalid input, `429` limit reached, `503` external service down. |
| Visibility | A resource the user may not see answers `404`, not `403`, when its existence itself is private (for example the profile of a member who blocked the viewer). |
| Documentation | FastAPI generates OpenAPI 3 from the schemas; Swagger UI at `/docs` is the reference for field-level details. |

### A.2 Authentication and Roles

| Role / state | Can use |
|---|---|
| Anonymous | Register, verify, resend code, log in, refresh, password reset, health. |
| `USER`, status `ACTIVE` | All member endpoints. |
| `ADMIN`, status `ACTIVE` | All member endpoints and `/admin/*`. |
| Status `PENDING` | Only verification. Login answers `403 EMAIL_NOT_VERIFIED`. |
| Status `SUSPENDED` | Nothing. Login answers `403 ACCOUNT_SUSPENDED`; an existing token answers `401` (signed out). A 1- or 7-day suspension ends by itself at `suspended_until`. |

### A.3 Endpoint Catalog

Auth column: **—** none, **M** member, **A** administrator. Only the most important error codes are listed; Appendix A.7 lists all codes.

#### A.3.1 Accounts and Profiles (CMP-02, CMP-03)

| Method and path | Auth | Request → response | Main errors | FR | Status |
|---|---|---|---|---|---|
| `POST /auth/register` | — | `{email, password, display_name}` → `201 {email}`; e-mails a code | `400 INVALID_EMAIL_DOMAIN`, `400 WEAK_PASSWORD`, `409 EMAIL_TAKEN`, `503 EMAIL_UNAVAILABLE` | FR-01, FR-31 | Done |
| `POST /auth/verify-email` | — | `{email, code}` → `200` token response | `400 INVALID_CODE`, `CODE_EXPIRED`, `TOO_MANY_ATTEMPTS` | FR-02 | Done |
| `POST /auth/resend-code` | — | `{email}` → `204` (same for unknown addresses) | `429 CODE_RATE_LIMITED` | FR-02 | Done |
| `POST /auth/login` | — | `{email, password}` → `200` token response | `401 INVALID_CREDENTIALS`, `403 EMAIL_NOT_VERIFIED`, `403 ACCOUNT_SUSPENDED`, `429 LOGIN_LOCKED` | FR-03, NFR-15 | Done |
| `POST /auth/refresh` | — | `{refresh_token}` → `200` new token pair (old one revoked) | `401 INVALID_REFRESH_TOKEN`, `SESSION_REVOKED` | FR-03 | Done |
| `POST /auth/logout` | — | `{refresh_token}` → `204` | — | FR-03 | Done |
| `GET /auth/me` | M | → `200 {id, email, display_name, role, account_type}` | `401` | FR-03 | Done |
| `POST /auth/password-reset/request` | — | `{email}` → `204` (same for unknown addresses) | `429 CODE_RATE_LIMITED`, `503 EMAIL_UNAVAILABLE` | FR-24 | Done |
| `POST /auth/password-reset/confirm` | — | `{email, code, new_password}` → `204`; ends all sessions | `400 INVALID_CODE`, `CODE_EXPIRED`, `TOO_MANY_ATTEMPTS`, `WEAK_PASSWORD` | FR-24 | Done |
| `DELETE /users/me` | M | `{password}` → `204`; cancels the member's matches (partners notified), deletes the account with its profile, posts, requests, and chats | `401 INVALID_CREDENTIALS`, `409 ACCOUNT_DELETION_UNAVAILABLE` (while the member is in an open report, see Appendix A.8) | FR-25 | Done |
| `GET /users/me/profile` | M | → `200 {user_id, email, display_name, faculty, department, interests, activity_preferences, updated_at}` | `401` | FR-05, FR-34 | Done |
| `PATCH /users/me/profile` | M | any of `{display_name, faculty, department, interests, activity_preferences}` → `200` profile | `400 DISPLAY_NAME_REQUIRED`, `400 UNKNOWN_CATEGORY`, `422` | FR-05, FR-34 | Done |
| `GET /users/{id}/profile` | M | → `200` public profile + `blocked_by_me` (no e-mail) | `404 USER_NOT_FOUND` (also if they blocked the viewer) | FR-14, FR-30 | Done |

**Token response:** `{access_token, refresh_token, token_type: "bearer", expires_in: 900, user: {id, email, display_name, role, account_type}}`.

**Profile rules:** at most 10 interests of at most 30 characters, duplicates removed without regard to case; `activity_preferences` is `{"categories": [...]}` with names from the category catalog.

#### A.3.2 Catalog, Posts, and Feed (CMP-04, CMP-05)

| Method and path | Auth | Request → response | Main errors | FR | Status |
|---|---|---|---|---|---|
| `GET /venues/?category=Library` | — | → `200 [{id, name, category}]`, sorted by name | `404` unknown category | FR-06 | Done |
| `POST /activities` | M | `{category, venue_id, planned_date, start_time, end_time, note?}` → `201` post | `422 UNKNOWN_CATEGORY`, `UNKNOWN_VENUE`, `VENUE_CATEGORY_MISMATCH`, `PAST_WINDOW`, `START_IN_PAST`, `INVALID_WINDOW`, `CROSSES_MIDNIGHT`; `409 OVERLAPPING_POST` | FR-06, FR-07, FR-35 | Done |
| `GET /activities/mine` | M | → `200 [post]`, by date and start time | `401` | FR-08 | Done |
| `GET /activities/{id}` | M | → `200` own post | `404 POST_NOT_FOUND` | FR-08 | Done |
| `PATCH /activities/{id}` | M | any post field → `200` post (only while OPEN) | `409 POST_NOT_OPEN`, the `422` codes above | FR-08 | Done |
| `DELETE /activities/{id}` | M | → `204`; a matched post's match is cancelled first and the requester notified, then the post is deleted with its requests and chats | `404 POST_NOT_FOUND` | FR-08, FR-28 | Done |
| `GET /activities` | M | `?category&from&to&venue&cursor` → `200 {items, next_cursor, has_more}`, 20 per page | `422 UNKNOWN_CATEGORY`, `UNKNOWN_VENUE`, `INVALID_HOUR_RANGE`, `INVALID_CURSOR` | FR-10–FR-12 | Done |

**Post:** `{id, category, venue: {id, name}, planned_date, start_time, end_time, note, status, created_at, …}`. **Feed item:** `{id, owner_id, owner_name, category, venue, planned_date, start_time, end_time, note}`; `owner_name` saves one profile request per post.

**Feed rules:** only `OPEN` posts of other members whose window has not ended; posts of members blocked in either direction are hidden; `from`/`to` are hours (0–24) applied to the start time as `[from, to)`; newest first.

**Post rules:** the window must end after it starts and by 23:59 of the planned day; a window that has already started or ended is refused; a member cannot have two open posts with overlapping windows.

#### A.3.3 Join Requests and Matches (CMP-06)

| Method and path | Auth | Request → response | Main errors | FR | Status |
|---|---|---|---|---|---|
| `POST /activities/{id}/requests` | M | `{request_message}` (1–1000 chars) → `201` request with `chat_id`; creates the chat with the message as its first entry; push `JOIN_REQUEST` to owner | `403 CANNOT_REQUEST_OWN_ACTIVITY`, `403 JOIN_REQUEST_NOT_ALLOWED` (block), `409 ACTIVITY_NOT_OPEN`, `409 REQUEST_ALREADY_EXISTS` (a pending one exists; a new request after a rejection is allowed) | FR-13, FR-16 | Done |
| `GET /activities/{id}/requests` | M (owner) | → `200 [request + chat_id, match_id + requester_profile {full_name, faculty, department}]`, newest first | `403 NOT_ACTIVITY_OWNER` | FR-14 | Done |
| `POST /requests/{id}/accept` | M (owner) | → `200 {request_id, match_id, chat_id}`; other pending requests REJECTED; push to every requester | `409 REQUEST_NOT_PENDING`, `ACTIVITY_NOT_OPEN`, `REQUESTER_NOT_ACTIVE`, `MATCH_CREATION_CONFLICT` | FR-14, FR-15, FR-16 | Done |
| `POST /requests/{id}/reject` | M (owner) | → `200 {request_id}`; push to requester | same as accept | FR-14 | Done |
| `GET /requests/sent` | M | → `200 [request + chat_id, match_id]`, newest first: the requester's requests and their status after an app restart | `401` | FR-13, FR-19 | Done |
| `DELETE /requests/{id}` | M (requester) | → `204`; a PENDING request is deleted with its chat | `404 REQUEST_NOT_FOUND` (also for others' requests), `409 REQUEST_NOT_PENDING` | FR-26 | Done |
| `POST /matches/{id}/cancel` | M (owner or requester) | → `204`; before the start time: match deleted, request CANCELLED, post OPEN, chat kept **read-only**; push `REQUEST_RESPONSE` with `status: CANCELLED` to the other member | `404 MATCH_NOT_FOUND`, `403 MATCH_FORBIDDEN`, `409 MATCH_NOT_ACTIVE`, `409 ACTIVITY_STARTED` | FR-27 | Done |

#### A.3.4 Chat — REST part (CMP-07)

| Method and path | Auth | Request → response | Main errors | FR | Status |
|---|---|---|---|---|---|
| `GET /chats/{id}` | M (participant) | → `200 {chat_id, can_write, reason_code}` | `404 CHAT_NOT_FOUND`, `403 CHAT_FORBIDDEN` | FR-16 | Done |
| `GET /chats/{id}/messages?after_id=0&limit=100` | M (participant) | → `200 [{id, chat_id, sender_id, content, client_message_id, created_at}]`, oldest first | same | FR-17, NFR-10 | Done |
| `WS /ws/chats/{id}` | first frame | see Appendix A.5 | close codes | FR-16, FR-17 | Done |

#### A.3.5 Notifications (CMP-08)

| Method and path | Auth | Request → response | FR | Status |
|---|---|---|---|---|
| `POST /notifications/device-tokens` | M | `{token, platform: ANDROID \| IOS}` → `204`; a token moves to the latest user | FR-18 | Done |
| `DELETE /notifications/device-tokens/{token}` | M | → `204`, `404` if not the user's token; called at logout | FR-18 | Done |
| `POST /notifications/test` | M | → `200 {delivered}`; sends a test push to the user's devices | — | Done (development aid; removed or limited to ADMIN at WBS-11.3) |

#### A.3.6 Safety and Moderation (CMP-09)

| Method and path | Auth | Request → response | Main errors | FR | Status |
|---|---|---|---|---|---|
| `POST /blocks` | M | `{user_id}` → `201` (`200` if it existed); pending requests between them REJECTED, their match cancelled, and their chats deleted | `400 CANNOT_BLOCK_SELF`, `404 USER_NOT_FOUND` | FR-20 | Done |
| `GET /blocks` | M | → `200 [{user_id, display_name, blocked_at}]` | — | FR-30 | Done |
| `DELETE /blocks/{user_id}` | M | → `204` (also if there was no block) | — | FR-30 | Done |
| `POST /reports` | M | `{reported_user_id \| post_id, reason, details?}` → `201 {id, status}` | `400 CANNOT_REPORT_SELF`, `400 POST_OWNER_MISMATCH`, `404 USER_NOT_FOUND`, `POST_NOT_FOUND` | FR-21, FR-29 | Done |
| `GET /admin/reports?status=open\|handled\|all` | A | → `200 [report]`, open ones oldest first | `403 FORBIDDEN` | FR-22 | Done |
| `GET /admin/reports/{id}` | A | → `200` report + reported member + post + earlier reports + `evidence` (while the report is open and under 7 days old) | `404 REPORT_NOT_FOUND` | FR-22, FR-29 | Done |
| `POST /admin/reports/{id}/dismiss` | A | → `200` report (DISMISSED) | `409 REPORT_ALREADY_HANDLED` | FR-22 | Done |
| `POST /admin/reports/{id}/suspend` | A | `{duration: 1_DAY \| 7_DAYS \| PERMANENT}` → `200` report (RESOLVED) | `400 CANNOT_SUSPEND_ADMIN`, `409 REPORT_ALREADY_HANDLED` | FR-22, FR-23 | Done |
| `POST /admin/users/{id}/suspend` | A | `{duration}` → `200 {user_id, status, suspended_until}` | `400 CANNOT_SUSPEND_ADMIN` | FR-22, FR-23 | Done |
| `POST /admin/users/{id}/lift-suspension` | A | → `200 {user_id, status, suspended_until: null}` | `409 NOT_SUSPENDED` | FR-22 | Done |
| `POST /admin/users/{id}/promote` | A | → `200 {user_id, role: ADMIN}` | `409 NOT_VERIFIED` | FR-32 | Planned, Could (8.3) |

Report reasons: `HARASSMENT`, `SPAM`, `INAPPROPRIATE_BEHAVIOR`, `OTHER`. Suspension signs the member out (all sessions revoked), cancels their matches (partners notified), and deletes their open posts and the pending requests they sent (FR-23). A report saves its evidence once, when it is submitted.

#### A.3.7 Operations

| Method and path | Auth | Response | Use |
|---|---|---|---|
| `GET /health` | — | `200 {"status": "ok"}` | Render and Docker health checks (Appendix C) |
| `GET /` | — | `200 {"message": …}` | Smoke test |

### A.4 Behavior Without Own Endpoints

#### A.4.1 Login Lock and Rate Limit (NFR-15, WBS-2.4)

- **Login lock (done):** every failed login is stored in the table `login_failures (email, created_at)`. With 5 failures for an address in the last 15 minutes, `POST /auth/login` answers `429 LOGIN_LOCKED` with `Retry-After` until 15 minutes after the fifth failure, even with the right password. A successful login or a password reset deletes the address's rows. Rows are kept per address, not per account, so unknown addresses are locked the same way and the answer reveals nothing. The table is emptied of rows older than one day by the 23:59 run.
- **Request limit (done):** a middleware counts requests per client (user ID from the token, otherwise IP address from the proxy header) in a sliding one-minute window. Over 100 requests a minute answer `429 RATE_LIMITED` with `Retry-After`. The counter lives in memory, which is correct because there is one instance (AD-06); `/health` and WebSocket traffic are not counted. The limit can be changed with `RATE_LIMIT_PER_MINUTE`.

#### A.4.2 First Administrator (FR-31, WBS-8.3, planned)

A server command run once at deployment promotes a verified account: `python -m app.admin promote <email>`. It is run from a developer machine with the environment's `DATABASE_URL` (Appendix C.4), refuses unknown, unverified, or suspended accounts, and prints the result. There is no API for the first promotion.

### A.5 WebSocket Chat Protocol (WBS-6.1)

All frames are JSON text frames on `WSS /ws/chats/{chat_id}`. The message sequence is shown in Section 3.2.10 (UC-09).

| Rule | Design |
|---|---|
| Authentication | First frame `{"type":"auth","token":"<access JWT>"}` within 10 s, else close `4401`. The URL holds no token. Success: `{"type":"auth_ok"}`. |
| Access | Re-checked on connect and before every message. Not a participant, account not active, or a block: close `4403`. Chat missing: close `4404`. Writable while the request is PENDING on an OPEN post or ACCEPTED on a MATCHED post; after a rejection or a cancelled match, or when the partner's account is not active, the chat is **read-only** (`error` frame `CHAT_READ_ONLY`) and keeps its history until 23:59. |
| Sending | `{"type":"message","client_message_id":"c-1","content":"…"}` → sender gets `{"type":"ack","duplicate":false,"message":{…}}`; partner gets `{"type":"message","message":{…}}`. |
| Reliability (NFR-10) | The client keeps each message until its `ack`. After a reconnect it resends unacknowledged messages with the same `client_message_id`; the unique constraint stores each one once and answers `duplicate: true`. Missed messages are read with `GET /chats/{id}/messages?after_id=<last id>`. |
| Limits | Message 1–1000 characters after trimming; frame at most 8192 characters. Invalid frames get `{"type":"error","code":"INVALID_FRAME" \| "INVALID_MESSAGE"}`, and the socket stays open. |
| End of activity (FR-16) | When the 23:59 run deletes the post, open sockets receive `{"type":"activity_ended"}` and are closed with `4410`. The app shows "This activity has ended". |
| Delivery time (NFR-07) | A message is pushed to the partner's open sockets right after it is stored; no polling. |

### A.6 Push Notification Payloads (FR-18, FR-19)

| `type` | Sent when | To | `data` |
|---|---|---|---|
| `JOIN_REQUEST` | A request is created | Post owner | `activity_id`, `request_id`, `chat_id` |
| `REQUEST_RESPONSE` | Request accepted, rejected, or the match cancelled (by a member, a block, a suspension, or an account deletion) | Requester (or the other member) | `activity_id`, `request_id`, `chat_id`, `status` = `ACCEPTED` \| `REJECTED` \| `CANCELLED` |
| `MESSAGE` | A chat message is not delivered live | Partner | `chat_id` |

A block is never named in a notification: the blocked member sees an ordinary rejection or cancellation (FR-20). Invalid device tokens reported by FCM are deleted.

### A.7 Error Codes

| Area | Codes |
|---|---|
| Token (`401`) | `NOT_AUTHENTICATED`, `TOKEN_EXPIRED`, `INVALID_TOKEN`, `INVALID_REFRESH_TOKEN`, `SESSION_REVOKED`, `ACCOUNT_SUSPENDED` |
| Account | `INVALID_CREDENTIALS`, `EMAIL_NOT_VERIFIED`, `INVALID_EMAIL_DOMAIN`, `WEAK_PASSWORD`, `EMAIL_TAKEN`, `INVALID_CODE`, `CODE_EXPIRED`, `TOO_MANY_ATTEMPTS`, `CODE_RATE_LIMITED`, `EMAIL_UNAVAILABLE`, `LOGIN_LOCKED`, `RATE_LIMITED` |
| Role | `FORBIDDEN` |
| Account deletion | `ACCOUNT_DELETION_UNAVAILABLE` |
| Profile | `DISPLAY_NAME_REQUIRED`, `UNKNOWN_CATEGORY`, `USER_NOT_FOUND` |
| Posts and feed | `POST_NOT_FOUND`, `POST_NOT_OPEN`, `UNKNOWN_CATEGORY`, `UNKNOWN_VENUE`, `VENUE_CATEGORY_MISMATCH`, `PAST_WINDOW`, `START_IN_PAST`, `INVALID_WINDOW`, `CROSSES_MIDNIGHT`, `OVERLAPPING_POST`, `INVALID_HOUR_RANGE`, `INVALID_CURSOR` |
| Requests | `ACTIVITY_NOT_FOUND`, `REQUEST_NOT_FOUND`, `CANNOT_REQUEST_OWN_ACTIVITY`, `JOIN_REQUEST_NOT_ALLOWED`, `ACTIVITY_NOT_OPEN`, `REQUEST_ALREADY_EXISTS`, `NOT_ACTIVITY_OWNER`, `REQUEST_NOT_PENDING`, `REQUESTER_NOT_ACTIVE`, `MATCH_CREATION_CONFLICT`, `MATCH_NOT_FOUND`, `MATCH_FORBIDDEN`, `MATCH_NOT_ACTIVE`, `ACTIVITY_STARTED` |
| Chat | `CHAT_NOT_FOUND`, `CHAT_FORBIDDEN`, `CHAT_READ_ONLY`, `INVALID_FRAME`, `INVALID_MESSAGE` |
| Moderation | `CANNOT_BLOCK_SELF`, `CANNOT_REPORT_SELF`, `POST_OWNER_MISMATCH`, `REPORT_NOT_FOUND`, `REPORT_ALREADY_HANDLED`, `CANNOT_SUSPEND_ADMIN`, `NOT_SUSPENDED` |

### A.8 Known Deviations to Fix

These were found while writing this document. They are small and are fixed in WBS-10.3 (bug fixing) unless noted.

| # | Deviation | Fix |
|---|---|---|
| X1 | Body validation errors from FastAPI (`422`) use its default list form `{"detail": [ … ]}`, not the error body of Appendix A.1. | Add one exception handler that answers `422 VALIDATION_ERROR` with the first problem as the message. |
| X2 | `GET /venues/` answers an unknown category with `404` and a plain-text `detail`; the feed answers the same case with `422 UNKNOWN_CATEGORY`. | Use `422 UNKNOWN_CATEGORY` in the standard body; accept the path without the trailing slash. |
| X3 | `DELETE /notifications/device-tokens/{token}` answers `404` with a plain-text `detail`. | Use `404 DEVICE_TOKEN_NOT_FOUND` in the standard body. |
| X4 | A missing post is `POST_NOT_FOUND` in the post endpoints and `ACTIVITY_NOT_FOUND` in the request endpoints. | Keep both (the app already uses them); document as synonyms. |
| X5 | `/notifications/test` is open to every member. | Limit to administrators or remove before the `v1.0.0` release (WBS-11.3). |
| X6 | `DELETE /users/me` refuses a member who is in an open report, because `reports` rows are deleted with either user (cascade) and the report would be lost. | Keep reports and their evidence when a user is deleted (for example `ON DELETE SET NULL` on the user columns), then remove the refusal. |

---

## Appendix B — Database Design

### B.1 Overview

The database is PostgreSQL 16 (Docker locally, Neon in staging and production). The schema is defined by the SQLAlchemy 2 models in `app/database/models/` (CMP-11, Section 3.1.11) and created only through Alembic migrations. Primary keys are auto-increment integers, timestamps are `timestamptz` set by the server, status columns are strings restricted by `CHECK` constraints, and free-form lists use `JSONB`.

### B.2 Entity–Relationship Model

```mermaid
erDiagram
  USERS ||--|| USER_PROFILES : has
  USERS ||--o{ AUTH_SESSIONS : "signs in"
  USERS ||--o{ PUSH_TOKENS : registers
  USERS ||--o{ ACTIVITY_POSTS : owns
  USERS ||--o{ JOIN_REQUESTS : sends
  USERS ||--o{ MESSAGES : writes
  USERS ||--o{ BLOCKS : "blocks / is blocked"
  USERS ||--o{ REPORTS : "reports / is reported / reviews"
  CATEGORIES ||--o{ VENUES : groups
  CATEGORIES ||--o{ ACTIVITY_POSTS : classifies
  VENUES ||--o{ ACTIVITY_POSTS : "takes place at"
  ACTIVITY_POSTS ||--o{ JOIN_REQUESTS : receives
  ACTIVITY_POSTS ||--o| MATCHES : "results in"
  JOIN_REQUESTS ||--o| MATCHES : "accepted as"
  JOIN_REQUESTS ||--|| CHATS : opens
  CHATS ||--o{ MESSAGES : contains
  ACTIVITY_POSTS ||--o{ REPORTS : "reported post"
  EMAIL_VERIFICATIONS }o..|| USERS : "by e-mail"
  LOGIN_FAILURES }o..o| USERS : "by e-mail"
```

The attributes of every entity are shown in Section 3.1.11 and in Requirements Analysis Section 5.1. This appendix adds what the design fixed afterwards.

### B.3 Tables, Constraints, and Indexes

| Table | Key constraints and indexes | Delete rule |
|---|---|---|
| `users` | unique `email` (stored lower case); `CHECK` on `role` (USER, ADMIN), `status` (PENDING, ACTIVE, SUSPENDED), `account_type`; **`suspended_until`** (timestamptz, NULL = permanent or not suspended) | Account deletion cascades to every owned row; it is refused while the member is in an open report (Appendix A.8, X6). |
| `user_profiles` | PK = FK `user_id`; `interests` and `activity_preferences` JSONB | Cascade with the user. |
| `email_verifications` | `attempts_count ≥ 0`; `otp_hash` is HMAC-SHA256 (64 hex) | Keyed by e-mail, no FK; rows older than one day are removed by the 23:59 run. |
| `auth_sessions` | unique `refresh_token_hash`; index on `user_id` | Cascade with the user; rows expired or revoked more than one day ago are removed by the 23:59 run. |
| `push_tokens` | unique `token`; `platform` ANDROID / IOS | Cascade with the user. |
| `categories`, `venues` | unique names; `venues.category_id` FK | `RESTRICT`: a used venue cannot be deleted. Filled by the seed script (Appendix B.5). |
| `activity_posts` | `CHECK start_time < end_time`; `status` OPEN / MATCHED / CLOSED; planned index on (`status`, `planned_date`, `created_at`) for the feed if the load test of NFR-06 needs it (WBS-10.3) | Deleted at 23:59 of `planned_date`; cascades to requests, match, chat, messages. |
| `join_requests` | partial unique index (`activity_id`, `requester_id`) `WHERE status = 'PENDING'`, so a member may ask again after a rejection; `status` PENDING / ACCEPTED / REJECTED / CANCELLED | Cascade with the post. |
| `matches` | unique `activity_id`; unique `join_request_id` | Cascade with the post or request. |
| `chats` | unique FK `join_request_id` (was `match_id` before #48) | Cascade with the request; deleted on withdrawal and block. |
| `messages` | index on (`chat_id`, `id`); **`client_message_id`** (≤ 64) with unique (`chat_id`, `sender_id`, `client_message_id`) | Cascade with the chat. |
| `blocks` | composite PK (`blocker_id`, `blocked_id`); `CHECK blocker_id <> blocked_id` | Cascade with either user. |
| `reports` | `CHECK reporter_id <> reported_user_id`; `reason`, `status` checks; **`reported_post_id`** FK to `activity_posts`; **`evidence`** JSONB, NULL when there is none (WBS-4.4) | **`ON DELETE SET NULL`**: the report survives the 23:59 deletion of its post. |
| `login_failures` | index on (`email`, `created_at`) (WBS-2.4) | Rows older than one day removed at 23:59. |

**Integrity rules enforced by constraints** (so a race between two requests cannot break them): one pending request per member and post, one match per post, one match per request, one chat per request, one stored copy of each resent chat message. **Rules enforced in the service with row locks:** the owner never requests their own post, one accept wins (AD-08), at most 5 attempts per code (single `UPDATE … WHERE attempts_count < 5`).

### B.4 Data Lifecycle

| Data | Created | Deleted |
|---|---|---|
| Post, its requests, match, chats, messages | Request and chat when the request is sent; match on accept | **23:59 of the planned day** by the scheduler (FR-09), one transaction per post, so one failure does not stop the rest; or earlier by the owner (FR-08, FR-28), withdrawal (FR-26), block (FR-20), suspension (FR-23), or account deletion (FR-25). A cancelled match (FR-27) deletes only the match; the request stays CANCELLED and its chat read-only until 23:59. |
| Report | When a member reports | Kept after the post is gone (`reported_post_id` becomes NULL). |
| Report evidence (FR-29) | When the report is created (WBS-4.4): a JSON copy of the reported post, the reported member's profile, and the chat messages between the two members, stored in the `reports.evidence` JSONB column. It is kept apart from `details`, which holds only the reporter's own text; this replaces the "evidence in `details`" note of Requirements Analysis Section 5.1. | Set to NULL when the report is RESOLVED or DISMISSED, or by the 23:59 run 7 days after creation (NFR-12). |
| Auth session | Login or verification | Logout, refresh (replaced), password reset, suspension; rows expired or revoked for more than a day are removed by the 23:59 run. |
| Verification code | Register, resend, reset request | Only the latest per address counts; rows older than one day removed by the 23:59 run. |
| Login failure | Failed login | Successful login or password reset of the address; rows older than one day removed by the 23:59 run. |

```mermaid
flowchart LR
  T["23:59 Istanbul<br/>(or server start: catch-up)"] --> Q["SELECT posts with<br/>planned_date ≤ day"]
  Q --> L{"for each post"}
  L --> D["DELETE post<br/>(cascade: requests, match,<br/>chat, messages)"]
  D --> C["COMMIT, notify open<br/>chat sockets: activity_ended"]
  D -- error --> R["ROLLBACK, log,<br/>next run retries"]
  L --> E["Expired report evidence,<br/>old codes, sessions, and failures"]
```

### B.5 Migrations and Seed Data

- Alembic owns the schema; nobody changes tables by hand. Current chain on `main`: `a7f1c252278a` (initial schema) → `c06ba3508c86` (venue–category link) → `c41e9b2d7a10` (auth sessions) → `d3a9f61b2e47` (suspension end, reported post), and in parallel `c41e9b2d7a10` → `d52b8e14f6a3` (message `client_message_id`); the merge revision `75287000ae49` joins the two branches. After it the chain is linear: `e8b4a7c93d51` (#46, `reports.evidence`) → `e1302a7d9c41` (#48, chats belong to join requests; partial unique index on pending requests) → `9e0f96d3d2f9` (#54, `login_failures`), the single head.
- Every migration must have a working `downgrade` (exception: `e1302a7d9c41` cannot be undone without losing request chats, so a Neon branch was created as a backup before it was applied) and must be **backward compatible with the code that is still running** during a deploy: add nullable columns first, fill them, then tighten constraints in a later migration.
- The category and venue catalog is seed data in `app/database/seed/catalog.py`. The script is idempotent (it adds only missing rows) and is run once per environment after the migrations with `python -m app.database.seed.catalog`, so every environment has the same İTÜ venue list. The catalog also holds the categories Building and Shop for later use; posts accept only Library, Gym, and Cafeteria (FR-06).
- Alembic reads `DATABASE_URL` and rewrites `postgresql://` to the psycopg 3 driver, like the application.

### B.6 Test Database

Automated tests use an in-memory SQLite database built from the same models. `JSONB` is compiled as `JSON` and PostgreSQL-only server defaults are removed for SQLite. Row locks (`FOR UPDATE`) are ignored by SQLite, so locking behavior is verified on PostgreSQL in the staging end-to-end run (WBS-10.2b).

---

## Appendix C — Deployment Design

### C.1 Environments

| Environment | Backend runs on | Database | E-mail | Push | Deployed by | Used for |
|---|---|---|---|---|---|---|
| Local | `docker compose up` (API + Postgres 16 containers) | Postgres container, volume `pgdata` | `console`: codes in the API log | Optional (needs credentials) | Developer | Development, manual tests |
| CI | GitHub Actions `ubuntu-latest` | SQLite in memory (tests); none for the image check | Fake (tests) | Fake (tests) | Every PR and push to `main` | Lint, tests, image build |
| Staging | Render web service `campusmatcher-api-staging` (free plan, Frankfurt) | Neon PostgreSQL, staging branch | `brevo` | FCM | Automatically from `main` after CI passes | Integration and end-to-end tests (WBS-10.2b), performance tests (WBS-10.3) |
| Production (planned, WBS-11.3) | Render web service `campusmatcher-api` (free plan, Frankfurt) | Neon PostgreSQL, production branch | `brevo` | FCM | Manually, only release tags (`v1.0.0`, `v1.0.1`, …) | The release and the final demo |

**Production.** Production is a second service in `render.yaml` with the same Docker image, automatic deploys turned off (`autoDeployTrigger: off`), and its own Neon branch and secrets. It runs only tagged releases, so later merges and test data on staging never reach the demo; nothing in the code depends on the environment except `ENVIRONMENT`.

The **mobile app** is not published to the stores (Won't). It runs in Expo Go; `EXPO_PUBLIC_API_URL` in `mobile/.env.local` selects the backend, and without it the app runs in demo mode. For the final demo it points at the production URL; restart Expo with a cleared cache (`npx expo start -c`) after changing it, because `EXPO_PUBLIC_` values are built into the bundle.

### C.2 Deployment Diagram

```mermaid
flowchart TB
  subgraph Dev["Developer machine"]
    GIT["git push (branch)"]
    MIG["alembic upgrade head<br/>seed, admin command"]
    DC["docker compose:<br/>api + postgres:16"]
  end
  subgraph GH["GitHub"]
    PR["Pull request<br/>+ 1 approval"]
    CI["Actions CI:<br/>mobile | backend | docker"]
    MAIN["main<br/>(tag v1.0.0 at release)"]
    WAKE["Scheduled workflow<br/>23:40 and 23:50"]
  end
  subgraph RND["Render (Frankfurt, free)"]
    STG["campusmatcher-api-staging<br/>Docker image, 1 instance<br/>TLS, /health check"]
    PRD["campusmatcher-api (production)<br/>same image, 1 instance<br/>manual deploy of tags"]
  end
  subgraph NEON["Neon"]
    NS[("staging branch")]
    NP[("production branch")]
  end
  PHONE["Expo Go on Android / iOS"]
  EXT["Brevo, FCM"]

  GIT --> PR --> CI --> MAIN
  MAIN -- "checks pass + backend files changed" --> STG
  MAIN -- "tag v1.0.x, manual deploy" --> PRD
  WAKE -. "GET /health" .-> PRD
  MIG -. "DATABASE_URL" .-> NS
  MIG -. "DATABASE_URL" .-> NP
  STG --> NS
  PRD --> NP
  STG --> EXT
  PRD --> EXT
  PHONE -- "HTTPS / WSS" --> PRD
  PHONE -. "tests" .-> STG
```

### C.3 Container Image

One `Dockerfile` builds the image for every environment.

| Property | Design |
|---|---|
| Base | `python:3.13-slim` |
| Layers | `requirements.txt` is installed before the code is copied, so a code-only change reuses the dependency layer. |
| Contents | Only `requirements.txt` and `app/` are copied; tests, docs, the mobile app, and secrets (`.env`) are excluded by `.dockerignore`. Alembic is not in the image, which keeps it small and keeps migrations a deliberate, separate step. |
| User | Non-root `appuser` (UID 10001). |
| Start | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`; Render sets `PORT`, 8000 is the local default. |
| Health | `HEALTHCHECK` calls `/health` every 30 s; Render uses the same path to decide whether a deploy is live. |
| Start-up without secrets | Settings are read when used, not at import, so the image starts (and passes the CI health check) without `JWT_SECRET` or a database. |

### C.4 Delivery Pipeline

```mermaid
flowchart LR
  B["Branch<br/>feature/…, docs/…"] --> P["Pull request"]
  P --> C1["mobile: tsc + Jest"]
  P --> C2["backend: Ruff + pytest"]
  C2 --> C3["docker: build image,<br/>run, GET /health"]
  C1 & C3 --> R["Review: ≥ 1 teammate"]
  R --> M["Merge into main"]
  M --> CI2["CI again on main"]
  CI2 -- "pass, backend paths changed" --> D["Render builds image<br/>and deploys staging"]
  M -. "migration in the PR" .-> A["Developer runs<br/>alembic upgrade head<br/>on Neon staging"]
```

1. **Branch and pull request.** Every change is made on its own branch and reaches `main` only through a pull request approved by at least one teammate; nobody pushes to `main` directly.
2. **CI** (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`: the mobile job (Node 24, `npm ci`, TypeScript check, Jest), the backend job (Python 3.13, Ruff, pytest), and the Docker job (build the image, start it, and wait up to 20 s for `/health`). The Docker job runs only after the backend job passes. Runs of the same branch cancel older ones.
3. **Deploy.** `render.yaml` describes the staging service as code. Render deploys a commit on `main` only after its checks pass (`autoDeployTrigger: checksPass`), and only when backend files changed (`buildFilter`: `app/**`, `requirements.txt`, `Dockerfile`, `.dockerignore`), so mobile and documentation PRs do not restart the server. If the new instance does not answer `/health`, Render keeps the old one.
4. **Migrations.** Render's free plan has no pre-deploy command, so the developer who merged a PR with a migration runs `alembic upgrade head` against the staging database from their machine right after the merge, then checks `alembic current` and `alembic check`. Because migrations are backward compatible (Appendix B.5), it does not matter whether the new code or the migration comes first.
5. **Release to production** (WBS-11.3). When the Test Specification run passes on staging, `main` is tagged `v1.0.0`. Then, in order:
   1. run `alembic upgrade head` and the seed script against the production database;
   2. deploy the tagged commit to the production service from the Render dashboard and check `/health`;
   3. promote the first administrator with the server command (Appendix A.4.2) and prepare the demo accounts and posts.

   Merges to `main` continue to reach only staging. A fix after the release is tagged `v1.0.1`, tested on staging, and deployed to production in the same way.

### C.5 Configuration and Secrets

Configuration comes only from environment variables (twelve-factor style). The local `.env` file is ignored by Git; `render.yaml` lists the variables but holds no secret values (`sync: false` means "set in the dashboard").

| Variable | Local (compose) | Staging | Secret | Used by |
|---|---|---|---|---|
| `DATABASE_URL` | compose Postgres | Neon connection string (TLS) | Yes | App, Alembic |
| `JWT_SECRET` | fixed development value | generated once by Render (`generateValue`), ≥ 32 characters | Yes | Tokens, code hashes |
| `EMAIL_BACKEND` | `console` | `brevo` | No | Mailer |
| `BREVO_API_KEY`, `EMAIL_SENDER` | not set | dashboard | Key: yes | Mailer |
| `FIREBASE_CREDENTIALS_JSON` | optional | dashboard (service-account JSON) | Yes | FCM sender |
| `ENVIRONMENT` | `local` | `staging` | No | Logs |
| `BCRYPT_ROUNDS` | default 12 | default 12 | No | Lowered only in tests |
| `PORT` | 8000 | set by Render | No | Uvicorn |
| `EXPO_PUBLIC_API_URL` (app) | `http://<computer IP>:8000` | service URL | No | Mobile API client |

Production uses the same variables with its own values: its own Neon connection string, its own generated `JWT_SECRET`, and `ENVIRONMENT=production`, so a staging token or code is never valid in production.

**Rules:** secrets are never printed in logs or CI output; a leaked secret is rotated in the dashboard (rotating `JWT_SECRET` signs every member out and invalidates open codes, which is acceptable); developers who run migrations against Neon set `DATABASE_URL` explicitly for the target environment, because the application's `.env` loader does not override a variable that is already set.

### C.6 External Services

| Service | Use | Failure behavior | Notes |
|---|---|---|---|
| Neon PostgreSQL | Main database: one branch of the Neon project per environment (staging, production) | The API answers `500` for database calls; `/health` stays up; `pool_pre_ping` replaces dropped connections after Neon scales to zero. | A Neon branch gives a cheap copy of the database for rehearsing a risky migration. |
| Brevo HTTP API | Verification and reset codes (10-second timeout) | `503 EMAIL_UNAVAILABLE`; the account is kept and a new code can be requested (UC-01 E1); a failed send does not count against the code limits. | **Risk R-01:** the sender is a personal address, not an own domain authenticated in Brevo, so receiving servers may treat the e-mail as suspicious. In the staging tests the codes reached İTÜ mailboxes; one İTÜ mailbox did not receive them although Brevo reported them as delivered, which points to filtering on the receiving side. Mitigation: "Resend code" and a check of the spam or quarantine folder; for a lasting fix, a sender on an own domain with SPF, DKIM, and DMARC records in Brevo. |
| Firebase Cloud Messaging | Push notifications | Logged and ignored (best effort); invalid tokens deleted. | Service-account JSON only in the host's environment. |

### C.7 Operations

| Topic | Design |
|---|---|
| Single instance | The scheduler (AD-05), chat connections (AD-06), and the rate limiter keep state in the process, so each environment runs **exactly one** instance. This is also the free plan's limit. |
| Sleeping free instance | Render's free plan stops an idle service after about 15 minutes; the first request then waits for a cold start (up to about a minute). A sleeping service misses the 23:59 run; the catch-up at start deletes the posts later, and the feed already hides ended windows. A scheduled wake-up call prevents this (Appendix C.8). |
| Health and monitoring | `/health` for Render and Docker; application logs (Uvicorn access log and module loggers, including the result of each 23:59 run) in the Render dashboard. Errors of external services are logged with the status code only, never with secrets. |
| Backups and restore | Neon's point-in-time restore for the staging and production branches; before a risky migration a Neon branch is created as a snapshot. |
| Rollback | Code: redeploy the previous successful deploy in Render (or revert the PR); production goes back to the previous tag. Schema: `alembic downgrade -1`; for a migration without a downgrade, restore the Neon backup branch made before it. |
| Time zone | The containers run in UTC; all business times are computed in Istanbul time in code, so the host time zone does not matter. |

### C.8 Wake-up Before the 23:59 Run

The 23:59 deletion runs inside the backend process (AD-05), but a free Render service that has been idle for about 15 minutes is asleep at that time. Asleep, it deletes the day's posts only at the next start, so the day's data may stay overnight (NFR-12). To keep the service awake for the run, a scheduled GitHub Actions workflow (`.github/workflows/wake-before-cleanup.yml`, planned for WBS-11.3) calls `/health`:

| Property | Design |
|---|---|
| Schedule | `cron: "40,50 20 * * *"` (UTC), that is 23:40 and 23:50 Istanbul. Each call keeps the service awake for about 15 more minutes, so it is awake at 23:59. Two calls cover a delayed or skipped run, because GitHub can start scheduled workflows several minutes late. |
| Target | The production `/health` URL, kept as a repository variable; staging may miss a run, because it holds only test data. |
| Call | `curl --fail --retry 3 --max-time 90`, because a cold start can take up to about a minute. A failed call marks the run red, which is visible in the Actions tab. |
| Security | Only a `GET` to a public endpoint; no secret and no write permission (`permissions: {}`). |
| Fallback | If both calls fail, the catch-up at the next start still deletes the posts (NFR-11), and the feed already hides ended windows. |
| Cost | About 20 extra instance minutes a day, well inside the free hours. |

GitHub runs scheduled workflows only from the default branch, so the workflow takes effect when its PR is merged into `main`.

### C.9 Deployment Requirements Coverage

| Requirement | Deployment measure |
|---|---|
| NFR-02 (HTTPS/WSS) | TLS terminated by Render; the app uses `https://` and `wss://` URLs. |
| NFR-05, NFR-06 (performance) | Measured on staging, which runs the same image and plan as production (WBS-10.3). |
| NFR-11, NFR-12 (missed run, no data after the day) | Catch-up at start; wake-up calls at 23:40 and 23:50 (Appendix C.8). |
| NFR-14 (maintainability) | CI on every PR; review before merge; Ruff rules shared in the repository; coverage reported by the Test Strategy setup. |
| FR-31 (first administrator) | Server command at the production deployment, no API. |

---

## Appendix D — Traceability: Requirements to Design

| FR | Component(s) | Endpoint(s) / class | Data | Use case(s) | Status |
|---|---|---|---|---|---|
| FR-01, FR-02 | CMP-02 | `/auth/register`, `/auth/verify-email`, `/auth/resend-code`; `RegistrationService`, `Mailer` | `users`, `user_profiles`, `email_verifications` | UC-01 | Done |
| FR-03, FR-04 | CMP-02, CMP-01 | `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`; `CurrentUser`, `AdminUser` | `auth_sessions` | UC-02 | Done |
| FR-05, FR-34 | CMP-03 | `/users/me/profile`, `/users/{id}/profile`; `ProfileService` | `user_profiles` | UC-03 | Done |
| FR-06, FR-07, FR-35 | CMP-04 | `/venues/`, `POST /activities`; `ActivityService.validate_window` | `categories`, `venues`, `activity_posts` | UC-04 | Done |
| FR-08 | CMP-04 | `/activities/mine`, `/activities/{id}` | `activity_posts` | UC-05 | Done |
| FR-09 | CMP-10 | `Cleanup.run_forever`, `run_once` | all activity tables | UC-14 | Done |
| FR-10–FR-12 | CMP-05 | `GET /activities`; `FeedRouter` | `activity_posts`, `blocks` | UC-06 | Done |
| FR-13–FR-15 | CMP-06 | `/activities/{id}/requests`, `/requests/{id}/accept`, `/reject`, `GET /requests/sent` | `join_requests`, `matches`, `chats`, `messages` | UC-07, UC-08 | Done |
| FR-16, FR-17 | CMP-06, CMP-07 | Chat created with the request; `WS /ws/chats/{id}`, `/chats/{id}`, `/chats/{id}/messages`; `ConnectionManager` | `chats`, `messages` | UC-07, UC-09, UC-14 | Done (app client 6.2b Planned) |
| FR-18, FR-19 | CMP-08, CMP-01 | `/notifications/device-tokens`; `NotificationService.send_to_user`; `PushNotifications` tap routing | `push_tokens` | UC-10 | Done |
| FR-20, FR-30 | CMP-09 | `/blocks`; `Moderation.block`, `is_blocked_between` | `blocks` | UC-11 | Done |
| FR-21, FR-29 | CMP-09 | `POST /reports`; evidence snapshot | `reports.evidence` | UC-12 | Done |
| FR-22, FR-23 | CMP-09, CMP-06, CMP-02 | `/admin/reports…`, `/admin/users/{id}/…`; `suspend_user` (match cancellation, post and request deletion, session revocation) | `reports`, `users.suspended_until` | UC-13 | Done |
| FR-24 | CMP-02 | `/auth/password-reset/*`; `PasswordResetService` | `email_verifications`, `auth_sessions` | UC-15 | Done (app screens 2.5 Planned) |
| FR-25–FR-28 | CMP-03, CMP-06, CMP-04 | `DELETE /users/me`, `DELETE /requests/{id}`, `POST /matches/{id}/cancel`, `DELETE /activities/{id}` for matched posts; `Matches.cancel_locked` | all activity tables | UC-05, UC-16, UC-17 | Done |
| FR-31, FR-32 | CMP-02, CMP-09 | `python -m app.admin promote`; `POST /admin/users/{id}/promote` | `users.role` | UC-13 | Planned (8.3) |
| FR-33 | CMP-01 | App: warning in an open chat from 23:29 | — | UC-09 | Planned (2.5) |
| NFR-15 | CMP-02 | Login lock, `RateLimitMiddleware` | `login_failures` | UC-02, UC-15 | Done |
