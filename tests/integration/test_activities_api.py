"""Activity post API (WBS-4.2): FR-06, FR-07, FR-08, NFR-03, NFR-04."""

from datetime import datetime

import pytest

from app.activities import service
from app.database.models import ActivityPost, JoinRequest

NOW = datetime(2026, 12, 4, 15, 30, tzinfo=service.ISTANBUL)
TODAY = "2026-12-04"
TOMORROW = "2026-12-05"


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(service, "now_local", lambda: NOW)


@pytest.fixture
def owner(make_user):
    return make_user(email="owner@itu.edu.tr")


@pytest.fixture
def venue(make_venue):
    return make_venue()


def body(venue, **overrides):
    data = {
        "category": "Library",
        "venue_id": venue.id,
        "planned_date": TOMORROW,
        "start_time": "19:00",
        "end_time": "23:00",
        "note": "Studying for finals",
    }
    data.update(overrides)
    return data


def create(client, headers, venue, **overrides):
    return client.post("/activities", json=body(venue, **overrides), headers=headers)


def error_code(response):
    return response.json()["detail"]["code"]


# --- authentication -------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/activities"),
        ("get", "/activities/mine"),
        ("get", "/activities/1"),
        ("patch", "/activities/1"),
        ("delete", "/activities/1"),
    ],
)
def test_every_endpoint_requires_authentication(client, method, path):
    assert getattr(client, method)(path).status_code == 401


# --- create (FR-06) -------------------------------------------------------


def test_create_post(client, db, owner, venue, auth_headers):
    response = create(client, auth_headers(owner), venue)

    assert response.status_code == 201
    data = response.json()
    assert data["category"] == "Library"
    assert data["venue"] == {"id": venue.id, "name": venue.name}
    assert data["planned_date"] == TOMORROW
    assert data["start_time"] == "19:00:00"
    assert data["end_time"] == "23:00:00"
    assert data["note"] == "Studying for finals"
    assert data["status"] == "OPEN"
    assert db.query(ActivityPost).one().owner_id == owner.id


def test_note_is_optional(client, owner, venue, auth_headers):
    response = create(client, auth_headers(owner), venue, note=None)
    assert response.status_code == 201
    assert response.json()["note"] is None


def test_blank_note_is_stored_as_empty(client, owner, venue, auth_headers):
    response = create(client, auth_headers(owner), venue, note="   ")
    assert response.json()["note"] is None


def test_too_long_note_is_422(client, owner, venue, auth_headers):
    assert create(client, auth_headers(owner), venue, note="x" * 301).status_code == 422


def test_unknown_category_is_422(client, owner, venue, auth_headers):
    response = create(client, auth_headers(owner), venue, category="Moon")
    assert response.status_code == 422


def test_category_outside_the_post_categories_is_rejected(
    client, owner, make_venue, auth_headers
):
    shop = make_venue(category="Shop", name="Campus Shop")
    response = create(client, auth_headers(owner), shop, category="Shop")
    assert response.status_code == 422
    assert error_code(response) == "UNKNOWN_CATEGORY"


def test_unknown_venue_is_422(client, owner, venue, auth_headers):
    response = create(client, auth_headers(owner), venue, venue_id=9999)
    assert response.status_code == 422
    assert error_code(response) == "UNKNOWN_VENUE"


def test_venue_of_another_category_is_422(client, owner, venue, make_venue, auth_headers):
    # `venue` makes the Library category exist; the gym venue belongs to Gym.
    gym = make_venue(category="Gym", name="Ayazağa Campus Gym")
    response = create(client, auth_headers(owner), gym, category="Library")
    assert response.status_code == 422
    assert error_code(response) == "VENUE_CATEGORY_MISMATCH"


# --- time rules (FR-07) ---------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"planned_date": "2026-12-03"}, "PAST_WINDOW"),
        ({"planned_date": TODAY, "start_time": "09:00", "end_time": "10:00"}, "PAST_WINDOW"),
        ({"planned_date": TODAY, "start_time": "14:00", "end_time": "18:00"}, "START_IN_PAST"),
        ({"start_time": "20:00", "end_time": "20:00"}, "INVALID_WINDOW"),
        ({"start_time": "20:00", "end_time": "19:00"}, "INVALID_WINDOW"),
        ({"start_time": "22:00", "end_time": "01:00"}, "CROSSES_MIDNIGHT"),
    ],
)
def test_invalid_windows_are_rejected_with_a_reason(
    client, db, owner, venue, auth_headers, overrides, code
):
    response = create(client, auth_headers(owner), venue, **overrides)

    assert response.status_code == 422
    assert error_code(response) == code
    assert response.json()["detail"]["message"]
    assert db.query(ActivityPost).count() == 0


def test_malformed_time_is_422(client, owner, venue, auth_headers):
    assert create(client, auth_headers(owner), venue, start_time="late").status_code == 422


# --- overlap --------------------------------------------------------------


def test_overlapping_open_post_of_the_same_user_is_409(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    assert create(client, headers, venue, start_time="19:00", end_time="21:00").status_code == 201

    response = create(client, headers, venue, start_time="20:00", end_time="22:00")

    assert response.status_code == 409
    assert error_code(response) == "OVERLAPPING_POST"


def test_touching_windows_are_allowed(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    create(client, headers, venue, start_time="19:00", end_time="21:00")
    assert create(client, headers, venue, start_time="21:00", end_time="22:00").status_code == 201


def test_same_window_on_another_day_is_allowed(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    create(client, headers, venue)
    assert create(client, headers, venue, planned_date="2026-12-06").status_code == 201


def test_another_users_post_does_not_count_as_overlap(
    client, make_user, owner, venue, auth_headers
):
    create(client, auth_headers(owner), venue)
    other = make_user(email="other@itu.edu.tr")
    assert create(client, auth_headers(other), venue).status_code == 201


def test_closed_post_does_not_count_as_overlap(client, db, owner, venue, auth_headers):
    headers = auth_headers(owner)
    first = create(client, headers, venue).json()
    db.query(ActivityPost).filter_by(id=first["id"]).update({"status": "CLOSED"})
    db.commit()
    assert create(client, headers, venue).status_code == 201


# --- list and read (FR-08) ------------------------------------------------


def test_list_own_posts_only_in_time_order(client, make_user, owner, venue, auth_headers):
    headers = auth_headers(owner)
    later = create(client, headers, venue, start_time="20:00", end_time="21:00").json()
    earlier = create(client, headers, venue, start_time="08:00", end_time="09:00").json()
    other = make_user(email="other@itu.edu.tr")
    create(client, auth_headers(other), venue)

    response = client.get("/activities/mine", headers=headers)

    assert response.status_code == 200
    assert [post["id"] for post in response.json()] == [earlier["id"], later["id"]]


def test_get_own_post(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    response = client.get(f"/activities/{created['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_post_is_404(client, owner, auth_headers):
    assert client.get("/activities/999", headers=auth_headers(owner)).status_code == 404


def test_another_users_post_is_404_not_403(client, make_user, owner, venue, auth_headers):
    created = create(client, auth_headers(owner), venue).json()
    other = make_user(email="other@itu.edu.tr")
    headers = auth_headers(other)
    path = f"/activities/{created['id']}"

    assert client.get(path, headers=headers).status_code == 404
    assert client.patch(path, json={"note": "hijack"}, headers=headers).status_code == 404
    assert client.delete(path, headers=headers).status_code == 404


# --- edit (FR-08) ---------------------------------------------------------


def test_edit_changes_only_the_given_fields(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()

    response = client.patch(
        f"/activities/{created['id']}",
        json={"note": "New note", "start_time": "18:00"},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["note"] == "New note"
    assert data["start_time"] == "18:00:00"
    assert data["end_time"] == "23:00:00"
    assert data["venue"]["id"] == venue.id


def test_edit_can_clear_the_note(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    response = client.patch(f"/activities/{created['id']}", json={"note": None}, headers=headers)
    assert response.json()["note"] is None


def test_edit_can_change_category_and_venue_together(
    client, owner, venue, make_venue, auth_headers
):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    gym = make_venue(category="Gym", name="Ayazağa Campus Gym")

    response = client.patch(
        f"/activities/{created['id']}",
        json={"category": "Gym", "venue_id": gym.id},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["category"] == "Gym"
    assert response.json()["venue"]["name"] == gym.name


def test_edit_revalidates_the_time_window(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()

    response = client.patch(
        f"/activities/{created['id']}", json={"end_time": "18:00"}, headers=headers
    )

    assert response.status_code == 422
    assert error_code(response) == "INVALID_WINDOW"


def test_edit_does_not_conflict_with_the_post_itself(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    response = client.patch(
        f"/activities/{created['id']}", json={"end_time": "22:00"}, headers=headers
    )
    assert response.status_code == 200


def test_edit_into_an_overlap_is_409(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    create(client, headers, venue, start_time="10:00", end_time="12:00")
    second = create(client, headers, venue, start_time="13:00", end_time="14:00").json()

    response = client.patch(
        f"/activities/{second['id']}", json={"start_time": "11:00"}, headers=headers
    )

    assert response.status_code == 409
    assert error_code(response) == "OVERLAPPING_POST"


def test_note_edit_is_allowed_while_the_window_is_running(
    client, db, owner, venue, auth_headers
):
    """Only changes to the date or time are checked against the clock."""
    headers = auth_headers(owner)
    created = create(client, headers, venue, planned_date=TODAY, start_time="16:00", end_time="18:00")
    assert created.status_code == 201
    post_id = created.json()["id"]
    db.query(ActivityPost).filter_by(id=post_id).update({"start_time": datetime(2026, 1, 1, 15, 0).time()})
    db.commit()

    response = client.patch(f"/activities/{post_id}", json={"note": "Running late"}, headers=headers)

    assert response.status_code == 200


@pytest.mark.parametrize("status", ["MATCHED", "CLOSED"])
def test_only_open_posts_can_be_edited(client, db, owner, venue, auth_headers, status):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    db.query(ActivityPost).filter_by(id=created["id"]).update({"status": status})
    db.commit()

    response = client.patch(f"/activities/{created['id']}", json={"note": "x"}, headers=headers)

    assert response.status_code == 409
    assert error_code(response) == "POST_NOT_OPEN"


def test_empty_edit_is_422(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    assert client.patch(f"/activities/{created['id']}", json={}, headers=headers).status_code == 422


# --- delete (FR-08) -------------------------------------------------------


def test_delete_open_post_removes_its_pending_requests(
    client, db, make_user, owner, venue, auth_headers
):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    requester = make_user(email="requester@itu.edu.tr")
    db.add(JoinRequest(activity_id=created["id"], requester_id=requester.id, request_message="hi"))
    db.commit()

    response = client.delete(f"/activities/{created['id']}", headers=headers)

    assert response.status_code == 204
    assert db.query(ActivityPost).count() == 0
    assert db.query(JoinRequest).count() == 0
    assert client.get(f"/activities/{created['id']}", headers=headers).status_code == 404


@pytest.mark.parametrize("status", ["MATCHED", "CLOSED"])
def test_only_open_posts_can_be_deleted(client, db, owner, venue, auth_headers, status):
    headers = auth_headers(owner)
    created = create(client, headers, venue).json()
    db.query(ActivityPost).filter_by(id=created["id"]).update({"status": status})
    db.commit()

    response = client.delete(f"/activities/{created['id']}", headers=headers)

    assert response.status_code == 409
    assert error_code(response) == "POST_NOT_OPEN"
    assert db.query(ActivityPost).count() == 1


def test_overlap_message_names_the_other_post(client, owner, venue, auth_headers):
    headers = auth_headers(owner)
    first = create(client, headers, venue, start_time="19:00", end_time="21:00").json()

    response = create(client, headers, venue, start_time="20:00", end_time="22:00")

    message = response.json()["detail"]["message"]
    assert f"post {first['id']}" in message
    assert "19:00-21:00" in message
