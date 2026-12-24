# WBS-10.2b — Integration and end-to-end test run

**Status: COMPLETE (2026-12-24).** The full flow passed on staging (STG-05), which is the Project Plan's condition for
WBS-10.2b. The local PostgreSQL work below is done and verified.

## Staging run (2026-12-24)

`python -m pytest tests/staging --run-staging` against `campusmatcher-api-staging.onrender.com`, test code at `main`
`1c1e4f8`, run by İbrahim Meral: **11 passed, 3 skipped** (88.89 s).

| Tests | Result |
|---|---|
| STG-01..08, STG-12..14 | passed (automated) |
| STG-09 report review, STG-10 real e-mail registration, STG-11 login lock | skipped in the automated run (not configured); tested manually on staging by the team |

The commit deployed on staging was not checked. Sections 1 to 6 describe the earlier local work at `dbec8e2`.

Owner: İbrahim Meral. Base: `main` at `dbec8e2` (branch `test/wbs-10-2b-integration-staging`, nothing committed).
No production code and no existing assertion was changed. This file was corrected after a review of the first version
(see section 5).

## 1. What was done

| Item | Result |
|---|---|
| Disposable PostgreSQL 16.16 (container, data in memory, `127.0.0.1:55432`) with two separate databases: `cm_mig_run` (migrations), `cm_it_run` (integration + e2e) | done; the container is removed after every run |
| Opt-in PostgreSQL switch (`TEST_DATABASE_URL`) in the `db` fixtures; SQLite stays the default | 4 fixtures: `tests/conftest.py`, `tests/e2e/conftest.py`, `test_chat_ws.py`, `test_join_requests_api.py` (additive) |
| Safety guards, lock and statement timeouts | `tests/pg_support.py`, 52 unit tests, no connection needed |
| Migration tests through the current head `9e0f96d3d2f9` | 10 new tests |
| Real lock-contention tests on PostgreSQL | 2 tests (section 3) |
| E2E-D6 (first administrator by server command) | SQLite journey + PostgreSQL process test |
| E2E-D1 / E2E-PG1 | unchanged, documented (section 4) |
| Staging suite `tests/staging/` | prepared, rehearsed locally, then run on staging on 2026-12-24 (above) |
| Reproduction scripts | `tests/pg_run.ps1` (Windows) and `tests/pg_run.sh` |

## 2. Test results (actual executions)

Environment: Windows 11, host Python 3.14.3 (CI and Docker use 3.13: **not run on 3.13**), Docker 28.3.2,
`postgres:16-alpine` (`sha256:e7642ac3…2c93`), PostgreSQL 16.16, Alembic single head `9e0f96d3d2f9`. Final run: `tests/pg_run.ps1 -Suite all`. The Bash twin ran the same three suites once, one unit test earlier
(SQLite 535 passed; the PostgreSQL suites gave identical counts).

| Suite | Command | Result |
|---|---|---|
| Default, SQLite, all tests | `python -m pytest` | **536 passed, 29 skipped, 1 xfailed** |
| Migrations on PostgreSQL (`cm_mig_run`) | `pg_run.ps1 -Suite migration` | **11 passed** (1 old request-chat test + 10 head tests) |
| Integration + e2e on PostgreSQL (`cm_it_run`) | `pg_run.ps1 -Suite integration` | **353 passed, 1 failed, 10 skipped, 1 xfailed** (365 tests) |
| Ruff | `ruff check .` | all checks passed |

The 29 skips of the default run are: 14 staging tests (no `--run-staging`), 10 migration tests (no `MIGRATION_TEST_DATABASE_URL`),
5 PostgreSQL-only tests (no `TEST_DATABASE_URL`). The 10 skips of the PostgreSQL integration run are the migration tests, which have their own run.
Before this work the baseline was 450 passed, 2 skipped, 1 xfailed; every one of those tests still passes.

The 1 failure on PostgreSQL is **E2E-PG1** (section 4); it failed in every PostgreSQL run (10 of 10) and passes on SQLite.

## 3. Actual database coverage

Counted with `pytest --setup-plan` (which tests request the `db` fixture) and the JUnit files of the runs.

| Group | Tests | Database |
|---|---|---|
| `tests/integration` + `tests/e2e`, using the `db` fixture | 347 | **PostgreSQL** (`cm_it_run`), schema built by `alembic upgrade head`, all tables truncated before every test |
| `test_pg_support_postgresql.py` (timeouts) | 2 | PostgreSQL, directly |
| Tests needing no database (`test_admin_command` usage tests, `test_app_lifespan`, 1 in `test_password_reset_api`) | 5 | none |
| Migration tests | 1 + 10 | PostgreSQL `cm_mig_run`, in their own run |
| **Total of the PostgreSQL integration + e2e run** | **365** | 347 + 2 + 5 + 11 = 365 (353 passed, 1 failed, 10 skipped, 1 xfailed) |
| `tests/unit` (guard, staging support, backend and mobile unit tests) | not part of that run | SQLite or none; **not** run on PostgreSQL by design |

`test_join_requests_api.py` (25 tests, the lock-focused file) used to stay on SQLite even with `TEST_DATABASE_URL` set (the first version of this
document wrongly counted it). Its fixture now has the same opt-in switch, and all 25 pass on PostgreSQL.

**Row locks under contention (verified on PostgreSQL):** `tests/e2e/test_e2e_pg_concurrency.py` holds `SELECT … FOR UPDATE` on a post row from a
separate connection, sends two requests at the same moment (a barrier releases both threads), waits until **PostgreSQL itself reports two backends
waiting for a lock** (`pg_stat_activity.wait_event_type = 'Lock'`), checks that neither request has finished, releases the lock, and then checks the outcome.
Both tests pass: two accepts give one `200`, one `409`, one match, one `ACCEPTED` and one `REJECTED` request; two identical join requests give one `201`, one `409`,
one row. A sequential run cannot pass the "two waiting backends" step. The first version of the staging race tests did **not** prove this (its pacing lock
separated the two requests by 0.8 s); that was corrected (below).

**Lock timeouts:** every connection of the test setup has `lock_timeout` 15 s and `statement_timeout` 3 min; `truncate_all` and `reset_schema` set the lock timeout
explicitly. A test shows `TRUNCATE` blocked by another open transaction failing in about 0.3 s instead of hanging.

**Migration checks** (on `cm_mig_run`): single head; `upgrade head` on an empty database builds exactly the tables of the models; `alembic check` reports no drift;
every revision applies one at a time (the branches `d3a9f61b2e47` and `d52b8e14f6a3` are both current until the merge `75287000ae49`); head → `e1302a7d9c41` → head;
`e1302a7d9c41` refuses its downgrade by design and changes nothing; the older revisions downgrade completely to base; `login_failures` has its index and a `timestamptz`
server default; the venue seed is idempotent; the chain renders as offline SQL. Data survival across a migration is tested only by the older test, up to `e1302a7d9c41`.

## 4. Defects and findings

Classified before any change; nothing was fixed and no assertion was edited.

| ID | Finding | Classification | Owner | Status |
|---|---|---|---|---|
| E2E-D1 | Deleting an account with an open report answers 409 (FR-25, FR-29) | Application defect, migration needed | Mohammed (WBS-5.4, WBS-1.2), Ali (WBS-8.1) | **Closed** later (`tests/e2e/README.md`) |
| **E2E-PG1** | `test_blocking_mid_conversation_…` (`tests/e2e/test_e2e_safety.py:47`) fails on PostgreSQL: the push notifications after a block arrive as `['REJECTED','CANCELLED']`, the test expects `['CANCELLED','REJECTED']`. `_requests_between` (`app/moderation/service.py:110`) has no `ORDER BY`, so the order follows the query plan. FR-18 and FR-20 name no order. | Test over-specification that exposes an unordered query. Low severity, no requirement defect | Ali (WBS-8.1); **the team decides the expected order** | **Closed** later: `_requests_between` orders by request ID |
| E2E-Q1 | Join request after the window ended is accepted (201) | Open question, no test | Team decision | Open |

## 5. Corrections after the review

| Review finding | Correction |
|---|---|
| Race tests were not concurrent | `simultaneously()` uses a barrier, switches pacing off for the block, and measures overlap; a test whose requests did not overlap is *skipped as inconclusive*, never passed. Local rehearsals measured an overlap of 19–39 ms. The PostgreSQL proof is in section 3 |
| 25 join-request tests stayed on SQLite | fixture switched; all pass on PostgreSQL |
| Counts and claims | this document, rewritten from the measured numbers |
| Staging opt-in was two variables | now also needs `--run-staging` on the command line (a plain `pytest`, with every variable set, contacts nothing; tested in a subprocess aimed at a closed local port). The target is printed as a banner |
| First feed page only | `feed_items` / `in_feed` follow the cursor page by page |
| No lock timeouts | added, tested on PostgreSQL |
| Guard tests missing | 52 tests with mocks: unsafe URL stops the session before an engine exists, missing marker, unreachable server, `alembic()` refuses before starting a process, marker checked before `TRUNCATE` and `DROP`, the engine is built only after guard and reset; `?`, `#` and the three loopback spellings are now refused or normalised |
| Secrets in logs | failure text and captured output of staging tests are scrubbed (tokens, passwords, codes, e-mail addresses, and the values of the `STAGING_*` variables); failure messages carry only status and error code; the password assertion no longer prints the password; the HTTP client ignores proxy variables. A real run with `-l` and a wrong password found a leak when a fixture failed during setup; fixed and re-checked: 0 occurrences in terminal and JUnit output |
| `pg_run.sh` never executed | executed under Git Bash (section 6) |
| Minor quality | filler assertion removed from the D6 test; `__import__` and undisposed engines removed from the seed test |
| Missing staging coverage | added: profile read/change/restore and another member's profile without e-mail (STG-12), logout of one device (STG-13), device token register/remove (STG-14), anonymous profile refused (STG-02) |

## 6. Reproduce locally

Needs Docker Desktop (local engine) and `.venv`. Nothing connects to staging.

```powershell
powershell -ExecutionPolicy Bypass -File tests\pg_run.ps1                      # SQLite + migrations + PostgreSQL integration/e2e
powershell -ExecutionPolicy Bypass -File tests\pg_run.ps1 -Suite migration
powershell -ExecutionPolicy Bypass -File tests\pg_run.ps1 -Suite integration -Keep   # keep the container: docker rm -f cm-it-pg
bash tests/pg_run.sh all                                                      # Git Bash twin (KEEP=1 keeps the container)
```

Results (JUnit XML, logs, `environment.txt` with commit, versions, image digest) go to `%TEMP%\cm-pg-results` (`-OutDir` / `OUT_DIR` to change). **Copy them out of
`%TEMP%` and out of the repository to keep them.** The script clears `DATABASE_URL`, `STAGING_*` and `PG*` variables for the test processes.

| Behaviour | PowerShell | Bash |
|---|---|---|
| Full run (SQLite, migration, integration/e2e) | verified, several runs | verified under **Git Bash on Windows 11** |
| Refuses port 5432 | verified | verified |
| Refuses a remote `DOCKER_HOST` | verified | verified |
| Refuses a pre-existing container (and does not remove it) | verified with a dummy container | verified with a dummy container |
| Refuses a remote Docker **context** (not `DOCKER_HOST`) | **unverified** (no remote context was created) | **unverified** |
| Linux, macOS, WSL | not applicable | **unverified** |
| `MSYS_NO_PATHCONV=1` needed in Git Bash (otherwise `--tmpfs /var/lib/...` is rewritten) | n/a | set by the script; any ad-hoc `docker run` in Git Bash needs it too |

Guards (`tests/pg_support.py`): a test database is accepted only if the host is `localhost`/`127.0.0.1`/`::1`, the port is not 5432, the URL has no `?` or `#`, the name
starts with `cm_it_` (integration) or `cm_mig_` (migration), it is not the database in `DATABASE_URL`, and the server reports the disposable-database comment, which is checked
again on the same connection and transaction right before `DROP SCHEMA` and `TRUNCATE`. A violation stops the session. Not exercised against real development or staging
databases (and must not be); covered by unit tests with mocks.

## 7. Staging suite: how it is run

Stop condition: no staging request, database connection, promotion, deployment, restart, or cleanup without separate explicit approval.

**Suite:** `tests/staging/`, HTTP + WSS only, no database access. Every test is skipped unless **all** hold: `--run-staging` on the command line, `STAGING_BASE_URL`,
`STAGING_APPROVED=yes`, an allowed host (`campusmatcher-api-staging.onrender.com`, or `STAGING_ALLOWED_HOSTS`) over HTTPS. Calls are paced below 100 requests a minute and the server is woken first.

```powershell
python -m pytest tests/staging --run-staging -q -rs -p no:cacheprovider
```

| Test | Covers | Needs |
|---|---|---|
| STG-01..04 | health, anonymous refused, login/refresh/me, venue seed | 1 member (01, 02, 04: none) |
| STG-05 | post, feed (all pages), request, chat over **wss**, accept, cancel, delete | OWNER, REQUESTER |
| STG-06, STG-07 | row locks: simultaneous accepts / duplicate requests (overlap measured, inconclusive runs are skipped) | OWNER, REQUESTER, THIRD |
| STG-08 | block, hidden posts, declined request, unblock | OWNER, THIRD |
| STG-09 | report, administrator review, dismissal | ADMIN, `STAGING_ALLOW_REPORT_DATA=yes` |
| STG-10 | registration with a real Brevo e-mail code | own mailbox, `STAGING_INTERACTIVE=yes`, `-s` |
| STG-11 | login lock | a throwaway account |
| STG-12..14 | profile, logout of one device, device token | OWNER (STG-12 also REQUESTER) |

**Rehearsal (local server on the disposable PostgreSQL, requests to 127.0.0.1 only):** 12 passed, 2 skipped (STG-10, STG-11), repeated 4 times; STG-11 passed separately on a
throwaway local account. The rehearsal is not staging evidence; the staging result is at the top of this document.

**Needed for a run:** verified @itu.edu.tr test accounts; for STG-09 an administrator and `STAGING_ALLOW_REPORT_DATA=yes`;
for STG-10 an own mailbox; for STG-11 a throwaway account. Credentials go in environment variables only. Logs and JUnit
files of a staging run stay outside the repository; they are scrubbed, but do not attach them publicly.

**Leftovers on staging after a run:** posts created by the run are deleted by it; accounts are never deleted; STG-09 leaves a *dismissed* report; STG-10 leaves one registered account;
STG-12 restores the profile field it changes; STG-14 removes its token. Cleanup of accounts or rows needs approval (E2E-D1: an account with an open report cannot be deleted
through the API). Staging is also the demo environment.

**Manual checklist, not automated (no result recorded here):** real push delivery (device, FCM); the 23:59 deletion over a night; a server restart catch-up (NFR-11); mobile screens against staging;
report evidence over 7 days; chat reconnect (NFR-10); the 429 request limit and performance (WBS-10.3).

## 8. Remaining limitations

- On staging, STG-09..11 have no automated result, and the manual checklist in section 7 has no recorded result.
- The two simultaneous-request cases (STG-06, STG-07) passed on staging; the held-lock proof of section 3 was done locally only.
- Not run on Python 3.13, Linux, or macOS; the 20× repetition of the chat/push tests on PostgreSQL was not done.
- PostgreSQL `now()` server defaults use the real database clock, while the application code uses the frozen test clock. No test failed because of this difference, but a future test that compares the two could fail for time-related reasons.
- Data survival across migrations is tested only up to `e1302a7d9c41`.
- The guards are covered by mocks; their refusal of a real unsafe database was deliberately not exercised.
- E2E-PG1 and E2E-D1 were closed after this local run.
