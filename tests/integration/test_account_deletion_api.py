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


def test_wrong_password_or_open_report_does_not_delete_data(client, db, make_user, auth_headers):
    reporter = make_user(email="reporter@itu.edu.tr")
    reported = make_user(email="reported@itu.edu.tr")
    db.add(Report(reporter_id=reporter.id, reported_user_id=reported.id, reason="SPAM", status="PENDING"))
    db.commit()
    for user in (reporter, reported):
        headers = auth_headers(user)
        assert client.request("DELETE", "/users/me", headers=headers, json={"password": "wrong"}).status_code == 401
        response = client.request("DELETE", "/users/me", headers=headers, json={"password": "campus123"})
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "ACCOUNT_DELETION_UNAVAILABLE"
        assert db.get(User, user.id) is not None
    assert db.query(Report).count() == 1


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
