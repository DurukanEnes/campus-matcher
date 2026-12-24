# CampusMatcher — Test Strategy

**WBS:** 10.1 — Test Strategy and Test-First Setup  
**QA Lead:** İbrahim Meral  
**Status:** Updated 2026-12-24

## 1. Purpose

This document defines the testing strategy for CampusMatcher, including test levels, tools, coverage reporting, and quality assurance procedures.

The objective is to detect defects early, verify functional requirements, and establish a repeatable testing process throughout development.

Testing will continue throughout the development lifecycle as new features and components are implemented.

## 2. Testing Tools

| Component | Tool | Purpose |
|---|---|---|
| Mobile (React Native / Expo) | Jest | Automated JavaScript/TypeScript tests |
| Mobile UI | React Native Testing Library | Component rendering and interaction tests |
| Backend (FastAPI) | Pytest | Unit and API integration tests |
| Coverage | Jest Coverage / pytest-cov | Measure executed code coverage |
| CI | GitHub Actions | Automated test execution (DevOps integration) |

## 3. Testing Levels

### Unit Testing

Verify individual functions, components, and validation rules in isolation.

Examples:
- Activity time-window validation
- Mobile form validation
- Feed filtering logic

### Integration Testing

Verify interactions between components and services.

Examples:
- Registration API and database
- Join requests and matching logic
- Chat service and authentication

### End-to-End Testing

Verify complete user workflows.

Example:

Registration → Login → Create Activity → Join Request → Accept Request → Chat

### Security Testing

Verify authentication, authorization, user isolation, and access restrictions.

### Performance Testing

Evaluate response times and behavior under expected workloads.

## 4. Test-First Development Approach

The project adopts a test-first approach where applicable:

1. **Red:** Write a test describing expected behavior and confirm that it fails.
2. **Green:** Implement the minimum functionality required to pass the test.
3. **Refactor:** Improve the implementation while keeping tests passing.

Test failures must be investigated before code is considered ready for integration.

## 5. Coverage Reporting

Mobile test coverage is generated using the following commands from the project root:

```bash
cd mobile
npm test -- --coverage --runInBand --watch=false
```

The Jest configuration includes all mobile source files in coverage collection, including files without tests. Coverage reports are generated in the project-level `coverage/mobile/` directory and are excluded from version control.

Backend coverage is generated from the project root (needs `pytest-cov`):

```bash
python -m pytest --cov=app --cov-report=term
```

**Line coverage (Test Specification v1.0, `main` at `fa2d741`, 2026-12-23):** backend 94.9%, mobile 94.3%.

NFR-14 requires at least 70% backend coverage. CI does not report coverage yet.

## 6. Pull Request Quality Checks

Before a Pull Request is merged:

- Relevant automated tests should be executed.
- Existing tests should remain passing.
- Test results and known limitations should be reported.
- Changes should undergo human review.
- Failed tests must not be represented as passing.

**Pending team decision:** Whether every feature PR must include new automated tests and which developer is responsible for writing them.

## 7. Responsibilities

The QA Lead coordinates test strategy, test setup, coverage reporting, and test quality.

The DevOps Lead manages CI/CD workflows in coordination with QA.

Developer-level test ownership and mandatory testing policies are pending team approval.

## 8. Current Status (2026-12-24)

| Item | Status |
|---|---|
| Backend tests (SQLite, `main` at `1c1e4f8`) | 672 passed, 32 skipped (PostgreSQL-only and staging tests) |
| Mobile tests (`main` at `1c1e4f8`) | 456 passed in 32 suites |
| Lint (Ruff) | Passed |
| CI test integration | Configured (GitHub Actions: lint, type check, tests, Docker health check) |
| Staging tests | 11 automated passed, 3 skipped and tested manually by the team |

## 9. Known Limitations and Next Steps

- Performance and load tests are not written yet.
- The security retest is pending (`tests/security/SECURITY_REPORT.md`).
- CI does not report coverage.
