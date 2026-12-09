"""Chat access rules (WBS-6.1, FR-16, FR-20, FR-23, FR-27): who may read and write."""

from datetime import UTC, datetime, timedelta

import pytest

from app.chat.access import resolve_chat_access
from app.database.models import Block, JoinRequest


def access_of(db, ctx, user):
    return resolve_chat_access(db, ctx.chat.id, user.id)


def test_both_members_of_a_live_match_can_read_and_write(db, make_chat):
    ctx = make_chat()

    for member in (ctx.owner, ctx.requester):
        result = access_of(db, ctx, member)
        assert (result.can_read, result.can_write, result.reason_code) == (True, True, None)


@pytest.mark.parametrize("blocker", ["owner", "requester"])
def test_a_block_in_either_direction_closes_the_chat_for_both(db, make_chat, blocker):
    ctx = make_chat()
    other = ctx.requester if blocker == "owner" else ctx.owner
    db.add(Block(blocker_id=getattr(ctx, blocker).id, blocked_id=other.id))
    db.commit()

    for member in (ctx.owner, ctx.requester):
        result = access_of(db, ctx, member)
        assert (result.can_read, result.can_write, result.reason_code) == (False, False, "BLOCKED")


def test_a_cancelled_match_makes_the_chat_read_only(db, make_chat):
    ctx = make_chat()
    request = ctx.match.join_request_id
    db.get(JoinRequest, request).status = "CANCELLED"
    ctx.post.status = "OPEN"
    db.commit()

    for member in (ctx.owner, ctx.requester):
        result = access_of(db, ctx, member)
        assert (result.can_read, result.can_write, result.reason_code) == (
            True,
            False,
            "MATCH_NOT_ACTIVE",
        )


def test_a_post_that_is_not_matched_is_read_only(db, make_chat):
    ctx = make_chat()
    ctx.post.status = "OPEN"
    db.commit()

    result = access_of(db, ctx, ctx.owner)

    assert (result.can_read, result.can_write) == (True, False)


def test_a_suspended_partner_makes_the_chat_read_only(db, make_chat):
    ctx = make_chat()
    ctx.requester.status = "SUSPENDED"
    ctx.requester.suspended_until = datetime.now(UTC) + timedelta(days=1)
    db.commit()

    owner = access_of(db, ctx, ctx.owner)
    requester = access_of(db, ctx, ctx.requester)

    assert (owner.can_read, owner.can_write, owner.reason_code) == (True, False, "PARTNER_NOT_ACTIVE")
    assert (requester.can_read, requester.reason_code) == (False, "ACCOUNT_NOT_ACTIVE")


def test_a_permanent_suspension_has_no_access(db, make_chat):
    ctx = make_chat()
    ctx.owner.status = "SUSPENDED"
    ctx.owner.suspended_until = None
    db.commit()

    assert access_of(db, ctx, ctx.owner).reason_code == "ACCOUNT_NOT_ACTIVE"


def test_an_expired_suspension_counts_as_ended_like_at_login(db, make_chat):
    ctx = make_chat()
    ctx.owner.status = "SUSPENDED"
    ctx.owner.suspended_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()

    for member in (ctx.owner, ctx.requester):
        result = access_of(db, ctx, member)
        assert (result.can_read, result.can_write) == (True, True)
    assert ctx.owner.status == "SUSPENDED"  # the check does not change the account


def test_a_member_who_is_not_verified_has_no_access(db, make_chat):
    ctx = make_chat()
    ctx.owner.status = "PENDING"
    db.commit()

    assert access_of(db, ctx, ctx.owner).reason_code == "ACCOUNT_NOT_ACTIVE"


def test_the_not_a_participant_rule_comes_before_the_block_rule(db, make_chat, make_user):
    ctx = make_chat()
    stranger = make_user(email="stranger@itu.edu.tr")
    db.add(Block(blocker_id=ctx.owner.id, blocked_id=ctx.requester.id))
    db.commit()

    assert access_of(db, ctx, stranger).reason_code == "NOT_A_PARTICIPANT"
