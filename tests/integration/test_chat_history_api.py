"""Message history endpoint (WBS-6.1, NFR-04, NFR-10)."""

from app.chat import access, router
from app.chat.service import save_message


def test_history_starts_with_the_join_request_message(client, make_chat, auth_headers):
    ctx = make_chat()

    response = client.get(f"/chats/{ctx.chat.id}/messages", headers=auth_headers(ctx.owner))

    assert response.status_code == 200
    body = response.json()
    assert [m["content"] for m in body] == ["Can I join you?"]
    assert body[0]["sender_id"] == ctx.requester.id
    assert body[0]["client_message_id"] is None


def test_history_supports_catching_up_after_a_message_id(client, db, make_chat, auth_headers):
    ctx = make_chat()
    first, _ = save_message(db, ctx.chat.id, ctx.owner.id, "c-1", "one")
    save_message(db, ctx.chat.id, ctx.owner.id, "c-2", "two")
    save_message(db, ctx.chat.id, ctx.owner.id, "c-3", "three")
    headers = auth_headers(ctx.requester)

    after = client.get(f"/chats/{ctx.chat.id}/messages?after_id={first.id}", headers=headers)
    limited = client.get(f"/chats/{ctx.chat.id}/messages?limit=2", headers=headers)

    assert [m["content"] for m in after.json()] == ["two", "three"]
    assert [m["content"] for m in limited.json()] == ["Can I join you?", "one"]


def test_a_third_member_cannot_read_the_chat(client, make_chat, make_user, auth_headers):
    ctx = make_chat()
    stranger = make_user(email="stranger@itu.edu.tr")

    response = client.get(f"/chats/{ctx.chat.id}/messages", headers=auth_headers(stranger))

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "CHAT_FORBIDDEN"


def test_an_unknown_chat_is_404(client, make_user, auth_headers):
    user = make_user()

    response = client.get("/chats/9999/messages", headers=auth_headers(user))

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "CHAT_NOT_FOUND"


def test_history_requires_a_token(client, make_chat):
    ctx = make_chat()

    assert client.get(f"/chats/{ctx.chat.id}/messages").status_code == 401


def test_history_uses_the_access_seam(client, make_chat, auth_headers, monkeypatch):
    ctx = make_chat()
    monkeypatch.setattr(
        router,
        "resolve_chat_access",
        lambda db, chat_id, user_id: access.ChatAccess(False, False, "BLOCKED"),
    )

    response = client.get(f"/chats/{ctx.chat.id}/messages", headers=auth_headers(ctx.owner))

    assert response.status_code == 403


def test_history_validates_the_paging_parameters(client, make_chat, auth_headers):
    ctx = make_chat()
    headers = auth_headers(ctx.owner)

    assert client.get(f"/chats/{ctx.chat.id}/messages?limit=0", headers=headers).status_code == 422
    assert client.get(f"/chats/{ctx.chat.id}/messages?limit=500", headers=headers).status_code == 422
    assert client.get(f"/chats/{ctx.chat.id}/messages?after_id=-1", headers=headers).status_code == 422
