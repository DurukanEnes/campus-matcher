from datetime import timedelta

import pytest

from app.activities.service import now_local
from app.database.models import ActivityPost, Chat, JoinRequest, Match, Report, User


def test_delete_requester_cancels_match_and_revokes_session(client, db, make_chat, auth_headers, monkeypatch):
    ctx = make_chat(planned_date=now_local().date() - timedelta(days=1))
    notices = []
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda _db, uid, payload: notices.append((uid, payload)))
    headers = auth_headers(ctx.requester)
    user_id, post_id, chat_id, match_id = ctx.requester.id, ctx.post.id, ctx.chat.id, ctx.match.id
    response = client.request("DELETE", "/users/me", headers=headers, json={"password": "campus123"})
    assert response.status_code == 204
    assert db.get(User, user_id) is None
    assert db.get(ActivityPost, post_id).status == "OPEN"
    assert db.get(Match, match_id) is None
    assert db.get(Chat, chat_id) is None
    assert notices[0][0] == ctx.owner.id
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_delete_owner_notifies_requester_and_removes_post(client, db, make_chat, auth_headers, monkeypatch):
    ctx = make_chat(planned_date=now_local().date() + timedelta(days=1))
    notices = []
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda _db, uid, payload: notices.append((uid, payload)))
    post_id, requester_id = ctx.post.id, ctx.requester.id
    response = client.request("DELETE", "/users/me", headers=auth_headers(ctx.owner), json={"password": "campus123"})
    assert response.status_code == 204
    assert db.get(ActivityPost, post_id) is None
    assert notices[0][0] == requester_id
    assert db.query(JoinRequest).count() == 0


def test_wrong_password_does_not_delete_data(client, db, make_user, auth_headers):
    user = make_user()
    response = client.request("DELETE", "/users/me", headers=auth_headers(user), json={"password": "wrong"})
    assert response.status_code == 401
    assert db.get(User, user.id) is not None


def test_an_open_report_survives_both_accounts_and_can_still_be_handled(client, db, make_user, auth_headers):
    """FR-25, FR-29: the evidence is kept until an administrator handles the report."""
    reporter = make_user(email="reporter@itu.edu.tr", display_name="Reporter")
    reported = make_user(email="reported@itu.edu.tr", display_name="Reported")
    admin = auth_headers(make_user(email="admin@itu.edu.tr", role="ADMIN"))
    report_id = client.post(
        "/reports", headers=auth_headers(reporter), json={"reported_user_id": reported.id, "reason": "SPAM"}
    ).json()["id"]

    for user, emptied in ((reported, "reported_member"), (reporter, "reporter")):
        headers = auth_headers(user)
        assert client.request("DELETE", "/users/me", headers=headers, json={"password": "campus123"}).status_code == 204
        db.expire_all()
        (listed,) = client.get("/admin/reports", headers=admin).json()
        assert listed["id"] == report_id and listed[emptied] is None

    detail = client.get(f"/admin/reports/{report_id}", headers=admin).json()
    assert detail["evidence"]["reported_member_profile"]["display_name"] == "Reported"
    assert detail["reported_member_profile"] is None
    assert detail["earlier_reports"] == [] and detail["earlier_report_count"] == 0

    # Nobody is left to suspend; dismissing deletes the evidence.
    suspended = client.post(f"/admin/reports/{report_id}/suspend", headers=admin, json={"duration": "1_DAY"})
    assert (suspended.status_code, suspended.json()["detail"]["code"]) == (404, "USER_NOT_FOUND")
    dismissed = client.post(f"/admin/reports/{report_id}/dismiss", headers=admin)
    assert dismissed.status_code == 200
    assert dismissed.json()["evidence"] is None


def test_handled_reports_are_deleted_with_the_account(client, db, make_user, auth_headers):
    reporter = make_user(email="reporter@itu.edu.tr")
    reported = make_user(email="reported@itu.edu.tr")
    db.add(Report(reporter_id=reporter.id, reported_user_id=reported.id, reason="SPAM", status="DISMISSED"))
    db.commit()
    response = client.request("DELETE", "/users/me", headers=auth_headers(reported), json={"password": "campus123"})
    assert response.status_code == 204
    assert db.query(Report).count() == 0


@pytest.mark.parametrize("suspended", ["owner", "requester"])
def test_suspension_cancels_started_match(client, db, make_chat, make_user, auth_headers, monkeypatch, suspended):
    ctx = make_chat(planned_date=now_local().date() - timedelta(days=1))
    admin = make_user(email="admin@itu.edu.tr", role="ADMIN")
    notices = []
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda _db, uid, payload: notices.append((uid, payload)))
    target = getattr(ctx, suspended)
    target_id, post_id, match_id = target.id, ctx.post.id, ctx.match.id
    recipient_id = ctx.requester.id if suspended == "owner" else ctx.owner.id
    response = client.post(f"/admin/users/{target_id}/suspend", headers=auth_headers(admin), json={"duration": "1_DAY"})
    assert response.status_code == 200
    assert db.get(Match, match_id) is None
    if suspended == "owner":
        assert db.get(ActivityPost, post_id) is None
    else:
        assert db.get(ActivityPost, post_id).status == "OPEN"
    assert notices[0][0] == recipient_id
