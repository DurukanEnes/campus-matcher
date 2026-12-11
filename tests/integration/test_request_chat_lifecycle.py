from datetime import timedelta

from app.activities.service import now_local
from app.database.models import ActivityPost, Chat, Message


def test_pending_rejected_retry_and_sent_chat_ids(client, db, make_user, make_venue, auth_headers, monkeypatch):
    monkeypatch.setattr("app.routers.join_requests.send_to_user", lambda *_: 0)
    owner = make_user(email="owner@itu.edu.tr", display_name="Owner")
    requester = make_user(email="requester@itu.edu.tr")
    outsider = make_user(email="outsider@itu.edu.tr")
    venue = make_venue()
    from datetime import time

    post = ActivityPost(owner_id=owner.id, category_id=venue.category_id, venue_id=venue.id,
                        planned_date=now_local().date() + timedelta(days=1), start_time=time(10), end_time=time(11))
    db.add(post)
    db.commit()
    url = f"/activities/{post.id}/requests"
    created = client.post(url, json={"request_message": "Hello"}, headers=auth_headers(requester))
    assert created.status_code == 201
    assert created.json()["activity"] == {
        "id": post.id,
        "owner_id": owner.id,
        "owner_name": "Owner",
        "category": "Library",
        "venue": venue.name,
        "planned_date": post.planned_date.isoformat(),
        "start_time": "10:00:00",
        "end_time": "11:00:00",
    }
    request_id = created.json()["id"]
    chat_id = created.json()["chat_id"]
    assert client.get(f"/chats/{chat_id}", headers=auth_headers(requester)).json()["can_write"]
    assert client.get(f"/chats/{chat_id}", headers=auth_headers(outsider)).status_code == 403
    assert client.get(url, headers=auth_headers(owner)).json()[0]["chat_id"] == chat_id
    assert client.get("/requests/sent", headers=auth_headers(requester)).json()[0]["chat_id"] == chat_id
    assert client.get("/requests/sent", headers=auth_headers(outsider)).json() == []
    assert client.post(url, json={"request_message": "Again"}, headers=auth_headers(requester)).status_code == 409
    assert client.post(f"/requests/{request_id}/reject", headers=auth_headers(owner)).status_code == 200
    assert not client.get(f"/chats/{chat_id}", headers=auth_headers(requester)).json()["can_write"]
    retry = client.post(url, json={"request_message": "Again"}, headers=auth_headers(requester))
    assert retry.status_code == 201
    assert retry.json()["chat_id"] != chat_id
    assert {r["status"] for r in client.get("/requests/sent", headers=auth_headers(requester)).json()} == {"PENDING", "REJECTED"}
    assert client.delete(f"/requests/{retry.json()['id']}", headers=auth_headers(outsider)).status_code == 404
    assert client.delete(f"/requests/{retry.json()['id']}", headers=auth_headers(requester)).status_code == 204
    assert db.get(Chat, retry.json()["chat_id"]) is None
    assert db.query(Message).filter_by(chat_id=retry.json()["chat_id"]).count() == 0
    assert db.get(Chat, chat_id) is not None


def test_matched_request_keeps_activity_details_for_both_members(
    client, make_chat, make_user, auth_headers, monkeypatch
):
    monkeypatch.setattr("app.activities.matches.send_to_user", lambda *_: 0)
    ctx = make_chat(planned_date=now_local().date() + timedelta(days=1))
    stranger = make_user(email="stranger@itu.edu.tr")
    requester_headers = auth_headers(ctx.requester)
    owner_headers = auth_headers(ctx.owner)

    assert client.get("/activities", headers=requester_headers).json()["items"] == []
    sent = client.get("/requests/sent", headers=requester_headers).json()
    incoming = client.get(f"/activities/{ctx.post.id}/requests", headers=owner_headers).json()
    assert len(sent) == len(incoming) == 1
    assert sent[0]["status"] == incoming[0]["status"] == "ACCEPTED"
    assert sent[0]["activity"] == incoming[0]["activity"] == {
        "id": ctx.post.id,
        "owner_id": ctx.owner.id,
        "owner_name": "Owner",
        "category": "Library",
        "venue": "Mustafa İnan Library",
        "planned_date": ctx.post.planned_date.isoformat(),
        "start_time": "10:00:00",
        "end_time": "11:00:00",
    }
    assert client.get("/requests/sent", headers=auth_headers(stranger)).json() == []
    assert client.get(f"/activities/{ctx.post.id}/requests", headers=auth_headers(stranger)).status_code == 403
    assert client.post(f"/matches/{ctx.match.id}/cancel", headers=requester_headers).status_code == 204
    cancelled = client.get("/requests/sent", headers=requester_headers).json()[0]
    assert cancelled["status"] == "CANCELLED"
    assert cancelled["activity"] == sent[0]["activity"]

