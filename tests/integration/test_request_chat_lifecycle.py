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

