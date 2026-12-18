"""Security tests (WBS-10.3): authentication and role checks of the member and administrator
routes (NFR-03, FR-04).

The routes of the groups below are read from the OpenAPI document, so a new route in one of
these groups is checked without editing this file.
"""

import re

import pytest

from app.main import app

GROUPS = (
    "/activities", "/requests", "/matches", "/chats", "/blocks", "/reports", "/admin/",
    "/users", "/notifications", "/auth/me",
)

ROUTES = sorted(
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    for method in operations
    if path.startswith(GROUPS)
)
ADMIN_ROUTES = [route for route in ROUTES if route[1].startswith("/admin/")]


def _call(client, method, path, headers=None):
    url = re.sub(r"\{[^}]+\}", "1", path)
    return client.request(method, url, headers=headers, json={})


def test_the_route_list_is_complete_enough_to_be_meaningful():
    assert len(ROUTES) >= 30
    assert len(ADMIN_ROUTES) >= 6


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_route_rejects_a_missing_token(client, method, path):
    response = _call(client, method, path)
    assert response.status_code == 401, (response.status_code, response.text)


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_route_rejects_a_forged_token(client, method, path):
    response = _call(client, method, path, {"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401, (response.status_code, response.text)


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_admin_route_rejects_a_member(client, make_user, auth_headers, method, path):
    response = _call(client, method, path, auth_headers(make_user()))
    assert response.status_code == 403, (response.status_code, response.text)
