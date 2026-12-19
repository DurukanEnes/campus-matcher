"""Security tests (WBS-10.3): access to another member's join request (NFR-04)."""

from app.database.models import JoinRequest


def test_the_post_owner_cannot_withdraw_a_request(client, db, make_chat, auth_headers):
    ctx = make_chat()
    request_id = ctx.match.join_request_id

    response = client.delete(f"/requests/{request_id}", headers=auth_headers(ctx.owner))

    assert response.status_code == 404, response.text
    assert db.get(JoinRequest, request_id) is not None
