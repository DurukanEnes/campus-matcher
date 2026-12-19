# Software Engineering — Design Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Design Specification |
| **Project title** | CampusMatcher |
| **Group name / number** | Group B.B.F |
| **Group members** | Enes Durukan — 150230100, Erinç Özarı — 150190060, Mohammed Alashi — 150240935, Ali Çetin — 150190741, İbrahim Meral — 150220101 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-12-19 |
| **Document version** | 1.3 |

---

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|---|---|---|---|---|
| 1.0 | 2026-12-10 | Mohammed Alashi, Ali Çetin | All | Added | First Design Specification (WBS-12.3): architecture, API contract, database and deployment design, based on Requirements Analysis v1.0 and the code on `main`. |
| 1.0.1 | 2026-12-10 | Enes Durukan | v1.0 Sections 1–6 (now 1–3 and Appendices) | Updated | Aligned with `main` at `dcc1b8d` after #46, #48, and #54: password reset, login lock, request limit, request chats, withdrawal, match cancellation, account deletion, and report evidence marked Done. |
| 1.1 | 2026-12-17 | Ali Çetin | All | Updated | Restructured to the course template: architecture (2.1), components CMP-01–CMP-11 (2.2), class diagrams (3.1), sequence diagrams for UC-01–UC-17 (3.2), revised DFDs (3.3). API, database, deployment, and traceability moved to appendices. |
| 1.2 | 2026-12-18 | Enes Durukan | All | Updated | Shortened to 7,500 words (appendices moved to `docs/DesignSpecAppendices.md`); decisions renamed AD-##; coverage matrix, class diagram types, UC-05, UC-11, UC-14, UC-15, and DFD notation and balancing corrected; chat note extended to FR-27. |
| 1.3 | 2026-12-19 | Ali Çetin | 2.1, 2.2, 3.2.5, 3.3; Appendices A.1, C | Updated | Production environment added (WBS-11.3); NFR-08 traced; DFD Levels 1–2 balanced. |

---

## 1. Introduction

**Purpose.** This document describes which component realizes each requirement of the Requirements Analysis and how the components work together. It is the basis for the remaining implementation and the Test Specification (WBS-12.4). Section 2 shows the architecture and components; Section 3 gives the class diagrams, sequence diagrams, and DFDs. The API contract, database, deployment, and traceability are in `docs/DesignSpecAppendices.md` (Appendices A–D).

**Chat lifecycle.** The Requirements Specification v1.1 (FR-16, FR-27) and the Requirements Analysis v1.0 describe the chat differently. This design follows the Requirements Specification, as the team decided (#48): the chat is created **with the join request**, both members can write while the request is pending or matched, and it becomes **read-only** after a rejection or a cancelled match. The Requirements Analysis will be updated to match in FR-27 ("the chat is deleted"), the UC-07 post-condition ("no chat yet"), UC-17, and Sections 2.1 and 5.1.

**Status.** **Done** means merged into `main` (`dcc1b8d`) and deployed to staging; **Planned** means built later by the named WBS activity.

**References and conventions.** Project Plan v1.4, Requirements Specification v1.1, Requirements Analysis v1.0, Test Strategy (`docs/TestStrategy.md`). FR, NFR, UC, and UT IDs come from the Requirements Analysis; T and WBS IDs from the Project Plan. Design decisions are AD-##, components CMP-##, and data stores D#. Times are Istanbul time (UTC+3). Diagrams are written in Mermaid. A Python module of functions is drawn as a class with the stereotype `«module»`.

---

## 2. System Architecture

### 2.1 System Architecture Diagram

CampusMatcher is a client–server system: a mobile client and a backend built as a modular monolith (one FastAPI process), with one PostgreSQL database and two external services.

- **Internal components:** the mobile app; the backend (REST API, WebSocket chat, end-of-day scheduler); the PostgreSQL database.
- **External components:** the Brevo e-mail API, Firebase Cloud Messaging (FCM), the member's İTÜ mailbox, and the hosting platforms Render and Neon.

```mermaid
flowchart LR
    Member["Member (UT-01)"]
    Admin["Administrator (UT-02)"]
    Mailbox(("Member's<br/>İTÜ mailbox"))

    subgraph System["CampusMatcher system boundary"]
        APP["Mobile app<br/>React Native + TypeScript (Expo)"]
        subgraph Backend["Backend — FastAPI, one process on Render"]
            API["REST API + WebSocket<br/>(feature modules CMP-02 … CMP-09)"]
            SCH["End-of-day scheduler<br/>(CMP-10, asyncio task)"]
        end
        DB[("PostgreSQL 16<br/>(hosted on Neon)")]
    end

    MAIL["Brevo e-mail API (UT-04)"]
    FCM["Firebase Cloud Messaging (UT-05)"]

    Member -->|Taps, forms, chat text| APP
    Admin -->|Admin screens, same app| APP
    APP -->|"HTTPS JSON requests (REST)"| API
    API -->|"JSON responses, error codes"| APP
    APP <-->|"WSS JSON frames (chat)"| API
    API -->|"SQL over TLS (psycopg 3)"| DB
    DB -->|Query results| API
    SCH -->|"DELETE day's data"| DB
    SCH -.->|"activity_ended to open chats"| API
    API -->|"HTTPS: e-mail with 6-digit code"| MAIL
    MAIL -.->|E-mail| Mailbox
    API -->|"HTTPS: push payload (IDs only)"| FCM
    FCM -.->|Push notification| APP
```

#### Internal Components

| Component | Technology and host | Role |
|---|---|---|
| Mobile app | Expo SDK 58, React Native, TypeScript; Expo Go on Android and iOS | The only client, also for administrators (ADMIN role). |
| Backend REST API and WebSocket | Python 3.13, FastAPI, SQLAlchemy 2; one Docker container per environment (staging, production) on Render | All business rules (CMP-02–CMP-09). |
| End-of-day scheduler | `asyncio` task in the backend process | Deletes the day's activities at 23:59 and catches up a missed run (CMP-10). |
| Database | PostgreSQL 16 on Neon, one branch per environment; schema by Alembic migrations | All data; inside the boundary because only CampusMatcher uses it. |

#### External Components

| Component | Used for | If it fails |
|---|---|---|
| Brevo e-mail API | Verification and reset codes (FR-02, FR-24) | `503 EMAIL_UNAVAILABLE`; a new code can be requested. |
| Firebase Cloud Messaging | Push notifications (FR-18) | Logged and ignored. |
| Render | Backend container, TLS, health checks | The previous deploy keeps running. |
| Neon | Managed PostgreSQL | Database calls answer `500`. |

**System architecture notes:** The app sends REST requests over HTTPS and opens one WebSocket (WSS) for each open chat. Only the backend reads or writes the database. The scheduler runs inside the backend, deletes the day's data, and asks the chat component to tell open chats that the activity has ended. The backend sends codes to Brevo, which delivers them to the member's İTÜ mailbox, and payloads to FCM, which delivers them to the app.

**Architectural decisions and constraints:**

| ID | Decision | Reason | Consequence |
|---|---|---|---|
| AD-01 | Modular monolith, one process | Five people, eight weeks; transactions across features | Each shared rule lives in one helper. |
| AD-02 | 15-minute JWT and a rotating refresh token stored as a hash | Stateless checks, but sessions can be ended (NFR-03) | The app refreshes once on `401`. |
| AD-03 | Role and status read from the database on every request | A suspension takes effect at once (FR-04, FR-23) | One extra key lookup per request. |
| AD-04 | WebSocket authenticated by its first frame | Tokens in URLs leak into logs (NFR-02) | An `auth` frame is required within 10 s. |
| AD-05 | In-process 23:59 scheduler with catch-up at start | No paid cron service; missed runs are made up (NFR-11) | Exactly one instance may run. |
| AD-06 | In-memory chat connection manager | Enough for one instance | More instances need a shared channel (e.g. Redis). |
| AD-07 | Feed cursor on (`created_at`, `id`) | Stable pages while posts arrive (FR-10) | The cursor is opaque. |
| AD-08 | Row locks in a fixed order: post, then requests | One match per post, no deadlocks (FR-15) | Every match-changing flow uses this order. |
| AD-09 | Codes stored as HMAC-SHA256; attempts counted in one `UPDATE` | A leaked database reveals no code; at most 5 attempts (FR-02) | Changing `JWT_SECRET` invalidates open codes. |
| AD-10 | E-mail through Brevo's HTTP API | The free host blocks SMTP | Delivery depends on the sender's reputation (risk R-01). |
| AD-11 | Push payloads carry IDs only | No chat text on lock screens (NFR-04) | The app loads details after a tap. |
| AD-12 | One error body `{"detail":{"code","message"}}` | The app maps codes to its own texts (NFR-09) | Codes are part of the contract. |

**Security (NFR-01–NFR-04):** bcrypt passwords, HTTPS/WSS only, every query limited to the user's own data, blocks checked on the server, secrets only in host variables.

**External service limitations:** Render's free plan runs one instance that sleeps after about 15 idle minutes, so a wake-up call before 23:59 is planned (WBS-11.3); it also blocks SMTP (AD-10). Brevo mail to İTÜ can be filtered because the sender has no own domain (R-01).

### 2.2 Component (Package) Diagram

```mermaid
flowchart TB
    APP["CMP-01: Mobile App<br/>(mobile/src)"]

    subgraph Backend["Backend App (app/) — one FastAPI process"]
        MAIN["Entry point app/main.py<br/>routers + RateLimitMiddleware + lifespan"]
        AUTH["CMP-02: Auth Service<br/>app/auth"]
        PROF["CMP-03: Profile Service<br/>app/profiles"]
        ACT["CMP-04: Activity Post Service<br/>app/activities, venues"]
        FEED["CMP-05: Feed Service<br/>app/routers/activities.py"]
        JR["CMP-06: Join Request and Match Service<br/>app/routers/join_requests.py, app/activities/matches.py"]
        CHAT["CMP-07: Chat Service<br/>app/chat"]
        NOTI["CMP-08: Notification Service<br/>app/notifications"]
        MOD["CMP-09: Moderation Service<br/>app/moderation"]
        SCH["CMP-10: End-of-Day Scheduler<br/>app/activities/cleanup.py"]
        DATA["CMP-11: Data Access Layer<br/>app/database"]
    end

    DB[("PostgreSQL")]
    BREVO["Brevo"]
    FCM["Firebase Cloud Messaging"]

    APP -->|"HTTPS REST"| MAIN
    APP <-->|"WSS"| CHAT
    MAIN --> AUTH & PROF & ACT & FEED & JR & CHAT & NOTI & MOD

    PROF -.->|"CurrentUser, passwords"| AUTH
    ACT -.->|CurrentUser| AUTH
    FEED -.->|CurrentUser| AUTH
    JR -.->|CurrentUser| AUTH
    CHAT -.->|"access token check"| AUTH
    MOD -.->|"AdminUser, revoke sessions"| AUTH

    PROF -.->|"cancel matches (account deletion)"| JR
    ACT -.->|"cancel match (matched post deletion)"| JR
    MOD -.->|"cancel matches (suspension)"| JR

    FEED -.->|"blocked pairs"| MOD
    JR -.->|"is_blocked_between"| MOD
    CHAT -.->|"is_blocked_between"| MOD

    JR -.->|"send_to_user"| NOTI
    CHAT -.->|"send_to_user"| NOTI
    MOD -.->|"send_to_user"| NOTI

    SCH -.->|"notify_activity_ended"| CHAT
    SCH -.->|"purge evidence, security records"| MOD
    SCH -.->|"delete old security records"| AUTH

    AUTH & PROF & ACT & FEED & JR & CHAT & NOTI & MOD & SCH -.->|"Session, ORM models"| DATA
    DATA -->|SQL| DB
    AUTH -->|"HTTPS (mailer)"| BREVO
    NOTI -->|"HTTPS (fcm)"| FCM
```

**Component diagram notes:** Solid arrows are requests between deployed parts; dashed arrows are "uses" dependencies inside the backend, from the user of an interface to its provider. REST requests enter through `app/main.py`, which registers the routers of CMP-02–CMP-09, the request-limit middleware, and the start-up hook of CMP-10. The WebSocket goes directly to CMP-07. Every feature uses CMP-02 (current user, roles) and CMP-11 (session, models); CMP-09 provides the block helpers used by CMP-05–CMP-07; CMP-06 provides the match cancellation used by CMP-03, CMP-04, and CMP-09. Only CMP-02 calls Brevo, and only CMP-08 calls FCM.

Each backend component has the same layers:

```mermaid
flowchart TB
  R["Router (router.py)<br/>HTTP path, status codes, auth dependency"]
  S["Schemas (schemas.py)<br/>Pydantic request/response models"]
  V["Service (service.py)<br/>business rules, transactions, no FastAPI imports"]
  M["Models (app/database/models)<br/>SQLAlchemy 2 ORM"]
  D[("PostgreSQL")]
  R --> S
  R --> V
  V --> M --> D
```

The router handles HTTP, auth, and the error body (AD-12); the service holds the rules and the transaction and is unit-tested without HTTP. Pushes are sent after the commit and never fail the request. CMP-05 and CMP-06 keep their rules in the router file; this is an accepted deviation.

#### Component and Service Responsibilities

| ID | Component | Package | Responsibility | Provided interface (input → output) | FRs | WBS | Status |
|---|---|---|---|---|---|---|---|
| CMP-01 | Mobile App | `mobile/src` | Screens, session, state, API calls, push handling | Screens (uses CMP-02–CMP-09) | UI of all FRs; NFR-08, NFR-13 | 1.1, 2.3–9.2 | Done; chat client (6.2b) and account screens (2.5) Planned |
| CMP-02 | Auth Service | `app/auth` | Registration, login, tokens, password reset, roles, limits, e-mail | `/auth/*`: e-mail, password, code → token pair; `CurrentUser`, `AdminUser` | FR-01–FR-04, FR-24, FR-31, NFR-15 | 2.1, 2.2, 2.4 | Done; FR-31 command Planned (8.3) |
| CMP-03 | Profile Service | `app/profiles` | Profiles, account deletion | `/users/*`: fields → profile | FR-05, FR-25, FR-34 | 3.1, 5.4 | Done |
| CMP-04 | Activity Post Service | `app/activities`, `app/routers/venues.py` | Venue catalog; own posts and their rules | `/venues/`, `/activities/*`: post details → post | FR-06–FR-08, FR-28, FR-35 | 4.1, 4.2 | Done |
| CMP-05 | Feed Service | `app/routers/activities.py` | Filtered, paged feed | `GET /activities`: filters, cursor → feed page | FR-10–FR-12 | 5.1 | Done |
| CMP-06 | Join Request and Match Service | `app/routers/join_requests.py`, `app/activities/matches.py` | Requests and chats, decisions, withdrawal, cancellation | `/requests/*`, `/matches/*`: message, decision → request, match; `cancel_locked()` | FR-13–FR-16, FR-26–FR-28 | 5.2, 5.4 | Done |
| CMP-07 | Chat Service | `app/chat` | Live chat, history, access rules | `WS /ws/chats/{id}`, `/chats/*`: frames → messages | FR-16, FR-17, NFR-07, NFR-10 | 6.1 | Done |
| CMP-08 | Notification Service | `app/notifications` | Device tokens, FCM sender | `/notifications/device-tokens`; `send_to_user(user, payload)` | FR-18, FR-19 | 7.1 | Done |
| CMP-09 | Moderation Service | `app/moderation` | Blocks, reports, review, suspension | `/blocks`, `/reports`, `/admin/*`; `is_blocked_between()` | FR-20–FR-23, FR-29, FR-30, FR-32 | 4.4, 8.1, 8.3 | Done; FR-32 Planned (8.3) |
| CMP-10 | End-of-Day Scheduler | `app/activities/cleanup.py` | 23:59 deletion, catch-up, clean-up | Clock → deletions, `activity_ended` frames | FR-09, FR-16, FR-29, NFR-11, NFR-12 | 4.2, 4.4 | Done |
| CMP-11 | Data Access Layer | `app/database`, `alembic/` | Models, sessions, seed, migrations | `get_db()`; entities (Section 3.1.11) | — | 1.2 | Done |

---

## 3. Low Level Design

### 3.1 Class Diagrams

One diagram per component; `+` public, `-` private. The parameters `db` and `now` are left out. Classes of other components appear as name-only boxes.

#### 3.1.1 CMP-01 — Mobile App

```mermaid
classDiagram
    class AppNavigator {
        +Stack: NativeStackNavigator
        +render() JSX
    }
    class AuthProvider {
        -service: AuthService
        -store: SessionStore
        +status: AuthStatus
        +user: AuthUser
        +accessToken: string
        +register(input: RegistrationInput) Promise~void~
        +verifyEmail(email: string, code: string) Promise~void~
        +login(email: string, password: string) Promise~void~
        +logout() Promise~void~
        -restore() Promise~void~
    }
    class AuthService {
        <<interface>>
        +register(input: RegistrationInput) Promise~email~
        +verifyEmail(email: string, code: string) Promise~AuthSession~
        +resendCode(email: string) Promise~void~
        +login(email: string, password: string) Promise~AuthSession~
        +refresh(refreshToken: string) Promise~AuthSession~
        +logout(refreshToken: string) Promise~void~
    }
    class ApiAuthService
    class MockAuthService
    class SessionStore {
        <<interface>>
        +load() Promise~StoredSession~
        +save(session: StoredSession) Promise~void~
        +clear() Promise~void~
    }
    class SecureSessionStore {
        -secure: SecureStorage
    }
    class ActivityService {
        <<interface>>
        +getVenues(category: ActivityCategory) Promise~List~VenueOption~~
        +listMine() Promise~List~OwnActivityBody~~
        +create(input: PostInput) Promise~OwnActivityBody~
        +update(activityId: number, changes: PostChanges) Promise~OwnActivityBody~
        +remove(activityId: number) Promise~void~
    }
    class JoinActivityService {
        <<interface>>
        +getFeed(query: FeedQuery) Promise~FeedPage~
        +getIncomingRequests(activityId: number) Promise~List~IncomingJoinRequestBody~~
        +getSentRequests() Promise~List~JoinRequestBody~~
        +sendJoinRequest(activityId: number, message: string) Promise~JoinRequestBody~
        +withdrawRequest(requestId: number) Promise~void~
        +cancelMatch(matchId: number) Promise~void~
        +acceptRequest(requestId: number) Promise~void~
        +rejectRequest(requestId: number) Promise~void~
    }
    class JoinActivityProvider {
        +feed: FeedState
        +inbox: InboxState
        +loadFeed(query: FeedQuery) void
        +sendRequest(activityId: string, message: string) Promise~SendOutcome~
    }
    class ProfileService {
        <<interface>>
        +getMine() Promise~MyProfile~
        +update(changes: ProfileChanges) Promise~MyProfile~
    }
    class ModerationService {
        <<interface>>
        +block(memberId: string) Promise~void~
        +unblock(memberId: string) Promise~void~
        +listBlocked() Promise~List~BlockedMember~~
        +report(report: NewApiReport) Promise~void~
        +listReports(tab: ReportTab) Promise~List~AdminReport~~
        +getEvidence(reportId: string) Promise~ReportEvidence~
        +suspendFromReport(reportId: string, duration: SuspensionDuration) Promise~void~
        +dismissReport(reportId: string) Promise~void~
        +liftSuspension(memberId: string) Promise~void~
    }
    class ChatProvider {
        +sentMessages(requestId: string) List~ChatMessage~
        +addMessage(requestId: string, text: string, time: string) void
    }
    class PushNotifications {
        <<module>>
        +registerForPushNotifications(deps: PushRegistrationDeps) Promise~PushRegistrationResult~
        +routeForNotification(data: Record) NotificationRoute
    }
    class ApiClient {
        <<axios instance>>
        +baseURL: string
        +timeout: number = 10000
        +setAccessTokenProvider(provider: AccessTokenProvider) void
    }

    AuthService <|.. ApiAuthService
    AuthService <|.. MockAuthService
    SessionStore <|.. SecureSessionStore
    AuthProvider "1" --> "1" AuthService
    AuthProvider "1" --> "1" SessionStore
    JoinActivityProvider "1" --> "1" JoinActivityService
    AppNavigator --> AuthProvider
    AppNavigator --> JoinActivityProvider
    AppNavigator --> ChatProvider
    ApiAuthService ..> ApiClient
    ActivityService ..> ApiClient
    JoinActivityService ..> ApiClient
    ProfileService ..> ApiClient
    ModerationService ..> ApiClient
    PushNotifications ..> AppNavigator : navigates
```

**Notes.** Layers: screens → state providers (React contexts) → services → API client. Each service has an API and a mock implementation (shown for `AuthService`); without `EXPO_PUBLIC_API_URL` the app runs on the mocks. The refresh token is kept in the secure store and the access token only in memory (FR-03). `PushNotifications` registers the FCM token and opens the right screen from the IDs in a tapped notification (FR-19). `ChatProvider` is the mock store of WBS-6.2a; the WebSocket client with resend and reconnect is Planned (WBS-6.2b).

#### 3.1.2 CMP-02 — Auth Service

```mermaid
classDiagram
    class AuthRouter {
        <<module>>
        +register(body: RegisterRequest) RegisterResponse
        +verify_email(body: VerifyEmailRequest) TokenResponse
        +resend_code(body: ResendCodeRequest) Response
        +login(body: LoginRequest) TokenResponse
        +refresh(body: RefreshRequest) TokenResponse
        +logout(body: RefreshRequest) Response
        +request_password_reset(body: PasswordResetRequest) Response
        +confirm_password_reset(body: PasswordResetConfirm) Response
        +me(user: CurrentUser) UserOut
    }
    class AuthService {
        <<module>>
        +login(email: str, password: str) IssuedTokens
        +start_session(user: User) IssuedTokens
        +refresh(refresh_token: str) IssuedTokens
        +logout(refresh_token: str) None
        +revoke_all_sessions(user_id: int) int
        +user_for_access_token(access_token: str) User
        +lift_expired_suspension(user: User) bool
        +clear_failed_logins(email: str) None
        +delete_old_security_records() int
        -_check_login_lock(email: str) None
        -_record_failed_login(email: str) None
        -_check_status(user: User) None
    }
    class RegistrationService {
        <<module>>
        +register(email: str, password: str, display_name: str) str
        +verify_email(email: str, code: str) IssuedTokens
        +resend_code(email: str) None
        +check_email(email: str) str
        +check_password(password: str) None
        +check_code_limit(email: str) None
        +send_code(email: str) None
        +use_latest_code(email: str, code: str) EmailVerification
        -_hash_code(email: str, code: str) str
    }
    class PasswordResetService {
        <<module>>
        +request_reset(email: str) None
        +confirm_reset(email: str, code: str, new_password: str) None
    }
    class Tokens {
        <<module>>
        +create_access_token(user_id: int, role: str) str
        +decode_access_token(token: str) AccessClaims
        +new_refresh_token() str
        +hash_refresh_token(token: str) str
    }
    class Passwords {
        <<module>>
        +hash_password(password: str) str
        +verify_password(password: str, password_hash: str) bool
    }
    class Mailer {
        <<module>>
        +send_verification_code(to: str, code: str, minutes_valid: int) None
        +send_password_reset_code(to: str, code: str, minutes_valid: int) None
        +send_email(to: str, subject: str, text: str) None
        -_send_with_brevo(to: str, subject: str, text: str) None
    }
    class Dependencies {
        <<module>>
        +CurrentUser: Annotated~User~
        +AdminUser: Annotated~User~
        +get_current_user(token: str) User
        +require_role(roles: str) Callable
    }
    class RateLimiter {
        -hits: dict
        -clock: Callable
        +hit(key: str, limit: int) float
        +reset() None
    }
    class RateLimitMiddleware {
        -app: ASGIApp
        -limiter: RateLimiter
        +__call__(scope, receive, send) None
    }
    class IssuedTokens {
        +access_token: str
        +refresh_token: str
        +user: User
    }
    class AccessClaims {
        +user_id: int
        +role: str
    }
    class AuthError {
        +status_code: int
        +code: str
        +message: str
    }
    class LoginLocked {
        +retry_after: timedelta
    }
    class CodeRateLimited {
        +retry_after: timedelta
    }

    AuthRouter ..> AuthService
    AuthRouter ..> RegistrationService
    AuthRouter ..> PasswordResetService
    RegistrationService ..> AuthService : start_session
    RegistrationService ..> Passwords
    RegistrationService ..> Mailer
    PasswordResetService ..> RegistrationService : check_password, use_latest_code
    PasswordResetService ..> AuthService : revoke_all_sessions
    AuthService ..> Tokens
    AuthService ..> Passwords
    AuthService ..> IssuedTokens : creates
    Dependencies ..> AuthService : user_for_access_token
    Tokens ..> AccessClaims : creates
    RateLimitMiddleware "1" --> "1" RateLimiter
    AuthError <|-- LoginLocked
    AuthError <|-- CodeRateLimited
    AuthService ..> AuthSession
    AuthService ..> LoginFailure
    RegistrationService ..> EmailVerification
```

**Notes.** `RegistrationService` creates a PENDING user, stores the keyed hash of a six-digit code, and sends the code through `Mailer` (AD-09, AD-10). `AuthService.login` checks the login lock (5 failures in 15 minutes), the password, and the status, lifting a suspension that has ended, and opens an `AuthSession` (AD-02). `get_current_user` reads the user on every request (AD-03). `PasswordResetService` reuses the registration rules and revokes all sessions (FR-24).

#### 3.1.3 CMP-03 — Profile Service

```mermaid
classDiagram
    class ProfileRouter {
        <<module>>
        +get_my_profile(user: CurrentUser) ProfileOut
        +update_my_profile(body: ProfileUpdate, user: CurrentUser) ProfileOut
        +get_member_profile(user_id: int, user: CurrentUser) MemberProfileOut
        +delete_my_account(body: DeleteAccountRequest, user: CurrentUser) Response
    }
    class ProfileService {
        <<module>>
        +own_profile(user: User) ProfileOut
        +public_profile(viewer: User, user_id: int) MemberProfileOut
        +update_profile(user: User, changes: ProfileUpdate) ProfileOut
        -_canonical_categories(names: List~str~) List~str~
    }
    class AccountDeletion {
        <<module>>
        +delete_account(member: User, password: str) None
    }
    class ProfileUpdate {
        +display_name: str
        +faculty: str
        +department: str
        +interests: List~str~
        +activity_preferences: ActivityPreferences
    }
    class ActivityPreferences {
        +categories: List~str~
    }
    class PublicProfileOut {
        +user_id: int
        +display_name: str
        +faculty: str
        +department: str
        +interests: List~str~
        +activity_preferences: ActivityPreferences
    }
    class MemberProfileOut {
        +blocked_by_me: bool
    }
    class ProfileOut {
        +email: str
        +updated_at: datetime
    }
    class DeleteAccountRequest {
        +password: str
    }

    ProfileRouter ..> ProfileService
    ProfileRouter ..> AccountDeletion
    ProfileUpdate "1" *-- "0..1" ActivityPreferences
    PublicProfileOut <|-- MemberProfileOut
    PublicProfileOut <|-- ProfileOut
    ProfileService ..> UserProfile
    ProfileService ..> Moderation : is_blocked_between, has_blocked
    AccountDeletion ..> Passwords : verify_password
    AccountDeletion ..> Matches : cancel_locked, notify_cancelled
```

**Notes.** A profile has at most 10 interests of 30 characters, and its categories must exist in the catalog. Another member's profile never contains the e-mail address and answers `404` if that member has blocked the viewer (NFR-04). `delete_account` checks the password, cancels the member's matches with the CMP-06 helper, and deletes the account with all its data (FR-25). The API calls the name `display_name`; the database column is `UserProfile.full_name`.

#### 3.1.4 CMP-04 — Activity Post Service

```mermaid
classDiagram
    class ActivityRouter {
        <<module>>
        +create_activity(body: ActivityCreate, user: CurrentUser) ActivityOut
        +list_my_activities(user: CurrentUser) List~ActivityOut~
        +get_my_activity(activity_id: int, user: CurrentUser) ActivityOut
        +edit_activity(activity_id: int, body: ActivityUpdate, user: CurrentUser) ActivityOut
        +delete_activity(activity_id: int, user: CurrentUser) Response
    }
    class VenueRouter {
        <<module>>
        +get_venues(category: str) List~VenueOut~
    }
    class ActivityService {
        <<module>>
        +create_post(owner: User, data: ActivityCreate) ActivityOut
        +list_own_posts(owner: User) List~ActivityOut~
        +get_own_post(owner: User, post_id: int) ActivityOut
        +update_post(owner: User, post_id: int, data: ActivityUpdate) ActivityOut
        +delete_post(owner: User, post_id: int) None
        +validate_window(planned_date: date, start: time, end: time, now: datetime) None
        +windows_overlap(start_a: time, end_a: time, start_b: time, end_b: time) bool
        +now_local() datetime
        -_check_no_overlap(owner_id: int, planned_date: date, start: time, end: time) None
        -_resolve_category_and_venue(category_name: str, venue_id: int) tuple
    }
    class ActivityCreate {
        +category: str
        +venue_id: int
        +planned_date: date
        +start_time: time
        +end_time: time
        +note: str
    }
    class ActivityUpdate {
        +category: str
        +venue_id: int
        +planned_date: date
        +start_time: time
        +end_time: time
        +note: str
    }
    class ActivityOut {
        +id: int
        +category: str
        +venue: VenueOut
        +planned_date: date
        +start_time: time
        +end_time: time
        +note: str
        +status: str
        +created_at: datetime
    }
    class VenueOut {
        +id: int
        +name: str
    }
    class ActivityError {
        +status_code: int
        +code: str
        +message: str
    }
    class CatalogSeed {
        <<module>>
        +seed_categories() None
        +seed_venues() None
    }

    ActivityRouter ..> ActivityService
    ActivityService ..> ActivityError : raises
    ActivityService ..> ActivityOut : creates
    ActivityOut "1" *-- "1" VenueOut
    ActivityService ..> ActivityPost
    ActivityService ..> Category
    ActivityService ..> Venue
    VenueRouter ..> Venue
    CatalogSeed ..> Category
    CatalogSeed ..> Venue
    ActivityService ..> Matches : cancel_locked (matched post)
```

**Notes.** `validate_window` refuses a window that has ended, has started, ends before it starts, or passes 23:59 (FR-07); `_check_no_overlap` refuses a second overlapping open post (FR-35). Only Library, Gym, and Cafeteria are accepted, and the venue must belong to the category (FR-06). A post can be edited only while it is OPEN. Deleting a matched post first cancels the match with the CMP-06 helper (FR-28). `CLOSED` is reserved and not set by any current flow.

#### 3.1.5 CMP-05 — Feed Service

```mermaid
classDiagram
    class FeedRouter {
        <<module>>
        +get_activity_feed(user: CurrentUser, category: str, from_hour: int, to_hour: int, venue: str, cursor: str) FeedPage
        -_encode_cursor(created_at: datetime, post_id: int) str
        -_decode_cursor(cursor: str) tuple
        -_unexpired_post_filter(now: datetime) ColumnElement
        -_blocked_between_members_filter(viewer_id: int) ColumnElement
        -_validation_error(code: str, message: str) HTTPException
    }
    class FeedItem {
        +id: int
        +owner_id: int
        +owner_name: str
        +category: str
        +venue: str
        +planned_date: date
        +start_time: time
        +end_time: time
        +note: str
    }
    class FeedPage {
        +items: List~FeedItem~
        +next_cursor: str
        +has_more: bool
    }

    FeedPage "1" *-- "0..20" FeedItem
    FeedRouter ..> FeedPage : returns
    FeedRouter ..> ActivityPost
    FeedRouter ..> UserProfile : owner_name
    FeedRouter ..> Block
    FeedRouter ..> Category
    FeedRouter ..> Venue
```

**Notes.** The feed contains only OPEN, unexpired posts of other members, without members blocked in either direction (FR-20). The hour filter applies to the start time as `[from, to)`. Posts are newest first, 20 a page, with an opaque cursor (AD-07).

#### 3.1.6 CMP-06 — Join Request and Match Service

```mermaid
classDiagram
    class JoinRequestRouter {
        <<module>>
        +create_join_request(activity_id: int, body: JoinRequestCreate, current_user: CurrentUser) JoinRequestResponse
        +get_incoming_requests(activity_id: int, current_user: CurrentUser) List~IncomingJoinRequestResponse~
        +get_sent_requests(current_user: CurrentUser) List~JoinRequestResponse~
        +accept_join_request(request_id: int, current_user: CurrentUser) AcceptedJoinRequestResponse
        +reject_join_request(request_id: int, current_user: CurrentUser) RejectedJoinRequestResponse
        +withdraw_request(request_id: int, current_user: CurrentUser) Response
        +cancel_match(match_id: int, current_user: CurrentUser) Response
        -_load_pending_request_for_owner(request_id: int, current_user: User) tuple
        -_ensure_not_blocked(first_user_id: int, second_user_id: int) None
        -_notify_safely(user_id: int, payload: NotificationPayload) None
    }
    class Matches {
        <<module>>
        +cancel_locked(post: ActivityPost, match: Match, actor_id: int, enforce_start: bool) tuple
        +notify_cancelled(recipient: int, data: dict) None
    }
    class MatchError {
        +status_code: int
        +code: str
        +message: str
    }
    class JoinRequestCreate {
        +request_message: str
    }
    class JoinRequestResponse {
        +id: int
        +activity_id: int
        +requester_id: int
        +request_message: str
        +status: str
        +created_at: datetime
        +responded_at: datetime
        +chat_id: int
        +match_id: int
        +activity: RequestActivityDetails
    }
    class IncomingJoinRequestResponse {
        +requester_profile: RequesterProfileResponse
    }
    class RequesterProfileResponse {
        +full_name: str
        +faculty: str
        +department: str
    }
    class AcceptedJoinRequestResponse {
        +request_id: int
        +match_id: int
        +chat_id: int
    }
    class RejectedJoinRequestResponse {
        +request_id: int
    }

    JoinRequestResponse <|-- IncomingJoinRequestResponse
    IncomingJoinRequestResponse "1" *-- "1" RequesterProfileResponse
    JoinRequestRouter ..> Matches : cancel_locked
    Matches ..> MatchError : raises
    JoinRequestRouter ..> Moderation : is_blocked_between
    JoinRequestRouter ..> NotificationService : send_to_user
    Matches ..> NotificationService : send_to_user
    JoinRequestRouter ..> JoinRequest
    JoinRequestRouter ..> Match
    JoinRequestRouter ..> Chat
    JoinRequestRouter ..> Message
    JoinRequestRouter ..> ActivityPost
```

**Notes.** Every change locks the post first and then its requests (AD-08). `create_join_request` creates the request, its chat, and the first message in one transaction (FR-13, FR-16). Accepting a request rejects the other pending ones and sets the post MATCHED (FR-15); unique constraints are a second guard. `Matches.cancel_locked` deletes the match, sets the request CANCELLED and the post OPEN, and refuses after the start time unless a block, suspension, account deletion, or post deletion calls it (`enforce_start=False`).

#### 3.1.7 CMP-07 — Chat Service

```mermaid
classDiagram
    class ChatRouter {
        <<module>>
        +chat_socket(websocket: WebSocket, chat_id: int) None
        +get_chat_status(chat_id: int, user: CurrentUser) ChatStatusOut
        +get_messages(chat_id: int, user: CurrentUser, after_id: int, limit: int) List~MessageOut~
        -_authenticate(websocket: WebSocket) int
        -_handle_message(websocket: WebSocket, chat_id: int, user_id: int, frame: dict) None
        -_notify_partner(partner_id: int, chat_id: int) None
        -_decode(raw: str) dict
    }
    class ChatService {
        <<module>>
        +save_message(chat_id: int, sender_id: int, client_message_id: str, content: str) tuple
        +list_messages(chat_id: int, after_id: int, limit: int) List~Message~
    }
    class ChatAccessModule {
        <<module>>
        +resolve_chat_access(chat_id: int, user_id: int) ChatAccess
        +get_chat_participants(chat_id: int) tuple
        -_is_active(user: User, now: datetime) bool
    }
    class ChatAccess {
        +can_read: bool
        +can_write: bool
        +reason_code: str
    }
    class ConnectionManager {
        -connections: dict
        +connect(chat_id: int, user_id: int, websocket: WebSocket) None
        +disconnect(chat_id: int, websocket: WebSocket) None
        +is_online(chat_id: int, user_id: int) bool
        +send_to_others(chat_id: int, sender: WebSocket, frame: dict) set
        +notify_activity_ended(chat_ids: Iterable) None
        +notify_activity_ended_threadsafe(chat_ids: Iterable) None
    }
    class AuthFrame {
        +type: str = "auth"
        +token: str
    }
    class SendMessageFrame {
        +type: str = "message"
        +client_message_id: str
        +content: str
    }
    class MessageOut {
        +id: int
        +chat_id: int
        +sender_id: int
        +content: str
        +client_message_id: str
        +created_at: datetime
    }
    class ChatStatusOut {
        +chat_id: int
        +can_write: bool
        +reason_code: str
    }

    ChatRouter "1" --> "1" ConnectionManager : manager
    ChatRouter ..> ChatService
    ChatRouter ..> ChatAccessModule
    ChatAccessModule ..> ChatAccess : creates
    ChatRouter ..> AuthFrame
    ChatRouter ..> SendMessageFrame
    ChatService ..> Message
    ChatAccessModule ..> Moderation : is_blocked_between
    ChatRouter ..> AuthService : user_for_access_token
    ChatRouter ..> NotificationService : send_to_user
```

**Notes.** `resolve_chat_access` runs on connect and before every message. A non-participant, an inactive account, or a block closes the socket with `4403`. A PENDING request on an OPEN post or an ACCEPTED request on a MATCHED post makes the chat writable; otherwise it is read-only. `save_message` stores each `client_message_id` only once (NFR-10).

#### 3.1.8 CMP-08 — Notification Service

```mermaid
classDiagram
    class NotificationRouter {
        <<module>>
        +register_device_token(body: DeviceTokenIn, user: CurrentUser) Response
        +delete_device_token(token: str, user: CurrentUser) Response
        +send_test_notification(user: CurrentUser) dict
    }
    class NotificationService {
        <<module>>
        +register_token(user_id: int, token: str, platform: str) PushToken
        +unregister_token(user_id: int, token: str) bool
        +send_to_user(user_id: int, payload: NotificationPayload) int
    }
    class Fcm {
        <<module>>
        +send_message(token: str, payload: NotificationPayload) None
        -_get_app() firebase_admin.App
    }
    class DeviceTokenIn {
        +token: str
        +platform: str
    }
    class NotificationPayload {
        +type: NotificationType
        +title: str
        +body: str
        +data: dict
    }
    class NotificationType {
        <<enumeration>>
        JOIN_REQUEST
        REQUEST_RESPONSE
        MESSAGE
    }
    class InvalidTokenError

    NotificationRouter ..> NotificationService
    NotificationService ..> Fcm
    Fcm ..> InvalidTokenError : raises
    NotificationPayload --> NotificationType
    NotificationService ..> PushToken
```

**Notes.** `send_to_user` sends the payload to every device of the user and never raises; an invalid token is deleted.

#### 3.1.9 CMP-09 — Moderation Service

```mermaid
classDiagram
    class ModerationRouter {
        <<module>>
        +block_member(body: BlockRequest, user: CurrentUser) dict
        +list_blocked_members(user: CurrentUser) List~BlockedMemberOut~
        +unblock_member(user_id: int, user: CurrentUser) Response
        +report(body: ReportRequest, user: CurrentUser) ReportCreatedOut
    }
    class AdminRouter {
        <<module>>
        +list_reports(status: str, admin: AdminUser) List~ReportOut~
        +get_report(report_id: int, admin: AdminUser) ReportDetailOut
        +dismiss_report(report_id: int, admin: AdminUser) ReportDetailOut
        +suspend_reported_member(report_id: int, body: SuspendRequest, admin: AdminUser) ReportDetailOut
        +suspend_member(user_id: int, body: SuspendRequest, admin: AdminUser) SuspensionOut
        +lift_suspension(user_id: int, admin: AdminUser) SuspensionOut
    }
    class Moderation {
        <<module>>
        +is_blocked_between(first_id: int, second_id: int) bool
        +has_blocked(blocker_id: int, blocked_id: int) bool
        +blocked_pair_filter(first_id: int, second_id: int) ColumnElement
        +block(blocker: User, blocked_id: int) bool
        +unblock(blocker: User, blocked_id: int) None
        +blocked_members(blocker: User) List~BlockedMemberOut~
        +create_report(reporter: User, body: ReportRequest) Report
        +list_reports(state: str) List~ReportOut~
        +report_detail(report_id: int) ReportDetailOut
        +dismiss_report(admin: User, report_id: int) ReportDetailOut
        +suspend_user(admin: User, user_id: int, duration: str) SuspensionOut
        +suspend_from_report(admin: User, report_id: int, duration: str) ReportDetailOut
        +lift_suspension(admin: User, user_id: int) SuspensionOut
        +purge_expired_evidence() int
        -_build_evidence(reporter_id: int, reported: User, post_id: int) ReportEvidenceOut
        -_close_report(admin: User, report: Report, status: str) None
    }
    class ReportRequest {
        +reported_user_id: int
        +post_id: int
        +reason: str
        +details: str
    }
    class ReportEvidenceOut {
        +post: ReportedPostOut
        +profile: EvidenceProfileOut
        +messages: List~EvidenceMessageOut~
    }
    class ReportOut {
        +id: int
        +reason: str
        +status: str
        +reporter: MemberSummary
        +reported_member: ReportedMemberOut
        +created_at: datetime
    }
    class ReportDetailOut {
        +post: ReportedPostOut
        +earlier_reports: List~EarlierReportOut~
        +evidence: ReportEvidenceOut
    }
    class SuspendRequest {
        +duration: str
    }
    class SuspensionOut {
        +user_id: int
        +status: str
        +suspended_until: datetime
    }

    ModerationRouter ..> Moderation
    AdminRouter ..> Moderation
    ReportOut <|-- ReportDetailOut
    ReportDetailOut "1" *-- "0..1" ReportEvidenceOut
    Moderation ..> Block
    Moderation ..> Report
    Moderation ..> Matches : cancel_locked
    Moderation ..> AuthService : revoke_all_sessions
    Moderation ..> NotificationService : send_to_user
```

**Notes.** `block` stores the block and, in the same transaction, deletes the chats between the two members, rejects their pending requests, and cancels their match (FR-20). `create_report` saves a JSON evidence snapshot of the post, profile, and messages in `reports.evidence` (FR-29). `suspend_user` sets the end time, cancels the member's matches, deletes their open posts and pending requests, and revokes their sessions (FR-23). `promote_user` (FR-32) is Planned (WBS-8.3).

#### 3.1.10 CMP-10 — End-of-Day Scheduler

```mermaid
classDiagram
    class Cleanup {
        <<module>>
        +run_forever() None
        +run_once(through: date) int
        +delete_expired_posts(through: date) int
        +purge_report_evidence() int
        +purge_security_records() int
        +next_run_at(now: datetime) datetime
        +seconds_until_next_run(now: datetime) float
        -_delete_post(post_id: int) None
        -_chat_ids_of_post(post_id: int) List~int~
    }
    class Lifespan {
        <<module>>
        +lifespan(app: FastAPI) AsyncIterator
    }

    Lifespan ..> Cleanup : create_task(run_forever)
    Cleanup ..> ActivityPost : delete
    Cleanup ..> ConnectionManager : notify_activity_ended_threadsafe
    Cleanup ..> Moderation : purge_expired_evidence
    Cleanup ..> AuthService : delete_old_security_records
```

**Notes.** `lifespan` starts `run_forever` when the server starts. It first catches up every missed day (NFR-11) and then runs at 23:59 each day. The target day comes from the scheduled time, so a late run never deletes the next day. `run_once` never raises and deletes each post in its own transaction.

#### 3.1.11 CMP-11 — Data Access Layer (domain model)

```mermaid
classDiagram
    class User {
        +id: int
        +email: str
        +password_hash: str
        +account_type: str
        +role: str
        +status: str
        +suspended_until: datetime
        +created_at: datetime
        +updated_at: datetime
    }
    class UserProfile {
        +user_id: int
        +full_name: str
        +faculty: str
        +department: str
        +interests: list
        +activity_preferences: dict
        +updated_at: datetime
    }
    class AuthSession {
        +id: int
        +user_id: int
        +refresh_token_hash: str
        +created_at: datetime
        +expires_at: datetime
        +last_used_at: datetime
        +revoked_at: datetime
    }
    class LoginFailure {
        +id: int
        +email: str
        +created_at: datetime
    }
    class EmailVerification {
        +id: int
        +email: str
        +otp_hash: str
        +expires_at: datetime
        +attempts_count: int
        +verified_at: datetime
        +created_at: datetime
    }
    class PushToken {
        +id: int
        +user_id: int
        +token: str
        +platform: str
        +created_at: datetime
        +last_used_at: datetime
    }
    class Category {
        +id: int
        +name: str
    }
    class Venue {
        +id: int
        +name: str
        +category_id: int
    }
    class ActivityPost {
        +id: int
        +owner_id: int
        +category_id: int
        +venue_id: int
        +planned_date: date
        +start_time: time
        +end_time: time
        +note: str
        +status: str
        +created_at: datetime
        +updated_at: datetime
    }
    class JoinRequest {
        +id: int
        +activity_id: int
        +requester_id: int
        +request_message: str
        +status: str
        +created_at: datetime
        +responded_at: datetime
    }
    class Match {
        +id: int
        +activity_id: int
        +join_request_id: int
        +created_at: datetime
    }
    class Chat {
        +id: int
        +join_request_id: int
        +created_at: datetime
    }
    class Message {
        +id: int
        +chat_id: int
        +sender_id: int
        +content: str
        +client_message_id: str
        +created_at: datetime
    }
    class Block {
        +blocker_id: int
        +blocked_id: int
        +created_at: datetime
    }
    class Report {
        +id: int
        +reporter_id: int
        +reported_user_id: int
        +reported_post_id: int
        +reviewed_by_admin_id: int
        +reason: str
        +details: str
        +evidence: dict
        +status: str
        +created_at: datetime
        +reviewed_at: datetime
    }
    class Base {
        <<DeclarativeBase>>
    }
    class Database {
        <<module>>
        +engine: Engine
        +SessionLocal: sessionmaker
        +get_db() Iterator~Session~
    }

    User "1" -- "1" UserProfile : has
    User "1" -- "0..*" AuthSession : signs in
    User "1" -- "0..*" PushToken : registers
    User "1" -- "0..*" ActivityPost : owns
    User "1" -- "0..*" JoinRequest : sends
    User "1" -- "0..*" Message : writes
    User "1" -- "0..*" Block : blocker / blocked
    User "1" -- "0..*" Report : reporter / reported / reviewer
    Category "1" -- "0..*" Venue : groups
    Category "1" -- "0..*" ActivityPost : classifies
    Venue "1" -- "0..*" ActivityPost : takes place at
    ActivityPost "1" -- "0..*" JoinRequest : receives
    ActivityPost "1" -- "0..1" Match : results in
    JoinRequest "1" -- "0..1" Match : accepted as
    JoinRequest "1" -- "1" Chat : opens
    Chat "1" -- "1..*" Message : contains
    ActivityPost "0..1" -- "0..*" Report : reported post
    EmailVerification "0..*" .. "0..1" User : by e-mail
    LoginFailure "0..*" .. "0..1" User : by e-mail
    Base <|-- User
    Base <|-- ActivityPost
    Base <|-- Report
```

**Notes.** All entities inherit from `Base`. Status values: user role USER/ADMIN and status PENDING/ACTIVE/SUSPENDED; post OPEN/MATCHED/CLOSED; request PENDING/ACCEPTED/REJECTED/CANCELLED; report PENDING/REVIEWING/RESOLVED/DISMISSED. `EmailVerification` and `LoginFailure` are keyed by e-mail address without a foreign key. A chat belongs to its join request (#48). Constraints and indexes are in Appendix B.

### 3.2 Sequence Diagrams

Participants are the classes of Section 3.1; `DB` is PostgreSQL through CMP-11.

#### 3.2.1 Use Case Design Coverage Matrix

| Use case ID | Use case name | Related functional requirement ID(s) | Participating component ID(s) | Diagram reference |
|---|---|---|---|---|
| UC-01 | Register Account | FR-01, FR-02, FR-31 | CMP-01, CMP-02, CMP-11 | Section 3.2.2 |
| UC-02 | Log In | FR-03, FR-04, FR-23, NFR-15 | CMP-01, CMP-02, CMP-08, CMP-11 | Section 3.2.3 |
| UC-03 | Manage Profile | FR-05, FR-34 | CMP-01, CMP-02, CMP-03, CMP-11 | Section 3.2.4 |
| UC-04 | Create Activity Post | FR-06, FR-07, FR-35 | CMP-01, CMP-04, CMP-11 | Section 3.2.5 |
| UC-05 | Manage Own Posts | FR-07, FR-08, FR-28 | CMP-01, CMP-04, CMP-06, CMP-08, CMP-11 | Section 3.2.6 |
| UC-06 | Browse and Filter Feed | FR-10, FR-11, FR-12 | CMP-01, CMP-05, CMP-11 | Section 3.2.7 |
| UC-07 | Send Join Request | FR-13, FR-16, FR-18 | CMP-01, CMP-06, CMP-08, CMP-09, CMP-11 | Section 3.2.8 |
| UC-08 | Respond to Join Request | FR-14, FR-15, FR-18 | CMP-01, CMP-06, CMP-08, CMP-11 | Section 3.2.9 |
| UC-09 | Chat About the Meeting Point | FR-16, FR-17, FR-18, FR-33 | CMP-01, CMP-02, CMP-07, CMP-08, CMP-09, CMP-11 | Section 3.2.10 |
| UC-10 | Open a Notification | FR-18, FR-19 | CMP-01, CMP-08; source CMP-06, CMP-07, or CMP-09 | Section 3.2.11 |
| UC-11 | Block a Member | FR-20, FR-27, FR-30 | CMP-01, CMP-08, CMP-09, CMP-11 | Section 3.2.12 |
| UC-12 | Report a Member or Post | FR-21, FR-29 | CMP-01, CMP-09, CMP-11 | Section 3.2.13 |
| UC-13 | Review Reports and Suspend Account | FR-04, FR-22, FR-23, FR-27, FR-29, FR-31, FR-32 | CMP-01, CMP-02, CMP-06, CMP-08, CMP-09, CMP-11 | Section 3.2.14 |
| UC-14 | Delete the Day's Activities | FR-09, FR-16, FR-29, NFR-11, NFR-12 | CMP-02, CMP-07, CMP-09, CMP-10, CMP-11 | Section 3.2.15 |
| UC-15 | Reset Password | FR-01, FR-02, FR-24, NFR-15 | CMP-01, CMP-02, CMP-11 | Section 3.2.16 |
| UC-16 | Delete Account | FR-25, FR-27, FR-29 | CMP-01, CMP-03, CMP-06, CMP-08, CMP-11 | Section 3.2.17 |
| UC-17 | Withdraw Request or Cancel Match | FR-16, FR-18, FR-26, FR-27 | CMP-01, CMP-06, CMP-08, CMP-11 | Section 3.2.18 |

Device-token registration (FR-18) is a step of UC-02.

#### 3.2.2 UC-01 — Register Account

| Field | Description |
|---|---|
| **Use case ID** | UC-01 |
| **Use case name** | Register Account |
| **Related Project Plan task(s)** | T-02 / WBS-2.1, 2.3a, 2.3b |
| **Related functional requirement(s)** | FR-01, FR-02, FR-31 |
| **Actor(s)** | UT-01 — İTÜ member, UT-04 — E-mail service |
| **Participating components** | CMP-01, CMP-02, CMP-11 |
| **Pre-condition(s)** | No account exists for the address. |
| **Post-condition(s)** | An ACTIVE account exists and the member is logged in. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member
    participant UI as Mobile App (AuthScreens, AuthProvider)
    participant AR as AuthRouter
    participant RS as RegistrationService
    participant AS as AuthService
    participant ML as Mailer
    participant DB as PostgreSQL
    participant BR as Brevo

    M->>UI: Enter e-mail, password, display name
    UI->>UI: validateRegistration(input)
    UI->>AR: POST /auth/register {email, password, display_name}
    AR->>RS: register(email, password, display_name)
    RS->>RS: check_email(), check_password()
    alt Valid input and address free
        RS->>DB: INSERT user (PENDING) + profile
        RS->>RS: check_code_limit(email)
        RS->>DB: INSERT email_verification (otp_hash = HMAC-SHA256)
        RS->>ML: send_verification_code(to, code, 10)
        ML->>BR: HTTPS POST e-mail
        alt Brevo accepts
            BR-->>ML: 201
            RS-->>AR: normalized e-mail
            AR-->>UI: 201 {email}
            UI-->>M: Show code screen
            BR-->>M: E-mail with 6-digit code (İTÜ mailbox)
            M->>UI: Enter code
            UI->>AR: POST /auth/verify-email {email, code}
            AR->>RS: verify_email(email, code)
            RS->>DB: UPDATE attempts_count = attempts_count + 1 WHERE attempts_count < 5
            alt Code correct and not expired
                RS->>DB: user.status = ACTIVE, verified_at
                RS->>AS: start_session(user)
                AS->>DB: INSERT auth_session (refresh_token_hash)
                AS-->>RS: IssuedTokens
                RS-->>AR: IssuedTokens
                AR-->>UI: 200 {access_token, refresh_token, user}
                UI->>UI: SessionStore.save(refresh token, user)
                UI-->>M: Open Home
            else Wrong, expired, or 5 attempts used
                AR-->>UI: 400 INVALID_CODE / CODE_EXPIRED / TOO_MANY_ATTEMPTS
                UI-->>M: Explain and offer "Resend code"
            end
        else Brevo fails
            ML-->>RS: EmailDeliveryError
            AR-->>UI: 503 EMAIL_UNAVAILABLE
            UI-->>M: Account kept, try "Resend code" later
        end
    else Wrong domain or weak password
        AR-->>UI: 400 INVALID_EMAIL_DOMAIN / WEAK_PASSWORD
        UI-->>M: Show the rule
    else Address already registered
        AR-->>UI: 409 EMAIL_TAKEN
        UI-->>M: Offer login
    end
```

**Main success flow:** `RegistrationService` repeats the app's form checks (FR-01), creates a PENDING user with the role USER (the request has no role field, FR-31), stores the hash of a code valid for 10 minutes, and sends the code through Brevo. `verify_email` counts the attempt in one `UPDATE`, activates the account, and `start_session` returns the token pair.

**Alternative / exception flows:** Wrong domain or weak password: `400`, nothing stored. Address taken: `409 EMAIL_TAKEN`, login offered. Wrong or expired code: `400`; after 5 attempts only a new code helps. Too many code requests: `429 CODE_RATE_LIMITED`. Brevo down: `503`; the PENDING account is kept for a later resend.

#### 3.2.3 UC-02 — Log In

| Field | Description |
|---|---|
| **Use case ID** | UC-02 |
| **Use case name** | Log In |
| **Related Project Plan task(s)** | T-02 / WBS-2.2, 2.3a, 2.3b, 2.4 |
| **Related functional requirement(s)** | FR-03, FR-04, FR-23, NFR-15 |
| **Actor(s)** | UT-01 — İTÜ member, UT-02 — Administrator |
| **Participating components** | CMP-01, CMP-02, CMP-08, CMP-11 |
| **Pre-condition(s)** | The account exists and is verified. |
| **Post-condition(s)** | The user is signed in until logout, also after an app restart. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member / Administrator
    participant UI as Mobile App (AuthProvider)
    participant AR as AuthRouter
    participant AS as AuthService
    participant DB as PostgreSQL
    participant NR as NotificationRouter

    M->>UI: Enter e-mail and password
    UI->>AR: POST /auth/login {email, password}
    AR->>AS: login(email, password)
    AS->>DB: COUNT login_failures (last 15 min)
    alt 5 failures in 15 minutes
        AS-->>AR: LoginLocked(retry_after)
        AR-->>UI: 429 LOGIN_LOCKED + Retry-After
        UI-->>M: Try again in N minutes
    else Not locked
        AS->>DB: SELECT user by e-mail
        AS->>AS: verify_password(password, hash)
        alt Wrong credentials
            AS->>DB: INSERT login_failure
            AR-->>UI: 401 INVALID_CREDENTIALS
            UI-->>M: Generic error
        else Password correct
            AS->>AS: _check_status(user), lift_expired_suspension(user)
            alt Status PENDING or SUSPENDED
                AR-->>UI: 403 EMAIL_NOT_VERIFIED / ACCOUNT_SUSPENDED
                UI-->>M: Go to code entry / show suspension end
            else Status ACTIVE
                AS->>DB: INSERT auth_session, DELETE login_failures of e-mail
                AS-->>AR: IssuedTokens
                AR-->>UI: 200 {access_token, refresh_token, user{role}}
                UI->>UI: SessionStore.save(), set access token provider
                UI->>NR: POST /notifications/device-tokens {token, platform}
                NR-->>UI: 204
                UI-->>M: Open Home (admin screens if role ADMIN)
            end
        end
    end
```

**Main success flow:** `AuthService.login` checks the login lock, then the bcrypt hash and the status. For an ACTIVE account it opens a session, clears the failures, and returns the token pair (AD-02). The app stores the session, registers its FCM token (CMP-08), and shows the admin screens if the role is ADMIN; the API checks the role again on every admin call (FR-04).

**Alternative / exception flows:** Wrong credentials: a failure is stored, `401 INVALID_CREDENTIALS`. Unverified or suspended: `403`. Locked: `429 LOGIN_LOCKED`.

#### 3.2.4 UC-03 — Manage Profile

| Field | Description |
|---|---|
| **Use case ID** | UC-03 |
| **Use case name** | Manage Profile |
| **Related Project Plan task(s)** | T-03 / WBS-3.1, 3.2a, 3.2b |
| **Related functional requirement(s)** | FR-05, FR-34 |
| **Actor(s)** | UT-01 — İTÜ member |
| **Participating components** | CMP-01, CMP-02, CMP-03, CMP-11 |
| **Pre-condition(s)** | The member is logged in. |
| **Post-condition(s)** | The new values are shown after reopening the profile. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member
    participant UI as Mobile App (ProfileScreens, ProfileProvider)
    participant PR as ProfileRouter
    participant DEP as Dependencies (CurrentUser)
    participant PS as ProfileService
    participant DB as PostgreSQL

    M->>UI: Open Profile
    UI->>PR: GET /users/me/profile
    PR->>DEP: get_current_user(token)
    DEP-->>PR: User
    PR->>PS: own_profile(user)
    PS-->>PR: ProfileOut
    PR-->>UI: 200 profile
    UI-->>M: Show name, faculty, department, interests, preferences
    M->>UI: Edit and save
    UI->>PR: PATCH /users/me/profile {changed fields}
    PR->>PS: update_profile(user, ProfileUpdate)
    alt Valid changes
        PS->>PS: _canonical_categories(names)
        PS->>DB: UPDATE user_profiles
        PS-->>PR: ProfileOut
        PR-->>UI: 200 profile
        UI-->>M: Show saved values
    else Empty name, unknown category, or too many interests
        PR-->>UI: 400 DISPLAY_NAME_REQUIRED / UNKNOWN_CATEGORY or 422
        UI-->>M: Mark the field
    end
```

**Main success flow:** `CurrentUser` (CMP-02) identifies the member. On save, the app sends only changed fields; `update_profile` normalizes and stores them.

**Alternative / exception flows:** Empty name: `400 DISPLAY_NAME_REQUIRED`; unknown category `400`; other field errors `422`. Cancel: nothing is sent. Delete account: UC-16. Save fails: the form keeps the values for a retry.

#### 3.2.5 UC-04 — Create Activity Post

| Field | Description |
|---|---|
| **Use case ID** | UC-04 |
| **Use case name** | Create Activity Post |
| **Related Project Plan task(s)** | T-04 / WBS-4.1, 4.2, 4.3a, 4.3b |
| **Related functional requirement(s)** | FR-06, FR-07, FR-35 |
| **Actor(s)** | UT-01 — İTÜ member (post owner) |
| **Participating components** | CMP-01, CMP-04, CMP-11 |
| **Pre-condition(s)** | The member is logged in and on Home. |
| **Post-condition(s)** | An OPEN post is in the owner's list and in other members' feed. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member (owner)
    participant UI as Mobile App (CreateActivityScreen)
    participant VR as VenueRouter
    participant AR as ActivityRouter
    participant AS as ActivityService
    participant DB as PostgreSQL

    M->>UI: Tap Add Activity, choose category
    UI->>VR: GET /venues/?category=Library
    VR->>DB: SELECT venues of category
    VR-->>UI: 200 [{id, name, category}]
    M->>UI: Choose venue, date, window, note, publish
    UI->>UI: validatePost(draft)
    UI->>AR: POST /activities {category, venue_id, planned_date, start_time, end_time, note}
    AR->>AS: create_post(owner, ActivityCreate)
    AS->>AS: _resolve_category_and_venue()
    AS->>AS: validate_window(planned_date, start, end, now_local())
    AS->>AS: _check_no_overlap(owner, date, start, end)
    alt All rules pass
        AS->>DB: INSERT activity_post (OPEN)
        AS-->>AR: ActivityOut
        AR-->>UI: 201 post
        UI-->>M: Post shown in own list
    else Window invalid
        AR-->>UI: 422 PAST_WINDOW / START_IN_PAST / INVALID_WINDOW / CROSSES_MIDNIGHT
        UI-->>M: Explain the rule at the time field
    else Overlaps own open post
        AR-->>UI: 409 OVERLAPPING_POST
        UI-->>M: Name the other post
    end
```

**Main success flow:** The app loads the category's venues and pre-checks the draft; all fields are on one form, so publishing takes two screens (NFR-08). `create_post` resolves the category and venue, validates the window against the current Istanbul time, checks for an overlapping open post, and stores the OPEN post.

**Alternative / exception flows:** Invalid window: `422` with its code. Overlap: `409 OVERLAPPING_POST`. Unknown or mismatched category or venue: `422`.

#### 3.2.6 UC-05 — Manage Own Posts

| Field | Description |
|---|---|
| **Use case ID** | UC-05 |
| **Use case name** | Manage Own Posts |
| **Related Project Plan task(s)** | T-04 / WBS-4.2, 4.3b, 5.4, 8.4 |
| **Related functional requirement(s)** | FR-07, FR-08, FR-28 |
| **Actor(s)** | UT-01 — İTÜ member (post owner), UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-04, CMP-06, CMP-08, CMP-11 |
| **Pre-condition(s)** | The member has at least one post. |
| **Post-condition(s)** | The feed shows the change; a deleted post leaves no requests, match, or chat. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member (owner)
    participant UI as Mobile App (HomeScreen)
    participant AR as ActivityRouter
    participant AS as ActivityService
    participant MT as Matches
    participant DB as PostgreSQL
    participant NS as NotificationService

    M->>UI: Open own posts
    UI->>AR: GET /activities/mine
    AR->>AS: list_own_posts(owner)
    AS-->>AR: List~ActivityOut~
    AR-->>UI: 200 [post with status]
    alt Edit an OPEN post
        M->>UI: Change fields, save
        UI->>AR: PATCH /activities/{id} {changes}
        AR->>AS: update_post(owner, id, ActivityUpdate)
        AS->>AS: validate_window(), _check_no_overlap()
        alt Post OPEN and rules pass
            AS->>DB: UPDATE activity_post
            AR-->>UI: 200 post
        else Post not OPEN
            AR-->>UI: 409 POST_NOT_OPEN
        else Invalid window
            AR-->>UI: 422 code
        end
    else Delete a post
        M->>UI: Delete, confirm
        UI->>AR: DELETE /activities/{id}
        AR->>AS: delete_post(owner, id)
        AS->>DB: SELECT post FOR UPDATE, SELECT match FOR UPDATE
        opt Post is MATCHED
            AS->>MT: cancel_locked(post, match, owner, enforce_start=False)
            MT->>DB: DELETE match, request CANCELLED, post OPEN
            MT-->>AS: (requester, push data)
        end
        AS->>DB: DELETE post (cascade requests, chats, messages), COMMIT
        opt A match was cancelled
            AS->>MT: notify_cancelled(requester, data)
            MT->>NS: send_to_user(REQUEST_RESPONSE, status CANCELLED)
        end
        AR-->>UI: 204
        UI-->>M: Post removed from the list
    end
```

**Main success flow:** An OPEN post is edited with the creation rules. Deleting locks the post; a MATCHED post's match is cancelled first with `Matches.cancel_locked`, also after the start time (FR-28). The cascade removes requests, chats, and messages, and the requester of a cancelled match receives a `CANCELLED` push after the commit.

**Alternative / exception flows:** Deleting an OPEN post sends no push. A MATCHED post cannot be edited (`409 POST_NOT_OPEN`); the owner can cancel the match (UC-17) or delete the post. Invalid window: `422`, the old version stays. Another member's post: `404 POST_NOT_FOUND`.

#### 3.2.7 UC-06 — Browse and Filter Feed

| Field | Description |
|---|---|
| **Use case ID** | UC-06 |
| **Use case name** | Browse and Filter Feed |
| **Related Project Plan task(s)** | T-05 / WBS-5.1, 5.3a, 5.3b |
| **Related functional requirement(s)** | FR-10, FR-11, FR-12 |
| **Actor(s)** | UT-01 — İTÜ member (requester) |
| **Participating components** | CMP-01, CMP-05, CMP-11 |
| **Pre-condition(s)** | The member is logged in. |
| **Post-condition(s)** | The posts that match the filters are shown, newest first. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member
    participant UI as Mobile App (ActivityFeedScreen, JoinActivityProvider)
    participant FR as FeedRouter
    participant DB as PostgreSQL

    M->>UI: Tap Join Activity, choose filters
    UI->>FR: GET /activities?category=Library&from=18&to=24
    FR->>FR: validate filters, _decode_cursor(cursor)
    alt Filters valid
        FR->>DB: SELECT OPEN posts of others, window not ended, not blocked either way, filters, ORDER BY created_at DESC, id DESC LIMIT 21
        DB-->>FR: rows with owner_name
        FR-->>UI: 200 {items[20], next_cursor, has_more}
        alt Items found
            UI-->>M: Show cards
        else No items
            UI-->>M: Empty state: other filters or Add Activity
        end
        M->>UI: Scroll to the end
        UI->>FR: GET /activities?...&cursor=next_cursor
        FR-->>UI: 200 next page
        UI-->>M: Append cards
    else Unknown category or venue, bad hours or cursor
        FR-->>UI: 422 UNKNOWN_CATEGORY / UNKNOWN_VENUE / INVALID_HOUR_RANGE / INVALID_CURSOR
        UI-->>M: Reset filters
    end
```

**Main success flow:** `get_activity_feed` builds one query with the visibility rules and filters, reads one row more than the page size to set `has_more`, and returns 20 items with a cursor. Scrolling to the end sends the cursor back for the next page (AD-07).

**Alternative / exception flows:** No match: an empty page with a hint to change filters or create a post. Invalid filter or cursor: `422`, filters reset.

#### 3.2.8 UC-07 — Send Join Request

| Field | Description |
|---|---|
| **Use case ID** | UC-07 |
| **Use case name** | Send Join Request |
| **Related Project Plan task(s)** | T-05, T-07 / WBS-5.2, 5.3a, 5.3b, 7.1 |
| **Related functional requirement(s)** | FR-13, FR-16, FR-18 |
| **Actor(s)** | UT-01 — İTÜ member (requester), UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-06, CMP-08, CMP-09, CMP-11 |
| **Pre-condition(s)** | The member views another, unblocked member's OPEN post. |
| **Post-condition(s)** | A PENDING request exists with its chat, which starts with the request message; the owner is notified. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor R as Member (requester)
    participant UI as Mobile App (ActivityDetailScreen)
    participant JR as JoinRequestRouter
    participant MOD as Moderation
    participant DB as PostgreSQL
    participant NS as NotificationService
    participant F as FCM

    R->>UI: Write message, tap Send join request
    UI->>JR: POST /activities/{id}/requests {request_message}
    JR->>DB: SELECT post FOR UPDATE
    alt Own post
        JR-->>UI: 403 CANNOT_REQUEST_OWN_ACTIVITY
    else Post not OPEN or deleted
        JR-->>UI: 409 ACTIVITY_NOT_OPEN / 404 ACTIVITY_NOT_FOUND
        UI-->>R: Informed, back to feed
    else Post OPEN
        JR->>MOD: is_blocked_between(requester, owner)
        alt Blocked either way
            JR-->>UI: 403 JOIN_REQUEST_NOT_ALLOWED
        else Not blocked
            JR->>DB: SELECT pending request of requester
            alt Pending request exists
                JR-->>UI: 409 REQUEST_ALREADY_EXISTS
                UI-->>R: Show existing request
            else No pending request
                JR->>DB: INSERT join_request (PENDING), chat, first message = request_message, COMMIT
                JR->>NS: send_to_user(owner, JOIN_REQUEST {activity_id, request_id, chat_id})
                NS->>F: send_message(token, payload)
                JR-->>UI: 201 request + chat_id
                UI-->>R: Show request as pending, chat available
            end
        end
    end
```

**Main success flow:** `create_join_request` locks the post (AD-08) and refuses the owner's own post, a closed post, a blocked pair (CMP-09 helper), and a second pending request. It then inserts the request, its chat, and the first message in one transaction (FR-13, FR-16). After the commit, the owner receives a `JOIN_REQUEST` push (FR-18).

**Alternative / exception flows:** Pending request exists: `409 REQUEST_ALREADY_EXISTS`; a new request after a rejection is allowed. Post closed or deleted: `409` or `404`. Blocked pair or own post: `403`. Push fails: logged; the request stays valid. Withdrawal: UC-17.

#### 3.2.9 UC-08 — Respond to Join Request

| Field | Description |
|---|---|
| **Use case ID** | UC-08 |
| **Use case name** | Respond to Join Request |
| **Related Project Plan task(s)** | T-05, T-07 / WBS-5.2, 5.3a, 5.3b, 7.1 |
| **Related functional requirement(s)** | FR-14, FR-15, FR-18 |
| **Actor(s)** | UT-01 — İTÜ member (post owner), UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-06, CMP-08, CMP-11 |
| **Pre-condition(s)** | The owner has an OPEN post with a PENDING request. |
| **Post-condition(s)** | Accept: the post is MATCHED, the chosen request ACCEPTED, all others REJECTED. Reject: the request is REJECTED, the post stays OPEN. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor O as Member (owner)
    participant UI as Mobile App (RequestsScreen)
    participant JR as JoinRequestRouter
    participant DB as PostgreSQL
    participant NS as NotificationService

    O->>UI: Open request inbox
    UI->>JR: GET /activities/{id}/requests
    JR-->>UI: 200 [request, chat_id, requester_profile]
    UI-->>O: Show messages and profiles
    alt Accept
        O->>UI: Accept a request
        UI->>JR: POST /requests/{id}/accept
        JR->>DB: SELECT post FOR UPDATE, SELECT pending requests FOR UPDATE
        alt Request still PENDING, post OPEN, requester ACTIVE
            JR->>DB: chosen ACCEPTED, others REJECTED, post MATCHED, INSERT match, COMMIT
            loop Each requester of the post
                JR->>NS: send_to_user(REQUEST_RESPONSE, ACCEPTED or REJECTED)
            end
            JR-->>UI: 200 {request_id, match_id, chat_id}
            UI-->>O: Post matched, open chat
        else Request withdrawn, post not open, requester suspended, or race
            JR-->>UI: 409 REQUEST_NOT_PENDING / ACTIVITY_NOT_OPEN / REQUESTER_NOT_ACTIVE / MATCH_CREATION_CONFLICT
            UI-->>O: No longer valid, reload inbox
        end
    else Reject
        O->>UI: Reject a request
        UI->>JR: POST /requests/{id}/reject
        JR->>DB: lock post and request, request REJECTED, COMMIT
        JR->>NS: send_to_user(requester, REQUEST_RESPONSE REJECTED)
        JR-->>UI: 200 {request_id}
    end
```

**Main success flow:** The inbox shows each request with the requester's profile (FR-14). On accept, the post and its pending requests are locked (AD-08); in one transaction the chosen request becomes ACCEPTED, the others REJECTED, the post MATCHED, and the match is inserted (FR-15). Every requester then receives a push.

**Alternative / exception flows:** Reject: the request becomes REJECTED and its chat read-only; the post stays OPEN. Request withdrawn, requester suspended, or a parallel accept won: `409`, inbox reloaded. Not the owner: `403 NOT_ACTIVITY_OWNER`.

#### 3.2.10 UC-09 — Chat About the Meeting Point

| Field | Description |
|---|---|
| **Use case ID** | UC-09 |
| **Use case name** | Chat About the Meeting Point |
| **Related Project Plan task(s)** | T-06, T-07 / WBS-6.1, 6.2a, 6.2b, 2.5 |
| **Related functional requirement(s)** | FR-16, FR-17, FR-18, FR-33 |
| **Actor(s)** | UT-01 — İTÜ member (owner or requester), UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-02, CMP-07, CMP-08, CMP-09, CMP-11 |
| **Pre-condition(s)** | The actor is a participant of the request the chat belongs to; the activity exists. |
| **Post-condition(s)** | Both members see the same messages, each stored once, until 23:59. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor S as Member (sender)
    participant UI as Sender app (chat client)
    participant CR as ChatRouter
    participant AS as AuthService
    participant CA as ChatAccessModule
    participant CS as ChatService
    participant CM as ConnectionManager
    participant DB as PostgreSQL
    participant P as Partner app
    participant NS as NotificationService

    S->>UI: Open chat
    UI->>CR: GET /chats/{id}/messages?after_id=0
    CR-->>UI: 200 [messages, oldest first]
    UI->>CR: connect WSS /ws/chats/{id}
    UI->>CR: {"type":"auth","token":"access JWT"}
    CR->>AS: user_for_access_token(token)
    CR->>CA: resolve_chat_access(chat_id, user_id)
    alt No access (not participant, inactive, blocked)
        CR-->>UI: close 4403 (4401 bad token, 4404 no chat)
    else Readable
        CR->>CM: connect(chat_id, user_id, socket)
        CR-->>UI: {"type":"auth_ok"}
        S->>UI: Type message
        UI->>CR: {"type":"message","client_message_id":"c-1","content":"..."}
        CR->>CA: resolve_chat_access(chat_id, user_id)
        alt Writable
            CR->>CS: save_message(chat_id, sender, "c-1", content)
            CS->>DB: INSERT once per (chat, sender, client_message_id)
            CS-->>CR: (message, duplicate)
            CR-->>UI: {"type":"ack","duplicate":false,"message":{...}}
            CR->>CM: send_to_others(chat_id, socket, message frame)
            alt Partner connected
                CM-->>P: {"type":"message","message":{...}}
            else Partner offline
                CR->>NS: send_to_user(partner, MESSAGE {chat_id})
            end
        else Read only (rejected, cancelled, partner inactive)
            CR-->>UI: {"type":"error","code":"CHAT_READ_ONLY"}
            UI-->>S: Chat is read-only
        end
    end
```

**Main success flow:** The app loads the history, opens the WebSocket, and authenticates with the first frame (AD-04). `resolve_chat_access` checks participation, status, and blocks; the socket is then registered. Each message is checked again, stored once per `client_message_id`, acknowledged, and pushed to the partner's open sockets (NFR-07); an offline partner receives a `MESSAGE` push instead.

**Alternative / exception flows:** Rejected or cancelled meanwhile: `CHAT_READ_ONLY`; the history stays readable. 23:29 warning (FR-33): shown by the app, Planned (WBS-2.5). At 23:59: `activity_ended` and close `4410` (UC-14). Connection lost: the client resends unacknowledged messages and loads missed ones (NFR-10; app side Planned, WBS-6.2b).

#### 3.2.11 UC-10 — Open a Notification

| Field | Description |
|---|---|
| **Use case ID** | UC-10 |
| **Use case name** | Open a Notification |
| **Related Project Plan task(s)** | T-07 / WBS-7.1, 7.2 |
| **Related functional requirement(s)** | FR-18, FR-19 |
| **Actor(s)** | UT-01 — İTÜ member, UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-08; source component CMP-06, CMP-07, or CMP-09 |
| **Pre-condition(s)** | Notifications are allowed and the device token is registered. |
| **Post-condition(s)** | The related screen is shown with current data. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    participant SRC as Backend component (CMP-06 / CMP-07 / CMP-09)
    participant NS as NotificationService
    participant F as FCM
    actor M as Member
    participant PN as Mobile App (PushNotifications)
    participant NAV as AppNavigator
    participant API as Backend REST

    SRC->>NS: send_to_user(user, payload {type, data IDs})
    NS->>F: send_message(token, payload)
    alt Token valid
        F-->>M: Push shown on the device
        M->>PN: Tap notification
        PN->>PN: routeForNotification(data)
        alt Signed in
            PN->>NAV: navigate(Requests / RequestResult / Chat, IDs)
            NAV->>API: GET inbox, /requests/sent, or /chats/{id}/messages
            alt Data still exists
                API-->>NAV: 200 current data
                NAV-->>M: Show screen
            else Activity deleted
                API-->>NAV: 404
                NAV-->>M: Message and Home
            end
        else Signed out
            PN->>NAV: open Login, remember target
            NAV-->>M: After login, show target screen
        end
    else Token invalid
        F-->>NS: InvalidTokenError
        NS->>NS: delete push_token
    end
```

**Main success flow:** A component calls `send_to_user` after its commit. On a tap, `routeForNotification` maps `JOIN_REQUEST` to the inbox, `REQUEST_RESPONSE` to the request result, and `MESSAGE` to the chat, and the screen loads current data from the API (AD-11).

**Alternative / exception flows:** Signed out: login first, then the target screen. Activity deleted: `404`, message and Home.

#### 3.2.12 UC-11 — Block a Member

| Field | Description |
|---|---|
| **Use case ID** | UC-11 |
| **Use case name** | Block a Member |
| **Related Project Plan task(s)** | T-08 / WBS-8.1, 8.2a, 8.2b, 5.4, 8.4 |
| **Related functional requirement(s)** | FR-20, FR-27, FR-30 |
| **Actor(s)** | UT-01 — İTÜ member, UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-08, CMP-09, CMP-11 |
| **Pre-condition(s)** | The member views another member's profile, post, or chat. |
| **Post-condition(s)** | The two members cannot see or contact each other; their chats are deleted, pending requests rejected, and their match cancelled. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member (blocker)
    participant UI as Mobile App (ModerationScreens)
    participant MR as ModerationRouter
    participant MOD as Moderation
    participant DB as PostgreSQL
    participant NS as NotificationService

    M->>UI: Tap Block
    UI-->>M: Explain effects, ask to confirm
    M->>UI: Confirm
    UI->>MR: POST /blocks {user_id}
    MR->>MOD: block(blocker, blocked_id)
    alt Self or unknown member
        MR-->>UI: 400 CANNOT_BLOCK_SELF / 404 USER_NOT_FOUND
    else Already blocked
        MOD-->>MR: False
        MR-->>UI: 200
    else New block
        MOD->>DB: INSERT block
        loop Each request between the two
            MOD->>DB: DELETE chat and messages
            alt Request PENDING
                MOD->>DB: request REJECTED
            else Request ACCEPTED
                MOD->>DB: DELETE match, request CANCELLED, post OPEN
            end
        end
        MOD->>DB: COMMIT
        loop Each affected request of the blocked member
            MOD->>NS: send_to_user(blocked, REQUEST_RESPONSE REJECTED or CANCELLED)
        end
        MR-->>UI: 201
        UI-->>M: Member blocked
    end
```

**Main success flow:** After confirmation, `Moderation.block` stores the block and, in the same transaction, deletes the chats between the two members, rejects their pending requests, and cancels their match (FR-27). The blocked member then receives an ordinary "declined" or "cancelled" push; the block is never named (FR-20).

**Alternative / exception flows:** Report and block: the report is sent first so its evidence includes the chat. Unblock (FR-30): `DELETE /blocks/{user_id}`; deleted items are not restored.

#### 3.2.13 UC-12 — Report a Member or Post

| Field | Description |
|---|---|
| **Use case ID** | UC-12 |
| **Use case name** | Report a Member or Post |
| **Related Project Plan task(s)** | T-08 / WBS-8.1, 8.2a, 8.2b, 4.4 |
| **Related functional requirement(s)** | FR-21, FR-29 |
| **Actor(s)** | UT-01 — İTÜ member |
| **Participating components** | CMP-01, CMP-09, CMP-11 |
| **Pre-condition(s)** | The member views another member's profile, post, or chat. |
| **Post-condition(s)** | A PENDING report with its evidence is in the admin list and survives the 23:59 run. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member (reporter)
    participant UI as Mobile App (ReportScreen)
    participant MR as ModerationRouter
    participant MOD as Moderation
    participant DB as PostgreSQL

    M->>UI: Tap Report, choose reason, optional details
    alt No reason chosen
        UI-->>M: Ask to select a reason
    else Reason chosen
        UI->>MR: POST /reports {reported_user_id or post_id, reason, details}
        MR->>MOD: create_report(reporter, ReportRequest)
        alt Post given
            MOD->>DB: SELECT post, reported = post owner
        end
        alt Self, unknown member or post, owner mismatch
            MR-->>UI: 400 CANNOT_REPORT_SELF / POST_OWNER_MISMATCH or 404
        else Valid
            MOD->>DB: SELECT both users FOR UPDATE
            MOD->>MOD: _build_evidence(reporter, reported, post_id)
            MOD->>DB: read post, profile, messages between the two
            MOD->>DB: INSERT report (PENDING, evidence JSONB), COMMIT
            MR-->>UI: 201 {id, status}
            UI-->>M: Report sent
        end
    end
```

**Main success flow:** For a post, the reported member is its owner. `create_report` locks both users, builds the evidence (post, profile, and messages between the two), and stores it apart from the reporter's text (FR-29). The report survives the post's deletion.

**Alternative / exception flows:** No reason: the app asks for one. Invalid target: `400` or `404`.

#### 3.2.14 UC-13 — Review Reports and Suspend Account

| Field | Description |
|---|---|
| **Use case ID** | UC-13 |
| **Use case name** | Review Reports and Suspend Account |
| **Related Project Plan task(s)** | T-08 / WBS-8.1, 8.2a, 8.2b, 8.3 |
| **Related functional requirement(s)** | FR-04, FR-22, FR-23, FR-27, FR-29, FR-31, FR-32 |
| **Actor(s)** | UT-02 — Administrator, UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-02, CMP-06, CMP-08, CMP-09, CMP-11 |
| **Pre-condition(s)** | The administrator is logged in. |
| **Post-condition(s)** | The report is RESOLVED or DISMISSED and its evidence removed; a suspended member has no session, open post, pending request, or match. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor A as Administrator
    participant UI as Mobile App (ModerationScreens, admin)
    participant AR as AdminRouter
    participant DEP as Dependencies (AdminUser)
    participant MOD as Moderation
    participant MT as Matches
    participant AS as AuthService
    participant DB as PostgreSQL
    participant NS as NotificationService

    A->>UI: Open report list
    UI->>AR: GET /admin/reports?status=open
    AR->>DEP: require_role(ADMIN)
    alt Not an administrator
        DEP-->>UI: 403 FORBIDDEN
    else Administrator
        AR->>MOD: list_reports("open")
        AR-->>UI: 200 [reports, oldest first]
        A->>UI: Open a report
        UI->>AR: GET /admin/reports/{id}
        AR->>MOD: report_detail(id)
        AR-->>UI: 200 report + post + earlier reports + evidence
        alt Suspend
            A->>UI: Choose Suspend and duration
            UI->>AR: POST /admin/reports/{id}/suspend {duration}
            AR->>MOD: suspend_from_report(admin, id, duration)
            MOD->>MOD: suspend_user(admin, reported, duration)
            MOD->>DB: status SUSPENDED, suspended_until
            loop Each match of the member
                MOD->>MT: cancel_locked(post, match, member, enforce_start=False)
            end
            MOD->>DB: DELETE pending requests sent, DELETE open posts
            MOD->>AS: revoke_all_sessions(member)
            AS->>DB: revoke sessions, COMMIT
            loop Each cancelled match
                MOD->>MT: notify_cancelled(partner, data)
                MT->>NS: send_to_user(REQUEST_RESPONSE CANCELLED)
            end
            MOD->>DB: report RESOLVED, evidence NULL, reviewed_by, COMMIT
            AR-->>UI: 200 report (RESOLVED)
        else Dismiss
            A->>UI: Dismiss
            UI->>AR: POST /admin/reports/{id}/dismiss
            AR->>MOD: dismiss_report(admin, id)
            MOD->>DB: report DISMISSED, evidence NULL, COMMIT
            AR-->>UI: 200 report (DISMISSED)
        end
    end
```

**Main success flow:** Every `/admin` route requires `AdminUser` (FR-04, AD-03). The administrator sees open reports, oldest first, with the evidence (FR-29). On "Suspend", `suspend_user` sets the status and end time, cancels the member's matches (also after the start time), deletes their pending requests and open posts, and revokes their sessions (FR-23). The report becomes RESOLVED.

**Alternative / exception flows:** Dismiss: DISMISSED, evidence removed. Lift: `POST /admin/users/{id}/lift-suspension`. Promote (FR-32) and the first-administrator command (FR-31): Planned (WBS-8.3). Non-admin: `403`. Report handled: `409`.

#### 3.2.15 UC-14 — Delete the Day's Activities

| Field | Description |
|---|---|
| **Use case ID** | UC-14 |
| **Use case name** | Delete the Day's Activities |
| **Related Project Plan task(s)** | T-04 / WBS-4.2, 4.4, 11.3 |
| **Related functional requirement(s)** | FR-09, FR-16, FR-29, NFR-11, NFR-12 |
| **Actor(s)** | UT-03 — System scheduler |
| **Participating components** | CMP-02, CMP-07, CMP-09, CMP-10, CMP-11 |
| **Pre-condition(s)** | It is 23:59 Istanbul time, or the server starts after a missed run. |
| **Post-condition(s)** | Nothing of the day remains; later posts and reports are unchanged. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    participant L as Lifespan (app/main.py)
    participant C as Cleanup
    participant DB as PostgreSQL
    participant CM as ConnectionManager
    participant MOD as Moderation
    participant AS as AuthService
    participant P as Open chat sockets

    L->>C: create_task(run_forever())
    C->>C: run_once(day) for each missed day (catch-up)
    loop Every day
        C->>C: sleep until next_run_at(now) = 23:59
        C->>C: run_once(target date)
        C->>DB: SELECT posts with planned_date up to day
        alt Posts found
            loop Each post
                C->>DB: _chat_ids_of_post(post)
                C->>DB: DELETE post (cascade requests, match, chats, messages)
                alt Commit succeeds
                    C->>CM: notify_activity_ended_threadsafe(chat_ids)
                    CM-->>P: {"type":"activity_ended"}, close 4410
                else Error
                    C->>DB: ROLLBACK, log, next run retries
                end
            end
        else No posts
            C->>C: nothing to delete
        end
        C->>MOD: purge_report_evidence() (older than 7 days)
        C->>AS: delete_old_security_records() (codes, sessions, login failures)
        C->>C: log counts
    end
```

**Main success flow:** At start, `run_forever` catches up every missed day (NFR-11) and then waits for 23:59. `run_once` deletes each post planned for that day or earlier in its own transaction; the cascade removes requests, match, chats, and messages (FR-09). Open chats receive `activity_ended` and close with `4410` (FR-16). Old evidence and security records are then removed.

**Alternative / exception flows:** No posts: only the clean-ups run. Server asleep at 23:59: the catch-up deletes the posts at the next start; a planned wake-up call at 23:40 and 23:50 prevents this (WBS-11.3). One post fails: it is rolled back and retried at the next run; the others are deleted.

#### 3.2.16 UC-15 — Reset Password

| Field | Description |
|---|---|
| **Use case ID** | UC-15 |
| **Use case name** | Reset Password |
| **Related Project Plan task(s)** | T-02 / WBS-2.4, 2.5 |
| **Related functional requirement(s)** | FR-01, FR-02, FR-24, NFR-15 |
| **Actor(s)** | UT-01 — İTÜ member, UT-04 — E-mail service |
| **Participating components** | CMP-01, CMP-02, CMP-11 |
| **Pre-condition(s)** | A verified account exists; the member is on the login screen. |
| **Post-condition(s)** | The password is changed; earlier sessions are ended; only this device is signed in. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member
    participant UI as Mobile App (AuthScreens)
    participant AR as AuthRouter
    participant PRS as PasswordResetService
    participant RS as RegistrationService
    participant AS as AuthService
    participant ML as Mailer
    participant DB as PostgreSQL
    participant BR as Brevo

    M->>UI: Tap Forgot password, enter e-mail
    UI->>AR: POST /auth/password-reset/request {email}
    AR->>PRS: request_reset(email)
    alt Verified account exists
        PRS->>RS: check_code_limit(email)
        PRS->>DB: INSERT email_verification (code hash)
        PRS->>ML: send_password_reset_code(to, code, 10)
        ML->>BR: HTTPS POST e-mail
    else Unknown address
        PRS->>PRS: do nothing
    end
    AR-->>UI: 204 (same answer in both cases)
    M->>UI: Enter code and new password
    UI->>AR: POST /auth/password-reset/confirm {email, code, new_password}
    AR->>PRS: confirm_reset(email, code, new_password)
    PRS->>RS: check_password(new_password)
    PRS->>RS: use_latest_code(email, code)
    alt Code and password valid
        PRS->>DB: UPDATE password_hash, DELETE login_failures
        PRS->>AS: revoke_all_sessions(user)
        AR-->>UI: 204
        UI->>AR: POST /auth/login {email, new_password}
        AR-->>UI: 200 token response
        UI-->>M: Signed in, Home
    else Wrong or expired code, weak password
        AR-->>UI: 400 INVALID_CODE / CODE_EXPIRED / TOO_MANY_ATTEMPTS / WEAK_PASSWORD
        UI-->>M: Explain, stay on form
    end
```

**Main success flow:** `request_reset` answers `204` for any address. For a verified account it applies the code limits, stores a code hash, and sends the code through `Mailer`. `confirm_reset` checks the new password and the code, stores the new hash, clears login failures, and revokes all sessions (FR-24). The app then logs in. Screens: Planned (WBS-2.5).

**Alternative / exception flows:** Wrong or expired code: as in UC-01. Weak password: `400 WEAK_PASSWORD`. Unknown address: the same `204`, no e-mail. Too many requests: `429`. E-mail service down: `503`.

#### 3.2.17 UC-16 — Delete Account

| Field | Description |
|---|---|
| **Use case ID** | UC-16 |
| **Use case name** | Delete Account |
| **Related Project Plan task(s)** | T-03 / WBS-5.4, 2.5 |
| **Related functional requirement(s)** | FR-25, FR-27, FR-29 |
| **Actor(s)** | UT-01 — İTÜ member, UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-03, CMP-06, CMP-08, CMP-11 |
| **Pre-condition(s)** | The member is logged in and on Profile. |
| **Post-condition(s)** | No personal data of the member remains; partners of cancelled matches are notified. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member
    participant UI as Mobile App (ProfileScreens)
    participant PR as ProfileRouter
    participant AD as AccountDeletion
    participant MT as Matches
    participant DB as PostgreSQL
    participant NS as NotificationService

    M->>UI: Tap Delete account
    UI-->>M: Explain what is deleted, ask for password
    M->>UI: Enter password, confirm
    UI->>PR: DELETE /users/me {password}
    PR->>AD: delete_account(member, password)
    AD->>DB: SELECT user FOR UPDATE
    alt Wrong password
        PR-->>UI: 401 INVALID_CREDENTIALS
        UI-->>M: Back to confirmation
    else Member in an open report
        PR-->>UI: 409 ACCOUNT_DELETION_UNAVAILABLE
        UI-->>M: Try again later
    else Allowed
        loop Each matched post of the member
            AD->>DB: SELECT post FOR UPDATE, SELECT match FOR UPDATE
            AD->>MT: cancel_locked(post, match, member, enforce_start=False)
        end
        AD->>DB: DELETE email_verifications, DELETE user (cascade), COMMIT
        loop Each cancelled match
            AD->>MT: notify_cancelled(partner, data)
            MT->>NS: send_to_user(REQUEST_RESPONSE CANCELLED)
        end
        PR-->>UI: 204
        UI->>UI: SessionStore.clear()
        UI-->>M: Signed out, Welcome screen
    end
```

**Main success flow:** `delete_account` locks the user, checks the password, cancels every match of the member with the shared helper, deletes the verification codes, and deletes the user; the cascade removes the profile, sessions, tokens, posts, requests, chats, messages, and blocks (FR-25). Partners are notified. The screen is Planned (WBS-2.5).

**Alternative / exception flows:** Wrong password: `401`, nothing changes. Cancel: nothing is sent. Member in an open report: `409 ACCOUNT_DELETION_UNAVAILABLE` until reports are kept with `ON DELETE SET NULL` (deviation X6, Appendix A.8).

#### 3.2.18 UC-17 — Withdraw Request or Cancel Match

| Field | Description |
|---|---|
| **Use case ID** | UC-17 |
| **Use case name** | Withdraw Request or Cancel Match |
| **Related Project Plan task(s)** | T-05, T-07 / WBS-5.4, 8.4 |
| **Related functional requirement(s)** | FR-16, FR-18, FR-26, FR-27 |
| **Actor(s)** | UT-01 — İTÜ member (requester or owner), UT-05 — Push notification service |
| **Participating components** | CMP-01, CMP-06, CMP-08, CMP-11 |
| **Pre-condition(s)** | A PENDING request (requester) or a match (either member). |
| **Post-condition(s)** | Withdraw: the request and its chat are gone. Cancel: the request is CANCELLED, the post OPEN, the chat read-only, and the other member notified. |

**Sequence diagram:**

```mermaid
sequenceDiagram
    actor M as Member (requester or owner)
    participant UI as Mobile App (RequestsScreen, HomeScreen)
    participant JR as JoinRequestRouter
    participant MT as Matches
    participant DB as PostgreSQL
    participant NS as NotificationService

    alt Withdraw a pending request
        M->>UI: Tap Withdraw request
        UI->>JR: DELETE /requests/{id}
        JR->>DB: SELECT post FOR UPDATE, SELECT request FOR UPDATE
        alt Own PENDING request
            JR->>DB: DELETE request (cascade chat, messages), COMMIT
            JR-->>UI: 204
            UI-->>M: Request removed
        else Not PENDING
            JR-->>UI: 409 REQUEST_NOT_PENDING
        else Not own or missing
            JR-->>UI: 404 REQUEST_NOT_FOUND
        end
    else Cancel a match
        M->>UI: Tap Cancel match, confirm
        UI->>JR: POST /matches/{id}/cancel
        JR->>DB: SELECT post FOR UPDATE, SELECT match FOR UPDATE
        JR->>MT: cancel_locked(post, match, actor, enforce_start=True)
        alt Before start time, actor is participant
            MT->>DB: DELETE match, request CANCELLED, post OPEN
            JR->>DB: COMMIT
            JR->>MT: notify_cancelled(other member, data)
            MT->>NS: send_to_user(REQUEST_RESPONSE CANCELLED)
            JR-->>UI: 204
            UI-->>M: Match cancelled, chat read-only
        else Window started
            MT-->>JR: MatchError 409 ACTIVITY_STARTED
            JR-->>UI: 409 ACTIVITY_STARTED
            UI-->>M: Explain
        else Not a participant or not active
            JR-->>UI: 403 MATCH_FORBIDDEN / 409 MATCH_NOT_ACTIVE
        end
    end
```

**Main success flow:** Withdraw (FR-26): the requester deletes their PENDING request, and the cascade deletes its chat. Cancel (FR-27): either member cancels before the window starts; `cancel_locked` deletes the match and sets the request CANCELLED and the post OPEN. The chat stays read-only; the other member is notified.

**Alternative / exception flows:** Window started: `409 ACTIVITY_STARTED`. Request no longer pending: `409`. Another member's request or match: `404` or `403`.

### 3.3 Data Flow Diagrams

The DFDs of Requirements Analysis Section 5.3 are updated. External entities are rectangles, processes are circles, and data stores are cylinders; every flow is one-way and named, and names are the same on every level.

#### 3.3.1 Level 0 — Context Diagram

```mermaid
flowchart LR
    M["Member"]
    A["Administrator"]
    E["E-mail service"]
    F["Push notification service (FCM)"]
    C["Clock / scheduler"]
    S(("0<br/>CampusMatcher<br/>system"))
    M -->|"registration, credentials, reset request,<br/>profile, account deletion, device token,<br/>post details, filters, join request, decision,<br/>withdraw/cancel, messages, block, unblock, report"| S
    S -->|"session token, profile, own post list,<br/>feed, inbox, request status, messages,<br/>chat history, activity-ended notice"| M
    A -->|"decisions, suspensions, lifts"| S
    S -->|"reports with evidence,<br/>suspension results"| A
    S -->|"codes"| E
    S -->|"payloads"| F
    C -->|"23:59 / start-up trigger"| S
```

**Diagram notes:** Process 0 is the whole system: the app, the backend, and the database. The **member** sends account data, activity data, messages, and block and report data, and receives the session token, profile, posts, feed, inbox, request status, chat content, and the "activity ended" notice. The **administrator** sends decisions, suspensions, and lifts and receives reports with evidence and suspension results. The system sends codes to the **e-mail service** and payloads to the **push service**; how these reach the member is outside the system, so it is not drawn. The **clock** sends the 23:59 trigger and, at start-up, the catch-up trigger.

#### 3.3.2 Level 1 — Main System Processes

```mermaid
flowchart LR
    M["Member"]
    A["Administrator"]
    E["E-mail service"]
    F["Push service (FCM)"]
    C["Clock / scheduler"]
    P1(("1.0<br/>Manage accounts<br/>and profiles"))
    P2(("2.0<br/>Manage activity<br/>posts"))
    P3(("3.0<br/>Handle feed and<br/>join requests"))
    P4(("4.0<br/>Relay chat<br/>messages"))
    P5(("5.0<br/>Send<br/>notifications"))
    P6(("6.0<br/>Moderate"))
    P7(("7.0<br/>Delete the day's<br/>activities"))
    D1[("D1 Users, profiles,<br/>and sessions")]
    D2[("D2 E-mail verifications")]
    D3[("D3 Venue catalog")]
    D4[("D4 Activity posts")]
    D5[("D5 Join requests and matches")]
    D6[("D6 Chats and messages")]
    D7[("D7 Blocks")]
    D8[("D8 Reports")]
    D9[("D9 Push tokens")]
    D10[("D10 Login failures")]

    M -->|"registration, credentials, reset request,<br/>profile, account deletion, device token"| P1
    P1 -->|"session token, profile"| M
    P1 -->|"codes"| E
    P1 -->|"accounts, profiles, sessions"| D1
    D1 -->|"account, session"| P1
    P1 -->|"code hashes"| D2
    D2 -->|"latest code hash"| P1
    P1 -->|"failed logins"| D10
    D10 -->|"failure count"| P1
    P1 -->|"device tokens"| D9
    D8 -->|"open report check"| P1
    P1 -->|"deleted posts"| D4
    P1 -->|"cancelled matches,<br/>deleted requests"| D5
    P1 -->|"deleted chats"| D6
    P1 -->|"deleted blocks"| D7
    P1 -->|"cancel events"| P5

    M -->|"post details"| P2
    P2 -->|"own post list"| M
    D3 -->|"categories, venues"| P2
    P2 -->|"posts"| D4
    D4 -->|"own posts"| P2
    P2 -->|"cancelled match"| D5
    P2 -->|"cancel events"| P5

    M -->|"filters, join request,<br/>decision, withdraw/cancel"| P3
    P3 -->|"feed, inbox,<br/>request status"| M
    D4 -->|"open posts, post time window"| P3
    P3 -->|"post status"| D4
    D7 -->|"blocked pairs"| P3
    D1 -->|"owner names, requester profiles"| P3
    P3 -->|"requests, matches"| D5
    D5 -->|"requests, matches"| P3
    P3 -->|"request chat with first message,<br/>deleted chat"| D6
    P3 -->|"request events"| P5

    M -->|"messages"| P4
    P4 -->|"messages, chat history,<br/>activity-ended notice"| M
    P4 -->|"stored messages"| D6
    D6 -->|"chat history"| P4
    D5 -->|"request status"| P4
    D4 -->|"post status"| P4
    D7 -->|"blocked pairs"| P4
    P4 -->|"message events"| P5

    D9 -->|"tokens"| P5
    P5 -->|"payloads"| F
    P5 -->|"invalid tokens removed"| D9

    M -->|"block, unblock, report"| P6
    A -->|"decisions, suspensions, lifts"| P6
    P6 -->|"reports with evidence,<br/>suspension results"| A
    P6 -->|"reports, evidence"| D8
    D8 -->|"open reports"| P6
    P6 -->|"blocks"| D7
    D7 -->|"block list"| P6
    P6 -->|"status, revoked sessions"| D1
    D1 -->|"reported profile"| P6
    D4 -->|"reported post"| P6
    D6 -->|"messages for evidence"| P6
    P6 -->|"rejections, cancellations,<br/>deleted requests"| D5
    P6 -->|"deleted open posts"| D4
    P6 -->|"deleted chats"| D6
    P6 -->|"cancel events"| P5

    C -->|"23:59 / start-up trigger"| P7
    D4 -->|"posts of the day"| P7
    P7 -->|"delete day"| D4
    P7 -->|"delete day"| D5
    P7 -->|"delete day"| D6
    P7 -->|"expire evidence"| D8
    P7 -->|"delete old codes"| D2
    P7 -->|"delete old sessions"| D1
    P7 -->|"delete old failures"| D10
    P7 -->|"ended chat IDs"| P4
```

| Process ID | Process name | Input data flows | Output data flows | Related data store(s) | Related FR / UC ID(s) |
|---|---|---|---|---|---|
| 1.0 | Manage accounts and profiles | Registration, credentials, reset request, profile, account deletion, device token (Member) | Session token, profile (Member); codes (E-mail service); cancel events (5.0) | D1, D2, D4–D10 | FR-01–FR-05, FR-24, FR-25, FR-31, FR-34, NFR-15 / UC-01–UC-03, UC-15, UC-16 |
| 2.0 | Manage activity posts | Post details (Member) | Own post list (Member); cancel events (5.0) | D3, D4, D5 | FR-06–FR-08, FR-28, FR-35 / UC-04, UC-05 |
| 3.0 | Handle feed and join requests | Filters, join request, decision, withdraw/cancel (Member) | Feed, inbox, request status (Member); request events (5.0) | D1, D4, D5, D6, D7 | FR-10–FR-16, FR-26, FR-27 / UC-06–UC-08, UC-17 |
| 4.0 | Relay chat messages | Messages (Member); ended chat IDs (7.0) | Messages, chat history, activity-ended notice (Member); message events (5.0) | D4, D5, D6, D7 | FR-16, FR-17, NFR-07, NFR-10 / UC-09 |
| 5.0 | Send notifications | Request, message, and cancel events (1.0, 2.0, 3.0, 4.0, 6.0) | Payloads (Push service) | D9 | FR-18, FR-19 / UC-10 |
| 6.0 | Moderate | Block, unblock, report (Member); decisions, suspensions, lifts (Administrator) | Reports with evidence, suspension results (Administrator); cancel events (5.0) | D1, D4–D8 | FR-20–FR-23, FR-29, FR-30, FR-32 / UC-11–UC-13 |
| 7.0 | Delete the day's activities | 23:59 or start-up trigger (Clock) | Ended chat IDs (4.0) | D1, D2, D4, D5, D6, D8, D10 | FR-09, FR-16, FR-29, NFR-11, NFR-12 / UC-14 |

**Diagram notes:** **1.0** keeps accounts (D1), codes (D2), failed logins (D10), and device tokens (D9); an account deletion checks D8 and removes the member's data from D4–D7. **2.0** reads the catalog (D3) and keeps the posts (D4); deleting a matched post cancels its match in D5. **3.0** builds the feed and handles requests; it is decomposed in Section 3.3.3. **4.0** checks the request and post status (D5, D4) and blocks (D7), stores and relays messages (D6), and forwards the "activity ended" notice. **5.0** turns events into payloads with the tokens of D9 and removes invalid tokens. **6.0** stores blocks and reports with evidence copied from D1, D4, and D6; a block or suspension also changes D1, D4, D5, and D6. **7.0** deletes the day's data and old records and tells 4.0 which chats ended.

**Balancing with Level 0:** every Level 0 flow appears with the same name at Level 1: the member flows are split among 1.0, 2.0, 3.0, 4.0, and 6.0, the administrator flows go to and from 6.0, codes leave 1.0, payloads leave 5.0, and the trigger enters 7.0. Level 1 adds no external flow.

#### 3.3.3 Level 2 — Process 3.0 Handle Feed and Join Requests

| Field | Description |
|---|---|
| **Parent process ID and name** | 3.0 — Handle feed and join requests |
| **Related Project Plan subtask** | T-05 / WBS-5.1, WBS-5.2, WBS-5.4 |
| **Related use case(s)** | UC-06, UC-07, UC-08, UC-17 |
| **Related functional requirement(s)** | FR-10–FR-16, FR-26, FR-27 |
| **Reason for decomposition** | It holds the concurrency rules (one match per post), the chat lifecycle that changed after the analysis, and block filtering. |

```mermaid
flowchart LR
    M["Member"]
    P5(("5.0<br/>Send notifications"))
    P31(("3.1<br/>Build filtered<br/>feed"))
    P32(("3.2<br/>Create and list<br/>join requests"))
    P33(("3.3<br/>Accept or<br/>reject"))
    P34(("3.4<br/>Withdraw or<br/>cancel match"))
    D1[("D1 Users, profiles,<br/>and sessions")]
    D4[("D4 Activity posts")]
    D5[("D5 Join requests and matches")]
    D6[("D6 Chats and messages")]
    D7[("D7 Blocks")]

    M -->|"filters"| P31
    D4 -->|"open posts"| P31
    D7 -->|"blocked pairs"| P31
    D1 -->|"owner names"| P31
    P31 -->|"feed"| M

    M -->|"join request"| P32
    D4 -->|"open posts"| P32
    D7 -->|"blocked pairs"| P32
    D5 -->|"pending and sent requests"| P32
    P32 -->|"pending request"| D5
    P32 -->|"request chat with first message"| D6
    P32 -->|"request status"| M
    P32 -->|"request events"| P5

    D5 -->|"pending requests"| P33
    D1 -->|"requester profiles"| P33
    P33 -->|"inbox"| M
    M -->|"decision"| P33
    P33 -->|"match, accepted and<br/>rejected requests"| D5
    P33 -->|"post status: MATCHED"| D4
    P33 -->|"request events"| P5

    M -->|"withdraw/cancel"| P34
    D4 -->|"post time window"| P34
    D5 -->|"requests, matches"| P34
    P34 -->|"deleted request,<br/>CANCELLED request, deleted match"| D5
    P34 -->|"post status: OPEN"| D4
    P34 -->|"deleted chat (withdraw only)"| D6
    P34 -->|"request status"| M
    P34 -->|"request events"| P5
```

| Subprocess ID | Subprocess name | Input data | Output data | Purpose |
|---|---|---|---|---|
| 3.1 | Build filtered feed | Filters: category, hours, venue, page cursor (Member); open posts (D4); blocked pairs (D7); owner names (D1) | Feed (Member) | Selects OPEN, unexpired posts of other, unblocked members that match the filters, 20 a page (CMP-05). |
| 3.2 | Create and list join requests | Join request (Member); open posts (D4); blocked pairs (D7); pending and sent requests (D5) | Pending request (D5); request chat with first message (D6); request status (Member); request events (5.0) | Checks the post, blocks, and duplicates; creates the request and its chat in one transaction; lists sent requests (CMP-06). |
| 3.3 | Accept or reject | Decision (Member); pending requests (D5); requester profiles (D1) | Inbox (Member); match, accepted and rejected requests (D5); post status MATCHED (D4); request events (5.0) | Turns the owner's decision into one match and rejections of the others (CMP-06). |
| 3.4 | Withdraw or cancel match | Withdraw/cancel (Member); post time window (D4); requests, matches (D5) | Deleted request or match, CANCELLED request (D5); deleted chat (D6, withdraw only); post status OPEN (D4); request status (Member); request events (5.0) | Withdraws a pending request or cancels a match before the window starts (CMP-06). |

**Diagram notes:** **3.1** only reads. **3.2** checks D4, D7, and D5, writes the request (D5) and its chat (D6), and sends a `JOIN_REQUEST` event. **3.3** shows the inbox from D5 and D1; on accept it writes the match and request statuses (D5) and sets the post MATCHED (D4); it writes nothing to D6 because the chat already exists. **3.4** reads the window (D4) and the request or match (D5); a withdrawal deletes the request and its chat, while a cancellation deletes the match, sets the request CANCELLED and the post OPEN, and leaves the chat read-only.

**Balancing with Level 1:** every flow of 3.0 appears in 3.1–3.4 under the same name or split into its named parts (e.g. "open posts, post time window" from D4); no flow is added.

#### 3.3.4 DFD Updates from Requirements Analysis

| Diagram / process affected | Change from Requirements Analysis | Reason for change | Related requirement or design component |
|---|---|---|---|
| Level 1 / 3.0; Level 2 / 3.2–3.4 | Modified: 3.2 writes the request chat to D6; no chat flow from 3.3; "deleted chat" only on withdrawal. | Chat created with the request, read-only after a cancellation (#48). | FR-15, FR-16, FR-26, FR-27 / CMP-06, CMP-07 |
| Level 1, Level 2 / 3.1–3.3 | Added: owner names and requester profiles (D1); pending and sent requests (D5). | Feed and inbox content; duplicate check. | FR-10, FR-13, FR-14 / CMP-05, CMP-06 |
| Level 1 / D10, 1.0 | Added: D10 Login failures; reset request, account deletion, D8 check, deletions in D4–D7. | Login lock, password reset, account deletion. | NFR-15, FR-24, FR-25 / CMP-02, CMP-03 |
| Level 1 / 2.0, 4.0, 5.0 | Added: cancelled match and cancel events (2.0); access checks on D4, D5, D7, ended chat IDs, activity-ended notice (4.0); invalid tokens removed (5.0). | Matched-post deletion; chat access and 23:59 closing; token clean-up. | FR-16, FR-18, FR-28 / CMP-04, CMP-07, CMP-08 |
| Level 1 / 6.0, 7.0 | Added: evidence from D1, D4, D6, suspension deletions, lifts (6.0); clean-up of D1, D2, D10 and start-up trigger (7.0). | Evidence, suspension, security clean-up, catch-up. | FR-09, FR-23, FR-29, NFR-11 / CMP-09, CMP-10 |
| Level 0, Level 1 | Modified: flows one-way and named alike; flows between external entities removed. | DFD notation and balancing. | — |
