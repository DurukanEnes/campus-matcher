"""Security tests (WBS-10.3): input validation, in addition to the field rules already tested in
tests/integration and tests/unit.
"""

from datetime import timedelta

from app.activities.service import now_local
from app.chat.schemas import MAX_FRAME_CHARS
from app.database.models import ActivityPost, JoinRequest, Message

INJECTION = "'; DROP TABLE users; --"


def _post_body(venue, **extra):
    return {
        "category": "Library",
        "venue_id": venue.id,
        "planned_date": (now_local().date() + timedelta(days=1)).isoformat(),
        "start_time": "10:00",
        "end_time": "11:00",
        **extra,
    }


def test_server_owned_post_fields_cannot_be_set_by_the_client(
    client, db, make_user, make_venue, auth_headers
):
    me = make_user(email="me@itu.edu.tr")
    other = make_user(email="other@itu.edu.tr")
    body = _post_body(make_venue(), owner_id=other.id, status="MATCHED", id=999)

    response = client.post("/activities", json=body, headers=auth_headers(me))

    assert response.status_code == 201, response.text
    post = db.get(ActivityPost, response.json()["id"])
    assert (post.owner_id, post.status, post.id != 999) == (me.id, "OPEN", True)


def test_server_owned_request_fields_and_sql_text_are_harmless(
    client, db, make_user, make_venue, auth_headers
):
    owner = make_user(email="owner@itu.edu.tr")
    requester = make_user(email="requester@itu.edu.tr")
    other = make_user(email="other@itu.edu.tr")
    created = client.post(
        "/activities", json=_post_body(make_venue(), note=INJECTION), headers=auth_headers(owner)
    )

    response = client.post(
        f"/activities/{created.json()['id']}/requests",
        json={"request_message": INJECTION, "status": "ACCEPTED", "requester_id": other.id},
        headers=auth_headers(requester),
    )

    assert response.status_code == 201, response.text
    stored = db.get(JoinRequest, response.json()["id"])
    assert (stored.status, stored.requester_id) == ("PENDING", requester.id)
    assert stored.request_message == INJECTION
    assert db.get(ActivityPost, created.json()["id"]).note == INJECTION


def test_an_oversized_chat_frame_is_refused_and_not_stored(client, db, make_chat, auth_headers):
    ctx = make_chat()
    token = auth_headers(ctx.owner)["Authorization"].split()[1]
    before = db.query(Message).count()

    with client.websocket_connect(f"/ws/chats/{ctx.chat.id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json() == {"type": "auth_ok"}
        # A valid message in a frame that is too long: only the frame limit can refuse it.
        ws.send_json(
            {
                "type": "message",
                "client_message_id": "big",
                "content": "hello",
                "padding": "x" * MAX_FRAME_CHARS,
            }
        )
        answer = ws.receive_json()

    assert (answer["type"], answer.get("code")) == ("error", "INVALID_FRAME"), answer
    assert db.query(Message).count() == before
