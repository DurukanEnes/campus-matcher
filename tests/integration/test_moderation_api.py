"""Block, report, and suspension API (WBS-8.1, FR-20 to FR-23, FR-30).

Done criterion: blocked users can no longer see or contact the blocking user.
"""

from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import event

from app.auth import service as auth_service
from app.database.models import (
    ActivityPost,
    Category,
    Chat,
    JoinRequest,
    Match,
    Message,
    Report,
    User,
    Venue,
)
from app.moderation import service as moderation

PASSWORD = "campus123"


def error_code(response):
    return response.json()["detail"]["code"]


@pytest.fixture
def sent(monkeypatch):
    """Notifications that would be pushed: a list of (user_id, payload)."""
    calls = []
    monkeypatch.setattr(moderation, "send_to_user", lambda db, user_id, payload: calls.append((user_id, payload)))
    return calls


@pytest.fixture
def members(make_user):
    """zeynep blocks / reports mert; ali is a third member; admin moderates."""
    return {
        "zeynep": make_user("zeynep@itu.edu.tr", display_name="Zeynep"),
        "mert": make_user("mert@itu.edu.tr", display_name="Mert"),
        "ali": make_user("ali@itu.edu.tr", display_name="Ali"),
        "admin": make_user("admin@itu.edu.tr", role="ADMIN", display_name="Admin"),
    }


@pytest.fixture
def make_post(db):
    library = Category(name="Library")
    db.add(library)
    db.flush()
    venue = Venue(name="Mustafa İnan Library", category_id=library.id)
    db.add(venue)
    db.commit()

    def _make(owner, status="OPEN"):
        post = ActivityPost(
            owner_id=owner.id,
            category_id=library.id,
            venue_id=venue.id,
            planned_date=(datetime.now(UTC) + timedelta(days=1)).date(),
            start_time=time(16),
            end_time=time(18),
            note=f"Post by {owner.email}",
            status=status,
            created_at=datetime.now(UTC),
        )
        db.add(post)
        db.commit()
        return post

    return _make


def make_request(db, post, requester, status="PENDING"):
    request = JoinRequest(
        activity_id=post.id,
        requester_id=requester.id,
        request_message="Can I join?",
        status=status,
        created_at=datetime.now(UTC),
    )
    db.add(request)
    db.commit()
    return request


def make_match(db, post, requester):
    """An accepted request with its match, chat, and one message."""
    request = make_request(db, post, requester, status="ACCEPTED")
    post.status = "MATCHED"
    match = Match(activity_id=post.id, join_request_id=request.id, created_at=datetime.now(UTC))
    db.add(match)
    db.flush()
    chat = Chat(join_request_id=request.id, created_at=datetime.now(UTC))
    db.add(chat)
    db.flush()
    db.add(Message(chat_id=chat.id, sender_id=requester.id, content="Hi!", created_at=datetime.now(UTC)))
    db.commit()
    return request, match, chat


def block(client, auth_headers, blocker, blocked):
    return client.post("/blocks", json={"user_id": blocked.id}, headers=auth_headers(blocker))


def report(client, auth_headers, reporter, **body):
    return client.post("/reports", json={"reason": "HARASSMENT", **body}, headers=auth_headers(reporter))


# --- Blocks (FR-20, FR-30) ----------------------------------------------------------


def test_block_list_and_unblock(client, auth_headers, members):
    zeynep, mert = members["zeynep"], members["mert"]
    assert block(client, auth_headers, zeynep, mert).status_code == 201
    assert block(client, auth_headers, zeynep, mert).status_code == 200  # already blocked

    listed = client.get("/blocks", headers=auth_headers(zeynep)).json()
    assert [(m["user_id"], m["display_name"]) for m in listed] == [(mert.id, "Mert")]
    assert client.get("/blocks", headers=auth_headers(mert)).json() == []  # one direction only

    assert client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep)).status_code == 204
    assert client.get("/blocks", headers=auth_headers(zeynep)).json() == []
    assert client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep)).status_code == 204


def test_cannot_block_yourself_or_an_unknown_member(client, auth_headers, members):
    zeynep = members["zeynep"]
    response = client.post("/blocks", json={"user_id": zeynep.id}, headers=auth_headers(zeynep))
    assert (response.status_code, error_code(response)) == (400, "CANNOT_BLOCK_SELF")
    response = client.post("/blocks", json={"user_id": 9999}, headers=auth_headers(zeynep))
    assert (response.status_code, error_code(response)) == (404, "USER_NOT_FOUND")


def test_blocks_need_a_token(client):
    assert client.post("/blocks", json={"user_id": 1}).status_code == 401
    assert client.get("/blocks").status_code == 401
    assert client.delete("/blocks/1").status_code == 401


def test_block_declines_pending_requests_in_both_directions(
    client, db, auth_headers, members, make_post, sent
):
    zeynep, mert, ali = members["zeynep"], members["mert"], members["ali"]
    mert_asks_zeynep = make_request(db, make_post(zeynep), mert)
    zeynep_asks_mert = make_request(db, make_post(mert), zeynep)
    ali_asks_zeynep = make_request(db, make_post(zeynep), ali)

    block(client, auth_headers, zeynep, mert)
    db.expire_all()
    assert mert_asks_zeynep.status == "REJECTED"
    assert zeynep_asks_mert.status == "REJECTED"
    assert ali_asks_zeynep.status == "PENDING"  # other members are not affected
    # Only the blocked member is told, and only that the request was declined.
    assert [(user_id, p.data["status"]) for user_id, p in sent] == [(mert.id, "REJECTED")]
    assert "block" not in sent[0][1].body.lower()


def test_block_cancels_a_match_and_deletes_its_chat(client, db, auth_headers, members, make_post, sent):
    zeynep, mert = members["zeynep"], members["mert"]
    post = make_post(zeynep)
    request, _, _ = make_match(db, post, mert)

    block(client, auth_headers, zeynep, mert)
    db.expire_all()
    assert request.status == "CANCELLED"
    assert db.get(ActivityPost, post.id).status == "OPEN"
    assert db.query(Match).count() == 0
    assert db.query(Chat).count() == 0
    assert db.query(Message).count() == 0
    assert [(user_id, p.data["status"]) for user_id, p in sent] == [(mert.id, "CANCELLED")]
    assert "block" not in sent[0][1].body.lower()


def test_block_by_the_requester_also_cancels_the_match(client, db, auth_headers, members, make_post, sent):
    zeynep, mert = members["zeynep"], members["mert"]
    post = make_post(zeynep)
    make_match(db, post, mert)
    block(client, auth_headers, mert, zeynep)
    db.expire_all()
    assert db.get(ActivityPost, post.id).status == "OPEN"
    assert [user_id for user_id, _ in sent] == [zeynep.id]


def test_unblock_does_not_restore_requests_or_chats(client, db, auth_headers, members, make_post, sent):
    zeynep, mert = members["zeynep"], members["mert"]
    request, _, _ = make_match(db, make_post(zeynep), mert)
    block(client, auth_headers, zeynep, mert)
    client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep))
    db.expire_all()
    assert request.status == "CANCELLED"
    assert db.query(Chat).count() == 0


def test_blocked_members_do_not_see_each_others_posts(client, db, auth_headers, members, make_post):
    """Done criterion of WBS-8.1, with the feed of WBS-5.1."""
    zeynep, mert, ali = members["zeynep"], members["mert"], members["ali"]
    make_post(zeynep)
    make_post(mert)

    def feed_owners(user):
        items = client.get("/activities", headers=auth_headers(user)).json()["items"]
        return {item["owner_id"] for item in items}

    block(client, auth_headers, zeynep, mert)
    assert mert.id not in feed_owners(zeynep)
    assert zeynep.id not in feed_owners(mert)
    assert feed_owners(ali) == {zeynep.id, mert.id}

    client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep))
    assert mert.id in feed_owners(zeynep)


def test_blocked_member_cannot_open_the_blockers_profile(client, auth_headers, members):
    zeynep, mert = members["zeynep"], members["mert"]
    block(client, auth_headers, zeynep, mert)

    hidden = client.get(f"/users/{zeynep.id}/profile", headers=auth_headers(mert))
    assert (hidden.status_code, error_code(hidden)) == (404, "PROFILE_NOT_FOUND")  # same as unknown

    seen = client.get(f"/users/{mert.id}/profile", headers=auth_headers(zeynep))
    assert seen.status_code == 200
    assert seen.json()["blocked_by_me"] is True

    client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep))
    assert client.get(f"/users/{zeynep.id}/profile", headers=auth_headers(mert)).status_code == 200


def test_shared_block_check_works_in_both_directions(db, members):
    zeynep, mert, ali = members["zeynep"], members["mert"], members["ali"]
    moderation.block(db, zeynep, mert.id)
    assert moderation.is_blocked_between(db, zeynep.id, mert.id)
    assert moderation.is_blocked_between(db, mert.id, zeynep.id)
    assert not moderation.is_blocked_between(db, zeynep.id, ali.id)
    assert moderation.has_blocked(db, zeynep.id, mert.id)
    assert not moderation.has_blocked(db, mert.id, zeynep.id)


# --- Reports (FR-21) ------------------------------------------------------------------


def test_report_a_member(client, db, auth_headers, members):
    zeynep, mert = members["zeynep"], members["mert"]
    response = report(client, auth_headers, zeynep, reported_user_id=mert.id, details="  Rude message  ")
    assert response.status_code == 201
    assert response.json()["status"] == "PENDING"
    saved = db.get(Report, response.json()["id"])
    assert (saved.reporter_id, saved.reported_user_id, saved.reported_post_id) == (zeynep.id, mert.id, None)
    assert (saved.reason, saved.details) == ("HARASSMENT", "Rude message")


def test_report_a_post_reports_its_owner(client, db, auth_headers, members, make_post):
    zeynep, mert = members["zeynep"], members["mert"]
    post = make_post(mert)
    response = report(client, auth_headers, zeynep, post_id=post.id, reason="SPAM")
    assert response.status_code == 201
    saved = db.get(Report, response.json()["id"])
    assert (saved.reported_user_id, saved.reported_post_id, saved.reason) == (mert.id, post.id, "SPAM")

    other = report(client, auth_headers, zeynep, post_id=post.id, reported_user_id=members["ali"].id)
    assert (other.status_code, error_code(other)) == (400, "POST_OWNER_MISMATCH")


def test_cannot_report_yourself_or_your_own_post(client, auth_headers, members, make_post):
    zeynep = members["zeynep"]
    for body in ({"reported_user_id": zeynep.id}, {"post_id": make_post(zeynep).id}):
        response = report(client, auth_headers, zeynep, **body)
        assert (response.status_code, error_code(response)) == (400, "CANNOT_REPORT_SELF")


def test_report_of_an_unknown_member_or_post(client, auth_headers, members):
    zeynep = members["zeynep"]
    assert error_code(report(client, auth_headers, zeynep, reported_user_id=9999)) == "USER_NOT_FOUND"
    assert error_code(report(client, auth_headers, zeynep, post_id=9999)) == "POST_NOT_FOUND"


@pytest.mark.parametrize(
    "body",
    [
        {"reason": "HARASSMENT"},
        {"reason": "RUDE", "reported_user_id": 2},
        {"reason": "HARASSMENT", "reported_user_id": 2, "details": "x" * 1001},
        {"reason": "HARASSMENT", "reported_user_id": 2, "status": "RESOLVED"},
    ],
    ids=["no-target", "unknown-reason", "long-details", "extra-field"],
)
def test_invalid_reports_are_rejected(client, db, auth_headers, members, body):
    response = client.post("/reports", json=body, headers=auth_headers(members["zeynep"]))
    assert response.status_code == 422
    assert db.query(Report).count() == 0


# --- Report evidence (FR-29, WBS-4.4) ---------------------------------------------------


def evidence_of(client, auth_headers, admin, report_id):
    response = client.get(f"/admin/reports/{report_id}", headers=auth_headers(admin))
    assert response.status_code == 200
    return response.json()


def test_report_saves_post_profile_and_messages_without_the_email(client, db, auth_headers, members, make_post):
    zeynep, mert = members["zeynep"], members["mert"]
    post = make_post(mert)
    other_post = make_post(zeynep)
    make_match(db, other_post, mert)  # a chat between the two members
    created = report(client, auth_headers, zeynep, post_id=post.id).json()

    saved = db.get(Report, created["id"]).evidence
    assert saved["post"]["note"] == post.note
    assert saved["reported_member_profile"]["user_id"] == mert.id
    assert [m["content"] for m in saved["messages"]] == ["Hi!"]
    assert "email" not in str(saved)

    detail = evidence_of(client, auth_headers, members["admin"], created["id"])
    assert detail["evidence"]["messages"][0]["sender_id"] == mert.id


def test_member_report_without_a_chat_has_empty_messages_and_no_post(client, db, auth_headers, members):
    created = report(client, auth_headers, members["zeynep"], reported_user_id=members["mert"].id).json()
    saved = db.get(Report, created["id"]).evidence
    assert saved["post"] is None
    assert saved["messages"] == []


@pytest.mark.parametrize("request_status", ["PENDING", "REJECTED", "CANCELLED"])
def test_report_evidence_includes_request_chat_without_a_match(
    client, db, auth_headers, members, make_post, request_status
):
    owner, requester, outsider = members["zeynep"], members["mert"], members["ali"]
    post = make_post(owner)
    request = make_request(db, post, requester, status=request_status)
    chat = Chat(join_request_id=request.id)
    unrelated_request = make_request(db, post, outsider)
    unrelated_chat = Chat(join_request_id=unrelated_request.id)
    db.add_all([chat, unrelated_chat])
    db.flush()
    db.add_all([
        Message(chat_id=chat.id, sender_id=requester.id, content="Relevant message"),
        Message(chat_id=unrelated_chat.id, sender_id=outsider.id, content="Private unrelated message"),
    ])
    db.commit()

    response = report(client, auth_headers, owner, reported_user_id=requester.id)
    assert response.status_code == 201
    evidence = db.get(Report, response.json()["id"]).evidence
    assert [message["content"] for message in evidence["messages"]] == ["Relevant message"]


def test_evidence_outlives_the_end_of_day_deletion(client, db, auth_headers, members, make_post):
    from app.activities import cleanup

    zeynep, mert = members["zeynep"], members["mert"]
    post = make_post(mert)
    created = report(client, auth_headers, zeynep, post_id=post.id).json()

    cleanup.delete_expired_posts(db, post.planned_date)
    assert db.query(ActivityPost).count() == 0

    detail = evidence_of(client, auth_headers, members["admin"], created["id"])
    assert detail["post"]["note"] == post.note  # the admin still sees the post
    assert detail["evidence"]["post"]["note"] == post.note


def test_only_admins_read_evidence(client, auth_headers, members):
    created = report(client, auth_headers, members["zeynep"], reported_user_id=members["mert"].id).json()
    response = client.get(f"/admin/reports/{created['id']}", headers=auth_headers(members["mert"]))
    assert response.status_code == 403
    assert "evidence" not in client.post(
        "/reports", json={"reason": "SPAM", "reported_user_id": members["ali"].id},
        headers=auth_headers(members["zeynep"]),
    ).json()


@pytest.mark.parametrize("action", ["dismiss", "suspend"])
def test_handling_a_report_deletes_its_evidence(client, db, auth_headers, members, action):
    created = report(client, auth_headers, members["zeynep"], reported_user_id=members["mert"].id).json()
    admin_headers = auth_headers(members["admin"])
    if action == "dismiss":
        response = client.post(f"/admin/reports/{created['id']}/dismiss", headers=admin_headers)
    else:
        response = client.post(
            f"/admin/reports/{created['id']}/suspend", json={"duration": "1_DAY"}, headers=admin_headers
        )
    assert response.status_code == 200
    assert response.json()["evidence"] is None
    db.expire_all()
    assert db.get(Report, created["id"]).evidence is None


def test_admin_does_not_see_evidence_after_seven_days_even_before_the_job_ran(db, members):
    zeynep, mert = members["zeynep"], members["mert"]
    now = datetime.now(UTC)
    created = moderation.create_report(
        db, zeynep, moderation.ReportRequest(reported_user_id=mert.id, reason="SPAM"),
        now=now - timedelta(days=7, minutes=1),
    )
    assert db.get(Report, created.id).evidence is not None  # the job has not run

    assert moderation.report_detail(db, created.id, now).evidence is None
    created.created_at = now - timedelta(days=6)
    db.commit()
    assert moderation.report_detail(db, created.id, now).evidence is not None


def test_report_without_evidence_still_works(client, db, auth_headers, members):
    """Reports made before the evidence column existed."""
    old = Report(reporter_id=members["zeynep"].id, reported_user_id=members["mert"].id, reason="SPAM")
    db.add(old)
    db.commit()
    detail = evidence_of(client, auth_headers, members["admin"], old.id)
    assert detail["evidence"] is None
    assert client.get("/admin/reports", headers=auth_headers(members["admin"])).status_code == 200


def test_block_chat_deletion_and_rematch_do_not_change_the_saved_evidence(
    client, db, auth_headers, members, make_post, sent
):
    """FR-29: the evidence is the copy made when the report was submitted."""
    zeynep, mert = members["zeynep"], members["mert"]
    make_match(db, make_post(zeynep), mert)
    created = report(client, auth_headers, zeynep, reported_user_id=mert.id).json()
    original = db.get(Report, created["id"]).evidence
    assert [m["content"] for m in original["messages"]] == ["Hi!"]

    # The first match and its chat are gone (the end-of-day deletion removes them the same way).
    block(client, auth_headers, zeynep, mert)
    assert db.query(Message).count() == 0
    # The pair match again, chat a different conversation, and one of them blocks once more.
    client.delete(f"/blocks/{mert.id}", headers=auth_headers(zeynep))
    _, _, chat = make_match(db, make_post(zeynep), mert)
    db.add(Message(chat_id=chat.id, sender_id=zeynep.id, content="New chat", created_at=datetime.now(UTC)))
    db.commit()
    block(client, auth_headers, mert, zeynep)

    db.expire_all()
    assert db.get(Report, created["id"]).evidence == original


# --- Admin: reports (FR-22) --------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/admin/reports", None),
        ("get", "/admin/reports/1", None),
        ("post", "/admin/reports/1/dismiss", None),
        ("post", "/admin/reports/1/suspend", {"duration": "1_DAY"}),
        ("post", "/admin/users/1/suspend", {"duration": "1_DAY"}),
        ("post", "/admin/users/1/lift-suspension", None),
    ],
)
def test_admin_endpoints_are_for_administrators_only(client, auth_headers, members, method, path, body):
    kwargs = {"json": body} if body else {}
    assert getattr(client, method)(path, **kwargs).status_code == 401
    response = getattr(client, method)(path, headers=auth_headers(members["zeynep"]), **kwargs)
    assert (response.status_code, error_code(response)) == (403, "FORBIDDEN")


def test_admin_lists_open_reports_oldest_first(client, db, auth_headers, members, make_post):
    zeynep, mert, ali, admin = members["zeynep"], members["mert"], members["ali"], members["admin"]
    post = make_post(mert)
    first = moderation.create_report(
        db, zeynep, moderation.ReportRequest(post_id=post.id, reason="SPAM"),
        now=datetime.now(UTC) - timedelta(hours=2),
    )
    second = moderation.create_report(
        db, ali, moderation.ReportRequest(reported_user_id=mert.id, reason="OTHER", details="Fake profile"),
        now=datetime.now(UTC) - timedelta(hours=1),
    )

    listed = client.get("/admin/reports", headers=auth_headers(admin)).json()
    assert [r["id"] for r in listed] == [first.id, second.id]
    top = listed[0]
    assert top["reporter"] == {"user_id": zeynep.id, "display_name": "Zeynep"}
    assert top["reported_member"]["email"] == "mert@itu.edu.tr"
    assert top["post"]["venue"] == "Mustafa İnan Library"
    assert top["earlier_report_count"] == 1
    assert listed[1]["post"] is None


def test_the_report_list_needs_the_same_number_of_queries_for_every_length(
    db, members, make_post, make_user
):
    def queries_for_list():
        statements = []
        listener = lambda *args: statements.append(args[2])
        event.listen(db.get_bind(), "before_cursor_execute", listener)
        try:
            db.expunge_all()
            return len(moderation.list_reports(db)), len(statements)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", listener)

    post_id = make_post(members["mert"]).id
    member_id = members["mert"].id
    reporters = [make_user(email=f"reporter{n}@itu.edu.tr") for n in range(6)]
    for reporter in reporters[:2]:
        moderation.create_report(db, reporter, moderation.ReportRequest(post_id=post_id, reason="SPAM"))
    two, queries_for_two = queries_for_list()
    for reporter in reporters[2:]:
        moderation.create_report(
            db, db.merge(reporter), moderation.ReportRequest(reported_user_id=member_id, reason="SPAM")
        )
    six, queries_for_six = queries_for_list()
    assert (two, six) == (2, 6)
    assert queries_for_six == queries_for_two


def test_admin_sees_report_details_with_profile_and_earlier_reports(client, db, auth_headers, members):
    zeynep, mert, ali, admin = members["zeynep"], members["mert"], members["ali"], members["admin"]
    older = report(client, auth_headers, ali, reported_user_id=mert.id, reason="SPAM").json()
    latest = report(client, auth_headers, zeynep, reported_user_id=mert.id).json()

    detail = client.get(f"/admin/reports/{latest['id']}", headers=auth_headers(admin)).json()
    assert detail["reported_member_profile"]["display_name"] == "Mert"
    assert [r["id"] for r in detail["earlier_reports"]] == [older["id"]]
    assert client.get("/admin/reports/9999", headers=auth_headers(admin)).status_code == 404


def test_report_of_a_deleted_post_keeps_its_member(client, db, auth_headers, members, make_post):
    """The post is deleted at the end of its day (FR-09); the admin sees the saved copy (FR-29)."""
    zeynep, mert, admin = members["zeynep"], members["mert"], members["admin"]
    post = make_post(mert)
    created = report(client, auth_headers, zeynep, post_id=post.id).json()
    db.delete(post)
    db.commit()
    detail = client.get(f"/admin/reports/{created['id']}", headers=auth_headers(admin)).json()
    assert detail["post"]["note"] == post.note
    assert detail["reported_member"]["user_id"] == mert.id


def test_admin_dismisses_a_report(client, db, auth_headers, members):
    zeynep, mert, admin = members["zeynep"], members["mert"], members["admin"]
    created = report(client, auth_headers, zeynep, reported_user_id=mert.id).json()
    headers = auth_headers(admin)

    response = client.post(f"/admin/reports/{created['id']}/dismiss", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "DISMISSED"
    assert db.get(Report, created["id"]).reviewed_by_admin_id == admin.id
    assert client.get("/admin/reports", headers=headers).json() == []
    assert [r["id"] for r in client.get("/admin/reports?status=handled", headers=headers).json()] == [created["id"]]
    assert db.get(User, mert.id).status == "ACTIVE"

    again = client.post(f"/admin/reports/{created['id']}/dismiss", headers=headers)
    assert (again.status_code, error_code(again)) == (409, "REPORT_ALREADY_HANDLED")


# --- Admin: suspension (FR-22, FR-23) --------------------------------------------------------


def test_suspend_a_reported_member_for_7_days(client, db, auth_headers, members):
    zeynep, mert, admin = members["zeynep"], members["mert"], members["admin"]
    mert_session = client.post("/auth/login", json={"email": "mert@itu.edu.tr", "password": PASSWORD}).json()
    created = report(client, auth_headers, zeynep, reported_user_id=mert.id).json()

    response = client.post(
        f"/admin/reports/{created['id']}/suspend", json={"duration": "7_DAYS"}, headers=auth_headers(admin)
    )
    assert response.status_code == 200
    assert response.json()["status"] == "RESOLVED"
    member = response.json()["reported_member"]
    assert member["status"] == "SUSPENDED"
    until = datetime.fromisoformat(member["suspended_until"]).replace(tzinfo=UTC)
    assert abs(until - (datetime.now(UTC) + timedelta(days=7))) < timedelta(minutes=1)

    # FR-23: signed out at once and cannot log in.
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {mert_session['access_token']}"})
    assert me.status_code == 401
    refresh = client.post("/auth/refresh", json={"refresh_token": mert_session["refresh_token"]})
    assert refresh.status_code == 401
    login = client.post("/auth/login", json={"email": "mert@itu.edu.tr", "password": PASSWORD})
    assert (login.status_code, error_code(login)) == (403, "ACCOUNT_SUSPENDED")


def test_suspension_of_1_day_ends_automatically(db, members):
    admin, mert = members["admin"], members["mert"]
    start = datetime.now(UTC)
    moderation.suspend_user(db, admin, mert.id, "1_DAY", now=start)
    with pytest.raises(auth_service.AuthError):
        auth_service.login(db, "mert@itu.edu.tr", PASSWORD, now=start + timedelta(hours=23))
    issued = auth_service.login(db, "mert@itu.edu.tr", PASSWORD, now=start + timedelta(days=1, seconds=1))
    assert issued.user.status == "ACTIVE"
    assert issued.user.suspended_until is None


def test_permanent_suspension_does_not_end(db, members):
    admin, mert = members["admin"], members["mert"]
    out = moderation.suspend_user(db, admin, mert.id, "PERMANENT")
    assert out.suspended_until is None
    with pytest.raises(auth_service.AuthError):
        auth_service.login(db, "mert@itu.edu.tr", PASSWORD, now=datetime.now(UTC) + timedelta(days=3650))


def test_admin_lifts_a_suspension_early(client, auth_headers, members):
    mert, admin = members["mert"], members["admin"]
    headers = auth_headers(admin)
    suspended = client.post(f"/admin/users/{mert.id}/suspend", json={"duration": "PERMANENT"}, headers=headers)
    assert suspended.json() == {"user_id": mert.id, "status": "SUSPENDED", "suspended_until": None}

    lifted = client.post(f"/admin/users/{mert.id}/lift-suspension", headers=headers)
    assert lifted.status_code == 200
    assert lifted.json()["status"] == "ACTIVE"
    login = client.post("/auth/login", json={"email": "mert@itu.edu.tr", "password": PASSWORD})
    assert login.status_code == 200

    again = client.post(f"/admin/users/{mert.id}/lift-suspension", headers=headers)
    assert (again.status_code, error_code(again)) == (409, "NOT_SUSPENDED")


def test_expired_suspension_cannot_be_lifted_again(db, members):
    admin, mert = members["admin"], members["mert"]
    moderation.suspend_user(db, admin, mert.id, "1_DAY", now=datetime.now(UTC) - timedelta(days=2))
    with pytest.raises(auth_service.AuthError) as exc:
        moderation.lift_suspension(db, admin, mert.id)
    assert exc.value.code == "NOT_SUSPENDED"
    assert db.get(User, mert.id).status == "ACTIVE"


def test_administrators_cannot_be_suspended(client, auth_headers, make_user, members):
    other_admin = make_user("admin2@itu.edu.tr", role="ADMIN")
    response = client.post(
        f"/admin/users/{other_admin.id}/suspend", json={"duration": "1_DAY"}, headers=auth_headers(members["admin"])
    )
    assert (response.status_code, error_code(response)) == (400, "CANNOT_SUSPEND_ADMIN")


@pytest.mark.parametrize("body", [{}, {"duration": "3_DAYS"}, {"duration": "1_DAY", "reason": "x"}])
def test_invalid_suspension_is_rejected(client, auth_headers, members, body):
    response = client.post(
        f"/admin/users/{members['mert'].id}/suspend", json=body, headers=auth_headers(members["admin"])
    )
    assert response.status_code == 422


def test_suspend_from_a_handled_report_is_refused(client, db, auth_headers, members):
    zeynep, mert, admin = members["zeynep"], members["mert"], members["admin"]
    created = report(client, auth_headers, zeynep, reported_user_id=mert.id).json()
    client.post(f"/admin/reports/{created['id']}/dismiss", headers=auth_headers(admin))
    response = client.post(
        f"/admin/reports/{created['id']}/suspend", json={"duration": "1_DAY"}, headers=auth_headers(admin)
    )
    assert response.status_code == 409
    assert db.get(User, mert.id).status == "ACTIVE"
