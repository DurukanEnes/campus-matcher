# WBS-10.3: security checks (public summary)

Owner: İbrahim Meral (QA Lead). Checked: 2026-12-19, on `main` at `dbec8e2`, in local environments with synthetic
accounts.

This repository is public. Details of open security defects are kept privately by the QA Lead and are shared with
the assigned developers. They are added here after the fixes are merged, deployed and checked.

## Status

**WBS-10.3 is not complete, and the checks do not yet support a release sign-off.**

| Security defects from these checks | Not fixed | Fixed locally, pending merge and deployment |
|---|---|---|
| Critical | 0 | 0 |
| High (blocks the release) | 1 | 1 |
| Medium (fix, or the team accepts in writing) | 2 | 0 |
| Low | 4 | 0 |

A defect fixed locally has passed its retest on a development machine. It stays open for the release until the fix
is merged, deployed and checked there. "0 Critical" covers only the checks that were run.

Defects already recorded in this repository (`tests/e2e/README.md`) or on the WBS-10.2b branch:

| ID | Severity | Status |
|---|---|---|
| E2E-D1 | Medium | Open |
| E2E-PG1 | Low | Open |
| E2E-Q1 | not rated | Open question |

## Public tests

The files in this folder cover: authentication on the member and administrator routes (the administrator role
checks are in `tests/integration`), withdrawal of a join request by someone other than the requester, server-owned fields and SQL-like text in input, chat frame size, password
hashing cost, and passwords and tokens in logs. They are not the complete security test set, and passing them does
not mean that no security defect is open.

```powershell
.venv\Scripts\python -m pytest tests/security -q
```

## Results

Windows 11, Python 3.14.3, SQLite.

| Run | Result |
|---|---|
| Full backend suite before this work | 450 passed, 2 skipped, 1 xfailed |
| Full backend suite with the public tests | 523 passed, 2 skipped, 1 xfailed (the xfail is E2E-D1) |
| Public security tests | 73 passed |
| Ruff | passed |
| Mobile authentication and session tests (earlier run, not repeated) | 45 passed |

## Not verified

- Anything on staging or production.
- Dependency vulnerabilities (external audits were not run).
- Python 3.13, the Docker image, and real e-mail or push delivery.
