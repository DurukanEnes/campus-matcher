from datetime import timedelta

import pytest

from app.activities.service import now_local
from app.database.models import ActivityPost, Chat, JoinRequest, Match


@pytest.mark.parametrize("actor", ["owner", "requester"])
def test_cancel_match_reopens_post_and_keeps_chat_read_only(client, db, make_chat, auth_headers, monkeypatch, actor):
    ctx = make_chat(planned_date=now_local().date() + timedelta(days=1))
    notices = []
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda _db, user_id, payload: notices.append((user_id, payload)))
    member = getattr(ctx, actor)
    match_id, chat_id, request_id, post_id = ctx.match.id, ctx.chat.id, ctx.match.join_request_id, ctx.post.id
    response = client.post(f"/matches/{match_id}/cancel", headers=auth_headers(member))
    assert response.status_code == 204
    assert db.get(ActivityPost, post_id).status == "OPEN"
    assert db.get(JoinRequest, request_id).status == "CANCELLED"
    assert db.get(Match, match_id) is None
    assert db.get(Chat, chat_id) is not None
    assert client.get(f"/chats/{chat_id}", headers=auth_headers(member)).json()["can_write"] is False
    assert notices[0][0] == (ctx.requester.id if actor == "owner" else ctx.owner.id)
    assert notices[0][1].data["status"] == "CANCELLED"


def test_cancel_requires_participant_and_before_start(client, db, make_chat, make_user, auth_headers):
    ctx = make_chat(planned_date=now_local().date() - timedelta(days=1))
    outsider = make_user(email="outsider@itu.edu.tr")
    path = f"/matches/{ctx.match.id}/cancel"
    assert client.post(path, headers=auth_headers(outsider)).status_code == 403
    assert client.post(path, headers=auth_headers(ctx.owner)).status_code == 409
    assert db.get(Match, ctx.match.id) is not None


def test_delete_matched_post_notifies_and_deletes_chat(client, db, make_chat, auth_headers, monkeypatch):
    ctx = make_chat(planned_date=now_local().date() - timedelta(days=1))
    notices = []
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda _db, user_id, payload: notices.append((user_id, payload)))
    post_id, chat_id, requester_id = ctx.post.id, ctx.chat.id, ctx.requester.id
    response = client.delete(f"/activities/{post_id}", headers=auth_headers(ctx.owner))
    assert response.status_code == 204
    assert db.get(ActivityPost, post_id) is None
    assert db.get(Chat, chat_id) is None
    assert notices[0][0] == requester_id
