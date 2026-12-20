"""Every error answer has the same body: {"detail": {"code", "message"}}."""

import pytest


@pytest.mark.parametrize(
    "body, field",
    [
        ({"email": "zeynep@itu.edu.tr"}, "password"),
        ({"email": "zeynep@itu.edu.tr", "password": "s3cret-" + "x" * 200}, "password"),
    ],
    ids=["missing", "too-long"],
)
def test_a_wrong_body_names_the_field_but_not_the_value(client, body, field):
    response = client.post("/auth/login", json=body)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "VALIDATION_ERROR"
    assert detail["message"].startswith(f"{field}: ")
    assert "s3cret" not in response.text


def test_a_body_that_is_not_json(client):
    response = client.post("/auth/login", content="{", headers={"Content-Type": "application/json"})
    assert (response.status_code, response.json()["detail"]["code"]) == (422, "VALIDATION_ERROR")


def test_the_contract_describes_the_error_body(client):
    answers = client.get("/openapi.json").json()["paths"]["/auth/login"]["post"]["responses"]
    assert answers["422"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")


def test_an_unknown_venue_category_answers_like_the_feed(client):
    response = client.get("/venues/", params={"category": "Cinema"})
    assert (response.status_code, response.json()["detail"]["code"]) == (422, "UNKNOWN_CATEGORY")


def test_venues_work_without_the_last_slash(client, make_venue):
    make_venue()
    response = client.get("/venues", params={"category": "Library"}, follow_redirects=False)
    assert response.status_code == 200
    assert [venue["name"] for venue in response.json()] == ["Mustafa İnan Library"]
