# Software Engineering — Requirements Analysis

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Requirements Analysis |
| **Project title** | CampusMatcher |
| **Group name / number** | Group B.B.F |
| **Group members** | Enes Durukan — 150230100, Erinç Özarı — 150190060, Mohammed Alashi — 150240935, Ali Çetin — 150190741, İbrahim Meral — 150220101 |
| **Instructor** | Prof. Dr. Tolga Ovatman, Assoc. Prof. Dr. Ayşe Tosun |
| **Submission date** | 2026-11-27 |
| **Document version** | 1.0 |

---

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|---|---|---|---|---|
| Req. Spec. 1.0 | 2026-11-06 | Group B.B.F | All | Added | First Requirements Specification (Charter v1.1, Project Plan v1.3). |
| Req. Spec. 1.1 | 2026-11-27 | Group B.B.F | 2, 3 | Updated | Customer (TA) review of PR #11: FR-24–FR-35 and NFR-15 added. Linked to Project Plan v1.4. |
| 1.0 | 2026-11-27 | Group B.B.F | 1–3 | Updated | Shortened for the 7,500-word limit (Gherkin criteria folded into the verification column, compact use cases). No requirement removed or renumbered. |
| 1.0 | 2026-11-27 | Group B.B.F | 4, 5 | Added | User Interface Model (ten mock-ups); ER model, data formats, DFD Levels 0–2. |
| 1.0 | 2026-11-28 | Group B.B.F | 1–5 | Updated | Data model aligned with the database (new ERD, AUTH_SESSION, chat per match, no SUSPENSION table); statuses MATCHED, REJECTED, CANCELLED; report evidence instead of snapshots; app screenshots in Section 4. |

---

## 1. Introduction

**Project.** CampusMatcher is a mobile app that helps İTÜ students and staff find companions for campus activities: library, gym, and cafeteria. A member publishes an activity post (**Add Activity**) with a category, an İTÜ venue, a date, and a time window, or browses others' posts (**Join Activity**) and sends a join request with a message. When the owner accepts, the two are matched and agree on the meeting point in the chat. At 23:59, the day's activities are deleted with their requests and chats. Administrators review reports and suspend accounts.

**Purpose.** This document extends the Requirements Specification with the user interface model and the flow diagrams. It is the basis for the Design Specification and the acceptance tests. Every requirement is linked to a task (`T-##`), a deliverable (`D-##`), and WBS activities of Project Plan v1.4.

**Conventions.** "Shall" marks a Must requirement and "should" a Should or Could one. MoSCoW priorities: a requirement is **Must** only if the core flow (register, publish, join, match, chat, end-of-day deletion) or member safety fails without it. All times are Istanbul time.

| Term | Meaning |
|---|---|
| Post status | OPEN: in the feed, accepts requests. MATCHED: has a match, not in the feed. CLOSED: no longer accepts requests (for example, window ended). |
| Join request | Request with a message to a post owner; states: PENDING, ACCEPTED, REJECTED, CANCELLED. A withdrawn request is deleted. |
| Match | An accepted request; belongs to one post only. Its chat is created with it. |
| Report evidence | Copy of the reported post, profile, and chat messages, kept with a report until it is handled (at most 7 days). |

**Overview.** Section 2 gives the requirements; Section 3 the users, scenarios, user stories, and use cases; Section 4 the screens; Section 5 the data model and data flow diagrams.

---

## 2. System Requirements

### 2.1 Functional Requirements

| ID | Task | Deliverable | Functional requirement | Priority | Verification / acceptance condition |
|---|---|---|---|---|---|
| FR-01 | T-02 | D-01, D-02, D-03 | The system shall register a person with an `@itu.edu.tr` address, a password, and a display name, and reject other domains and passwords under 8 characters or without a letter and a digit. | Must | Valid registration accepted; `gmail.com`, "abc12", and "abcdefgh" rejected with the rule shown. |
| FR-02 | T-02 | D-01, D-02 | The system shall activate an account only after the e-mailed one-time code is entered. A code is valid for 10 minutes and 5 wrong attempts; a new code invalidates the old one; at most 1 code per minute and 5 per hour. | Must | Unverified login refused; expired, over-attempted, and replaced codes rejected; second request within a minute refused. |
| FR-03 | T-02 | D-01, D-02 | The system shall let a verified member log in, stay signed in between launches, and log out. | Must | Session survives app restart; wrong credentials rejected. |
| FR-04 | T-02 | D-02 | The system shall restrict administrator functions to administrators. | Must | Member, missing, expired, and wrong-role tokens refused. |
| FR-05 | T-03 | D-01, D-02 | The system shall let a member view and update their display name and faculty/department. | Must | Changes shown after reopening. |
| FR-06 | T-04 | D-01, D-02, D-03 | The system shall let a member create a post with a category (library, gym, cafeteria), a venue from that category's İTÜ list, a planned date, a time window, and an optional note. | Must | Post appears in own list and in others' feed. |
| FR-07 | T-04 | D-02 | The system shall reject a post whose window has passed, ends before it starts, or crosses midnight (latest end 23:59). | Must | "22:00–01:00" and "19:00–18:00" rejected with an explanation. |
| FR-08 | T-04 | D-01, D-02 | The system shall let an owner list, edit, and delete open posts; deleting removes its requests. | Must | Edits visible in feed; deleted post and its requests gone. |
| FR-09 | T-04 | D-02, D-03 | The system shall delete at 23:59 all posts planned for that day with their requests, matches, and chats, and keep later posts and reports. | Must | Nothing of that day remains; later posts and open reports unchanged. |
| FR-10 | T-05 | D-01, D-02 | The system shall show a paged feed, newest first, of other members' open, unexpired posts, excluding blocked members. | Must | Feed contains exactly these posts, in order. |
| FR-11 | T-05 | D-01, D-02 | The system shall filter the feed by category and hour range, also combined. | Must | Each filter returns only matching posts. |
| FR-12 | T-05 | D-01, D-02 | The system should filter the feed by venue, also combined with other filters. | Should | Only posts at the venue returned. |
| FR-13 | T-05 | D-01, D-02 | The system shall let a member send a join request with a message to another member's open post, at most one request per post. | Must | Owner sees the request; duplicate and own-post requests rejected. |
| FR-14 | T-05 | D-01, D-02 | The system shall show the owner incoming requests with message and requester profile and let them accept or reject. | Must | Status becomes ACCEPTED or REJECTED. |
| FR-15 | T-05 | D-02, D-03 | On accept, the system shall create a match and its chat, set the post to MATCHED, and reject the post's other pending requests. | Must | Post leaves feed; others see "rejected". |
| FR-16 | T-06 | D-01, D-02 | On accept, the system shall create the match's chat, starting with the request message, for the two matched members only; it is deleted when the match is cancelled or at 23:59, even if in use ("This activity has ended"). | Must | No chat before acceptance; first message is the request; open chat closes at 23:59. |
| FR-17 | T-06 | D-01, D-02 | The system shall deliver chat messages in real time to an online recipient and keep them until the activity is deleted. | Must | Message appears on the other device without refresh. |
| FR-18 | T-07 | D-01, D-02 | The system shall send push notifications for a new request, an accept or reject, a cancelled match, and a new message. | Must | Each event notifies a test device. |
| FR-19 | T-07 | D-01 | Tapping a notification should open the related screen (inbox, result, or chat). | Should | Each type opens its screen. |
| FR-20 | T-08 | D-01, D-02 | The system shall let a member block another: both stop seeing each other's posts and cannot send requests or messages; pending requests between them are rejected and their match is cancelled (FR-27). The blocked member is not told. | Must | Hidden posts, refused requests/messages, cancelled match verified both ways. |
| FR-21 | T-08 | D-01, D-02 | The system shall let a member report a member or post with a reason from a list and an optional description, and save its evidence (FR-29). | Must | Report and evidence appear in the admin list. |
| FR-22 | T-08 | D-01, D-02 | The system shall let an administrator list open reports with their evidence, suspend the reported account for 1 day, 7 days, or permanently, or dismiss the report, and lift a suspension early. | Must | 7-day suspension marks report handled; lifted member can log in. |
| FR-23 | T-08 | D-02 | On suspension, the system shall sign the member out, block login until the suspension ends (1 and 7 days end automatically), delete their open posts and pending requests, and cancel their matches (FR-27), even after the window started. | Must | Login refused; posts/requests deleted; other member notified, post reopened. |
| FR-24 | T-02 | D-01, D-02 | The system shall let a member reset a forgotten password with an e-mailed code (limits of FR-02) and a new password (rule of FR-01), ending all sessions. | Must | Reset works; expired code rejected; other device signed out. |
| FR-25 | T-03 | D-01, D-02 | The system should let a member delete their account after password confirmation, deleting profile, posts, requests, and chats and cancelling active matches; reports stay until handled. | Should | Login impossible; posts gone; matched member notified. |
| FR-26 | T-05 | D-01, D-02 | The system shall let a requester withdraw a pending request; the request is deleted. | Must | Owner no longer sees it; requester can request again. |
| FR-27 | T-05 | D-01, D-02 | The system shall let the owner or requester cancel a match before the window starts: the match and its chat are deleted, the request becomes CANCELLED, the post returns to OPEN, and the other member is notified. | Must | Post back in feed; chat gone for both; cancellation after start refused. |
| FR-28 | T-04 | D-01, D-02 | The system shall let an owner delete a matched post: the match is cancelled (requester notified), then the post is deleted with its requests and chats. | Must | Requester notified; nothing remains. |
| FR-29 | T-08 | D-02 | The system shall save a report's evidence (reported post, profile, chat messages between the two members) with the report, keep it through the 23:59 run, and delete it when the report is handled or after 7 days. | Must | Evidence visible next day; gone after handling or 7 days. |
| FR-30 | T-08 | D-01, D-02 | The system should show a member's block list and let them unblock. | Should | Posts visible again; deleted items not restored. |
| FR-31 | T-02 | D-02 | The system shall not allow registration as administrator; the first administrator is created at deployment by a server command on a verified account. | Must | Registration API accepts no role; command grants access. |
| FR-32 | T-08 | D-01, D-02 | The system should let an administrator promote another verified member. | Could | Promoted member has admin functions after next login. |
| FR-33 | T-06 | D-01 | The app should warn in an open chat 30 minutes before the 23:59 deletion. | Could | Warning shown at 23:29. |
| FR-34 | T-03 | D-01, D-02 | The system should let a member add interests and activity preferences. | Should | Saved values shown after reopening. |
| FR-35 | T-04 | D-02 | The system should reject a post overlapping another open post of the same member. | Should | Rejection names the other post. |

**Functional requirement notes:**
- One post leads to at most one match (group matching is not specified).
- A chat exists only for a match: before acceptance, the owner reads the request message in the inbox.
- A post whose window has ended leaves the feed but stays stored until 23:59 of its day.
- Venues come only from the İTÜ list; no location data is used.
- Block, suspension, and account deletion cancel matches like FR-27, also after the window has started.
- **Won't:** GPS, swipe/automatic matching, friend system, chat history, web client, store publishing. **Could:** group matching and admin statistics, only if scheduled.

### 2.2 Non-functional Requirements

| ID | Quality attribute | Non-functional requirement | Applies to | Verification / measurement |
|---|---|---|---|---|
| NFR-01 | Security | Passwords shall be stored only as bcrypt hashes. (Must) | FR-01, FR-03 | Code review and database check. |
| NFR-02 | Security | All app–server traffic, including chat, shall use HTTPS/WSS. (Must) | Whole system | Configuration check; plain HTTP refused. |
| NFR-03 | Security | Access tokens shall expire; protected functions shall reject missing, expired, or wrong-role tokens. (Must) | FR-03, FR-04 | Automated authorization tests. |
| NFR-04 | Privacy | Members shall read only their own chats; only administrators shall see reports and their evidence. (Must) | FR-16, FR-22, FR-29 | Tests with a third member and a non-admin. |
| NFR-05 | Performance | The API should answer 95% of requests within 500 ms with 100 concurrent users. (Should) | Whole system | Staging load test (WBS-10.3). |
| NFR-06 | Performance | The feed should load and filter within 1 s with 500 open posts. (Should) | FR-10–FR-12 | Load test with fixture posts. |
| NFR-07 | Performance | A chat message shall reach an online recipient within 2 s. (Must) | FR-17 | Timing assertion in chat tests. |
| NFR-08 | Usability | Publishing a post should take under 30 s and at most two screens; finding a post at most two filter selections. (Should) | FR-06, FR-11 | Usability test with five İTÜ members. |
| NFR-09 | Usability | Screens should follow the style guide; every error message should say what went wrong and how to fix it. (Should) | Mobile app | Review against `mobile/STYLE_GUIDE.md`. |
| NFR-10 | Reliability | The chat should reconnect automatically and deliver messages written offline. (Should) | FR-17 | Network-off/on test. |
| NFR-11 | Reliability | A 23:59 run missed during downtime shall run at the next server start. (Must) | FR-09 | Restart-over-midnight test. |
| NFR-12 | Privacy | No GPS data shall be collected and no activity or chat history kept after the planned day, except the evidence of open reports (max 7 days). (Must) | Whole system | Data-model review; FR-09 tests. |
| NFR-13 | Portability | The app shall run on Android and iOS from one code base. (Must) | Mobile app | Release tested on both in Expo Go. |
| NFR-14 | Maintainability | Every change shall be reviewed in a PR; backend coverage ≥ 70%; shared lint rules. (Must) | Whole system | CI reports (WBS-11.1). |
| NFR-15 | Security | 5 failed logins in 15 minutes shall lock login for 15 minutes; over 100 requests a minute shall get `429`. (Must) | FR-02, FR-03, FR-24 | Automated rate-limit tests. |

**Notes / assumptions:** Thresholds come from Project Plan Section 1.4 and are measured on staging.

---

## 3. Use Cases

### 3.1 User Types

| ID | User type / actor | Description and responsibilities | Goals / typical actions | Related requirements |
|---|---|---|---|---|
| UT-01 | İTÜ member | Verified student or staff member; in an activity either **post owner** or **requester**. | Register, manage account, publish posts, browse, request, answer, cancel, chat, block, report. | FR-01–FR-21, FR-24–FR-28, FR-30, FR-33–FR-35 |
| UT-02 | Administrator | Member with the admin role; first one created by server command. | Review reports, suspend, lift, dismiss, promote. | FR-04, FR-22, FR-23, FR-29, FR-31, FR-32 |
| UT-03 | System scheduler | Server job (secondary actor). | Delete the day's activities at 23:59; remove report evidence older than 7 days. | FR-09, FR-29 |
| UT-04 | E-mail service | External system. | Deliver verification and reset codes. | FR-02, FR-24 |
| UT-05 | Push notification service | Firebase Cloud Messaging. | Deliver notifications. | FR-18, FR-19 |

**Access distinctions:** Without an account, a person can only register and verify. Students and staff have equal rights. An administrator is a member with moderation rights, never chosen at registration. A suspended member cannot log in; a blocked member cannot reach the blocker.

### 3.2 User Scenarios

#### Personas

| ID | Persona | User type | Goals and context | Needs or constraints |
|---|---|---|---|---|
| P-01 | Zeynep Kaya | UT-01 (student) | Third-year Computer Engineering student who studies at Mustafa İnan Library in the evenings. | Wants a study partner at the same time; little time to search. |
| P-02 | Mert Demir | UT-01 (staff) | Research assistant preparing for his qualifying exam, long hours on campus. | Wants company without sharing location or building a network. |
| P-03 | Elif Aydın | UT-02 | Platform administrator who checks reports daily. | Needs evidence at a glance to decide fairly. |

#### Scenario Narratives

**SC-01 — Joining CampusMatcher** · P-01 · FR-01–FR-03, FR-05, FR-34
Zeynep's Gmail address is refused; with her İTÜ address she enters the e-mailed six-digit code and is logged in. She adds her department and interests and is still signed in the next day.

**SC-02 — Publishing a library session** · P-01 · FR-06–FR-08
Zeynep taps **Add Activity**, picks Library, Mustafa İnan Library, today, 19:00–23:00, and a note. Her first end time, 18:00, is rejected with an explanation; she fixes it and publishes.

**SC-03 — Finding a partner** · P-02 · FR-10–FR-13, FR-18
Mert filters the feed by Library and "after 18:00", opens Zeynep's post, and sends "I am studying for an exam too, can I join you?". Zeynep gets a notification.

**SC-04 — Matching and meeting point** · P-01, P-02 · FR-14–FR-19
Zeynep taps the notification, sees Mert's request and profile, and accepts; her post leaves the feed and another requester is rejected. The new chat starts with Mert's message, and they agree on "second floor, near the entrance".

**SC-05 — End of day** · P-01 · FR-09
At 23:59 Thursday's post, request, and chat are deleted; Zeynep's post for next Tuesday stays.

**SC-06 — Unwanted messages** · P-01, P-03 · FR-20–FR-23, FR-29
A member sends Zeynep a rude request. She reports and blocks them; the request is rejected. The next morning Elif sees the report with its evidence and suspends the account for 7 days.

**SC-07 — Plans change** · P-01, P-02 · FR-26–FR-28
Mert withdraws a pending gym request. Later Zeynep's midterm moves, so she cancels her match with Mert before 19:00; the chat is deleted, the post reopens, and Mert is notified. She then deletes the post.

**SC-08 — Forgotten password** · P-02 · FR-24, NFR-15
Mert taps **Forgot password**, receives a code, has "mert" rejected as too short, sets a valid password, and his tablet session is signed out.

#### User Stories Linked to the Project Plan

| User story ID | Scenario ID | WBS activity ID | User story | Related requirements |
|---|---|---|---|---|
| — | — | WBS-1.1–1.3 | Technical foundation (scaffolds, schema, API contract); no user story. | NFR-13, NFR-14 |
| US-01 | SC-01 | WBS-2.1, 2.3a, 2.3b | As an İTÜ member, I want to register with my İTÜ address so that only verified members use the platform. | FR-01, FR-02, FR-31 |
| US-02 | SC-01 | WBS-2.2, 2.3a, 2.3b | As a member, I want to stay signed in so that I do not type my password every time. | FR-03, FR-04 |
| US-03 | SC-01 | WBS-3.1, 3.2a, 3.2b | As a member, I want to keep my profile up to date so that others know whom they meet. | FR-05, FR-34 |
| US-04 | SC-02 | WBS-4.1, 4.2, 4.3a, 4.3b, 4.4 | As a member, I want to publish an activity with a venue and time window so that others there can join me. | FR-06, FR-07, FR-35 |
| US-05 | SC-02, SC-07 | WBS-4.2, 4.3b, 5.4, 8.4 | As a post owner, I want to edit or delete my posts so that my plans stay correct. | FR-08, FR-28 |
| US-06 | SC-05 | WBS-4.2 | As a member, I want a day's activities deleted at its end so that no history of my whereabouts is kept. | FR-09 |
| US-07 | SC-03 | WBS-5.1, 5.3a, 5.3b | As a member, I want to filter the feed by activity and hour so that I quickly find a fitting plan. | FR-10–FR-12 |
| US-08 | SC-03 | WBS-5.2, 5.3a, 5.3b | As a member, I want to send a join request with a message so that the owner knows why I want to join. | FR-13 |
| US-09 | SC-04 | WBS-5.2, 5.3a, 5.3b | As a post owner, I want to accept or reject requests so that I decide who joins. | FR-14, FR-15 |
| US-10 | SC-04 | WBS-6.1, 6.2a, 6.2b, 2.5 | As a matched member, I want to chat so that we agree on the exact meeting point. | FR-16, FR-17, FR-33 |
| US-11 | SC-03, SC-04 | WBS-7.1, 7.2 | As a member, I want notifications about requests and messages so that I answer in time. | FR-18, FR-19 |
| US-12 | SC-06 | WBS-8.1, 8.2a, 8.2b, 5.4, 8.3, 8.4 | As a member, I want to block someone so that they cannot see my posts or contact me. | FR-20, FR-30 |
| US-13 | SC-06 | WBS-8.1, 8.2a, 8.2b, 4.4, 8.4 | As a member, I want to report a member or post so that administrators can act. | FR-21, FR-29 |
| US-14 | SC-06 | WBS-8.1, 8.2a, 8.2b, 8.3, 8.4 | As an administrator, I want to review reports and suspend accounts so that the platform stays safe. | FR-22, FR-23, FR-32 |
| US-15 | SC-08 | WBS-2.4, 2.5 | As a member who forgot my password, I want to reset it by e-mail code so that I regain access. | FR-24, NFR-15 |
| US-16 | — | WBS-5.4, 2.5 | As a member, I want to delete my account so that my data is removed. | FR-25 |
| US-17 | SC-07 | WBS-5.4, 8.4 | As a requester or owner, I want to withdraw a request or cancel a match so that the other member knows early. | FR-26, FR-27 |
| — | — | WBS-9.1, 9.2 | UI/UX design; defines the screens of Section 4. | NFR-08, NFR-09 |
| — | — | WBS-10.x, 11.x, 12.x | Testing, CI/CD, documentation; no user story. | NFR-02, NFR-03, NFR-05–NFR-07, NFR-10, NFR-11, NFR-14 |

### 3.3 Use Case Diagrams

Diagrams are drawn with Mermaid (sources in `docs/images/requirements-analysis/src/`). Lines join actors to their use cases; a dashed «extend» arrow marks an optional use case started from another.

#### 3.3.1 Whole-System Use Case Diagram

![Whole-system use case diagram](images/requirements-analysis/uc-whole.png)

**Notes:** The member takes part in all use cases except UC-13 (administrator, a specialized member) and UC-14 (scheduler). The e-mail service serves UC-01 and UC-15, the push service UC-07–UC-10 and UC-17. Tasks T-02–T-08 are all represented.

#### 3.3.2 Accounts and Profiles

![Accounts and profiles use case diagram](images/requirements-analysis/uc-accounts.png)

**Covered:** T-02, T-03 / FR-01–FR-05, FR-24, FR-25, FR-31, FR-34 / UC-01–UC-03, UC-15, UC-16. Password reset and account deletion are «extend» relations of login and profile; the first administrator is created by a server command.

#### 3.3.3 Activity Posts

![Activity posts use case diagram](images/requirements-analysis/uc-posts.png)

**Covered:** T-04 / FR-06–FR-09, FR-28, FR-35 / UC-04, UC-05, UC-14.

#### 3.3.4 Feed, Join Requests, and Matching

![Feed and join requests use case diagram](images/requirements-analysis/uc-feed.png)

**Covered:** T-05 / FR-10–FR-15, FR-26, FR-27 / UC-06–UC-08, UC-17. Sending a request is an optional continuation of browsing.

#### 3.3.5 Chat and Notifications

![Chat and notifications use case diagram](images/requirements-analysis/uc-chat.png)

**Covered:** T-06, T-07 / FR-16–FR-19, FR-33 / UC-09, UC-10. Messages trigger notifications that lead back to the chat or request.

#### 3.3.6 Safety and Moderation

![Safety and moderation use case diagram](images/requirements-analysis/uc-safety.png)

**Covered:** T-08 / FR-20–FR-23, FR-29, FR-30, FR-32 / UC-11–UC-13. Block and report can also start from a chat (extend UC-09).

### 3.4 Use Cases

#### 3.4.1 Use Case Coverage Matrix

| Project Plan task ID | Functional requirement ID(s) | Use case ID(s) | Scenario ID(s) |
|---|---|---|---|
| T-01 System foundation | — (NFR-13, NFR-14) | — | — |
| T-02 Registration, authentication | FR-01–FR-04, FR-24, FR-31 | UC-01, UC-02, UC-15 | SC-01, SC-08 |
| T-03 Profile management | FR-05, FR-25, FR-34 | UC-03, UC-16 | SC-01 |
| T-04 Activity posts | FR-06–FR-09, FR-28, FR-35 | UC-04, UC-05, UC-14 | SC-02, SC-05, SC-07 |
| T-05 Feed and join requests | FR-10–FR-15, FR-26, FR-27 | UC-06–UC-08, UC-17 | SC-03, SC-04, SC-07 |
| T-06 In-app messaging | FR-16, FR-17, FR-33 | UC-09 | SC-04 |
| T-07 Push notifications | FR-18, FR-19 | UC-10 (and UC-07–UC-09, UC-17) | SC-03, SC-04 |
| T-08 Safety and moderation | FR-20–FR-23, FR-29, FR-30, FR-32 | UC-11–UC-13 | SC-06 |
| T-09 to T-12 | — (NFRs) | All (screens, tests) | — |

#### 3.4.2 UC-01 — Register Account
**Goal:** create a verified account. **Actors:** UT-01 (unregistered), UT-04. **Task:** T-02. **FR:** FR-01, FR-02.
**Pre-condition:** no account exists for the address.
**Main flow:** 1. Actor opens registration. 2. System asks for e-mail, password, name. 3. Actor enters them. 4. System checks domain and password rule and creates an unverified account. 5. System e-mails a 10-minute code. 6. Actor enters the code. 7. System activates the account and logs the member in.
**Alternative flows:** A1 (4) wrong domain or weak password → rule explained, back to 3. A2 (4) address already registered → login offered, ends. A3 (7) wrong code → retry; 5 failures need a new code. A4 (7) expired code → new code offered, back to 5. A5 new code requested too often → refused with the wait time.
**Exception:** E1 (5) e-mail service down → account kept unverified; resend later.
**Post-condition:** a verified account exists and the member is logged in.

#### 3.4.3 UC-02 — Log In
**Goal:** sign in. **Actors:** UT-01, UT-02. **Task:** T-02. **FR:** FR-03, FR-04, FR-23, NFR-15.
**Pre-condition:** account exists and is verified.
**Main flow:** 1. Actor enters e-mail and password. 2. System checks credentials and status. 3. System signs in, keeps the session, opens Home.
**Alternative flows:** A1 (2) wrong credentials → generic error, back to 1. A2 (2) unverified → UC-01 step 6. A3 (2) suspended → refused with end date. A4 log out from Profile → session ends. A5 (2) 5 failures in 15 min → 15-minute lock. A6 (1) forgot password → UC-15.
**Exception:** E1 no network → message, e-mail kept.
**Post-condition:** user is signed in until logout.

#### 3.4.4 UC-03 — Manage Profile
**Goal:** keep profile data current. **Actor:** UT-01. **Task:** T-03. **FR:** FR-05, FR-34.
**Pre-condition:** logged in.
**Main flow:** 1. Actor opens Profile. 2. System shows name, department, interests, preferences. 3. Actor edits and saves. 4. System validates and saves.
**Alternative flows:** A1 (4) required field empty → marked, back to 3. A2 (3) cancel → changes discarded. A3 (2) delete account → UC-16.
**Exception:** E1 (4) save fails → values kept for retry.
**Post-condition:** new values shown after reopening.

#### 3.4.5 UC-04 — Create Activity Post
**Goal:** announce an activity others can join. **Actor:** UT-01 (owner). **Task:** T-04. **FR:** FR-06, FR-07, FR-35.
**Pre-condition:** logged in, on Home.
**Main flow:** 1. Actor taps Add Activity. 2. System shows categories. 3. Actor selects one. 4. System shows its venues and date/time pickers. 5. Actor fills venue, date, window, optional note, and publishes. 6. System validates window and overlap. 7. System creates the open post.
**Alternative flows:** A1 (6) window past, reversed, or after 23:59 → explained, back to 5. A2 (6) overlap with own open post → other post shown, back to 5. A3 actor leaves → confirmation, no post.
**Exception:** E1 (7) save fails → entries kept.
**Post-condition:** open post in own list and others' feed.

#### 3.4.6 UC-05 — Manage Own Posts
**Goal:** keep own posts correct. **Actor:** UT-01 (owner). **Task:** T-04. **FR:** FR-07, FR-08, FR-28.
**Pre-condition:** member has a post.
**Main flow:** 1. Actor opens own posts. 2. System shows them with state. 3. Actor edits an open post. 4. System validates (as UC-04 step 6) and saves.
**Alternative flows:** A1 (3) delete open post → confirmation; post and its requests deleted. A2 (3) matched post → no Edit; Cancel match (UC-17) or Delete (FR-28). A3 (4) invalid window → back to 3.
**Exception:** E1 (4) save fails → previous version kept.
**Post-condition:** feed shows the change.

#### 3.4.7 UC-06 — Browse and Filter Feed
**Goal:** find a fitting activity. **Actor:** UT-01 (requester). **Task:** T-05. **FR:** FR-10–FR-12.
**Pre-condition:** logged in.
**Main flow:** 1. Actor taps Join Activity. 2. System shows open posts of unblocked others, newest first. 3. Actor selects category, hour range, optionally venue. 4. System shows matching posts. 5. Actor scrolls; system loads the next page. 6. Actor opens a post (may continue with UC-07).
**Alternative flows:** A1 (4) no match → empty state suggesting other filters or UC-04. A2 (4) clear filters → back to 2.
**Exception:** E1 load fails → error with retry.
**Post-condition:** matching posts shown.

#### 3.4.8 UC-07 — Send Join Request
**Goal:** ask to join and say why. **Actors:** UT-01 (requester), UT-05. **Tasks:** T-05, T-07. **FR:** FR-13, FR-18.
**Pre-condition:** viewing another unblocked member's open post.
**Main flow:** 1. Actor writes a message and taps Send join request. 2. System creates a PENDING request with the message. 3. System notifies the owner. 4. System shows the request as pending.
**Alternative flows:** A1 (1) already requested → existing request shown. A2 (2) post no longer OPEN or deleted meanwhile → informed, back to feed. A3 later withdrawal → UC-17.
**Exception:** E1 (3) notification fails → request stays valid.
**Post-condition:** PENDING request exists (no chat yet); owner informed.

#### 3.4.9 UC-08 — Respond to Join Request
**Goal:** decide who joins. **Actors:** UT-01 (owner), UT-05. **Tasks:** T-05, T-07. **FR:** FR-14, FR-15, FR-18.
**Pre-condition:** open post with a pending request.
**Main flow:** 1. Actor opens the inbox. 2. System shows requests with messages and profiles. 3. Actor accepts one. 4. System sets it to ACCEPTED, creates the match and its chat, and sets the post to MATCHED. 5. System sets the other pending requests to REJECTED. 6. System notifies all requesters.
**Alternative flows:** A1 (3) reject → request REJECTED, requester notified, post stays OPEN; no chat.
**Exception:** E1 (4) request withdrawn, blocked, or suspended meanwhile → "no longer valid", back to 2.
**Post-condition:** post MATCHED with one match and its chat; others REJECTED.

#### 3.4.10 UC-09 — Chat About the Meeting Point
**Goal:** agree on the exact meeting point. **Actors:** UT-01 (owner or requester), UT-05. **Tasks:** T-06, T-07. **FR:** FR-16, FR-17, FR-18, FR-33.
**Pre-condition:** actor is a member of the match; activity not deleted.
**Main flow:** 1. Actor opens the chat. 2. System shows messages, starting with the request. 3. Actor sends a message. 4. System delivers it in real time or notifies an offline recipient. 5. System shows the reply on arrival.
**Alternative flows:** A1 (1) match cancelled meanwhile → "This match was cancelled" shown. A2 block or report → UC-11/UC-12. A3 cancel match → UC-17. A4 23:29 warning (Could). A5 in use at 23:59 → chat deleted, "This activity has ended" shown.
**Exception:** E1 connection lost → offline state, automatic reconnect, queued messages sent.
**Post-condition:** both see the same messages until 23:59.

#### 3.4.11 UC-10 — Open a Notification
**Goal:** react quickly to an event. **Actors:** UT-01, UT-05. **Task:** T-07. **FR:** FR-18, FR-19.
**Pre-condition:** notifications allowed; an FR-18 event happened.
**Main flow:** 1. System sends the notification. 2. Actor taps it. 3. System opens the inbox, the request result, or the chat.
**Alternative flows:** A1 (3) signed out → login first, then the screen. A2 (3) activity deleted → message and Home.
**Exception:** E1 notifications off → event seen on next app open.
**Post-condition:** related screen shown.

#### 3.4.12 UC-11 — Block a Member
**Goal:** stop all contact. **Actor:** UT-01. **Task:** T-08. **FR:** FR-20, FR-27, FR-30.
**Pre-condition:** viewing another member's profile, post, or chat.
**Main flow:** 1. Actor taps Block. 2. System explains the effects and asks for confirmation. 3. Actor confirms. 4. System saves the block and hides posts both ways. 5. System rejects pending requests between them and cancels their match.
**Alternative flows:** A1 (3) Report and block → report and evidence saved first (UC-12), then step 4. A2 (3) cancel → nothing changes. A3 from the block list, Unblock → block removed; deleted items not restored.
**Exception:** E1 (4) save fails → retry offered.
**Post-condition:** no visibility, request, chat, or match between them.

#### 3.4.13 UC-12 — Report a Member or Post
**Goal:** inform administrators about misuse. **Actor:** UT-01. **Task:** T-08. **FR:** FR-21, FR-29.
**Pre-condition:** viewing another member's profile, post, or chat.
**Main flow:** 1. Actor taps Report. 2. System shows reasons and a description field. 3. Actor selects a reason and sends. 4. System saves the report with its evidence and confirms.
**Alternative flows:** A1 (4) no reason → asked to select one. A2 also block → UC-11.
**Exception:** E1 (4) sending fails → report kept for retry.
**Post-condition:** PENDING report with evidence in the admin list, surviving the 23:59 run.

#### 3.4.14 UC-13 — Review Reports and Suspend Account
**Goal:** act on reports. **Actor:** UT-02. **Task:** T-08. **FR:** FR-04, FR-22, FR-23, FR-27, FR-29, FR-31, FR-32.
**Pre-condition:** logged in as administrator.
**Main flow:** 1. Actor opens the report list. 2. System shows open reports, oldest first. 3. Actor opens one (REVIEWING). 4. System shows reason, evidence, and earlier reports. 5. Actor chooses Suspend and a duration. 6. System suspends the account and signs the member out. 7. System deletes their open posts and pending requests and cancels their matches (others notified). 8. System marks the report RESOLVED and removes the evidence.
**Alternative flows:** A1 (5) dismiss → report DISMISSED, evidence removed, account unchanged. A2 Lift suspension → member can log in; deleted items not restored. A3 1-/7-day suspension ends automatically. A4 Make administrator (Could).
**Exception:** E1 (1) non-admin → access refused.
**Post-condition:** report handled; suspended member has no open posts, requests, or matches.

#### 3.4.15 UC-14 — Delete the Day's Activities
**Goal:** keep no history after the planned day. **Actor:** UT-03. **Task:** T-04. **FR:** FR-09, FR-16, FR-29.
**Pre-condition:** it is 23:59 Istanbul time.
**Main flow:** 1. Scheduler starts the job. 2. System finds today's posts. 3. System deletes them with requests, matches, and chats, and tells open chats the activity ended. 4. System removes report evidence older than 7 days. 5. System logs the counts.
**Alternative flows:** A1 (2) no posts → job ends.
**Exceptions:** E1 server down at 23:59 → missed days run at start (NFR-11). E2 (3) partial failure → each post is deleted in one transaction; the rest on retry.
**Post-condition:** nothing of the day remains; later posts and reports unchanged.

#### 3.4.16 UC-15 — Reset Password
**Goal:** regain access. **Actors:** UT-01, UT-04. **Task:** T-02. **FR:** FR-01, FR-02, FR-24, NFR-15.
**Pre-condition:** verified account; on login screen.
**Main flow:** 1. Actor taps Forgot password and enters the e-mail. 2. System e-mails a 10-minute code. 3. Actor enters the code and a new password. 4. System checks both, saves, ends other sessions. 5. System logs the member in.
**Alternative flows:** A1 (4) wrong or expired code → as UC-01 A3/A4. A2 (4) weak password → rule shown, back to 3. A3 (2) unknown address → same message, no code sent.
**Exception:** E1 (2) e-mail service down → retry later within limits.
**Post-condition:** new password; only this device signed in.

#### 3.4.17 UC-16 — Delete Account
**Goal:** remove personal data. **Actors:** UT-01, UT-05. **Task:** T-03. **FR:** FR-25, FR-27, FR-29.
**Pre-condition:** logged in, on Profile.
**Main flow:** 1. Actor taps Delete account. 2. System explains what is deleted and asks for the password. 3. Actor confirms. 4. System cancels matches and notifies others. 5. System deletes profile, posts, requests, chats, and signs out.
**Alternative flows:** A1 (4) wrong password → back to 3. A2 (3) cancel → nothing changes.
**Exception:** E1 (5) partial failure → completed on retry; account unusable meanwhile.
**Post-condition:** no personal data remains except the evidence of open reports (max 7 days).

#### 3.4.18 UC-17 — Withdraw Request or Cancel Match
**Goal:** tell the other member early that plans changed. **Actors:** UT-01 (requester or owner), UT-05. **Tasks:** T-05, T-07. **FR:** FR-16, FR-18, FR-26, FR-27.
**Pre-condition:** a pending request (requester) or a match (either).
**Main flow:** 1. Actor taps Cancel match. 2. System checks the window has not started and asks for confirmation. 3. Actor confirms. 4. System deletes the match and its chat, sets the request to CANCELLED, and sets the post to OPEN. 5. System notifies the other member.
**Alternative flows:** A1 (1) Withdraw request → request deleted and removed from the owner's inbox. A2 (2) window started → refused with explanation.
**Exception:** E1 (5) notification fails → cancellation stays valid.
**Post-condition:** request gone, or post OPEN again and request CANCELLED; earlier rejections unchanged.

---

## 4. User Interface Model

Ten screenshots of the mobile app with mock data show the main workflows, following the style guide (`mobile/STYLE_GUIDE.md`, WBS-9.2) and wireframes (WBS-9.1); the gear is the Expo development menu. Controls of later WBS activities (for example password reset, Cancel match) are described but not yet visible. Main screens share the bottom bar (Home, Explore, Requests, Profile).

| Screen ID | Screen name | User story ID(s) | Project Plan component(s) | Related requirement or use case ID(s) |
|---|---|---|---|---|
| UI-01 | Register and verify e-mail | US-01 | WBS-2.3a/b, WBS-2.5 | FR-01, FR-02; UC-01 |
| UI-02 | Log in and reset password | US-02, US-15 | WBS-2.3a/b, WBS-2.5 | FR-03, FR-24, NFR-15; UC-02, UC-15 |
| UI-03 | Home | US-04, US-05, US-17 | WBS-4.3a/b | FR-08, FR-27, FR-28; UC-05 |
| UI-04 | Add Activity | US-04 | WBS-4.3a/b | FR-06, FR-07, FR-35; UC-04 |
| UI-05 | Join Activity feed | US-07 | WBS-5.3a/b | FR-10–FR-12; UC-06 |
| UI-06 | Activity details and join request | US-08, US-12, US-13 | WBS-5.3a/b, WBS-8.2a/b | FR-13, FR-20, FR-21; UC-07, UC-11, UC-12 |
| UI-07 | Request inbox | US-09, US-17 | WBS-5.3a/b, WBS-8.4 | FR-14, FR-15, FR-26; UC-08, UC-17 |
| UI-08 | Activity chat | US-10, US-11, US-17 | WBS-6.2a/b, WBS-7.2 | FR-16–FR-19, FR-27, FR-33; UC-09, UC-10 |
| UI-09 | Profile and safety | US-03, US-12, US-16 | WBS-3.2a/b, WBS-8.4, WBS-2.5 | FR-05, FR-25, FR-30, FR-34; UC-03, UC-16 |
| UI-10 | Admin report review | US-14 | WBS-8.2a/b, WBS-8.3 | FR-22, FR-23, FR-29; UC-13 |

### 4.1 UI-01 — Register and Verify E-mail

<img src="images/requirements-analysis/ui-01-register.png" alt="Register screen" width="300">

A Gmail address is rejected inline and the hint states the password rule (FR-01). **Continue to verification** opens the code step with **Resend code**, disabled for a minute after each code (FR-02). A correct code opens Home.

### 4.2 UI-02 — Log In and Reset Password

<img src="images/requirements-analysis/ui-02-login.png" alt="Login screen" width="300">

A wrong password gives a generic error; 5 failures lock login (NFR-15). **Forgot password?** asks for a code and a new password and ends other sessions (FR-24).

### 4.3 UI-03 — Home

<img src="images/requirements-analysis/ui-03-home.png" alt="Home screen" width="300">

Landing screen with **Join Activity** (UI-05) and **+** (UI-04). **Your next little plan** lists own posts: open posts offer **Edit** and **Delete**; matched posts **Open chat**, **Cancel match** (hidden after the window starts, FR-27), and **Delete** (cancels the match first, FR-28).

### 4.4 UI-04 — Add Activity

<img src="images/requirements-analysis/ui-04-add-activity.png" alt="Add Activity screen" width="300">

Category chips filter the İTÜ venue list; no GPS is used. An end time before the start is shown in red (FR-07); an overlap names the other post (FR-35). Edit mode reuses this one screen (NFR-08).

### 4.5 UI-05 — Join Activity Feed

<img src="images/requirements-analysis/ui-05-feed.png" alt="Feed screen" width="300">

Open posts of other unblocked members, newest first and paged (FR-10). Category chips, start-time chips (Any time, Before 12:00, 12:00–15:00, 15:00–18:00, After 18:00), and a venue search field filter them (FR-11, FR-12); **Clear** resets them. A card opens UI-06.

### 4.6 UI-06 — Activity Details and Join Request

<img src="images/requirements-analysis/ui-06-activity-detail.png" alt="Activity details screen" width="300">

Shows the plan and owner. The message goes to the owner's inbox and becomes the first chat message on accept; **Send join request** (FR-13) is hidden on own posts. **Report this plan** reports the post; tapping the owner opens their profile with **Report** and **Block** (FR-21, FR-20).

### 4.7 UI-07 — Request Inbox

<img src="images/requirements-analysis/ui-07-requests.png" alt="Request inbox screen" width="300">

Reached from a notification or the Requests tab. **Incoming** lists pending requests by post with requester, message, and **Accept & open chat** / **Decline** (FR-14); accepting creates the match and its chat and rejects the others (FR-15), declining sets REJECTED. **Sent** lists own requests with **Withdraw request** (FR-26).

### 4.8 UI-08 — Activity Chat

<img src="images/requirements-analysis/ui-08-chat.png" alt="Chat screen" width="300">

Exists only for a match; opened from the inbox, Home, or a notification (FR-19). The first bubble is the request message; messages arrive in real time (FR-17), with an offline banner (NFR-10) and a 23:59 warning (FR-33). **Cancel match**, **Report**, and **Block** start UC-17, UC-12, UC-11; cancelling deletes the chat for both.

### 4.9 UI-09 — Profile and Safety

<img src="images/requirements-analysis/ui-09-profile.png" alt="Profile screen" width="300">

Shows name, faculty, interests, and preferences; **Edit profile** opens them as a form (FR-05, FR-34). **Blocked accounts** offers **Unblock** (FR-30). **Log out** ends the session; **Delete account** asks for the password (FR-25).

### 4.10 UI-10 — Admin Report Review

<img src="images/requirements-analysis/ui-10-admin-report.png" alt="Admin report screen" width="300">

Reached from Profile → **Review reports**, shown only to administrators; anyone else sees "Access refused" (FR-04). **Open** and **Handled** list reports; the selected one shows reason, reporter, reported member, and the saved evidence (FR-29). **Suspend account** (duration, confirmation) or **Dismiss report** moves it to Handled; a suspension can be lifted early (FR-22).

---

## 5. Flow Diagrams

### 5.1 General Data Model

![Entity–relationship diagram](images/requirements-analysis/er.png)

The diagram shows the PostgreSQL schema of the SQLAlchemy models (WBS-1.2; `auth_sessions` from WBS-2.2) in crow's-foot notation. Primary keys are auto-increment integers, timestamps are `timestamptz`, and status columns are strings limited by `CHECK` constraints.

| Entity (table) | Key attributes | Relationships and rules |
|---|---|---|
| USER (`users`) | `id` PK, unique `email`, `password_hash` (bcrypt), `account_type` (STUDENT / STAFF / OTHER), `role` (USER / ADMIN), `status` (PENDING / ACTIVE / SUSPENDED), `created_at`, `updated_at`. | One profile; 0..n sessions, push tokens, posts, requests, messages, blocks, and reports. |
| USER_PROFILE (`user_profiles`) | `user_id` PK and FK → `users.id`, `full_name`, `faculty`, `department`, `interests`, `activity_preferences` (JSONB), `updated_at`. | Exactly one per user; deleted with it (cascade). |
| EMAIL_VERIFICATION (`email_verifications`) | `id` PK, `email`, `otp_hash`, `expires_at`, `attempts_count` (≥ 0), `verified_at`, `created_at`. | Keyed by e-mail, since the code exists before activation; used for FR-02 and FR-24. |
| AUTH_SESSION (`auth_sessions`) | `id` PK, `user_id` FK, unique `refresh_token_hash` (SHA-256), `created_at`, `expires_at`, `last_used_at`, `revoked_at`. | One row per signed-in device. Logout revokes it (FR-03); password reset and suspension revoke all of the user's rows (FR-24, FR-23). |
| PUSH_TOKEN (`push_tokens`) | `id` PK, `user_id` FK, unique `token` (FCM), `platform` (ANDROID / IOS), `created_at`, `last_used_at`. | 0..n per user. |
| CATEGORY (`categories`) | `id` PK, unique `name`. | Seeded catalog (library, gym, cafeteria); groups 0..n venues. |
| VENUE (`venues`) | `id` PK, `category_id` FK → `categories.id`, unique `name`. | Seeded İTÜ list; a post uses one category and one of its venues. Used rows cannot be deleted (`RESTRICT`). |
| ACTIVITY_POST (`activity_posts`) | `id` PK, `owner_id`, `category_id`, `venue_id` FKs, `planned_date`, `start_time` < `end_time`, `note`, `status` (OPEN / MATCHED / CLOSED), `created_at`, `updated_at`. | Statuses as in Section 1. 0..n requests, 0..1 match. Deleted at 23:59 of `planned_date` with all its rows (cascade). |
| JOIN_REQUEST (`join_requests`) | `id` PK, `activity_id`, `requester_id` FKs, `request_message`, `status` (PENDING / ACCEPTED / REJECTED / CANCELLED), `created_at`, `responded_at`. | Unique per (`activity_id`, `requester_id`); requester ≠ owner is checked by the API. An accepted request has 0..1 match. |
| MATCH (`matches`) | `id` PK, unique `activity_id` FK, unique `join_request_id` FK, `created_at`. | At most one match per post and per request. Has exactly one chat. |
| CHAT (`chats`) | `id` PK, unique `match_id` FK → `matches.id`, `created_at`. | Created on accept; one per match. |
| MESSAGE (`messages`) | `id` PK, `chat_id`, `sender_id` FKs, `content`, `created_at`. | 1..n per chat; the first is a copy of the request message. |
| BLOCK (`blocks`) | Composite PK (`blocker_id`, `blocked_id`), both FK → `users.id`, different users; `created_at`. | Filters the feed, requests, and messages both ways. |
| REPORT (`reports`) | `id` PK, `reporter_id`, `reported_user_id`, `reviewed_by_admin_id` (nullable) FKs, `reason` (HARASSMENT / SPAM / INAPPROPRIATE_BEHAVIOR / OTHER), `details`, `status` (PENDING / REVIEWING / RESOLVED / DISMISSED), `created_at`, `reviewed_at`. | Reporter ≠ reported user. References users only, so it survives the 23:59 run; a post report names the post's owner. |

**Rules kept in application logic** (no own table or column):
- **Match cancellation (FR-27):** the match and its chat are deleted, the request becomes CANCELLED (the record of the cancellation), and the post returns to OPEN.
- **Report evidence (FR-29):** written into `details` with the reporter's description; removed when the report is RESOLVED or DISMISSED, or after 7 days.
- **Suspension (FR-22, FR-23):** `users.status` becomes SUSPENDED, and ACTIVE when lifted; the report records who decided and when. The end date of a 1- or 7-day suspension is kept by the moderation service and fixed in the Design Specification.
- **Code purpose (FR-02, FR-24):** verification and reset codes share the table; the account status (PENDING or ACTIVE) tells them apart.

### 5.2 Important Data Considerations

| Interface or data exchange | Format or mechanism | Reason for choice | Validation or compatibility constraints |
|---|---|---|---|
| Mobile app ↔ REST API | JSON over HTTPS, asynchronous Axios requests, JWT bearer token | Native to FastAPI and TypeScript; documented by OpenAPI | Pydantic schemas validate every body; snake_case field names; UTF-8; dates ISO 8601 (`YYYY-MM-DD`, `HH:MM`) in Europe/Istanbul; errors as `{"detail": {"code": ..., "message": ...}}` with HTTP status codes (`401`, `403`, `409`, `422`, `429`). |
| Session tokens | 15-minute JWT access token; 30-day refresh token, replaced at each `/auth/refresh` | Limits misuse; the server can end a session (NFR-03) | Refresh token in secure storage; on `401` the app refreshes once, then opens login. |
| Feed paging | Query parameters (`category`, `from`, `to`, `venue`, `cursor`) | Cacheable GET requests, small pages | Unknown filter values rejected with `422`. |
| Chat | JSON messages over WebSocket (WSS) | Real-time delivery within 2 s (NFR-07) | Token checked on connect; only the two matched members may join; client resends unacknowledged messages after reconnect. |
| Push notifications | FCM HTTP v1 JSON with a `data` field (`type`, `requestId`/`chatId`) | Free, works on Android and iOS | Payload holds IDs only, no message text; the app loads details after opening (FR-19, NFR-04). |
| E-mail codes | SMTP/e-mail API, plain text with a 6-digit code | Simple and widely supported | Only the hash is stored; code expires after 10 minutes. |
| Report evidence | Text written by the report service into `reports.details` | Keeps evidence after source rows are deleted at 23:59 | Read only by administrators; removed when handled or after 7 days. |

### 5.3 Data Flow Diagrams

Notation: rectangles are external entities, circles are processes, cylinders are data stores, and labeled arrows are data flows. Names are consistent across levels.

#### 5.3.1 Level 0

![DFD Level 0](images/requirements-analysis/dfd0.png)

The whole system is process 0. The **member** sends account, post, filter, request, decision, chat, and block/report data and receives a session token, the feed, post lists, request states, messages, and errors. The **administrator** sends decisions and suspensions and receives open reports with evidence. Codes reach the member through the **e-mail service** and notifications through the **push service**; the **scheduler** sends the 23:59 trigger.

#### 5.3.2 Level 1

![DFD Level 1](images/requirements-analysis/dfd1.png)

| Process | Inputs → outputs | Data stores |
|---|---|---|
| 1.0 Manage accounts and profiles | Registration, credentials, profile, device token → session token, profile; codes to e-mail service | D1 Users, profiles, and sessions, D2 E-mail verifications, D9 Push tokens |
| 2.0 Manage activity posts | Post details, catalog → own post list; post-deleted events to 5.0 | D3 Venue catalog, D4 Activity posts |
| 3.0 Handle feed and join requests | Filters, join request, decision, withdraw/cancel → feed, inbox, request status; request events to 5.0 | D4, D5 Join requests and matches, D6 Chats and messages, D7 Blocks |
| 4.0 Relay chat messages | Messages ↔ members; message events to 5.0 | D6 |
| 5.0 Send notifications | Events from 2.0, 3.0, 4.0, 6.0 and tokens → payloads to push service | D9 |
| 6.0 Moderate | Block and report data, decisions → reports with evidence; account status; cancel events to 5.0 | D1, D5, D6, D7, D8 Reports |
| 7.0 Delete the day's activities | 23:59 trigger → deletes day data, removes expired report evidence | D4, D5, D6, D8 |

**Balancing:** member flows of Level 0 are split among 1.0–4.0 and 6.0; administrator flows go to 6.0, codes leave 1.0, payloads leave 5.0, and the trigger enters 7.0.

#### 5.3.3 Level 2 — Process 3.0 Handle Feed and Join Requests

![DFD Level 2](images/requirements-analysis/dfd2.png)

| Subprocess | Inputs → outputs |
|---|---|
| 3.1 Build filtered feed | Filters, open posts (D4), blocked pairs (D7) → feed |
| 3.2 Create join request | Join request, open posts, blocked pairs → PENDING request (D5), request status, request events |
| 3.3 Accept or reject | Pending requests (D5), decision → inbox, match and REJECTED requests (D5), post status MATCHED (D4), chat with the request message first (D6), request events |
| 3.4 Withdraw or cancel match | Withdraw/cancel, time window (D4), requests and matches (D5) → deleted request, or deleted match and CANCELLED request (D5), post status OPEN (D4), deleted chat (D6), request status, request events |

**Balancing:** every input and output of 3.0 at Level 1 appears in 3.1–3.4, and no new external flow is added.
