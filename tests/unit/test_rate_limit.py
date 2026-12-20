"""Request limit of 100 requests a minute (WBS-2.4, NFR-15)."""

import pytest
from fastapi.testclient import TestClient

from app.auth import rate_limit
from app.main import app


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_allows_the_limit_then_refuses():
    clock = FakeClock()
    limiter = rate_limit.RateLimiter(clock)
    for _ in range(3):
        assert limiter.hit("ip:a", 3) is None
    assert limiter.hit("ip:a", 3) == pytest.approx(60)
    clock.now += 59.5
    assert limiter.hit("ip:a", 3) == pytest.approx(0.5)


def test_window_slides():
    clock = FakeClock()
    limiter = rate_limit.RateLimiter(clock)
    limiter.hit("ip:a", 2)
    clock.now += 30
    limiter.hit("ip:a", 2)
    clock.now += 30.5  # the first request is now older than 60 s
    assert limiter.hit("ip:a", 2) is None
    assert limiter.hit("ip:a", 2) is not None


def test_refused_requests_do_not_extend_the_wait():
    clock = FakeClock()
    limiter = rate_limit.RateLimiter(clock)
    limiter.hit("ip:a", 1)
    clock.now += 30
    for _ in range(10):
        assert limiter.hit("ip:a", 1) is not None
    clock.now += 30.1  # 60.1 s after the only counted request
    assert limiter.hit("ip:a", 1) is None


def test_clients_are_counted_separately():
    limiter = rate_limit.RateLimiter(FakeClock())
    limiter.hit("ip:a", 1)
    assert limiter.hit("ip:a", 1) is not None
    assert limiter.hit("ip:b", 1) is None
    assert limiter.hit("user:1", 1) is None


def test_idle_clients_are_dropped_when_many_are_tracked(monkeypatch):
    monkeypatch.setattr(rate_limit, "SWEEP_THRESHOLD", 3)
    clock = FakeClock()
    limiter = rate_limit.RateLimiter(clock)
    for key in ("ip:a", "ip:b", "ip:c"):
        limiter.hit(key, 5)
    clock.now += 61
    limiter.hit("ip:d", 5)
    assert set(limiter._hits) == {"ip:d"}


@pytest.fixture
def limited_client(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    return TestClient(app)


def test_request_over_the_limit_gets_429(limited_client):
    for _ in range(3):
        assert limited_client.get("/").status_code == 200
    response = limited_client.get("/")
    assert response.status_code == 429
    assert response.json() == {
        "detail": {"code": "RATE_LIMITED", "message": "Too many requests. Wait a moment and try again."}
    }
    assert 1 <= int(response.headers["Retry-After"]) <= 60


def test_health_check_is_not_limited(limited_client):
    for _ in range(10):
        assert limited_client.get("/health").status_code == 200


def test_signed_in_members_are_counted_by_user(limited_client, db, make_user, auth_headers):
    from app.database.dependencies import get_db

    app.dependency_overrides[get_db] = lambda: db
    try:
        first = auth_headers(make_user("a@itu.edu.tr"))
        second = auth_headers(make_user("b@itu.edu.tr"))
        for _ in range(3):
            assert limited_client.get("/auth/me", headers=first).status_code == 200
        assert limited_client.get("/auth/me", headers=first).status_code == 429
        assert limited_client.get("/auth/me", headers=second).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_client_key_uses_the_user_of_a_valid_token(db, make_user, auth_headers):
    headers = auth_headers(make_user())
    scope = {"headers": [(b"authorization", headers["Authorization"].encode())], "client": ("1.2.3.4", 1)}
    assert rate_limit.client_key(scope).startswith("user:")


@pytest.mark.parametrize("on_render, expected", [(True, "ip:203.0.113.7"), (False, "ip:1.2.3.4")])
def test_on_render_the_address_comes_from_the_proxy_header(monkeypatch, on_render, expected):
    """A client can write any address into X-Forwarded-For, which becomes scope["client"]."""
    if on_render:
        monkeypatch.setenv("RENDER", "true")
    else:
        monkeypatch.delenv("RENDER", raising=False)
    scope = {"headers": [(b"cf-connecting-ip", b"203.0.113.7")], "client": ("1.2.3.4", 1)}
    assert rate_limit.client_key(scope) == expected


def test_on_render_without_the_proxy_header_the_connection_address_counts(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    assert rate_limit.client_key({"headers": [], "client": ("1.2.3.4", 1)}) == "ip:1.2.3.4"


@pytest.mark.parametrize("value", [b"Bearer not-a-token", b"Basic abc", b"Bearer "])
def test_client_key_falls_back_to_the_address(value):
    scope = {"headers": [(b"authorization", value)], "client": ("1.2.3.4", 1)}
    assert rate_limit.client_key(scope) == "ip:1.2.3.4"
