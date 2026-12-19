"""Security tests (WBS-10.3): authentication of the member and administrator routes (NFR-03).

The administrator role checks (FR-04) are in tests/integration/test_moderation_api.py.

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


def _call(client, method, path, headers=None):
    url = re.sub(r"\{[^}]+\}", "1", path)
    return client.request(method, url, headers=headers, json={})


def test_the_route_list_is_complete_enough_to_be_meaningful():
    assert len(ROUTES) >= 30


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_route_rejects_a_missing_token(client, method, path):
    response = _call(client, method, path)
    assert response.status_code == 401, (response.status_code, response.text)


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_route_rejects_a_forged_token(client, method, path):
    response = _call(client, method, path, {"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401, (response.status_code, response.text)
