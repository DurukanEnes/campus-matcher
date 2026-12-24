# CampusMatcher

CampusMatcher is a mobile application that matches university students who plan to attend the same campus activity (library, gym, cafeteria) at the same time, so that nobody has to go alone.

BLG411E Software Engineering – 2026-2027 Fall Term

## Team

| Member | GitHub | Development Role | Management Role |
|---|---|---|---|
| Enes Durukan | @DurukanEnes | Mobile Developer | Project Manager |
| Erinç Özarı | @ituitis20-ozari19 | Mobile Developer & UI/UX Designer | Mobile Team Lead |
| Mohammed Alashi | @Mohammed-Alashi | Backend Developer | Backend Team Lead |
| Ali Çetin | @ali-cetin-itu | Backend Developer & DevOps Engineer | DevOps Lead |
| İbrahim Meral | @itu-itis23-merali22 | Backend Developer & QA Engineer | QA Lead |

## Download the App (Android)

[Download the APK of v1.0.0](https://github.com/DurukanEnes/campus-matcher/releases/download/v1.0.0/CampusMatcher-v1.0.0.apk)

1. Open the link on an Android phone and install the file. Android may ask you to allow installs from the browser.
2. Register with an `@itu.edu.tr` address and enter the code sent by e-mail.

The app uses the backend in the cloud, so no local setup is needed. The first request can take about a minute if the server was idle. Allow notifications when the app asks, so that you hear about new requests and messages.

## Repository Structure

- `docs/` – Project documents (Charter, Project Plan, Requirements Spec, Requirements Analysis, Design Spec, Test Spec)
- `tests/` – All tests
  - `unit/` – Unit tests
  - `integration/` – Integration tests
  - `security/` – Security tests
  - `performance/` – Performance tests

## Workflow

- Nobody commits directly to `main`; all changes go through a branch and a pull request.
- Every pull request needs at least one approval from a teammate before merging.
- Requests from customer meetings are tracked as issues with the `customer-requests` label.
