"""Support for the staging suite (WBS-10.2b). Nothing in this module connects anywhere when it
is imported: requests are made only by tests that run after `load_config` accepted an explicit,
approved configuration. The suite has no database access at all (no SQLAlchemy, no DATABASE_URL):
it sees the server only through HTTP and WebSocket, like the mobile app.
"""

import json
import threading
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

DEFAULT_ALLOWED_HOSTS = ("campusmatcher-api-staging.onrender.com",)
LOOPBACK = {"127.0.0.1", "localhost", "::1"}
APPROVAL_VALUE = "yes"
ROLES = ("OWNER", "REQUESTER", "THIRD", "ADMIN")


class StagingNotApproved(Exception):
    """The environment does not (fully) authorise a staging run."""


@dataclass(frozen=True)
class Config:
    base_url: str
    min_interval: float
    accounts: Mapping[str, tuple[str, str]]  # role -> (email, password)
    interactive_email: str | None
    lock_account: tuple[str, str] | None

    @property
    def websocket_base(self) -> str:
        return "wss" + self.base_url[len("https"):] if self.base_url.startswith("https") else "ws" + self.base_url[len("http"):]


def load_config(env: Mapping[str, str]) -> Config:
    """Reads the STAGING_* variables. Raises StagingNotApproved unless a run is explicitly
    approved (STAGING_APPROVED=yes) and the target is an allowed host reached over HTTPS
    (plain HTTP only for loopback, for rehearsals against a local server)."""
    base = env.get("STAGING_BASE_URL", "").strip().rstrip("/")
    if not base:
        raise StagingNotApproved("STAGING_BASE_URL is not set")
    if env.get("STAGING_APPROVED") != APPROVAL_VALUE:
        raise StagingNotApproved("STAGING_APPROVED=yes is required: staging runs need explicit approval")
    parts = urlsplit(base)
    allowed = tuple(h.strip() for h in env.get("STAGING_ALLOWED_HOSTS", "").split(",") if h.strip()) or DEFAULT_ALLOWED_HOSTS
    if parts.hostname not in allowed:
        raise StagingNotApproved(f"Host {parts.hostname!r} is not in STAGING_ALLOWED_HOSTS")
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in LOOPBACK):
        raise StagingNotApproved("Only HTTPS is accepted (HTTP only for a loopback rehearsal)")
    if parts.query or parts.path not in ("", "/") or parts.username:
        raise StagingNotApproved("STAGING_BASE_URL must be a plain origin")
    accounts = {}
    for role in ROLES:
        email, password = env.get(f"STAGING_{role}_EMAIL", ""), env.get(f"STAGING_{role}_PASSWORD", "")
        if email and password:
            accounts[role] = (email, password)
    lock_email, lock_password = env.get("STAGING_LOCK_EMAIL", ""), env.get("STAGING_LOCK_PASSWORD", "")
    return Config(
        base_url=base,
        min_interval=float(env.get("STAGING_MIN_INTERVAL", "0.8")),  # < 100 requests a minute (NFR-15)
        accounts=accounts,
        interactive_email=env.get("STAGING_REGISTER_EMAIL") or None,
        lock_account=(lock_email, lock_password) if lock_email and lock_password else None,
    )


class _Socket:
    """Gives a `websockets` connection the small API the e2e `Socket` helper expects."""

    def __init__(self, connection):
        self.connection = connection

    def send_json(self, payload):
        self.connection.send(json.dumps(payload))

    def receive_json(self, timeout: float = 20.0):
        return json.loads(self.connection.recv(timeout=timeout))


class StagingApi(httpx.Client):
    """An httpx client for the e2e `Member` helper: same `request/get/post` calls, paced so a
    run stays below the server's request limit, with a long timeout for the free-plan cold start."""

    def __init__(self, config: Config):
        # trust_env=False: proxy variables of the developer's shell must not reroute the run.
        super().__init__(base_url=config.base_url, timeout=60.0, follow_redirects=False, trust_env=False)
        self.config = config
        self._last = 0.0
        self._lock = threading.Lock()
        self._unpaced = 0

    @contextmanager
    def unpaced(self):
        """No pacing inside the block: for a few requests that must really be sent at the same
        moment (race tests). Pacing resumes afterwards, so the run stays below the request limit."""
        with self._lock:
            self._unpaced += 1
        try:
            yield
        finally:
            with self._lock:
                self._unpaced -= 1
                self._last = time.monotonic()

    def request(self, method, url, **kwargs):
        with self._lock:
            if not self._unpaced:
                wait = self._last + self.config.min_interval - time.monotonic()
                if wait > 0:
                    time.sleep(wait)  # the lock is held on purpose: paced callers queue up
                self._last = time.monotonic()
        return super().request(method, url, **kwargs)

    @contextmanager
    def websocket_connect(self, path):
        from websockets.sync.client import connect

        with connect(self.config.websocket_base + path, open_timeout=60, max_size=2**20) as connection:
            yield _Socket(connection)

    def wait_until_awake(self, seconds: int = 150) -> float:
        """The free plan sleeps when idle. Polls /health until the server answers; returns the wait."""
        started = time.monotonic()
        deadline = started + seconds
        while True:
            try:
                if self.get("/health").status_code == 200:
                    return time.monotonic() - started
            except httpx.HTTPError:
                pass
            if time.monotonic() > deadline:
                raise TimeoutError(f"/health did not answer within {seconds} s")
            time.sleep(5)


def describe(response) -> str:
    """What a failure message may say about a response: the status and the error code, never the
    body (a body can hold tokens, codes, or addresses)."""
    try:
        detail = response.json().get("detail")
        code = detail.get("code") if isinstance(detail, dict) else None
    except (ValueError, AttributeError):
        code = None
    return f"HTTP {response.status_code}" + (f" {code}" if code else "")


def feed_items(member, max_pages: int = 50, **params) -> Iterator[dict]:
    """Every feed item, following the cursor page by page (the feed has 20 items per page)."""
    cursor = None
    for _ in range(max_pages):
        query = {**params, **({"cursor": cursor} if cursor else {})}
        response = member.get("/activities", params=query)
        assert response.status_code == 200, describe(response)
        page = response.json()
        yield from page["items"]
        if not page["has_more"]:
            return
        cursor = page["next_cursor"]


def in_feed(member, post_id: int, **params) -> bool:
    """True when the post is on any page of the member's feed."""
    return any(item["id"] == post_id for item in feed_items(member, **params))
