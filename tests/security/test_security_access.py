"""Security tests (WBS-10.3): access to another member's join request (NFR-04)."""

import pytest

from app.database.models import JoinRequest


@pytest.mark.parametrize("who", ["stranger", "owner"])
def test_only_the_requester_can_withdraw_a_request(
    client, db, make_chat, make_user, auth_headers, who
):
    ctx = make_chat()
    request_id = ctx.match.join_request_id
    actor = ctx.owner if who == "owner" else make_user(email="stranger@itu.edu.tr")

    response = client.delete(f"/requests/{request_id}", headers=auth_headers(actor))

    assert response.status_code == 404, response.text
    assert db.get(JoinRequest, request_id) is not None
