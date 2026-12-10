"""Chat persistence, de-duplication, and the access seam (WBS-6.1)."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.chat import service
from app.chat.access import get_chat_participants, resolve_chat_access
from app.database.models import Message


def test_save_message_stores_a_new_message(db, make_chat):
    ctx = make_chat()

    message, duplicate = service.save_message(db, ctx.chat.id, ctx.owner.id, "c-1", "Hello")

    assert duplicate is False
    assert message.id is not None
    assert (message.chat_id, message.sender_id, message.content) == (
        ctx.chat.id,
        ctx.owner.id,
        "Hello",
    )
    assert message.client_message_id == "c-1"


def test_resending_the_same_client_message_id_stores_it_once(db, make_chat):
    ctx = make_chat()
    first, _ = service.save_message(db, ctx.chat.id, ctx.owner.id, "c-1", "Hello")

    again, duplicate = service.save_message(db, ctx.chat.id, ctx.owner.id, "c-1", "Hello")

    assert duplicate is True
    assert again.id == first.id
    stored = db.query(Message).filter_by(chat_id=ctx.chat.id, client_message_id="c-1").count()
    assert stored == 1


def test_the_same_client_message_id_from_the_other_member_is_a_new_message(db, make_chat):
    ctx = make_chat()
    service.save_message(db, ctx.chat.id, ctx.owner.id, "c-1", "From the owner")

    other, duplicate = service.save_message(db, ctx.chat.id, ctx.requester.id, "c-1", "From you")

    assert duplicate is False
    assert other.content == "From you"


def test_messages_without_a_client_id_never_collide(db, make_chat):
    ctx = make_chat()  # the join request message already has no client id
    db.add(Message(chat_id=ctx.chat.id, sender_id=ctx.requester.id, content="second"))
    db.commit()

    assert db.query(Message).filter_by(chat_id=ctx.chat.id).count() == 2


def test_the_database_rejects_a_duplicate_even_without_the_service(db, make_chat):
    ctx = make_chat()

    def add_same_message():
        db.add(
            Message(
                chat_id=ctx.chat.id,
                sender_id=ctx.owner.id,
                client_message_id="same",
                content="x",
            )
        )
        db.commit()

    add_same_message()
    with pytest.raises(IntegrityError):
        add_same_message()
    db.rollback()


def test_save_message_for_a_deleted_chat_raises(db, make_chat):
    ctx = make_chat()
    chat_id, owner_id = ctx.chat.id, ctx.owner.id
    db.delete(ctx.chat)
    db.commit()

    with pytest.raises(IntegrityError):
        service.save_message(db, chat_id, owner_id, "c-1", "Hello")


def test_list_messages_is_ordered_and_supports_after_id_and_limit(db, make_chat):
    ctx = make_chat()
    for number in range(1, 4):
        service.save_message(db, ctx.chat.id, ctx.owner.id, f"c-{number}", f"m{number}")

    everything = service.list_messages(db, ctx.chat.id)
    assert [m.content for m in everything] == ["Can I join you?", "m1", "m2", "m3"]
    assert [m.content for m in service.list_messages(db, ctx.chat.id, after_id=everything[1].id)] == [
        "m2",
        "m3",
    ]
    assert [m.content for m in service.list_messages(db, ctx.chat.id, limit=2)] == [
        "Can I join you?",
        "m1",
    ]


def test_list_messages_only_returns_the_given_chat(db, make_chat):
    first = make_chat()
    second = make_chat(owner_email="o2@itu.edu.tr", requester_email="r2@itu.edu.tr")

    assert {m.chat_id for m in service.list_messages(db, first.chat.id)} == {first.chat.id}
    assert {m.chat_id for m in service.list_messages(db, second.chat.id)} == {second.chat.id}


def test_participants_are_the_post_owner_and_the_requester(db, make_chat):
    ctx = make_chat()

    assert get_chat_participants(db, ctx.chat.id) == (ctx.owner.id, ctx.requester.id)
    assert get_chat_participants(db, 9999) is None


def test_access_baseline_for_the_two_members(db, make_chat):
    ctx = make_chat()

    for member in (ctx.owner, ctx.requester):
        access = resolve_chat_access(db, ctx.chat.id, member.id)
        assert access.can_read is True
        assert access.can_write is True


def test_access_baseline_refuses_a_third_member(db, make_chat, make_user):
    ctx = make_chat()
    stranger = make_user(email="stranger@itu.edu.tr")

    access = resolve_chat_access(db, ctx.chat.id, stranger.id)

    assert access.can_read is False
    assert access.can_write is False
    assert access.reason_code == "NOT_A_PARTICIPANT"


def test_access_baseline_for_a_missing_chat_is_none(db, make_user):
    user = make_user()

    assert resolve_chat_access(db, 9999, user.id) is None


def test_access_baseline_refuses_a_suspended_member(db, make_chat):
    ctx = make_chat()
    ctx.owner.status = "SUSPENDED"
    db.commit()

    access = resolve_chat_access(db, ctx.chat.id, ctx.owner.id)

    assert access.can_read is False
    assert access.reason_code == "ACCOUNT_NOT_ACTIVE"
