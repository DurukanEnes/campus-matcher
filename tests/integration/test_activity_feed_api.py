
"""Activity feed (WBS-5.1, FR-10 through FR-12)."""

from datetime import UTC, datetime, time, timedelta

import pytest

from app.database.models import ActivityPost, Block, Category, Venue
from app.routers.activities import ISTANBUL, get_activity_feed


def _today():
    return datetime.now(ISTANBUL).date()


def _catalog(db):
    library = Category(name="Library")
    gym = Category(name="Gym")
    db.add_all([library, gym])
    db.flush()

    library_venue = Venue(name="Mustafa İnan Library", category_id=library.id)
    gym_venue = Venue(name="Ayazağa Campus Gym", category_id=gym.id)
    db.add_all([library_venue, gym_venue])
    db.commit()

    return library, gym, library_venue, gym_venue


def _post(
    db,
    owner,
    category,
    venue,
    *,
    planned_date=None,
    start_time=time(16),
    end_time=time(18),
    status="OPEN",
    created_at=None,
):
    post = ActivityPost(
        owner_id=owner.id,
        category_id=category.id,
        venue_id=venue.id,
        planned_date=planned_date or _today() + timedelta(days=1),
        start_time=start_time,
        end_time=end_time,
        note=f"Post by {owner.email}",
        status=status,
        created_at=created_at or datetime.now(UTC),
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def _feed(client, user, auth_headers, **params):
    return client.get("/activities", params=params, headers=auth_headers(user))


def test_feed_requires_authentication(client):
    assert client.get("/activities").status_code == 401


def test_feed_lists_other_members_open_unexpired_posts_newest_first(
    client, db, make_user, auth_headers
):
    viewer = make_user("viewer@itu.edu.tr")
    owner = make_user("owner@itu.edu.tr")
    other_owner = make_user("other@itu.edu.tr")
    library, gym, library_venue, gym_venue = _catalog(db)

    now = datetime.now(UTC)
    newest = _post(db, owner, library, library_venue, created_at=now)
    older = _post(
        db,
        other_owner,
        gym,
        gym_venue,
        created_at=now - timedelta(minutes=1),
    )
    _post(db, viewer, library, library_venue)
    _post(db, owner, library, library_venue, status="MATCHED")
    _post(
        db,
        owner,
        library,
        library_venue,
        planned_date=_today() - timedelta(days=1),
    )

    response = _feed(client, viewer, auth_headers)

    assert response.status_code == 200
    body = response.json()

    assert [item["id"] for item in body["items"]] == [newest.id, older.id]
    assert body["next_cursor"] is None
    assert body["has_more"] is False
    assert body["items"][0]["category"] == "Library"
    assert body["items"][0]["venue"] == library_venue.name


def test_feed_combines_category_venue_and_hour_filters(
    client, db, make_user, auth_headers
):
    viewer = make_user("viewer@itu.edu.tr")
    owner = make_user("owner@itu.edu.tr")
    library, gym, library_venue, gym_venue = _catalog(db)

    matching = _post(
        db, owner, library, library_venue,
        start_time=time(18), end_time=time(20)
    )
    _post(
        db, owner, library, library_venue,
        start_time=time(9), end_time=time(11)
    )
    _post(
        db, owner, gym, gym_venue,
        start_time=time(18), end_time=time(20)
    )

    response = _feed(
        client,
        viewer,
        auth_headers,
        category="Library",
        venue=library_venue.name,
        **{"from": 15, "to": 21},
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [matching.id]


@pytest.mark.parametrize("blocker_is_viewer", [True, False])
def test_feed_hides_posts_between_members_blocked_in_either_direction(
    client, db, make_user, auth_headers, blocker_is_viewer
):
    viewer = make_user("viewer@itu.edu.tr")
    visible_owner = make_user("visible@itu.edu.tr")
    blocked_owner = make_user("blocked@itu.edu.tr")
    library, _, library_venue, _ = _catalog(db)

    visible = _post(db, visible_owner, library, library_venue)
    _post(db, blocked_owner, library, library_venue)

    db.add(
        Block(
            blocker_id=viewer.id if blocker_is_viewer else blocked_owner.id,
            blocked_id=blocked_owner.id if blocker_is_viewer else viewer.id,
        )
    )
    db.commit()

    response = _feed(client, viewer, auth_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [visible.id]


def test_feed_cursor_pagination_without_duplicates_or_missing_posts(
    client, db, make_user, auth_headers
):
    viewer = make_user("viewer@itu.edu.tr")
    owner = make_user("owner@itu.edu.tr")
    library, _, library_venue, _ = _catalog(db)

    now = datetime.now(UTC)
    posts = [
        _post(
            db,
            owner,
            library,
            library_venue,
            created_at=now + timedelta(seconds=i),
        )
        for i in range(25)
    ]

    expected_ids = [
        post.id for post in sorted(
            posts,
            key=lambda post: (post.created_at, post.id),
            reverse=True,
        )
    ]

    first = _feed(client, viewer, auth_headers)

    assert first.status_code == 200
    first_body = first.json()
    first_ids = [item["id"] for item in first_body["items"]]

    assert len(first_ids) == 20
    assert first_body["has_more"] is True
    assert first_body["next_cursor"] is not None

    second = _feed(
        client,
        viewer,
        auth_headers,
        cursor=first_body["next_cursor"],
    )

    assert second.status_code == 200
    second_body = second.json()
    second_ids = [item["id"] for item in second_body["items"]]

    assert len(second_ids) == 5
    assert second_body["has_more"] is False
    assert second_body["next_cursor"] is None

    all_ids = first_ids + second_ids

    assert all_ids == expected_ids
    assert len(all_ids) == len(set(all_ids))


def test_feed_rejects_invalid_hour_range(client, make_user, auth_headers):
    viewer = make_user("viewer@itu.edu.tr")

    response = _feed(
        client,
        viewer,
        auth_headers,
        **{"from": 18, "to": 18},
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_HOUR_RANGE"


def test_feed_rejects_unknown_category(client, make_user, auth_headers):
    viewer = make_user("viewer@itu.edu.tr")

    response = _feed(
        client,
        viewer,
        auth_headers,
        category="UnknownCategory",
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "UNKNOWN_CATEGORY"


def test_feed_rejects_unknown_venue(client, make_user, auth_headers):
    viewer = make_user("viewer@itu.edu.tr")

    response = _feed(
        client,
        viewer,
        auth_headers,
        venue="Unknown Venue",
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "UNKNOWN_VENUE"


def test_feed_accepts_to_24(client, db, make_user, auth_headers):
    viewer = make_user("viewer@itu.edu.tr")
    owner = make_user("owner@itu.edu.tr")
    library, _, library_venue, _ = _catalog(db)

    late_post = _post(
        db,
        owner,
        library,
        library_venue,
        start_time=time(23),
        end_time=time(23, 59),
    )

    response = _feed(
        client,
        viewer,
        auth_headers,
        **{"from": 18, "to": 24},
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [late_post.id]


def test_feed_rejects_invalid_cursor(client, make_user, auth_headers):
    viewer = make_user("viewer@itu.edu.tr")

    response = _feed(
        client,
        viewer,
        auth_headers,
        cursor="not-a-valid-cursor!",
    )

    assert response.status_code == 422


def test_feed_query_returns_filtered_items_without_http_client(db, make_user):
    viewer = make_user("viewer@itu.edu.tr")
    owner = make_user("owner@itu.edu.tr")
    library, gym, library_venue, gym_venue = _catalog(db)

    matching = _post(
        db, owner, library, library_venue,
        start_time=time(18), end_time=time(20)
    )
    _post(
        db, owner, gym, gym_venue,
        start_time=time(18), end_time=time(20)
    )

    page = get_activity_feed(
        user=viewer,
        db=db,
        category="Library",
        from_hour=15,
        to_hour=21,
    )

    assert [item.id for item in page.items] == [matching.id]
    assert page.has_more is False


@pytest.mark.parametrize("blocker_is_viewer", [True, False])
def test_feed_query_hides_own_closed_expired_and_blocked_posts(
    db, make_user, blocker_is_viewer
):
    viewer = make_user("viewer@itu.edu.tr")
    visible_owner = make_user("visible@itu.edu.tr")
    blocked_owner = make_user("blocked@itu.edu.tr")
    library, _, library_venue, _ = _catalog(db)

    visible = _post(db, visible_owner, library, library_venue)
    _post(db, viewer, library, library_venue)
    _post(db, visible_owner, library, library_venue, status="MATCHED")
    _post(
        db,
        visible_owner,
        library,
        library_venue,
        planned_date=_today() - timedelta(days=1),
    )
    _post(db, blocked_owner, library, library_venue)

    db.add(
        Block(
            blocker_id=viewer.id if blocker_is_viewer else blocked_owner.id,
            blocked_id=blocked_owner.id if blocker_is_viewer else viewer.id,
        )
    )
    db.commit()

    page = get_activity_feed(user=viewer, db=db)

    assert [item.id for item in page.items] == [visible.id]
    assert page.has_more is False
