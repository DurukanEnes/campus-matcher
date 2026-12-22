"""Profile API (WBS-3.1, FR-05, FR-34).

Done criterion: CRUD and validation tests pass.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.database.models import Category, User, UserProfile

ME = "/users/me/profile"


@pytest.fixture
def categories(db):
    db.add_all(Category(name=name) for name in ["Library", "Building", "Gym", "Cafeteria", "Shop"])
    db.commit()


@pytest.fixture
def member(make_user, auth_headers):
    user = make_user(display_name="Zeynep")
    return user, auth_headers(user)


def error_code(response):
    return response.json()["detail"]["code"]


# --- View (UC-03 step 2) ------------------------------------------------------------


def test_new_member_sees_the_registration_name_and_empty_fields(client, member):
    user, headers = member
    response = client.get(ME, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["updated_at"]
    del body["updated_at"]
    assert body == {
        "user_id": user.id,
        "email": "user@itu.edu.tr",
        "display_name": "Zeynep",
        "faculty": None,
        "department": None,
        "interests": [],
        "activity_preferences": {"categories": []},
    }


def test_profile_needs_a_token(client):
    assert client.get(ME).status_code == 401
    assert client.patch(ME, json={"faculty": "x"}).status_code == 401
    assert client.get("/users/1/profile").status_code == 401


# --- Update (FR-05, FR-34) ----------------------------------------------------------------


def test_update_is_saved_and_shown_again(client, categories, member):
    """US-03: the new values are shown again after the app is reopened."""
    _, headers = member
    changes = {
        "display_name": "Zeynep K.",
        "faculty": "Faculty of Computer and Informatics",
        "department": "Computer Engineering",
        "interests": ["chess", "running"],
        "activity_preferences": {"categories": ["Library", "Gym"]},
    }
    response = client.patch(ME, json=changes, headers=headers)
    assert response.status_code == 200
    for key, value in changes.items():
        assert response.json()[key] == value
    reopened = client.get(ME, headers=headers).json()
    for key, value in changes.items():
        assert reopened[key] == value


def test_only_the_sent_fields_change(client, member):
    _, headers = member
    client.patch(ME, json={"faculty": "Faculty of Science", "interests": ["chess"]}, headers=headers)
    body = client.patch(ME, json={"department": "Physics"}, headers=headers).json()
    assert (body["display_name"], body["faculty"], body["department"], body["interests"]) == (
        "Zeynep",
        "Faculty of Science",
        "Physics",
        ["chess"],
    )


@pytest.mark.parametrize("empty", [None, ""])
def test_faculty_and_department_can_be_cleared(client, member, empty):
    _, headers = member
    client.patch(ME, json={"faculty": "Science", "department": "Physics"}, headers=headers)
    body = client.patch(ME, json={"faculty": empty, "department": empty}, headers=headers).json()
    assert (body["faculty"], body["department"]) == (None, None)


def test_values_are_trimmed_and_interests_deduplicated(client, categories, member):
    _, headers = member
    body = client.patch(
        ME,
        json={
            "display_name": "  Zeynep  ",
            "department": "  Physics ",
            "interests": [" Chess", "chess", "Running "],
            "activity_preferences": {"categories": ["library", "LIBRARY", "gym"]},
        },
        headers=headers,
    ).json()
    assert body["display_name"] == "Zeynep"
    assert body["department"] == "Physics"
    assert body["interests"] == ["Chess", "Running"]
    assert body["activity_preferences"] == {"categories": ["Library", "Gym"]}


def test_interests_and_preferences_can_be_emptied(client, categories, member):
    _, headers = member
    client.patch(ME, json={"interests": ["chess"], "activity_preferences": {"categories": ["Gym"]}}, headers=headers)
    body = client.patch(ME, json={"interests": [], "activity_preferences": {"categories": []}}, headers=headers).json()
    assert body["interests"] == []
    assert body["activity_preferences"] == {"categories": []}


@pytest.mark.parametrize(
    "changes",
    [
        {"display_name": ""},
        {"display_name": "   "},
        {"display_name": None},
        {"display_name": "x" * 151},
        {"faculty": "x" * 151},
        {"interests": None},
        {"interests": [""]},
        {"interests": ["x" * 31]},
        {"interests": [f"interest {i}" for i in range(11)]},
        {"interests": "chess, running"},
        {"activity_preferences": None},
        {"activity_preferences": {"venues": [1]}},
        {"email": "other@itu.edu.tr"},
        {"role": "ADMIN"},
    ],
    ids=[
        "empty-name",
        "blank-name",
        "null-name",
        "long-name",
        "long-faculty",
        "null-interests",
        "empty-interest",
        "long-interest",
        "11-interests",
        "interests-as-text",
        "null-preferences",
        "unknown-preference",
        "email",
        "role",
    ],
)
def test_invalid_changes_are_rejected_and_nothing_is_saved(client, db, member, changes):
    """UC-03 A1; the e-mail and role cannot be changed here."""
    user, headers = member
    response = client.patch(ME, json=changes, headers=headers)
    assert response.status_code == 422
    db.expire_all()
    assert db.get(UserProfile, user.id).full_name == "Zeynep"
    assert (db.get(User, user.id).email, db.get(User, user.id).role) == ("user@itu.edu.tr", "USER")


def test_unknown_category_is_rejected(client, db, categories, member):
    user, headers = member
    response = client.patch(
        ME, json={"interests": ["chess"], "activity_preferences": {"categories": ["Gym", "Pool"]}}, headers=headers
    )
    assert response.status_code == 400
    assert error_code(response) == "UNKNOWN_CATEGORY"
    assert "Pool" in response.json()["detail"]["message"]
    db.expire_all()
    assert db.get(UserProfile, user.id).interests == []  # the whole change is refused


def test_member_without_a_profile_row_can_create_one(client, db, make_user, auth_headers):
    """E.g. the first administrator, made with a server command (FR-31)."""
    admin = make_user("admin@itu.edu.tr", role="ADMIN")
    db.delete(db.get(UserProfile, admin.id))
    db.commit()
    headers = auth_headers(admin)

    body = client.get(ME, headers=headers).json()
    assert (body["display_name"], body["interests"], body["updated_at"]) == (None, [], None)

    refused = client.patch(ME, json={"faculty": "Science"}, headers=headers)
    assert refused.status_code == 400
    assert error_code(refused) == "DISPLAY_NAME_REQUIRED"

    created = client.patch(ME, json={"display_name": "Admin", "faculty": "Science"}, headers=headers)
    assert created.status_code == 200
    assert (created.json()["display_name"], created.json()["faculty"]) == ("Admin", "Science")


def test_new_name_is_shown_at_login(client, member):
    _, headers = member
    client.patch(ME, json={"display_name": "Zeynep K."}, headers=headers)
    login = client.post("/auth/login", json={"email": "user@itu.edu.tr", "password": "campus123"})
    assert login.json()["user"]["display_name"] == "Zeynep K."


def test_members_change_only_their_own_profile(client, make_user, auth_headers, member):
    _, zeynep_headers = member
    mert = make_user("mert@itu.edu.tr", display_name="Mert")
    client.patch(ME, json={"department": "Civil Engineering"}, headers=auth_headers(mert))
    assert client.get(ME, headers=zeynep_headers).json()["department"] is None


# --- Another member's profile (FR-14) --------------------------------------------------------


def test_member_sees_another_members_profile_without_email(client, make_user, auth_headers, member):
    _, headers = member
    mert = make_user("mert@itu.edu.tr", display_name="Mert")
    client.patch(ME, json={"department": "Civil Engineering", "interests": ["tea"]}, headers=auth_headers(mert))

    response = client.get(f"/users/{mert.id}/profile", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "user_id": mert.id,
        "display_name": "Mert",
        "faculty": None,
        "department": "Civil Engineering",
        "interests": ["tea"],
        "activity_preferences": {"categories": []},
        "blocked_by_me": False,
    }


@pytest.mark.parametrize("status", ["PENDING", "SUSPENDED"])
def test_unverified_or_suspended_members_are_not_shown(client, make_user, member, status):
    _, headers = member
    other = make_user("other@itu.edu.tr", status=status)
    response = client.get(f"/users/{other.id}/profile", headers=headers)
    assert response.status_code == 404
    assert error_code(response) == "PROFILE_NOT_FOUND"


def test_a_member_whose_suspension_is_over_is_shown_before_they_log_in_again(
    client, db, make_user, member
):
    _, headers = member
    other = make_user("other@itu.edu.tr", status="SUSPENDED")
    other.suspended_until = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()

    assert client.get(f"/users/{other.id}/profile", headers=headers).status_code == 200


def test_unknown_member_is_not_found(client, member):
    _, headers = member
    assert client.get("/users/9999/profile", headers=headers).status_code == 404
